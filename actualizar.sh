#!/usr/bin/env bash
# Instala los cambios de esta carpeta en /opt/tv-casera y reinicia la sesión de la tele
# (no reinicia el equipo ni los servicios de Docker).
# Uso:  sudo bash actualizar.sh
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "Ejecútalo con sudo:  sudo bash actualizar.sh"; exit 1; }
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST=/opt/tv-casera

python3 -c 'import ast,sys; [ast.parse(open(f).read(), f) for f in sys.argv[1:]]' "$SRC"/control/*.py
rm -rf "$DEST.anterior"
cp -a "$DEST" "$DEST.anterior"
cp -r "$SRC/control" "$SRC/session" "$DEST/"
chmod 755 "$DEST"/session/*.sh "$DEST"/control/server.py

TVHOME="$(getent passwd tv | cut -d: -f6)"

# Tipografía de la hora del protector; sin ella se usa Noto
if ! dpkg -s fonts-inter >/dev/null 2>&1; then
  { apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends fonts-inter >/dev/null; } \
    || echo "No se pudo instalar la tipografía Inter; se usará la anterior."
fi

# Juegos instalados (la primera vez los descarga). Para no instalarlos: WITH_GAMES=0
if [ "${WITH_GAMES:-1}" = "1" ]; then
  install -d -o "${SUDO_USER:-root}" /srv/media/juegos/doom  # aquí van tus propios Doom
  GAMES="chocolate-doom freedoom blobwars supertux supertuxkart hedgewars extremetuxracer openarena"
  if ! dpkg -s $GAMES >/dev/null 2>&1; then
    echo "Instalando juegos. La primera vez descarga más de 1 GB: puede tardar varios minutos…"
    export DEBIAN_FRONTEND=noninteractive
    { apt-get update -qq && apt-get install -y -qq --no-install-recommends $GAMES >/dev/null; } \
      || echo "No se pudieron instalar los juegos; la tele sigue funcionando sin ellos."
  fi
fi
install -o tv -g tv -m 644 "$DEST/session/autostart" "$TVHOME/.config/openbox/autostart"

# AirPlay (duplicar la pantalla del iPhone). Para no instalarlo: WITH_AIRPLAY=0
if [ "${WITH_AIRPLAY:-1}" = "1" ] && ! command -v uxplay >/dev/null; then
  echo "Instalando AirPlay…"
  export DEBIAN_FRONTEND=noninteractive
  { apt-get update -qq && apt-get install -y -qq --no-install-recommends uxplay gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-bad gstreamer1.0-libav gstreamer1.0-x gstreamer1.0-gl gstreamer1.0-pulseaudio >/dev/null; } \
    || echo "No se pudo instalar AirPlay; lo demás sigue funcionando."
fi

# Permiso para apagar desde el celular (solo eso)
visudo -cqf "$DEST/session/apagar.sudoers"
python3 "$DEST/session/cursor.py" /usr/share/icons/TVCasera  # puntero de la tele
install -m 440 "$DEST/session/apagar.sudoers" /etc/sudoers.d/tv-casera

# No esperar 2 minutos al arrancar si falta el cable de red
install -D -m 644 "$DEST/session/esperar-red.conf" \
  /etc/systemd/system/systemd-networkd-wait-online.service.d/20-tv-casera.conf

# Vigilante del Wi-Fi: lo reconecta si se cuelga
install -m 644 "$DEST/session/tv-casera-wifi.service" /etc/systemd/system/tv-casera-wifi.service
systemctl daemon-reload
systemctl enable -q tv-casera-wifi
systemctl restart tv-casera-wifi

# Cierra Chrome con calma, para que guarde las sesiones iniciadas, y reinicia la tele.
pkill -TERM -u tv -o -x chrome || true
sleep 2
# Con "restart" la pantalla nueva arranca antes de que la anterior suelte la tarjeta de
# video y se queda atascada: hay que cerrar, esperar y recién entonces abrir.
systemctl stop getty@tty1
for _ in $(seq 1 20); do
  pgrep -u tv -x Xorg >/dev/null || break
  sleep 0.5
done
pkill -KILL -u tv -x Xorg || true
sleep 3
systemctl start getty@tty1
for _ in $(seq 1 40); do
  sleep 1
  if curl -fs -m 2 http://127.0.0.1:8080/dd.xml >/dev/null; then
    echo "Listo: TV Casera actualizada."
    exit 0
  fi
done
echo "La tele no arrancó. Prueba primero con: sudo reboot"
echo "Si sigue igual, revisa: sudo tail /home/tv/.cache/tv-control.log /home/tv/.cache/xorg.log"
echo "Para volver atrás: sudo cp -r $DEST.anterior/. $DEST/ && sudo reboot"
exit 1
