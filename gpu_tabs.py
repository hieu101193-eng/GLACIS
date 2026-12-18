"""Helper VGA AORUS: cau hinh mac dinh + bang mau LED theo vung."""


import aorus_gpu as G

GPU_DEFAULT = {
    "lcd_mode": 0,
    "image": "", "fit": "cover",
    "text": "ROG|5090", "text_size": 40, "rainbow": True,
    "gif": "", "gif_max_frames": 120,
    "dash_mask": 0x01 | 0x80, "dash_interval": 3, "feed": True,
    "carousel": [0, 3, 5], "carousel_interval": 5,
    "rgb_mode": "Static", "rgb_colors": ["#ff4000", "#00a0ff", "#ffffff"],
    "rgb_speed": 3, "rgb_brightness": 10,
}


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def base_per_hw_from(gc):
    """{hw_zone: (mode, colors, speed, br)} theo hieu ung LED da cau hinh (dong bo / tung vung)."""
    per = {}
    zmap = gc.get("rgb_zone_map") or [list(hw) for _, hw in G.RGB_UI_ZONES]
    for zi, hws in enumerate(zmap):
        if gc.get("rgb_sync", True) or zi >= len(gc.get("rgb_zones", [])):
            val = (G.RGB_MODES.get(gc["rgb_mode"], 1), [hex2rgb(c) for c in gc["rgb_colors"]],
                   gc["rgb_speed"], gc["rgb_brightness"])
        else:
            z = gc["rgb_zones"][zi]
            val = (0x01, [(0, 0, 0)], 3, 1) if z.get("off") else \
                (G.RGB_MODES.get(z["mode"], 1), [hex2rgb(c) for c in z["colors"]], z["speed"], z["brightness"])
        for hw in hws:
            per[hw] = val
    return per
