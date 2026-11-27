#!/usr/bin/env python3
"""Parse one skill, or a pack of skills, into an intermediate JSON file.

Detects the feature classes that drive the parity report. Redacts secrets.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv"}
PROCEDURE_HEADING = re.compile(r"^#{1,6}\s*.*\b(procedure|process|steps|workflow)\b", re.I)
STEP_LINE = re.compile(r"^\s*(\d+)[.)]\s+(.*\S)\s*$")
BACKTICK = re.compile(r"`([^`]+)`")
COMMAND_VERBS = re.compile(r"^(python3?|node|pnpm|npx|dsh|git|curl|bash|sh|uv|npm)\b")
SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{16,}"),
    re.compile(r"ghp_[A-Za-z0-9]{16,}"),
    re.compile(r"AKIA[0-9A-Z]{12,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._\-]{16,}"),
    re.compile(r"\b[0-9a-f]{32,}\b"),
]


def redact(value):
    if isinstance(value, str):
        for pattern in SECRET_PATTERNS:
            value = pattern.sub("[REDACTED]", value)
        return value
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, dict):
        return {key: redact(item) for key, item in value.items()}
    return value


def split_frontmatter(text: str) -> tuple[dict[str, str], str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("no frontmatter block")
    body_start = None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            body_start = index + 1
            break
    if body_start is None:
        raise ValueError("frontmatter block is not closed")
    fields: dict[str, str] = {}
    key = None
    for line in lines[1:body_start - 1]:
        match = re.match(r"^([A-Za-z0-9_.-]+):\s*(.*)$", line)
        if match:
            key = match.group(1)
            fields[key] = match.group(2).strip()
        elif key and line.strip():
            fields[key] = (fields[key] + " " + line.strip()).strip()
    for name, value in fields.items():
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            fields[name] = value[1:-1]
    return fields, "\n".join(lines[body_start:])


def collect_steps(body: str) -> list[dict]:
    steps: list[dict] = []
    in_procedure = False
    for line in body.splitlines():
        if line.startswith("#"):
            in_procedure = bool(PROCEDURE_HEADING.match(line))
            continue
        if not in_procedure:
            continue
        match = STEP_LINE.match(line)
        if not match:
            continue
        action = match.group(2).strip()
        command = None
        for span in BACKTICK.findall(action):
            if COMMAND_VERBS.match(span.strip()):
                command = span.strip()
                break
        steps.append({"index": int(match.group(1)), "action": action, "command": command})
    return steps


def find_skill_files(root: Path) -> list[Path]:
    found = []
    for path in sorted(root.rglob("SKILL.md")):
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts[:-1]):
            continue
        found.append(path)
    return found


def relative(root: Path, paths: list[Path]) -> list[str]:
    return sorted(str(path.relative_to(root)).replace("\\", "/") for path in paths)


def feature_scan(root: Path, frontmatter: dict[str, str], skills: list[dict]) -> dict:
    files = [path for path in sorted(root.rglob("*"))
             if path.is_file() and not any(part in SKIP_DIRS for part in path.relative_to(root).parts)]
    named = lambda name: [path for path in files if name in path.relative_to(root).parts[:-1]]  # noqa: E731
    hooks = [path for path in files if path.name == "hooks.json"]
    settings = [path for path in files if path.name == "settings.json"]
    for path in settings:
        try:
            if '"hooks"' in path.read_text(encoding="utf-8", errors="ignore"):
                hooks.append(path)
        except OSError:
            continue
    mcp = [path for path in files if path.name == ".mcp.json"]
    for path in files:
        if path.name in {"mcp.json", "mcp_config.json"}:
            mcp.append(path)
    commands = [path for path in files
                if ".claude" in path.parts and "commands" in path.parts and path.suffix == ".md"]
    subagents = [path for path in files if "agents" in path.relative_to(root).parts[:-1] and path.suffix == ".md"]
    return {
        "scripts": relative(root, named("scripts")),
        "references": relative(root, named("references")),
        "assets": relative(root, named("assets")),
        "templates": relative(root, named("templates")),
        "slash_commands": relative(root, commands),
        "hooks": relative(root, hooks),
        "mcp_servers": relative(root, mcp),
        "subagents": relative(root, subagents),
        "tests": relative(root, [path for path in files if "tests" in path.relative_to(root).parts[:-1]
                                 or "evals" in path.relative_to(root).parts[:-1]]),
        "allowed_tools": frontmatter.get("allowed-tools") or frontmatter.get("allowedTools") or "",
        "model_pin": frontmatter.get("model") or "",
        "pack": len(skills) > 1,
        "skill_body": [skill["path"] for skill in skills],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inventory a skill directory into IR JSON.")
    parser.add_argument("source", help="directory that holds one or more SKILL.md files")
    parser.add_argument("--out", required=True, help="path of the IR JSON file")
    args = parser.parse_args(argv)

    root = Path(args.source).resolve()
    if not root.is_dir():
        print(f"inventory: {root} is not a directory", file=sys.stderr)
        return 2
    skill_files = find_skill_files(root)
    if not skill_files:
        print(f"inventory: no SKILL.md under {root}", file=sys.stderr)
        return 2

    skills = []
    frontmatter: dict[str, str] = {}
    for path in skill_files:
        try:
            fields, body = split_frontmatter(path.read_text(encoding="utf-8", errors="ignore"))
        except ValueError as error:
            print(f"inventory: {path}: {error}", file=sys.stderr)
            return 2
        if not frontmatter:
            frontmatter = fields
        slug = fields.get("name") or path.parent.name
        skills.append({
            "slug": slug,
            "path": str(path.relative_to(root)).replace("\\", "/"),
            "description": fields.get("description", ""),
            "steps": collect_steps(body),
        })

    ir = {
        "root": str(root),
        "skills": redact(skills),
        "features": redact(feature_scan(root, frontmatter, skills)),
        "frontmatter": redact(frontmatter),
    }
    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(ir, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"skills": len(skills), "features": {key: len(value) if isinstance(value, list) else value
                                                          for key, value in ir["features"].items()}}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())