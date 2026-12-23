#!/usr/bin/env python3
"""Zoom inicial de Chrome: 150 % en los sitios web, que están hechos para verse de cerca, y
100 % en las pantallas propias (localhost). Se ejecuta con Chrome cerrado.

Lo que se cambie después desde el control lo recuerda Chrome para cada sitio."""
import json
import math
import os
import sys


def level(percent):
    return math.log(percent / 100) / math.log(1.2)  # así lo guarda Chrome


def main(file):
    try:
        percent = min(300, max(75, int(os.environ.get("TV_ZOOM") or 150)))
    except ValueError:
        percent = 150
    prefs = {}
    if os.path.exists(file):
        with open(file, encoding="utf-8") as f:
            prefs = json.load(f)
    zoom = prefs.setdefault("partition", {})
    zoom["default_zoom_level"] = {"x": level(percent)}
    sites = zoom.setdefault("per_host_zoom_levels", {}).setdefault("x", {})
    sites["localhost"] = {"last_modified": "13400000000000000", "zoom_level": 0.0}
    os.makedirs(os.path.dirname(file), exist_ok=True)
    with open(os.open(file + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(prefs, f, separators=(",", ":"), ensure_ascii=False)
    os.replace(file + ".tmp", file)


if __name__ == "__main__":
    main(sys.argv[1])
