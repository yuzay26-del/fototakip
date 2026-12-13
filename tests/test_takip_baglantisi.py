"""Müşteri takip bağlantılarının yetki, süre ve veri kapsamı testleri."""

import hashlib
import json
import os
import struct
import tempfile
import threading
import unittest
import zlib
from contextlib import closing
from datetime import datetime, timedelta
from unittest import mock
from urllib.parse import urlsplit

from fototakip import api, audit, db, images
from fototakip.server import Config, make_server
import ornek_veri as seed
from test_api import Client, JPEG_GPS, PNG_1PX


class TakipBaglantisiTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cfg = Config(host="127.0.0.1", port=0, data_dir=tmp.name, quiet=True, geocoder="off")
        self.state = {"status": "running", "url": "https://takip.example.test", "mode": "signature"}
        self.server, self.guest = self.start_server(seed_data=True)
        self.owner = Client(self.guest.base).login("yonetici")
        self.boot = self.owner.boot()
        self.tasks = {t["no"]: t for t in self.boot["tasks"]}
        hits = mock.patch.object(api, "_TRACK_HITS", {})
        hits.start()
        self.addCleanup(hits.stop)

    def start_server(self, seed_data=False):
        server = make_server(self.cfg)
        self.addCleanup(server.server_close)
        if seed_data:
            seed.seed_demo(self.cfg.db_path, self.cfg.data_dir)
        patcher = mock.patch.object(server.tunnel, "snapshot", return_value=self.state)
        patcher.start()
        self.addCleanup(patcher.stop)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        return server, Client(f"http://127.0.0.1:{server.server_address[1]}")

    def path(self, no=141):
        return "/api/tasks/" + self.tasks[no]["id"]

    def create(self, no=141, **opts):
        status, body = self.owner.call("POST", self.path(no) + "/share", opts)
        self.assertEqual(status, 200, body)
        self.assertEqual(set(body), {"id", "url", "expires_at"})
        return body, urlsplit(body["url"]).fragment

    def track(self, ticket, guest=None):
        return (guest or self.guest).call("POST", "/api/takip", {"ticket": ticket})

    def upload(self, no, photo, ctype="image/jpeg"):
        status, body = self.owner.call("POST", "/api/photos?type=before&task_id=" + self.tasks[no]["id"],
                                       raw=photo, ctype=ctype)
        self.assertEqual(status, 200, body)
        return body["photo_id"]

    def test_creation_permissions_and_options(self):
        field = Client(self.guest.base).login("saha1")
        own, other = self.path(), self.path(142)
        self.assertEqual(self.guest.call("POST", own + "/share", {})[0], 401)
        self.assertEqual(self.guest.call("GET", own + "/shares")[0], 401)
        self.assertEqual(field.call("POST", own + "/share", {})[0], 200)
        for path in (other, "/api/tasks/yok"):
            self.assertEqual(field.call("POST", path + "/share", {})[0], 404)
            self.assertEqual(field.call("GET", path + "/shares")[0], 404)
            self.assertEqual(field.call("PATCH", path, {"public_note": "Açıklama"})[0], 404)
        for invalid in ({"days": True}, {"days": 0}, {"days": 8}, {"show_photos": 1}):
            self.assertEqual(field.call("POST", own + "/share", invalid)[0], 400)
        self.state["status"] = "stopped"
        self.assertEqual(field.call("POST", own + "/share", {})[0], 409)

    def test_public_allowlist_note_views_and_digest(self):
        t = self.tasks[141]
        p = next(p for p in self.boot["projects"] if p["id"] == t["project_id"])
        self.owner.call("PATCH", "/api/projects/" + p["id"],
                        {"notes": "Gizli müşteri notu", "lat": 49.521, "lng": 19.731})
        self.owner.call("POST", self.path() + "/comments", {"text": "Gizli iş yorumu"})
        self.assertEqual(self.owner.call("PATCH", self.path(), {"public_note": "x" * 1001})[0], 400)
        self.assertEqual(self.owner.call("PATCH", self.path(), {"public_note": []})[0], 400)
        self.assertEqual(self.owner.call("PATCH", self.path(), {"public_note": "Randevu kesinleşti."})[0], 200)
        item = next(t for t in self.owner.boot()["tasks"] if t["no"] == 141)
        self.assertIn("Müşteri açıklamasını değiştirdi", [a["text"] for a in item["activity"]])
        before = datetime.fromisoformat(db.now())
        share, ticket = self.create()
        self.assertEqual(urlsplit(share["url"]).path, "/takip.html")
        for _ in range(2):
            status, body = self.track(ticket)
            self.assertEqual(status, 200)
            self.assertEqual(body, {"no": t["no_label"], "title": t["title"], "client": p["client"],
                                    "site": p["name"], "status": "Devam ediyor", "due": t["due"],
                                    "public_note": "Randevu kesinleşti.", "photos": [], "delivery_url": None})
            for value in ("Saha Bir", "notes", "49.521", "19.731", "Gizli müşteri notu", "Gizli iş yorumu"):
                self.assertNotIn(value, json.dumps(body, ensure_ascii=False))
        token = ticket.split(".")[1]
        with closing(db.connect(self.cfg.db_path)) as con:
            row = con.execute("SELECT * FROM share_links WHERE id=?", (share["id"],)).fetchone()
            self.assertNotIn(token, tuple(row))
            self.assertEqual(row["token_hash"], hashlib.sha256(token.encode()).hexdigest())
        status, data = self.owner.call("GET", self.path() + "/shares")
        self.assertEqual(status, 200)
        self.assertEqual(set(data["shares"][0]), {"id", "created_by", "created_at", "expires_at", "revoked_at",
                                                "show_photos", "last_seen_at", "views", "active"})
        self.assertNotIn(token, json.dumps(data))
        link = data["shares"][0]
        self.assertEqual(link["created_by"], self.boot["me"]["name"])
        self.assertEqual(link["views"], 2)
        self.assertTrue(link["active"])
        self.assertGreaterEqual(datetime.fromisoformat(link["last_seen_at"]), before)
        self.assertEqual(datetime.fromisoformat(link["expires_at"]) - datetime.fromisoformat(link["created_at"]),
                         timedelta(days=7))

    def test_unavailable_responses_restore_and_cascade(self):
        revoked, revoked_ticket = self.create()
        expired, expired_ticket = self.create(days=1)
        trashed, trashed_ticket = self.create(142, days=30)
        wrong = revoked_ticket[:-1] + ("A" if revoked_ticket[-1] != "A" else "B")
        gone = self.track(None)
        self.assertEqual(gone[0], 410)
        self.assertEqual(self.track(wrong), gone)
        self.assertEqual(self.track("a" * 32 + "." + "a" * 32), gone)
        path = "/api/shares/" + revoked["id"]
        self.assertEqual(self.owner.call("DELETE", path)[0], 200)
        self.assertEqual(self.track(revoked_ticket), gone)
        with closing(db.connect(self.cfg.db_path)) as con:
            con.execute("UPDATE share_links SET expires_at=? WHERE id=?", (db.now(), expired["id"]))
        self.assertEqual(self.track(expired_ticket), gone)
        self.assertEqual(self.owner.call("DELETE", self.path(142))[0], 200)
        self.assertEqual(self.track(trashed_ticket), gone)
        task_trash = "/api/trash/" + self.tasks[142]["id"]
        self.assertEqual(self.owner.call("POST", task_trash + "/restore")[0], 200)
        self.assertEqual(self.track(trashed_ticket)[0], 200)
        self.assertEqual(self.owner.call("DELETE", self.path(142))[0], 200)
        self.assertEqual(self.owner.call("DELETE", task_trash)[0], 200)
        self.assertEqual(self.track(trashed_ticket), gone)
        with closing(db.connect(self.cfg.db_path)) as con:
            self.assertIsNone(con.execute("SELECT id FROM share_links WHERE id=?", (trashed["id"],)).fetchone())

    def test_photo_scope_expiry_and_exif_without_pillow(self):
        self.assertIn("lat", images.read_exif(JPEG_GPS))
        with mock.patch.object(images, "HAVE_PIL", False):
            pid = self.upload(141, JPEG_GPS)
            other = self.upload(142, PNG_1PX, "image/png")
        self.assertEqual(self.owner.call("GET", "/files/" + pid)[1], JPEG_GPS)
        share, ticket = self.create(show_photos=True)
        _, disabled = self.create()
        self.assertEqual(self.track(disabled)[1]["photos"], [])
        status, body = self.track(ticket)
        self.assertEqual(status, 200)
        url, = body["photos"]
        self.assertNotIn(ticket, url)
        status, photo = self.guest.call("GET", url)
        self.assertEqual(status, 200)
        self.assertEqual(images.sniff(photo), "jpeg")
        self.assertEqual(images.read_exif(photo), {})
        self.assertNotIn(b"Exif\0\0", photo)
        self.assertEqual(self.guest.call("GET", url.replace(pid, other))[0], 404)
        self.assertEqual(self.guest.call("GET", url.split("?")[0])[0], 404)
        with mock.patch.object(api, "_TRACK_PHOTO_SECONDS", -1):
            old_url, = self.track(ticket)[1]["photos"]
        self.assertEqual(self.guest.call("GET", old_url)[0], 404)
        with closing(db.connect(self.cfg.db_path)) as con:
            con.execute("UPDATE share_links SET show_photos=0 WHERE id=?", (share["id"],))
        self.assertEqual(self.guest.call("GET", url)[0], 404)
        with closing(db.connect(self.cfg.db_path)) as con:
            con.execute("UPDATE share_links SET show_photos=1 WHERE id=?", (share["id"],))
        self.assertEqual(self.owner.call("DELETE", "/api/shares/" + share["id"])[0], 200)
        self.assertEqual(self.guest.call("GET", url)[0], 404)

    def test_delivery_only_when_done_and_signed(self):
        _, open_ticket = self.create()
        _, done_ticket = self.create(144)
        self.assertIsNone(self.track(open_ticket)[1]["delivery_url"])
        self.assertIsNone(self.track(done_ticket)[1]["delivery_url"])
        for no in (141, 144):
            self.assertEqual(self.owner.call("POST", self.path(no) + "/signature?signer=Deneme",
                                             raw=PNG_1PX, ctype="image/png")[0], 200)
        self.assertIsNone(self.track(open_ticket)[1]["delivery_url"])
        body = self.track(done_ticket)[1]
        self.assertEqual(body["delivery_url"], "#teslim-belgesi")
        self.assertNotIn("Deneme", json.dumps(body))

    def test_signature_tunnel_and_restart_persistence(self):
        self.upload(141, JPEG_GPS)
        share, ticket = self.create(show_photos=True)
        port = self.server.signature_port()
        public = Client(f"http://127.0.0.1:{port}")
        for path in ("/takip.html", "/takip.js", "/imza.html"):
            self.assertEqual(public.call("GET", path)[0], 200)
        for path in ("/", "/api/bootstrap", "/app.js", self.path() + "/shares"):
            self.assertEqual(public.call("GET", path)[0], 404)
        self.assertEqual(public.call("POST", "/api/login", {})[0], 404)
        self.assertEqual(public.call("POST", self.path() + "/share", {})[0], 404)
        status, body = self.track(ticket, public)
        self.assertEqual(status, 200)
        self.assertEqual(public.call("GET", body["photos"][0])[0], 200)
        self.server.shutdown()
        _, restarted = self.start_server()
        self.assertEqual(self.track(ticket, restarted)[0], 200)
        owner = Client(restarted.base).login("yonetici")
        link, = owner.call("GET", self.path() + "/shares")[1]["shares"]
        self.assertEqual((link["id"], link["views"]), (share["id"], 2))

    def test_public_rate_limit(self):
        with mock.patch.object(api, "time", wraps=api.time) as clock:
            clock.monotonic.return_value = 10**9  # gerçek saatle aynı dakikaya düşmesin
            for _ in range(30):
                self.assertEqual(self.track("bozuk")[0], 410)
            self.assertEqual(self.track("bozuk")[0], 429)
            for _ in range(120):
                self.assertEqual(self.guest.call("GET", "/api/takip/foto/yok")[0], 404)
            self.assertEqual(self.guest.call("GET", "/api/takip/foto/yok")[0], 429)
            clock.monotonic.return_value += 60
            self.assertEqual(self.track("bozuk")[0], 410)

    def test_audit_records_without_token_and_revoke_is_idempotent(self):
        share, ticket = self.create(days=30)
        path = "/api/shares/" + share["id"]
        for _ in range(2):
            self.assertEqual(self.owner.call("DELETE", path)[0], 200)
        status, body = self.owner.call("GET", "/api/audit?group=tasks")
        self.assertEqual(status, 200)
        self.assertEqual([x["action"] for x in body["items"]], ["share_revoked", "share_created"])
        self.assertNotIn(ticket.split(".")[1], json.dumps(body))


class TakipMigrationTest(unittest.TestCase):
    def test_v8_to_v9_preserves_tasks_and_audit(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "eski.db")
            with mock.patch.object(db, "SCHEMA_VERSION", 8):
                db.init(path)
                seed.seed_demo(path, folder)
            with closing(db.connect(path)) as con:
                task = tuple(con.execute("SELECT id, title, version FROM tasks WHERE no=141").fetchone())
                audit.record(con, None, "tunnel_started")
            with mock.patch.object(db, "SCHEMA_VERSION", 9):
                db.init(path)
            with closing(db.connect(path)) as con:
                self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 9)
                self.assertEqual(tuple(con.execute("SELECT id, title, version, public_note FROM tasks WHERE no=141").fetchone()),
                                 (*task, ""))
                self.assertEqual(con.execute("SELECT action FROM audit").fetchone()[0], "tunnel_started")
                self.assertEqual(con.execute("SELECT COUNT(*) FROM share_links").fetchone()[0], 0)
                self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_png_metadata_and_trailing_bytes_removed(self):
        payload = b"GPS=49.521,19.731"
        chunk = b"eXIf" + payload
        meta = struct.pack(">I", len(payload)) + chunk + struct.pack(">I", zlib.crc32(chunk))
        with_metadata = PNG_1PX[:33] + meta + PNG_1PX[33:] + payload
        self.assertEqual(images.public_photo(with_metadata, "image/png"), PNG_1PX)
