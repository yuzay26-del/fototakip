"""Belgelerin doğrulanması, rapor yetkileri, zamanlama ve sürüm 11 göçü."""

import hashlib
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, datetime, time, timedelta
from pathlib import Path
from unittest import mock
from urllib.parse import urlsplit

from fototakip import api, db, reports
from fototakip.server import Config, make_server
import ornek_veri as seed
from test_api import Client, PNG_1PX


class BelgeRaporTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cfg = Config(host="127.0.0.1", port=0, data_dir=tmp.name, quiet=True, geocoder="off")
        with mock.patch.object(reports, "scheduled_reports", return_value=0):
            server = make_server(self.cfg)
        self.server = server
        self.addCleanup(server.server_close)
        seed.seed_demo(self.cfg.db_path, self.cfg.data_dir)
        self.state = {"status": "running", "url": "https://belge.example.test", "mode": "signature"}
        patcher = mock.patch.object(server.tunnel, "snapshot", return_value=self.state)
        patcher.start()
        self.addCleanup(patcher.stop)
        hits = mock.patch.object(api, "_TRACK_HITS", {})
        hits.start()
        self.addCleanup(hits.stop)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.base = f"http://127.0.0.1:{server.server_port}"
        self.guest = Client(self.base)
        self.owner = self.client("yonetici")
        self.tasks = {t["no"]: t for t in self.owner.boot()["tasks"]}

    def client(self, username):
        password = seed.STRONG_PASSWORD if username in ("yonetici2", "lider") else seed.DEMO_PASSWORD
        return Client(self.base).login(username, password)

    def task_path(self, no):
        return f"/api/tasks/{self.tasks[no]['id']}"

    def issue(self, client, *numbers):
        tasks = [self.tasks[no] for no in numbers]
        return client.call("POST", "/api/documents", {"kind": "delivery",
                           "items": [{"id": t["id"], "version": t["version"]} for t in tasks]})

    def verify(self, document, client=None):
        return (client or self.guest).call("POST", "/api/dogrula", {"ticket": urlsplit(document["url"]).fragment})

    def test_document_access_contents_and_changed_source(self):
        field, lead, manager = (self.client(role) for role in ("saha1", "lider", "yonetici2"))
        self.assertEqual(self.issue(self.guest, 141)[0], 401)
        self.assertEqual(self.issue(field, 141, 142)[0], 404)
        self.assertEqual(self.issue(lead, 142)[0], 404)
        self.assertEqual(self.issue(manager, 142)[0], 200)
        status, doc = self.issue(field, 141)
        self.assertEqual(status, 200)
        self.assertRegex(doc["number"], r"^BL-\d{4}-\d{6}$")
        self.assertEqual(urlsplit(doc["url"]).path, "/dogrula.html")
        status, public = self.verify(doc)
        self.assertEqual(status, 200)
        self.assertEqual(set(public), {"status", "number", "job_no", "title", "customer", "issued_at"})
        self.assertEqual((public["status"], public["job_no"]), ("Geçerli", "İE-0141"))
        ticket = urlsplit(doc["url"]).fragment
        number, token = ticket.split(".")
        invalid = f"{number}.{'A' * 22}"
        self.assertEqual(self.guest.call("POST", "/api/dogrula", {"ticket": invalid}),
                         self.guest.call("POST", "/api/dogrula", {"ticket": None}))
        with closing(db.connect(self.cfg.db_path)) as con:
            row = con.execute("SELECT * FROM documents WHERE number=?", (number,)).fetchone()
            key = con.execute("SELECT token_hash FROM document_keys WHERE document_no=?", (number,)).fetchone()[0]
            self.assertEqual(key, hashlib.sha256(token.encode()).hexdigest())
            self.assertRegex(row["content_hash"], r"^[0-9a-f]{64}$")
            self.assertNotIn(token, json.dumps([*row, *con.execute("SELECT * FROM audit").fetchone()]))
        self.assertEqual(self.owner.call("POST", self.task_path(141) + "/comments",
                                        {"text": "İç not"})[0], 200)
        self.assertEqual(self.verify(doc)[1]["status"], "Geçerli")
        self.assertEqual(self.owner.call("PATCH", self.task_path(141), {"title": "Güncel başlık"})[0], 200)
        self.assertEqual(self.issue(field, 141)[0], 409)
        status, changed = self.verify(doc)
        self.assertEqual((status, changed["status"], changed["title"]),
                         (200, "Belge sonradan değişti", public["title"]))
        self.assertEqual(self.owner.call("DELETE", self.task_path(141))[0], 200)
        self.assertEqual(self.verify(doc)[0], 404)

    def test_photo_signature_closure_and_tunnel_closed(self):
        status, original = self.issue(self.owner, 144)
        self.assertEqual(status, 200)
        self.assertEqual(self.owner.call("POST", self.task_path(144) + "/signature?signer=Deneme",
                                         raw=PNG_1PX, ctype="image/png")[0], 200)
        self.assertEqual(self.verify(original)[1]["status"], "Belge sonradan değişti")
        self.tasks = {t["no"]: t for t in self.owner.boot()["tasks"]}
        _, signed = self.issue(self.owner, 144)
        self.owner.call("POST", "/api/photos?type=issue&task_id=" + self.tasks[144]["id"],
                        raw=PNG_1PX, ctype="image/png")
        self.assertEqual(self.verify(signed)[1]["status"], "Belge sonradan değişti")
        self.tasks = {t["no"]: t for t in self.owner.boot()["tasks"]}
        _, photographed = self.issue(self.owner, 144)
        with closing(db.connect(self.cfg.db_path)) as con:
            con.execute("UPDATE activity SET text='Onayladı: Sonradan düzenlendi' WHERE task_id=? AND text='Onayladı'",
                        (self.tasks[144]["id"],))
        self.assertEqual(self.verify(photographed)[1]["status"], "Belge sonradan değişti")
        self.state["status"] = "stopped"
        status, doc = self.issue(self.owner, 144)
        self.assertEqual(status, 200)
        self.assertNotEqual(doc["number"], original["number"])
        self.assertIsNone(doc["url"])
        with closing(db.connect(self.cfg.db_path)) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM documents").fetchone()[0], 4)

    def test_public_allowlist_tracking_and_rate_limit(self):
        public = Client(f"http://127.0.0.1:{self.server.signature_port()}")
        for path in ("/dogrula.html", "/dogrula.js", "/vendor/qrcode.js"):
            self.assertEqual(public.call("GET", path)[0], 200)
        self.assertEqual(public.call("POST", "/api/documents", {})[0], 404)
        self.assertEqual(public.call("GET", "/api/reports/schedule")[0], 404)
        status, share = self.owner.call("POST", self.task_path(144) + "/share", {})
        self.assertEqual(status, 200)
        ticket = {"ticket": urlsplit(share["url"]).fragment}
        self.assertEqual(public.call("POST", "/api/takip/belge", ticket)[0], 410)
        self.assertEqual(self.owner.call("POST", self.task_path(144) + "/signature?signer=Deneme",
                                         raw=PNG_1PX, ctype="image/png")[0], 200)
        status, data = public.call("POST", "/api/takip/belge", ticket)
        self.assertEqual(status, 200, data)
        self.assertNotIn("Deneme", json.dumps(data))
        self.assertEqual(self.verify(data["document"], public)[1]["status"], "Geçerli")
        self.assertEqual(self.owner.call("DELETE", "/api/shares/" + share["id"])[0], 200)
        self.assertEqual(public.call("POST", "/api/takip/belge", ticket)[0], 410)
        with mock.patch.object(api, "time", wraps=api.time) as clock:
            clock.monotonic.return_value = 10**9  # gerçek saatle aynı dakikaya düşmesin
            for _ in range(30):
                self.assertEqual(public.call("POST", "/api/dogrula", {"ticket": "geçersiz"})[0], 404)
            self.assertEqual(self.verify(data["document"], public)[0], 429)
            clock.monotonic.return_value += 60
            self.assertEqual(self.verify(data["document"], public)[0], 200)

    def test_public_tracking_reuses_document_and_keeps_last_twenty_keys(self):
        status, share = self.owner.call("POST", self.task_path(144) + "/share", {})
        self.assertEqual(status, 200)
        ticket = {"ticket": urlsplit(share["url"]).fragment}
        self.assertEqual(self.owner.call("POST", self.task_path(144) + "/signature?signer=Deneme",
                                         raw=PNG_1PX, ctype="image/png")[0], 200)

        def export():
            status, data = self.guest.call("POST", "/api/takip/belge", ticket)
            self.assertEqual(status, 200, data)
            return data["document"]

        with closing(db.connect(self.cfg.db_path)) as con:
            audit_before = con.execute("SELECT id FROM audit ORDER BY id").fetchall()
            next_no = int(db.setting(con, "next_document_no", "1"))
            with mock.patch.object(api, "time", wraps=api.time) as clock:
                clock.monotonic.return_value = 10**9  # gerçek saatle aynı dakikaya düşmesin
                issued = [export() for _ in range(30)]
                clock.monotonic.return_value += 60
                issued.extend(export() for _ in range(20))

            number = issued[0]["number"]
            self.assertEqual({doc["number"] for doc in issued}, {number})
            self.assertEqual({doc["issued_at"] for doc in issued}, {issued[0]["issued_at"]})
            self.assertEqual(len({doc["url"] for doc in issued}), 50)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM documents").fetchone()[0], 1)
            self.assertEqual(db.setting(con, "next_document_no"), str(next_no + 1))
            self.assertEqual(con.execute("SELECT id FROM audit ORDER BY id").fetchall(), audit_before)
            stored = con.execute("SELECT token_hash FROM document_keys WHERE document_no=? ORDER BY id",
                                 (number,)).fetchall()
            expected = [hashlib.sha256(urlsplit(doc["url"]).fragment.split(".")[1].encode()).hexdigest()
                        for doc in issued[-20:]]
            self.assertEqual([row["token_hash"] for row in stored], expected)
            self.assertEqual(self.verify(issued[-21])[0], 404)
            self.assertEqual(self.verify(issued[-20])[1]["status"], "Geçerli")

            self.state["status"] = "stopped"
            offline = export()
            self.assertEqual(offline, dict(issued[-1], url=None))
            self.state["status"] = "running"
            self.assertEqual(self.owner.call("PATCH", self.task_path(144), {"title": "Güncel başlık"})[0], 200)
            changed = export()
            self.assertNotEqual(changed["number"], number)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM documents").fetchone()[0], 2)
            self.assertEqual(db.setting(con, "next_document_no"), str(next_no + 2))
            self.assertEqual(con.execute("SELECT id FROM audit ORDER BY id").fetchall(), audit_before)
            self.assertEqual(self.verify(issued[-1])[1]["status"], "Belge sonradan değişti")
            self.assertEqual(self.verify(changed)[1]["status"], "Geçerli")

            self.tasks = {t["no"]: t for t in self.owner.boot()["tasks"]}
            self.assertEqual(self.issue(self.owner, 144)[0], 200)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM audit WHERE action='document_issued' "
                                         "AND actor_id IS NOT NULL").fetchone()[0], 1)

    def test_six_reports_visibility_and_customer_preview(self):
        field, lead, manager = (self.client(role) for role in ("saha1", "lider", "yonetici2"))
        day = date.today().isoformat()
        pid = self.tasks[141]["project_id"]
        allowed = {who: {t["no_label"] for t in client.boot()["tasks"]}
                   for who, client in (("field", field), ("lead", lead), ("manager", manager))}
        with closing(db.connect(self.cfg.db_path)) as con:
            con.execute("UPDATE tasks SET warranty=?, created_at=? WHERE no IN (141,142)", (day, db.now()))
            con.execute("UPDATE tasks SET hold_reason='Malzeme bekleniyor' WHERE no=141")
        visible_ids = {}
        for kind in ("daily", "weekly", "monthly", "late", "customer", "warranty"):
            for who, client in (("field", field), ("lead", lead), ("manager", manager)):
                status, result = client.call("POST", "/api/reports", {"kind": kind, "date": day, "project_id": pid})
                self.assertEqual(status, 200, result)
                actual = {row[0] for row in result["report"]["rows"]}
                self.assertTrue(actual, (kind, who))
                self.assertLessEqual(actual, allowed[who])
                self.assertEqual(self.verify(result["document"])[1]["status"], "Geçerli")
                if kind == "customer":
                    visible_ids[who] = actual
                    waiting = next(row for row in result["report"]["rows"] if row[0] == "İE-0141")
                    self.assertEqual(waiting[result["report"]["columns"].index("Durum")], "Beklemede")
        self.assertNotIn("İE-0142", visible_ids["field"])
        self.assertIn("İE-0142", visible_ids["manager"])
        self.assertEqual(field.call("POST", "/api/reports", {"kind": "customer", "project_id": "yok"})[0], 404)
        self.assertEqual(self.guest.call("POST", "/api/reports", {"kind": "daily"})[0], 401)
        visible = [t for t in field.boot()["tasks"] if t["project_id"] == pid]
        items = [{"id": t["id"], "version": t["version"]} for t in visible]
        self.assertEqual(field.call("POST", "/api/documents",
            {"kind": "customer_preview", "project_id": pid, "items": items})[0], 200)

    def test_schedule_due_deduplication_private_delivery_and_exports(self):
        manager, lead, field = (self.client(role) for role in ("yonetici2", "lider", "saha1"))
        path = "/api/reports/schedule"
        now = datetime.combine(date.today(), time(19)).astimezone()
        schedule = {"frequency": "weekly", "send_at": "18:00", "weekday": now.weekday()}
        for client, expected in ((self.guest, 401), (lead, 403), (field, 403)):
            self.assertEqual(client.call("GET", path)[0], expected)
            self.assertEqual(client.call("PATCH", path, schedule)[0], expected)
        self.assertEqual(manager.call("PATCH", path, dict(schedule, send_at="25:00"))[0], 400)
        self.assertEqual(manager.call("PATCH", path, schedule), (200, schedule))
        self.assertEqual(self.owner.call("GET", path)[1]["frequency"], "off")
        with closing(db.connect(self.cfg.db_path)) as con:
            self.assertEqual(reports.scheduled_reports(con, now - timedelta(hours=2)), 0)
            self.assertEqual(reports.scheduled_reports(con, now - timedelta(days=1)), 0)
        def send():
            with closing(db.connect(self.cfg.db_path)) as con:
                return reports.scheduled_reports(con, now)
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(lambda _: send(), range(2))), [0, 1])
        self.assertEqual(manager.call("PATCH", path, dict(schedule, frequency="daily"))[0], 200)
        with closing(db.connect(self.cfg.db_path)) as con:
            self.assertEqual(reports.scheduled_reports(con, now), 0)
            nid = con.execute("SELECT notice_id FROM report_runs").fetchone()[0]
            # HTTP akışında duyuru zamanı da gelmiş olsun.
            con.execute("UPDATE notices SET due=1 WHERE id=?", (nid,))
        recipient = manager.call("GET", "/api/notices")[1]
        notice, = [n for n in recipient["inbox"] if n.get("report_id") == nid]
        self.assertEqual(notice["name"], "Sistem")
        self.assertIn("Ertesi güne planlanan", notice["message"])
        self.assertNotIn(nid, {n["id"] for n in recipient["sent"]})
        self.assertEqual(manager.call("POST", "/api/notices/action", {"id": nid, "action": "open"})[0], 200)
        open_path = "/api/reports/automatic/" + nid
        self.assertEqual(self.owner.call("POST", open_path)[0], 404)
        self.assertEqual(field.call("POST", open_path)[0], 403)
        self.assertEqual(self.guest.call("POST", open_path)[0], 401)
        status, result = manager.call("POST", open_path)
        self.assertEqual(status, 200, result)
        report, doc = result["report"], result["document"]
        self.assertEqual(report["start"], (now.date() - timedelta(days=6)).isoformat())
        self.assertEqual(report["end"], now.date().isoformat())
        self.assertTrue(report["groups"])
        for group in report["groups"]:  # tek işli ekipte de sayı olmalı (bool değil)
            for key in ("active", "tomorrow", "completed"):
                self.assertIs(type(group.get(key, 0)), int, group)
        self.assertTrue(all(item["count"] > 0 for item in report["summary"]), report["summary"])
        self.assertEqual(self.verify(doc)[1]["status"], "Geçerli")
        again = manager.call("POST", open_path)[1]["document"]
        self.assertEqual(again["number"], doc["number"])
        self.assertNotEqual(again["url"], doc["url"])
        self.assertEqual(self.verify(doc)[1]["status"], "Geçerli")
        self.assertEqual(self.owner.call("DELETE", self.task_path(141))[0], 200)
        self.assertEqual(manager.call("POST", open_path)[0], 404)


class BelgeRaporMigrationTest(unittest.TestCase):
    def test_v10_preserves_existing_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "eski.db")
            with mock.patch.object(db, "SCHEMA_VERSION", 10):
                db.init(path)
                seed.seed_demo(path, folder)
            with closing(db.connect(path)) as con:
                tid = con.execute("SELECT id FROM tasks WHERE no=141").fetchone()[0]
                uid = con.execute("SELECT id FROM users WHERE username='yonetici'").fetchone()[0]
                con.execute("""INSERT INTO share_links(id,task_id,token_hash,created_at,expires_at)
                    VALUES('bag',?,'ozet','2026-01-01','2026-02-01')""", (tid,))
                con.execute("INSERT INTO satisfaction VALUES('bag',4,5,4,5,'Teşekkürler','2026-01-01')")
                con.execute("""INSERT INTO notices(id,title,message,due,require_ack,created_at,rating_id)
                    VALUES('duyuru','Başlık','Mesaj',1,0,'2026-01-01','bag')""")
                con.execute("INSERT INTO recipients(notice_id,user_id,opened) VALUES('duyuru',?,'2026-01-01')", (uid,))
                preserved = {table: con.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall()
                             for table in ("users", "tasks", "photos", "share_links", "satisfaction", "notices", "recipients")}
            db.init(path)
            db.init(path)
            with closing(db.connect(path)) as con:
                self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], db.SCHEMA_VERSION)
                for table, rows in preserved.items():
                    columns = ",".join(rows[0].keys()) if rows else "*"
                    self.assertEqual(con.execute(f"SELECT {columns} FROM {table} ORDER BY rowid").fetchall(), rows)
                for table in ("documents", "document_keys", "report_schedules", "report_runs"):
                    self.assertEqual(con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], 0)
                self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])
