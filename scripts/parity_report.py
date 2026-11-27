#!/usr/bin/env python3
"""Turn detected features into a verdict table for a skill-to-plugin conversion.

Verdict vocabulary: native, carried, rewired, emulated, dropped.
Exit 4 when a dropped row has no reason. Exit 5 for the out-of-scope client form.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# feature key -> (DSH target, default verdict, default reason)
FEATURES: dict[str, tuple[str, str, str]] = {
    "skill_body": ("SkillProvider with BUNDLED_SKILL_RANK", "native", "the provider serves the SKILL.md body unchanged"),
    "scripts": ("package asset run through node:child_process", "carried", "the script files move into assets/"),
    "references": ("resourceBase directory in the provider", "carried", "reference files move into assets/"),
    "assets": ("resourceBase directory in the provider", "carried", "asset files move into assets/"),
    "templates": ("resourceBase directory in the provider", "carried", "template files move into assets/"),
    "slash_commands": ("ctx.commands.register with a CommandDefinition", "rewired", "each command file becomes a registered command"),
    "hooks": ("@deepseek-ai/dsh-hooks-claude-code", "native", "the bridge runs the same hook file on DSH seams"),
    "mcp_servers": ("@deepseek-ai/dsh-mcp-manager config", "native", "the same server entry is declared to the manager"),
    "subagents": ("@deepseek-ai/dsh-tool-subagent", "rewired", "agent files become subagent definitions in code"),
    "allowed_tools": ("inject list plus a permission preset", "emulated", "the inject list gates services, not individual tool names"),
    "model_pin": ("profile config, not the plugin", "dropped", "the runtime reads the model from profile config"),
    "tests": ("vitest suite in the package", "carried", "the evaluator files move into the package"),
    "pack": ("one package with one provider per skill", "native", "each skill in the pack becomes a provider entry"),
}

VERDICTS = {"native", "carried", "rewired", "emulated", "dropped"}


def detected(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (list, tuple, dict)):
        return len(value) > 0
    return bool(str(value).strip())


def pick_form(features: dict) -> tuple[str, str]:
    if detected(features.get("pack")):
        return "pack", "the source holds two or more SKILL.md files"
    if detected(features.get("slash_commands")):
        return "command", "the source registers slash commands"
    if detected(features.get("hooks")):
        return "hook", "the source reacts to session events through a hook file"
    if detected(features.get("scripts")):
        return "tool", "the source runs scripts with typed inputs"
    return "bundled-skill", "the source ships skill text that needs distribution"


def build_rows(ir: dict) -> list[dict]:
    features = ir.get("features", {})
    overrides = ir.get("overrides", {})
    rows = []
    for key, (target, verdict, reason) in FEATURES.items():
        if not detected(features.get(key)):
            continue
        override = overrides.get(key, {})
        row = {
            "feature": key,
            "verdict": override.get("verdict", verdict),
            "target": override.get("target", target),
            "reason": override.get("reason", reason),
            "paths": features.get(key) if isinstance(features.get(key), list) else [],
        }
        if override.get("verdict") == "dropped" and "reason" not in override:
            row["reason"] = ""
        rows.append(row)
    return rows


def render_markdown(rows: list[dict], form: dict) -> str:
    lines = ["| Feature | Verdict | DSH target | Reason |", "|---|---|---|---|"]
    for row in rows:
        lines.append(f"| `{row['feature']}` | {row['verdict']} | {row['target']} | {row['reason'] or 'MISSING'} |")
    lines += ["", f"Form: `{form['name']}` ({form['reason']})."]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Report feature parity for a skill conversion.")
    parser.add_argument("ir", help="inventory JSON file")
    parser.add_argument("--out", required=True, help="path of the parity JSON file")
    args = parser.parse_args(argv)

    ir_path = Path(args.ir).resolve()
    ir = json.loads(ir_path.read_text(encoding="utf-8"))
    rows = build_rows(ir)
    override_form = ir.get("overrides", {}).get("form", {}).get("name")
    name, reason = pick_form(ir.get("features", {}))
    if override_form:
        name, reason = override_form, ir["overrides"]["form"].get("reason", "set by an override")
    form = {"name": name, "reason": reason}
    coverage = {}
    for row in rows:
        coverage[row["verdict"]] = coverage.get(row["verdict"], 0) + 1
    report = {"rows": rows, "coverage": coverage, "form": form}

    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    out.with_suffix(".md").write_text(render_markdown(rows, form), encoding="utf-8")
    print(render_markdown(rows, form))

    bad = [row["feature"] for row in rows if row["verdict"] not in VERDICTS]
    blank = [row["feature"] for row in rows if row["verdict"] == "dropped" and not row["reason"].strip()]
    if bad or blank:
        print(f"parity: fix these rows: unknown verdict {bad}, dropped without reason {blank}", file=sys.stderr)
        return 4
    if name == "client":
        print("parity: the client form is out of scope for this skill", file=sys.stderr)
        return 5
    return 0


if __name__ == "__main__":
    raise SystemExit(main())