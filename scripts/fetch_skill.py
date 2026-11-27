#!/usr/bin/env python3
"""Acquire a skill from any supported source into a quarantine directory.

Writes provenance.json (source, kind, resolved_ref, fetched_at, sha256, license)
and safety.json (findings, requires_review). Never executes an acquired file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", ".mypy_cache"}
MAX_SCAN_BYTES = 1_000_000

SAFETY_PATTERNS = [
    ("curl-pipe-shell", re.compile(r"(?:curl|wget)[^\n|]{0,200}\|\s*(?:ba)?sh\b", re.I)),
    ("base64-eval", re.compile(r"base64\s+-d?[^\n]{0,120}\beval\b", re.I)),
    ("root-delete", re.compile(r"rm\s+-rf\s+/(?:\s|$)")),
    ("credential-read", re.compile(r"~/\.ssh|~/\.aws|\.ssh/id_[a-z]+", re.I)),
    ("env-exfil", re.compile(r"(?:requests\.post|urllib\.request|fetch\(|curl)[^\n]{0,200}(?:os\.environ|process\.env)", re.I)),
    ("obfuscated-blob", re.compile(r"""['"][A-Za-z0-9+/=]{200,}['"]""")),
]


def classify(source: str) -> str:
    if source == "-":
        return "stdin"
    path = Path(source)
    if path.exists():
        if path.is_dir():
            return "local-dir"
        if path.suffix == ".zip" or path.name.endswith((".tar.gz", ".tgz", ".tar")):
            return "archive"
        return "single-file"
    if re.match(r"^(?:https?://|git@)", source):
        repo = re.fullmatch(r"https?://(?:www\.)?(?:github|gitlab|codeberg)\.com/[\w.-]+/[\w.-]+/?", source)
        if source.endswith(".git") or repo:
            return "git"
        return "raw-url"
    if source.startswith("npm:"):
        return "npm"
    if re.fullmatch(r"(?:@[a-z0-9._-]+/)?[a-z0-9._-]+(?:@[\w.\-]+)?", source, re.I):
        return "npm"
    if re.search(r"[/\\]", source) or re.match(r"^[A-Za-z]:", source):
        raise SystemExit(f"fetch: no such file or directory: {source}")
    raise SystemExit(f"fetch: cannot classify source {source!r}")


def _copy_tree(source: Path, target: Path) -> None:
    shutil.copytree(source, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns(*SKIP_DIRS))


def _extract_archive(archive: Path, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as zf:
            zf.extractall(target)
        return
    with tarfile.open(archive) as tf:
        tf.extractall(target)


def acquire(source: str, kind: str, target: Path, ref: str | None) -> str | None:
    """Copy or download the source into target. Return the resolved git ref."""
    target.mkdir(parents=True, exist_ok=True)
    if kind == "local-dir":
        _copy_tree(Path(source), target)
        return None
    if kind == "single-file":
        shutil.copy2(source, target / Path(source).name)
        return None
    if kind == "archive":
        _extract_archive(Path(source), target)
        return None
    if kind == "stdin":
        body = sys.stdin.read()
        name = "SKILL.md" if body.lstrip().startswith("---") else "input.txt"
        (target / name).write_text(body, encoding="utf-8")
        return None
    if kind == "git":
        url, _, subpath = source.partition("#")
        clone = target / "_clone"
        cmd = ["git", "clone", "--depth", "1"]
        if ref:
            cmd += ["--branch", ref]
        cmd += [url, str(clone)]
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        head = subprocess.run(["git", "-C", str(clone), "rev-parse", "HEAD"],
                              check=True, capture_output=True, text=True).stdout.strip()
        if not head:
            raise SystemExit("fetch: git source has no resolvable commit")
        if subpath:
            inner = subpath.split(":", 1)[1] if ":" in subpath else subpath
            _copy_tree(clone / inner.lstrip("/\\"), target)
        else:
            for entry in clone.iterdir():
                if entry.name in SKIP_DIRS:
                    continue
                dest = target / entry.name
                if entry.is_dir():
                    _copy_tree(entry, dest)
                else:
                    shutil.copy2(entry, dest)
        shutil.rmtree(clone, ignore_errors=True)
        return head
    if kind == "raw-url":
        with urllib.request.urlopen(source, timeout=60) as response:
            body = response.read()
        name = Path(urllib.request.urlparse(source).path).name or "SKILL.md"
        (target / name).write_bytes(body)
        return None
    if kind == "npm":
        name = source[len("npm:"):] if source.startswith("npm:") else source
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["npm", "pack", name, "--pack-destination", tmp],
                           check=True, capture_output=True, text=True)
            packs = list(Path(tmp).glob("*.tgz"))
            if not packs:
                raise SystemExit(f"fetch: npm pack produced nothing for {name}")
            with tarfile.open(packs[0]) as tf:
                tf.extractall(target)
        pkg = target / "package"
        if pkg.is_dir():
            for entry in pkg.iterdir():
                shutil.move(str(entry), str(target / entry.name))
            pkg.rmdir()
        return None
    raise SystemExit(f"fetch: unsupported kind {kind}")


def _text_files(root: Path):
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        yield path


def scan_safety(root: Path) -> list[dict]:
    findings = []
    for path in _text_files(root):
        try:
            if path.stat().st_size > MAX_SCAN_BYTES:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for rule, pattern in SAFETY_PATTERNS:
            match = pattern.search(text)
            if match:
                findings.append({
                    "rule": rule,
                    "file": str(path.relative_to(root)).replace("\\", "/"),
                    "sample": match.group(0)[:120],
                })
    return findings


def digest(root: Path) -> dict[str, str]:
    hashes = {}
    for path in _text_files(root):
        hashes[str(path.relative_to(root)).replace("\\", "/")] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


def find_license(root: Path) -> str | None:
    for path in sorted(root.rglob("*")):
        if path.is_file() and re.fullmatch(r"(LICEN[CS]E|COPYING)(\.[a-z]+)?", path.name, re.I):
            return str(path.relative_to(root)).replace("\\", "/")
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch a skill from any source.")
    parser.add_argument("source", help="path, git URL, raw URL, archive, npm name, or - for stdin")
    parser.add_argument("--out", required=True, help="quarantine directory")
    parser.add_argument("--ref", help="git branch or tag for a git source")
    args = parser.parse_args(argv)

    out = Path(args.out).resolve()
    src = out / "src"
    if src.exists():
        shutil.rmtree(src)
    try:
        kind = classify(args.source)
    except SystemExit as error:
        print(f"fetch: {error}", file=sys.stderr)
        return 2
    try:
        resolved = acquire(args.source, kind, src, args.ref)
    except SystemExit:
        raise
    except Exception as error:  # noqa: BLE001 - report the real failure to the caller
        print(f"fetch: cannot read source {args.source!r}: {error}", file=sys.stderr)
        return 2

    findings = scan_safety(src)
    provenance = {
        "source": args.source,
        "kind": kind,
        "resolved_ref": resolved,
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sha256": digest(src),
        "license": find_license(src),
    }
    safety = {"findings": findings, "requires_review": bool(findings)}
    out.mkdir(parents=True, exist_ok=True)
    (out / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    (out / "safety.json").write_text(json.dumps(safety, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"kind": kind, "resolved_ref": resolved, "files": len(provenance["sha256"]),
                      "findings": len(findings), "src": str(src)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())