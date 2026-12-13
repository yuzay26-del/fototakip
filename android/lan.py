"""Kullanıcı isteğiyle yalnızca özel IPv4 adresinde açılan ekip erişimi."""
import ipaddress
import socket
import threading
from http.server import ThreadingHTTPServer

from fototakip import api, server

LOCK = threading.Lock()
listener = None


def state():
    return "http://%s:%d" % listener.server_address if listener else ""


def address():
    # UDP bağlantısı paket göndermeden sistemin seçtiği çıkış adresini verir.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.connect(("1.1.1.1", 443))
        addr = ipaddress.ip_address(sock.getsockname()[0])
    if not any(addr in ipaddress.ip_network(net) for net in ("192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12")):
        raise OSError
    return str(addr)


class LocalHandler(server.Handler):
    def _dispatch(self):
        if self.server.stopping.is_set() or self.headers.get("Host") != "%s:%d" % self.server.server_address:
            self.send_error(403)
            return
        self.device = False
        return super()._dispatch()


def close():
    global listener
    with LOCK:
        if listener:
            listener.stopping.set()
            listener.shutdown()
            listener.server_close()
            listener = None


@api.route("POST", "/api/admin/device-lan")
def change(req):
    global listener
    api.need_owner(req)
    if not getattr(req.h, "device", False):
        raise api.ApiError(403, "device", "Yalnızca sunucu telefonundan yönetilebilir.")
    with LOCK:
        if listener:
            listener.stopping.set()
            listener.shutdown()
            listener.server_close()
            listener = None
        if req.json().get("enabled") is True:
            if api.demo_password_users(req.con):
                raise api.ApiError(409, "demo", "Önce örnek hesap parolalarını değiştir.")
            try:
                local = ThreadingHTTPServer((address(), 0), LocalHandler)
            except OSError:
                raise api.ApiError(409, "address", "Özel ağ adresi bulunamadı. Wi-Fi bağlantısını kontrol et.")
            main = req.h.server
            local.cfg, local.geo, local.bus, local.tunnel = main.cfg, main.geo, main.bus, main.tunnel
            local.stopping = threading.Event()
            listener = local
            threading.Thread(target=local.serve_forever, daemon=True).start()
        return {"url": state()}
