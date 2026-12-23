#!/usr/bin/env bash
# Abre Chrome a pantalla completa y lo vuelve a abrir si se cierra o falla.
PROFILE="$HOME/.config/tv-chrome"
mkdir -p "$PROFILE"

# Espera a que el servidor de control esté arriba (máx. 15 s)
for _ in $(seq 1 30); do
  (exec 3<>/dev/tcp/127.0.0.1/8080) 2>/dev/null && break
  sleep 0.5
done

# Tamaño del puntero: el elegido en el control o, si no, TV_CURSOR_SIZE
cursor() {
  export XCURSOR_THEME=Adwaita XCURSOR_SIZE
  [ -f /usr/share/icons/TVCasera/index.theme ] && XCURSOR_THEME=TVCasera
  XCURSOR_SIZE="$(cd /opt/tv-casera/control && python3 -c 'import settings; print(settings.load()["cursor_size"])')"
  : "${XCURSOR_SIZE:=96}"
  mkdir -p "$HOME/.config/gtk-3.0"
  printf '[Settings]\ngtk-cursor-theme-name=%s\ngtk-cursor-theme-size=%s\n' \
    "$XCURSOR_THEME" "$XCURSOR_SIZE" > "$HOME/.config/gtk-3.0/settings.ini"
  printf 'Xcursor.theme: %s\nXcursor.size: %s\n' "$XCURSOR_THEME" "$XCURSOR_SIZE" | xrdb -nocpp -merge
}

while true; do
  cursor
  # Evita el aviso de "Chrome no se cerró correctamente"
  PREF="$PROFILE/Default/Preferences"
  if [ -f "$PREF" ]; then
    sed -i 's/"exited_cleanly":false/"exited_cleanly":true/; s/"exit_type":"[^"]*"/"exit_type":"Normal"/' "$PREF"
  fi
  python3 /opt/tv-casera/session/zoom.py "$PREF" || true  # sin esto, solo se vería más pequeño

  google-chrome \
    --kiosk \
    --user-data-dir="$PROFILE" \
    --remote-debugging-port=9222 \
    --no-first-run \
    --noerrdialogs \
    --disable-infobars \
    --disable-session-crashed-bubble \
    --disable-features=Translate \
    --autoplay-policy=no-user-gesture-required \
    --password-store=basic \
    $TV_CHROME_EXTRA_FLAGS \
    "http://localhost:8080/tv"  # localhost: así su zoom no se mezcla con el de Jellyfin

  sleep 3
done
