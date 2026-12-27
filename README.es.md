# TV Casera — iMac 2012 como Smart TV + servidor interno

[English](README.md) · **Español**

La iMac arranca directo en una pantalla de inicio tipo Smart TV (YouTube, Netflix,
Prime Video, Disney+, "Mis videos" y más). Se controla desde cualquier celular de la misma red. Al
mismo tiempo funciona como servidor interno con Docker y SSH.

![Inicio de la tele con las apps, el estado de la iMac y el QR](docs/tv-es.jpg)

![Control del celular: puntero, aplicaciones y flechas](docs/remote-es.jpg)

![Protector de pantalla con un paisaje y la hora](docs/saver-es.jpg)

<sub>Las capturas usan datos de ejemplo. Foto del protector: Rbrechko, CC BY-SA 4.0, vía Wikimedia Commons.</sub>

```
 Celular ──WiFi──▶ http://IMAC:8080  (control remoto web)
                        │
                        ▼
   iMac · Ubuntu Server 24.04
   ├─ Sesión "tv": Openbox + Google Chrome en modo kiosco (Netflix/YouTube con sesión guardada)
   ├─ control/server.py: abre enlaces, play/pausa, volumen, flechas, ratón y teclado
   └─ Docker: Jellyfin (tus videos), Portainer y lo que agregues
```

## 1. Qué necesitas

- La iMac 2012, un USB de 8 GB o más y, mejor, un **cable Ethernet**. El Wi‑Fi Broadcom de la iMac necesita un driver extra.
- Un teclado y un ratón USB, solo para la instalación y el primer inicio de sesión.

## 2. Instalar Ubuntu Server 24.04 LTS

1. Descarga *Ubuntu Server 24.04 LTS* y grábalo en el USB con balenaEtcher.
2. Con la iMac apagada, conecta el USB, enciéndela y **mantén presionada la tecla Option (⌥)**. Elige "EFI Boot".
3. Instala con estas opciones:
   - Borra todo el disco.
   - Ponle a la máquina un nombre como `tvcasera`.
   - Crea tu usuario administrador (por ejemplo `admin`).
   - Marca **Install OpenSSH server**.
4. Reinicia y saca el USB.

> Consejo: en el router, reserva una IP fija para la iMac para que la dirección del control no cambie.

## 3. Instalar TV Casera

Desde otra computadora, copia la carpeta y entra por SSH:

```bash
scp -r tv-casera admin@IP_DE_LA_IMAC:~
ssh admin@IP_DE_LA_IMAC
cd ~/tv-casera
sudo ./install.sh            # opciones: WITH_NVIDIA=1, WITH_DOCKER=0, TV_PIN=1234
sudo reboot
```

Al reiniciar, la iMac entra sola en la pantalla de la tele. Esa pantalla muestra un código QR, la dirección del control y el PIN.

## 4. Primer uso: iniciar sesión en YouTube y Netflix

Con el teclado y el ratón USB, entra en cada mosaico e inicia sesión una sola vez. Chrome guarda la sesión en un perfil propio (`/home/tv/.config/tv-chrome`).
Para Netflix, crea o elige el perfil desde la iMac.

> También puedes escribir desde el celular (pestaña **Teclado**), pero esa conexión no
> va cifrada: para las **contraseñas usa el teclado físico**.

## 5. Control desde el celular

Escanea el **QR** de la pantalla de inicio con la cámara del celular: abre el control con el PIN ya puesto.
También puedes abrir `http://IP_DE_LA_IMAC:8080` (o `http://tvcasera.local:8080`) y escribir el PIN.
Al cambiar el volumen, la tele muestra el porcentaje encima de lo que se esté viendo.
Después, en el navegador elige **"Agregar a pantalla de inicio"** para tenerlo como una app.

| Pestaña | Para qué |
|---|---|
| Puntero | Desliza para mover y toca para hacer clic. Sube o baja la página con dos dedos; con uno solo, mantenlo quieto medio segundo y desliza |
| Flechas | Flechas y OK. Mantén presionada una flecha para repetirla |
| Teclado | Escribir búsquedas |
| Enviar | Pegar un enlace de cualquier app para verlo en la tele |

Siempre a mano: qué se está viendo, las apps, Atrás, Inicio, pausa, ±10 segundos, pantalla completa, Esc y el volumen (con − y + a los extremos).
Para ver **todas las apps** en cuadrícula, toca la flecha junto a la tira o deslízala hacia abajo.

En la tele, la flecha **abajo** abre **todas las apps** a pantalla completa, y arriba o Atrás vuelve a la fila.
El fondo cambia con cada app: usa las mismas fotos que el protector. En los juegos, el fondo es la portada de cada uno.

El **100 % de volumen** equivale al 60 % real, porque los parlantes de la iMac saturan más arriba. Para cambiarlo, pon
`TV_VOLUME_MAX=80` (o el nivel que quieras) en `/home/tv/.config/tv-casera.env` y reinicia la tele.

La **Configuración** (el botón de los deslizadores) se guarda en la iMac y se aplica al momento:

- **Apagado automático:** nunca (así viene, para que los servicios sigan funcionando), en 30, 60 o 90 minutos, o al terminar el video. La tele avisa un minuto antes, y
  cualquier botón lo cancela.
- **Protector de pantalla:** cuándo aparece (10 minutos al principio) y con qué fondo: negro, fotos libres de
  internet, tus fotos o una mezcla. Nunca aparece mientras se reproduce algo.
  La hora se alterna con datos de la iMac: procesador, memoria, temperatura, disco, Docker e internet.
- **Mis fotos:** se suben desde el celular. Se guardan solo en la iMac, más pequeñas y sin su ubicación.
  Si una sale acostada, gírala con el botón de su esquina izquierda.
  Quien esté en tu red y tenga el PIN puede verlas.
- **Puntero:** velocidad (en cada celular) y tamaño.
- **Estado de la iMac:** disco, memoria, temperatura, cable o Wi‑Fi y velocidad de internet. También está en el inicio de la tele.

Las fotos de internet vienen de [Wikimedia Commons](https://commons.wikimedia.org) y siempre muestran su autor y
licencia. La velocidad se mide con el servicio público de Cloudflare al arrancar y cada 6 horas si no se
está reproduciendo nada; cada medición gasta hasta unos 30 MB.

**Apagar:** el botón de apagado del control apaga toda la iMac, también Jellyfin y los demás servicios, y antes
pide confirmación. Para encenderla de nuevo hay que pulsar el botón de la iMac.

**Hora:** la tele usa la zona horaria del último celular que abrió el control. Si te mudas o viajas,
basta con abrirlo allí. No se consulta ningún servicio de ubicación.

**Idioma:** el control usa el idioma del celular (español, inglés o portugués) y la tele lo sigue. Se puede
cambiar en **Configuración**. Para agregar otro, copia `control/locales/en.json` como `xx.json` (`fr.json`,
por ejemplo), cambia `_name` y traduce los textos de la derecha. Lo que falte se verá en español.

### Duplicar un iPhone, iPad o Mac (AirPlay)

Abre **Centro de control → Duplicar pantalla** y elige **TV Casera**. La primera vez escribe el PIN de la tele como código
de AirPlay. Para terminar, toca **Inicio** en el control. Se desactiva en **Configuración → AirPlay**, o no se instala con `WITH_AIRPLAY=0`.

Los videos protegidos (Netflix, Disney+…) no se pueden duplicar: comparte su enlace. El PIN debe tener exactamente 4 números.
AirPlay se recibe con [UxPlay](https://github.com/FDH2/UxPlay).

### Tamaño de los sitios web

Los sitios web se abren al **150 %** para leerlos desde el sofá; la pantalla de inicio y los juegos quedan igual. Con un
sitio abierto, el control muestra **A− · 150 % · A+**: toca el porcentaje para volver al tamaño inicial. Chrome recuerda
el tamaño de cada sitio. Para partir de otro, pon `TV_ZOOM=125` en `/home/tv/.config/tv-casera.env` y reinicia la tele.

### Juegos

![Menú de juegos, snake y el celular como mando](docs/games-es.jpg)

**Agregar juegos con un enlace.** En el control: flecha de las apps → **Agregar juegos**. Hay varios listos para agregar con un
toque, o pega el enlace de un proyecto de **GitHub**, de un juego web de **itch.io** o de cualquier página con un juego.
Solo sirven los que se juegan en el navegador. No se instala nada en la iMac: cada juego se abre en un Chrome aparte, sin
acceso a tus sesiones. El celular hace de mando (A = Espacio, B = Enter) o de puntero.

Abre **Juegos** en la tele y que cada jugador escanee el QR: cada celular se vuelve un mando, hasta 8.

- **Trivia:** 10 preguntas que se responden en el celular. Agrega las tuyas en `control/static/trivia.json` (la primera respuesta es la correcta).
- **Snake:** dos minutos. Comer da 1 punto; chocar quita 2 y le da 3 a la serpiente contra la que chocaste.
- **Pong:** por equipos, o solo contra la tele.
- **Doom, Blob Wars y SuperTux:** juegos libres que se instalan desde Ubuntu. Doom usa [Freedoom](https://freedoom.github.io), su
  versión libre; si tienes el original, copia `DOOM.WAD` o `DOOM2.WAD` en `/srv/media/juegos/doom`.
- **SuperTuxKart:** carreras para 1 a 4, cada celular con su propio mando. Elige **Pantalla dividida**, cada uno pulsa A para
  entrar y otra vez A para confirmar su kart. En la carrera, toca A cuando empiece: acelera solo hasta que pulses abajo.
- **Hedgewars:** batalla por turnos con un equipo por celular, o contra la tele si hay uno solo. A dispara (mantén pulsado para
  más fuerza), Y cambia de tipo de arma y X elige otra del mismo tipo.
- **Extreme Tux Racer** (descenso en la nieve) y **OpenArena** (disparos en 3D contra tres rivales, sin conexión a internet).

Salvo SuperTuxKart y Hedgewars, los juegos instalados son para un jugador: todos los mandos mueven al mismo personaje, así que
túrnense. La primera instalación descarga más de 1 GB; para no instalarlos, usa `WITH_GAMES=0`.

En el mando, **Control TV** te devuelve al control de la tele (solo en los celulares que ya tienen el PIN).

El código del juego solo sirve para jugar: los invitados no pueden usar el control, ver el PIN ni apagar la tele.

### Agregar o quitar apps

Edita `control/apps.json`: el orden de la lista es el de la tele y el del control. Cada app lleva
`id`, `name`, `mark` (texto corto del mosaico), `colors`, `about` y `url`. Cada servicio necesita su propia
suscripción, y alguno puede no reproducir en Linux o no estar disponible en tu país.

### Compartir directo desde Netflix, Prime Video, Disney+ y otras

**iPhone (Atajos):**
1. Atajos → **+** → Detalles del atajo → activa **Mostrar en hoja para compartir** (tipos: URL y texto).
2. Agrega la acción **Obtener contenido de URL**:
   - URL: `http://IP_DE_LA_IMAC:8080/api/open`
   - Método: `POST`
   - Encabezado: `X-TV-Pin` = tu PIN
   - Cuerpo: JSON, clave `text` = *Entrada del atajo*
3. Ponle de nombre "Ver en la TV". En YouTube o Netflix: Compartir → Ver en la TV.

**Android:** instala **HTTP Shortcuts** (gratis), crea un atajo `POST` a la misma URL con el
encabezado `X-TV-Pin` y cuerpo JSON `{"text": "{{texto compartido}}"}`, y activa "recibir
contenido compartido". Aparecerá en el menú Compartir.

El servidor saca el enlace del texto compartido, así que sirve también el texto de Netflix que dice "Mira … en Netflix: https://…".

### Icono de cast de YouTube

En la app de YouTube del celular, conectado al mismo Wi‑Fi, toca el icono de **cast** y elige
**TV Casera**. La iMac se anuncia en la red con el protocolo DIAL (`control/dial.py`, UDP 1900) y abre
YouTube en modo TV. No pide PIN: cualquiera conectado a tu red puede mandar videos de YouTube.
El icono de cast de Netflix, Prime Video, Disney+ y las demás solo acepta equipos certificados por
Google, así que ahí la iMac no aparece. Para esas usa "Compartir → Ver en la TV" o pega el enlace
en la pestaña **Enviar**. Los enlaces de títulos de Netflix empiezan a reproducirse directamente.

Si no aparece: revisa que el celular no esté en una red de invitados ni con VPN, y en iPhone
activa Ajustes → YouTube → **Red local**. Como alternativa, vincula con código (abajo).

### YouTube TV con código (alternativa)

El mosaico **Enviar a la TV** abre `youtube.com/tv` haciéndose pasar por una Smart TV. En la app de
YouTube del celular: Configuración → Ver en la TV → **Vincular con código de TV**. Desde ahí
mandas videos como a un Chromecast. Al abrir otro enlace, Chrome vuelve a su modo normal.

## 6. Parte de servidor

```bash
cd /opt/tv-casera/servidor
docker compose up -d      # Jellyfin en :8096, Portainer en https://IP:9443
```

- Copia tus películas a `/srv/media`. En la tele aparecen en **Mis videos**.
- Agrega tus propios servicios en `servidor/docker-compose.yml`.
- **Memoria:** con 8 GB de RAM, deja 3–4 GB para Chrome. Si la reproducción se traba, para servicios con `docker compose stop`.
- La iMac nunca se suspende y SSH está siempre activo.

### Actualizar después de cambiar el proyecto

```bash
scp -r tv-casera admin@IP_DE_LA_IMAC:~
ssh -t admin@IP_DE_LA_IMAC 'sudo bash ~/tv-casera/actualizar.sh'
```

## 7. Ajustes y problemas comunes

| Problema | Solución |
|---|---|
| Sin Wi‑Fi | `sudo apt install bcmwl-kernel-source` (con cable conectado) y reinicia |
| El Wi‑Fi se cuelga | Se recupera solo en unos minutos. Para ver qué pasó: `journalctl -u tv-casera-wifi`. Si se repite, usa cable de red |
| Pantalla negra o Chrome se cierra | En `/home/tv/.config/tv-casera.env` pon `TV_CHROME_EXTRA_FLAGS=--disable-gpu` y reinicia |
| Video entrecortado | Prueba el driver NVIDIA: `sudo WITH_NVIDIA=1 ./install.sh`. Cambiar a SSD también ayuda mucho |
| Netflix en baja calidad | Es normal: en Linux, Netflix llega a 720p–1080p |
| Google no deja iniciar sesión | Reintenta; si persiste, inicia sesión en youtube.com desde el mosaico YouTube (no desde Enviar a la TV) |
| El puntero o el protector no te gustan | Cámbialos en **Configuración**, en el control |
| El celular vuelve a pedir el PIN o la sesión de Jellyfin | Cambió la dirección de la iMac (cable ↔ Wi‑Fi). Usa `http://tvcasera.local:8080` y `http://tvcasera.local:8096`, que no cambian |
| Cambiar el PIN | Edita `TV_PIN=` en `/home/tv/.config/tv-casera.env` y reinicia |
| Ver errores del control | `sudo tail -f /home/tv/.cache/tv-control.log` |
| Reiniciar solo la tele | `sudo systemctl stop getty@tty1; sleep 5; sudo systemctl start getty@tty1` |

## Archivos

```
install.sh                 instalador (ejecutar con sudo)
control/server.py          servidor del control remoto (puerto 8080)
control/apps.json          apps de la tele y del control
control/locales/           traducciones (inglés, portugués…)
control/dial.py            icono de cast de YouTube (DIAL)
control/volume-osd.js      volumen en pantalla
control/scrollbar.js       barra de desplazamiento semitransparente en los sitios
control/webgames.py        juegos web agregados con un enlace
actualizar.sh              instala cambios sin repetir todo el instalador
control/screensaver.js     protector de pantalla: negro o fotos, con la hora
control/settings.py        ajustes que se cambian desde el celular
control/photos.py          tus fotos y las libres de Wikimedia Commons
control/system.py          disco, memoria, temperatura, red y velocidad de internet
control/notice.js          avisos en la tele (apagado automático)
control/game.py            une los celulares con los juegos
control/airplay.py         recibe la pantalla de un iPhone, iPad o Mac
control/native.py          abre los juegos instalados (Doom y otros)
control/titles.py          SuperTuxKart, Hedgewars, Extreme Tux Racer y OpenArena
control/static/games.html  menú de juegos, trivia, snake y pong (en la tele)
control/static/play.html   mando de juego (en el celular)
session/zoom.py            fija el tamaño inicial de los sitios web
session/cursor.py          dibuja el puntero de la tele
docs/                      capturas de esta página
control/static/index.html  control para el celular
control/static/i18n.js     cambia el idioma de las dos pantallas
control/static/tv.html     pantalla de inicio de la tele
session/autostart          arranque de la sesión gráfica (Openbox)
session/esperar-red.conf   arranca con cable o Wi-Fi, lo que esté listo
session/wifi-vigilante.sh  reconecta el Wi-Fi si se cuelga (servicio tv-casera-wifi)
session/apagar.sudoers     permite al control apagar la iMac, nada más
session/kiosk.sh           Chrome en modo kiosco, se relanza si se cierra
session/run-control.sh     mantiene vivo el servidor de control
servidor/docker-compose.yml  servicios internos (Jellyfin, Portainer)
```
