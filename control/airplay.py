"""AirPlay: duplicar la pantalla de un iPhone, iPad o Mac en la tele, con UxPlay.

La primera vez cada aparato pide el PIN de la tele; después queda recordado."""
import ctypes
import os
import re
import shutil
import signal
import subprocess
import threading
import time

PORT = 7100  # usa este y los dos siguientes
CONFIG = os.path.expanduser("~/.config/tv-casera-airplay")


def _die_with_server():
    ctypes.CDLL(None).prctl(1, signal.SIGTERM)  # si el control se cierra, UxPlay también


class _Message(ctypes.Structure):  # XClientMessageEvent
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p), ("window", ctypes.c_ulong), ("message_type", ctypes.c_ulong),
                ("format", ctypes.c_int), ("data", ctypes.c_long * 5), ("pad", ctypes.c_long * 24)]


class VideoWindow:
    """Trae al frente la ventana del video. UxPlay la busca solo en los 5 primeros cuadros;
    si aún no existe, se queda detrás de Chrome: se oye, pero no se ve."""

    def __init__(self):
        x = self.x = ctypes.CDLL("libX11.so.6")
        ptr, num, ref = ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER
        x.XOpenDisplay.restype = ptr
        x.XDefaultRootWindow.argtypes, x.XDefaultRootWindow.restype = [ptr], num
        x.XInternAtom.argtypes, x.XInternAtom.restype = [ptr, ctypes.c_char_p, ctypes.c_int], num
        x.XGetWindowProperty.argtypes = [ptr, num, num, ctypes.c_long, ctypes.c_long, ctypes.c_int, num,
                                         ref(num), ref(ctypes.c_int), ref(num), ref(num), ref(ptr)]
        x.XSendEvent.argtypes = [ptr, num, ctypes.c_int, ctypes.c_long, ptr]
        for f in (x.XFree, x.XCloseDisplay):
            f.argtypes = [ptr]
        x.XSync.argtypes = [ptr, ctypes.c_int]
        # Una ventana puede cerrarse mientras se la consulta: sin esto, Xlib cerraría el programa
        self.handler = ctypes.CFUNCTYPE(ctypes.c_int, ptr, ptr)(lambda *_: 0)
        x.XSetErrorHandler(self.handler)
        self.display = x.XOpenDisplay(None)
        if not self.display:
            raise OSError("sin pantalla")
        self.root = x.XDefaultRootWindow(self.display)

    def close(self):
        self.x.XCloseDisplay(self.display)

    def _atom(self, name):
        return self.x.XInternAtom(self.display, name.encode(), 0)

    def _get(self, window, name):
        kind, size, count, left, data = (ctypes.c_ulong(), ctypes.c_int(), ctypes.c_ulong(), ctypes.c_ulong(),
                                         ctypes.c_void_p())
        self.x.XGetWindowProperty(self.display, window, self._atom(name), 0, 1024, 0, 0, kind, size, count, left, data)
        if not data.value:
            return b"" if size.value == 8 else []
        cell = ctypes.c_char if size.value == 8 else ctypes.c_ulong
        value = (cell * count.value).from_address(data.value)
        value = bytes(value) if size.value == 8 else list(value)
        self.x.XFree(data)
        return value

    def _ask(self, window, name, *values):
        event = _Message(type=33, display=self.display, window=window, message_type=self._atom(name), format=32,
                         data=(ctypes.c_long * 5)(*values))
        self.x.XSendEvent(self.display, self.root, 0, 0x180000, ctypes.byref(event))

    def show(self):
        """Devuelve True si el video está delante y a pantalla completa."""
        for window in self._get(self.root, "_NET_CLIENT_LIST"):
            if b"chrome" in bytes(self._get(window, "WM_CLASS")).lower():
                continue
            full = self._atom("_NET_WM_STATE_FULLSCREEN")
            ready = full in self._get(window, "_NET_WM_STATE") and self._get(self.root, "_NET_ACTIVE_WINDOW")[:1] == [window]
            if not ready:
                self._ask(window, "_NET_WM_STATE", 1, full, 0, 2)
                self._ask(window, "_NET_ACTIVE_WINDOW", 2)
                self.x.XSync(self.display, 0)
            return ready
        return False


class AirPlay:
    def __init__(self, pin, on_start):
        self.pin, self.on_start = pin, on_start
        self.lock = threading.Lock()
        self.process = None
        self.thread = None  # uno solo, aunque se apague y encienda rápido
        self.wanted = threading.Event()
        self.name = ""      # último aparato que pidió conectarse
        self.client = None  # el que está enviando ahora
        self.sockets = set()

    def ready(self):
        """UxPlay está instalado y el PIN sirve (AirPlay exige exactamente 4 números)."""
        return bool(shutil.which("uxplay") and re.fullmatch(r"\d{4}", self.pin))

    def set(self, on):
        with self.lock:
            on = on and self.ready()
            if on and not self.thread:
                self.thread = threading.Thread(target=self._run, daemon=True)
                self.thread.start()
        if on:
            self.wanted.set()
        else:
            self.wanted.clear()
            self.stop()

    def stop(self):
        """Corta lo que se esté enviando. Si AirPlay sigue activado, vuelve a quedar disponible."""
        process = self.process
        if process:
            process.terminate()

    def _run(self):
        os.makedirs(CONFIG, mode=0o700, exist_ok=True)
        rc = CONFIG + "/uxplayrc"  # el PIN va en un archivo: en el comando lo vería cualquier usuario
        with open(os.open(rc, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
            f.write(f"pin {self.pin}\n")
        command = ["stdbuf", "-oL", "uxplay", "-n", "TV Casera", "-nh", "-p", str(PORT), "-fs", "-avdec",
                   "-as", "pulsesink", "-nohold", "-reg", CONFIG + "/aparatos", "-key", CONFIG + "/clave.pem"]
        while True:
            self.wanted.wait()
            try:
                self.process = subprocess.Popen(command, env={**os.environ, "UXPLAYRC": rc}, text=True, errors="replace",
                                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                                preexec_fn=_die_with_server)
                for line in self.process.stdout:
                    self._read(line.strip())
                self.process.wait()
            except OSError as e:
                print(f"AirPlay: {e}", flush=True)
            self.process = self.client = None
            self.sockets.clear()
            time.sleep(1.5)

    def _keep_visible(self):
        try:
            window = VideoWindow()
        except OSError as e:
            print(f"AirPlay: {e}", flush=True)
            return
        try:
            seen = False
            while self.client:
                if window.show() and not seen:
                    seen = True
                    print("AirPlay: el video se ve en la tele", flush=True)
                time.sleep(1 if seen else 0.3)
        finally:
            window.close()

    def _read(self, line):
        if m := re.match(r"connection request from (.+?) \(", line):
            self.name = m.group(1)[:40]
        elif re.search(r"starting mirroring|start audio connection", line):
            if not self.client:
                self.client = self.name or "AirPlay"
                threading.Thread(target=self.on_start, daemon=True).start()
                threading.Thread(target=self._keep_visible, daemon=True).start()
        elif m := re.search(r"(Accepted .*|closed for) socket (\d+)", line):
            (self.sockets.discard if m.group(1) == "closed for" else self.sockets.add)(m.group(2))
            if not self.sockets:
                self.client = None
        elif "ERROR" in line:
            print(f"AirPlay: {line}", flush=True)
