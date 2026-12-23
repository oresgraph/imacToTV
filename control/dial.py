"""DIAL: hace que la iMac aparezca en el icono de cast de la app de YouTube.

La app busca teles en la red con SSDP (UDP 1900), lee su descripción en /dd.xml
y pide abrir YouTube en /apps/YouTube. Desde ahí, youtube.com/tv y el celular se
hablan directamente. DIAL no usa PIN: cualquiera en la red de la casa puede
mandar un video de YouTube, pero solo puede abrir youtube.com/tv, nada más.
"""
import socket
import struct
import threading
import time
import urllib.parse
import uuid
from xml.sax.saxutils import escape

GROUP, SSDP_PORT = "239.255.255.250", 1900
DIAL_ST = "urn:dial-multiscreen-org:service:dial:1"
NAME = "TV Casera"
MAX_PARAMS = 4096


def _machine_id():
    try:
        with open("/etc/machine-id") as f:
            return f.read().strip()
    except OSError:
        return socket.gethostname()


UDN = str(uuid.uuid5(uuid.NAMESPACE_DNS, "tv-casera." + _machine_id()))


def local_ip_for(addr):
    """IP propia con la que se llega a esa dirección (cable o Wi-Fi)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((addr, 9))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def origin_allowed(origin):
    """Las apps no mandan Origin (o mandan package:). De la web, solo YouTube."""
    if not origin or origin.startswith("package:"):
        return True
    u = urllib.parse.urlparse(origin)
    host = u.hostname or ""
    return u.scheme == "https" and (host == "youtube.com" or host.endswith(".youtube.com"))


def launch_url(body, port):
    """Dirección de YouTube TV con los datos de vinculación que mandó el celular."""
    params = [(k, v) for k, v in urllib.parse.parse_qsl(body[:MAX_PARAMS], keep_blank_values=True)
              if k not in ("additionalDataUrl", "launch")]
    params += [("launch", "dial"),
               ("additionalDataUrl", f"http://localhost:{port}/apps/YouTube/dial_data")]
    return "https://www.youtube.com/tv?" + urllib.parse.urlencode(params)


def device_xml():
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<root xmlns="urn:schemas-upnp-org:device-1-0">'
            '<specVersion><major>1</major><minor>0</minor></specVersion><device>'
            '<deviceType>urn:schemas-upnp-org:device:tvdevice:1</deviceType>'
            f'<friendlyName>{escape(NAME)}</friendlyName>'
            '<manufacturer>TV Casera</manufacturer><modelName>TV Casera</modelName>'
            f'<UDN>uuid:{UDN}</UDN></device></root>')


def app_xml(running, data):
    extra = "".join(f"<{k}>{escape(v)}</{k}>" for k, v in data.items())
    link = '<link rel="run" href="run"/>' if running else ""
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<service xmlns="urn:dial-multiscreen-org:schemas:dial" dialVer="2.1">'
            '<name>YouTube</name><options allowStop="true"/>'
            f'<state>{"running" if running else "stopped"}</state>{link}'
            f'<additionalData>{extra}</additionalData></service>')


def parse_app_data(body):
    """Datos que deja YouTube TV (sobre todo screenId) para que los lea el celular."""
    return {k: v for k, v in urllib.parse.parse_qsl(body[:MAX_PARAMS])
            if k.isascii() and k.isidentifier()}


def _reply(ip, port, st):
    return ("HTTP/1.1 200 OK\r\nCACHE-CONTROL: max-age=1800\r\nEXT:\r\n"
            f"LOCATION: http://{ip}:{port}/dd.xml\r\n"
            "SERVER: Linux/6 UPnP/1.1 TVCasera/1.0\r\n"
            f"ST: {st}\r\nUSN: uuid:{UDN}::{st}\r\nBOOTID.UPNP.ORG: 1\r\n\r\n").encode()


def _serve(port):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("", SSDP_PORT))
    sock.settimeout(30)
    joined = None
    with sock:
        while True:
            # Se une de nuevo si cambió la red (por ejemplo, de cable a Wi-Fi).
            ip = local_ip_for("192.0.2.1")
            if ip != joined and ip != "127.0.0.1":
                try:
                    sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                                    struct.pack("4s4s", socket.inet_aton(GROUP),
                                                socket.inet_aton(ip)))
                except OSError as e:
                    print(f"DIAL: no pude escuchar en {ip}: {e}", flush=True)
                joined = ip
            try:
                data, addr = sock.recvfrom(2048)
            except socket.timeout:
                continue
            lines = data.decode("utf-8", "replace").split("\r\n")
            if not lines[0].upper().startswith("M-SEARCH"):
                continue
            headers = {k.strip().upper(): v.strip() for k, _, v in
                       (line.partition(":") for line in lines[1:])}
            if headers.get("ST") in (DIAL_ST, "ssdp:all"):
                try:
                    sock.sendto(_reply(local_ip_for(addr[0]), port, DIAL_ST), addr)
                except OSError:
                    pass


def start_discovery(port):
    def loop():
        while True:
            try:
                _serve(port)
            except OSError as e:
                print(f"DIAL: {e}; reintento en 30 s", flush=True)
            time.sleep(30)
    threading.Thread(target=loop, daemon=True).start()
