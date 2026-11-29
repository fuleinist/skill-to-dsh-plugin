---
name: skill-to-dsh-plugin
description: "Convert Agent Skills into DSH plugins with a parity report."
version: 0.3.1
author: fuleinist
license: MIT
metadata:
  hermes:
    tags: [dsh, skills, plugins, conversion, parity]
    related_skills: [thread-to-skill, hermes-agent]
---

# Skill to DSH plugin

Use this skill when a skill must reach a DeepSeek Harness (DSH) user. The source can be a local directory, a git repository, a raw URL, an archive, an npm package, a skill pack, or pasted text. The output is a DSH plugin package, a parity report, and a set of gate results.

DSH already loads a `SKILL.md` from three roots: `.dsh/skills`, `$DSH_HOME/skills`, and `~/.agents/skills`. A plugin is not the default target. Run the decision gate before you write code.

## When to Use

- A skill written for another harness must run inside DSH.
- A skill needs a typed tool, a slash command, or an event hook, not just text.
- A skill set must ship as one installable unit.
- Someone asks what a skill can do on DSH, and which features survive the move.

Do not use it to install a plain instruction skill. DSH reads those already; copy the
directory into `$DSH_HOME/skills` and stop.

## Setup

Set one variable for the commands below. Point it at the directory that holds this `SKILL.md`.

```bash
SKILL_DIR="/path/to/skill-to-dsh-plugin"
```

Work in a directory outside the skill, for example `~/dsh-conversions/pdf-audit`.

The helpers find DSH in this order: `dsh` on `PATH`, `--checkout <path>`, `$DSH_SOURCE`, a search upward from the working directory, then `npx`.

## Portability

The toolkit carries no machine path. A fresh clone must run on another host with no edit. This is a standing rule for every published version of the toolkit.

- Resolve DSH at run time. `scripts/dsh_paths.py` holds the search order, so pass `--checkout` instead of editing a constant.
- Resolve the runtime version at run time: `dsh --version`, a checkout manifest, or the installed profile package. Stop with an error when all three miss. A hardcoded fallback version writes a wrong `engines.dsh` into every package and blocks the next install.
- Build `typeRoots` from directories that exist on the host, and write `types: ["node"]` only when node types resolve.
- Keep placeholders in docs: `$SKILL_DIR`, `~/dsh-conversions/<name>`.
- Before a public push, grep the tree for the account name, the home directory, and absolute drive paths. Fix every match, then clone into a new directory and run the suite from the clone. A tree that passes in place can still fail in a clone.

This skill ships as a public repository at `github.com/fuleinist/skill-to-dsh-plugin`. Patch the local copy first, run the suite, then commit and push. An edit that stays local leaves the published clone stale, and the next session may load either one. The publish checklist — scrub, line endings, repo creation, outside-in verification, art licensing — is in `references/publishing.md`.

## Procedure

1. **Name the source.** Accept a path, a URL, a git repo, an archive, an npm name, or `-` for pasted text.
2. **Search for an existing plugin first.** Run `dsh plugin --profile web list`. Report a match and stop.
3. **Acquire.** Run `python "$SKILL_DIR/scripts/fetch_skill.py" <source> --out <work>/q`. Read `<work>/q/safety.json`. Stop and ask the user when `requires_review` is true.
4. **Inventory.** Run `python "$SKILL_DIR/scripts/inventory_skill.py" <work>/q/src --out <work>/ir.json`. Read the JSON. Fix a missed feature before you continue.
5. **Report parity.** Run `python "$SKILL_DIR/scripts/parity_report.py" <work>/ir.json --out <work>/parity.json`. Read the table. Replace a default verdict when the source shows otherwise. Give a reason for every `dropped` row.
6. **Apply the decision gate.** Read the table below. Stop when the answer is "keep as a skill".
7. **Write the tool text.** Name the tool after the action, in one short sentence. Give each parameter a type and a description. A parameter with no description fails review.
8. **Scaffold.** Run `python "$SKILL_DIR/scripts/scaffold_plugin.py" <work>/ir.json --form <form> --out <work>/<slug>-plugin --provenance <work>/q/provenance.json`.
9. **Fill the body.** Replace the `TODO` comment with the real call. Call an asset script through `node:child_process`, or read an asset file. Do not paste the procedure back as a comment.
10. **Copy the parity file.** Run `cp <work>/parity.json <work>/<slug>-plugin/parity.json`. Gate F reads it there.
11. **Validate.** Run `python "$SKILL_DIR/scripts/validate_plugin.py" <work>/<slug>-plugin`. Fix the first failing gate and rerun. Do not report success with a failing gate.
12. **Install, on request only.** Run `dsh plugin --profile <name> add link:<abs-path>`. Restart `dsh web`. A bundle install needs a restart, and a patch overlay does not.
13. **Report.** Write the form, the parity table, the gate lines, the install command, and the uninstall command into the reply. Name the `cordis.patch.yml` line that a manual uninstall must clear.

## Decision gate

Stop at the first match.

| Source profile | Target form |
|---|---|
| Text only, with no scripts, commands, or hooks | No plugin. Keep the skill, or copy it into `$DSH_HOME/skills`. |
| Scripts that a program can run with typed inputs | `tool` |
| Slash commands | `command` |
| A reaction to a session event | `hook` |
| Two or more skills in one source | `pack` |
| Distribution of skill text as one unit | `bundled-skill` |
| A visible panel or a browser half | `client` (this skill refuses it) |

## Verdicts

Each detected feature gets one verdict.

| Verdict | Meaning |
|---|---|
| `native` | DSH has the same mechanism. The plugin declares it. |
| `carried` | The file moves into the package as an asset. |
| `rewired` | The behaviour moves onto a DSH seam, with new code. |
| `emulated` | The result is close, and the behaviour differs. |
| `dropped` | DSH has no seam. The reason is mandatory. |

The full map is in `references/parity-map.md`.

## Gates

| Gate | Proves |
|---|---|
| A | The manifest holds every required field. |
| B | The patch names the package. |
| C | `tsc` builds `lib/index.js`. |
| D | `--dump-config --patch` shows the plugin id. |
| E | A booted `dsh web` loads the plugin with no activation warning. |
| F | Each parity row names one of the five verdicts, and each `dropped` row has a reason. |

Default set is `ABCDF`. Run gate E with `--gates E --wait 40`. No local DSH means `unvalidated`, with exit 3. Details are in `references/validation-gates.md`.

## Pitfalls

- **DSH loads the skill already.** A plugin that only re-ships the text adds work and no capability. Let the decision gate decline that case.
- **An out-of-tree plugin cannot resolve `@deepseek-ai/*`.** Node walks up from the plugin path. Point `node_modules` at `$DSH_HOME/profiles/node_modules`. `scaffold_plugin.py` does this.
- **`ctx.commands` and `session/created` need their module import.** Import a type from `@deepseek-ai/dsh-commands` or `@deepseek-ai/dsh-session`. Without it, `tsc` reports the property as absent.
- **`module: NodeNext` rejects `moduleResolution: Bundler`.** Use `ESNext` with `Bundler`. Do not add `baseUrl`, which TypeScript 6 marks deprecated.
- **`@types/node` is absent from the profile closure.** Add the checkout to `typeRoots`, or `import 'node:fs'` fails to type.
- **`dsh plugin remove` leaves the patch line in place.** Clear the `insert` line by hand and restart `dsh web`.
- **A git source with no commit SHA is not reproducible.** Pin the SHA in `provenance.json`, and refuse a floating ref.
- **A copied skill keeps its own license.** Keep `LICENSE` and `ATTRIBUTION.md` in the package. Never relicense third-party text.
- **An untrusted script stays untrusted after the scan.** The safety pass reports patterns. It does not prove the script is safe. Ask the user before you copy a flagged script.
- **Two copies of one template file ship a stale twin.** Keep `tsconfig.json.tmpl` and no plain `tsconfig.json` in `_shared/`. The scaffolder copies every file, substitutes the known tokens, then renames the `.tmpl`. A plain twin keeps unresolved `{{...}}` and can win the copy order.
- **The `patch` tool writes CRLF into an LF repo.** One patched file then shows every line as changed and hides the real edit. Normalise to LF with a byte replace before the commit, and amend rather than add a second commit. Skip binary files: a global replace over `__pycache__/*.pyc` corrupts the bytecode.

## Layout

```
scripts/fetch_skill.py      source -> quarantine, provenance, safety
scripts/inventory_skill.py  SKILL.md -> IR JSON with features and steps
scripts/parity_report.py    IR -> verdict rows, form choice
scripts/scaffold_plugin.py  IR + form -> plugin package
scripts/validate_plugin.py  gates A to F against a local DSH
scripts/dsh_paths.py        DSH home, checkout, version, tsc lookup
templates/_shared/          manifest, patch, tsconfig template
templates/<form>/src/       the plugin body per form
tests/                      unittest suite for the helpers
```

Run the suite with `python -m unittest discover -s "$SKILL_DIR/tests"`.

## Mirror of thread-to-skill

This skill follows the shape of `thread-to-skill`, with one added stage.

| thread-to-skill | This skill |
|---|---|
| `t2s search` | `dsh plugin --profile web list` |
| `t2s ingest` | `fetch_skill.py` |
| `t2s distill` | `inventory_skill.py`, then `scaffold_plugin.py` |
| no equivalent | `parity_report.py` |
| `t2s validate` | `validate_plugin.py` |
| `t2s install` | `dsh plugin --profile <name> add` |
| `t2s feedback` | the report, plus the rollback line |