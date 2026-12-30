"""Fail when a tracked text file holds a non-ASCII byte."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main() -> int:
    listed = subprocess.run(["git", "ls-files", "-z"], capture_output=True, check=True).stdout
    bad = []
    for name in listed.decode().split("\0"):
        if (
            name
            and not name.endswith(".png")
            and any(byte > 127 for byte in Path(name).read_bytes())
        ):
            bad.append(name)
    for name in bad:
        print(f"non-ASCII bytes: {name}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
