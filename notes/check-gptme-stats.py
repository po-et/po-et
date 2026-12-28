"""Check gptme-util's JSON output on a quiet day. Uses only synthetic logs."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path


def check(exe, root, label, expected, *options):
    env = {
        "PATH": os.environ.get("PATH", os.defpath),
        "HOME": str(root),
        "GPTME_LOGS_HOME": str(root / "logs"),
        "GPTME_TELEMETRY_ENABLED": "false",
        "NO_COLOR": "1",
    }
    for key in ("CONFIG", "CACHE", "DATA", "STATE"):
        env[f"XDG_{key}_HOME"] = str(root / key.lower())
    try:
        result = subprocess.run(
            [exe, "chats", "stats", "--json", *options],
            env=env,
            cwd=root,
            text=True,
            encoding="utf-8",
            capture_output=True,
            timeout=60,
        )
    except (OSError, UnicodeError, subprocess.TimeoutExpired) as exc:
        print(f"FAIL {label}: {type(exc).__name__}", file=sys.stderr)
        return False
    if result.returncode:
        print(f"FAIL {label}: CLI exit {result.returncode}", file=sys.stderr)
        return False
    try:
        row = json.loads(result.stdout)
    except json.JSONDecodeError:
        print(f"FAIL {label}: exit 0, invalid JSON", file=sys.stderr)
        return False
    if not isinstance(row, dict) or any(
        type(row.get(key)) is not int or row[key] != expected
        for key in ("total_conversations", "total_messages")
    ):
        print(f"FAIL {label}: incorrect or missing counts", file=sys.stderr)
        return False
    print(f"PASS {label}: conversations={expected}, messages={expected}")
    return True


def main():
    exe = shutil.which("gptme-util")
    if not exe:
        print("gptme-util must be on PATH", file=sys.stderr)
        return 2
    exe = os.path.abspath(exe)
    root = Path(tempfile.mkdtemp(prefix="stats-check-")).resolve()
    print(f"Synthetic workspace: {root}", file=sys.stderr)
    results = [check(exe, root, "empty history", 0)]
    old = datetime.now(timezone.utc) - timedelta(days=10)
    chat = root / "logs" / "example" / "conversation.jsonl"
    chat.parent.mkdir(parents=True, exist_ok=True)
    message = {"role": "user", "content": "Plan next week", "timestamp": old.isoformat()}
    chat.write_text(json.dumps(message) + "\n", encoding="utf-8")
    # The CLI uses the log's modification time to select conversations.
    os.utime(chat, (old.timestamp(), old.timestamp()))
    results.append(check(exe, root, "unfiltered history", 1))
    results.append(check(exe, root, "quiet day", 0, "--since", "1d"))
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
