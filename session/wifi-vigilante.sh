#!/usr/bin/env bash
# Vigila el Wi-Fi: si el router deja de responder, primero reconecta y, si no basta,
# vuelve a cargar el driver. Hay drivers (Broadcom "wl") que se cuelgan sin avisar: el
# sistema cree que sigue conectado y no intenta nada. Nunca reinicia el equipo.
#   Ver qué hizo:       journalctl -u tv-casera-wifi
#   Probarlo a mano:    sudo systemctl kill --kill-whom=main -s USR1 tv-casera-wifi
set -u
SYS="${SYS:-/sys/class/net}"
ESTADO="${STATE_DIRECTORY:-/var/lib/tv-casera-wifi}/router"
CADA="${CADA:-15}"            # segundos entre comprobaciones
REINTENTO="${REINTENTO:-4}"   # segundos entre comprobaciones cuando algo falla
FALLOS="${FALLOS:-3}"         # fallos seguidos antes de actuar
ESPERA_MAX="${ESPERA_MAX:-1800}"

interfaz="" modulo="" router="" probar=0
[ -r "$ESTADO" ] && router="$(cat "$ESTADO")"
trap 'probar=1' USR1

pausa() { sleep "$1" & wait $!; }

buscar_wifi() {
  local d m
  for d in "$SYS"/*/wireless; do
    [ -e "$d" ] || continue
    interfaz="$(basename "$(dirname "$d")")"
    m="$(readlink "$SYS/$interfaz/device/driver/module")" && modulo="$(basename "$m")"
    return 0
  done
  return 1
}

# Basta con que responda un router, por cable o por Wi-Fi.
responde() {
  local r lista
  lista="$(ip -4 route show default | awk '{for (i=1; i<NF; i++) if ($i == "via") print $(i+1)}' | sort -u)"
  for r in ${lista:-$router}; do
    if ping -n -q -c 3 -i 0.5 -W 2 "$r" >/dev/null 2>&1; then
      if [ "$r" != "$router" ]; then router="$r"; echo "$r" > "$ESTADO"; fi
      return 0
    fi
  done
  return 1
}

vuelve() {  # espera hasta $1 intentos a que responda el router
  local _
  for _ in $(seq 1 "$1"); do
    pausa "${PASO:-5}"
    responde && return 0
  done
  return 1
}

anotar() {  # cómo estaba todo, para poder saber después la causa
  echo "Estado de $interfaz: $(cat "$SYS/$interfaz/operstate" 2>/dev/null), carrier $(cat "$SYS/$interfaz/carrier" 2>/dev/null)"
  ip -br -4 addr show dev "$interfaz" 2>/dev/null
  dmesg 2>/dev/null | grep -iE "$interfaz|${modulo:-wlan}[: ]|cfg80211|firmware" | tail -n 5
}

servicio_wpa() {  # el que crea netplan para esta interfaz
  timeout 60 systemctl "$1" "netplan-wpa-$interfaz.service" 2>&1
}

reconectar() {
  echo "Reconectando $interfaz…"
  servicio_wpa restart
  timeout 30 networkctl reconfigure "$interfaz" 2>&1
  vuelve 8
}

recargar_driver() {
  [ -n "$modulo" ] || return 1
  echo "Recargando el driver $modulo…"
  servicio_wpa stop
  timeout -k 5 30 modprobe -r "$modulo" 2>&1
  pausa "${PASO:-5}"
  timeout -k 5 60 modprobe "$modulo" 2>&1
  pausa "${PASO:-5}"
  servicio_wpa start
  vuelve 12
}

# Al reconectarse, el aviso anterior del propio equipo puede parecerle de otro, y avahi se
# cambia el nombre a "tvcasera-2": el celular deja de encontrar tvcasera.local.
AVAHI=(org.freedesktop.Avahi / org.freedesktop.Avahi.Server)
proximo_nombre=0
cuidar_nombre() {
  local propio actual
  [ "$SECONDS" -ge "$proximo_nombre" ] || return 0
  propio="$(hostname -s)"
  actual="$(timeout 5 busctl call "${AVAHI[@]}" GetHostName 2>/dev/null | cut -d'"' -f2)"
  [[ "$actual" =~ ^"$propio"-[0-9]+$ ]] || return 0
  echo "La red lo conoce como $actual.local: vuelve a $propio.local."
  timeout 5 busctl call "${AVAHI[@]}" SetHostName s "$propio" 2>&1
  proximo_nombre=$((SECONDS + ${NOMBRE_CADA:-300}))  # por si de verdad hay otro equipo igual
}

echo "Vigilando el Wi-Fi."
fallos=0 espera=300
while :; do
  buscar_wifi
  if [ "$probar" = 1 ] && [ -n "$interfaz" ]; then
    probar=0
    echo "Prueba pedida a mano."
    if recargar_driver; then echo "Prueba correcta: el Wi-Fi volvió."
    else echo "Prueba: el Wi-Fi todavía no responde."; fi
  fi
  # Sin Wi-Fi, o si el router nunca respondió (algunos no contestan), no se toca nada.
  if responde || [ -z "$interfaz" ] || [ -z "$router" ]; then
    if [ "$fallos" -ge "$FALLOS" ]; then echo "El router volvió a responder."; fi
    fallos=0 espera=300
    cuidar_nombre
    pausa "$CADA"
    continue
  fi
  fallos=$((fallos + 1))
  if [ "$fallos" -lt "$FALLOS" ]; then pausa "$REINTENTO"; continue; fi

  echo "El router no responde."
  anotar
  if reconectar || recargar_driver; then
    echo "Wi-Fi recuperado."
    fallos=0 espera=300
  else
    # Puede ser que el router esté apagado: se insiste cada vez más espaciado.
    echo "Sigue sin responder. Nuevo intento en $((espera / 60)) min."
    hasta=$((SECONDS + ${ESPERA_FIJA:-$espera}))
    while [ "$SECONDS" -lt "$hasta" ] && [ "$probar" = 0 ]; do
      pausa "$REINTENTO"
      responde && break
    done
    espera=$((espera * 2)); [ "$espera" -gt "$ESPERA_MAX" ] && espera="$ESPERA_MAX"
  fi
done
