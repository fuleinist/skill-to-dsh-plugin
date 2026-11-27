# Validation gates

`scripts/validate_plugin.py` runs six gates. Each gate prints one line, `A: pass` or `A: FAIL - <detail>`.

| Gate | Action | Pass signal |
|---|---|---|
| A. Manifest | parse `package.json` | no missing key |
| B. Patch | parse `cordis.patch.yml` | one `insert` entry, name matches the package |
| C. Build | `tsc -p .` | exit 0, `lib/index.js` exists |
| D. Mount | `dsh web --dump-config --patch cordis.overlay.yml` | the plugin id appears in the tree |
| E. Runtime | boot `dsh web --patch ... --no-open` for N seconds | the app prints its URL, with no activation warning |
| F. Parity | read `parity.json` | each row names one of the five verdicts, each `dropped` row has a reason |

Default set is `ABCDF`. Gate E costs one app boot, so it runs on request: `--gates E --wait 40`.

## How DSH is found

1. `dsh` on `PATH`.
2. `$DSH_SOURCE`, when it holds `pnpm-workspace.yaml` and `apps/cli/package.json`.
3. `--checkout <path>`, which wins over the search.
4. The working directory and its parents, then `$DSH_HOME` and its parents.
5. `npx --yes @deepseek-ai/dsh --version`.

When all five miss, the script prints `unvalidated: no local DSH found` and exits 3. A report must then say `unvalidated`, not `pass`.

## Why the overlay, not an install

`--patch` composes one extra layer for a single run. It writes no profile state, so a rehearsal cannot damage a working install. Gate D and gate E both use `cordis.overlay.yml`, which `scaffold_plugin.py` writes with the absolute path of `src/index.ts`.

An install is a separate, user-approved step.

## Exit codes

- `0`: every chosen gate passed.
- `1`: one gate failed. The JSON block names the failing gate.
- `2`: the plugin directory is absent.
- `3`: no local DSH.

## Measured behaviour

- Gate C needs `node` plus the TypeScript entry point from the checkout. On Windows, `node_modules/.bin/tsc` is a POSIX shell script, and the interpreter fails with `WinError 193`. Run `node <checkout>/node_modules/typescript/bin/tsc` instead.
- Gate E must kill the whole process tree. `pnpm` spawns `node`, and a kill of the parent leaves the child holding the port. The script writes output to a temporary file, kills the tree, then reads the file.
- Gate E reports `port 3080 is busy` when another `dsh web` process holds the port. Stop that process and rerun.
- A headless model turn needs a provider credential. Without one, `dsh headless` prints `MISSING_CREDENTIAL`. Gate E avoids the model, so it still proves activation.