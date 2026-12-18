"""
LED VGA doi mau theo nhiet do (gradient 3 diem: mat -> am -> nong).

- Nguon: GPU (NVML) hoac 1 cam bien bat ky cua SensorHub (CPU, RAM...).
- Chi ghi LED khi mau doi ro (buoc luong tu hoa) + lam muot EMA -> khong nhap nhay,
  khong ton bus I2C.
- La 1 "Kieu" trong o hieu ung LED (dong bo hoac tung vung), dung 3 mau Mat/Am/Nong.
- Ghi KHONG luu vao NVRAM card (save=False) -> khong mon flash. Vao card chi luu mau
  "Mat" dang Static (khi app khong chay, LED dung mau do).
"""

import threading
import time

TEMP_MODE = "Theo nhiệt độ"     # kieu hieu ung "ao" trong o Kieu cua tab LED


TEMP_LED_DEFAULT = {
    "source": "gpu",            # "gpu" hoac ten cam bien SensorHub
    "t_low": 35.0,              # <= t_low  -> mau 1 (Mat)
    "t_high": 60.0,             # >= t_high -> mau 3 (Nong), giua -> mau 2 (Am)
    "interval": 2.0,
    "smooth": 0.35,             # he so EMA (0..1, cang nho cang muot)
}


def temp_targets(gc):
    """[(zi, [hw], colors, brightness)] cac vung dang dung kieu 'Theo nhiet do'."""
    import aorus_gpu as G
    zmap = gc.get("rgb_zone_map") or [list(hw) for _, hw in G.RGB_UI_ZONES]
    out = []
    if gc.get("rgb_sync", True):
        if gc.get("rgb_mode") == TEMP_MODE:
            for zi, hws in enumerate(zmap):
                out.append((zi, hws, gc["rgb_colors"], gc["rgb_brightness"]))
        return out
    for zi, hws in enumerate(zmap):
        zs = gc.get("rgb_zones", [])
        if zi < len(zs) and zs[zi].get("mode") == TEMP_MODE and not zs[zi].get("off"):
            out.append((zi, hws, zs[zi]["colors"], zs[zi]["brightness"]))
    return out


GPU_SOURCE = "gpu"


def _hex(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def gradient(t, t_low, t_high, colors):
    """Noi suy mau theo nhiet do: 3 diem dung tai t_low, giua, t_high."""
    c = [_hex(x) for x in colors[:3]] + [(255, 0, 0)] * (3 - len(colors[:3]))
    if t_high <= t_low:
        t_high = t_low + 1
    f = max(0.0, min(1.0, (t - t_low) / (t_high - t_low)))
    if f <= 0.5:
        a, b, k = c[0], c[1], f * 2
    else:
        a, b, k = c[1], c[2], (f - 0.5) * 2
    return tuple(int(round(a[i] + (b[i] - a[i]) * k)) for i in range(3))


def _quant(rgb, step=8):
    return tuple(min(255, (v // step) * step) for v in rgb)


class TempLedRunner:
    """Vong lap doc nhiet -> tinh mau tung vung -> ghi LED (chi khi doi)."""

    def __init__(self, gpu, cfg_get, base_per_hw, targets, log=print, on_sample=None, read_sensor=None):
        """
        cfg_get     : ham -> dict nguon/nguong (doc moi vong -> chinh song)
        base_per_hw : ham -> {hw_zone: (mode, colors, speed, br)} hieu ung cac vung con lai
        targets     : ham -> temp_targets(gc)
        read_sensor : ham(key) -> nhiet do (float) hoac None, dung khi source != "gpu"
        """
        self.gpu, self.cfg_get, self.base_per_hw, self.targets = gpu, cfg_get, base_per_hw, targets
        self.log, self.on_sample, self.read_sensor = log, on_sample, read_sensor
        self.ensure = None
        self.force = False          # dat True de ghi lai ngay vong sau (doi cau hinh)
        self.stop_evt = threading.Event()
        self.thread = None
        self._nv = None
        self._g = None

    @property
    def running(self):
        return self.thread is not None and self.thread.is_alive()

    def start(self):
        self.stop()
        self.stop_evt.clear()
        self.thread = threading.Thread(target=self._run, daemon=True, name="TempLed")
        self.thread.start()

    def stop(self):
        self.stop_evt.set()
        if self.thread and self.thread.is_alive() and self.thread is not threading.current_thread():
            self.thread.join(timeout=3)
        self.thread = None

    def _gpu_temp(self):
        if self._nv is None:
            import pynvml as nv
            nv.nvmlInit()
            self._nv, self._g = nv, nv.nvmlDeviceGetHandleByIndex(0)
        return float(self._nv.nvmlDeviceGetTemperature(self._g, 0))

    def read_temp(self, source):
        if source == GPU_SOURCE:
            return self._gpu_temp()
        if self.read_sensor:
            return self.read_sensor(source)
        return None

    def _run(self):
        try:
            if self.ensure:
                self.ensure()
        except Exception as e:
            self.log(f"LED theo nhiệt: không mở được VGA: {e}")
            return
        if not self.gpu.rgb_ok:
            self.log("LED theo nhiệt: bộ điều khiển LED (0x75) không trả lời.")
            return
        self.log("LED theo nhiệt độ: đang chạy.")
        ema, last, last_write, errs = None, None, 0.0, 0
        while not self.stop_evt.is_set():
            c = self.cfg_get()
            t0 = time.monotonic()
            try:
                tg = self.targets()
                if not tg:
                    break
                t = self.read_temp(c.get("source", GPU_SOURCE))
                if t is None:
                    raise RuntimeError(f"không đọc được cảm biến '{c.get('source')}'")
                k = max(0.05, min(1.0, float(c.get("smooth", 0.35))))
                ema = t if ema is None else ema + (t - ema) * k
                lo, hi = float(c["t_low"]), float(c["t_high"])
                rgbs = {zi: _quant(gradient(ema, lo, hi, cols)) for zi, _h, cols, _b in tg}
                state = tuple(sorted((zi, rgbs[zi], br) for zi, _h, _c, br in tg))
                # ghi khi doi mau, hoac lam moi moi 30 s (sau sleep/resume card co the ve mau da luu)
                if state != last or self.force or t0 - last_write > 30:
                    self.force = False
                    per = dict(self.base_per_hw())
                    for zi, hws, _c, br in tg:
                        for hw in hws:
                            per[hw] = (0x01, [rgbs[zi]], 3, int(br))
                    self.gpu.rgb_apply_zones(per, save=False)
                    last, last_write = state, t0
                errs = 0
                if self.on_sample:
                    self.on_sample(t, ema, rgbs)
            except Exception as e:
                errs += 1
                if errs in (1, 10):
                    self.log(f"LED theo nhiệt lỗi: {e}")
            self.stop_evt.wait(max(0.5, float(c.get("interval", 2.0)) - (time.monotonic() - t0)))
        self.log("LED theo nhiệt độ: đã dừng.")
