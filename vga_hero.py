"""
Hinh card dung chung cho tab "VGA AORUS": 1 khung, doi 3 mat [Mat truoc | Mat canh | Mat sau].
Mat canh = anh canh card co man LCD dang chay + dai LED canh.

- Vung dang chon SANG len + quang do ROG theo dung hinh vung, phan con lai toi di
  (khong ve khung chu nhat).
- Bam quat / backplate / dai LED canh -> chon vung LED; bam man -> chon man LCD.
- Man LCD tren canh card chay theo noi dung that (provider), chi ve khi tab dang hien.
"""

import math
import os

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ACC = (255, 0, 80)
HERE = os.path.dirname(os.path.abspath(__file__))
SIDE = os.path.join(HERE, "assets", "gpu_side_hd.png")
_EDGE_MASKS = None


def clear_caches():
    global _EDGE_MASKS
    _EDGE_MASKS = None


def _edge_masks_native():
    """Tao va cache (m_aorus, m_line) tren anh goc 1905x397:
    - m_aorus: trich dung tung pixel net chu AORUS (x=1150..1508, y=248..315)
    - m_line : ranh LED duoi (y=334..355) mo dan muot bang ham cosine tu x=1140..1505.
    """
    global _EDGE_MASKS
    if _EDGE_MASKS is not None:
        return _EDGE_MASKS
    native = Image.open(SIDE).convert("RGBA")
    W, H = native.size
    r, g, b, _a = native.split()
    mx = ImageChops.lighter(ImageChops.lighter(r, g), b)
    mn = ImageChops.darker(ImageChops.darker(r, g), b)
    sat = ImageChops.subtract(mx, mn)

    aorus_roi = Image.new("L", (W, H), 0)
    ImageDraw.Draw(aorus_roi).rectangle((1150, 248, 1508, 315), fill=255)
    sat_aorus = sat.point(lambda v: 0 if v <= 20 else (255 if v >= 48 else int((v - 20) * 255 / 28)))
    m_aorus = ImageChops.multiply(sat_aorus, aorus_roi)

    m_line = Image.new("L", (W, H), 0)
    px = m_line.load()
    yc, half_h = 344.0, 6.5
    fade_start, fade_end = 1140, 1505
    for y in range(334, min(H, 355)):
        dy = abs(y - yc) / half_h
        if dy >= 1.35:
            continue
        vy = 1.0 if dy <= 0.65 else max(0.0, math.cos(((dy - 0.65) / 0.70) * math.pi * 0.5)) ** 1.5
        for x in range(250, min(W, fade_end + 1)):
            if x <= fade_start:
                vx = 1.0
            else:
                u = (x - fade_start) / float(fade_end - fade_start)
                vx = (0.5 * (1.0 + math.cos(u * math.pi))) ** 1.35
            val = int(round(255.0 * vy * vx))
            if val > 0:
                px[x, y] = val

    _EDGE_MASKS = (m_aorus, m_line)
    return _EDGE_MASKS


def highlight_leds(base, m_led, glow=(255, 255, 255), dimk=1.0):
    """v2.3.2: vung LED dang chon bat sang + toa sang nhieu lop cung mau den; than card giu nguyen do sang."""
    a = base.getchannel("A")
    rgb = base.convert("RGB")
    if dimk < 0.999:
        rgb = Image.eval(rgb, lambda v: int(v * dimk))
    out = Image.composite(Image.eval(rgb, lambda v: min(255, int(v * 1.25))), rgb,
                          m_led.filter(ImageFilter.GaussianBlur(1)))
    core = m_led.filter(ImageFilter.MaxFilter(3))
    halo = Image.new("L", m_led.size, 0)
    for r, k in ((4, 1.0), (12, 0.8), (26, 0.55)):
        gl = core.filter(ImageFilter.GaussianBlur(r)).point(lambda v, k=k: min(255, int(v * k * 1.6)))
        lay = ImageChops.subtract(gl, m_led)
        out = Image.composite(Image.new("RGB", out.size, tuple(glow)), out, lay)
        halo = ImageChops.lighter(halo, lay)
    return Image.merge("RGBA", (*out.split(), ImageChops.lighter(a, halo)))


def highlight(base, m, dimk=0.62):
    """base RGBA + mat na vung chon (L) -> vung chon sang, quang do o vien, phan con lai toi."""
    a = base.getchannel("A")
    rgb = base.convert("RGB")
    bright = Image.eval(rgb, lambda v: min(255, int(v * 1.12)))
    dim = Image.eval(rgb, lambda v: int(v * dimk))
    out = Image.composite(bright, dim, m.filter(ImageFilter.GaussianBlur(3)))
    g = m.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(12))
    ring = ImageChops.subtract(g, m)
    out = Image.composite(Image.new("RGB", out.size, ACC), out, ring.point(lambda v: int(v * 0.7)))
    return Image.merge("RGBA", (*out.split(), ImageChops.lighter(a, ring)))


