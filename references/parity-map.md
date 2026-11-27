# Feature parity map

`scripts/parity_report.py` reads the inventory file and writes one row per detected feature.

## Verdicts

Five words, no others.

- `native`: DSH has the same mechanism. The plugin declares it.
- `carried`: the file moves into the package as an asset, as is.
- `rewired`: the behaviour moves onto a DSH seam, with new code.
- `emulated`: the result is close, and the behaviour differs. The row states the difference.
- `dropped`: DSH has no seam. The row states the reason.

A `dropped` row with an empty reason fails the parity gate with exit 4.

## Default map

| Feature | Detected by | DSH target | Verdict |
|---|---|---|---|
| `skill_body` | `SKILL.md` at the root | `SkillProvider` with `BUNDLED_SKILL_RANK` | `native` |
| `scripts` | a `scripts/` directory | package asset, called through `node:child_process` | `carried` |
| `references` | a `references/` directory | `resourceBase` directory | `carried` |
| `assets` | an `assets/` directory | `resourceBase` directory | `carried` |
| `templates` | a `templates/` directory | `resourceBase` directory | `carried` |
| `slash_commands` | `.claude/commands/*.md` | `ctx.commands.register` with a `CommandDefinition` | `rewired` |
| `hooks` | `hooks.json`, or `settings.json` with a `hooks` key | `@deepseek-ai/dsh-hooks-claude-code` | `native` |
| `mcp_servers` | `.mcp.json`, or an `mcpServers` key | `@deepseek-ai/dsh-mcp-manager` config | `native` |
| `subagents` | `agents/*.md` | `@deepseek-ai/dsh-tool-subagent` | `rewired` |
| `allowed_tools` | `allowed-tools` in frontmatter | `inject` list plus a permission preset | `emulated` |
| `model_pin` | `model:` in frontmatter | profile config, not the plugin | `dropped` |
| `tests` | a `tests/` or `evals/` directory | `vitest` suite in the package | `carried` |
| `pack` | two or more `SKILL.md` files | one package, one provider per skill | `native` |

## Form selection

The script applies these rules in order and stops at the first match.

| Condition | Form |
|---|---|
| `pack` is true | `pack` |
| `slash_commands` is non-empty | `command` |
| `hooks` is non-empty | `hook` |
| `scripts` is non-empty | `tool` |
| nothing else matched | `bundled-skill` |

An `overrides` object in the inventory file replaces any default. An override with `{"form": {"name": "client"}}` exits 5, because this skill does not build the client form.

## Why `emulated` and `dropped` exist

A tool name in a source skill restricts what the model may call. The DSH `inject` list restricts which services a plugin may use. The two are not the same, so the row reads `emulated` and states the difference. A model pin in the source skill has no plugin equivalent, because the profile owns the model. The row reads `dropped` and names that owner.