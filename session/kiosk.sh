#!/usr/bin/env bash
# Abre Chrome a pantalla completa y lo vuelve a abrir si se cierra o falla.
PROFILE="$HOME/.config/tv-chrome"
mkdir -p "$PROFILE"

# Espera a que el servidor de control esté arriba (máx. 15 s)
for _ in $(seq 1 30); do
  (exec 3<>/dev/tcp/127.0.0.1/8080) 2>/dev/null && break
  sleep 0.5
done

while true; do
  # Evita el aviso de "Chrome no se cerró correctamente"
  PREF="$PROFILE/Default/Preferences"
  if [ -f "$PREF" ]; then
    sed -i 's/"exited_cleanly":false/"exited_cleanly":true/; s/"exit_type":"[^"]*"/"exit_type":"Normal"/' "$PREF"
  fi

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
    "http://127.0.0.1:8080/tv"

  sleep 3
done
