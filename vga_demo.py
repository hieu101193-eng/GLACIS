"""
Xem truoc man LCD Edge View (320x170) cua VGA - chi cai man, co vien + mat kinh.

- Anh tinh / GIF (dong) / Chu (cau vong) : ve dung noi dung app se nap len card.
- Faith 1-3 : dung dung mat na thiet ke cua GCC (Lib/GBT_VGA/ucVga.dll, bo 0x22 = RTX 50 Master)
  luu o assets/vga_lcd; o "STATUS 000" hien thong so that (luan phien cac muc overlay).
  Mau co dinh: nen trang, logo den (giong man that).
- Chibi clock : pet_ice.gif goc cua GCC (ban ICE nen trang).
- Van gan duoc anh chup man that (chuot phai) -> uu tien anh chup.
- Carousel: luan phien cac che do da tick.
Chi ve khi dang hien va cua so khong an (khong ton CPU luc choi game).
"""

import colorsys
import os

from PIL import Image, ImageDraw, ImageFont

import aorus_gpu as G

LW, LH = G.W, G.H                      # 320 x 170
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "vga_lcd")
# kieu to mau Faith: (nen, mau tren, mau duoi)
FAITH_STYLES = {                       # (nen, mau net tren, mau net duoi) - net to gradient doc
    "ICE – xanh băng": ((226, 240, 252), (64, 196, 214), (84, 72, 206)),     # giong anh chup man that
    "Trắng – logo đen": ((255, 255, 255), (20, 22, 26), (20, 22, 26)),
    "Tối – logo trắng": ((14, 16, 20), (236, 240, 246), (170, 186, 204)),
}
DEFAULT_STYLE = "Trắng – logo đen"


def style_colors(style):
    return FAITH_STYLES.get(style) or FAITH_STYLES[DEFAULT_STYLE]


def paint(mask, style):
    """To mat na Faith (L, 255 = net) theo kieu mau: nen + net gradient doc."""
    bg, c1, c2 = style_colors(style)
    W, H = mask.size
    grad = Image.new("RGB", (1, H))
    for y in range(H):
        k = y / max(1, H - 1)
        grad.putpixel((0, y), tuple(int(c1[i] + (c2[i] - c1[i]) * k) for i in range(3)))
    out = Image.new("RGB", (W, H), bg)
    out.paste(grad.resize((W, H)), (0, 0), mask)
    return out


STAT = [("TEMP", "temp"), ("CLOCK", "clk"), ("USAGE", "use"), ("FAN", "fan"),
        ("VRAM CLK", "mclk"), ("VRAM", "mu"), ("FPS", None), ("TGP", "pw")]

try:
    import theme as TH
    _SURF = TH.SURFACE
except Exception:
    _SURF = "#ffffff"


def _font(size, bold=True):
    for n in (("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf") if bold else
              ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(n, size)
        except Exception:
            pass
    return ImageFont.load_default()


def _cond_font(size):
    """Font vuong/hep gan giong chu so tren man AORUS."""
    for n in ("bahnschrift.ttf", "DejaVuSansCondensed-Bold.ttf", "arialbd.ttf"):
        try:
            f = ImageFont.truetype(n, size)
            if n == "bahnschrift.ttf":
                try:
                    f.set_variation_by_name("Bold Condensed")
                except Exception:
                    pass
            return f
        except Exception:
            pass
    return _font(size)


# vung chua chu "STATUS" + "000" trong mat na day du (toa do anh goc 896x476)
STATUS_SEARCH = {1: (470, 60, 896, 420), 2: (450, 60, 896, 420), 3: (200, 235, 700, 476)}


def _blocks(shape, rect):
    """Tim khoi 'STATUS' (tren) va '000' (duoi) trong vung rect cua mat na hinh."""
    reg = shape.crop(rect)
    W, H = reg.size
    px = reg.load()
    rows = [any(px[x, y] > 100 for x in range(0, W, 2)) for y in range(H)]
    blocks, start = [], None
    for y, r in enumerate(rows + [False]):
        if r and start is None:
            start = y
        elif not r and start is not None:
            if y - start > 6:
                blocks.append((start, y))
            start = None
    if len(blocks) < 2:
        return None, None
    blocks = sorted(blocks, key=lambda b: b[1] - b[0])[-2:]
    blocks.sort()
    out = []
    for y0, y1 in blocks:
        bb = reg.crop((0, y0, W, y1)).getbbox()
        out.append((rect[0] + bb[0], rect[1] + y0 + bb[1], rect[0] + bb[2], rect[1] + y0 + bb[3]))
    return out[0], out[1]


def _fit_text(d, box, text, kind):
    """Ve text vua khit box (cao = cao box), can giua theo box."""
    x0, y0, x1, y1 = box
    h = y1 - y0
    size = max(6, int(h * 1.32))
    f = _cond_font(size)
    for _ in range(30):
        bb = d.textbbox((0, 0), text, font=f)
        if (bb[3] - bb[1]) <= h * 1.02 and (bb[2] - bb[0]) <= (x1 - x0) * (1.6 if kind == "label" else 1.25):
            break
        size = int(size * 0.94)
        f = _cond_font(size)
    bb = d.textbbox((0, 0), text, font=f)
    cx = (x0 + x1) / 2 - (bb[0] + bb[2]) / 2
    cy = (y0 + y1) / 2 - (bb[1] + bb[3]) / 2
    d.text((cx, cy), text, font=f, fill=255)


def mode_thumb(mode, style=None):
    """Anh dai dien 320x170 cho tung che do (Faith ve tu mat na GCC theo kieu mau, con lai anh GCC)."""
    if mode in (0, 1, 2):
        try:
            full = Image.eval(Image.open(os.path.join(ASSETS, f"faith{mode + 1}.png")).convert("L"), lambda v: 255 - v)
            return paint(full, style).resize((LW, LH), Image.LANCZOS)
        except Exception:
            pass
    p = os.path.join(ASSETS, f"mode_{mode}.png")
    if os.path.exists(p):
        # 1 tone trang den cho dong bo voi Faith: chuyen xam, anh nen toi thi dao thanh nen trang
        g = Image.open(p).convert("L")
        from PIL import ImageOps
        if sum(g.resize((32, 17)).getdata()) / (32 * 17) < 110:
            g = Image.eval(g, lambda v: 255 if v < 28 else 255 - v)   # nen gan den (ke ca vung ~6) -> trang tinh
            g = ImageOps.autocontrast(g, cutoff=(1, 2))
            g = Image.eval(g, lambda v: int(255 * (v / 255) ** 2.4))   # net manh (chu soc) -> dam ro tren nen trang
        else:
            g = ImageOps.autocontrast(g, cutoff=(1, 2))
        g = Image.eval(g, lambda v: int(20 + v * 235 / 255))          # den sau thanh xam than, giong logo Faith
        return g.convert("RGB")
    im = Image.new("RGB", (LW, LH), (20, 22, 26))
    ImageDraw.Draw(im).text((LW // 2, LH // 2), G.LCD_MODES[mode], font=_font(22), fill=(230, 230, 235), anchor="mm")
    return im


def rainbow_text(mask, phase):
    grad = Image.new("RGB", (LW, 1))
    px = grad.load()
    for x in range(LW):
        r, g, b = colorsys.hsv_to_rgb((x / LW + phase) % 1.0, 1.0, 1.0)
        px[x, 0] = (int(r * 255), int(g * 255), int(b * 255))
    out = Image.new("RGB", (LW, LH), (0, 0, 0))
    out.paste(grad.resize((LW, LH)), (0, 0), mask)
    return out


