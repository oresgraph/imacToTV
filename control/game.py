"""Juegos: une los celulares (mandos) con la tele.

La tele y cada celular dejan abierta una conexión de eventos (SSE) por la que reciben; para
enviar usan peticiones normales. Los jugadores entran con el código de la sala, que solo
sirve para jugar: no da acceso al control ni al PIN."""
import json
import queue
import re
import secrets
import threading

from native import runner

COLORS = ("#4f8cff", "#ff5a5f", "#3ecf6b", "#ffc53d", "#c77dff", "#ff8f3d", "#2fd3d8", "#ff7ac6")
BUTTONS = {"up", "down", "left", "right", "a", "b", "x", "y", "start"}
LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # sin 0/O ni 1/I/L
AWAY = 20  # segundos que se guarda el lugar de quien se desconectó


class Room:
    def __init__(self):
        self.code = "".join(secrets.choice(LETTERS) for _ in range(5))
        self.lock = threading.Lock()
        self.players = {}  # id secreto → datos del jugador
        self.tvs = []

    def check(self, code):
        if not secrets.compare_digest(str(code or "").strip().upper().encode(), self.code.encode()):
            raise ValueError("Ese código no es el de la tele")

    # ------------------------------------------------------------ jugadores
    def join(self, code, name, player_id):
        self.check(code)
        name = re.sub(r"\s+", " ", re.sub(r"[^\w\s.'-]", "", str(name or ""))).strip()[:12]
        with self.lock:
            player = self.players.get(str(player_id or ""))
            if not player:
                used = {p["n"] for p in self.players.values()}
                free = [n for n in range(1, len(COLORS) + 1) if n not in used]
                if not free:
                    raise ValueError("Ya hay 8 jugadores")
                player_id = secrets.token_hex(12)
                player = self.players[player_id] = {"n": free[0], "stream": None, "timer": None}
                self._forget_later(player_id, player)  # por si nunca abre su conexión
            player["name"] = name
            self._announce()
            return {"id": player_id, "n": player["n"], "color": COLORS[player["n"] - 1]}

    def leave(self, player_id):
        with self.lock:
            player = self.players.pop(str(player_id), None)
            if player:
                if player["timer"]:
                    player["timer"].cancel()
                if player["stream"]:
                    player["stream"].put(None)
                self._announce()

    def roster(self):
        """Quiénes están conectados, para los juegos que hacen un equipo por jugador."""
        with self.lock:
            return [{"name": p["name"] or f"Jugador {p['n']}", "color": COLORS[p["n"] - 1]}
                    for p in sorted(self.players.values(), key=lambda p: p["n"]) if p["stream"]]

    def _forget_later(self, player_id, player):
        def forget():
            with self.lock:
                if self.players.get(player_id) is player and not player["stream"]:
                    del self.players[player_id]
                    self._announce()
        if player["timer"]:
            player["timer"].cancel()
        player["timer"] = threading.Timer(AWAY, forget)
        player["timer"].daemon = True
        player["timer"].start()

    def _announce(self):
        """Avisa a la tele quiénes están. La tele contesta con lo que debe mostrar cada mando."""
        players = [{"n": p["n"], "name": p["name"], "color": COLORS[p["n"] - 1], "on": bool(p["stream"])}
                   for p in self.players.values()]
        for tv in self.tvs:
            tv.put({"players": sorted(players, key=lambda p: p["n"])})

    # ------------------------------------------------------------- mensajes
    def press(self, player_id, events):
        """Botones de un celular → tele. events: [["up", 1], ["up", 0], …]"""
        player = self.players.get(str(player_id))
        if not player:
            raise ValueError("Vuelve a entrar al juego")
        for event in events[:40]:
            button, down = event if isinstance(event, list) and len(event) == 2 else (None, 0)
            if runner.game:  # un juego instalado: los botones le llegan como teclas
                if button == "close" and down:
                    runner.stop()
                elif isinstance(button, str) and button in BUTTONS:
                    runner.press(player["n"], button, bool(down))
            elif isinstance(button, str) and button in BUTTONS:
                for tv in list(self.tvs):
                    tv.put({"p": player["n"], "b": button, "d": 1 if down else 0})

    def send(self, messages):
        """Tele → celulares. Cada mensaje lleva 'to' (número de jugador) o va para todos."""
        with self.lock:
            streams = [(p["n"], p["stream"]) for p in self.players.values() if p["stream"]]
        for message in messages[:100]:
            for n, stream in streams:
                if message.get("to") in (None, n):
                    stream.put(message)

    @staticmethod
    def _native_view():
        game = runner.public()
        return {"view": "pad", "native": True, "labels": game["labels"], "text": game["name"]}

    def native_changed(self):
        """Se abrió o se cerró un juego instalado."""
        if runner.game:
            self.send([self._native_view()])
        with self.lock:
            for tv in self.tvs:
                tv.put({"native": runner.public()})
            self._announce()

    def list_changed(self):
        """Se agregó o se borró un juego: la tele vuelve a pedir la lista."""
        with self.lock:
            for tv in self.tvs:
                tv.put({"list": True})

    # ------------------------------------------------------------ conexiones
    def stream_tv(self, write):
        mine = queue.Queue()
        with self.lock:
            self.tvs.append(mine)
            mine.put({"native": runner.public()})
            self._announce()
        try:
            self._pump(mine, write)
        finally:
            with self.lock:
                self.tvs.remove(mine)
                closed = not self.tvs
            if closed:
                self.send([{"view": "off"}])

    def stream_player(self, player_id, write):
        player = self.players.get(player_id)
        if not player:
            raise ValueError("Vuelve a entrar al juego")
        mine = queue.Queue()
        with self.lock:
            if player["stream"]:
                player["stream"].put(None)  # el mismo celular volvió a conectarse
            player["stream"] = mine
            if runner.game:
                mine.put(self._native_view())
            elif not self.tvs:
                mine.put({"view": "off"})
            self._announce()
        try:
            self._pump(mine, write)
        finally:
            with self.lock:
                if player["stream"] is mine:
                    player["stream"] = None
                    runner.release(player["n"])
                    if self.players.get(player_id) is player:
                        self._forget_later(player_id, player)
                        self._announce()

    @staticmethod
    def _pump(mine, write):
        try:
            write(b"retry: 1000\n\n")
            while True:
                try:
                    message = mine.get(timeout=3)
                except queue.Empty:
                    write(b": sigo aqui\n\n")  # así se nota si el otro lado se fue
                    continue
                if message is None:
                    return
                write(b"data: " + json.dumps(message, ensure_ascii=False).encode() + b"\n\n")
        except OSError:
            pass  # cerró la página


room = Room()
runner.on_change = room.native_changed
