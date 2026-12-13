"""Müşteri puanları, bağlantı kapsamı ve duyuru akışı."""

import os
import tempfile
import threading
import unittest
from contextlib import closing
from unittest import mock
from urllib.parse import urlsplit

from fototakip import api, db
from fototakip.server import Config, make_server
import ornek_veri as seed
from test_api import Client


class MemnuniyetTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cfg = Config(host="127.0.0.1", port=0, data_dir=tmp.name, quiet=True, geocoder="off")
        self.server = make_server(self.cfg)
        self.addCleanup(self.server.server_close)
        seed.seed_demo(self.cfg.db_path, self.cfg.data_dir)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.guest = Client(self.base)
        self.owner = self.login("yonetici")
        self.jobs = {t["no"]: t for t in self.owner.boot()["tasks"]}
        for patcher in (mock.patch.object(api, "_TRACK_HITS", {}),
                        mock.patch.object(api, "share_address", return_value="https://takip.example.test")):
            patcher.start()
            self.addCleanup(patcher.stop)

    def login(self, username):
        password = seed.STRONG_PASSWORD if username in ("lider", "yonetici2") else seed.DEMO_PASSWORD
        return Client(self.base).login(username, password)

    def path(self, no):
        return "/api/tasks/" + self.jobs[no]["id"]

    def share(self, no, close=False):
        if close:
            self.assertEqual(self.owner.call("PATCH", self.path(no), {"status": "done", "reason": "Bitti"})[0], 200)
        status, data = self.owner.call("POST", self.path(no) + "/share", {})
        self.assertEqual(status, 200, data)
        return data["id"], urlsplit(data["url"]).fragment

    def rate(self, ticket, client=None, **changes):
        body = {"ticket": ticket, "service": 5, "staff": 5, "timeliness": 5, "overall": 5, **changes}
        return (client or self.guest).call("POST", "/api/takip/puan", body)

    def test_signature_tunnel_validation_and_latest_submission_per_link(self):
        public = Client(f"http://127.0.0.1:{self.server.signature_port()}")
        _, opened = self.share(141)
        self.assertEqual(self.rate(opened, public)[0], 409)
        self.assertNotIn("rating", public.call("POST", "/api/takip", {"ticket": opened})[1])
        _, ticket = self.share(144)
        _, separate = self.share(144)
        for values in ({"service": True}, {"staff": 0}, {"timeliness": 6}, {"overall": "5"},
                       {"service": None}, {"comment": "x" * 1001}, {"comment": []}, {"comment": "\ud800"}):
            self.assertEqual(self.rate(ticket, public, **values)[0], 400)
        self.assertEqual(self.rate(ticket, public, comment="x" * 1000)[0], 200)
        comment = '<img src=x onerror="alert(1)">'
        status, result = self.rate(ticket, public, service=3, comment=comment)
        self.assertEqual(status, 200, result)
        self.assertEqual(result["rating"]["average"], 4.5)
        self.assertEqual(result["rating"]["comment"], comment)
        self.assertEqual(public.call("POST", "/api/takip", {"ticket": ticket})[1]["rating"], result["rating"])
        self.assertIsNone(public.call("POST", "/api/takip", {"ticket": separate})[1]["rating"])
        self.assertEqual(self.rate(separate, service=4)[0], 200)
        job = next(t for t in self.owner.boot()["tasks"] if t["no"] == 144)
        self.assertEqual([r["comment"] for r in job["ratings"]], ["", comment])
        self.assertEqual(public.call("GET", "/api/admin/satisfaction")[0], 404)

    def test_gone_matches_tracking_and_shares_rate_limit(self):
        sid, ticket = self.share(144)
        self.assertEqual(self.rate(ticket)[0], 200)
        self.assertEqual(self.owner.call("DELETE", "/api/shares/" + sid)[0], 200)
        expired_id, expired = self.share(144)
        with closing(db.connect(self.cfg.db_path)) as con:
            con.execute("UPDATE share_links SET expires_at=? WHERE id=?", (db.now(), expired_id))
        _, trashed = self.share(141, close=True)
        self.assertEqual(self.owner.call("DELETE", self.path(141))[0], 200)
        gone = self.guest.call("POST", "/api/takip", {})
        self.assertEqual(gone[0], 410)
        for value in (None, "bozuk", ticket, expired, trashed, expired_id + "." + "a" * 32):
            self.assertEqual(self.rate(value, service=False), gone)
        with mock.patch.object(api, "time", wraps=api.time) as clock:
            clock.monotonic.return_value = 10**9  # gerçek saatle aynı dakikaya düşmesin
            for _ in range(29):
                self.assertEqual(self.guest.call("POST", "/api/takip", {"ticket": "bozuk"})[0], 410)
            self.assertEqual(self.rate(ticket)[0], 410)
            self.assertEqual(self.rate(ticket)[0], 429)
            self.assertEqual(self.guest.call("POST", "/api/takip", {"ticket": "bozuk"})[0], 429)

    def test_low_notices_and_scoped_profile(self):
        lead, manager, field = (self.login(n) for n in ("lider", "yonetici2", "saha1"))
        _, team_ticket = self.share(141, close=True)
        _, other_ticket = self.share(142, close=True)
        private_comment = "Başka ekibin değerlendirmesi"
        self.assertEqual(self.rate(team_ticket, service=1)[0], 200)  # ortalama 4, tek başlık 1
        self.assertEqual(self.rate(other_ticket, service=2, staff=2, timeliness=2, overall=2, comment=private_comment)[0], 200)
        inbox = lambda c: c.call("GET", "/api/notices")[1]["inbox"]
        surviving, = inbox(lead)
        self.assertEqual(surviving["task_id"], self.jobs[141]["id"])
        self.assertEqual(surviving["name"], "Sistem")
        self.assertEqual(len(inbox(manager)), 2)
        self.assertEqual(len(inbox(self.owner)), 2)
        self.assertEqual(inbox(field), [])
        path = "/api/notices/action"
        action = {"id": surviving["id"], "action": "open"}
        self.assertEqual(field.call("POST", path, action)[0], 404)
        self.assertEqual(lead.call("POST", path, action)[0], 200)
        self.assertEqual(self.rate(team_ticket, staff=1)[0], 200)
        repeated, = inbox(lead)
        self.assertEqual(repeated["id"], surviving["id"])
        self.assertTrue(repeated["opened"])
        profile = f"/api/projects/{self.jobs[141]['project_id']}/profile"
        self.assertEqual(manager.call("GET", profile)[1]["satisfaction"], {"count": 2, "average": 3.0})
        for client in (lead, field):
            self.assertEqual(client.call("GET", profile)[1]["satisfaction"], {"count": 1, "average": 4.0})
            self.assertNotIn(private_comment, str(client.boot()["tasks"]))
        self.assertEqual(self.rate(team_ticket, service=3)[0], 200)
        self.assertEqual(inbox(lead), [])
        ratings = manager.call("GET", "/api/admin/satisfaction")[1]["ratings"]
        self.assertEqual([r["task_id"] for r in ratings], [self.jobs[142]["id"]])
        self.assertEqual(ratings[0]["comment"], private_comment)
        self.assertEqual(self.owner.call("DELETE", self.path(142))[0], 200)
        self.assertEqual(inbox(manager), [])
        self.assertEqual(manager.call("GET", "/api/admin/satisfaction")[1]["ratings"], [])
        self.assertEqual(manager.call("GET", profile)[1]["satisfaction"], {"count": 1, "average": 4.5})
        self.assertEqual(self.owner.call("DELETE", "/api/trash/" + self.jobs[142]["id"])[0], 200)
        with closing(db.connect(self.cfg.db_path)) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM satisfaction").fetchone()[0], 1)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM recipients").fetchone()[0], 0)


class MemnuniyetMigrationTest(unittest.TestCase):
    def test_v9_to_v10_preserves_task_share_and_notice_receipts(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "eski.db")
            with mock.patch.object(db, "SCHEMA_VERSION", 9):
                db.init(path)
                seed.seed_demo(path, folder)
            with closing(db.connect(path)) as con:
                task = con.execute("SELECT id, title, version FROM tasks WHERE no=141").fetchone()
                owner = con.execute("SELECT id FROM users WHERE username='yonetici'").fetchone()[0]
                field = con.execute("SELECT id FROM users WHERE username='saha1'").fetchone()[0]
                con.execute("""INSERT INTO share_links(id, task_id, token_hash, created_at, expires_at, views)
                    VALUES('bag', ?, 'ozet', '2020-01-01', '2020-02-01', 2)""", (task["id"],))
                con.execute("INSERT INTO notices VALUES('duyuru',?,'Başlık','Mesaj',1,1,'2020-01-01')", (owner,))
                con.execute("INSERT INTO recipients VALUES('duyuru',?,'teslim','açıldı','onaylandı')", (field,))
            with mock.patch.object(db, "SCHEMA_VERSION", 10):
                db.init(path)
                db.init(path)
            with closing(db.connect(path)) as con:
                self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 10)
                self.assertEqual(tuple(con.execute(
                    "SELECT id, title, version, location_id FROM tasks WHERE no=141").fetchone()), (*task, None))
                self.assertEqual(tuple(con.execute("SELECT task_id, token_hash, views FROM share_links").fetchone()),
                                 (task["id"], "ozet", 2))
                self.assertEqual(tuple(con.execute("SELECT id, sender, title, rating_id FROM notices").fetchone()),
                                 ("duyuru", owner, "Başlık", None))
                self.assertEqual(tuple(con.execute("SELECT * FROM recipients").fetchone()),
                                 ("duyuru", field, "teslim", "açıldı", "onaylandı"))
                for table in ("locations", "satisfaction"):
                    self.assertEqual(con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], 0)
                self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])
