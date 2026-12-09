"""Run selected ui-ux-pro-max searches and print them together.

The skill CLI lives on a space-free path but its query arguments need
quoting, which this Windows shell mangles. Hard-coding the searches here
keeps everything as Python string arguments instead of shell tokens.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SEARCH = Path(r"D:\.opencode\skills\ui-ux-pro-max\scripts\search.py")

QUERIES: list[tuple[str, list[str]]] = [
    (
        "design system",
        [
            "solar energy calculator dashboard for homeowners clean trustworthy",
            "--design-system",
            "-p",
            "Vadodara Solar Sizer",
            "-f",
            "markdown",
        ],
    ),
    (
        "ux: forms and accessibility",
        ["form wizard accessibility mobile", "--domain", "ux", "-n", "10"],
    ),
    (
        "charts: energy and payback",
        ["energy savings payback dashboard", "--domain", "chart", "-n", "8"],
    ),
]


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    for title, args in QUERIES:
        print("=" * 78)
        print(f"SEARCH: {title}")
        print("=" * 78)
        subprocess.run([sys.executable, str(SEARCH), *args], check=False)


if __name__ == "__main__":
    main()
