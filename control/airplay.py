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

    def _read(self, line):
        if m := re.match(r"connection request from (.+?) \(", line):
            self.name = m.group(1)[:40]
        elif re.search(r"starting mirroring|start audio connection", line):
            if not self.client:
                self.client = self.name or "AirPlay"
                threading.Thread(target=self.on_start, daemon=True).start()
        elif m := re.search(r"(Accepted .*|closed for) socket (\d+)", line):
            (self.sockets.discard if m.group(1) == "closed for" else self.sockets.add)(m.group(2))
            if not self.sockets:
                self.client = None
        elif "ERROR" in line:
            print(f"AirPlay: {line}", flush=True)
