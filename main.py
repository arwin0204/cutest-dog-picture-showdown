#!/usr/bin/env python3
"""Cutest Dog Picture Showdown — make.fun entry.

Generates one cute puppy portrait, deterministically, with Pillow only.
No network, no downloaded assets, no randomness: every pixel comes from
the drawing code below, so the output is byte-identical on every run.

Run:  python3 main.py            (writes /output/entry.png)
      python3 main.py out.png    (writes to a custom path)
"""

import os
import sys
from PIL import Image, ImageDraw

# ---------------------------------------------------------------------------
# Canvas: draw at 2x and downscale for smooth (anti-aliased) edges.
# ---------------------------------------------------------------------------
S = 2                      # supersample factor
W, H = 1024, 1024          # final size (gate: max 1024x1024)
CW, CH = W * S, H * S      # drawing canvas

# Palette
SKY_TOP = (176, 221, 242)
SKY_MID = (214, 238, 248)
SKY_BOT = (255, 244, 214)
SUN = (255, 214, 90)
SUN_HALO = (255, 236, 160)
CLOUD = (255, 255, 255)
GRASS = (140, 205, 120)
GRASS_DARK = (110, 185, 95)
FUR = (232, 169, 79)       # golden fur
FUR_DARK = (205, 138, 52)  # ear / shading
FUR_LIGHT = (250, 214, 150)
CREAM = (255, 240, 210)    # muzzle / chest
NOSE = (74, 48, 32)
EYE = (58, 36, 24)
TONGUE = (244, 130, 150)
TONGUE_DARK = (226, 96, 120)
BLUSH = (245, 150, 150)
BOW = (228, 72, 90)
BOW_DARK = (198, 48, 68)
STEM = (90, 160, 90)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def ellipse(d, cx, cy, rx, ry, **kw):
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], **kw)


def paste_rotated(base, shape_img, angle, cx, cy):
    """Paste an RGBA layer rotated about its own centre onto base at (cx, cy)."""
    rot = shape_img.rotate(angle, resample=Image.BICUBIC, expand=False)
    base.alpha_composite(rot, (int(cx - rot.width // 2), int(cy - rot.height // 2)))


def draw_ear(size, color, inner):
    """One long floppy ear on its own RGBA layer, pointing down."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = size // 2
    # long drooping ear: tall narrow ellipse
    d.ellipse([c - size * 0.17, size * 0.02, c + size * 0.17, size * 0.98],
              fill=color + (255,))
    d.ellipse([c - size * 0.10, size * 0.14, c + size * 0.10, size * 0.88],
              fill=inner + (255,))
    return img


def draw_paw(size, color, pad_color):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = size // 2
    d.ellipse([c - size * 0.42, size * 0.28, c + size * 0.42, size * 0.86],
              fill=color + (255,))
    # toe beans
    for dx in (-0.22, 0.0, 0.22):
        ellipse(d, c + size * dx, size * 0.60, size * 0.075, size * 0.09,
                fill=pad_color + (255,))
    d.ellipse([c - size * 0.13, size * 0.62, c + size * 0.13, size * 0.82],
              fill=pad_color + (255,))
    return img


def flower(d, cx, cy, r, petal, centre):
    for ang in range(0, 360, 72):
        import math
        px = cx + r * 0.85 * math.cos(math.radians(ang))
        py = cy + r * 0.85 * math.sin(math.radians(ang))
        ellipse(d, px, py, r * 0.55, r * 0.55, fill=petal)
    ellipse(d, cx, cy, r * 0.5, r * 0.5, fill=centre)


def sparkle(d, cx, cy, r, color):
    d.polygon([(cx, cy - r), (cx + r * 0.28, cy - r * 0.28),
               (cx + r, cy), (cx + r * 0.28, cy + r * 0.28),
               (cx, cy + r), (cx - r * 0.28, cy + r * 0.28),
               (cx - r, cy), (cx - r * 0.28, cy - r * 0.28)], fill=color)


def build() -> Image.Image:
    img = Image.new("RGB", (CW, CH))
    d = ImageDraw.Draw(img, "RGBA")

    # --- sky gradient ------------------------------------------------------
    for y in range(CH):
        t = y / CH
        col = lerp(SKY_TOP, SKY_MID, t) if t < 0.55 else lerp(
            SKY_MID, SKY_BOT, (t - 0.55) / 0.45)
        d.line([(0, y), (CW, y)], fill=col)

    # --- sun + halo, top left ----------------------------------------------
    sx, sy, sr = CW * 0.16, CH * 0.15, CW * 0.075
    ellipse(d, sx, sy, sr * 1.22, sr * 1.22, fill=SUN_HALO + (90,))
    # sun rays (outside the disc only)
    import math
    for k in range(12):
        a = math.radians(k * 30)
        x1 = sx + (sr * 1.12) * math.cos(a)
        y1 = sy + (sr * 1.12) * math.sin(a)
        x2 = sx + (sr * 1.42) * math.cos(a)
        y2 = sy + (sr * 1.42) * math.sin(a)
        d.line([(x1, y1), (x2, y2)], fill=SUN, width=int(CW * 0.010))
    ellipse(d, sx, sy, sr, sr, fill=SUN)

    # --- clouds ------------------------------------------------------------
    def cloud(cx, cy, scale):
        for dx, dy, r in [(-1.6, 0.25, 1.0), (-0.6, -0.35, 1.25),
                          (0.5, -0.15, 1.1), (1.5, 0.3, 0.9)]:
            ellipse(d, cx + dx * scale, cy + dy * scale,
                    r * scale, r * scale * 0.72, fill=CLOUD + (235,))
    cloud(CW * 0.72, CH * 0.13, CW * 0.075)
    cloud(CW * 0.38, CH * 0.24, CW * 0.055)
    cloud(CW * 0.88, CH * 0.30, CW * 0.05)

    # --- grass hill ---------------------------------------------------------
    d.ellipse([-CW * 0.25, CH * 0.82, CW * 1.25, CH * 1.35], fill=GRASS)
    d.ellipse([-CW * 0.35, CH * 0.90, CW * 0.45, CH * 1.30], fill=GRASS_DARK)
    # grass blades
    for x in range(0, CW, int(CW * 0.045)):
        d.line([(x, CH * 0.985), (x + CW * 0.008, CH * 0.955)],
               fill=GRASS_DARK, width=int(CW * 0.006))

    # flowers on the grass
    flower(d, CW * 0.12, CH * 0.90, CW * 0.020, (255, 255, 255), (255, 205, 60))
    flower(d, CW * 0.85, CH * 0.93, CW * 0.022, (255, 170, 200), (255, 205, 60))
    flower(d, CW * 0.24, CH * 0.96, CW * 0.018, (255, 255, 255), (255, 205, 60))
    flower(d, CW * 0.68, CH * 0.97, CW * 0.018, (200, 180, 255), (255, 205, 60))

    # --- puppy --------------------------------------------------------------
    cx, cy = CW * 0.5, CH * 0.52          # head centre
    head_rx, head_ry = CW * 0.335, CH * 0.315

    rgba = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rgba)

    # floppy ears (behind the head), hanging down beside the cheeks
    ear = draw_ear(int(CW * 0.42), FUR_DARK, (190, 122, 46))
    paste_rotated(rgba, ear, -14, cx - CW * 0.325, cy - CH * 0.02)
    paste_rotated(rgba, ear, 14, cx + CW * 0.325, cy - CH * 0.02)

    # head
    ellipse(rd, cx, cy, head_rx, head_ry, fill=FUR + (255,))
    # forehead tuft
    rd.polygon([(cx - CW * 0.05, cy - head_ry * 0.98),
                (cx - CW * 0.015, cy - head_ry * 1.14),
                (cx + CW * 0.02, cy - head_ry * 0.98)], fill=FUR + (255,))
    rd.polygon([(cx + CW * 0.02, cy - head_ry * 0.98),
                (cx + CW * 0.06, cy - head_ry * 1.12),
                (cx + CW * 0.09, cy - head_ry * 0.96)], fill=FUR + (255,))

    # cheeks (blush)
    ellipse(rd, cx - CW * 0.20, cy + CH * 0.075, CW * 0.055, CH * 0.032,
            fill=BLUSH + (150,))
    ellipse(rd, cx + CW * 0.20, cy + CH * 0.075, CW * 0.055, CH * 0.032,
            fill=BLUSH + (150,))

    # muzzle
    ellipse(rd, cx, cy + CH * 0.10, CW * 0.155, CH * 0.115, fill=CREAM + (255,))

    # eyes — big, glossy, looking slightly up
    for ex in (cx - CW * 0.135, cx + CW * 0.135):
        ey = cy - CH * 0.055
        ellipse(rd, ex, ey, CW * 0.052, CH * 0.062, fill=EYE + (255,))
        ellipse(rd, ex - CW * 0.018, ey - CH * 0.022, CW * 0.020, CH * 0.024,
                fill=(255, 255, 255, 255))
        ellipse(rd, ex + CW * 0.020, ey + CH * 0.028, CW * 0.008, CH * 0.010,
                fill=(255, 255, 255, 220))
    # happy eye arcs above the eyes
    for ex in (cx - CW * 0.135, cx + CW * 0.135):
        rd.arc([ex - CW * 0.045, cy - CH * 0.135, ex + CW * 0.045,
                cy - CH * 0.055], start=200, end=340,
               fill=FUR_DARK + (255,), width=int(CW * 0.008))

    # nose
    nx, ny = cx, cy + CH * 0.035
    rd.rounded_rectangle([nx - CW * 0.052, ny - CH * 0.026,
                          nx + CW * 0.052, ny + CH * 0.028],
                         radius=int(CW * 0.026), fill=NOSE + (255,))
    ellipse(rd, nx - CW * 0.020, ny - CH * 0.014, CW * 0.011, CH * 0.008,
            fill=(255, 255, 255, 110))

    # mouth + tongue (happy panting smile)
    rd.arc([cx - CW * 0.075, cy + CH * 0.045, cx, cy + CH * 0.135],
           start=10, end=170, fill=NOSE + (255,), width=int(CW * 0.008))
    rd.arc([cx, cy + CH * 0.045, cx + CW * 0.075, cy + CH * 0.135],
           start=10, end=170, fill=NOSE + (255,), width=int(CW * 0.008))
    # tongue hanging out, centre
    rd.rounded_rectangle([cx - CW * 0.038, cy + CH * 0.115,
                          cx + CW * 0.038, cy + CH * 0.205],
                         radius=int(CW * 0.036), fill=TONGUE + (255,))
    rd.line([(cx, cy + CH * 0.125), (cx, cy + CH * 0.185)],
            fill=TONGUE_DARK + (255,), width=int(CW * 0.006))

    # whisker dots on the muzzle
    for dx in (-0.10, -0.06, 0.06, 0.10):
        ellipse(rd, cx + CW * dx, cy + CH * 0.095, CW * 0.004, CH * 0.004,
                fill=(150, 105, 60, 255))

    img = Image.alpha_composite(img.convert("RGBA"), rgba)
    d = ImageDraw.Draw(img, "RGBA")

    # --- red bow on the head -------------------------------------------------
    bx, by = cx + CW * 0.115, cy - head_ry * 0.94
    d.polygon([(bx, by), (bx - CW * 0.075, by - CH * 0.045),
               (bx - CW * 0.075, by + CH * 0.045)], fill=BOW)
    d.polygon([(bx, by), (bx + CW * 0.075, by - CH * 0.045),
               (bx + CW * 0.075, by + CH * 0.045)], fill=BOW)
    ellipse(d, bx, by, CW * 0.020, CH * 0.020, fill=BOW_DARK)
    # bow tails
    d.polygon([(bx - CW * 0.008, by + CH * 0.012),
               (bx - CW * 0.030, by + CH * 0.075),
               (bx - CW * 0.004, by + CH * 0.068)], fill=BOW_DARK)
    d.polygon([(bx + CW * 0.008, by + CH * 0.012),
               (bx + CW * 0.030, by + CH * 0.075),
               (bx + CW * 0.004, by + CH * 0.068)], fill=BOW_DARK)

    # --- paws at the bottom --------------------------------------------------
    paw = draw_paw(int(CW * 0.30), FUR, (235, 175, 120))
    paste_rotated(img, paw, -8, cx - CW * 0.17, CH * 0.925)
    paste_rotated(img, paw, 8, cx + CW * 0.17, CH * 0.925)

    # --- sparkles -------------------------------------------------------------
    sparkle(d, CW * 0.80, CH * 0.42, CW * 0.018, (255, 255, 255, 220))
    sparkle(d, CW * 0.18, CH * 0.55, CW * 0.014, (255, 255, 255, 200))
    sparkle(d, CW * 0.86, CH * 0.62, CW * 0.012, (255, 255, 255, 200))

    # downscale to the final 1024x1024
    return img.convert("RGB").resize((W, H), Image.LANCZOS)


def main(argv):
    out = argv[1] if len(argv) > 1 else "/output/entry.png"
    image = build()
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    image.save(out, "PNG")
    size = os.path.getsize(out)
    print(f"wrote {out}: {image.size[0]}x{image.size[1]} PNG, {size} bytes")
    assert image.size == (W, H), "unexpected size"
    assert size <= 1_048_576, "over the 1 MiB gate"
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
