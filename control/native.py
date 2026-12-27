"""Juegos instalados en la iMac (Doom y otros). Se abren encima de Chrome y los celulares
los manejan como si fueran el teclado."""
import ctypes
import functools
import glob
import os
import shutil
import struct
import subprocess
import threading
import time
import zipfile
import zlib

import webgames
from titles import TITLES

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


def blobwars(_players):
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
                              "wad": wad, "command": lambda _, w=wad: doom(w), "keys": DOOM_KEYS, "labels": labels})
        own = {os.path.basename(p).lower(): p for p in glob.glob(WADS + "/*") if p.lower().endswith(".wad")}
        for file, name in (("doom1.wad", "Doom (demo)"), ("doom.wad", "Doom"), ("doom2.wad", "Doom II")):
            if file in own:
                games.append({"id": file[:-4], "name": name, "about": "Tu propia copia.", "colors": ["#b3261e", "#3b0a07"],
                              "wad": own[file], "command": lambda _, w=own[file]: doom(w), "keys": DOOM_KEYS, "labels": labels})
    for game in TITLES + OTHERS:
        if shutil.which(game["program"]):
            games.append(game)
    return games + webgames.catalog()


OTHERS = [
    {"id": "blobwars", "name": "Blob Wars", "about": "Acción y disparos en 2D: rescata a tu equipo.", "colors": ["#c98a16", "#4d2c05"],
     "program": "blobwars", "command": blobwars, "labels": {"a": "Disparar", "b": "Saltar", "x": "Jetpack"},
     "keys": {"up": ["Up"], "down": ["Down"], "left": ["Left"], "right": ["Right"], "a": ["Control_L", "Return"],
              "b": ["Up"], "x": ["space"], "start": ["Escape"]}},
    {"id": "supertux", "name": "SuperTux", "about": "Corre y salta con el pingüino Tux.", "colors": ["#2b7fd4", "#0d2f5c"],
     "program": "supertux2", "command": lambda _: ["supertux2", "--fullscreen"], "labels": {"a": "Saltar", "b": "Disparar", "x": "Aceptar"},
     "keys": {"up": ["Up"], "down": ["Down"], "left": ["Left"], "right": ["Right"], "a": ["space"],
              "b": ["Control_L"], "x": ["Return"], "start": ["Escape"]}},
]


# Portadas: salen de los archivos de cada juego instalado, no de este proyecto
GAMES_DIR = "/usr/share/games/"
COVERS = {
    "kart": "supertuxkart/data/tracks/battleisland/battleisland_screenshot.jpg",
    "hedgewars": "hedgewars/Data/Maps/Islands/map.png",
    "etr": "etr/courses/extras/wild_ride/preview.png",
    "blobwars": "blobwars/gfx/main/licensePic.png",
    "supertux": "supertux2/images/background/christmas/intro.jpg",
}


def cover(game_id):
    """(imagen, tipo) de la portada, o None si no hay."""
    try:
        if str(game_id).startswith("web-"):
            return webgames.cover(game_id)
        if game_id in COVERS:
            with open(GAMES_DIR + COVERS[game_id], "rb") as f:
                return f.read(), "image/png" if COVERS[game_id].endswith("png") else "image/jpeg"
        if game_id == "openarena":
            with zipfile.ZipFile(GAMES_DIR + "openarena/baseoa/pak1-maps.pk3") as z:
                return z.read("levelshots/oasago2.jpg"), "image/jpeg"
        wad = next((g["wad"] for g in catalog() if g["id"] == game_id and "wad" in g), None)
        return (_doom_title(wad), "image/png") if wad else None
    except (OSError, KeyError, ValueError, IndexError, struct.error, zipfile.BadZipFile):
        return None


@functools.lru_cache(maxsize=4)
def _doom_title(wad):
    """La pantalla de título que trae un Doom, convertida a PNG."""
    with open(wad, "rb") as f:
        _, count, start = struct.unpack("<4sii", f.read(12))
        f.seek(start)
        table, lumps = f.read(16 * count), {}
        for at, size, name in struct.iter_unpack("<ii8s", table):
            lumps[name.rstrip(b"\0")] = at, size

        def lump(name):
            f.seek(lumps[name][0])
            return f.read(lumps[name][1])
        pic, palette = lump(b"TITLEPIC"), lump(b"PLAYPAL")[:768]
    if pic.startswith(b"\x89PNG"):
        return pic
    # Formato de Doom: por columnas, y cada columna en tramos de píxeles
    width, height = struct.unpack("<HH", pic[:4])
    rows = [bytearray(width) for _ in range(height)]
    for x in range(width):
        at = struct.unpack_from("<I", pic, 8 + 4 * x)[0]
        while pic[at] != 255:
            top, size = pic[at], pic[at + 1]
            for i in range(min(size, height - top)):
                rows[top + i][x] = pic[at + 3 + i]
            at += size + 4

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 3, 0, 0, 0))
            + chunk(b"PLTE", palette) + chunk(b"IDAT", zlib.compress(b"".join(b"\0" + r for r in rows)))
            + chunk(b"IEND", b""))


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

    def start(self, game_id, players=()):
        game = next((g for g in catalog() if g["id"] == game_id), None)
        if not game:
            raise ValueError("Ese juego no está instalado")
        self.stop()
        with self.lock:
            self.keyboard = self.keyboard or Keyboard()
            log = open(HOME + "/.cache/tv-juego.log", "w")
            self.process = subprocess.Popen(game["command"](players), cwd=HOME, stdin=subprocess.DEVNULL, stdout=log,
                                            stderr=subprocess.STDOUT)
            log.close()
            self.game, self.held, self.slot = game, {}, -1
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

    def _keys(self, player):
        """Las teclas de ese jugador: propias si el juego admite varios, o las mismas para todos."""
        pads = self.game.get("pads")
        return pads[(player - 1) % len(pads)] if pads else self.game["keys"]

    def press(self, player, button, down):
        with self.lock:
            if not self.game:
                return
            keys = self._keys(player)
            if self.game.get("cruise") and down:
                # Al tocar A queda acelerando solo, para tener el pulgar libre; abajo o pausa lo sueltan
                if button in ("a", "down", "start"):
                    self._hold(player, keys["go"][0], False)
                if button == "a":
                    self._hold(player, keys["go"][0], True)
            for key in keys.get(button, []):
                if key.startswith("@"):
                    if down:
                        self._weapon(key)
                else:
                    self._hold(player, key, down)

    def _hold(self, player, key, down):
        who = self.held.setdefault(key, set())
        before = bool(who)
        (who.add if down else who.discard)(player)
        if bool(who) != before:
            self.keyboard.set(key, down)

    def _weapon(self, key):
        """Las armas van en grupos (F1, F2…): pasa al grupo siguiente o a otra del mismo."""
        slots = self.game["slots"]
        self.slot = (self.slot + (key == "@next" or self.slot < 0)) % len(slots)
        self.keyboard.set(slots[self.slot], True)
        self.keyboard.set(slots[self.slot], False)

    def release(self, player):
        """El celular se desconectó con botones pulsados."""
        with self.lock:
            for key, who in self.held.items():
                if player in who:
                    self._hold(player, key, False)

    def _release_all(self):
        for key, who in self.held.items():
            if who:
                self.keyboard.set(key, False)
        self.held = {}


runner = Runner()
