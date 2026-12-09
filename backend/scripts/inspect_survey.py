"""Dev tool: inspect the Phase 1 survey workbook (no files are written).

Usage:

    .venv\\Scripts\\python scripts\\inspect_survey.py

The workbook path is found by globbing the repository root so no
space-containing path has to travel through the Windows shell.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    files = sorted(ROOT.glob("*Survey*.xlsx")) or sorted(ROOT.glob("*.xlsx"))
    if not files:
        print(f"No .xlsx found in {ROOT}")
        return
    path = files[0]
    print(f"WORKBOOK: {path.name}")

    sheets = pd.read_excel(path, sheet_name=None)
    for name, frame in sheets.items():
        print("=" * 78)
        print(f"SHEET: {name!r}  shape={frame.shape}")
        for column in frame.columns:
            series = frame[column]
            samples = [
                str(value)[:60].replace("\n", " ")
                for value in series.dropna().unique()[:2]
            ]
            print(
                f"- {column!r}\n"
                f"    non_null={series.notna().sum()}/{len(series)} "
                f"dtype={series.dtype} sample={samples}"
            )


if __name__ == "__main__":
    main()
