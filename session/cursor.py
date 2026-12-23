#!/usr/bin/env python3
"""Dibuja el puntero de la tele: flecha blanca redondeada con sombra, azul sobre los enlaces.

Uso: cursor.py CARPETA_DEL_TEMA   (lo ejecutan install.sh y actualizar.sh)
Escribe un tema de punteros de X11 sin depender de ningún programa de dibujo."""
import math
import os
import struct
import sys

SIZES = (24, 32, 48, 64, 96)
WHITE, BLUE, DARK = (255, 255, 255), (64, 128, 255), (18, 20, 30)
ARROW = ((.13, .10), (.80, .40), (.475, .505), (.37, .83))
BAR = ((.5, .2), (.5, .8))
NAMES = {
    "default": (ARROW, WHITE, DARK, (.09, .06), ("left_ptr", "arrow", "top_left_arrow")),
    "pointer": (ARROW, BLUE, WHITE, (.09, .06), ("hand1", "hand2", "pointing_hand",
                "e29285e634086352946a0e7090d73106", "9d800788f1b08800ae810202380a0822")),
    "text": (BAR, WHITE, DARK, (.5, .5), ("xterm", "ibeam")),
}


def distance(x, y, shape):
    """Distancia a la figura: negativa por dentro."""
    best, inside = 9, False
    for i, (ax, ay) in enumerate(shape):
        bx, by = shape[i - 1]
        dx, dy = bx - ax, by - ay
        k = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
        best = min(best, math.hypot(x - ax - k * dx, y - ay - k * dy))
        if (ay > y) != (by > y) and x < ax + (y - ay) * dx / dy:
            inside = not inside
    return -best if inside else best


def draw(size, shape, fill, line):
    pixels = []
    for j in range(size):
        for i in range(size):
            x, y = (i + .5) / size, (j + .5) / size
            d = distance(x, y, shape)
            soft = max(0, 1 - max(0, distance(x, y - .035, shape) - .04) / .1)
            color, alpha = (0, 0, 0), .42 * soft * soft
            for paint, edge in ((line, .075), (fill, .035)):  # borde y relleno, con puntas redondas
                cover = max(0, min(1, (edge - d) * size + .5))
                color = tuple(a * (1 - cover) + b * cover for a, b in zip(color, paint))
                alpha = alpha * (1 - cover) + cover
            # El color de la sombra es negro, así que 'color' ya viene multiplicado por su opacidad
            r, g, b = (min(round(c), round(alpha * 255)) for c in color)
            pixels.append(round(alpha * 255) << 24 | r << 16 | g << 8 | b)
    return struct.pack(f"<{len(pixels)}I", *pixels)


def cursor(shape, fill, line, hot):
    head = struct.pack("<4sIII", b"Xcur", 16, 0x10000, len(SIZES))
    index, images, at = b"", b"", 16 + 12 * len(SIZES)
    for size in SIZES:
        image = struct.pack("<9I", 36, 0xFFFD0002, size, 1, size, size, round(hot[0] * size),
                            round(hot[1] * size), 0) + draw(size, shape, fill, line)
        index += struct.pack("<III", 0xFFFD0002, size, at)
        images += image
        at += len(image)
    return head + index + images


def main(folder):
    os.makedirs(os.path.join(folder, "cursors"), exist_ok=True)
    with open(os.path.join(folder, "index.theme"), "w", encoding="utf-8") as f:
        f.write("[Icon Theme]\nName=TVCasera\nInherits=Adwaita\n")
    for name, (shape, fill, line, hot, aliases) in NAMES.items():
        with open(os.path.join(folder, "cursors", name), "wb") as f:
            f.write(cursor(shape, fill, line, hot))
        for alias in aliases:
            link = os.path.join(folder, "cursors", alias)
            if os.path.lexists(link):
                os.remove(link)
            os.symlink(name, link)


if __name__ == "__main__":
    main(sys.argv[1])
