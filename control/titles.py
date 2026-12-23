"""SuperTuxKart, Hedgewars, Extreme Tux Racer y OpenArena: cómo se abre cada uno para que
se pueda jugar desde el sofá, sin ratón ni menús pequeños."""
import hashlib
import os
import random
import re
import secrets
import socket
import subprocess
import threading

HOME = os.path.expanduser("~")
ARROWS = {"up": ["Up"], "down": ["Down"], "left": ["Left"], "right": ["Right"]}


def screen():
    out = subprocess.run(["xdotool", "getdisplaygeometry"], check=False, capture_output=True, text=True).stdout
    size = [int(n) for n in re.findall(r"\d+", out)]
    return size if len(size) == 2 else [1920, 1080]


# -------------------------------------------------------------- SuperTuxKart
# Cada celular tiene sus propias teclas, y para el juego cada grupo es un teclado distinto:
# así corren hasta 4 a la vez sin permisos ni drivers de mando.
KART_BUTTONS = ("up", "down", "left", "right", "a", "b", "x", "y", "go")
KART_KEYS = ("abcdefghi", "jklmnopqr", "stuvwxyz0", "123456789")
KART_PADS = [{**{b: [k] for b, k in zip(KART_BUTTONS, keys)}, "start": ["Escape"]} for keys in KART_KEYS]
KART_ACTIONS = {"steerLeft": "left", "steerRight": "right", "accel": "go", "brake": "down", "nitro": "y", "drift": "b",
                "fire": "x", "lookBack": None, "rescue": None, "pauserace": "start", "menuUp": "up", "menuDown": "down",
                "menuLeft": "left", "menuRight": "right", "menuSelect": "a", "menuCancel": "start"}


def kart(_players):
    folder = HOME + "/.config/supertuxkart/config-0.10"
    os.makedirs(folder, exist_ok=True)
    lines = ['<input version="1">']
    for n, pad in enumerate(KART_PADS, 1):
        lines.append(f'<keyboard enabled="true" configName="Mando {n}">')
        for action, button in KART_ACTIONS.items():
            key = pad[button][0] if button else None
            code = 27 if key == "Escape" else ord(key.upper()) if key else 124  # 124: F13, que nadie pulsa
            lines.append(f'  <action name="{action}" event="1" id="{code}" />')
        lines.append("</keyboard>")
    with open(folder + "/input.xml", "w") as f:
        f.write("\n".join(lines + ["</input>\n"]))
    width, height = screen()
    if not os.path.exists(folder + "/config.xml"):  # gráficos ligeros; se cambian en Opciones
        with open(folder + "/config.xml", "w") as f:
            f.write(f'''<?xml version="1.0"?>
<stkconfig version="8">
  <RaceSetup numkarts="6" numlaps="3" difficulty="0" />
  <Video real_width="{width}" real_height="{height}" width="{width}" height="{height}" fullscreen="true"
    max_fps="60" enable_dynamic_lights="false" enable_high_definition_textures="0" old_driver_popup="false" />
  <GFX particles-effecs="1" geometry_level="1" anisotropic="2" swap-interval="1" light_scatter="false" />
  <enable_internet value="2" />
  <unlock_everything value="2" />
</stkconfig>
''')
    players = folder + "/players.xml"
    if not os.path.exists(players) or "<player " not in open(players, encoding="utf-8").read():
        with open(players, "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0"?>\n<players version="1">\n  <current player="Jugador 1"/>\n')
            for n in range(1, len(KART_PADS) + 1):
                f.write(f'  <player name="Jugador {n}" guest="0" use-frequency="{9 - n}" icon-filename="" unique-id="{n}"'
                        ' saved-session="0" saved-user="0" saved-token="" last-online-name="" last-was-online="0"'
                        ' remember-password="0" default-kart-color="0"></player>\n')
            f.write("</players>\n")
    return ["supertuxkart", "--fullscreen", f"--screensize={width}x{height}"]


# ----------------------------------------------------------------- Hedgewars
# Su menú es para ratón. El motor recibe la partida por una conexión local, así que se la
# damos hecha: un equipo por celular, con su nombre y su color, en un mapa al azar.
HOG_THEMES = ("Bamboo", "Beach", "Castle", "City", "Desert", "Halloween", "Island", "Jungle", "Nature", "Snow", "Sheep")
HOG_HATS = ("cap_team", "knight", "pirate_eyepatch", "hair_pink", "war_sovietcomrade1")
HOG_NAMES = ("Pancho", "Lola", "Rayo", "Pepa", "Trueno", "Kiko", "Nube", "Chispa", "Tito", "Luna", "Coco", "Rocky", "Canela",
             "Bruno", "Mora", "Simón", "Frida", "Max", "Olivia", "Dino", "Perla", "Toby", "Greta", "Lucas", "Maní", "Selva",
             "Turbo", "Nina", "Roco", "Alma", "Gaspar", "Estrella")
HOG_NEEDS_MOUSE = (3, 15, 16, 18, 19, 27, 42, 49, 55)  # armas en las que hay que señalar un punto
HOG_AMMO = {"eammloadt": "93919294221991210322351110012000000002111001010111110001000",
            "eammprob": "04050405416006555465544647765766666661555101011154111111107",
            "eammdelay": "00000000000002055000000400070040000000002200000006000200000",
            "eammreinf": "13111103121111111231141111111111111112111111111111111111111"}


def hog_match(players):
    teams = [(p["name"], int(p["color"][1:], 16), 0) for p in players]
    if len(teams) < 2:
        teams.append(("iMac", 0x9aa3b5, 4))  # solo: contra la máquina
    names = random.sample(HOG_NAMES, len(HOG_NAMES))
    size = 4 if len(teams) == 2 else 3 if len(teams) < 5 else 2
    lines = ["TL", "eseed {%s}" % secrets.token_hex(16), "e$mapgen 0", "e$template_filter 0", "etheme " + random.choice(HOG_THEMES)]
    for i, (name, color, level) in enumerate(teams):
        lines += [f"eaddteam {hashlib.md5(str(i).encode()).hexdigest()} {color} {name}", "egrave Cherry", "efort Castle",
                  "evoicepack Default", "eflag hedgewars"]
        for _ in range(size):
            lines += [f"eaddhh {level} 100 {names.pop()}", "ehat " + HOG_HATS[i % len(HOG_HATS)]]
    for kind, amounts in HOG_AMMO.items():
        if kind in ("eammloadt", "eammprob"):
            amounts = "".join("0" if i in HOG_NEEDS_MOUSE else c for i, c in enumerate(amounts))
        lines.append(f"{kind} {amounts}")
    return lines + ["eammstore"] * len(teams) + ["!"]


def hedgewars(players):
    lines = [line.encode()[:255] for line in hog_match(players)]
    folder = HOME + "/.config/tv-hedgewars"
    os.makedirs(folder, exist_ok=True)
    server = socket.create_server(("127.0.0.1", 0))
    server.settimeout(30)

    def serve():
        try:
            with server, server.accept()[0] as engine:
                engine.sendall(b"".join(bytes([len(line)]) + line for line in lines))
                while engine.recv(65536):
                    pass  # cuenta cada jugada, para repeticiones: no hace falta
        except OSError:
            pass  # el juego no llegó a abrirse o se cerró
    threading.Thread(target=serve, daemon=True).start()
    width, height = screen()
    lang = os.environ.get("LANG", "")[:2]
    return ["/usr/lib/hedgewars/bin/hwengine", "--internal", "--port", str(server.getsockname()[1]),
            "--prefix", "/usr/share/games/hedgewars/Data", "--user-prefix", folder,
            "--locale", {"es": "es.txt", "pt": "pt_BR.txt"}.get(lang, "en.txt"), "--volume", "100", "--fullscreen",
            "--fullscreen-width", str(width), "--fullscreen-height", str(height), "--width", str(width), "--height", str(height)]


# ---------------------------------------------------------------- OpenArena
def openarena(players):
    width, height = screen()
    name = re.sub(r"[^A-Za-z0-9 ]", "", players[0]["name"] if players else "") or "TV Casera"
    video = {"r_mode": -1, "r_customwidth": width, "r_customheight": height, "r_fullscreen": 1, "r_swapInterval": 1,
             "r_ignorehwgamma": 1, "r_gamma": 1.3, "cl_renderer": "opengl1", "com_introplayed": 1, "net_enabled": 0}
    match = {"name": name, "com_blood": 0, "in_mouse": 0, "cl_run": 1, "cg_autoswitch": 1, "g_gametype": 0, "fraglimit": 15,
             "timelimit": 10, "bot_enable": 1, "g_spSkill": 1}
    rivals = random.sample(("sarge", "penguin", "gargoyle", "sergei", "tony", "skelebot", "beret"), 3)
    # La partida va en un archivo: al abrirse, el juego solo acepta 32 órdenes y descarta el resto
    folder = HOME + "/.openarena/baseoa"
    os.makedirs(folder, exist_ok=True)
    with open(folder + "/tv.cfg", "w") as f:
        f.write("\n".join([*(f'set {k} "{v}"' for k, v in match.items()), "bind m weapnext", "unbind ENTER",
                           f"map oa_dm{random.randint(1, 7)}", *(f"addbot {bot} 1" for bot in rivals), ""]))
    return ["openarena", *(str(part) for k, v in video.items() for part in ("+set", k, v)), "+exec", "tv.cfg"]


TITLES = [
    {"id": "kart", "name": "SuperTuxKart", "about": "Carreras de karts para 1 a 4, a pantalla dividida.", "colors": ["#e0457b", "#4a0f2a"],
     "program": "supertuxkart", "command": kart, "pads": KART_PADS, "cruise": True,
     "labels": {"a": "Acelerar", "b": "Derrapar", "x": "Objeto", "y": "Nitro"}},
    {"id": "hedgewars", "name": "Hedgewars", "about": "Batalla de erizos por turnos: un equipo por celular.", "colors": ["#c447b5", "#3d1140"],
     "program": "/usr/lib/hedgewars/bin/hwengine", "command": hedgewars, "slots": [f"F{n}" for n in range(1, 11)],
     "labels": {"a": "Disparar", "b": "Saltar", "x": "Otra igual", "y": "Arma"},
     "keys": {**ARROWS, "a": ["space"], "b": ["Return"], "x": ["@again"], "y": ["@next"], "start": ["p"]}},
    {"id": "etr", "name": "Extreme Tux Racer", "about": "Baja la montaña nevada y atrapa los peces.", "colors": ["#4fa8dc", "#143a5c"],
     "program": "etr", "command": lambda _: ["etr"], "labels": {"a": "Saltar", "b": "Truco"},
     "keys": {**ARROWS, "a": ["space", "Return"], "b": ["t"], "start": ["Escape"]}},
    {"id": "openarena", "name": "OpenArena", "about": "Disparos en 3D contra tres rivales.", "colors": ["#8a8f3c", "#2b2d10"],
     "program": "openarena", "command": openarena, "labels": {"a": "Disparar", "b": "Saltar", "x": "Puntos", "y": "Arma"},
     "keys": {**ARROWS, "a": ["Control_L", "Return"], "b": ["space"], "x": ["Tab"], "y": ["m"], "start": ["Escape"]}},
]
