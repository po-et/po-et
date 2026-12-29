"""GitHub Actions adapter. Keep the comparison rules in the standalone CLI."""

import os
import subprocess
import sys
from pathlib import Path


def capture(variable):
    workspace = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
    path = Path(os.environ[variable])
    if path.is_absolute():
        raise ValueError
    path = (workspace / path).resolve(strict=True)
    if workspace not in path.parents or not path.is_file():
        raise ValueError
    return path


def compare():
    mode = os.environ.get("WIRE_MODE")
    tool = os.environ.get("WIRE_TOOL", "")
    if mode == "arguments" and tool.strip():
        options = ["--tool=" + tool]
    elif mode in ("calls", "json") and not tool:
        options = ["--calls"] if mode == "calls" else []
    else:
        print("ERROR check mode and tool name", file=sys.stderr)
        return 2

    try:
        expected = capture("WIRE_EXPECTED")
        received = capture("WIRE_RECEIVED")
    except (KeyError, OSError, RuntimeError, ValueError):
        print("ERROR use two regular files in the workspace", file=sys.stderr)
        return 2

    cli = Path(__file__).resolve().parents[1] / "notes" / "mcp-wire-check.py"
    return subprocess.run(
        [sys.executable, "-I", "-B", cli, *options, "--", expected, received],
        check=False,
    ).returncode


if __name__ == "__main__":
    code = compare()
    outcome = {0: "match", 1: "different"}.get(code, "invalid")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as outputs:
        print(f"result={outcome}", file=outputs)
    sys.exit(code)
