# skill-to-dsh-plugin

[English](README.md) | [简体中文](README.zh-CN.md)

<p align="center">
  <img src="assets/whale-girl-16bit.png" alt="16-bit whale-girl mascot" width="180">
</p>

Convert an Agent Skill into a DeepSeek Harness (DSH) plugin. The source can be a local directory, a git repository, a raw URL, an archive, an npm package, a skill pack, or pasted text.

The toolkit reads the skill, maps each feature onto a DSH seam, writes a plugin package, and proves that DSH loads it.

Not affiliated with DeepSeek. The mascot is original art, not the DeepSeek logo.

## What it does

1. **Acquire.** Copy the source into a quarantine directory. Record provenance and a safety report.
2. **Inventory.** Parse `SKILL.md` into JSON. Detect scripts, references, slash commands, hooks, MCP servers, subagents, and tool permissions.
3. **Report parity.** Give each detected feature one verdict: `native`, `carried`, `rewired`, `emulated`, or `dropped`.
4. **Scaffold.** Write the plugin package from a template for the chosen form.
5. **Validate.** Run six gates against a local DSH install.

## Requirements

- Python 3.11 or later. The helpers use the standard library only.
- A DSH install: `dsh` on `PATH`, or a source checkout, or `npx`.
- Node and pnpm for the build gate.
- TypeScript. The build gate reads it from a DSH checkout, or from `PATH`.

## Install

Copy the directory into your skills root, then load it by name.

```bash
git clone https://github.com/fuleinist/skill-to-dsh-plugin.git \
  ~/.dsh/skills/skill-to-dsh-plugin
```

The same directory works as a Hermes skill:

```bash
git clone https://github.com/fuleinist/skill-to-dsh-plugin.git \
  "$HOME/AppData/Local/hermes/skills/autonomous-ai-agents/skill-to-dsh-plugin"
```

## Quick start

```bash
SKILL_DIR="$HOME/.dsh/skills/skill-to-dsh-plugin"
WORK="$HOME/dsh-conversions/pdf-audit"

python "$SKILL_DIR/scripts/fetch_skill.py" <source> --out "$WORK/q"
python "$SKILL_DIR/scripts/inventory_skill.py" "$WORK/q/src" --out "$WORK/ir.json"
python "$SKILL_DIR/scripts/parity_report.py" "$WORK/ir.json" --out "$WORK/parity.json"
python "$SKILL_DIR/scripts/scaffold_plugin.py" "$WORK/ir.json" \
  --form tool --out "$WORK/plugin" --provenance "$WORK/q/provenance.json"
cp "$WORK/parity.json" "$WORK/plugin/parity.json"
python "$SKILL_DIR/scripts/validate_plugin.py" "$WORK/plugin"
```

Read `parity.md` before you fill the plugin body. It names every feature that lost behaviour.

## Forms

| Form | Use |
|---|---|
| `tool` | The source runs scripts with typed inputs. |
| `command` | The source defines slash commands. |
| `hook` | The source reacts to a session event. |
| `bundled-skill` | The source ships skill text as one unit. |
| `pack` | The source holds two or more skills. |

The `client` form is not implemented.

## Gates

| Gate | Proves |
|---|---|
| A | The manifest holds every required field. |
| B | The patch names the package. |
| C | `tsc` builds `lib/index.js`. |
| D | `--dump-config --patch` shows the plugin id. |
| E | A booted `dsh web` loads the plugin with no activation warning. |
| F | Every parity verdict is one of the five, and every `dropped` row has a reason. |

Gate A, B, C, D, and F run by default. Gate E boots the app, so run it with `--gates E --wait 40`.

No local DSH gives exit 3 and the line `unvalidated: no local DSH found`. Treat that as unproven, not as a pass.

## How DSH is found

The helpers try these in order.

1. `dsh` on `PATH`.
2. `--checkout <path>`.
3. `$DSH_SOURCE`.
4. The working directory and its parents, then `$DSH_HOME` and its parents.
5. `npx --yes @deepseek-ai/dsh`.

## Verified

Measured on 2026-11-27 against `dsh-v0.2.3-alpha.2`, commit `4b399c39a6`.

| Test | Result |
|---|---|
| Unit tests | 14 pass |
| Forms | 5 of 5 build and mount |
| Gate D | 5 of 5 forms |
| Gate E | 2 of 5 forms, app booted with no activation warning |
| Foreign fixture | 7 parity rows, form `command` |
| Source kinds | local directory, archive, stdin. Git, raw URL, and npm need a network test |

## Safety

Treat a skill from an unknown source as untrusted input. `fetch_skill.py` reports six patterns: a pipe from `curl` to a shell, `base64 -d` next to `eval`, `rm -rf /`, a read of `~/.ssh` or `~/.aws`, an env exfil, and an obfuscated blob.

The scan reports. It does not prove a script is safe. The toolkit never runs an acquired file.

## Layout

```
SKILL.md                    the procedure an agent follows
references/                 source forms, parity map, plugin forms, manifest, gates
scripts/fetch_skill.py      source -> quarantine, provenance, safety
scripts/inventory_skill.py  SKILL.md -> IR JSON
scripts/parity_report.py    IR -> verdicts and form choice
scripts/scaffold_plugin.py  IR + form -> plugin package
scripts/validate_plugin.py  gates A to F
scripts/dsh_paths.py        DSH home, checkout, version, tsc lookup
templates/_shared/          manifest, patch, tsconfig template
templates/<form>/src/       the plugin body per form
assets/whale-girl-16bit.png the logo used at the top
assets/whale-girl.svg       an earlier hand-drawn variant
tests/                      unittest suite
```

## Test

```bash
python -m unittest discover -s tests
```

## Mascot

The logo at the top is `assets/whale-girl-16bit.png`. It starts as a local Krea2 render, then a 128 px palette pass with 24 colours. `assets/whale-girl-16bit-128.png` holds the raw sprite.

The design follows the community 大肥鱼 whale-girl motif. The original character belongs to 上善无形 and carries the CC BY-NC-SA 4.0 license. Treat this file as non-commercial and keep the attribution.

`assets/whale-girl.svg` is an earlier hand-drawn variant. The author dedicates that file to the public domain under CC0 1.0.

Neither file is the DeepSeek logo. The repository is not affiliated with DeepSeek.

## License

MIT covers the code. The mascot files carry the terms in `assets/LICENSE`.
