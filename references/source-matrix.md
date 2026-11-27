# Source matrix

`scripts/fetch_skill.py` copies any supported source into a quarantine directory. It reads the source and writes two files. It never runs a file from the source.

| Source form | Example | How the script acquires it | Failure mode |
|---|---|---|---|
| Local directory | `C:/Users/me/skills/x` | `shutil.copytree` | Exit 2, "no such file or directory" |
| Local skill pack | a directory with three `SKILL.md` files | walk, and keep every match | Exit 2 when no `SKILL.md` exists |
| Git repository | `https://github.com/owner/repo` | `git clone --depth 1` | Exit 2 when `rev-parse HEAD` returns nothing |
| Git subtree | `https://github.com/owner/repo#main:skills/x` | clone, then copy the subpath | Exit 2 when the subpath is absent |
| Raw URL | `https://raw.example/skills/x/SKILL.md` | `urllib.request` | Exit 2 on a 4xx or 5xx reply |
| Archive | `pack.zip`, `pack.tar.gz` | `zipfile` or `tarfile` | Exit 2 on a corrupt archive |
| npm package | `npm:@scope/pkg` | `npm pack`, then unpack the tarball | Exit 2 when `npm pack` writes no tarball |
| Pasted text | `-` with the text on stdin | write to `SKILL.md` or `input.txt` | Exit 2 on empty input |

## Provenance

`provenance.json` holds six fields.

- `source`: the exact argument the caller passed.
- `kind`: the classified form.
- `resolved_ref`: the git commit SHA. It is `null` for every other form.
- `fetched_at`: an ISO timestamp in UTC.
- `sha256`: one hash per file, keyed by relative path.
- `license`: the path of a `LICENSE` or `COPYING` file, or `null`.

A git source with no commit SHA stops the run. A floating branch makes the plugin unreproducible.

## Safety

`safety.json` holds one finding per matched pattern, plus a `requires_review` flag.

- `curl-pipe-shell`: a pipe from `curl` or `wget` into a shell.
- `base64-eval`: a `base64 -d` next to `eval`.
- `root-delete`: `rm -rf /`.
- `credential-read`: a read of `~/.ssh` or `~/.aws`.
- `env-exfil`: an outbound call that carries an environment variable.
- `obfuscated-blob`: a quoted string longer than 200 characters.

A finding does not block the run. It stops the copy into the plugin, and the skill asks the user first.