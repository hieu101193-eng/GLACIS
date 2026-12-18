"""Anh VGA 3 goc (canh / mat quat / backplate) + toa do cac vung LED (SHAPES) de ve sang vung chon.

Toa do vung tinh tren anh goc 2000x2000 cua Gigabyte (AORUS RTX 5090 MASTER ICE).
Vung UI: 0 quat trai, 1 quat giua, 2 quat phai, 3 LED canh, 4 backplate (xem aorus_gpu.RGB_UI_ZONES).
"""
import json
import math
import os

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
GPU_DIR = os.path.join(HERE, "assets", "gpu")

# (vung UI, kieu, du lieu, do day) - toa do anh goc 2000x2000
SHAPES = {
    "front": [
        # (cx, cy, ban truc 1, ban truc 2, goc) - fit tu vien LED that tren anh
        (0, "ring", (372, 956, 188, 255, 31), 14),
        (1, "ring", (833, 922, 216, 283, 32), 14),
        (2, "ring", (1405, 882, 264, 317, 40), 14),
    ],
    "side": [
        (3, "line", [(212, 1040), (250, 1160), (1560, 1160)], 9),
        (3, "poly", [(1215, 1070), (1545, 1070), (1530, 1130), (1200, 1130)], 0),
    ],
    "back": [
        (4, "poly", [(1225, 752), (1345, 762), (1265, 1005), (1158, 985)], 0),
        (3, "line", [(215, 1170), (240, 1205), (1380, 1400)], 9),
        (3, "poly", [(1040, 1300), (1355, 1360), (1340, 1410), (1030, 1350)], 0),
    ],
}


def _ellipse_pts(cx, cy, a, b, ang, n=120):
    t = math.radians(ang)
    ca, sa = math.cos(t), math.sin(t)
    out = []
    for i in range(n + 1):
        u = 2 * math.pi * i / n
        x, y = a * math.cos(u), b * math.sin(u)
        out.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
    return out


class _LazyViews(dict):
    """Chi nap anh mat card khi thuc su dung (tranh nap du view_side.png / view_back.png luc moi mo)."""

    def __missing__(self, v):
        with Image.open(os.path.join(GPU_DIR, f"view_{v}.png")) as im:
            val = im.convert("RGBA")
        self[v] = val
        return val


class ViewSet:
    def __init__(self):
        with open(os.path.join(GPU_DIR, "views.json"), encoding="utf-8") as f:
            self.meta = json.load(f)
        self.base = _LazyViews()

    def clear_cache(self):
        self.base.clear()

    def to_img(self, view, x, y):
        m = self.meta[view]
        return ((x - m["offset"][0]) * m["scale"], (y - m["offset"][1]) * m["scale"])
