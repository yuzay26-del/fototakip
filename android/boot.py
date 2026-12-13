import os
import threading
import traceback
from http.cookies import CookieError, SimpleCookie

from fototakip import api, db, server


class DeviceHandler(server.Handler):
    def _dispatch(self):
        self.device = False
        tunnel = self.server.tunnel
        if (tunnel.mode in ('quick', 'named') and tunnel.status == 'running'
                and self._https() and tunnel.url == 'https://' + self.headers.get('Host', '').lower()):
            return super()._dispatch()
        try:
            cookie = SimpleCookie(self.headers.get('Cookie', '')).get("gate")
        except CookieError:
            cookie = None
        if not cookie or cookie.value != os.environ["FT_KEY"]:
            self.send_error(403)
            return
        self.device = True
        return super()._dispatch()


def run():
    data = os.environ["FT_DATA"]
    try:
        import storage, lan
        storage.restore()
        port_file = data + "/port"
        port = int(open(port_file).read()) if os.path.isfile(port_file) else 0
        cfg = server.Config(host="127.0.0.1", port=port, data_dir=str(storage.active()), quiet=True)
        try:
            srv = server.make_server(cfg, DeviceHandler)
        except OSError:
            cfg.port = 0
            srv = server.make_server(cfg, DeviceHandler)
        with open(port_file,"w") as f:
            f.write(str(srv.server_address[1]))
        code = ''
        if db.is_empty(cfg.db_path):
            con = db.connect(cfg.db_path)
            try:
                code = api.new_setup_code(con)
            finally:
                con.close()
        try:
            storage.cleanup_previous()
        except (OSError, ValueError):
            storage.ERROR = "Önceki yedek dizini temizlenemedi."
        with open(data+'/tmp.ready','w') as f:
            print(srv.server_address[1],code,file=f)
        os.replace(data+'/tmp.ready',data+'/ready')
        srv.device_backup = storage.state
        srv.lan_url = lan.state
        threading.Thread(target=storage.daily, args=(cfg,), daemon=True).start()
        if not code:
            con = db.connect(cfg.db_path)
            try:
                if db.setting(con, "tunnel_autostart", "0") == "1":
                    try:
                        api.start_tunnel(con, cfg, srv.tunnel)
                    except api.ApiError as exc:
                        srv.tunnel.error = exc.message
            finally:
                con.close()
        def watch_stop():
            while not srv.stopping.wait(0.5):
                if os.path.exists(data + "/stop"):
                    lan.close()
                    srv.shutdown()
                    break
        threading.Thread(target=watch_stop, daemon=True).start()
        srv.serve_forever()
        srv.server_close()
        with storage.LOCK, db.WRITE_LOCK:
            os.unlink(data + "/stop")
    except BaseException:
        with open(data+'/error','w') as f:
            traceback.print_exc(file=f)
