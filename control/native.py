"""Juegos instalados en la iMac (Doom y otros). Se abren encima de Chrome y los celulares
los manejan como si fueran el teclado."""
import ctypes
import glob
import os
import shutil
import subprocess
import threading
import time

os.environ["PATH"] += ":/usr/games"  # ahí deja Ubuntu los juegos
WADS = "/srv/media/juegos/doom"  # para poner tus propios Doom (DOOM.WAD, DOOM2.WAD…)
HOME = os.path.expanduser("~")

DOOM_KEYS = {"up": ["Up"], "down": ["Down"], "left": ["Left"], "right": ["Right"],
             "a": ["Control_L", "Return"], "b": ["space"], "x": ["Shift_L"], "y": ["m"], "start": ["Escape"]}


def doom(wad):
    folder = HOME + "/.config/tv-doom"
    os.makedirs(folder, exist_ok=True)
    # chocolate-doom completa lo que falte y conserva lo demás; aquí solo va lo nuestro
    for name, text in (("tv.cfg", "screenblocks 10\nshow_messages 1\n"),
                       ("tv-extra.cfg", "fullscreen 1\nkey_nextweapon 50\naspect_ratio_correct 1\ngrabmouse 0\n")):
        if not os.path.exists(f"{folder}/{name}"):
            with open(f"{folder}/{name}", "w") as f:
                f.write(text)
    return ["chocolate-doom", "-iwad", wad, "-config", folder + "/tv.cfg", "-extraconfig", folder + "/tv-extra.cfg",
            "-savedir", folder, "-nomouse"]


def blobwars():
    config = HOME + "/.parallelrealities/blobwars/config"
    if not os.path.exists(config):  # la primera vez, en pantalla completa (el primer 1 de la segunda línea)
        os.makedirs(os.path.dirname(config), exist_ok=True)
        with open(config, "w") as f:
            f.write("2.000000 1\n1 100 128 2 10 0 1\n")
    return ["blobwars"]


def catalog():
    """Juegos que se pueden abrir ahora mismo."""
    games = []
    labels = {"a": "Disparar", "b": "Abrir", "x": "Correr", "y": "Arma"}
    if shutil.which("chocolate-doom"):
        for wad, name, about in (("/usr/share/games/doom/freedoom1.wad", "Doom (Freedoom)", "Dispara y busca la salida. Versión libre de Doom."),):
            if os.path.exists(wad):
                games.append({"id": "doom", "name": name, "about": about, "colors": ["#b3261e", "#3b0a07"],
                              "command": lambda w=wad: doom(w), "keys": DOOM_KEYS, "labels": labels})
        own = {os.path.basename(p).lower(): p for p in glob.glob(WADS + "/*") if p.lower().endswith(".wad")}
        for file, name in (("doom1.wad", "Doom (demo)"), ("doom.wad", "Doom"), ("doom2.wad", "Doom II")):
            if file in own:
                games.append({"id": file[:-4], "name": name, "about": "Tu propia copia.", "colors": ["#b3261e", "#3b0a07"],
                              "command": lambda w=own[file]: doom(w), "keys": DOOM_KEYS, "labels": labels})
    for game in OTHERS:
        if shutil.which(game["program"]):
            games.append(game)
    return games


OTHERS = [
    {"id": "blobwars", "name": "Blob Wars", "about": "Acción y disparos en 2D: rescata a tu equipo.", "colors": ["#c98a16", "#4d2c05"],
     "program": "blobwars", "command": blobwars, "labels": {"a": "Disparar", "b": "Saltar", "x": "Jetpack"},
     "keys": {"up": ["Up"], "down": ["Down"], "left": ["Left"], "right": ["Right"], "a": ["Control_L", "Return"],
              "b": ["Up"], "x": ["space"], "start": ["Escape"]}},
    {"id": "supertux", "name": "SuperTux", "about": "Corre y salta con el pingüino Tux.", "colors": ["#2b7fd4", "#0d2f5c"],
     "program": "supertux2", "command": lambda: ["supertux2", "--fullscreen"], "labels": {"a": "Saltar", "b": "Disparar", "x": "Aceptar"},
     "keys": {"up": ["Up"], "down": ["Down"], "left": ["Left"], "right": ["Right"], "a": ["space"],
              "b": ["Control_L"], "x": ["Return"], "start": ["Escape"]}},
]


class Keyboard:
    """Teclas por XTest: sin abrir un programa por cada botón, responde al instante."""

    def __init__(self):
        self.x = ctypes.CDLL("libX11.so.6")
        self.test = ctypes.CDLL("libXtst.so.6")
        self.x.XOpenDisplay.restype = ctypes.c_void_p
        self.x.XStringToKeysym.restype = ctypes.c_ulong
        self.x.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        self.x.XFlush.argtypes = [ctypes.c_void_p]
        self.test.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
        self.display = self.x.XOpenDisplay(None)
        if not self.display:
            raise OSError("sin pantalla")

    def set(self, key, down):
        code = self.x.XKeysymToKeycode(self.display, self.x.XStringToKeysym(key.encode()))
        self.test.XTestFakeKeyEvent(self.display, code, int(down), 0)
        self.x.XFlush(self.display)


class Runner:
    def __init__(self):
        self.lock = threading.RLock()
        self.process = self.game = self.keyboard = None
        self.held = {}  # tecla → jugadores que la tienen pulsada
        self.on_change = lambda: None

    def public(self):
        """Lo que necesita saber el mando, o None si no hay ningún juego abierto."""
        game = self.game
        return game and {"name": game["name"], "labels": game["labels"]}

    def start(self, game_id):
        game = next((g for g in catalog() if g["id"] == game_id), None)
        if not game:
            raise ValueError("Ese juego no está instalado")
        self.stop()
        with self.lock:
            self.keyboard = self.keyboard or Keyboard()
            log = open(HOME + "/.cache/tv-juego.log", "w")
            self.process = subprocess.Popen(game["command"](), cwd=HOME, stdin=subprocess.DEVNULL, stdout=log,
                                            stderr=subprocess.STDOUT)
            log.close()
            self.game, self.held = game, {}
            threading.Thread(target=self._wait, args=(self.process,), daemon=True).start()
        self.on_change()

    def _wait(self, process):
        process.wait()
        with self.lock:
            if self.process is not process:
                return
            self._release_all()
            self.process = self.game = None
        self.on_change()

    def stop(self):
        with self.lock:
            process = self.process
            if not process:
                return
            self._release_all()
            process.terminate()
        for _ in range(30):
            if process.poll() is not None:
                break
            time.sleep(.1)
        else:
            process.kill()
        self._wait(process)

    def press(self, player, button, down):
        with self.lock:
            if not self.game:
                return
            for key in self.game["keys"].get(button, []):
                who = self.held.setdefault(key, set())
                before = bool(who)
                (who.add if down else who.discard)(player)
                if bool(who) != before:
                    self.keyboard.set(key, down)

    def release(self, player):
        """El celular se desconectó con botones pulsados."""
        for button in (self.game or {}).get("keys", {}):
            self.press(player, button, False)

    def _release_all(self):
        for key, who in self.held.items():
            if who:
                self.keyboard.set(key, False)
        self.held = {}


runner = Runner()
