#!/usr/bin/env python3
"""TV Casera: control remoto web para la iMac convertida en tele.

Controla el Chrome en modo kiosco a través de su puerto de depuración
(solo accesible desde la propia iMac) y usa xdotool para teclado y ratón.
Sin dependencias fuera de Ubuntu: python3 + python3-websocket.
"""
import base64
import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time
import urllib.parse
import urllib.request
import zoneinfo
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import websocket  # paquete python3-websocket

import airplay
import dial
import game
import native
import photos
import settings
import system
import webgames

BASE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(BASE, "static")
PORT = int(os.environ.get("TV_PORT", "8080"))
PIN = os.environ.get("TV_PIN", "").strip()
CDP = "http://127.0.0.1:9222"
HOME = f"http://localhost:{PORT}/tv"  # Chrome guarda el zoom por nombre: este es solo de la tele

REGION_FILE = os.environ.get("TV_REGION_FILE",
                             os.path.expanduser("~/.config/tv-casera-region.json"))

with open(os.path.join(BASE, "apps.json"), encoding="utf-8") as _f:
    APPS = json.load(_f)  # mosaicos de la tele y del control: se editan en apps.json
LOCALES = {}  # idioma → {texto en español: traducción}. Agregar uno: locales/xx.json
for _name in sorted(os.listdir(os.path.join(BASE, "locales"))):
    if re.fullmatch(r"[a-z]{2}\.json", _name):
        with open(os.path.join(BASE, "locales", _name), encoding="utf-8") as _f:
            LOCALES[_name[:2]] = json.load(_f)
LANGUAGES = {"es": "Español", **{k: v.get("_name", k) for k, v in LOCALES.items()}}
SHORTCUTS = {"home": HOME, **{a["id"]: a["url"] for a in APPS if "url" in a}}
APP_COMMANDS = {a["id"]: a["cmd"] for a in APPS if "cmd" in a}
# Agente de usuario de una Smart TV, para que youtube.com/tv acepte el navegador.
TV_UA = ("Mozilla/5.0 (SMART-TV; Linux; Tizen 6.0) AppleWebKit/537.36 "
         "(KHTML, like Gecko) 76.0.3809.146/6.0 TV Safari/537.36")
URL_RE = re.compile(r"https?://[^\s<>\"']+")
STATIC_FILES = {"i18n.js": "text/javascript", "qr.js": "text/javascript", "trivia.json": "application/json",
                "games.html": "text/html", "play.html": "text/html",
                "index.html": "text/html", "tv.html": "text/html", "icon.svg": "image/svg+xml"}


# ---------------------------------------------------------------- Chrome (CDP)
def cdp_http(path, method="GET"):
    req = urllib.request.Request(CDP + path, method=method)
    with urllib.request.urlopen(req, timeout=5) as r:
        body = r.read().decode()
    try:
        return json.loads(body)
    except ValueError:
        return body


def pages():
    return [t for t in cdp_http("/json/list") if t.get("type") == "page"]


def main_page():
    found = pages()
    if found:
        return found[0]
    return cdp_http("/json/new?" + HOME, "PUT")


def close_extra_tabs(keep_id):
    for t in pages():
        if t["id"] != keep_id:
            try:
                cdp_http("/json/close/" + t["id"])
            except Exception:
                pass


def connect(page, timeout=5):
    return websocket.create_connection(page["webSocketDebuggerUrl"], timeout=timeout,
                                       suppress_origin=True)


def ws_call(ws, msg_id, method, params=None):
    ws.send(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
    while True:
        msg = json.loads(ws.recv())
        if msg.get("id") == msg_id:
            if "error" in msg:
                raise RuntimeError(msg["error"].get("message", "error de Chrome"))
            return msg.get("result", {})


def cdp_call(method, params=None, page=None):
    ws = connect(page or main_page())
    try:
        return ws_call(ws, 1, method, params)
    finally:
        ws.close()


def run_js(expr):
    res = cdp_call("Runtime.evaluate", {"expression": expr, "userGesture": True,
                                        "returnByValue": True})
    return res.get("result", {}).get("value")


class YouTubeTvMode:
    """Mantiene abierta una sesión de Chrome con agente de Smart TV.

    El cambio de agente dura mientras la conexión siga abierta; al cerrarla,
    Chrome vuelve a su agente normal (necesario para Netflix y el resto)."""

    def __init__(self):
        self.ws = None
        self.lock = threading.Lock()

    def start(self, url="https://www.youtube.com/tv"):
        with self.lock:
            self._stop()
            page = main_page()
            close_extra_tabs(page["id"])
            ws = connect(page, timeout=10)
            ws_call(ws, 1, "Emulation.setUserAgentOverride", {"userAgent": TV_UA})
            self._allow_local(ws)
            ws_call(ws, 20, "Page.navigate", {"url": url})
            ws.settimeout(None)
            self.ws = ws
            threading.Thread(target=self._drain, args=(ws,), daemon=True).start()

    @staticmethod
    def _allow_local(ws):
        """Deja que youtube.com (y nadie más) avise su screenId a este servidor."""
        for i, name in enumerate(("local-network-access", "loopback-network"), 10):
            try:
                ws_call(ws, i, "Browser.setPermission", {
                    "permission": {"name": name}, "setting": "granted",
                    "origin": "https://www.youtube.com"})
            except RuntimeError:
                pass  # esta versión de Chrome no conoce ese permiso

    def running(self):
        if self.ws is None:
            return False
        try:
            return any(t.get("url", "").startswith("https://www.youtube.com/tv") for t in pages())
        except Exception:
            return False

    def stop(self):
        with self.lock:
            self._stop()

    def _stop(self):
        ws, self.ws = self.ws, None
        if ws:
            try:
                ws.close()
            except Exception:
                pass

    def _drain(self, ws):
        try:
            while True:
                ws.recv()
        except Exception:
            with self.lock:
                if self.ws is ws:
                    self.ws = None


tv_mode = YouTubeTvMode()


def direct_play(url):
    """Los enlaces compartidos de Netflix abren la ficha; así empieza a reproducir."""
    return re.sub(r"^https?://(?:www\.)?netflix\.com/(?:[a-z]{2}(?:-[a-z]{2})?/)?title/(\d+).*$",
                  r"https://www.netflix.com/watch/\1", url, flags=re.I)


def open_url(text):
    text = (text or "").strip()
    if text.lower() in SHORTCUTS:
        url = SHORTCUTS[text.lower()]
    else:
        m = URL_RE.search(text)
        if not m:
            raise ValueError("No encontré un enlace en lo que mandaste")
        url = direct_play(m.group(0).rstrip(").,;!"))
    tv_mode.stop()
    page = main_page()
    close_extra_tabs(page["id"])
    cdp_call("Page.navigate", {"url": url}, page)
    host = urllib.parse.urlparse(url).hostname or ""
    if host.endswith("youtube.com") or host == "youtu.be":
        threading.Thread(target=youtube_fullscreen_later, daemon=True).start()
    return url


def youtube_fullscreen_later():
    for _ in range(10):
        time.sleep(1.5)
        try:
            ok = run_js("(()=>{const p=document.querySelector('#movie_player');"
                        "if(!p||!document.querySelector('video'))return false;"
                        "if(!document.fullscreenElement)p.requestFullscreen();return true})()")
            if ok:
                return
        except Exception:
            return


PLAY_PAUSE_JS = """(()=>{const vs=[...document.querySelectorAll('video')];
const v=vs.find(x=>x.readyState>0)||vs[0]; if(!v) return 'none';
if(v.paused){v.play();return 'play'} v.pause(); return 'pause'})()"""


MEDIA_JS = """(()=>{const vs=[...document.querySelectorAll('video,audio')];
const v=vs.find(x=>x.readyState>0&&x.duration>0); if(!v) return null;
return {paused:v.paused,ended:v.ended,time:v.currentTime,duration:isFinite(v.duration)?v.duration:null}})()"""
# Netflix y otros fallan si se les mueve el video por código: ahí se usan las flechas.
SEEK_BY_JS = ("youtube.com", "127.0.0.1", "localhost")


def seek(seconds):
    seconds = max(-600, min(600, seconds))
    host = urllib.parse.urlparse(main_page().get("url", "")).hostname or ""
    if any(host == h or host.endswith("." + h) for h in SEEK_BY_JS):
        run_js("(()=>{const v=[...document.querySelectorAll('video,audio')]"
               f".find(x=>x.readyState>0); if(v) v.currentTime+={seconds}}})()")
    else:
        xdo("key", "Right" if seconds > 0 else "Left")


# ------------------------------------------------------ teclado, ratón, volumen
def xdo(*args):
    subprocess.run(["xdotool", *args], check=False, timeout=5)


KEYS = {"up": "Up", "down": "Down", "left": "Left", "right": "Right", "enter": "Return",
        "esc": "Escape", "space": "space", "fullscreen": "f", "backspace": "BackSpace",
        "tab": "Tab"}


ZOOM_KEYS = {"in": "ctrl+equal", "out": "ctrl+minus", "reset": "ctrl+0"}


def zoom(action):
    """Cambia el tamaño del sitio abierto con el zoom de Chrome, que lo recuerda para cada uno."""
    if action not in ZOOM_KEYS:
        raise ValueError("Ajuste no válido")
    if native.runner.game or mirror.client or app_for(main_page().get("url", "")) in ("home", "games"):
        raise ValueError("Aquí no se puede cambiar el tamaño")

    def now():
        return round(run_js("devicePixelRatio") * 100)
    before = value = now()
    if not (action == "in" and before >= 300 or action == "out" and before <= 75):
        xdo("key", "--clearmodifiers", ZOOM_KEYS[action])
        for _ in range(8):
            time.sleep(.06)
            value = now()
            if value != before:
                break
    return value


def _run(*args):
    return subprocess.run(args, check=False, timeout=5, capture_output=True, text=True).stdout


# Los parlantes de la iMac saturan antes de su máximo: este nivel real es el 100 % que se muestra
VOLUME_MAX = max(10, min(100, int(os.environ.get("TV_VOLUME_MAX") or 60)))
volume_lock = threading.RLock()
last_volume = None  # lo último que se pidió: el sistema redondea y podría devolver un punto menos


def _real_volume(percent):
    return round(percent * VOLUME_MAX / 100)


def _set_volume(percent):
    global last_volume
    if shutil.which("wpctl"):
        _run("wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", f"{_real_volume(percent)}%")
    else:
        _run("pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{_real_volume(percent)}%")
    last_volume = percent


def get_volume():
    """Devuelve (porcentaje, silenciado). El 100 % es VOLUME_MAX del nivel real."""
    if shutil.which("wpctl"):
        out = _run("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@")  # "Volume: 0.45 [MUTED]"
        m = re.search(r"([\d.]+)", out)
        real, muted = (round(float(m.group(1)) * 100) if m else None), "MUTED" in out
    else:
        m = re.search(r"(\d+)%", _run("pactl", "get-sink-volume", "@DEFAULT_SINK@"))
        real = int(m.group(1)) if m else None
        muted = "yes" in _run("pactl", "get-sink-mute", "@DEFAULT_SINK@")
    if real is None:
        raise RuntimeError("no encontré la salida de audio")
    with volume_lock:
        if real > VOLUME_MAX:  # quedó más alto de antes, o lo subió otro programa
            _set_volume(100)
            return 100, muted
        if last_volume is not None and _real_volume(last_volume) == real:
            return last_volume, muted
    return round(real * 100 / VOLUME_MAX), muted


def volume(action, value=None):
    """Cambia el volumen (up, down, mute o set) y devuelve (porcentaje, silenciado)."""
    if action not in ("up", "down", "mute", "set"):
        raise ValueError("Acción de volumen desconocida")
    if shutil.which("wpctl"):
        mute = ("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@")
    else:
        mute = ("pactl", "set-sink-mute", "@DEFAULT_SINK@")
    with volume_lock:
        if action == "mute":
            _run(*mute, "toggle")
        else:
            if action != "down":
                _run(*mute, "0")
            target = int(value or 0) if action == "set" else \
                get_volume()[0] + (5 if action == "up" else -5)
            _set_volume(max(0, min(100, target)))
        return get_volume()


class VolumeOverlay:
    """Muestra el volumen encima de lo que haya en la tele, incluso a pantalla completa.

    Se dibuja dentro de la página. Si llegan varios cambios seguidos, solo pinta el último."""

    def __init__(self):
        with open(os.path.join(BASE, "volume-osd.js"), encoding="utf-8") as f:
            self.js = f.read()
        self.value = None
        self.wake = threading.Event()
        threading.Thread(target=self._loop, daemon=True).start()

    def show(self, percent, muted):
        self.value = (percent, muted)
        self.wake.set()

    def _loop(self):
        while True:
            self.wake.wait()
            self.wake.clear()
            percent, muted = self.value
            expr = f"({self.js})({percent}, {json.dumps(muted)})"
            try:
                for page in pages():
                    cdp_call("Runtime.evaluate", {"expression": expr}, page)
            except Exception as e:
                print(f"No pude mostrar el volumen: {e}", flush=True)


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 80))  # no envía nada; solo elige la interfaz de salida
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def app_for(url):
    """Id de la app a la que pertenece una dirección, o None."""
    if url.startswith(HOME):
        return "home"
    u = urllib.parse.urlparse(url)
    for a in APPS:
        mine = urllib.parse.urlparse(a.get("url", ""))
        host = (mine.hostname or "").removeprefix("www.").removeprefix("play.")
        if host and u.port == mine.port and (u.hostname or "").endswith(host):
            return a["id"]
    return None


def status():
    try:
        p = pages()
    except Exception:
        return {"ok": False, "error": "Chrome todavía no está listo"}
    out = {"ok": True, "title": "", "url": "", "app": None, "media": None, "zoom": None,
           "volume": None, "muted": False, "youtube_tv": tv_mode.ws is not None,
           "sleep": sleep_timer.public()}
    if p:
        out.update(title=p[0].get("title", ""), url=p[0].get("url", ""))
        out["app"] = app_for(out["url"])
        if out["app"] == "games":
            out["room"] = game.room.code
            if playing := native.runner.public():
                out["title"] = playing["name"]
        elif out["app"] != "home":
            try:
                out["media"], ratio = run_js(f"[{MEDIA_JS}, devicePixelRatio]")
                out["zoom"] = round(ratio * 100)
            except Exception:
                pass  # la página está cargando
    out["mirror"] = mirror.client
    try:
        out["volume"], out["muted"] = get_volume()
    except Exception:
        pass
    return out


def translate(text, lang):
    """Traduce un mensaje del servidor. Prueba también 'Volumen {n} %' y 'Aviso: detalle'."""
    table = LOCALES.get(lang, {})
    if text in table:
        return table[text]
    number = re.search(r"\d+", text)
    if number and (key := text.replace(number.group(), "{n}", 1)) in table:
        return table[key].replace("{n}", number.group())
    head, sep, detail = text.partition(": ")
    return table.get(head, head) + sep + detail


# ------------------------------------------------------- hora del país donde está
def load_region():
    try:
        with open(REGION_FILE, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_region(data):
    """El celular manda su idioma y su zona horaria, que cambia sola al viajar. Así la tele
    muestra la hora local sin consultar ningún servicio de ubicación."""
    zone = str(data.get("timezone", ""))
    try:
        if not re.fullmatch(r"[A-Za-z0-9_+\-]+(/[A-Za-z0-9_+\-]+){0,2}", zone):
            raise ValueError
        zoneinfo.ZoneInfo(zone)
    except (ValueError, OSError, zoneinfo.ZoneInfoNotFoundError):
        raise ValueError("Zona horaria desconocida") from None
    new = {"timezone": zone, "hour12": bool(data.get("hour12"))}
    if data.get("lang") in LANGUAGES:
        new["lang"] = data["lang"]
    if new != load_region():
        os.makedirs(os.path.dirname(REGION_FILE), exist_ok=True)
        with open(REGION_FILE + ".tmp", "w", encoding="utf-8") as f:
            json.dump(new, f)
        os.replace(REGION_FILE + ".tmp", REGION_FILE)


def on_every_page(expression):
    """Ejecuta algo en las páginas abiertas y devuelve lo que contestan."""
    values = []
    for page in pages():
        res = cdp_call("Runtime.evaluate", {"expression": expression, "returnByValue": True}, page)
        values.append(res.get("result", {}).get("value"))
    return values


class ScreenSaver:
    """Negro o fotos, con la hora, cuando nadie usa la tele y no hay nada reproduciéndose."""

    def __init__(self):
        with open(os.path.join(BASE, "screensaver.js"), encoding="utf-8") as f:
            self.js = f.read()
        self.lock = threading.Lock()
        self.active = self.touched = time.monotonic()  # último uso; último uso de una persona
        self.shown = False
        self.forced = None  # cuándo se pidió "Ver ahora"
        self.playing = False
        self.next_photo = 0
        self.album = photos.Album()
        self.facts, self.next_facts = [], 0
        self.sent = 0  # cuándo se mandó la última foto
        self.soon = threading.Event()
        threading.Thread(target=self._loop, daemon=True).start()

    def _call(self, show=None, photo=None, cfg=None):
        region = load_region()
        opts = {"show": show, "timezone": region.get("timezone"), "lang": region.get("lang", "es"),
                "hour12": region.get("hour12", True)}
        if cfg:
            opts.update(clock=cfg["saver_clock"], photos=cfg["saver_source"] != "black",
                        facts=self._facts(opts["lang"]) if cfg["saver_info"] and cfg["saver_clock"] else [])
        if photo:
            opts["photo"] = {"data": base64.b64encode(photo[0]).decode(), "credit": photo[1]}
        return [v for v in on_every_page(f"({self.js})({json.dumps(opts)})") if v and v["visible"]]

    def _facts(self, lang):
        if time.monotonic() >= self.next_facts:
            self.next_facts = time.monotonic() + 10
            try:
                self.facts = system.facts(lambda name: translate(name, lang))
            except Exception as e:  # un dato que falle no debe dejar la tele sin protector
                print(f"Datos del protector: {e}", flush=True)
                self.facts = []
        return self.facts

    def wake(self):
        """Hubo actividad. Devuelve True si la pantalla estaba en reposo."""
        with self.lock:
            self.active = self.touched = time.monotonic()
            self.forced = None
            was, self.shown = self.shown, False
            if was:
                self._call(show=False)
            return was

    def poke(self):
        """Actividad de un juego. No espera a Chrome, para que los botones no se retrasen."""
        if self.shown:
            self.wake()
        self.active = self.touched = time.monotonic()

    def preview(self):
        with self.lock:
            self.forced = time.monotonic()
        self.soon.set()

    def refresh(self):
        """Cambió algún ajuste: que se note enseguida si el protector está puesto."""
        self.next_photo = self.next_facts = 0
        self.album.refresh(settings.load())
        self.soon.set()

    def _loop(self):
        while True:
            self.soon.wait(1 if self.shown else 5)
            self.soon.clear()
            try:
                self.check()
            except Exception:
                pass  # Chrome está arrancando o la página está cambiando

    def check(self):
        with self.lock:
            self._step(settings.load())

    def _step(self, cfg):
        now = time.monotonic()
        if native.runner.game:  # hay un juego encima de Chrome
            self.active = now
            return
        found = self._call()
        self.playing = any(p["playing"] for p in found)
        if found:  # teclado y ratón conectados a la iMac
            self.active = max(self.active, now - min(p["idle"] for p in found))
            inputs = [p["touched"] for p in found if p["touched"] is not None]
            touched = now - min(inputs) if inputs else 0
            if touched > self.touched + .5:
                self.touched = touched
                if self.forced and touched > self.forced:
                    self.forced = None
        if self.playing:
            self.active = now
        limit = cfg["saver_minutes"] * 60
        show = bool(found) and (self.forced is not None or 0 < limit <= now - self.active)
        if show:
            photo = None
            # Recién abierto Chrome, a veces la foto se pierde: si no llegó, se manda otra
            lost = self.shown and not any(p["photo"] for p in found) and now >= self.sent + 3
            if cfg["saver_source"] != "black" and (now >= self.next_photo or lost):
                self.sent = now
                photo = self.album.next(cfg)
                self.next_photo = now + (cfg["saver_seconds"] if photo else 5)
                self.album.refresh(cfg)
            self._call(True, photo, cfg)
        elif self.shown:
            self._call(show=False)
        if not show:
            self.next_photo = 0
        self.shown = show


POWEROFF = ("sudo", "-n", "/usr/bin/systemctl", "poweroff")


def check_power_off():
    """El permiso para apagar lo da session/apagar.sudoers."""
    check = subprocess.run(["sudo", "-n", "-l", *POWEROFF[2:]], check=False, timeout=5,
                           capture_output=True)
    if check.returncode != 0:
        raise ValueError("Falta el permiso para apagar. Ejecuta actualizar.sh en la iMac")


def power_off(reason):
    """El motivo queda en el registro del sistema: journalctl -t tv-casera"""
    check_power_off()
    print(f"Apagado: {reason}", flush=True)
    subprocess.run(["logger", "-t", "tv-casera", f"Apagado: {reason}"], check=False, timeout=5)
    # Un momento después, para que el celular alcance a recibir la respuesta
    threading.Timer(1, lambda: subprocess.run(POWEROFF, check=False)).start()


def notice(text, seconds):
    """Muestra un aviso en la tele, en su idioma."""
    text = translate(text, load_region().get("lang", "es")) if text else ""
    if text and native.runner.game:  # el juego tapa los avisos: van a los mandos
        game.room.send([{"text": text, "buzz": 300}])
    try:
        on_every_page(f"({NOTICE_JS})({json.dumps(text)}, {seconds})")
    except Exception as e:
        print(f"No pude mostrar el aviso: {e}", flush=True)


class SleepTimer:
    """Apaga la tele en unos minutos o al terminar el video. Si nadie lo pide, no se apaga
    nunca, y cada temporizador vale una sola vez. Avisa un minuto antes, y
    cualquier botón durante ese minuto lo cancela."""
    WARNING = float(os.environ.get("TV_SLEEP_WARNING", 60))

    def __init__(self):
        self.lock = threading.Lock()
        self.at = self.warned = self.seen = None
        self.video = False
        threading.Thread(target=self._loop, daemon=True).start()

    def set(self, minutes=0, video=False):
        minutes = float(minutes or 0)
        if not 0 <= minutes <= 600:
            raise ValueError("Ajuste no válido")
        if minutes or video:
            check_power_off()
        if video and not self._media():
            raise ValueError("No hay ningún video reproduciéndose")
        with self.lock:
            if self.warned:
                notice("", 0)
            self.at = time.monotonic() + minutes * 60 if minutes else None
            self.warned, self.video, self.seen = None, bool(video), None

    def public(self):
        if self.at:
            return {"seconds": max(0, round(self.at - time.monotonic()))}
        return {"video": True} if self.video else None

    @staticmethod
    def _media():
        """Qué video es y por dónde va. La identidad es la dirección sin sus adornos."""
        media = run_js(MEDIA_JS)
        if not media or not media.get("duration") or media["duration"] < 90:
            return None  # menos de minuto y medio: un anuncio o un avance
        url = urllib.parse.urlparse(main_page().get("url", ""))
        video = re.search(r"[?&]v=([\w-]+)", url.query and "?" + url.query or url.fragment)
        media["id"] = video.group(1) if video else url.path + url.fragment
        return media

    def _finished(self):
        now, before = self._media(), self.seen
        if now and now["ended"]:
            return True
        if now:
            self.seen = now
        near_end = before and before["time"] > before["duration"] * .85
        return bool(near_end and (not now or now["id"] != before["id"] or now["time"] < before["time"] - 60))

    def _loop(self):
        while True:
            time.sleep(1)
            try:
                with self.lock:
                    self._step()
            except Exception as e:
                if self.at and time.monotonic() > self.at + 30:
                    self.at = self.warned = None
                    print(f"Temporizador: {e}", flush=True)

    def _step(self):
        now = time.monotonic()
        if self.video and self._finished():
            run_js("document.querySelectorAll('video,audio').forEach(v => v.pause())")
            self.video, self.at = False, now + self.WARNING
        if not self.at:
            return
        if self.warned:
            try:
                saver.check()  # ¿tocaron el teclado o el ratón en este último segundo?
            except Exception:
                pass
        if self.warned and saver.touched > self.warned:
            self.at = self.warned = None
            notice("Apagado cancelado", 4)
        elif not self.warned and self.at - now <= self.WARNING:
            self.warned = now
            notice("La tele se apaga en un minuto. Pulsa cualquier botón para seguir viendo", self.WARNING)
        elif now >= self.at:
            self.at = self.warned = None
            power_off("temporizador")


def apply_settings(changes):
    changed = settings.save(changes)
    if "cursor_size" in changed:
        # Chrome lee el tamaño al abrirse: kiosk.sh lo vuelve a abrir solo, con el nuevo
        browser = cdp_http("/json/version")
        ws = connect(browser)
        try:
            ws_call(ws, 1, "Browser.close")
        except Exception:
            pass  # se cerró antes de contestar
        finally:
            ws.close()
    if "airplay" in changed:
        mirror.set(changes["airplay"])
    if any(k.startswith("saver") for k in changed):
        saver.refresh()


def mirror_started():
    """Un iPhone empezó a enviar: que no suene además lo que hubiera en la tele."""
    native.runner.stop()
    saver.wake()
    try:
        on_every_page("document.querySelectorAll('video,audio').forEach(v => v.pause())")
    except Exception:
        pass  # Chrome está arrancando


def keep_scrollbar():
    """Pone la barra de desplazamiento semitransparente en cada página que se abra.

    Chrome la aplica mientras siga abierta esta conexión; si se cierra o cambia de pestaña, se repite."""
    with open(os.path.join(BASE, "scrollbar.js"), encoding="utf-8") as f:
        source = f.read()
    while True:
        try:
            page = main_page()
            ws = connect(page)
            try:
                ws_call(ws, 1, "Page.enable")
                ws_call(ws, 2, "Page.addScriptToEvaluateOnNewDocument",
                        {"source": source, "worldName": "tv-casera", "runImmediately": True})
                while main_page()["id"] == page["id"]:
                    try:
                        while ws.recv():  # avisos de Chrome: solo hay que vaciarlos
                            pass
                    except websocket.WebSocketTimeoutException:
                        pass
            finally:
                ws.close()
        except Exception:
            pass  # Chrome está arrancando o se cerró
        time.sleep(2)


def play_game(game_id):
    """Abre un juego desde el celular. Detrás queda el menú, que recibe a los mandos."""
    if not any(g["id"] == game_id for g in native.catalog()):
        raise ValueError("Ese juego no está instalado")
    saver.wake()
    close_overlays()
    if app_for(main_page().get("url", "")) != "games":
        open_url("games")
    for _ in range(40):
        if game.room.tvs:
            break
        time.sleep(.2)
    native.runner.start(game_id, game.room.roster())


def close_overlays():
    """Quita lo que tape a Chrome: un juego instalado o la pantalla de un iPhone."""
    native.runner.stop()
    if mirror.client:
        mirror.stop()


with open(os.path.join(BASE, "notice.js"), encoding="utf-8") as _f:
    NOTICE_JS = _f.read()
overlay = VolumeOverlay()
saver = ScreenSaver()
sleep_timer = SleepTimer()
mirror = airplay.AirPlay(PIN, mirror_started)
app_data = {}  # lo que YouTube TV publica para el celular (screenId)


def cast_youtube(body):
    try:
        saver.wake()
        close_overlays()
        tv_mode.start(dial.launch_url(body, PORT))
    except Exception as e:
        print(f"No pude abrir YouTube desde el celular: {e}", flush=True)


# ----------------------------------------------------------------- comandos
def run_command(data):
    cmd = data.get("cmd", "")
    if cmd == "key":
        key = KEYS.get(data.get("key", ""))
        if not key:
            raise ValueError("Tecla desconocida")
        xdo("key", key)
    elif cmd == "playpause":
        if run_js(PLAY_PAUSE_JS) == "none":
            xdo("key", "space")
    elif cmd == "screensaver":
        saver.preview()
    elif cmd == "speedtest":
        system.speed.start()
    elif cmd == "sleep":
        sleep_timer.set(data.get("minutes"), data.get("video"))
        return "Temporizador puesto" if sleep_timer.public() else "La iMac no se apagará sola"
    elif cmd == "poweroff":
        power_off("botón de apagar del control")
        return "Apagando…"
    elif cmd == "seek":
        seek(int(data.get("seconds", 0)))
    elif cmd == "volume":
        percent, muted = volume(data.get("action", ""), data.get("value"))
        overlay.show(percent, muted)
        return "Silencio" if muted else f"Volumen {percent} %"
    elif cmd == "zoom":
        return f"Tamaño {zoom(data.get('action'))} %"
    elif cmd == "mouse":
        dx, dy = int(data.get("dx", 0)), int(data.get("dy", 0))
        if dx or dy:
            xdo("mousemove_relative", "--", str(dx), str(dy))
        if data.get("click") in (1, 3):
            xdo("click", str(data["click"]))
        if data.get("scroll") in ("up", "down"):
            xdo("click", "--repeat", "3", "4" if data["scroll"] == "up" else "5")
    elif cmd == "type":
        text = str(data.get("text", ""))[:500]
        if text:
            xdo("type", "--delay", "40", "--", text)
        if data.get("enter"):
            xdo("key", "Return")
    elif cmd == "back" and native.runner.game:
        native.runner.stop()  # vuelve al menú de juegos
    elif cmd == "back":
        tv_mode.stop()
        run_js("history.back()")
    elif cmd == "reload":
        cdp_call("Page.reload")
    elif cmd == "youtube-tv":
        close_overlays()
        tv_mode.start()
        return "Listo: en la app de YouTube toca el icono de cast"
    else:
        raise ValueError("Comando desconocido")
    return "Listo"


# --------------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    server_version = "TVCasera/1.0"
    protocol_version = "HTTP/1.1"  # reutiliza la conexión: el touchpad responde mejor
    timeout = 60
    disable_nagle_algorithm = True  # manda cada respuesta al instante

    def log_message(self, fmt, *args):
        pass

    def _is_local(self):
        return self.client_address[0] in ("127.0.0.1", "::1")

    def _trusted_local(self):
        """La propia tele no necesita PIN, pero las páginas web abiertas en ella sí."""
        origin = self.headers.get("Origin")
        return self._is_local() and origin in (None, f"http://127.0.0.1:{PORT}",
                                               f"http://localhost:{PORT}")

    def _authed(self, query):
        if not PIN or self._trusted_local():
            return True
        return PIN in (self.headers.get("X-TV-Pin", ""), query.get("pin", [""])[0])

    def _send(self, code, body, ctype, headers=None):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        try:
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass  # el celular o la página cerró la conexión antes de tiempo

    def _lang(self):
        wanted = self.headers.get("X-TV-Lang") or self.headers.get("Accept-Language") or ""
        found = (part.strip()[:2].lower() for part in wanted.split(","))
        return next((lang for lang in found if lang in LANGUAGES), "es")

    def _json(self, code, obj):
        if isinstance(obj, dict):
            for key in ("message", "error"):
                if key in obj:
                    obj[key] = translate(obj[key], self._lang())
        self._send(code, json.dumps(obj, ensure_ascii=False), "application/json")

    def _body(self):
        length = max(int(self.headers.get("Content-Length", 0) or 0), 0)
        if length > 64 * 1024:
            length, self.close_connection = 64 * 1024, True
        raw = self.rfile.read(length).decode("utf-8", "replace") if length else ""
        ctype = self.headers.get("Content-Type", "")
        if "json" in ctype:
            try:
                data = json.loads(raw or "{}")
                return data if isinstance(data, dict) else {"text": str(data)}
            except ValueError:
                return {"text": raw}
        if "form" in ctype:
            data = {k: v[0] for k, v in urllib.parse.parse_qs(raw).items()}
            if not {"url", "text", "target", "cmd"} & data.keys():
                data["text"] = urllib.parse.unquote_plus(raw)
            return data
        return {"text": raw}

    def _dial(self, method, path):
        """Protocolo DIAL (icono de cast de YouTube). Ver dial.py."""
        origin = self.headers.get("Origin")
        if not dial.origin_allowed(origin):
            self.close_connection = True  # queda un cuerpo sin leer
            return self._send(403, "", "text/plain")
        cors = {"Access-Control-Allow-Origin": origin, "Vary": "Origin"} if origin else {}
        ip = dial.local_ip_for(self.client_address[0])
        base = f"http://{ip}:{PORT}/apps/"
        if method == "OPTIONS":
            cors.update({"Access-Control-Allow-Methods": "GET, POST, DELETE, OPTIONS",
                         "Access-Control-Allow-Headers": "Content-Type",
                         "Access-Control-Allow-Private-Network": "true"})
            return self._send(200, "", "text/plain", cors)
        if path == "/dd.xml" and method == "GET":
            return self._send(200, dial.device_xml(), "text/xml", {"Application-URL": base, **cors})
        length = max(int(self.headers.get("Content-Length", 0) or 0), 0)
        if length > dial.MAX_PARAMS:
            length, self.close_connection = dial.MAX_PARAMS, True
        body = self.rfile.read(length).decode("utf-8", "replace") if length else ""
        if path == "/apps/YouTube" and method == "GET":
            return self._send(200, dial.app_xml(tv_mode.running(), app_data), "text/xml", cors)
        if path == "/apps/YouTube" and method == "POST":
            threading.Thread(target=cast_youtube, args=(body,), daemon=True).start()
            return self._send(201, "", "text/plain", {"Location": base + "YouTube/run", **cors})
        if path == "/apps/YouTube/dial_data" and method == "POST" and self._is_local():
            app_data.clear()
            app_data.update(dial.parse_app_data(body))
            return self._send(200, "", "text/plain", cors)
        if path == "/apps/YouTube/run" and method == "DELETE":
            if tv_mode.running():
                open_url("home")
            return self._send(200, "", "text/plain", cors)
        return self._send(404, "", "text/plain", cors)

    def _events(self, serve):
        """Deja la conexión abierta para ir mandando eventos (SSE)."""
        self.close_connection = True

        def write(chunk):
            if not self._started:
                self._started = True
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
            self.wfile.write(chunk)
        self._started = False
        serve(write)

    def _game(self, action, data, query):
        """Juegos. Los mandos usan el código de la sala; la tele, el mismo permiso que el control."""
        room = game.room
        try:
            if action == "stream" and self.command == "GET":
                player = query.get("id", [""])[0]
                return self._events(lambda write: room.stream_player(player, write))
            if action in ("tv", "send", "list", "start", "cover", "web", "add", "remove", "move", "play"):
                if not self._authed(query):
                    return self._json(401, {"ok": False, "error": "PIN incorrecto"})
                if action == "tv" and self.command == "GET":
                    return self._events(room.stream_tv)
                if action == "list" and self.command == "GET":
                    return self._json(200, [{k: g[k] for k in ("id", "name", "about", "colors")}
                                            for g in native.catalog()])
                if action == "cover" and self.command == "GET":
                    cover = native.cover(query.get("id", [""])[0])
                    return self._send(200, *cover) if cover else self._json(404, {"ok": False, "error": "No existe"})
                if action == "web" and self.command == "GET":
                    return self._json(200, webgames.public())
                if self.command == "POST" and action == "add":
                    added = webgames.add(data.get("url"))
                    room.list_changed()
                    return self._json(200, {"ok": True, "message": "Juego agregado", "id": added["id"]})
                if self.command == "POST" and action == "remove":
                    if native.runner.game and native.runner.game["id"] == data.get("id"):
                        native.runner.stop()
                    webgames.remove(data.get("id"))
                    room.list_changed()
                    return self._json(200, {"ok": True})
                if self.command == "POST" and action == "move":
                    webgames.set_move(data.get("id"), data.get("move"))
                    return self._json(200, {"ok": True})
                if self.command == "POST" and action == "play":
                    play_game(data.get("id"))
                    return self._json(200, {"ok": True, "message": "Abriendo en la TV"})
                if self.command == "POST" and action == "start":
                    native.runner.start(data.get("id"), room.roster())
                    return self._json(200, {"ok": True})
                if self.command == "POST" and action == "send":
                    room.send([m for m in data.get("messages", []) if isinstance(m, dict)])
                    return self._json(200, {"ok": True})
            elif self.command == "POST" and action == "join":
                return self._json(200, {"ok": True, **room.join(data.get("code"), data.get("name"), data.get("id"))})
            elif self.command == "POST" and action == "press":
                room.press(data.get("id"), data.get("events") or [])
                saver.poke()
                return self._json(200, {"ok": True})
            elif self.command == "POST" and action == "leave":
                room.leave(data.get("id"))
                return self._json(200, {"ok": True})
            return self._json(404, {"ok": False, "error": "No existe"})
        except (ValueError, TypeError) as e:
            return self._json(400, {"ok": False, "error": str(e)})
        except OSError as e:
            return self._json(503, {"ok": False, "error": f"No se pudo abrir el juego: {e}"})

    def _api(self, path, data, query):
        if path == "/api/info":
            info = {"ok": True, "ip": lan_ip(), "port": PORT, "languages": LANGUAGES,
                    "pin_required": bool(PIN) and not self._is_local()}
            if self._is_local():  # solo la pantalla de la propia iMac ve el PIN
                info["pin"] = PIN
                info["room"] = game.room.code
                info.update(load_region())
            return self._json(200, info)
        if path == "/api/apps":
            keys = ("id", "name", "mark", "colors", "about", "url", "cmd")
            return self._json(200, [{k: a[k] for k in keys if k in a} for a in APPS])
        if path.startswith("/api/game/"):
            return self._game(path.rsplit("/", 1)[1], data, query)
        if not self._authed(query):
            return self._json(401, {"ok": False, "error": "PIN incorrecto"})
        try:
            if path == "/api/status":
                return self._json(200, status())
            if path == "/api/system":
                return self._json(200, system.info())
            if path == "/api/settings" and self.command == "GET":
                return self._json(200, {**settings.load(), "airplay_ready": mirror.ready()})
            if path == "/api/backgrounds" and self.command == "GET":
                return self._json(200, photos.backgrounds(settings.load()["saver_source"]))
            if path == "/api/photos" and self.command == "GET":
                return self._json(200, photos.mine())
            if path.startswith("/api/photos/"):
                photo_id = path.rsplit("/", 1)[1]
                if self.command == "GET":
                    return self._send(200, photos.read(photo_id), "image/jpeg")
                if self.command == "DELETE":
                    photos.delete(photo_id)
                    return self._json(200, {"ok": True})
            if self.command != "POST":  # una web no debe poder dar órdenes con un simple enlace
                return self._json(405, {"ok": False, "error": "No existe"})
            if path in ("/api/open", "/api/cmd") and saver.wake() \
                    and data.get("cmd") in ("key", "mouse", "back"):
                return self._json(200, {"ok": True, "message": "Listo"})  # solo despierta la tele
            if path == "/api/open":
                close_overlays()
                target = data.get("url") or data.get("text") or data.get("target") or ""
                if target in APP_COMMANDS:
                    return self._json(200, {"ok": True, "message": run_command(
                        {"cmd": APP_COMMANDS[target]})})
                return self._json(200, {"ok": True, "message": "Abriendo en la TV",
                                        "url": open_url(target)})
            if path == "/api/settings":
                apply_settings(data)
                return self._json(200, {"ok": True, "message": "Guardado"})
            if path == "/api/region":
                save_region(data)
                return self._json(200, {"ok": True})
            if path == "/api/cmd":
                return self._json(200, {"ok": True, "message": run_command(data)})
            return self._json(404, {"ok": False, "error": "No existe"})
        except (ValueError, TypeError) as e:
            return self._json(400, {"ok": False, "error": str(e)})
        except (OSError, websocket.WebSocketException, RuntimeError) as e:
            return self._json(503, {"ok": False, "error": f"La TV no responde: {e}"})

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(u.query)
        if u.path == "/dd.xml" or u.path.startswith("/apps/"):
            return self._dial("GET", u.path)
        if u.path.startswith("/api/"):
            data = {k: v[0] for k, v in query.items()}
            return self._api(u.path, data, query)
        name = {"/": "index.html", "/tv": "tv.html", "/games": "games.html", "/play": "play.html"}.get(u.path, u.path.lstrip("/"))
        if (m := re.fullmatch(r"locales/([a-z]{2})\.json", name)) and m.group(1) in LOCALES:
            return self._json(200, LOCALES[m.group(1)])
        if name in STATIC_FILES:
            with open(os.path.join(STATIC, name), "rb") as f:
                return self._send(200, f.read(), STATIC_FILES[name])
        self._send(404, "No existe", "text/plain")

    def _upload(self, query, photo_id=None):
        length = max(int(self.headers.get("Content-Length", 0) or 0), 0)
        if not self._authed(query) or length > photos.MAX_BYTES:
            self.close_connection = True  # no vale la pena recibirla
            return self._json(*((413, {"ok": False, "error": "Esa foto es demasiado grande"})
                                if self._authed(query) else (401, {"ok": False, "error": "PIN incorrecto"})))
        try:
            data = self.rfile.read(length)
            return self._json(200, {"ok": True, "id": photos.replace(photo_id, data) if photo_id
                                    else photos.add(data)})
        except (ValueError, OSError) as e:
            return self._json(400, {"ok": False, "error": str(e)})

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        if u.path == "/api/photos":
            return self._upload(urllib.parse.parse_qs(u.query))
        if u.path.startswith("/api/photos/"):
            return self._upload(urllib.parse.parse_qs(u.query), u.path.rsplit("/", 1)[1])
        if u.path.startswith("/apps/"):
            return self._dial("POST", u.path)
        self._api(u.path, self._body(), urllib.parse.parse_qs(u.query))

    def do_DELETE(self):
        u = urllib.parse.urlparse(self.path)
        if u.path.startswith("/api/"):
            return self._api(u.path, self._body(), urllib.parse.parse_qs(u.query))
        self._dial("DELETE", u.path)

    def do_OPTIONS(self):
        self._dial("OPTIONS", urllib.parse.urlparse(self.path).path)


if __name__ == "__main__":
    dial.start_discovery(PORT)
    mirror.set(settings.load()["airplay"])
    threading.Thread(target=keep_scrollbar, daemon=True).start()
    system.speed.watch(busy=lambda: saver.playing)
    print(f"TV Casera escuchando en http://{lan_ip()}:{PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
