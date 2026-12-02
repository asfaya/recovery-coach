"""Tests for the PreToolUse guard hook. Standard library only, so CI needs no installs."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

GUARD = Path(__file__).resolve().parents[2] / ".claude" / "hooks" / "guard.py"


def run_guard(tool_name: str, **tool_input: str) -> int:
    payload = json.dumps({"tool_name": tool_name, "tool_input": tool_input})
    result = subprocess.run([sys.executable, str(GUARD)], input=payload, capture_output=True, text=True)
    return result.returncode


class GuardBlocks(unittest.TestCase):
    def test_reading_env_file(self):
        self.assertEqual(run_guard("Read", file_path=r"C:\repo\.env"), 2)

    def test_writing_env_variant(self):
        self.assertEqual(run_guard("Write", file_path="/repo/apps/api/.env.local"), 2)

    def test_shell_touching_env(self):
        self.assertEqual(run_guard("Bash", command="cp .env.example .env"), 2)

    def test_force_add(self):
        self.assertEqual(run_guard("Bash", command="git add -f notes/glosario.md"), 2)

    def test_force_push(self):
        self.assertEqual(run_guard("Bash", command="git push --force origin main"), 2)

    def test_force_push_refspec(self):
        self.assertEqual(run_guard("Bash", command="git push origin +main"), 2)

    def test_no_verify_commit(self):
        self.assertEqual(run_guard("Bash", command='git commit -m "x" --no-verify'), 2)


class GuardAllows(unittest.TestCase):
    def test_env_example(self):
        self.assertEqual(run_guard("Write", file_path="/repo/.env.example"), 0)

    def test_reading_env_example_in_shell(self):
        self.assertEqual(run_guard("Bash", command="cat .env.example"), 0)

    def test_normal_edit(self):
        self.assertEqual(run_guard("Edit", file_path="/repo/docs/SPEC.md"), 0)

    def test_normal_commit(self):
        self.assertEqual(run_guard("Bash", command='git add . && git commit -m "feat: x"'), 0)

    def test_commit_message_mentioning_a_blocked_flag(self):
        command = "git commit -F - <<'EOF'\nhooks: block --no-verify and --force\nEOF"
        self.assertEqual(run_guard("Bash", command=command), 0)

    def test_word_containing_env(self):
        self.assertEqual(run_guard("Bash", command="grep -r environment src/"), 0)


if __name__ == "__main__":
    unittest.main()
