"""Renders the photographic solar-panel picture used in the SolarScope opening.

Run:  python scripts/make_splash_image.py   (needs numpy and opencv-python)
It writes public/splash/solar-panel.jpg. To use a real photograph instead, put any
portrait JPG at that path (about 900 x 1600) and the opening will use it.
The picture is a physically-motivated render: perspective-warped cells with bus
bars, an aluminium frame, Fresnel reflection of a sunrise sky on the glass, depth of
field, film grain and vignette.
"""
import sys
from pathlib import Path

import cv2
import numpy as np

W, H = 900, 1600
SS = 2                      # supersampling
rng = np.random.default_rng(7)


def smooth_noise(h, w, scale, seed):
    r = np.random.default_rng(seed)
    small = r.random((max(2, h // scale), max(2, w // scale))).astype(np.float32)
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC)


def fbm(h, w, base, octaves, seed):
    out = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        out += amp * smooth_noise(h, w, max(2, base // (2 ** o)), seed + o)
        tot += amp
        amp *= 0.5
    return out / tot


# ---------- flat texture of the panel array (top-down) ----------
CELL = 110
COLS, ROWS = 6, 10
FR = 46                      # frame width
GAP = 22                     # gap between neighbouring panels
PW, PH = COLS * CELL + 2 * FR, ROWS * CELL + 2 * FR
TW, TH = 2 * PW + GAP, 2 * PH + GAP
tex = np.zeros((TH, TW, 3), np.float32)
tex[:] = (0.035, 0.04, 0.05)  # dark rails / background between panels (BGR 0-1)


def panel(ox, oy):
    # aluminium frame with brushed texture and a bevel
    fr = np.zeros((PH, PW, 3), np.float32)
    base = 0.62 + 0.18 * (np.linspace(0, 1, PW)[None, :] * 0.4 + np.linspace(0, 1, PH)[:, None] * 0.2)
    brush = smooth_noise(PH, PW, 3, 5) * 0.08
    for c in range(3):
        fr[:, :, c] = base + brush
    fr[:, :, 0] *= 1.02
    tex[oy:oy + PH, ox:ox + PW] = fr
    # glass area: very dark blue-black backsheet
    g0y, g0x = oy + FR, ox + FR
    tex[g0y:g0y + ROWS * CELL, g0x:g0x + COLS * CELL] = (0.11, 0.07, 0.04)
    # bevel: dark inner lip then bright edge
    cv2.rectangle(tex, (ox + 3, oy + 3), (ox + PW - 4, oy + PH - 4), (0.95, 0.95, 0.96), 3)
    cv2.rectangle(tex, (g0x - 5, g0y - 5), (g0x + COLS * CELL + 4, g0y + ROWS * CELL + 4), (0.12, 0.12, 0.13), 5)
    cv2.rectangle(tex, (g0x - 9, g0y - 9), (g0x + COLS * CELL + 8, g0y + ROWS * CELL + 8), (0.9, 0.9, 0.92), 2)
    cut = int(CELL * 0.17)
    for j in range(ROWS):
        for i in range(COLS):
            x0 = g0x + i * CELL + 7
            y0 = g0y + j * CELL + 7
            x1 = x0 + CELL - 14
            y1 = y0 + CELL - 14
            pts = np.array([[x0 + cut, y0], [x1 - cut, y0], [x1, y0 + cut], [x1, y1 - cut],
                            [x1 - cut, y1], [x0 + cut, y1], [x0, y1 - cut], [x0, y0 + cut]], np.int32)
            tone = 0.92 + 0.16 * rng.random()
            col = (0.30 * tone, 0.16 * tone, 0.07 * tone)  # BGR: deep blue
            cv2.fillPoly(tex, [pts], col)
            # cell body detail: very fine vertical "fingers" and a soft inner gradient
            cell = tex[y0:y1, x0:x1]
            mask = np.zeros(cell.shape[:2], np.uint8)
            cv2.fillPoly(mask, [pts - np.array([x0, y0])], 255)
            fingers = (np.arange(cell.shape[0])[:, None] % 5 == 0).astype(np.float32) * 0.05
            tint = np.linspace(0.0, 0.06, cell.shape[1])[None, :]
            cell += ((fingers + tint)[:, :, None] * np.array([1.0, 0.7, 0.4], np.float32)) * (mask[:, :, None] > 0)
            # silver bus bars
            for k in (0.25, 0.5, 0.75):
                bx = int(x0 + (x1 - x0) * k)
                cv2.line(tex, (bx, y0 + 2), (bx, y1 - 2), (0.78, 0.76, 0.74), 3)
                cv2.line(tex, (bx + 2, y0 + 2), (bx + 2, y1 - 2), (0.30, 0.26, 0.22), 1)
            # edge highlight
            cv2.polylines(tex, [pts], True, (0.5, 0.3, 0.16), 1)


for oy in (0, PH + GAP):
    for ox in (0, PW + GAP):
        panel(ox, oy)
tex += (smooth_noise(TH, TW, 6, 99) - 0.5)[:, :, None] * 0.03

# ---------- perspective placement on the screen ----------
w, h = W * SS, H * SS
# destination quad (TL, TR, BR, BL) of the whole array, in unit coords of the screen
dst = np.float32([[0.17, 0.205], [0.86, 0.12], [1.30, 0.94], [-0.40, 1.07]]) * np.float32([w, h])
src = np.float32([[0, 0], [TW, 0], [TW, TH], [0, TH]])
Hm = cv2.getPerspectiveTransform(src, dst)
sky_bg = None

# sky: warm sunrise gradient with soft clouds, brightest near the sun (top right)
yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
t = yy / h
sky = np.zeros((h, w, 3), np.float32)
top = np.array([0.55, 0.30, 0.16], np.float32)      # BGR deep blue-violet
mid = np.array([0.35, 0.55, 0.95], np.float32)      # warm orange
bot = np.array([0.55, 0.78, 1.0], np.float32)       # pale gold
k = np.clip(t * 3.0, 0, 1)[:, :, None]
sky = top * (1 - k) + mid * k
k2 = np.clip((t - 0.25) * 3.0, 0, 1)[:, :, None]
sky = sky * (1 - k2) + bot * k2
sun = np.array([0.9 * w, 0.02 * h], np.float32)
d = np.hypot(xx - sun[0], yy - sun[1]) / h
glow = np.exp(-(d * 2.4) ** 2)[:, :, None]
sky += glow * np.array([0.55, 0.85, 1.0], np.float32) * 0.55
clouds = np.clip((fbm(h, w, 260, 5, 3) - 0.5) * 2.4, 0, 1)
sky = sky * (1 - 0.35 * clouds[:, :, None]) + clouds[:, :, None] * np.array([0.7, 0.8, 1.0], np.float32) * 0.35
sky = np.clip(sky, 0, 1.2)

warped = cv2.warpPerspective(tex, Hm, (w, h), flags=cv2.INTER_AREA if False else cv2.INTER_CUBIC,
                             borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
cover = cv2.warpPerspective(np.ones((TH, TW), np.float32), Hm, (w, h), flags=cv2.INTER_LINEAR)
cover = cv2.GaussianBlur(cover, (0, 0), 1.2)[:, :, None]
# plane coordinates per pixel, for reflections
inv = np.linalg.inv(Hm)
pts = np.stack([xx, yy, np.ones_like(xx)], -1) @ inv.T
U = pts[..., 0] / pts[..., 2] / TW
V = pts[..., 1] / pts[..., 2] / TH
inside = ((U > 0) & (U < 1) & (V > 0) & (V < 1)).astype(np.float32)

# glass reflection (Fresnel grows toward the far, grazing end of the array)
graze = np.clip(1.0 - V, 0, 1)
fres = 0.04 + 0.30 * graze ** 2.4
# the glass mirrors the sky: sample the sky flipped vertically and shifted
refl_src = sky[::-1, ::-1]
refl = cv2.GaussianBlur(refl_src, (0, 0), 14)
refl = np.roll(refl, int(0.04 * h), axis=0)
# cloud-like patchy mirror brightness, stretched along the slope
patch = cv2.GaussianBlur(fbm(h, w, 420, 4, 11), (0, 0), 6)
patch = np.clip((patch - 0.35) * 2.2, 0, 1)
refl_gain = (fres * (0.35 + 0.7 * patch))[:, :, None]
glass = warped + refl * refl_gain
# a big soft sun glare on the glass and a long diagonal streak
gx, gy = 0.70 * w, 0.30 * h
dg = np.hypot(xx - gx, yy - gy) / h
glare = np.exp(-(dg * 6.0) ** 2) * 0.16 + np.exp(-(dg * 1.8) ** 2) * 0.07
streak = np.exp(-(((xx - gx) * 0.5 + (yy - gy) * 0.86) / (0.012 * h)) ** 2) * np.exp(-(((xx - gx) * 0.86 - (yy - gy) * 0.5) / (0.55 * h)) ** 2) * 0.12
lightc = np.array([0.80, 0.93, 1.0], np.float32)
glass += (glare + streak)[:, :, None] * lightc * inside[:, :, None]

# dust / fine scratches
dust = (smooth_noise(h, w, 5, 21) - 0.5) * 0.04
glass += dust[:, :, None] * inside[:, :, None]

img = sky * (1 - cover) + glass * cover

# lens: depth of field (sharp in the middle band, softer far and near), bloom, grain, vignette
near_far = np.abs(yy / h - 0.52)
blur_amt = np.clip((near_far - 0.18) * 7.0, 0, 1)[:, :, None]
b_small = cv2.GaussianBlur(img, (0, 0), 2.2 * SS)
b_big = cv2.GaussianBlur(img, (0, 0), 7.0 * SS)
img = img * (1 - blur_amt) + (b_small * (1 - np.clip(blur_amt * 1.6 - 0.6, 0, 1)) + b_big * np.clip(blur_amt * 1.6 - 0.6, 0, 1)) * blur_amt
bright = np.clip(img - 0.85, 0, None)
img += cv2.GaussianBlur(bright, (0, 0), 24 * SS) * 0.6
img = cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA)
yy2, xx2 = np.mgrid[0:H, 0:W].astype(np.float32)
vig = 1 - 0.34 * (((xx2 / W - 0.5) * 1.6) ** 2 + ((yy2 / H - 0.5) * 1.15) ** 2)
img *= np.clip(vig, 0.55, 1)[:, :, None]
grain = rng.normal(0, 0.016, (H, W, 1)).astype(np.float32)
img += grain
# gentle filmic tone curve + warm grade
img = np.clip(img, 0, None)
img = img / (1 + 0.55 * img) * 1.55
img[:, :, 0] *= 0.97
img[:, :, 2] *= 1.04
img = np.clip(img, 0, 1)
out = Path(__file__).resolve().parents[1] / "public" / "splash" / "solar-panel.jpg"
out.parent.mkdir(parents=True, exist_ok=True)
cv2.imwrite(str(out), (img * 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 84])
print("wrote", out, out.stat().st_size // 1024, "KB")
