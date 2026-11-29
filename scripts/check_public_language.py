"""Check public tracked text and commit messages for Arabic-script characters."""

import re
import subprocess
import sys
from pathlib import Path


SCRIPT = re.compile(
    r"[\u0600-\u06ff\u0750-\u077f\u0870-\u08ff\ufb50-\ufdff\ufe70-\ufefc"
    r"\U00010ec0-\U00010eff\U0001ee00-\U0001eeff]"
)
ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    found = False
    for name in filter(None, tracked):
        path = ROOT / name
        if path.is_symlink() or not path.is_file():
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(content.splitlines(), 1):
            if SCRIPT.search(line):
                print(f"{name}:{number}: Arabic-script text in a tracked file", file=sys.stderr)
                found = True

    log = subprocess.check_output(["git", "log", "-z", "--format=%H%x00%B", "HEAD"], cwd=ROOT)
    records = log.decode().removesuffix("\0").split("\0")
    for revision, message in zip(records[::2], records[1::2], strict=True):
        if SCRIPT.search(message):
            print(f"{revision}: Arabic-script text in a commit message", file=sys.stderr)
            found = True
    if not found:
        print("Public tracked text and reachable commit messages passed the language check.")
    return int(found)


if __name__ == "__main__":
    raise SystemExit(main())
