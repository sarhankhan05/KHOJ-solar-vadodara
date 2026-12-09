"""Set up a project-local Tesseract ``tessdata`` folder.

Copies the English and OSD models from the Tesseract install and downloads
the Gujarati model, so OCR can use them without writing to Program Files.

Usage (from the project root, inside the venv):

    .venv\\Scripts\\python scripts\\setup_tessdata.py
"""

from __future__ import annotations

import shutil
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from billing.bill_ocr import TESSDATA_DIR, find_tesseract  # noqa: E402

GUJARATI_URL = (
    "https://github.com/tesseract-ocr/tessdata/raw/main/guj.traineddata"
)


def main() -> None:
    binary = find_tesseract()
    if binary is None:
        raise SystemExit("Tesseract was not found; install it first.")

    source = Path(binary).parent / "tessdata"
    TESSDATA_DIR.mkdir(parents=True, exist_ok=True)

    for name in ("eng.traineddata", "osd.traineddata"):
        src, dst = source / name, TESSDATA_DIR / name
        if src.is_file() and not dst.is_file():
            shutil.copy2(src, dst)
            print(f"copied   {name}")
        elif dst.is_file():
            print(f"present  {name}")

    target = TESSDATA_DIR / "guj.traineddata"
    if target.is_file():
        print("present  guj.traineddata")
    else:
        print(f"download {GUJARATI_URL}")
        urllib.request.urlretrieve(GUJARATI_URL, target)
        print(f"saved    {target.name} ({target.stat().st_size / 1e6:.1f} MB)")

    print(f"\ntessdata ready at {TESSDATA_DIR}")


if __name__ == "__main__":
    main()
