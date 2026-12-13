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

    def test_incomplete_media_preserves_good_daily_and_blocks_export(self):
        self.login()
        storage.snapshot(self.cfg)
        original = storage.ARCHIVE.read_bytes()
        with closing(db.connect(self.cfg.db_path)) as con:
            path = self.root/"photos"/con.execute("SELECT path FROM photos LIMIT 1").fetchone()[0]
        path.unlink()
        for missing in (True, False):
            if not missing:
                path.touch()
            self.assertEqual(self.call("/api/admin/device-backup", {"action":"save"})[0], 409)
            self.assertTrue(storage.state()["error"])
            self.assertEqual(self.call("/api/backup")[0], 409)
            self.assertEqual(storage.ARCHIVE.read_bytes(), original)
        storage.PENDING.touch()
        storage.restore()
        storage.cleanup_previous()
        self.assertNotEqual(storage.active(), self.root)
        self.assertTrue((storage.active()/"photos"/path.name).stat().st_size)
        self.assertTrue((self.root/"fototakip.db").exists())

    def test_history_selection_and_recovery(self):
        self.login()
        import time
        endpoint = "/api/admin/device-backup"
        for day in range(9, 0, -1):
            storage.snapshot(self.cfg)
            stamp = time.time() - 86400*day
            os.utime(storage.ARCHIVE, (stamp, stamp))
        storage.snapshot(self.cfg)
        copies = storage.state()["copies"]
        self.assertEqual(len(copies), 7)
        self.assertEqual(self.call(endpoint, {"action":"restore","copy":"../daily.zip"})[0], 404)
        with closing(db.connect(self.cfg.db_path)) as con:
            db.set_setting(con, "test_marker", "current")
        self.assertEqual(self.call(endpoint, {"action":"restore","copy":copies[-1]["id"]})[0], 200)
        with closing(db.connect(self.cfg.db_path)) as con:  # 1.4.0: işlem geçmişi
            action, detail = con.execute("SELECT action, detail FROM audit ORDER BY id DESC LIMIT 1").fetchone()
        self.assertEqual(action, "restore_planned")
        self.assertIn(copies[-1]["id"], detail)
        storage.restore()
        self.assertEqual(storage.ERROR, "")
        with closing(db.connect(str(storage.active()/"fototakip.db"))) as con:
            self.assertEqual(db.setting(con, "test_marker", "old"), "old")
        stage = storage.prepare(self.root/"recovery.zip")
        with closing(db.connect(str(stage/"fototakip.db"))) as con:
            self.assertEqual(db.setting(con, "test_marker", ""), "current")

    def test_device_backup_actions_are_logged(self):
        self.login()
        endpoint = "/api/admin/device-backup"
        for action in ("enable", "disable", "nope"):
            self.call(endpoint, {"action": action})
        with closing(db.connect(self.cfg.db_path)) as con:
            rows = [json.loads(r[0])[0]["n"] for r in con.execute(
                "SELECT detail FROM audit WHERE action = 'device_backup' ORDER BY id")]
        self.assertEqual(rows, ["Günlük yedek açıldı", "Günlük yedek kapatıldı"], "Geçersiz işlem kaydedilmez")

    def test_vault_failure_never_falls_back_to_plaintext(self):
        self.login()
        storage.snapshot(self.cfg)
        previous = storage.ARCHIVE.read_bytes()
        with patch.dict(os.environ, FT_VAULT="1"), patch.object(storage, "vault", side_effect=ValueError):
            with self.assertRaises(ValueError):
                storage.snapshot(self.cfg)
        self.assertEqual(storage.ARCHIVE.read_bytes(), previous)
        self.assertTrue(storage.ERROR)

    def test_unrelated_files_not_exported(self):
        self.login()
        (self.root/"photos"/"unused.jpg").write_bytes(b"not referenced")
        storage.snapshot(self.cfg)
        with zipfile.ZipFile(storage.ARCHIVE) as z:
            self.assertNotIn("photos/unused.jpg", z.namelist())
            self.assertIsNone(z.testzip())

    def test_failed_recovery_does_not_switch_data(self):
        self.login()
        storage.snapshot(self.cfg)
        storage.PENDING.touch()
        with patch.object(storage, "write_copy", side_effect=ValueError("vault unavailable")):
            storage.restore()
        self.assertEqual(storage.active(), self.root)
        self.assertFalse(list(self.root.glob("restored-*")))
        self.assertFalse((self.root/"previous").exists())
        self.assertTrue(storage.ERROR)
        self.assertTrue((self.root/"fototakip.db").exists())

    def test_vault_file_protocol(self):
        # Android gözlemcisinin dosya teslimini benzet. Kripto ayrıca Java'da sınanır.
        def worker(_):
            marker, = self.root.glob("vault-*.job")
            directory = marker.with_suffix("")
            data = (directory/"input").read_bytes()
            if (directory/"seal").exists():
                result = b"FTL1" + data
            else:
                self.assertTrue(data.startswith(b"FTL1"))
                result = data[4:]
            (directory/"output").write_bytes(result)
            (directory/"ok").touch()
        self.login()
        with patch.dict(os.environ, FT_VAULT="1"), patch.object(storage, "time") as clock:
            clock.monotonic.return_value = 0
            clock.sleep.side_effect = worker
            storage.snapshot(self.cfg)
            self.assertTrue(storage.state()["copies"][0]["encrypted"])
            stage = storage.local_stage(storage.ARCHIVE)
            self.assertTrue((stage/"fototakip.db").exists())
            self.assertFalse(list(self.root.glob("vault-*")))

    # ---- FT-006 ----
    def test_cleanup_keeps_only_active_copy(self):
        """Arka arkaya geri yüklemelerde diskte yalnızca etkin kopya kalır, kök veriler bir kez temizlenir."""
        self.login()
        storage.snapshot(self.cfg)
        for _ in range(3):
            storage.PENDING.touch()
            storage.restore()
            self.assertEqual(storage.ERROR, "")
            storage.cleanup_previous()
            self.assertEqual(list(self.root.glob("restored-*")), [storage.active()])
            self.assertFalse((self.root/"previous").exists())
        self.assertFalse((self.root/"fototakip.db").exists())

    def test_cleanup_keeps_original_when_restore_did_not_switch(self):
        self.login()
        (self.root/"previous").write_text("original")  # geri yükleme yarıda kalmış: 'current' yok
        storage.cleanup_previous()
        self.assertTrue((self.root/"fototakip.db").exists(), "Etkin olan özgün veri silinmemeli")
        self.assertFalse((self.root/"previous").exists())

    def test_import_needs_device_and_owner(self):
        self.assertEqual(self.call("/api/admin/import", {}, Cookie="")[0], 403)
        self.assertEqual(self.call("/api/admin/import", {}, Cookie="gate=wrong")[0], 403)
        self.login()
        status, data = self.call("/api/login", {"username": "yonetici2", "password": seed.STRONG_PASSWORD})
        self.assertEqual(status, 200)
        manager = {"Authorization": "Bearer " + json.loads(data)["token"]}
        (self.root/"incoming.zip").write_bytes(b"x")
        self.assertEqual(self.call("/api/admin/import", {}, **manager)[0], 403)
        self.assertEqual(self.call("/api/admin/import", {}, Authorization="")[0], 401)
        self.assertFalse(storage.PENDING.exists())

    def test_apk_runtime_layout(self):
        """runtime.zip düzeni: boot.py, storage.py, lan.py, fototakip/ ve web/ aynı klasörde (0.7.0 çökmesi)."""
        import subprocess
        import sys
        import time
        import urllib.request
        repo = Path(__file__).resolve().parent.parent
        app, data = self.root/"app", self.root/"data"
        app.mkdir()
        data.mkdir()
        for name in ("boot.py", "storage.py", "lan.py"):
            shutil.copy(repo/"android"/name, app/name)
        ignore = shutil.ignore_patterns("__pycache__")
        shutil.copytree(repo/"fototakip", app/"fototakip", ignore=ignore)
        shutil.copytree(repo/"web", app/"web", ignore=ignore)
        env = {**os.environ, "FT_DATA": str(data), "FT_KEY": "apk-gate", "PYTHONDONTWRITEBYTECODE": "1"}
        env.pop("PYTHONPATH", None)
        proc = subprocess.Popen([sys.executable, "-c", "import sys; sys.path.insert(0, '.'); import boot; boot.run()"],
                                cwd=app, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # hata: data/error
        self.addCleanup(proc.kill)
        deadline = time.monotonic() + 30
        while not (data/"ready").exists() and not (data/"error").exists() and time.monotonic() < deadline:
            time.sleep(0.1)
        self.assertFalse((data/"error").exists(), (data/"error").read_text() if (data/"error").exists() else "")
        port, code = ((data/"ready").read_text().split() + [""])[:2]
        self.assertTrue(code, "Boş kurulumda kurulum kodu üretilmeli")
        def get(path):
            req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", headers={"Cookie": "gate=apk-gate"})
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, r.read()
        status, page = get("/")
        self.assertEqual(status, 200)
        self.assertIn(b"app.js", page)
        self.assertEqual(get("/palettes.json")[0], 200)
        self.assertTrue(json.loads(get("/api/health")[1])["needs_setup"])
        (data/"stop").touch()
        self.assertEqual(proc.wait(timeout=15), 0)
        self.assertFalse((data/"stop").exists())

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
