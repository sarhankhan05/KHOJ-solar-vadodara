"""Build ``config/calibration.json`` from the Phase 1 survey workbook.

Usage (from the project root, inside the venv):

    .venv\\Scripts\\python scripts\\build_calibration.py

The workbook is located by globbing the repository root, so the
space-containing path never has to travel through the Windows shell.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.irradiance import annual_average_psh  # noqa: E402
from survey.calibration import CONFIG_PATH, calibrate  # noqa: E402
from survey.loader import load_survey  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    files = sorted(ROOT.glob("*Survey*.xlsx")) or sorted(ROOT.glob("*.xlsx"))
    if not files:
        raise SystemExit(f"No survey .xlsx found in {ROOT}")
    workbook = files[0]

    survey = load_survey(workbook)
    result = calibrate(survey, psh=annual_average_psh())

    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(
        json.dumps(result.to_dict(), indent=2), encoding="utf-8"
    )

    print(f"Workbook      : {workbook.name}")
    print(f"Sites          : {result.n_sites}")
    print(f"Usable / flagged: {result.n_used} / {result.n_flagged}")
    print(
        f"PR median      : {result.pr_median:.3f} "
        f"(IQR {result.pr_iqr[0]:.3f}-{result.pr_iqr[1]:.3f}, "
        f"95% CI {result.pr_ci95[0]:.3f}-{result.pr_ci95[1]:.3f})"
    )
    print(f"PR default     : {result.pr_default}")
    print(f"Written to     : {CONFIG_PATH}")
    print()
    print(f"{'site':<12} {'kWp':>6} {'age':>5} {'PR_energy':>9} {'PR_snap_T':>9} flags")
    for site in result.sites:
        pr = f"{site.pr_energy:.3f}" if site.pr_energy is not None else "-"
        snap = (
            f"{site.pr_snapshot_temp_corrected:.3f}"
            if site.pr_snapshot_temp_corrected is not None
            else "-"
        )
        print(
            f"{site.site_id:<12} "
            f"{(site.dc_kwp or 0):>6.2f} "
            f"{(site.age_years or 0):>5.1f} "
            f"{pr:>9} {snap:>9} {', '.join(site.flags) or '-'}"
        )


if __name__ == "__main__":
    main()
