"""Measure how well bill photo OCR + parsing recovers the right numbers.

It draws synthetic MGVCL bills (the two real layouts) with known values, makes
them look like phone photos (tilt, perspective, shadow, blur, noise, JPEG) and
runs the real pipeline on them.

    python scripts/eval_ocr.py            # 24 bills, harder photos
    python scripts/eval_ocr.py --n 40 --seed 3 --clean

Prints how often units, sanctioned load, month and total came out exactly right.
"""

from __future__ import annotations

import argparse
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from billing.bill_ocr import extract_bill_text
from billing.bill_parser import parse_mgvcl_bill_text

FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def _font(size: int, bold=False, mono=False):
    names = (["DejaVuSansMono-Bold.ttf"] if bold else ["DejaVuSansMono.ttf"]) if mono else (
        ["DejaVuSans-Bold.ttf"] if bold else ["DejaVuSans.ttf"])
    for base in (FONT_DIR, Path("C:/Windows/Fonts")):
        for n in names + ["arial.ttf"]:
            if (base / n).is_file():
                return ImageFont.truetype(str(base / n), size)
    return ImageFont.load_default()


def make_values(rng: random.Random) -> dict:
    load = rng.choice([1.0, 2.0, 3.0, 3.3, 4.0, 5.0, 6.0, 7.0, 8.5, 10.0, 12.0])
    units = rng.randint(60, 900)
    m = rng.randint(0, 11)
    return {
        "units": units, "load": load, "month_idx": m, "year": 26,
        "total": round(units * rng.uniform(3.2, 6.8) + 70, 2),
        "consumer": str(rng.randint(10_000_000_000, 99_999_999_999)),
        "meter": "MG" + "".join(rng.choice("ABCDEFGHJKLMNPRSTUVWXYZ0123456789") for _ in range(9)),
    }


def lines_format_a(v) -> list[str]:
    mo = MONTHS[v["month_idx"]].title()
    return [
        "Madhya Gujarat Vij Company Limited",
        "(Detail of Electricity consumption of meter)",
        "TEST CONSUMER",
        f"VILLAGE: Vadodara (M Corp+OG) Month of Bill: {mo},{v['year']}",
        f"Meter Reading From. 01-{mo}-{v['year']} To. 28-{mo.upper()}-{v['year']}",
        f"Consumer No: {v['consumer']} Bill No: 1234 Category S.D Amount",
        f"Meter No: {v['meter']} Tariff: RGPU Ind 4821",
        "Phase MF Meter Status Maximum Demand Lock Ind Lock Meter Charge Code H.P/K.W Ind. Code",
        f"T 1 1.1 S {v['load']}",
        "KWH Reactive Night Sr. No. Bill Details Rupee/Paise",
        "Present Rdg. 0 0 1 Fixed Chg. 70.00",
        f"Difference {v['units']} 0 0 3 Time of Use Chg. 0.00",
        "Generation Meter Generation Peak Peak 10 Fuse/Misc Chg. 0.00",
        "13 Total",
        f"15 Total Rs. (13+14) {v['total']:.2f}",
    ]


def lines_format_b(v) -> list[str]:
    mo = MONTHS[v["month_idx"]]
    mo0 = MONTHS[(v["month_idx"] - 1) % 12]
    return [
        f"E-ELECTRICITY BILL : {mo0}-{mo},{v['year']}",
        "TEST CONSUMER",
        "Bill Date 21-11-2026",
        "LastDate of Payment 01-12-2026",
        "Tariff Meter Code HP/KW Seasonal Days SD",
        f"RGPU F {v['load']:.2f} 0 2467.00",
        f"Customer No: {v['consumer']} Meter No. {v['meter']} 1 Fixed Charges 50.00",
        "Phase Meter Status 2 Energy Charges 0.00",
        f"Total Consumption {v['units']}",
        "Average Consumption 58",
        f"9 Bill Total {v['total']:.2f}",
    ]


def render_page(lines: list[str], rng: random.Random) -> np.ndarray:
    w, h = 1240, 1754
    img = Image.new("L", (w, h), 250)
    d = ImageDraw.Draw(img)
    y = 80
    for i, line in enumerate(lines):
        size = 30 if i < 2 else 25
        d.text((70, y), line, fill=20, font=_font(size, bold=(i < 1)))
        y += 58
        if i % 5 == 4:
            d.line((60, y, w - 60, y), fill=120, width=2)
            y += 18
    return np.array(img)


def photograph(page: np.ndarray, rng: random.Random, hard: bool) -> bytes:
    h, w = page.shape
    out_w = rng.choice([820, 1000, 1280]) if hard else 1240
    scale = out_w / w
    canvas_h, canvas_w = int(h * scale * 1.15), int(w * scale * 1.2)
    bg = np.full((canvas_h, canvas_w), rng.randint(90, 150), np.uint8)
    pad = canvas_w * 0.06
    jx = lambda: rng.uniform(-0.03, 0.03) * canvas_w if hard else 0
    jy = lambda: rng.uniform(-0.02, 0.02) * canvas_h if hard else 0
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = np.float32([
        [pad + jx(), pad + jy()],
        [canvas_w - pad + jx(), pad + jy()],
        [canvas_w - pad + jx(), canvas_h - pad + jy()],
        [pad + jx(), canvas_h - pad + jy()],
    ])
    m = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(page, m, (canvas_w, canvas_h), borderValue=0)
    mask = cv2.warpPerspective(np.full_like(page, 255), m, (canvas_w, canvas_h))
    shot = np.where(mask > 128, warped, bg).astype(np.float32)
    if hard:
        angle = rng.uniform(-4, 4)
        rot = cv2.getRotationMatrix2D((canvas_w / 2, canvas_h / 2), angle, 1.0)
        shot = cv2.warpAffine(shot, rot, (canvas_w, canvas_h), borderValue=float(bg[0, 0]))
        yy, xx = np.mgrid[0:canvas_h, 0:canvas_w].astype(np.float32)
        gx, gy = rng.uniform(-1, 1), rng.uniform(-1, 1)
        light = 1.0 - 0.22 * (0.5 + 0.5 * (gx * (xx / canvas_w - 0.5) + gy * (yy / canvas_h - 0.5)) * 2)
        shot *= np.clip(light, 0.6, 1.05)
        shot = cv2.GaussianBlur(shot, (0, 0), rng.uniform(0.6, 1.4))
        shot += np.random.default_rng(rng.randint(0, 10**6)).normal(0, 4.5, shot.shape)
    shot = np.clip(shot, 0, 255).astype(np.uint8)
    ok, buf = cv2.imencode(".jpg", shot, [cv2.IMWRITE_JPEG_QUALITY, rng.choice([45, 60, 80]) if hard else 90])
    return buf.tobytes()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=24)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--clean", action="store_true", help="no photo degradation")
    ap.add_argument("--show-misses", action="store_true")
    args = ap.parse_args()
    rng = random.Random(args.seed)
    keys = ["units", "load", "month", "total"]
    hits = dict.fromkeys(keys, 0)
    all_ok = 0
    total_time = 0.0
    for i in range(args.n):
        v = make_values(rng)
        fmt_a = rng.random() < 0.5
        lines = lines_format_a(v) if fmt_a else lines_format_b(v)
        jpg = photograph(render_page(lines, rng), rng, hard=not args.clean)
        t0 = time.time()
        try:
            text, conf = extract_bill_text(jpg, "bill.jpg")
            parsed = parse_mgvcl_bill_text(text, conf)
            b = parsed.bill
        except Exception as exc:  # noqa: BLE001
            print(f"#{i} failed: {exc}")
            continue
        total_time += time.time() - t0
        want_month = f"20{v['year']}-{v['month_idx'] + 1:02d}"
        got = {
            "units": b.units_consumed_kwh is not None and abs(b.units_consumed_kwh - v["units"]) < 0.01,
            "load": b.sanctioned_load_kw is not None and abs(b.sanctioned_load_kw - v["load"]) < 0.01,
            "month": b.billing_month == want_month,
            "total": b.total_bill_inr is not None and abs(b.total_bill_inr - v["total"]) < 0.01 if fmt_a or True else True,
        }
        for k in keys:
            hits[k] += got[k]
        good = got["units"] and got["load"]
        all_ok += good
        if args.show_misses and not good:
            print(f"#{i} {'A' if fmt_a else 'B'} want units={v['units']} load={v['load']} | got units={b.units_consumed_kwh} load={b.sanctioned_load_kw} conf={conf}")
    n = args.n
    print(f"\nbills: {n}   units+load both right: {all_ok}/{n} ({100 * all_ok / n:.0f}%)   avg {total_time / n:.1f}s each")
    for k in keys:
        print(f"  {k:6s} {hits[k]:3d}/{n}  {100 * hits[k] / n:.0f}%")


if __name__ == "__main__":
    main()
