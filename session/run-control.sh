#!/usr/bin/env bash
# Arranca el servidor de control y lo reinicia si se detiene.
ENV_FILE="$HOME/.config/tv-casera.env"
if [ -f "$ENV_FILE" ]; then set -a; . "$ENV_FILE"; set +a; fi
while true; do
  python3 /opt/tv-casera/control/server.py >>"$HOME/.cache/tv-control.log" 2>&1
  sleep 2
done
