"""Juegos web que se agregan pegando un enlace: de GitHub, de itch.io o de cualquier página.

No se instala nada en la iMac. Cada juego se abre en un Chrome aparte, con su propio perfil:
no ve las sesiones de Netflix o Google ni puede dar órdenes a la tele."""
import hashlib
import html
import ipaddress
import json
import os
import re
import shlex
import socket
import threading
import urllib.error
import urllib.parse
import urllib.request

FOLDER = os.environ.get("TV_GAMES_DIR", os.path.expanduser("~/.config/tv-casera-juegos"))
FILE = os.path.join(FOLDER, "juegos.json")
AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36"
MAX_GAMES = 40
COLORS = (["#0e8f8a", "#063b45"], ["#c2417c", "#4a1131"], ["#5b6ee1", "#1d2560"], ["#b8601c", "#472006"],
          ["#4d9a3a", "#173d12"], ["#8a55c9", "#321656"])
MOVES = {"arrows": {"up": ["Up"], "down": ["Down"], "left": ["Left"], "right": ["Right"]},
         "wasd": {"up": ["w"], "down": ["s"], "left": ["a"], "right": ["d"]}}
BUTTONS = {"a": ["space"], "b": ["Return"], "x": ["x"], "y": ["z"], "start": ["Escape"]}
LABELS = {"a": "Espacio", "b": "Enter", "x": "X", "y": "Z"}

# Probados: código abierto y gratis
SUGGESTED = [
    {"url": "https://github.com/BKcore/HexGL", "name": "HexGL", "about": "Carreras futuristas en 3D.",
     "play": "https://hexgl.bkcore.com/play/"},
    {"url": "https://github.com/wwwtyro/Astray", "name": "Astray", "about": "Lleva la bola a la salida del laberinto."},
    {"url": "https://github.com/ellisonleao/clumsy-bird", "name": "Clumsy Bird", "about": "Vuela entre los tubos con un solo botón."},
    {"url": "https://github.com/wayou/t-rex-runner", "name": "T-Rex Runner", "about": "El dinosaurio que salta cactus."},
    {"url": "https://github.com/gabrielecirulli/2048", "name": "2048", "about": "Junta los números iguales hasta 2048."},
    {"url": "https://github.com/doublespeakgames/adarkroom", "name": "A Dark Room", "about": "Aventura de texto. Se juega con el puntero."},
]
_lock = threading.Lock()


# ------------------------------------------------------------------ descargas
def _check(url):
    """Solo páginas públicas: un enlace no debe servir para mirar dentro de la red de casa."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("Ese enlace no es válido")
    try:
        found = socket.getaddrinfo(parts.hostname, parts.port or 443, type=socket.SOCK_STREAM)
    except (OSError, ValueError, UnicodeError):
        raise ValueError("No encontré esa página. Revisa el enlace") from None
    if not all(ipaddress.ip_address(a[4][0].split("%")[0]).is_global for a in found):
        raise ValueError("Ese enlace no es válido")


class _Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_opener = urllib.request.build_opener(_Redirect)


def _get(url, limit=1_500_000, timeout=8):
    """(dirección final, tipo, contenido)"""
    _check(url)
    with _opener.open(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=timeout) as r:
        return r.geturl(), r.headers.get_content_type(), r.read(limit)


def _page(url, timeout=8):
    final, kind, body = _get(url, timeout=timeout)
    if kind not in ("text/html", "application/xhtml+xml"):
        raise ValueError("Ese enlace no abre una página con un juego")
    return final, body.decode("utf-8", "replace")


def _meta(text):
    found = {}
    for tag in re.findall(r"<meta\b[^>]*>", text[:400_000], re.I):
        at = {k.lower(): v for k, _, v in re.findall(r"([\w:-]+)\s*=\s*([\"'])(.*?)\2", tag, re.S)}
        key = (at.get("property") or at.get("name") or "").lower()
        if key and at.get("content"):
            found.setdefault(key, html.unescape(at["content"]).strip())
    if m := re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S):
        found["title"] = html.unescape(m.group(1)).strip()
    return found


def _clean(text, size):
    text = re.sub(r"\s+", " ", text or "").strip()
    return text if len(text) <= size else text[:size - 1].rstrip(" ,.;:") + "…"


# ------------------------------------------------------- de un enlace a un juego
def _github(owner, repo):
    """La versión para jugar de un proyecto: su página de GitHub Pages o el sitio que indique."""
    info, places = {}, []
    try:
        info = json.loads(_get(f"https://api.github.com/repos/{owner}/{repo}")[2])
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ValueError("Ese proyecto de GitHub no existe o es privado") from None
    except (OSError, ValueError):
        pass  # GitHub limita las consultas por hora: se prueba con su página habitual
    if info.get("has_pages") or not info:
        places.append(f"https://{owner.lower()}.github.io/" + ("" if repo.lower() == f"{owner}.github.io".lower() else repo + "/"))
    home = (info.get("homepage") or "").strip()
    if home:
        places.append(home if "://" in home else "https://" + home)
    for place in places:
        try:
            url, text = _page(place)
        except (OSError, ValueError):
            continue
        name = re.sub(r"[-_]+", " ", info.get("name") or repo)
        return {"name": name[:1].upper() + name[1:], "about": info.get("description"), "url": url,
                "image": _meta(text).get("og:image"), "base": url}
    raise ValueError("Ese proyecto no tiene una versión para jugar en el navegador")


def _itch_frame(text):
    """itch.io pone el juego en un marco dentro de su página: se abre solo el juego."""
    m = re.search(r'data-iframe="([^"]+)"', text)
    m = re.search(r'src="([^"]+)"', html.unescape(m.group(1))) if m else \
        re.search(r'<iframe[^>]+src="((?:https:)?//[^"]*itch\.zone/[^"]+)"', text)
    url = m and urllib.parse.urljoin("https://itch.io/", html.unescape(m.group(1)))
    host = urllib.parse.urlsplit(url or "").hostname or ""
    return url if host.endswith((".itch.zone", ".itch.io")) else None


def _find(link):
    m = re.search(r"https?://\S+", link) or re.fullmatch(r"\s*([\w-]+(?:\.[\w-]+)+(?:/\S*)?)\s*", link)
    if not m:
        raise ValueError("No encontré un enlace en lo que mandaste")
    url = m.group(0).strip().rstrip(").,;!\"'")
    url = url if "://" in url else "https://" + url
    parts = urllib.parse.urlsplit(url)
    host = (parts.hostname or "").lower().removeprefix("www.")
    path = [p for p in parts.path.split("/") if p]
    if host == "github.com":
        if len(path) < 2:
            raise ValueError("Copia el enlace de un proyecto, no de un perfil")
        return _github(path[0], path[1].removesuffix(".git"))
    try:
        final, text = _page(url)
    except urllib.error.HTTPError as e:
        if e.code not in (401, 403, 429, 503):
            raise ValueError("No encontré esa página. Revisa el enlace") from None
        return {"name": host, "about": "", "url": url}  # hay sitios que solo responden a un navegador
    meta = _meta(text)
    game = {"name": meta.get("og:title") or meta.get("twitter:title") or meta.get("title") or host, "url": final, "base": final,
            "about": meta.get("og:description") or meta.get("description"), "image": meta.get("og:image")}
    if host.endswith(".itch.io"):
        if not _itch_frame(text):
            raise ValueError("Ese juego de itch.io no se juega en el navegador. Busca los que dicen «Web»")
        game["name"] = re.sub(r" by [^|]+$", "", game["name"])
        game["itch"] = True
    return game


# --------------------------------------------------------------------- guardados
def _load():
    try:
        with open(FILE, encoding="utf-8") as f:
            return [g for g in json.load(f) if isinstance(g, dict) and g.get("id") and g.get("url")]
    except (OSError, ValueError, TypeError):
        return []


def _save(games):
    os.makedirs(FOLDER, mode=0o700, exist_ok=True)
    with open(FILE + ".tmp", "w", encoding="utf-8") as f:
        json.dump(games, f, ensure_ascii=False, indent=1)
    os.replace(FILE + ".tmp", FILE)


def _picture(game):
    """Guarda la portada, para que se vea aunque la página cambie."""
    if not game.get("image"):
        return
    try:
        body = _get(urllib.parse.urljoin(game["base"], game["image"]), limit=6_000_001)[2]
        if len(body) <= 6_000_000 and _kind(body):
            os.makedirs(FOLDER, mode=0o700, exist_ok=True)
            with open(os.path.join(FOLDER, game["id"] + ".img"), "wb") as f:
                f.write(body)
    except (OSError, ValueError):
        pass


def _kind(body):
    for start, kind in ((b"\x89PNG", "image/png"), (b"\xff\xd8", "image/jpeg"), (b"GIF8", "image/gif")):
        if body.startswith(start):
            return kind
    return "image/webp" if body[:4] == b"RIFF" and body[8:12] == b"WEBP" else None


def add(link):
    link = str(link or "")[:2000]
    try:
        game = _find(link)
    except urllib.error.URLError:
        raise ValueError("No encontré esa página. Revisa el enlace") from None
    except OSError:
        raise ValueError("Esa página no responde. Prueba más tarde") from None
    preset = next((s for s in SUGGESTED if s["url"].lower() in link.lower()), {})
    game.update({k: preset[k] for k in ("name", "about") if k in preset})
    game["url"] = preset.get("play", game["url"])
    game["id"] = "web-" + hashlib.sha256(game["url"].encode()).hexdigest()[:12]
    with _lock:
        if any(g["id"] == game["id"] for g in _load()):
            raise ValueError("Ese juego ya está agregado")
    _picture(game)
    saved = {"id": game["id"], "name": _clean(game["name"], 40), "about": _clean(game.get("about"), 90), "url": game["url"],
             "link": preset.get("url", ""), "itch": bool(game.get("itch")), "move": "arrows",
             "colors": COLORS[int(game["id"][4:8], 16) % len(COLORS)]}
    with _lock:
        games = [g for g in _load() if g["id"] != saved["id"]]
        if len(games) >= MAX_GAMES:
            raise ValueError("Ya hay muchos juegos: borra alguno")
        _save(games + [saved])
    return saved


def remove(game_id):
    with _lock:
        games = _load()
        if not any(g["id"] == game_id for g in games):
            raise ValueError("Ese juego no está instalado")
        _save([g for g in games if g["id"] != game_id])
    try:
        os.remove(os.path.join(FOLDER, game_id + ".img"))
    except OSError:
        pass


def set_move(game_id, move):
    if move not in MOVES:
        raise ValueError("Ajuste no válido")
    with _lock:
        games = _load()
        for g in games:
            if g["id"] == game_id:
                g["move"] = move
        _save(games)


def public():
    games = _load()
    have = {g.get("link") for g in games}
    return {"ok": True, "games": [{**{k: g.get(k) for k in ("id", "name", "about", "colors", "move")},
                                   "cover": os.path.exists(os.path.join(FOLDER, g["id"] + ".img"))} for g in games],
            "suggested": [{k: s[k] for k in ("url", "name", "about")} for s in SUGGESTED if s["url"] not in have]}


def cover(game_id):
    if not any(g["id"] == game_id for g in _load()):
        return None
    with open(os.path.join(FOLDER, game_id + ".img"), "rb") as f:
        body = f.read()
    return body, _kind(body)


# ------------------------------------------------------------------------ jugar
def _command(game):
    url = game["url"]
    if game.get("itch"):  # la dirección del juego cambia con cada versión
        try:
            url = _itch_frame(_page(url, timeout=5)[1]) or url
        except (OSError, ValueError):
            pass
    return ["google-chrome", "--kiosk", "--user-data-dir=" + os.path.join(FOLDER, "chrome"), "--no-first-run",
            "--no-default-browser-check", "--noerrdialogs", "--disable-infobars", "--disable-session-crashed-bubble",
            "--disable-features=Translate", "--autoplay-policy=no-user-gesture-required", "--password-store=basic",
            "--deny-permission-prompts", "--host-resolver-rules=MAP localhost ~NOTFOUND, MAP 127.0.0.1 ~NOTFOUND",
            *shlex.split(os.environ.get("TV_CHROME_EXTRA_FLAGS", "")), url]


def catalog():
    return [{**g, "labels": LABELS, "keys": {**MOVES.get(g.get("move"), MOVES["arrows"]), **BUTTONS},
             "command": lambda _, g=g: _command(g)} for g in _load()]
