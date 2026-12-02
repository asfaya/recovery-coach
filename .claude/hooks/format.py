"""PostToolUse formatter: formats the file the agent just wrote.

- .py               -> ruff format + ruff check --fix (if ruff is installed)
- .ts/.tsx/.js/...  -> prettier from apps/web (once the web app exists)

Never blocks: a missing formatter is skipped silently, because in early phases
the toolchains are not installed yet. Lint errors ruff cannot fix are reported
back to the agent as context so it can fix them.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PRETTIER_EXT = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".css", ".json"}


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)


def main() -> None:
    event = json.load(sys.stdin)
    tool_input = event.get("tool_input") or {}
    path = tool_input.get("file_path") or ""
    if not path:
        return
    file = Path(path)
    if not file.exists():
        return

    if file.suffix == ".py":
        venv_ruff = [ROOT / ".venv" / "Scripts" / "ruff.exe", ROOT / ".venv" / "bin" / "ruff"]
        ruff = next((str(p) for p in venv_ruff if p.exists()), None) or shutil.which("ruff")
        if not ruff:
            return
        run([ruff, "format", str(file)])
        result = run([ruff, "check", "--fix", str(file)])
        if result.returncode != 0:
            feedback = {
                "hookSpecificOutput": {
                    "hookEventName": "PostToolUse",
                    "additionalContext": f"ruff found issues in {file.name}:\n{result.stdout[-2000:]}",
                }
            }
            print(json.dumps(feedback))
        return

    if file.suffix in PRETTIER_EXT:
        bin_dir = ROOT / "apps" / "web" / "node_modules" / ".bin"
        prettier = next((p for p in (bin_dir / "prettier.cmd", bin_dir / "prettier") if p.exists()), None)
        if prettier:
            run([str(prettier), "--write", str(file)])


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # a formatter problem must never break the agent's edit
        print(f"format hook skipped: {exc}", file=sys.stderr)
    sys.exit(0)
