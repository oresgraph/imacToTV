"""Ajustes de la tele que se cambian desde el celular. Se guardan en la iMac."""
import json
import os
import threading

FILE = os.environ.get("TV_SETTINGS_FILE", os.path.expanduser("~/.config/tv-casera-settings.json"))


def _env(name, default):
    try:
        return float(os.environ.get(name) or default)
    except ValueError:
        return default


# nombre: (valor inicial, valores permitidos o rango)
RULES = {
    "saver_minutes": (_env("TV_SCREENSAVER_MINUTES", 10), range(0, 241)),  # 0 = nunca
    "saver_source": ("black", ("black", "web", "mine", "mix")),
    "saver_topic": ("all", ("all", "landscapes", "space")),
    "saver_seconds": (30, range(5, 601)),
    "saver_clock": (True, (True, False)),
    "saver_info": (True, (True, False)),
    "airplay": (True, (True, False)),
    "cursor_size": (int(_env("TV_CURSOR_SIZE", 96)), (24, 32, 48, 64, 96)),
}
_lock = threading.Lock()


def load():
    values = {k: default for k, (default, _) in RULES.items()}
    try:
        with open(FILE, encoding="utf-8") as f:
            saved = json.load(f)
        values.update({k: v for k, v in saved.items() if k in RULES and _valid(k, v)})
    except (OSError, ValueError, AttributeError):
        pass
    return values


def _valid(key, value):
    allowed = RULES[key][1]
    # En Python True == 1: sin esto, "true" valdría como 1 minuto
    return isinstance(value, bool) == (allowed == (True, False)) and \
        isinstance(value, (str, int, bool)) and value in allowed


def save(changes):
    """Guarda solo lo que cambió. Devuelve los nombres de los ajustes modificados."""
    for k, v in changes.items():
        if k not in RULES or not _valid(k, v):
            raise ValueError("Ajuste no válido")
    with _lock:
        now = load()
        changed = {k for k, v in changes.items() if now[k] != v}
        if changed:
            try:
                with open(FILE, encoding="utf-8") as f:
                    saved = json.load(f)
            except (OSError, ValueError):
                saved = {}
            os.makedirs(os.path.dirname(FILE), exist_ok=True)
            with open(FILE + ".tmp", "w", encoding="utf-8") as f:
                json.dump({**saved, **changes}, f, indent=1)
            os.replace(FILE + ".tmp", FILE)
    return changed
