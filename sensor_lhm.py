"""
Tu doc cam bien CPU + RAM bang LibreHardwareMonitorLib (MPL-2.0), khong can HWiNFO.

- Chi bat nhom CPU va Memory -> khong quet GPU, o cung, mang, main.
- Moi nhom co chu ky rieng: CPU mac dinh 1 s, RAM (SMBus/SPD, de gay khung) 10 s.
- Can driver PawnIO + quyen Administrator.
- DLL nam trong thu muc ./lhm (setup_sensors.ps1 tai ve).
"""

import collections
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(sys.argv[0] if getattr(sys, "frozen", False) else __file__))


def _find_lhm_dir():
    """Thu muc lhm: ban exe onefile giai nen vao sys._MEIPASS; uu tien lhm canh exe (neu co) de de thay DLL."""
    cands = [os.path.join(HERE, "lhm")]
    mei = getattr(sys, "_MEIPASS", None)
    if mei:
        cands.append(os.path.join(mei, "lhm"))
    for d in cands:
        if os.path.exists(os.path.join(d, "LibreHardwareMonitorLib.dll")):
            return d
    return cands[-1]


LHM_DIR = _find_lhm_dir()

_lock = threading.Lock()
_hw_lock = threading.Lock()
_clr_lock = threading.Lock()
_clr_ready = False
_reader = None


def load_lhm():
    """Nap pythonnet + LibreHardwareMonitorLib.dll 1 lan duy nhat (an toan da luong)."""
    global _clr_ready
    with _clr_lock:
        dll = os.path.join(LHM_DIR, "LibreHardwareMonitorLib.dll")
        if not os.path.exists(dll):
            raise RuntimeError("Chưa có thư viện LHM (thư mục lhm). Chạy setup_sensors.ps1 / run.bat.")
        if not is_admin():
            raise RuntimeError("Cần chạy app bằng quyền Administrator để đọc/điều khiển cảm biến phần cứng.")
        if not _clr_ready:
            import pythonnet
            if pythonnet.get_runtime_info() is None:
                rc = [f for f in os.listdir(LHM_DIR) if f.endswith(".runtimeconfig.json")]
                if rc:
                    pythonnet.load("coreclr", runtime_config=os.path.join(LHM_DIR, rc[0]))
                else:
                    pythonnet.load("netfx")
            if LHM_DIR not in sys.path:
                sys.path.append(LHM_DIR)  # pythonnet tim DLL phu thuoc theo sys.path
            import clr
            clr.AddReference(dll)
            _clr_ready = True
        from LibreHardwareMonitor.Hardware import Computer, HardwareType, SensorType
        return Computer, HardwareType, SensorType


def is_admin():
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


class LhmReader:
    def __init__(self, cpu_interval=1.0, ram_interval=10.0, ram=True, log=print):
        self.cpu_interval = max(0.5, float(cpu_interval))
        self.ram_interval = max(2.0, float(ram_interval))
        self.ram_enabled = ram
        self.log = log
        self.values = {}
        # O cung (SSD/HDD): tat mac dinh, chi bat khi app can (tab SSD mo, canh bao, man 5", quat)
        self.storage_interval = 0.0
        self.storage = []                 # list dict moi o (snapshot lan doc gan nhat)
        self.storage_ts = 0.0
        self._st_hist = {}                # id -> deque[(ts, temp)] ~10 phut
        self._st_max = {}                 # id -> nhiet cao nhat tu luc mo app
        self._st_ms = 0.0                 # thoi gian 1 lan doc (ms) - de do anh huong
        self._st_once = threading.Event()
        # SMBus (nhiet tung thanh RAM qua SPD hub): CHI doc khi co tac vu can (app bat/tat qua ram_active)
        self.ram_active = False
        self._ram_kick = threading.Event()   # bat len -> doc ngay, khoi cho het 10s
        self.ram_ts = 0.0                 # lan doc SMBus gan nhat (monotonic)
        self.ram_ms = 0.0                 # thoi gian 1 lan doc SMBus (ms)
        self._ram_hist = {}               # ten thanh -> deque[temp] ~10 phut
        self._ram_max = {}
        self.error = None
        self.ok = False
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    # --------------------------------------------------------------- load --
    def _scan_superio(self):
        self._mb = None
        self._sio = None
        for h in self.computer.Hardware:
            if h.HardwareType == self.HT.Motherboard:
                self._mb = h
                for sub in h.SubHardware:
                    sub.Update()
                    if any(s.SensorType in (self.ST.Fan, self.ST.Control) for s in sub.Sensors):
                        self._sio = sub
                        break
                if self._sio:
                    break
        return self._mb, self._sio

    def _load(self):
        Computer, HardwareType, SensorType = load_lhm()
        self.HT, self.ST = HardwareType, SensorType
        c = Computer()
        c.IsCpuEnabled = True
        c.IsMemoryEnabled = bool(self.ram_enabled)
        c.IsMotherboardEnabled = True
        with _hw_lock:
            c.Open()
            self.computer = c
            self._scan_superio()

    def reprobe_superio(self):
        """Quet lai SuperIO tren Computer chung (khi luc moi boot bi AsusFanControlService khoa)."""
        if not self.ok or self.computer is None:
            return None, None, getattr(self, "ST", None)
        with _hw_lock:
            self._scan_superio()
            if self._sio is None:
                try:
                    self.computer.IsMotherboardEnabled = False
                    self.computer.IsMotherboardEnabled = True
                    self._scan_superio()
                except Exception:
                    pass
        return self._mb, self._sio, self.ST

    def _all(self, hw):
        yield hw
        for sub in hw.SubHardware:
            yield from self._all(sub)

    # ---------------------------------------------------------------- run --
    def _run(self):
        try:
            self._load()
        except Exception as e:
            self.error = str(e)
            self.log(f"Tự đọc cảm biến: {e}")
            return
        cpus = [h for h in self.computer.Hardware if h.HardwareType == self.HT.Cpu]
        mems = [h for h in self.computer.Hardware if h.HardwareType == self.HT.Memory]
        self.log(f"Tự đọc cảm biến OK: {len(cpus)} CPU, {len(mems)} nhóm RAM "
                 f"(CPU {self.cpu_interval:g}s, RAM {self.ram_interval:g}s)")
        self.ok = True
        next_cpu = next_ram = next_sto = 0.0
        while not self._stop.is_set():
            now = time.monotonic()
            try:
                if self._st_once.is_set() or (self.storage_interval > 0 and now >= next_sto):
                    self._st_once.clear()
                    self._read_storage()
                    next_sto = now + max(2.0, self.storage_interval or 4.0)
                elif self.storage_interval <= 0 and self.storage_ts and now - self.storage_ts > 15:
                    with _lock:      # ngung doc: bo so cu de man 5" / quat khong dung nhiet da cu
                        for k in [k for k in self.values if k.startswith("SSD / ")]:
                            del self.values[k]
                        self.storage = []
                        self.storage_ts = 0.0
                if now >= next_cpu:
                    self._read_cpu(cpus)
                    next_cpu = now + self.cpu_interval
                if self._ram_kick.is_set():
                    self._ram_kick.clear()
                    next_ram = 0.0
                if self.ram_enabled and now >= next_ram:
                    self._read_ram(mems, smbus=self.ram_active)
                    next_ram = now + self.ram_interval
            except Exception as e:
                self.error = str(e)
            self._stop.wait(0.25)
        try:
            with _hw_lock:
                self.computer.Close()
        except Exception:
            pass

    def _read_cpu(self, cpus):
        out = {}
        cores, avg = [], None
        with _hw_lock:
            for cpu in cpus:
                for hw in self._all(cpu):
                    hw.Update()
                    for s in hw.Sensors:
                        if s.Value is None:
                            continue
                        if s.SensorType == self.ST.Clock:
                            n = str(s.Name)
                            if "Average" in n and "Effective" not in n:
                                avg = float(s.Value)
                            elif n.startswith("Core #") and float(s.Value) > 100:
                                cores.append(float(s.Value))
                            continue
                        if s.SensorType == self.ST.Temperature:
                            out[f"CPU / {s.Name}"] = (float(s.Value), "°C")
                        elif s.SensorType == self.ST.Power and s.Name == "Package":
                            out["CPU / Package Power"] = (float(s.Value), "W")
                        elif s.SensorType == self.ST.Load and s.Name == "CPU Total":
                            out["CPU / Load"] = (float(s.Value), "%")
        if cores or avg:
            out["CPU / Clock"] = (avg if avg else sum(cores) / len(cores), "MHz")   # TB cac nhan
        if cores:
            out["CPU / Clock Max"] = (max(cores), "MHz")                         # nhan cao nhat
        with _lock:
            self.values.update(out)

    def set_ram_active(self, on):
        on = bool(on)
        if on and not self.ram_active:
            self._ram_kick.set()
        self.ram_active = on

    @staticmethod
    def _is_dimm(hw):
        """Thanh RAM that (doc qua SMBus/SPD) - khac voi 'Total/Virtual Memory' lay tu Windows."""
        ident, name = str(hw.Identifier).lower(), str(hw.Name)
        return "dimm" in ident or not name.startswith(("Total", "Virtual", "Generic"))

    def _read_ram(self, mems, smbus=True):
        out = {}
        t0 = time.perf_counter()
        touched = False
        with _hw_lock:
            for m in mems:
                for hw in self._all(m):
                    dimm = self._is_dimm(hw)
                    if dimm and not smbus:
                        continue                 # khong can -> khong dung SMBus
                    hw.Update()
                    touched = touched or dimm
                    for s in hw.Sensors:
                        if s.Value is None:
                            continue
                        if s.SensorType == self.ST.Temperature and s.Index == 0:
                            out[f"RAM / {hw.Name}"] = (float(s.Value), "°C")
                        elif s.SensorType == self.ST.Load and "Memory" in s.Name and hw.Name.startswith("Total"):
                            out["RAM / Load"] = (float(s.Value), "%")
        now = time.monotonic()
        with _lock:
            for k in [k for k in self.values if k.startswith("RAM / ")]:
                del self.values[k]
            self.values.update(out)
            if touched:
                self.ram_ts = now
                self.ram_ms = (time.perf_counter() - t0) * 1000.0
                for k, (v, u) in out.items():
                    if u != "°C":
                        continue
                    nm = k[len("RAM / "):]
                    self._ram_hist.setdefault(nm, collections.deque(maxlen=60)).append(round(v, 1))
                    self._ram_max[nm] = max(self._ram_max.get(nm, v), v)

    def ram_snapshot(self):
        with _lock:
            sticks = []
            for k, (v, u) in sorted(self.values.items()):
                if k.startswith("RAM / ") and u == "°C":
                    nm = k[len("RAM / "):]
                    sticks.append({"name": nm, "temp": v, "max": self._ram_max.get(nm),
                                   "hist": list(self._ram_hist.get(nm, ()))})
            return {"sticks": sticks, "ago": (time.monotonic() - self.ram_ts) if self.ram_ts else None,
                    "ms": round(self.ram_ms, 1), "interval": self.ram_interval, "active": self.ram_active}

    # ------------------------------------------------------------ storage --
    def set_storage(self, interval):
        """interval > 0: doc o cung moi `interval` giay; 0: ngung doc (khong ton gi)."""
        self.storage_interval = max(0.0, float(interval or 0))

    def read_storage_once(self, timeout=3.0):
        """Doc o cung 1 lan ngay (vd khi quet cam bien cho man 5"), cho toi da `timeout` giay."""
        if not self.ok:
            return False
        t0 = self.storage_ts
        self._st_once.set()
        end = time.monotonic() + timeout
        while self.storage_ts == t0 and time.monotonic() < end:
            time.sleep(0.05)
        return self.storage_ts != t0

    def _read_storage(self):
        t0 = time.perf_counter()
        drives, temps = [], {}
        with _hw_lock:
            if not getattr(self.computer, "IsStorageEnabled", False):
                self.computer.IsStorageEnabled = True
            disks = [h for h in self.computer.Hardware if h.HardwareType == self.HT.Storage]
            for i, hw in enumerate(disks):
                hw.Update()
                d = {"id": str(hw.Identifier), "name": str(hw.Name), "idx": i,
                     "kind": "NVMe" if "nvme" in str(hw.Identifier).lower() else "SATA",
                     "temp": None, "health": None, "spare": None, "used_pct": None,
                     "written_gb": None, "read_gb": None, "r_bps": None, "w_bps": None, "activity": None}
                for sn in hw.Sensors:
                    if sn.Value is None:
                        continue
                    v, n, t = float(sn.Value), str(sn.Name), sn.SensorType
                    if t == self.ST.Temperature:
                        if d["temp"] is None or n in ("Temperature", "Composite Temperature"):
                            d["temp"] = v
                    elif t == self.ST.Level:
                        if n == "Percentage Used":
                            d["health"] = max(0.0, 100.0 - v)
                        elif n == "Remaining Life":
                            d["health"] = v
                        elif n == "Available Spare":
                            d["spare"] = v
                    elif t == self.ST.Load:
                        if n == "Used Space":
                            d["used_pct"] = v
                        elif n == "Total Activity":
                            d["activity"] = v
                    elif t == self.ST.Data:
                        if n in ("Data Written", "Total Bytes Written", "Host Writes"):
                            d["written_gb"] = v
                        elif n in ("Data Read", "Total Bytes Read", "Host Reads"):
                            d["read_gb"] = v
                    elif t == self.ST.Throughput:
                        if n == "Read Rate":
                            d["r_bps"] = v
                        elif n == "Write Rate":
                            d["w_bps"] = v
                drives.append(d)
        now = time.monotonic()
        for d in drives:
            if d["temp"] is None:
                continue
            h = self._st_hist.setdefault(d["id"], collections.deque(maxlen=150))
            h.append((now, d["temp"]))
            self._st_max[d["id"]] = max(self._st_max.get(d["id"], d["temp"]), d["temp"])
            temps[f"SSD / {d['name']}"] = (d["temp"], "°C")
        with _lock:
            self.storage = drives
            self.storage_ts = now
            self._st_ms = (time.perf_counter() - t0) * 1000.0
            for k in [k for k in self.values if k.startswith("SSD / ")]:
                del self.values[k]
            self.values.update(temps)

    def storage_snapshot(self, with_hist=True):
        with _lock:
            out = []
            for d in self.storage:
                x = dict(d)
                x["max"] = self._st_max.get(d["id"])
                if with_hist:
                    x["hist"] = [round(t, 1) for _, t in self._st_hist.get(d["id"], ())]
                out.append(x)
            return {"drives": out, "age": (time.monotonic() - self.storage_ts) if self.storage_ts else None,
                    "read_ms": round(self._st_ms, 1), "on": self.storage_interval > 0}

    def wait_ready(self, timeout=10.0):
        t0 = time.monotonic()
        while not self.ok and not self.error and (time.monotonic() - t0) < timeout:
            time.sleep(0.1)
        return self.ok

    def get_superio(self):
        return self._mb, self._sio, self.ST

    def read(self):
        with _lock:
            return dict(self.values)

    def stop(self):
        self._stop.set()
        if self._thread and self._thread.is_alive() and self._thread is not threading.current_thread():
            self._thread.join(timeout=3)


def get_motherboard(log=print, timeout=20.0, reprobe=False):
    """Lay (mb, sio, SensorType, hw_lock) tu 1 Computer LHM duy nhat (tranh xung dot PawnIO)."""
    r = get_reader(log=log)
    ready = r.wait_ready(timeout=timeout)
    if r.error:
        raise RuntimeError(r.error)
    if not ready:
        raise RuntimeError("LHM đang khởi tạo cảm biến (quá thời gian chờ), sẽ tự thử lại.")
    mb, sio, st = r.get_superio()
    if reprobe or sio is None:
        mb, sio, st = r.reprobe_superio()
    return mb, sio, st, _hw_lock


def get_reader(cpu_interval=1.0, ram_interval=10.0, ram=True, log=print):
    """1 reader dung chung cho ca app (mo driver 1 lan, an toan da luong)."""
    global _reader
    with _lock:
        if _reader is None or _reader.error:
            if _reader and _reader.error and "Cần chạy" not in _reader.error and "Chưa có" not in _reader.error:
                return _reader
            _reader = LhmReader(cpu_interval, ram_interval, ram, log)
        else:
            _reader.cpu_interval = max(0.5, float(cpu_interval))
            _reader.ram_interval = max(2.0, float(ram_interval))
        return _reader


def close_reader():
    """Dung LhmReader dung chung khi thoat app."""
    global _reader
    with _lock:
        r, _reader = _reader, None
    if r is not None:
        r.stop()


def virtual(values):
    """Gom ve 2 cam bien tong hop cho man main."""
    out = {}
    for want in ("CPU / Core (Tctl/Tdie)", "CPU / Core (Tctl)", "CPU / CCDs Max (Tdie)"):
        if want in values:
            out["cpu"] = values[want]
            break
    rams = [v for k, v in values.items() if k.startswith("RAM / ") and v[1] == "°C" and 0 < v[0] < 150]
    if rams:
        out["ram"] = max(rams, key=lambda x: x[0])
    return out
