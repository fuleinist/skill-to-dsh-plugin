import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "parity_report.py"

IR = {
    "root": "/src/demo",
    "skills": [{"slug": "demo-skill", "description": "Audit PDF metadata."}],
    "features": {
        "skill_body": ["SKILL.md"],
        "scripts": ["scripts/audit.py"],
        "slash_commands": [],
        "mcp_servers": [],
        "hooks": [],
        "subagents": [],
        "references": [],
        "allowed_tools": "[Bash, Read]",
        "pack": False,
    },
}


def run(ir, out):
    path = out.parent / "ir.json"
    path.write_text(json.dumps(ir), encoding="utf-8")
    return subprocess.run([sys.executable, str(SCRIPT), str(path), "--out", str(out)],
                          capture_output=True, text=True, cwd=str(ROOT))


class ParityReportTest(unittest.TestCase):
    def test_marks_every_detected_feature(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "parity.json"
            result = run(IR, out)
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(out.read_text(encoding="utf-8"))
            kinds = {row["feature"] for row in data["rows"]}
            self.assertIn("scripts", kinds)
            self.assertIn("allowed_tools", kinds)
            self.assertNotIn("mcp_servers", kinds)
            self.assertTrue(all(row["verdict"] in
                                {"native", "carried", "rewired", "emulated", "dropped"}
                                for row in data["rows"]))
            self.assertEqual(data["form"]["name"], "tool")

    def test_command_feature_wins_over_scripts(self):
        with tempfile.TemporaryDirectory() as tmp:
            ir = json.loads(json.dumps(IR))
            ir["features"]["slash_commands"] = [".claude/commands/audit.md"]
            out = Path(tmp) / "parity.json"
            result = run(ir, out)
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data["form"]["name"], "command")
            self.assertEqual("rewired", next(row["verdict"] for row in data["rows"]
                                             if row["feature"] == "slash_commands"))

    def test_dropped_without_reason_exits_four(self):
        with tempfile.TemporaryDirectory() as tmp:
            ir = json.loads(json.dumps(IR))
            ir["overrides"] = {"model_pin": {"verdict": "dropped", "reason": ""}}
            ir["features"]["model_pin"] = "claude-sonnet"
            out = Path(tmp) / "parity.json"
            result = run(ir, out)
            self.assertEqual(result.returncode, 4)

    def test_client_form_exits_five(self):
        with tempfile.TemporaryDirectory() as tmp:
            ir = json.loads(json.dumps(IR))
            ir["overrides"] = {"form": {"name": "client", "reason": "a panel is needed"}}
            out = Path(tmp) / "parity.json"
            result = run(ir, out)
            self.assertEqual(result.returncode, 5)


if __name__ == "__main__":
    unittest.main()