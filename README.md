# TV Casera — turn an old iMac into a Smart TV + home server

**English** · [Español](README.es.md)

TV Casera ("homemade TV") boots an old iMac straight into a Smart TV home screen: YouTube, Netflix,
Prime Video, Disney+, your own videos and more. You control it from any phone on the same network, and
the same machine doubles as a home server with Docker and SSH. Built and tested on a late‑2012 iMac.

![TV home screen with apps, iMac status and QR code](docs/tv-en.jpg)

![Phone remote: pointer, apps and arrows](docs/remote-en.jpg)

![Screen saver with a landscape photo and the time](docs/saver-en.jpg)

<sub>Screenshots use sample data. Screen saver photo: Rbrechko, CC BY-SA 4.0, via Wikimedia Commons.</sub>

```
 Phone ──WiFi──▶ http://IMAC:8080  (web remote)
                       │
                       ▼
   iMac · Ubuntu Server 24.04
   ├─ "tv" session: Openbox + Google Chrome in kiosk mode (stays signed in to your apps)
   ├─ control/server.py: opens links, play/pause, volume, arrows, mouse and keyboard
   └─ Docker: Jellyfin (your videos), Portainer and whatever you add
```

- **Phone remote** with D‑pad, touchpad, keyboard, volume and what's playing. Nothing to install.
- **QR code** on the TV: scan it and the remote opens with the PIN already filled in.
- **YouTube cast icon** works: the iMac shows up as *TV Casera*.
- **English, Spanish and Portuguese**, following your phone's language.
- The clock follows your phone's time zone. No location service involved.

> The installer's messages and the code comments are in Spanish.

## 1. What you need

- The iMac, a USB stick of 8 GB or more and, ideally, an **Ethernet cable**. The iMac's Broadcom Wi‑Fi needs an extra driver.
- A USB keyboard and mouse, only for installing and signing in the first time.

## 2. Install Ubuntu Server 24.04 LTS

1. Download *Ubuntu Server 24.04 LTS* and write it to the USB stick with balenaEtcher.
2. With the iMac off, plug in the USB stick, turn it on and **hold the Option (⌥) key**. Choose "EFI Boot".
3. Install with these options:
   - Erase the whole disk.
   - Give the machine a name such as `tvcasera`.
   - Create your admin user (for example `admin`). Don't call it `tv`: the TV session uses that name.
   - Check **Install OpenSSH server**.
4. Restart and remove the USB stick.

> Tip: reserve a fixed IP for the iMac in your router so the remote's address doesn't change.

## 3. Install TV Casera

On the iMac, or over SSH from another computer:

```bash
git clone https://github.com/oresgraph/imacToTV.git tv-casera
cd tv-casera
sudo ./install.sh            # options: WITH_NVIDIA=1, WITH_DOCKER=0, TV_PIN=1234
sudo reboot
```

After the restart, the iMac goes straight to the TV home screen, which shows a QR code, the remote's address and the PIN.

## 4. First use: sign in to your apps

With the USB keyboard and mouse, open each tile and sign in once. Chrome keeps the session in its own
profile (`/home/tv/.config/tv-chrome`).

> You can also type from the phone (**Keyboard** tab), but that connection isn't encrypted: use the
> **physical keyboard for passwords**.

## 5. The phone remote

Scan the **QR code** on the home screen with your phone's camera. You can also open
`http://IMAC_IP:8080` (or `http://tvcasera.local:8080`) and enter the PIN. Then choose
**"Add to Home Screen"** in the browser to use it like an app.

| Tab | What it's for |
|---|---|
| Pointer | Slide to move, tap to click. Scroll with two fingers; with just one, hold it still for half a second and slide |
| Arrows | Arrows and OK. Hold an arrow to repeat it |
| Keyboard | Type searches |
| Send | Paste a link from any app to watch it on the TV |

Always at hand: what's playing, your apps, Back, Home, play/pause, ±10 seconds, full screen, Esc and volume (with − and + at both ends).
To see **all your apps** in a grid, tap the arrow next to the strip or swipe the strip down. When you change the
volume, the TV shows the percentage on top of whatever is on screen.

On the TV, the **down** arrow opens **all your apps** in full screen; up or Back returns to the row. The background
changes with each app, using the same photos as the screen saver. In the games menu, it is each game's cover.

**100% volume** is 60% of the real level, because the iMac's speakers distort above that. To change it, set
`TV_VOLUME_MAX=80` (or any level) in `/home/tv/.config/tv-casera.env` and restart the TV.

**Settings** (the sliders button) are saved on the iMac and apply right away:

- **Sleep timer:** never (the default, so your services keep running), in 30, 60 or 90 minutes, or when the video ends. The TV warns you one minute
  before, and any button cancels it.
- **Screen saver:** when it starts (10 minutes by default), with a black background, free photos from
  the internet, your own photos or a mix. It never starts while something is playing.
  The time alternates with iMac details: processor, memory, temperature, disk, Docker and internet.
- **My photos:** upload them from the phone. They are stored only on the iMac, shrunk and without their
  location. Anyone on your network who has the PIN can see them.
  If one comes out sideways, rotate it with the button in its left corner.
- **Pointer:** speed (for each phone) and size.
- **iMac status:** disk, memory, temperature, cable or Wi‑Fi, and internet speed. It's also on the home screen.

Internet photos come from [Wikimedia Commons](https://commons.wikimedia.org) and always show their author and
license. Internet speed is measured with Cloudflare's public service at startup and every 6 hours if nothing
is playing; each test uses up to about 30 MB.

**Turn off:** the power button on the remote shuts down the whole iMac, including Jellyfin and the other
services, after asking you to confirm. To turn it back on, press the iMac's power button.

**Time:** the TV uses the time zone of the last phone that opened the remote. If you travel or move, just open it there.

**Language:** the remote uses your phone's language and the TV follows it. You can change it in
**Settings**. To add another one, copy `control/locales/en.json` to `xx.json` (for example `fr.json`),
change `_name` and translate the text on the right. Anything missing shows in Spanish.

### Mirror an iPhone, iPad or Mac (AirPlay)

Open **Control Center → Screen Mirroring** and choose **TV Casera**. The first time, enter the TV's PIN as the AirPlay
code. Press **Home** on the remote to stop. You can turn it off in **Settings → AirPlay**, or skip installing it with `WITH_AIRPLAY=0`.

Protected video (Netflix, Disney+…) can't be mirrored: share its link instead. The PIN must have exactly 4 digits.
AirPlay is received with [UxPlay](https://github.com/FDH2/UxPlay).

### Size of websites

Websites open at **150%** so they can be read from the sofa; the home screen and games stay as designed. While a website
is open, the remote shows **A− · 150 % · A+**: tap the percentage to go back to the starting size. Chrome remembers the
size of each site. To start from another size, set `TV_ZOOM=125` in `/home/tv/.config/tv-casera.env` and restart the TV.

### Games

![Games menu, snake and the phone as a controller](docs/games-en.jpg)

**Add games with a link.** On the remote: apps arrow → **Add games**. Several are ready to add with one tap, or paste the link
of a **GitHub** project, an **itch.io** web game or any page with a game. Only games that run in a browser work. Nothing is
installed on the iMac: each game opens in a separate Chrome with no access to your signed-in sessions. The phone works as a
gamepad (A = Space, B = Enter) or as the pointer.

Open **Games** on the TV and have each player scan the QR code: every phone becomes a controller, up to 8.

- **Trivia:** 10 questions, answered on your phone. Add your own in `control/static/trivia.json` (the first answer is the right one).
- **Snake:** two minutes. Eating gives 1 point; crashing costs 2, and gives 3 to whoever you crash into.
- **Pong:** in teams, or alone against the TV.
- **Doom, Blob Wars and SuperTux:** free games installed from Ubuntu. Doom uses [Freedoom](https://freedoom.github.io), its free
  version; if you own the original, copy `DOOM.WAD` or `DOOM2.WAD` to `/srv/media/juegos/doom`.
- **SuperTuxKart:** races for 1 to 4, each phone with its own controller. Choose **Splitscreen**; everyone presses A to join and
  A again to confirm their kart. Tap A when the race starts: the kart keeps going until you press down.
- **Hedgewars:** turn-based battle with one team per phone, or against the TV if you're alone. A fires (hold for more power), Y
  changes the kind of weapon and X picks another of the same kind.
- **Extreme Tux Racer** (snow slides) and **OpenArena** (3D shooter against three rivals, with no internet connection).

Except for SuperTuxKart and Hedgewars, installed games are for one player: every controller moves the same character, so take
turns. The first install downloads more than 1 GB; to skip them, use `WITH_GAMES=0`.

On the controller, **TV remote** takes you back to the remote (only on phones that already have the PIN).

The game code only lets people play: guests can't use the remote, see the PIN or turn off the TV.

### Add or remove apps

Edit `control/apps.json`: the order of the list is the order on the TV and on the remote. Each app has
`id`, `name`, `mark` (short text on the tile), `colors`, `about` and `url`. Each service needs its own
subscription, and some may not play on Linux or may not be available in your country.

### YouTube cast icon

In the YouTube app, with the phone on the same Wi‑Fi, tap the **cast** icon and choose **TV Casera**.
The iMac announces itself with the DIAL protocol (`control/dial.py`, UDP 1900) and opens YouTube in TV
mode. There's no PIN for this: anyone on your network can send YouTube videos.

If it doesn't show up, check that the phone isn't on a guest network or a VPN and, on iPhone, turn on
Settings → YouTube → **Local Network**. You can also link with a code: open the **Send to TV** tile and,
in the phone app, go to Settings → Watch on TV → **Enter TV code**.

The cast icon in Netflix, Prime Video, Disney+ and others only accepts devices certified by Google, so the
iMac doesn't appear there. Use one of these instead:

### Share from Netflix, Prime Video, Disney+ and others

The quick way: Share → Copy link, and paste it in the **Send** tab. To do it in one tap:

**iPhone (Shortcuts):**
1. Shortcuts → **+** → shortcut details → turn on **Show in Share Sheet** (types: URLs and text).
2. Add the **Get Contents of URL** action:
   - URL: `http://IMAC_IP:8080/api/open`
   - Method: `POST`
   - Header: `X-TV-Pin` = your PIN
   - Body: JSON, key `text` = *Shortcut Input*
3. Name it "Watch on TV". Then, in any app: Share → Watch on TV.

**Android:** install **HTTP Shortcuts** (free), create a `POST` shortcut to the same URL with the
`X-TV-Pin` header and a JSON body `{"text": "{{shared text}}"}`, and let it receive shared content.
It will appear in the Share menu.

The server finds the link inside the shared text. Netflix title links start playing directly.

## 6. The server side

```bash
cd /opt/tv-casera/servidor
docker compose up -d      # Jellyfin on :8096, Portainer on https://IP:9443
```

- Copy your movies to `/srv/media`. They show up on the TV under **My videos**.
- Add your own services in `servidor/docker-compose.yml`.
- **Memory:** with 8 GB of RAM, leave 3–4 GB for Chrome. If playback stutters, stop services with `docker compose stop`.
- The iMac never sleeps and SSH is always on.

### Update

```bash
cd ~/tv-casera && git pull
sudo bash actualizar.sh
```

## 7. Settings and common problems

Settings live in `/home/tv/.config/tv-casera.env`. Restart after changing them.

| Problem | Fix |
|---|---|
| No Wi‑Fi | `sudo apt install bcmwl-kernel-source` (with the cable connected) and restart |
| Wi‑Fi hangs | It recovers by itself within a few minutes. To see what happened: `journalctl -u tv-casera-wifi`. If it keeps happening, use a network cable |
| Black screen or Chrome closes | Set `TV_CHROME_EXTRA_FLAGS=--disable-gpu` |
| Choppy video | Try the NVIDIA driver: `sudo WITH_NVIDIA=1 ./install.sh`. An SSD also helps a lot |
| Netflix in low quality | That's normal: on Linux, Netflix reaches 720p–1080p |
| Google won't let you sign in | Try again; if it persists, sign in at youtube.com from the YouTube tile |
| Pointer or screen saver not to your liking | Change them in **Settings** on the remote |
| Phone asks for the PIN or the Jellyfin sign-in again | The iMac's address changed (cable ↔ Wi‑Fi). Use `http://tvcasera.local:8080` and `http://tvcasera.local:8096`, which stay the same |
| Change the PIN | Edit `TV_PIN=` |
| See the remote's errors | `sudo tail -f /home/tv/.cache/tv-control.log` |
| Restart only the TV | `sudo systemctl stop getty@tty1; sleep 5; sudo systemctl start getty@tty1` |

## Files

```
install.sh                   installer (run with sudo)
actualizar.sh                installs changes without repeating the whole installer
control/server.py            remote control server (port 8080)
control/apps.json            apps on the TV and the remote
control/locales/             translations (English, Portuguese…)
control/dial.py              YouTube cast icon (DIAL)
control/volume-osd.js        on-screen volume
control/scrollbar.js        see-through scroll bar on websites
control/webgames.py         web games added with a link
control/screensaver.js       screen saver: black or photos, with the time
control/settings.py          settings changed from the phone
control/photos.py            your photos and the free ones from Wikimedia Commons
control/system.py            disk, memory, temperature, network and internet speed
control/notice.js            on-screen notices (sleep timer)
control/game.py              connects the phones to the games
control/airplay.py           receives the screen of an iPhone, iPad or Mac
control/native.py            opens the installed games (Doom and others)
control/titles.py            SuperTuxKart, Hedgewars, Extreme Tux Racer and OpenArena
control/static/games.html    games menu, trivia, snake and pong (on the TV)
control/static/play.html     game controller (on the phone)
session/zoom.py              sets the starting size of websites
session/cursor.py            draws the TV's mouse pointer
docs/                        screenshots for this page
control/static/index.html    phone remote
control/static/tv.html       TV home screen
control/static/i18n.js       switches the language of both screens
session/autostart            starts the graphical session (Openbox)
session/esperar-red.conf     boots with cable or Wi-Fi, whichever is ready
session/wifi-vigilante.sh    reconnects the Wi-Fi if it hangs (tv-casera-wifi service)
session/apagar.sudoers       lets the remote shut down the iMac, nothing else
session/kiosk.sh             Chrome in kiosk mode, reopens if it closes
session/run-control.sh       keeps the control server running
servidor/docker-compose.yml  home services (Jellyfin, Portainer)
```
