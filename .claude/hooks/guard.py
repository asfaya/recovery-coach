"""PreToolUse guard: blocks risky actions before they happen.

Claude Code sends the pending tool call as JSON on stdin. Exit code 2 blocks the
call and the message on stderr is shown to the agent so it can change course.

Blocks:
- reading or writing .env files (secrets), except .env.example
- `git add -f/--force` (would commit gitignored files: real health data, notes)
- force pushes
- `git commit --no-verify` (skipping checks)
"""

import json
import re
import sys
from pathlib import PurePath

FILE_TOOLS = {"Read", "Edit", "Write", "MultiEdit", "NotebookEdit"}

ENV_IN_COMMAND = re.compile(r"(^|[\s/\\'\"=])\.env(\.(?!example\b)[\w.-]+)?(?=$|[\s'\";|&)])")
# Flags are matched only on the same line as the git command ([^;&|\n]), so text inside a
# multi-line commit message or heredoc (e.g. a message that mentions --no-verify) is not a match.
BASH_RULES = [
    (
        re.compile(r"\bgit\s+add\b[^;&|\n]*\s(-f|--force)\b"),
        "`git add --force` would commit gitignored files (private data, notes). Fix .gitignore instead.",
    ),
    (
        re.compile(r"\bgit\s+push\b[^;&|\n]*\s(-f|--force|--force-with-lease)\b"),
        "Force push is not allowed. Open a new PR or ask the user.",
    ),
    (re.compile(r"\bgit\s+push\b[^;&|\n]*\s\+\S"), "Force push (+refspec) is not allowed."),
    (
        re.compile(r"\bgit\s+commit\b[^;&|\n]*\s--no-verify\b"),
        "Skipping commit checks is not allowed. Fix the failing check.",
    ),
]


def is_secret_env_file(path: str) -> bool:
    name = PurePath(path.replace("\\", "/")).name
    return name == ".env" or (name.startswith(".env.") and name != ".env.example")


def block(reason: str) -> None:
    print(f"Blocked by project guard: {reason}", file=sys.stderr)
    sys.exit(2)


def main() -> None:
    event = json.load(sys.stdin)
    tool = event.get("tool_name", "")
    tool_input = event.get("tool_input") or {}

    if tool in FILE_TOOLS:
        path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
        if is_secret_env_file(path):
            block(f"{path} may hold secrets. Document variables in .env.example instead.")

    if tool in {"Bash", "PowerShell"}:
        command = tool_input.get("command", "")
        if ENV_IN_COMMAND.search(command):
            block("commands must not touch .env files (secrets).")
        for pattern, reason in BASH_RULES:
            if pattern.search(command):
                block(reason)

    sys.exit(0)


if __name__ == "__main__":
    main()
