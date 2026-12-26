#!/usr/bin/env bash
# TV Casera: convierte una iMac (o cualquier PC) con Ubuntu Server 24.04
# en una "Smart TV" controlada desde el celular + servidor interno con Docker.
#
# Uso:  sudo ./install.sh
# Opciones (variables de entorno):
#   WITH_DOCKER=0   no instala Docker
#   WITH_NVIDIA=1   instala el driver propietario de NVIDIA recomendado
#   TV_PIN=1234     fija el PIN del control (si no, se genera uno al azar)
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
  echo "Ejecútalo con sudo:  sudo ./install.sh"; exit 1
fi

SRC="$(cd "$(dirname "$0")" && pwd)"
DEST=/opt/tv-casera
TVUSER=tv
ADMIN="${SUDO_USER:-}"
WITH_DOCKER="${WITH_DOCKER:-1}"
WITH_NVIDIA="${WITH_NVIDIA:-0}"
export DEBIAN_FRONTEND=noninteractive

echo "==> 1/7 Paquetes base (entorno gráfico mínimo, audio, utilidades)"
apt-get update
apt-get install -y --no-install-recommends \
  xserver-xorg xinit openbox x11-xserver-utils dbus-x11 \
  unclutter xdotool adwaita-icon-theme \
  pipewire pipewire-pulse pipewire-alsa wireplumber alsa-utils \
  python3 python3-websocket \
  fonts-noto-core fonts-noto-color-emoji fonts-inter \
  wget ca-certificates openssh-server avahi-daemon

if [ "${WITH_GAMES:-1}" = "1" ]; then
  apt-get install -y --no-install-recommends chocolate-doom freedoom blobwars supertux \
    supertuxkart hedgewars extremetuxracer openarena || echo "   (Sin juegos instalados)"
  install -d -o "${SUDO_USER:-root}" /srv/media/juegos/doom
fi

if [ "${WITH_AIRPLAY:-1}" = "1" ]; then
  apt-get install -y --no-install-recommends uxplay gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-plugins-bad gstreamer1.0-libav gstreamer1.0-x gstreamer1.0-gl gstreamer1.0-pulseaudio \
    || echo "   (Sin AirPlay)"
fi

echo "==> 2/7 Google Chrome (trae Widevine, necesario para Netflix)"
if ! command -v google-chrome >/dev/null 2>&1; then
  wget -qO /tmp/google-chrome.deb https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb
  apt-get install -y /tmp/google-chrome.deb
  rm -f /tmp/google-chrome.deb
fi

if [ "$WITH_NVIDIA" = "1" ]; then
  echo "==> Driver NVIDIA"
  apt-get install -y ubuntu-drivers-common
  ubuntu-drivers install || echo "   (No se pudo instalar el driver; se sigue con el driver libre)"
fi

echo "==> 3/7 Copiando el proyecto a $DEST"
mkdir -p "$DEST"
cp -r "$SRC/control" "$SRC/session" "$SRC/servidor" "$DEST/"
chmod 755 "$DEST"/session/*.sh "$DEST"/control/server.py

echo "==> 4/7 Usuario '$TVUSER' para la sesión de la tele"
if ! id "$TVUSER" >/dev/null 2>&1; then
  useradd -m -s /bin/bash -G audio,video,input "$TVUSER"
fi
TVHOME="$(getent passwd "$TVUSER" | cut -d: -f6)"
mkdir -p "$TVHOME/.config/openbox" "$TVHOME/.cache"
cp "$DEST/session/autostart" "$TVHOME/.config/openbox/autostart"
echo 'exec openbox-session' > "$TVHOME/.xinitrc"
cat > "$TVHOME/.bash_profile" <<'EOF'
# Inicia la tele automáticamente en la pantalla principal
if [ -z "${DISPLAY:-}" ] && [ "$(tty)" = "/dev/tty1" ]; then
  exec startx 2>"$HOME/.cache/xorg.log"
fi
EOF
ENV_FILE="$TVHOME/.config/tv-casera.env"
if [ ! -f "$ENV_FILE" ]; then
  PIN_VALUE="${TV_PIN:-$(printf '%04d' $((RANDOM % 10000)))}"
  printf 'TV_PIN=%s\n# Opciones extra de Chrome, por ejemplo: --disable-gpu\nTV_CHROME_EXTRA_FLAGS=\n# Tamaño del puntero: 24, 32, 48, 64 o 96\nTV_CURSOR_SIZE=96\n# Minutos sin uso para el protector de pantalla (0 = nunca)\nTV_SCREENSAVER_MINUTES=10\n' "$PIN_VALUE" > "$ENV_FILE"
fi
chown -R "$TVUSER:$TVUSER" "$TVHOME"
chmod 600 "$ENV_FILE"

echo "==> 5/7 Inicio de sesión automático en la pantalla"
mkdir -p /etc/systemd/system/getty@tty1.service.d
cat > /etc/systemd/system/getty@tty1.service.d/autologin.conf <<EOF
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin $TVUSER --noclear %I \$TERM
EOF
systemctl daemon-reload

echo "==> 6/7 Que nunca se suspenda (también es servidor)"
systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target >/dev/null
python3 "$DEST/session/cursor.py" /usr/share/icons/TVCasera  # puntero de la tele
install -m 440 "$DEST/session/apagar.sudoers" /etc/sudoers.d/tv-casera
install -D -m 644 "$DEST/session/esperar-red.conf" \
  /etc/systemd/system/systemd-networkd-wait-online.service.d/20-tv-casera.conf
install -m 644 "$DEST/session/tv-casera-wifi.service" /etc/systemd/system/tv-casera-wifi.service
systemctl daemon-reload
systemctl enable -q tv-casera-wifi
systemctl restart tv-casera-wifi
systemctl enable --now ssh avahi-daemon >/dev/null 2>&1 || true

if [ "$WITH_DOCKER" = "1" ]; then
  echo "==> 7/7 Docker para los servicios internos"
  apt-get install -y docker.io docker-compose-v2
  systemctl enable --now docker
  mkdir -p /srv/media /srv/jellyfin/config /srv/jellyfin/cache /srv/portainer
  if [ -n "$ADMIN" ] && [ "$ADMIN" != "root" ]; then
    usermod -aG docker "$ADMIN"
    chown "$ADMIN" /srv/media
  fi
else
  echo "==> 7/7 Docker omitido (WITH_DOCKER=0)"
fi

IP="$(hostname -I | awk '{print $1}')"
PIN_SHOW="$(grep '^TV_PIN=' "$ENV_FILE" | cut -d= -f2)"
cat <<EOF

=========================================================
 Listo. Reinicia con:  sudo reboot

 Control desde el celular:  http://$IP:8080
                      o     http://$(hostname).local:8080
 PIN:                       $PIN_SHOW
   (se cambia en $ENV_FILE)

 Servicios internos:  cd $DEST/servidor && docker compose up -d
 Acceso remoto:       ssh $ADMIN@$IP
=========================================================
EOF
