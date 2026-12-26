"""Estado de la iMac: disco, memoria, temperatura, red y velocidad de internet."""
import glob
import os
import shutil
import socket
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


SERVICES = (("Jellyfin", 8096), ("Portainer", 9443))
_cpu, _seen = None, set()


def _cpu_use():
    """Uso del procesador desde la vez anterior, en %."""
    global _cpu
    now = [int(n) for n in _read("/proc/stat").split("\n", 1)[0].split()[1:9]]
    old, _cpu = _cpu, now
    if not old or not now or sum(now) <= sum(old):
        return None
    idle = now[3] + now[4] - old[3] - old[4]
    return max(0, min(100, round(100 - 100 * idle / (sum(now) - sum(old)))))


def _services():
    """Los que responden, y los que respondían y dejaron de hacerlo."""
    up, down = [], []
    for name, port in SERVICES:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
            _seen.add(name)
            up.append(name)
        except OSError:
            if name in _seen:
                down.append(name)
    return up, down


def facts(t, comma=True):
    """Datos cortos para el protector: [[nombre, valor]]. `t` traduce."""
    def num(v, digits=0):
        text = f"{v:.{digits}f}"
        return text.replace(".", ",") if comma else text

    s, cpu, (up, down) = info(), _cpu_use(), _services()
    net, out = s["speed"], []
    if s["temperature"]:
        out.append([t("Temperatura"), f"{s['temperature']} °C"])
    if cpu is not None:
        out.append([t("Procesador"), f"{cpu} %"])
    if s["memory_used"]:
        out.append([t("Memoria"), t("{a} de {b} GB").format(
            a=num(s["memory_used"] / 2 ** 30, 1), b=num(s["memory_total"] / 2 ** 30, 1))])
    out.append([t("Disco"), t("{a} GB libres").format(a=num(s["disk_free"] / 1e9))])
    if not s["network"]:
        out.append([t("Internet"), t("Sin conexión")])
    elif net["down"]:
        out.append([t("Internet"), f"↓ {num(net['down'])}  ↑ {num(net['up'])} Mbps"])
    if down:
        out.append([t("Sin respuesta"), ", ".join(down)])
    if up:
        out.append([t("En marcha"), ", ".join(up)])
    minutes = int(float((_read("/proc/uptime") or "0").split()[0]) // 60)
    if minutes:
        n, unit = (minutes, "min") if minutes < 60 else (minutes // 60, "h") if minutes < 2880 else (minutes // 1440, t("días"))
        out.append([t("Encendida hace"), f"{n} {unit}"])
    return out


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
