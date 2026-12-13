import os, traceback
def run():
    data = os.environ["FT_DATA"]
    try:
        from fototakip import db, api, server
        import storage, threading, lan
        from http.cookies import SimpleCookie
        storage.restore()
        secret = os.environ['FT_KEY']
        dispatch = server.Handler._dispatch
        def private(self):
            self.device = False
            if isinstance(self, server.SignatureHandler):
                return dispatch(self)
            tunnel = self.server.tunnel
            if (tunnel.mode in ('quick', 'named') and tunnel.status == 'running'
                    and self._https() and tunnel.url == 'https://' + self.headers.get('Host', '').lower()):
                return dispatch(self)
            c = SimpleCookie(self.headers.get('Cookie',''))
            if 'gate' not in c or c['gate'].value != secret:
                self.send_error(403)
                return
            self.device = True
            return dispatch(self)
        server.Handler._dispatch = private
        port_file = data + "/port"
        port = int(open(port_file).read()) if os.path.isfile(port_file) else 0
        cfg = server.Config(host="127.0.0.1", port=port, data_dir=str(storage.active()), quiet=True)
        try:
            srv = server.make_server(cfg)
        except OSError:
            cfg.port = 0
            srv = server.make_server(cfg)
        with open(port_file,"w") as f:
            f.write(str(srv.server_address[1]))
        code = ''
        if db.is_empty(cfg.db_path):
            con = db.connect(cfg.db_path)
            try:
                code = api.new_setup_code(con)
            finally:
                con.close()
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
        srv.serve_forever()
    except BaseException:
        with open(data+'/error','w') as f:
            traceback.print_exc(file=f)
