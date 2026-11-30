#!/usr/bin/env python3
"""Cutest Dog Picture Showdown — make.fun entry.

Draws one cute golden puppy portrait, fully procedurally, using only the
Python standard library. No third-party packages, no network, no downloaded
assets, no randomness: every pixel comes from the rasterizer below, so the
output is byte-identical on every run.

Run:  python3 main.py            (writes /output/entry.png)
      python3 main.py out.png    (writes to a custom path)
"""

import math
import os
import struct
import sys
import zlib

W, H = 1024, 1024

# Palette.
SKY_TOP = (176, 221, 242)
SKY_MID = (214, 238, 248)
SKY_BOT = (255, 244, 214)
SUN = (255, 214, 90)
SUN_HALO = (255, 236, 160)
CLOUD = (255, 255, 255)
GRASS = (140, 205, 120)
GRASS_DARK = (110, 185, 95)
FUR = (232, 169, 79)
FUR_DARK = (205, 138, 52)
FUR_INNER = (190, 122, 46)
FUR_LIGHT = (250, 214, 150)
CREAM = (255, 240, 210)
NOSE = (74, 48, 32)
EYE = (58, 36, 24)
TONGUE = (244, 130, 150)
TONGUE_DARK = (226, 96, 120)
BLUSH = (245, 150, 150)
BOW = (228, 72, 90)
BOW_DARK = (198, 48, 68)
PAD = (235, 175, 120)
WHITE = (255, 255, 255)
YELLOW = (255, 205, 60)


def lerp(a, b, t):
    return (int(a[0] + (b[0] - a[0]) * t),
            int(a[1] + (b[1] - a[1]) * t),
            int(a[2] + (b[2] - a[2]) * t))


class Canvas:
    """A plain RGB pixel buffer with scanline fill primitives."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.buf = bytearray(w * h * 3)

    def _blend(self, off, color, alpha):
        buf = self.buf
        inv = 255 - alpha
        buf[off] = (color[0] * alpha + buf[off] * inv) // 255
        buf[off + 1] = (color[1] * alpha + buf[off + 1] * inv) // 255
        buf[off + 2] = (color[2] * alpha + buf[off + 2] * inv) // 255

    def px(self, x, y, color, alpha=255):
        x = int(x)
        y = int(y)
        if 0 <= x < self.w and 0 <= y < self.h:
            off = (y * self.w + x) * 3
            if alpha >= 255:
                self.buf[off:off + 3] = bytes(color)
            else:
                self._blend(off, color, alpha)

    def hline(self, x0, x1, y, color, alpha=255):
        y = int(y)
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        if alpha >= 255:
            off = (y * self.w + x0) * 3
            self.buf[off:off + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)
        else:
            for x in range(x0, x1 + 1):
                self._blend((y * self.w + x) * 3, color, alpha)

    def rect(self, x0, y0, x1, y1, color, alpha=255):
        for y in range(max(0, int(y0)), min(self.h, int(y1) + 1)):
            self.hline(x0, x1, y, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        rx = float(rx)
        ry = float(ry)
        if rx <= 0 or ry <= 0:
            return
        y0 = max(0, int(math.ceil(cy - ry)))
        y1 = min(self.h - 1, int(math.floor(cy + ry)))
        for y in range(y0, y1 + 1):
            dy = (y - cy) / ry
            rem = 1.0 - dy * dy
            if rem < 0:
                continue
            dx = rx * math.sqrt(rem)
            self.hline(cx - dx, cx + dx, y, color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def polygon(self, pts, color, alpha=255):
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        y0 = max(0, int(math.ceil(min(ys))))
        y1 = min(self.h - 1, int(math.floor(max(ys))))
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= y < y2p) or (y2p <= y < y1p):
                    if y2p != y1p:
                        xs.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.hline(xs[k], xs[k + 1], y, color, alpha)

    def rotated_ellipse(self, cx, cy, rx, ry, angle_deg, color, alpha=255):
        """Filled ellipse rotated by angle_deg, via its outline polygon."""
        a = math.radians(angle_deg)
        ca, sa = math.cos(a), math.sin(a)
        pts = []
        steps = 36
        for i in range(steps):
            t = 2.0 * math.pi * i / steps
            ex = rx * math.cos(t)
            ey = ry * math.sin(t)
            pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
        self.polygon(pts, color, alpha)

    def line(self, x1, y1, x2, y2, width, color, alpha=255):
        dx = x2 - x1
        dy = y2 - y1
        dist = math.hypot(dx, dy)
        steps = max(1, int(dist))
        r = max(1.0, width / 2.0)
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + dx * t, y1 + dy * t, r, color, alpha)

    def arc(self, cx, cy, rx, ry, start_deg, end_deg, width, color, alpha=255):
        span = end_deg - start_deg
        steps = max(4, int(abs(span) / 6))
        r = max(1.0, width / 2.0)
        for i in range(steps + 1):
            t = math.radians(start_deg + span * i / steps)
            self.circle(cx + rx * math.cos(t), cy + ry * math.sin(t),
                        r, color, alpha)

    def rounded_rect(self, x0, y0, x1, y1, r, color, alpha=255):
        r = min(r, (x1 - x0) / 2.0, (y1 - y0) / 2.0)
        self.rect(x0, y0 + r, x1, y1 - r, color, alpha)
        self.rect(x0 + r, y0, x1 - r, y1, color, alpha)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, color, alpha)


def flower(cv, cx, cy, r, petal, centre):
    for k in range(5):
        a = math.radians(k * 72)
        cv.circle(cx + r * 0.85 * math.cos(a), cy + r * 0.85 * math.sin(a),
                  r * 0.55, petal)
    cv.circle(cx, cy, r * 0.5, centre)


def sparkle(cv, cx, cy, r, color, alpha=220):
    pts = []
    for k in range(8):
        a = math.radians(k * 45)
        rr = r if k % 2 == 0 else r * 0.28
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    cv.polygon(pts, color, alpha)


def cloud(cv, cx, cy, scale):
    for dx, dy, rr in ((-1.6, 0.25, 1.0), (-0.6, -0.35, 1.25),
                       (0.5, -0.15, 1.1), (1.5, 0.3, 0.9)):
        cv.ellipse(cx + dx * scale, cy + dy * scale,
                   rr * scale, rr * scale * 0.72, CLOUD, 235)


def build():
    cv = Canvas(W, H)

    # Sky gradient, one row at a time.
    for y in range(H):
        t = y / H
        if t < 0.55:
            col = lerp(SKY_TOP, SKY_MID, t / 0.55)
        else:
            col = lerp(SKY_MID, SKY_BOT, (t - 0.55) / 0.45)
        off = y * W * 3
        cv.buf[off:off + W * 3] = bytes(col) * W

    # Sun with halo and rays, top left.
    sx, sy, sr = 164.0, 154.0, 77.0
    cv.circle(sx, sy, sr * 1.22, SUN_HALO, 90)
    for k in range(12):
        a = math.radians(k * 30)
        cv.line(sx + sr * 1.12 * math.cos(a), sy + sr * 1.12 * math.sin(a),
                sx + sr * 1.42 * math.cos(a), sy + sr * 1.42 * math.sin(a),
                10, SUN)
    cv.circle(sx, sy, sr, SUN)

    # Clouds.
    cloud(cv, 737, 133, 77)
    cloud(cv, 389, 246, 56)
    cloud(cv, 901, 307, 51)

    # Grass hill.
    cv.ellipse(512, 1111, 768, 271, GRASS)
    cv.ellipse(51, 1126, 409, 205, GRASS_DARK)
    for x in range(0, W, 46):
        cv.line(x, 1009, x + 8, 978, 6, GRASS_DARK)

    # Flowers on the grass.
    flower(cv, 123, 922, 20, WHITE, YELLOW)
    flower(cv, 870, 952, 22, (255, 170, 200), YELLOW)
    flower(cv, 246, 983, 18, WHITE, YELLOW)
    flower(cv, 696, 993, 18, (200, 180, 255), YELLOW)

    # Puppy.
    cx, cy = 512.0, 532.0
    head_rx, head_ry = 343.0, 322.0

    # Long floppy ears behind the head, hanging beside the cheeks.
    cv.rotated_ellipse(179, 511, 73, 206, -14, FUR_DARK)
    cv.rotated_ellipse(179, 515, 43, 159, -14, FUR_INNER)
    cv.rotated_ellipse(845, 511, 73, 206, 14, FUR_DARK)
    cv.rotated_ellipse(845, 515, 43, 159, 14, FUR_INNER)
    # Soft shading along the lower inner ear, so the ears read as folded
    # fur rather than flat shapes.
    cv.rotated_ellipse(196, 620, 30, 96, -14, (160, 98, 32), 110)
    cv.rotated_ellipse(828, 620, 30, 96, 14, (160, 98, 32), 110)

    # Head.
    cv.ellipse(cx, cy, head_rx, head_ry, FUR)
    # Forehead tuft.
    cv.polygon([(cx - 51, cy - 316), (cx - 15, cy - 367),
                (cx + 20, cy - 316)], FUR)
    cv.polygon([(cx + 20, cy - 316), (cx + 61, cy - 361),
                (cx + 92, cy - 309)], FUR)

    # Blushing cheeks.
    cv.ellipse(cx - 205, 609, 56, 33, BLUSH, 150)
    cv.ellipse(cx + 205, 609, 56, 33, BLUSH, 150)

    # Cream muzzle.
    cv.ellipse(cx, 634, 159, 118, CREAM)

    # Big glossy eyes, looking slightly up.
    for ex in (cx - 138, cx + 138):
        ey = cy - 56
        cv.ellipse(ex, ey, 53, 64, EYE)
        cv.ellipse(ex - 18, ey - 22, 20, 25, WHITE)
        cv.ellipse(ex + 20, ey + 29, 8, 10, WHITE, 220)
    # Happy eye arcs above the eyes.
    for ex in (cx - 138, cx + 138):
        cv.arc(ex, cy - 100, 46, 41, 200, 340, 8, FUR_DARK)

    # Nose.
    nx, ny = cx, cy + 36
    cv.rounded_rect(nx - 53, ny - 27, nx + 53, ny + 29, 27, NOSE)
    cv.ellipse(nx - 20, ny - 14, 11, 8, WHITE, 110)

    # Mouth: two smile arcs under the nose.
    cv.arc(cx - 38, cy + 87, 38, 46, 10, 170, 8, NOSE)
    cv.arc(cx + 38, cy + 87, 38, 46, 10, 170, 8, NOSE)

    # Tongue hanging out in the middle.
    cv.rounded_rect(cx - 39, cy + 118, cx + 39, cy + 210, 37, TONGUE)
    cv.line(cx, cy + 128, cx, cy + 190, 6, TONGUE_DARK)

    # Whisker dots on the muzzle.
    for dx in (-102, -61, 61, 102):
        cv.circle(cx + dx, cy + 97, 4, (150, 105, 60))

    # Red bow on the head.
    bx, by = cx + 118, cy - 303
    cv.polygon([(bx, by), (bx - 77, by - 46), (bx - 77, by + 46)], BOW)
    cv.polygon([(bx, by), (bx + 77, by - 46), (bx + 77, by + 46)], BOW)
    cv.ellipse(bx, by, 20, 20, BOW_DARK)
    cv.polygon([(bx - 8, by + 12), (bx - 31, by + 77),
                (bx - 4, by + 70)], BOW_DARK)
    cv.polygon([(bx + 8, by + 12), (bx + 31, by + 77),
                (bx + 4, by + 70)], BOW_DARK)

    # Soft ground shadow under the puppy, grounding it on the grass.
    cv.ellipse(cx, 972, 330, 34, (52, 96, 48), 80)
    cv.ellipse(cx, 968, 262, 24, (52, 96, 48), 70)

    # Paws at the bottom.
    for px in (338, 686):
        cv.ellipse(px, 960, 125, 90, FUR)
        for dx in (-68, 0, 68):
            cv.ellipse(px + dx, 962, 23, 28, PAD)
        cv.ellipse(px, 987, 40, 26, PAD)

    # Sparkles.
    sparkle(cv, 819, 430, 18, WHITE)
    sparkle(cv, 184, 563, 14, WHITE, 200)
    sparkle(cv, 880, 635, 12, WHITE, 200)

    return cv


def png_bytes(cv):
    def chunk(kind, data):
        out = struct.pack(">I", len(data)) + kind + data
        return out + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        # Filter type 1 (Sub): each byte stores the difference from the
        # byte 3 positions to its left, which compresses much better
        # than filter 0 on smooth gradients and flat fills.
        row = cv.buf[y * stride:(y + 1) * stride]
        raw.append(1)
        raw += row[:3]
        raw += bytes((row[i] - row[i - 3]) & 0xFF
                     for i in range(3, stride))
    idat = zlib.compress(bytes(raw), 9)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", idat) + chunk(b"IEND", b""))


def main(argv):
    out = argv[1] if len(argv) > 1 else "/output/entry.png"
    image = build()
    data = png_bytes(image)
    directory = os.path.dirname(out)
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(out, "wb") as f:
        f.write(data)
    size = os.path.getsize(out)
    print(f"wrote {out}: {W}x{H} PNG, {size} bytes")
    assert size <= 1_048_576, "over the 1 MiB gate"
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
