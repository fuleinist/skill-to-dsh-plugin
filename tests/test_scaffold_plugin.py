import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "scaffold_plugin.py"

IR = {
    "root": "",
    "skills": [{"slug": "demo-skill", "path": "SKILL.md", "description": "Audit PDF metadata.", "steps": []}],
    "features": {"skill_body": ["SKILL.md"], "scripts": [], "references": [], "pack": False},
}


def run(args):
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True, cwd=str(ROOT))


class ScaffoldTest(unittest.TestCase):
    def make_source(self, work: Path) -> Path:
        source = work / "src"
        (source / "scripts").mkdir(parents=True)
        (source / "SKILL.md").write_text("---\nname: demo-skill\n---\n\n# Demo\n", encoding="utf-8")
        (source / "scripts" / "audit.py").write_text("print('ok')\n", encoding="utf-8")
        return source

    def test_tool_form_writes_manifest_entry_and_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            source = self.make_source(work)
            ir = json.loads(json.dumps(IR))
            ir["root"] = str(source)
            ir["features"]["scripts"] = ["scripts/audit.py"]
            ir_path = work / "ir.json"
            ir_path.write_text(json.dumps(ir), encoding="utf-8")
            out = work / "plugin"
            result = run([str(ir_path), "--form", "tool", "--out", str(out), "--no-link", "--dsh-version", "0.2.3-alpha.2"])
            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads((out / "package.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["name"], "dsh-plugin-demo-skill")
            self.assertEqual(manifest["dsh"]["bundle"]["patch"], "./cordis.patch.yml")
            entry = (out / "src" / "index.ts").read_text(encoding="utf-8")
            self.assertIn("defineTool", entry)
            self.assertTrue((out / "assets" / "scripts" / "audit.py").is_file())
            self.assertTrue((out / "cordis.overlay.yml").is_file())
            config = (out / "tsconfig.json").read_text(encoding="utf-8")
            self.assertNotIn("{{", config)

    def test_bundled_skill_form_copies_the_body(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            source = self.make_source(work)
            ir = json.loads(json.dumps(IR))
            ir["root"] = str(source)
            ir_path = work / "ir.json"
            ir_path.write_text(json.dumps(ir), encoding="utf-8")
            out = work / "plugin"
            result = run([str(ir_path), "--form", "bundled-skill", "--out", str(out), "--no-link", "--dsh-version", "0.2.3-alpha.2"])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((out / "assets" / "skills" / "demo-skill" / "SKILL.md").is_file())

    def test_non_empty_out_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            source = self.make_source(work)
            ir = json.loads(json.dumps(IR))
            ir["root"] = str(source)
            ir_path = work / "ir.json"
            ir_path.write_text(json.dumps(ir), encoding="utf-8")
            out = work / "plugin"
            out.mkdir()
            (out / "keep.txt").write_text("x", encoding="utf-8")
            result = run([str(ir_path), "--form", "tool", "--out", str(out), "--no-link", "--dsh-version", "0.2.3-alpha.2"])
            self.assertEqual(result.returncode, 2)

    def test_client_form_exits_five(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            ir_path = work / "ir.json"
            ir_path.write_text(json.dumps(IR), encoding="utf-8")
            result = run([str(ir_path), "--form", "client", "--out", str(work / "p")])
            self.assertEqual(result.returncode, 5)


if __name__ == "__main__":
    unittest.main()