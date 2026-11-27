#!/usr/bin/env python3
"""Write a DSH plugin package from an inventory file and a form name."""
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
from dsh_paths import dsh_home, dsh_version, find_checkout  # noqa: E402

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
FORMS = {"tool", "command", "hook", "bundled-skill", "pack"}
TEXT_SUFFIXES = {".ts", ".json", ".yml", ".yaml", ".md", ".tmpl"}


def link_closure(plugin: Path) -> str:
    """Point the plugin at the profile dependency closure so imports resolve."""
    target = dsh_home() / "profiles" / "node_modules"
    link = plugin / "node_modules"
    if link.exists() or link.is_symlink():
        return "exists"
    if not target.is_dir():
        return f"missing:{target}"
    try:
        link.symlink_to(target, target_is_directory=True)
        return "symlink"
    except (OSError, NotImplementedError):
        pass
    if os.name == "nt":
        done = subprocess.run(["cmd.exe", "/c", "mklink", "/J", str(link), str(target)],
                              capture_output=True, text=True)
        return "junction" if done.returncode == 0 else f"failed:{done.stderr.strip()[:80]}"
    return "failed"


def skill_entries(ir: dict) -> str:
    entries = []
    for skill in ir.get("skills", []):
        entries.append(
            "{ name: '%s', description: %s }"
            % (skill["slug"], json.dumps(skill.get("description", "")))
        )
    return ",\n  ".join(entries)


def copy_assets(ir: dict, out: Path) -> list[str]:
    root = Path(ir.get("root", "."))
    copied = []
    for key, folder in (("scripts", "scripts"), ("references", "references"),
                        ("assets", "assets"), ("templates", "templates")):
        for rel in ir.get("features", {}).get(key, []):
            source = root / rel
            if not source.is_file():
                continue
            name = rel.rsplit("/", 1)[-1]
            dest = out / "assets" / folder / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, dest)
            copied.append(str(dest.relative_to(out)).replace("\\", "/"))
    return copied


def copy_skill_bodies(ir: dict, out: Path) -> None:
    root = Path(ir.get("root", "."))
    for skill in ir.get("skills", []):
        source = root / skill["path"]
        if not source.is_file():
            continue
        dest = out / "assets" / "skills" / skill["slug"] / "SKILL.md"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, dest)


def type_tokens(checkout: Path | None) -> dict[str, str]:
    """Build the typeRoots array and the optional node types entry."""
    profile_types = dsh_home() / "profiles" / "node_modules" / "@types"
    roots = [profile_types]
    node_types = (profile_types / "node").is_dir()
    if checkout is not None:
        check_types = checkout / "node_modules" / "@types"
        roots.append(check_types)
        node_types = node_types or (check_types / "node").is_dir()
    return {
        "{{type_roots}}": json.dumps([str(root).replace("\\", "/") for root in roots]),
        "{{types_entry}}": '    "types": ["node"],\n' if node_types else "",
    }


def write_readme(out: Path, data: dict) -> None:
    body = f"""# {data['package']}

Generated from `{data['source']}` by the skill-to-dsh-plugin skill.

Form: `{data['form']}`. Parity report: `parity.md`.

## Build

```bash
pnpm install
pnpm exec tsc -p .
```

## Install

```bash
dsh plugin --profile web add link:{out}
```

Restart `dsh web` after a bundle install.

## Uninstall

```bash
dsh plugin --profile web remove {data['package']}
```

Then clear the matching `insert` line in `$DSH_HOME/profiles/web/cordis.patch.yml`.
"""
    (out / "README.md").write_text(body, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scaffold a DSH plugin from inventory JSON.")
    parser.add_argument("ir", help="inventory JSON file")
    parser.add_argument("--form", required=True, choices=sorted(FORMS | {"client"}))
    parser.add_argument("--out", required=True, help="plugin directory")
    parser.add_argument("--provenance", help="provenance.json from fetch_skill.py")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--no-link", action="store_true", help="skip the profile closure link")
    parser.add_argument("--checkout", help="DSH source checkout (default: search, or $DSH_SOURCE)")
    parser.add_argument("--dsh-version", help="runtime version for engines.dsh")
    args = parser.parse_args(argv)

    if args.form == "client":
        print("scaffold: the client form is not implemented in this skill", file=sys.stderr)
        return 5

    ir = json.loads(Path(args.ir).read_text(encoding="utf-8"))
    slug = ir["skills"][0]["slug"]
    out = Path(args.out).resolve()
    if out.exists() and any(out.iterdir()) and not args.force:
        print(f"scaffold: {out} is not empty, pass --force to replace it", file=sys.stderr)
        return 2
    if out.exists() and args.force:
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)

    checkout = find_checkout(args.checkout)
    version = args.dsh_version or dsh_version(checkout)
    if version is None:
        print("scaffold: cannot read the DSH version. Pass --dsh-version, or set DSH_SOURCE.",
              file=sys.stderr)
        return 2

    package = f"dsh-plugin-{slug}"
    description = ir["skills"][0].get("description", "")
    tokens = {
        "{{name}}": slug,
        "{{package}}": package,
        "{{tool_name}}": re.sub(r"[^a-z0-9]+", "_", slug.lower()),
        "{{tool_description}}": description,
        "{{input_description}}": "value passed to the converted skill",
        "{{skill_name}}": description[:60] or slug,
        "{{skill_description}}": description,
        "{{command_name}}": re.sub(r"[^a-z0-9]+", "-", slug.lower()),
        "{{command_description}}": description,
        "{{skill_entries}}": skill_entries(ir),
        "{{dsh_version}}": version,
        "{{profile_node_modules}}": str(dsh_home() / "profiles" / "node_modules").replace("\\", "/"),
        "{{todo_body}}": "TODO: call the asset script and return its output",
    }
    tokens.update(type_tokens(checkout))

    shutil.copytree(TEMPLATES / "_shared", out, dirs_exist_ok=True)
    shutil.copytree(TEMPLATES / args.form, out, dirs_exist_ok=True, ignore=shutil.ignore_patterns("*.pyc"))

    for path in sorted(out.rglob("*")):
        if not path.is_file() or path.suffix not in TEXT_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8")
        for token, value in tokens.items():
            text = text.replace(token, value)
        if path.suffix == ".tmpl":
            path.with_suffix("").write_text(text, encoding="utf-8")
            path.unlink()
        else:
            path.write_text(text, encoding="utf-8")

    copied = copy_assets(ir, out)
    if args.form in {"bundled-skill", "pack"}:
        copy_skill_bodies(ir, out)

    provenance = {}
    if args.provenance:
        provenance = json.loads(Path(args.provenance).read_text(encoding="utf-8"))
        licence = provenance.get("license")
        if licence and (Path(ir["root"]) / licence).is_file():
            shutil.copy2(Path(ir["root"]) / licence, out / Path(licence).name)
        lines = ["# Attribution", "",
                 f"- Source: `{provenance.get('source', 'unknown')}`",
                 f"- Kind: `{provenance.get('kind', 'unknown')}`",
                 f"- Resolved ref: `{provenance.get('resolved_ref') or 'none'}`",
                 f"- Licence: `{licence or 'not declared'}`", ""]
        (out / "ATTRIBUTION.md").write_text("\n".join(lines), encoding="utf-8")

    (out / "cordis.overlay.yml").write_text(
        "- insert:\n    - id: %s\n      name: '%s'\n" % (slug, (out / "src" / "index.ts").as_posix()),
        encoding="utf-8")

    link_state = "skipped" if args.no_link else link_closure(out)
    write_readme(out, {"package": package, "form": args.form,
                       "source": provenance.get("source", ir.get("root", "unknown"))})
    print(json.dumps({"package": package, "form": args.form, "out": str(out),
                      "dsh_version": version, "checkout": str(checkout) if checkout else None,
                      "assets": copied, "closure_link": link_state}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
