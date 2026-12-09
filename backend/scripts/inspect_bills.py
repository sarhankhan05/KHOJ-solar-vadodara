"""Dev tool: inspect real MGVCL bills and measure parser/OCR coverage.

Usage (from the project root, inside the venv):

    python scripts/inspect_bills.py --folder "D:\KHOJ Project\Bills" --kind pdf --limit 5
    python scripts/inspect_bills.py --folder "D:\KHOJ Project\Bills" --kind image --limit 3

Bills contain personal data: this script only prints locally and writes
nothing. Do not commit real bills.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from billing.bill_ocr import extract_pdf_text, ocr_image  # noqa: E402
from billing.bill_parser import parse_mgvcl_bill_text  # noqa: E402

PDF_SUFFIXES = {".pdf"}
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}


def _summary(path: Path, text: str, confidence: float | None, text_chars: int = 1800) -> None:
    parsed = parse_mgvcl_bill_text(text, confidence)
    bill = parsed.bill
    print("=" * 78)
    print(f"FILE: {path.name}")
    print(f"OCR confidence: {confidence if confidence is None else round(confidence, 3)}")
    print(f"TEXT LENGTH: {len(text)}")
    print(
        "PARSED: "
        f"units={bill.units_consumed_kwh}, load={bill.sanctioned_load_kw}, "
        f"month={bill.billing_month}, fixed={bill.fixed_charges_inr}, "
        f"fpppa={bill.fpppa_inr}, duty={bill.electricity_duty_inr}, "
        f"total={bill.total_bill_inr}"
    )
    print(f"OVERALL CONFIDENCE: {parsed.overall_confidence:.2f}")
    for issue in parsed.issues:
        print(f"  [{issue.severity}] {issue.field}: {issue.message}")
    print("-" * 78)
    print(text[:text_chars])
    print()


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", required=True)
    parser.add_argument("--kind", choices=("pdf", "image"), default="pdf")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--skip", type=int, default=0)
    parser.add_argument("--text-chars", type=int, default=1800)
    parser.add_argument("--lang", default="eng")
    args = parser.parse_args()

    folder = Path(args.folder)
    suffixes = PDF_SUFFIXES if args.kind == "pdf" else IMAGE_SUFFIXES
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in suffixes)
    for path in files[args.skip : args.skip + args.limit]:
        try:
            if args.kind == "pdf":
                text, confidence = extract_pdf_text(path), None
            else:
                text, confidence = ocr_image(path.read_bytes(), lang=args.lang)
        except Exception as exc:  # noqa: BLE001 - dev tool
            print(f"SKIP {path.name}: {exc}")
            continue
        _summary(path, text, confidence, args.text_chars)


if __name__ == "__main__":
    main()
