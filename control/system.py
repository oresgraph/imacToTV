"""Estado de la iMac: disco, memoria, temperatura, red y velocidad de internet."""
import glob
import os
import shutil
import threading
import time
import urllib.request

EVERY = 6 * 3600  # segundos entre mediciones automáticas
SPEED_URL = "https://speed.cloudflare.com"
AGENT = {"User-Agent": "Mozilla/5.0 TVCasera/1.0"}


def _read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return ""


def network():
    """Por dónde sale a internet: 'cable', 'wifi' o None."""
    routes = []
    for line in _read("/proc/net/route").splitlines()[1:]:
        f = line.split()
        if len(f) > 7 and f[1] == "00000000" and f[7] == "00000000":
            routes.append((int(f[6]), f[0]))
    if not routes:
        return None
    return "wifi" if os.path.isdir(f"/sys/class/net/{min(routes)[1]}/wireless") else "cable"


def temperature():
    best = None
    for folder in glob.glob("/sys/class/hwmon/hwmon*"):
        if _read(folder + "/name").strip() in ("coretemp", "k10temp"):
            for path in glob.glob(folder + "/temp*_input"):
                value = _read(path).strip()
                if value.isdigit():
                    best = max(best or 0, round(int(value) / 1000))
    return best


def info():
    disk = shutil.disk_usage("/")
    mem = {k: int(v.split()[0]) * 1024 for k, _, v in
           (line.partition(":") for line in _read("/proc/meminfo").splitlines()) if v.strip()}
    total, free = mem.get("MemTotal"), mem.get("MemAvailable")
    return {"disk_free": disk.free, "disk_total": disk.total,
            "memory_used": total - free if total and free else None, "memory_total": total,
            "temperature": temperature(), "network": network(), "speed": speed.public()}


_cpu, _most = None, 0


def _cpu_use():
    """Uso del procesador desde la vez anterior, en %."""
    global _cpu
    now = [int(n) for n in _read("/proc/stat").split("\n", 1)[0].split()[1:9]]
    old, _cpu = _cpu, now
    if not old or not now or sum(now) <= sum(old):
        return None
    idle = now[3] + now[4] - old[3] - old[4]
    return max(0, min(100, round(100 - 100 * idle / (sum(now) - sum(old)))))


_cpu_use()  # punto de partida


def _containers():
    """Contenedores de Docker en marcha, y cuántos llegó a haber desde que arrancó el control.
    Se cuentan en el sistema: así la sesión de la tele no necesita permisos sobre Docker."""
    global _most
    now = len(glob.glob("/sys/fs/cgroup/system.slice/docker-*.scope"))
    _most = max(_most, now)
    return now, _most


def facts():
    """Datos para el protector, en grupos que se turnan con la hora."""
    def item(value, unit="", icon=None, label=None, warn=False):
        return {"value": str(value), "unit": unit, "icon": icon, "label": label, "warn": warn}

    s, cpu, (running, total) = info(), _cpu_use(), _containers()
    first, second = [], []
    if cpu is not None:
        first.append(item(cpu, "%", label="CPU"))
    if s["memory_used"]:
        used = round(100 * s["memory_used"] / s["memory_total"])
        first.append(item(used, "%", label="RAM", warn=used >= 90))
    if s["temperature"]:
        first.append(item(s["temperature"], "°C", icon="temp", warn=s["temperature"] >= 90))
    disk = shutil.disk_usage("/")
    used = round(100 * disk.used / (disk.used + disk.free))  # sin lo reservado, como hace df
    second.append(item(used, "%", icon="disk", warn=used >= 90))
    if total:
        second.append(item(f"{running}/{total}", icon="docker", warn=running < total))
    if s["speed"]["down"]:
        second.append(item(round(s["speed"]["down"]), icon="down"))
        second.append(item(round(s["speed"]["up"]), "Mbps", icon="up"))
    return [group for group in (first, second) if group]


class Speed:
    """Mide con el servicio público de Cloudflare: unos segundos y hasta unos 30 MB."""

    def __init__(self):
        self.result = {"down": None, "up": None, "ping": None, "at": None, "error": False}
        self.running = threading.Lock()

    def public(self):
        return {**self.result, "running": self.running.locked()}

    def start(self):
        if self.running.acquire(blocking=False):
            threading.Thread(target=self._measure, daemon=True).start()

    def _measure(self):
        try:
            new = {"ping": self._ping(), "down": self._down(), "up": self._up(), "error": False}
        except OSError as e:
            print(f"Velocidad de internet: {e}", flush=True)
            new = {"down": None, "up": None, "ping": None, "error": True}
        finally:
            self.running.release()
        self.result = {**new, "at": time.time()}

    @staticmethod
    def _open(path, data=None):
        return urllib.request.urlopen(urllib.request.Request(SPEED_URL + path, data=data, headers=AGENT), timeout=10)

    def _ping(self):
        times = []
        for _ in range(3):
            start = time.monotonic()
            self._open("/__down?bytes=0").close()
            times.append(time.monotonic() - start)
        return round(min(times) * 1000 / 3)  # cada petición son tres idas y vueltas

    def _down(self):
        with self._open("/__down?bytes=25000000") as r:
            start = time.monotonic()
            got = 0
            # El primer segundo no cuenta: la conexión todavía está acelerando
            base, base_at = 0, start
            while time.monotonic() - start < 7 and (chunk := r.read(65536)):
                got += len(chunk)
                if not base and time.monotonic() - start > 1:
                    base, base_at = got, time.monotonic()
            end = time.monotonic()
        if got - base < 2_000_000:
            base, base_at = 0, start
        return round((got - base) * 8 / 1e6 / max(end - base_at, .001), 1)

    def _up(self):
        start = time.monotonic()
        self._open("/__up", b"0" * 4_000_000).close()
        return round(32 / (time.monotonic() - start), 1)

    def watch(self, busy):
        """Mide al arrancar y cada tantas horas, si no se está viendo nada."""
        def loop():
            time.sleep(20)
            while True:
                old = time.time() - (self.result["at"] or 0)
                if old > (600 if self.result["error"] else EVERY) and not busy():
                    self.start()
                time.sleep(60)
        threading.Thread(target=loop, daemon=True).start()


speed = Speed()
