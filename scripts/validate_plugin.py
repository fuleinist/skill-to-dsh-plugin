#!/usr/bin/env python3
"""Gate a generated plugin against a local DSH install.

Gates: A manifest, B patch, C build, D mount, E runtime activation, F parity.
Exit 0 when every chosen gate passes. Exit 3 when no local DSH exists.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dsh_paths import find_checkout, typescript_entry  # noqa: E402


def find_dsh(checkout: str | None = None) -> dict | None:
    found = shutil.which("dsh")
    if found:
        return {"kind": "dsh", "cmd": [found], "cwd": None}
    located = find_checkout(checkout)
    if located is not None:
        return {"kind": "pnpm", "cmd": ["pnpm", "dsh"], "cwd": str(located)}
    npx = shutil.which("npx")
    if npx:
        probe = subprocess.run([npx, "--yes", "@deepseek-ai/dsh", "--version"],
                               capture_output=True, text=True, timeout=120)
        if probe.returncode == 0:
            return {"kind": "npx", "cmd": [npx, "--yes", "@deepseek-ai/dsh"], "cwd": None}
    return None


def run(cmd: list[str], cwd: str | None, timeout: int = 240) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)


def gate_a(plugin: Path) -> tuple[bool, str]:
    try:
        manifest = json.loads((plugin / "package.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        return False, f"package.json: {error}"
    missing = [key for key in ("name", "version", "main") if key not in manifest]
    patch = manifest.get("dsh", {}).get("bundle", {}).get("patch")
    if not patch:
        missing.append("dsh.bundle.patch")
    if "engines" not in manifest or "dsh" not in manifest.get("engines", {}):
        missing.append("engines.dsh")
    return (not missing), ("ok" if not missing else f"missing {missing}")


def gate_b(plugin: Path) -> tuple[bool, str]:
    patch_file = plugin / "cordis.patch.yml"
    if not patch_file.is_file():
        return False, "cordis.patch.yml is missing"
    text = patch_file.read_text(encoding="utf-8")
    names = re.findall(r"^\s*name:\s*'?([^'\n]+)'?\s*$", text, re.M)
    manifest = json.loads((plugin / "package.json").read_text(encoding="utf-8"))
    if manifest["name"] not in [name.strip() for name in names]:
        return False, f"patch names {names} do not match {manifest['name']}"
    if "insert" not in text:
        return False, "patch holds no insert list"
    return True, "ok"


def gate_c(plugin: Path, checkout: str | None = None) -> tuple[bool, str]:
    node = shutil.which("node")
    entry = typescript_entry(find_checkout(checkout))
    if entry is None:
        return False, "tsc not found. Set DSH_SOURCE, or pass --checkout, or install typescript."
    cmd = [node, str(entry), "-p", "."] if node and entry.suffix != ".exe" else [str(entry), "-p", "."]
    result = run(cmd, str(plugin))
    if result.returncode != 0:
        return False, (result.stdout + result.stderr).strip()[:600]
    built = plugin / "lib" / "index.js"
    return built.is_file(), "ok" if built.is_file() else "lib/index.js was not emitted"


def gate_d(plugin: Path, dsh: dict) -> tuple[bool, str]:
    overlay = plugin / "cordis.overlay.yml"
    result = run(dsh["cmd"] + ["web", "--dump-config", "--patch", str(overlay)], dsh["cwd"])
    manifest = json.loads((plugin / "package.json").read_text(encoding="utf-8"))
    slug = manifest["name"].removeprefix("dsh-plugin-")
    if slug in result.stdout:
        return True, f"id {slug} appears in the composed tree"
    return False, (result.stdout + result.stderr).strip()[-600:]


def kill_tree(proc: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, text=True)
    else:
        try:
            os.killpg(os.getpgid(proc.pid), 9)
        except OSError:
            proc.kill()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        pass


def boot_and_capture(cmd: list[str], cwd: str | None, wait: int) -> str:
    """Boot the app, keep the pipe closed, and kill the whole tree on timeout."""
    import tempfile
    with tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="ignore") as sink:
        flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
        proc = subprocess.Popen(cmd, cwd=cwd, stdout=sink, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, creationflags=flags,
                                start_new_session=(os.name != "nt"))
        try:
            proc.wait(timeout=wait)
        except subprocess.TimeoutExpired:
            kill_tree(proc)
        sink.seek(0)
        return sink.read()


def gate_e(plugin: Path, dsh: dict, wait: int = 30) -> tuple[bool, str]:
    overlay = plugin / "cordis.overlay.yml"
    cmd = dsh["cmd"] + ["web", "--patch", str(overlay), "--no-open"]
    output = boot_and_capture(cmd, dsh["cwd"], wait)
    manifest = json.loads((plugin / "package.json").read_text(encoding="utf-8"))
    slug = manifest["name"].removeprefix("dsh-plugin-")
    if "failed to import" in output or slug in re.findall(r"([\w-]+)[^\n]*did not activate", output):
        return False, output.strip()[-600:]
    if "MISSING_CREDENTIAL" in output:
        return False, "the profile has no model credential, so a model turn cannot run"
    if "EADDRINUSE" in output or "addr in use" in output.lower():
        return False, "port 3080 is busy, stop the other dsh web process and rerun"
    if "dsh web: http" in output:
        return True, "the app booted with the plugin mounted and no activation warning"
    return False, output.strip()[-600:]


def gate_f(plugin: Path) -> tuple[bool, str]:
    report = plugin / "parity.json"
    if not report.is_file():
        return False, "parity.json is missing"
    data = json.loads(report.read_text(encoding="utf-8"))
    verdicts = {"native", "carried", "rewired", "emulated", "dropped"}
    bad = [row["feature"] for row in data["rows"] if row["verdict"] not in verdicts]
    blank = [row["feature"] for row in data["rows"] if row["verdict"] == "dropped" and not row["reason"].strip()]
    if bad or blank:
        return False, f"unknown verdict {bad}, dropped without reason {blank}"
    return True, f"{len(data['rows'])} rows, form {data['form']['name']}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gate a generated DSH plugin.")
    parser.add_argument("plugin", help="plugin directory")
    parser.add_argument("--gates", default="ABCDF", help="gates to run, subset of ABCDEF")
    parser.add_argument("--wait", type=int, default=30, help="seconds to wait for the app to boot")
    parser.add_argument("--checkout", help="DSH source checkout (default: search, or $DSH_SOURCE)")
    args = parser.parse_args(argv)

    plugin = Path(args.plugin).resolve()
    wanted = args.gates.upper()
    if not plugin.is_dir():
        print(f"validate: {plugin} is not a directory", file=sys.stderr)
        return 2

    dsh = None
    if "D" in wanted or "E" in wanted:
        dsh = find_dsh(args.checkout)
        if dsh is None:
            print("unvalidated: no local DSH found")
            print("Set DSH_SOURCE, install dsh, or run: npx --yes @deepseek-ai/dsh --version")
            return 3

    results = {}
    steps = [
        ("A", lambda: gate_a(plugin)),
        ("B", lambda: gate_b(plugin)),
        ("C", lambda: gate_c(plugin, args.checkout)),
        ("D", lambda: gate_d(plugin, dsh)),
        ("E", lambda: gate_e(plugin, dsh, args.wait)),
        ("F", lambda: gate_f(plugin)),
    ]
    for letter, step in steps:
        if letter not in wanted:
            continue
        try:
            ok, detail = step()
        except Exception as error:  # noqa: BLE001 - gate failure must not crash the run
            ok, detail = False, f"{type(error).__name__}: {error}"
        results[letter] = {"pass": ok, "detail": detail}
        print(f"{letter}: {'pass' if ok else 'FAIL'} - {detail}")
        if not ok:
            print(json.dumps(results, indent=2))
            return 1
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())