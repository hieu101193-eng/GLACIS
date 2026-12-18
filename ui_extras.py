"""Thumbnail + anh co san (hinh nen / animation / slot) va ve trang Thong so cho man 5"."""

import os

from PIL import Image, ImageDraw, ImageFont


def _appdir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    d = os.path.join(base, "RogLcdStudio", "thumbs")
    os.makedirs(d, exist_ok=True)
    return d


def _font(size, bold=False):
    names = (["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"] if bold
             else ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"])
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except Exception:
            pass
    return ImageFont.load_default()


# ------------------------------------------------------------------ thumbnails
KINDS = {"wall": "Hình nền", "anim": "Anim", "slot": "Slot"}
THUMB_W, THUMB_H = 72, 128  # doc, cung ti le 720x1280


_PALETTES = [
    ((8, 30, 60), (90, 190, 255)), ((40, 10, 60), (220, 80, 255)), ((60, 10, 10), (255, 70, 60)),
    ((5, 40, 35), (60, 230, 190)), ((50, 35, 5), (255, 190, 60)), ((20, 20, 26), (200, 210, 230)),
]


def thumb_file(kind, idx):
    return os.path.join(_appdir(), f"{kind}_{idx}.png")


def save_thumb(kind, idx, pil):
    im = pil.convert("RGB").copy()
    im.thumbnail((THUMB_W * 3, THUMB_H * 3))
    im.save(thumb_file(kind, idx))


def placeholder(kind, idx, w=THUMB_W, h=THUMB_H):
    s = 3
    W, H = w * s, h * s
    a, b = _PALETTES[(idx + (3 if kind == "anim" else 0)) % len(_PALETTES)]
    im = Image.new("RGB", (W, H))
    px = im.load()
    for y in range(H):
        t = y / H
        for x in range(W):
            u = (t * 0.8 + (x / W) * 0.2)
            px[x, y] = tuple(int(a[i] + (b[i] - a[i]) * u ** 1.6) for i in range(3))
    d = ImageDraw.Draw(im)
    # hoa van cheo kieu "gaming"
    for k in range(-H, W, 34 * s // 3):
        d.line([(k, H), (k + H * 0.6, 0)], fill=tuple(min(255, c + 25) for c in a), width=s)
    if kind == "anim":
        cx, cy, r = W // 2, H // 2, W // 5
        d.polygon([(cx - r // 2, cy - r), (cx - r // 2, cy + r), (cx + r, cy)], fill=(255, 255, 255))
    d.text((W // 2, H - 14 * s), f"{KINDS[kind]} {idx}", fill=(255, 255, 255),
           font=_font(11 * s, True), anchor="mm")
    return im.resize((w, h), Image.LANCZOS)


BUILTIN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "builtin")


def builtin_file(kind, idx):
    """Anh/animation co san cua man (lay tu Armoury Crate)."""
    name = {"wall": f"wall_{idx}.jpg", "anim": f"anim_{idx}.gif", "hw": f"hw_{idx}.gif"}.get(kind)
    if not name:
        return None
    f = os.path.join(BUILTIN_DIR, name)
    return f if os.path.exists(f) else None


def load_frames(path, max_frames=40):
    """GIF -> (list anh RGB, list thoi gian ms)."""
    frames, durs = [], []
    with Image.open(path) as im:
        n = getattr(im, "n_frames", 1)
        step = max(1, -(-n // max_frames))
        for i in range(0, n, step):
            im.seek(i)
            frames.append(im.convert("RGB"))
            durs.append(max(30, int(im.info.get("duration", 80)) * step))
    return frames, durs


def _key_frame(path):
    """Frame sang nhat cua GIF (frame dau thuong den vi fade-in)."""
    from PIL import ImageStat
    frames, _ = load_frames(path, 25)
    return max(frames, key=lambda f: sum(ImageStat.Stat(f.convert("L")).mean))


def get_thumb(kind, idx, w=THUMB_W, h=THUMB_H):
    from PIL import ImageOps
    f = thumb_file(kind, idx)
    if os.path.exists(f):
        try:
            return ImageOps.fit(Image.open(f).convert("RGB"), (w, h), Image.LANCZOS)
        except Exception:
            pass
    b = builtin_file(kind, idx)
    if b:
        try:
            src = _key_frame(b) if b.endswith(".gif") else Image.open(b).convert("RGB")
            t = ImageOps.fit(src, (w, h), Image.LANCZOS)
            if kind == "anim":   # danh dau la anh dong
                d = ImageDraw.Draw(t)
                r = max(6, w // 8)
                d.ellipse((w - 2 * r - 4, h - 2 * r - 4, w - 4, h - 4), fill=(0, 0, 0))
                d.polygon([(w - 2 * r + 2, h - 2 * r), (w - 2 * r + 2, h - 8), (w - 7, h - r - 4)], fill=(255, 255, 255))
            return t
        except Exception:
            pass
    return placeholder(kind, idx, w, h)


def has_custom(kind, idx):
    return os.path.exists(thumb_file(kind, idx))


def used_slots():
    out = []
    for f in os.listdir(_appdir()):
        if f.startswith("slot_") and f.endswith(".png"):
            try:
                out.append(int(f[5:-4]))
            except ValueError:
                pass
    return sorted(out)


_HW_CACHE = {}
HW_THEMES = 4          # Glacial: 3 theme rieng + 1 theme chung (hw_st_04), theo caps.json


def clear_caches():
    """Giai phong cache anh/GIF tam (goi khi thu xuong khay he thong)."""
    _HW_CACHE.clear()
    _gpu_side_cache.clear()
    _gpu_base_cache.clear()
    _cap_cache.clear()


HW_TITLE_COLOR = (255, 0, 80)    # mau tieu de co dinh cua firmware (theo caps.json Armoury Crate)
HW_VALUE_COLOR = (255, 255, 255)


# So dong toi da moi theme (hardwareMaxListCount trong caps.json cua Armoury Crate)
HW_MAX = {0: 3, 1: 3, 2: 3, 3: 5}

# Bo cuc 5 o cua theme 3, do tu anh chup man that (toa do tren khung 720x1280):
#   1 = giua (tieu de tren, so to duoi)   2 = tren-trai (so tren, tieu de duoi)
#   3 = tren-phai (can phai)              4 = duoi-trai (tieu de tren, so duoi)
#   5 = duoi-phai (can phai)
_LAYOUT_T3 = [
    # (x, y_tieu_de, y_so, anchor, co_tieu_de, co_so)
    (360, 586, 671, "m", 54, 104),
    (40, 282, 160, "l", 44, 70),
    (680, 282, 152, "r", 44, 70),
    (40, 990, 1066, "l", 44, 70),
    (670, 1043, 1126, "r", 44, 70),
]


def _hw_font(size):
    """Font dang dung, dam (gan giong font ROG tren man)."""
    for name, var in (("bahnschrift.ttf", b"Bold Condensed"), ("bahnschrift.ttf", b"Bold SemiCondensed")):
        try:
            f = ImageFont.truetype(name, size)
            f.set_variation_by_name(var)
            return f
        except Exception:
            pass
    return _font(size, True)


# Theme 0-2 (do tu anh man that 720x1280): (baseline tieu de, baseline so); chieu cao chu hoa (tieu de, so)
_T012_X = 22
_LAYOUT_T012 = [(253, 372), (588, 707), (927, 1042)]
_T012_CAP = (58, 88)
_cap_cache = {}


def _cap_font(cap, wide):
    """Font co chieu cao chu hoa = cap (px). wide=True: ban rong cho so (giong man that)."""
    key = (int(round(cap)), wide)
    if key in _cap_cache:
        return _cap_cache[key]
    var = (b"Bold", b"Bold SemiCondensed") if wide else (b"Bold Condensed", b"Bold SemiCondensed")
    f = None
    size = max(6, int(cap / 0.7))
    for _ in range(3):
        f = None
        for v in var:
            try:
                f = ImageFont.truetype("bahnschrift.ttf", size)
                f.set_variation_by_name(v)
                break
            except Exception:
                f = None
        if f is None:
            f = _font(size, True)
        b = f.getbbox("H")
        h = max(1, b[3] - b[1])
        size = max(6, int(round(size * cap / h)))
    _cap_cache[key] = f
    return f


def slot_order(theme, n):
    """Slot firmware theo thu tu hien thi tu tren xuong (trai -> phai).
    Dong thu i trong app -> slot_order(theme, n)[i] tren man."""
    if theme % HW_THEMES == 3:
        n = max(1, min(n, len(_LAYOUT_T3)))
        return sorted(range(n), key=lambda s: (min(_LAYOUT_T3[s][1], _LAYOUT_T3[s][2]) // 100, _LAYOUT_T3[s][0]))
    if n == 3:
        return [1, 0, 2]          # do tren man that: slot 0 (chinh) nam giua
    return list(range(n))


def draw_stats(img, rows, theme=0):
    """Ve tieu de + so len nen, theo bo cuc cua theme (gia lap lop chu cua man that)."""
    im = img.copy().convert("RGB")
    w, h = im.size
    k = w / 720.0
    d = ImageDraw.Draw(im, "RGBA")
    rows = [r for r in rows if r[0] or r[1]] or [("", "--")]
    rows = rows[:HW_MAX.get(theme % HW_THEMES, 3)]
    sw = max(1, int(round(2 * k)))
    if theme % HW_THEMES == 3:
        order = slot_order(3, len(rows))
        for (lab, val, *_), slot in zip(rows, order):
            x, yt, yv, an, ft, fv = _LAYOUT_T3[slot]
            d.text((x * k, yt * k), lab or "", fill=HW_TITLE_COLOR, font=_hw_font(int(ft * k)),
                   anchor=an + "m", stroke_width=sw, stroke_fill=(0, 0, 0, 150))
            d.text((x * k, yv * k), val or "--", fill=HW_VALUE_COLOR, font=_hw_font(int(fv * k)),
                   anchor=an + "m", stroke_width=sw, stroke_fill=(0, 0, 0, 150))
        return im
    # theme 0-2: do theo anh chup man that (theme 1, 3 dong): sat trai, vi tri co dinh
    x = int(_T012_X * k)
    for (lab, val, *_), (yt, yv) in zip(rows, _LAYOUT_T012):   # rows da theo thu tu tren -> duoi
        d.text((x, yt * k), lab or "", fill=HW_TITLE_COLOR, font=_cap_font(_T012_CAP[0] * k, False),
               anchor="ls", stroke_width=sw, stroke_fill=(0, 0, 0, 150))
        d.text((x, yv * k), val or "--", fill=HW_VALUE_COLOR, font=_cap_font(_T012_CAP[1] * k, True),
               anchor="ls", stroke_width=sw, stroke_fill=(0, 0, 0, 150))
    return im


def hw_background_hd(theme):
    """Nen tinh do phan giai cao (EDSR x4) cho khung demo; fallback phong to frame dep nhat."""
    f = os.path.join(BUILTIN_DIR, f"hw_{theme % HW_THEMES}_hd.jpg")
    if os.path.exists(f):
        return Image.open(f).convert("RGB")
    b = builtin_file("hw", theme % HW_THEMES)
    if b:
        return _key_frame(b).resize((720, 1280), Image.LANCZOS)
    return Image.new("RGB", (720, 1280), (6, 10, 16))


def render_demo(theme, rows, size=(288, 512)):
    """Anh demo 720x1280 ve xong roi moi thu nho -> chu sac net."""
    full = draw_stats(hw_background_hd(theme), rows, theme)
    return full.resize(size, Image.LANCZOS, reducing_gap=3.0)


def hw_theme_thumb(theme, w=THUMB_W, h=THUMB_H):
    """Thumbnail that cua theme Hardware Monitor (frame sang nhat cua GIF Armoury Crate)."""
    from PIL import ImageOps
    f = builtin_file("hw", theme % HW_THEMES)
    if not f:
        return placeholder("anim", theme, w, h)
    return ImageOps.fit(_key_frame(f), (w, h), Image.LANCZOS)


# ------------------------------------------------------------------ board art


# ------------------------------------------------------------------ anh that
ASSET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


_gpu_side_cache = {}
VGA_SCREEN = (1536, 224, 1762, 345)   # khung man Edge View trong gpu_side_hd.png (1905x397)


_gpu_base_cache = {}


