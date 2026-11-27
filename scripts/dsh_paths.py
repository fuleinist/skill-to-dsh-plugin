#!/usr/bin/env python3
"""Locate a local DSH install. No path in this module belongs to one machine."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

WORKSPACE_MARKER = "pnpm-workspace.yaml"
CLI_MANIFEST = Path("apps") / "cli" / "package.json"


def dsh_home() -> Path:
    """Return the DSH home. `$DSH_HOME` wins, then `~/.dsh`."""
    home = os.environ.get("DSH_HOME")
    return Path(home).expanduser() if home else Path.home() / ".dsh"


def is_checkout(path: Path) -> bool:
    return (path / WORKSPACE_MARKER).is_file() and (path / CLI_MANIFEST).is_file()


def find_checkout(explicit: str | None = None) -> Path | None:
    """Find a DSH source checkout.

    Order: the explicit argument, `$DSH_SOURCE`, the working directory and its
    parents, then `$DSH_HOME` and its parents.
    """
    candidates: list[Path] = []
    for raw in (explicit, os.environ.get("DSH_SOURCE")):
        if raw:
            candidates.append(Path(raw).expanduser())
    cwd = Path.cwd()
    candidates.extend([cwd, *cwd.parents])
    home = dsh_home()
    candidates.extend([home, *home.parents])
    for candidate in candidates:
        try:
            if is_checkout(candidate):
                return candidate.resolve()
        except OSError:
            continue
    return None


def dsh_version(checkout: Path | None = None) -> str | None:
    """Return the runtime version from the CLI on PATH, or from a checkout."""
    binary = shutil.which("dsh")
    if binary:
        try:
            out = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=60).stdout
            match = re.search(r"(\d+\.\d+\.\d+(?:-[\w.]+)?)", out)
            if match:
                return match.group(1)
        except (OSError, subprocess.SubprocessError):
            pass
    if checkout is not None:
        manifest = checkout / CLI_MANIFEST
        if manifest.is_file():
            try:
                return json.loads(manifest.read_text(encoding="utf-8"))["version"]
            except (KeyError, json.JSONDecodeError):
                return None
    installed = dsh_home() / "profiles" / "node_modules" / "@deepseek-ai" / "dsh" / "package.json"
    if installed.is_file():
        try:
            return json.loads(installed.read_text(encoding="utf-8"))["version"]
        except (KeyError, json.JSONDecodeError):
            return None
    return None


def typescript_entry(checkout: Path | None) -> Path | None:
    """Return the tsc entry point. A `.bin/tsc` shim fails on Windows."""
    if checkout is not None:
        candidate = checkout / "node_modules" / "typescript" / "bin" / "tsc"
        if candidate.is_file():
            return candidate
    local = shutil.which("tsc")
    return Path(local) if local else None