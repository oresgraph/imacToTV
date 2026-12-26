"""Fotos del protector de pantalla: las del celular y las libres de Wikimedia Commons.

Las del celular se quedan en esta máquina. Las de internet se bajan de a pocas y se guardan
para no pedirlas cada vez; siempre se muestra el autor y la licencia."""
import html
import json
import os
import random
import re
import threading
import time
import urllib.parse
import urllib.request
import uuid

MINE = os.environ.get("TV_PHOTOS_DIR", os.path.expanduser("~/.local/share/tv-casera/photos"))
WEB = os.environ.get("TV_PHOTOS_CACHE", os.path.expanduser("~/.cache/tv-casera-photos"))
MAX_BYTES = 12 * 1024 * 1024
MAX_MINE = 300
KEEP, BATCH, REFRESH = 60, 20, 12 * 3600  # fotos guardadas por tema, por descarga, y cada cuánto
API = "https://commons.wikimedia.org/w/api.php?"
AGENT = {"User-Agent": "TVCasera/1.0 (home TV screensaver)"}
TOPICS = {
    "landscapes": ('incategory:"Featured pictures of landscapes"', 'incategory:"Quality images of landscapes"'),
    "space": ('deepcat:"Featured pictures of astronomy"',),
}


def _files(folder, prefix=""):
    try:
        return sorted(n for n in os.listdir(folder) if n.startswith(prefix) and n.endswith(".jpg"))
    except OSError:
        return []


def mine():
    """Ids de las fotos subidas, la más nueva primero."""
    names = _files(MINE)
    return [n[:-4] for n in sorted(names, key=lambda n: os.path.getmtime(os.path.join(MINE, n)), reverse=True)]


def _path(photo_id):
    if not re.fullmatch(r"[0-9a-f]{32}", photo_id):
        raise ValueError("No existe")
    return os.path.join(MINE, photo_id + ".jpg")


def _check(data):
    if not data.startswith(b"\xff\xd8\xff"):  # el celular ya las convierte a JPEG
        raise ValueError("Esa foto no se puede leer")


def add(data):
    _check(data)
    if len(_files(MINE)) >= MAX_MINE:
        raise ValueError("Ya hay muchas fotos. Borra algunas primero")
    os.makedirs(MINE, mode=0o700, exist_ok=True)
    photo_id = uuid.uuid4().hex
    path = _path(photo_id)
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)
    return photo_id


def replace(photo_id, data):
    """Cambia una foto por su versión girada, sin moverla de lugar en la lista."""
    _check(data)
    path = _path(photo_id)
    try:
        when = os.path.getmtime(path)
    except OSError:
        raise ValueError("No existe") from None
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.utime(path + ".tmp", (when, when))
    os.replace(path + ".tmp", path)
    return photo_id


def read(photo_id):
    """Una foto propia (por su id) o una de internet ya guardada (por su nombre)."""
    web = re.fullmatch(r"[a-z]+-\d+\.jpg", photo_id)
    try:
        with open(os.path.join(WEB, photo_id) if web else _path(photo_id), "rb") as f:
            return f.read()
    except OSError:
        raise ValueError("No existe") from None


def delete(photo_id):
    try:
        os.remove(_path(photo_id))
    except FileNotFoundError:
        raise ValueError("No existe") from None


def backgrounds(source):
    """Fondos para el inicio de la tele: los mismos del protector, o los que haya."""
    own = [{"url": "/api/photos/" + i, "credit": ""} for i in mine()]
    web = []
    for name in _files(WEB):
        try:
            with open(os.path.join(WEB, name[:-4] + ".json"), encoding="utf-8") as f:
                web.append({"url": "/api/photos/" + name, "credit": json.load(f)})
        except (OSError, ValueError):
            pass  # sin su autor no se muestra
    return {"mine": own, "web": web}.get(source) or own + web


# ------------------------------------------------------------------- internet
def _get(url, limit):
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=20) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("demasiado grande")
    return data


def _download(topic):
    query = urllib.parse.urlencode({
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
        "gsrsearch": random.choice(TOPICS[topic]) + " filetype:bitmap", "gsrsort": "random",
        "gsrlimit": BATCH, "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": 1920, "iiextmetadatafilter": "Artist|LicenseShortName"})
    found = json.loads(_get(API + query, 4 * 1024 * 1024)).get("query", {}).get("pages", {})
    os.makedirs(WEB, exist_ok=True)
    for key, page in found.items():
        info = page["imageinfo"][0]
        ratio = info["width"] / info["height"]
        path = os.path.join(WEB, f"{topic}-{int(key)}.jpg")
        # Solo horizontales, y no panorámicas tan largas que se vería un pedacito
        if info["mime"] != "image/jpeg" or info["width"] < 1920 or not 1.2 < ratio < 2.4 or os.path.exists(path):
            continue
        meta = info.get("extmetadata", {})
        text = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", meta.get(k, {}).get("value", "")))).strip()
                for k in ("Artist", "LicenseShortName")]
        try:
            data = _get(info["thumburl"].split("?")[0], MAX_BYTES)
            if not data.startswith(b"\xff\xd8\xff"):
                continue
            with open(path[:-4] + ".json", "w", encoding="utf-8") as f:
                json.dump(" · ".join([t[:60] for t in text if t] + ["Wikimedia Commons"]), f, ensure_ascii=False)
            with open(path + ".tmp", "wb") as f:
                f.write(data)
            os.replace(path + ".tmp", path)
        except (OSError, ValueError) as e:
            print(f"Fotos: {e}", flush=True)
        time.sleep(1)  # sin apuro: es un servicio gratuito
    old = sorted((os.path.join(WEB, n) for n in _files(WEB, topic)), key=os.path.getmtime)
    for path in old[:-KEEP]:
        for p in (path, path[:-4] + ".json"):
            try:
                os.remove(p)
            except OSError:
                pass


class Album:
    """Reparte las fotos sin repetir hasta haberlas mostrado todas."""

    def __init__(self):
        self.bag, self.key, self.last = [], None, None
        self.tried = {}
        self.busy = threading.Lock()

    @staticmethod
    def _topics(cfg):
        if cfg["saver_source"] not in ("web", "mix"):
            return []
        return list(TOPICS) if cfg["saver_topic"] == "all" else [cfg["saver_topic"]]

    def refresh(self, cfg):
        """Baja fotos nuevas en segundo plano, si hace falta."""
        def work():
            if not self.busy.acquire(blocking=False):
                return
            try:
                for topic in self._topics(cfg):
                    wait = REFRESH if len(_files(WEB, topic)) >= 5 else 300
                    if time.monotonic() - self.tried.get(topic, -REFRESH) < wait:
                        continue
                    self.tried[topic] = time.monotonic()
                    try:
                        _download(topic)
                    except Exception as e:
                        print(f"Fotos de internet: {e}", flush=True)
            finally:
                self.busy.release()
        if self._topics(cfg):
            threading.Thread(target=work, daemon=True).start()

    def next(self, cfg):
        """Devuelve (jpeg, crédito), o None si no hay fotos."""
        source = cfg["saver_source"]
        paths = [os.path.join(MINE, n) for n in _files(MINE)] if source in ("mine", "mix") else []
        for topic in self._topics(cfg):
            paths += [os.path.join(WEB, n) for n in _files(WEB, topic)]
        available = set(paths)
        if self.key != available:  # fotos nuevas, borradas u otro origen
            self.bag, self.key = [], available
        while available:
            if not self.bag:
                self.bag = random.sample(paths, len(paths))
                if len(paths) > 1 and self.bag[-1] == self.last:
                    self.bag.reverse()
            path = self.last = self.bag.pop()
            try:
                with open(path, "rb") as f:
                    data = f.read()
            except OSError:
                self.key = None
                return None
            try:
                with open(path[:-4] + ".json", encoding="utf-8") as f:
                    return data, json.load(f)
            except (OSError, ValueError):
                return data, ""
        return None
