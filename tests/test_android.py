"""APK içindeki Python sunucusu ve yedeklerin uçtan uca sınamaları."""
import http.client
import json
import os
import shutil
import stat
import tempfile
import threading
import unittest
import zipfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from test_api import Client, seed
from fototakip import db, server
from android import boot, lan
with patch.dict(os.environ, FT_DATA="unused"):
    from android import storage


class Android(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name)
        for ctx in (patch.dict(os.environ, FT_KEY="test-gate"),
                    patch.multiple(storage, ROOT=root, ARCHIVE=root/"daily.zip",
                                   PENDING=root/"restore", ERROR="")):
            ctx.start()
            self.addCleanup(ctx.stop)
        self.cfg = server.Config(host="127.0.0.1", port=0, data_dir=tmp.name, quiet=True, geocoder="off")
        self.srv = server.make_server(self.cfg, boot.DeviceHandler)
        self.srv.device_backup = storage.state
        self.srv.lan_url = lan.state
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.addCleanup(lan.close)
        self.headers = {"Cookie": "gate=test-gate", "Content-Type": "application/json"}

    def call(self, path, body=None, **headers):
        with closing(http.client.HTTPConnection("127.0.0.1", self.srv.server_port, timeout=10)) as c:
            c.request("GET" if body is None else "POST", path,
                      None if body is None else json.dumps(body), {**self.headers, **headers})
            r = c.getresponse()
            return r.status, r.read()

    def login(self):
        seed.seed_demo(self.cfg.db_path, str(self.root))
        status, data = self.call("/api/login", {"username":"yonetici", "password":seed.DEMO_PASSWORD})
        self.assertEqual(status, 200)
        self.headers["Authorization"] = "Bearer " + json.loads(data)["token"]

    def test_device_lan(self):
        self.assertEqual(self.call("/", Cookie="")[0], 403)
        self.assertEqual(self.call("/", Cookie="gate=wrong")[0], 403)
        self.assertEqual(self.call("/")[0], 200)
        self.login()
        with patch.object(lan, "address", return_value="127.0.0.1"), patch.object(lan.api, "demo_password_users", return_value=[]):
            self.assertEqual(self.call("/api/admin/device-lan", {"enabled":True})[0], 200)
        user = Client(lan.state()).login("yonetici")
        for path in ("device-backup", "import", "device-lan"):
            self.assertEqual(user.call("POST", "/api/admin/"+path, {"action":"save"})[0], 403)
        with closing(http.client.HTTPConnection(*lan.listener.server_address)) as c:
            c.request("GET", "/", headers={"Host":"invalid.example"})
            self.assertEqual(c.getresponse().status, 403)
        lan.close()
        self.assertFalse(lan.state())

    def test_tunnel_is_not_device(self):
        self.login()
        with patch.multiple(self.srv.tunnel, mode="quick", status="running", url="https://test.example"):
            headers = {"Host":"test.example", "X-Forwarded-Proto":"https", "Cookie":""}
            self.assertEqual(self.call("/", **headers)[0], 200)
            self.assertEqual(self.call("/api/admin/import", {}, **headers)[0], 403)
            headers["Host"] = "other.example"
            self.assertEqual(self.call("/", **headers)[0], 403)

    def test_daily_and_external(self):
        self.login()
        storage.snapshot(self.cfg)
        storage.PENDING.touch()
        storage.restore()
        first = storage.active()
        self.assertNotEqual(first, self.root, storage.ERROR)
        status, archive = self.call("/api/backup")
        self.assertEqual(status, 200)
        (self.root/"incoming.zip").write_bytes(archive)
        self.assertEqual(self.call("/api/admin/import", {}, Authorization="")[0], 401)
        self.assertEqual(self.call("/api/admin/import", {})[0], 200)
        storage.cleanup_previous()
        self.assertFalse((self.root/"fototakip.db").exists())
        storage.restore()
        self.assertTrue(first.exists())
        storage.cleanup_previous()
        self.assertFalse(first.exists())
        with closing(db.connect(str(storage.active()/"fototakip.db"))) as con:
            self.assertFalse(con.execute("SELECT 1 FROM sessions").fetchone())
            self.assertTrue(con.execute("SELECT 1 FROM tasks").fetchone())

    def test_new_phone(self):
        with tempfile.TemporaryDirectory() as old:
            cfg = server.Config(data_dir=old)
            db.init(cfg.db_path)
            seed.seed_demo(cfg.db_path, old)
            storage.snapshot(cfg)
        shutil.copy(storage.ARCHIVE, self.root/"incoming.zip")
        self.assertEqual(self.call("/api/admin/import", {})[0], 200)
        storage.restore()
        self.assertNotEqual(storage.active(), self.root, storage.ERROR)

    def test_bad_zip(self):
        link = zipfile.ZipInfo("photos/file.jpg")
        link.external_attr = stat.S_IFLNK << 16
        for entry in ("../escape", link, "fototakip.db"):
            with zipfile.ZipFile(self.root/"incoming.zip", "w") as z:
                z.writestr(entry, b"invalid")
            self.assertEqual(self.call("/api/admin/import", {})[0], 400)
            self.assertFalse(storage.PENDING.exists())
            self.assertEqual(storage.active(), self.root)
            self.assertFalse(list(self.root.glob("restored-*")))
