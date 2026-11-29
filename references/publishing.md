# Publishing the toolkit as a public repo

Applies when the skill itself goes public, not when a converted plugin does. Every
step below was run end to end before it earned a place here.

## 1. Scrub before the first commit

Grep the tree for four things: the account name, the home directory, absolute drive
paths, and any pinned runtime version.

```bash
grep -rn "<account>\|Users\\\\<user>\|G:/\|C:/Users" . --include=*.py --include=*.md --include=*.json --include=*.ts
```

Replace each hit with a resolved value or a placeholder. Absolute paths belong in a
flag or an environment variable, not in a constant with a fallback. After the push,
run the same grep against the remote: `git grep -n -I "<pattern>" origin/main`. A
working tree that reads clean can still commit a copy the tree had already deleted.

## 2. Normalise line endings

The `patch` tool writes CRLF. On a repo that is LF, one patched file shows every line
as changed and buries the real edit.

```python
for p in repo.rglob("*"):
    if p.is_file() and p.suffix != ".png":
        p.write_bytes(p.read_bytes().replace(b"\r\n", b"\n"))
```

Never run that sweep over binary files. A global replace over `__pycache__/*.pyc`
corrupts the bytecode and the next import fails. Delete the caches first, then
normalise, then amend the commit so the history stays at one.

## 3. Create the repo

```bash
git init -b main
# commit with the noreply identity so no private mail leaks into the log
git -c user.name="<account>" -c user.email="<id>+<account>@users.noreply.github.com" commit -m "..."
gh repo create <account>/<name> --public --source . --remote origin --push \
  --description "..."
gh api -X PUT repos/<account>/<name>/topics -f names[]=deepseek -f names[]=dsh
```

`gh repo view --json visibility,defaultBranchRef,url` confirms the result. Topics
come back from `gh api repos/<account>/<name>/topics --jq '.names'`; the PUT can
answer an empty body, so read the topics back rather than trusting the write.

## 4. Prove it from the outside

1. Raw asset URLs: fetch `raw.githubusercontent.com/<account>/<name>/main/<path>` and
   require 200 plus an image content type.
2. Rendered README: load the repo page and assert the image element is
   `complete` with `naturalWidth > 0` and the width the markdown asked for.
3. Fresh clone into a directory that is not the source: run the test suite there and
   run one real command from it. A suite that passes in place can fail in a clone.

## 5. Art and licensing

- **Do not ship third-party character art.** Community renditions of the DeepSeek
  whale (鲸鱼娘 / 大肥鱼) are licensed CC BY-NC-SA 4.0 by their authors: attribution,
  no commercial use, share-alike. The mark is also a trademark. That is incompatible
  with an MIT repo and with any claim of "no copyright".
- **Ship original art under CC0.** Keep the dedication in `assets/LICENSE` so the code
  licence stays MIT, and name the split in the README's licence line.
- **State non-affiliation** when the mascot echoes a vendor's mark, and say the
  mascot is not the vendor's logo. One sentence under the intro is enough.
- **Do not feed community art in as an init image.** A text prompt that describes a
  generic character (whale hood, fluke, chibi proportions) keeps the output an
  original work; an image-to-image pass over someone else's character does not.
- **Check the art can be seen by a browser at 180 px** before you wire it in. A sprite
  that only reads at 512 is not a logo.
