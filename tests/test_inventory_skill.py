import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "inventory_skill.py"

SKILL_MD = """---
name: demo-skill
description: "Audit PDF metadata. Use when a PDF has stale XMP fields."
allowed-tools: [Bash, Read]
---

# Demo

## Procedure

1. Run `python scripts/audit.py <file>`.
2. Read the report.
"""


def run(args):
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True, cwd=str(ROOT))


class InventoryTest(unittest.TestCase):
    def test_detects_frontmatter_steps_and_features(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "demo-skill"
            (root / "scripts").mkdir(parents=True)
            (root / ".claude" / "commands").mkdir(parents=True)
            (root / "SKILL.md").write_text(SKILL_MD, encoding="utf-8")
            (root / "scripts" / "audit.py").write_text("print('ok')\n", encoding="utf-8")
            (root / ".claude" / "commands" / "audit.md").write_text("# /audit\n", encoding="utf-8")
            out = Path(tmp) / "ir.json"
            result = run([str(root), "--out", str(out)])
            self.assertEqual(result.returncode, 0, result.stderr)
            ir = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(ir["skills"][0]["slug"], "demo-skill")
            self.assertEqual(ir["skills"][0]["steps"][0]["command"], "python scripts/audit.py <file>")
            self.assertEqual(ir["features"]["slash_commands"], [".claude/commands/audit.md"])
            self.assertEqual(ir["features"]["mcp_servers"], [])
            self.assertEqual(ir["frontmatter"]["allowed-tools"], "[Bash, Read]")

    def test_detects_pack_of_two_skills(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("alpha", "beta"):
                folder = root / name
                folder.mkdir()
                (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {name} skill\n---\n\n# {name}\n",
                                                 encoding="utf-8")
            out = root / "ir.json"
            result = run([str(root), "--out", str(out)])
            self.assertEqual(result.returncode, 0, result.stderr)
            ir = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(len(ir["skills"]), 2)
            self.assertTrue(ir["features"]["pack"])

    def test_missing_skill_md_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run([tmp, "--out", str(Path(tmp) / "ir.json")])
            self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()