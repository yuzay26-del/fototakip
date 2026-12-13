"""Müşteri lokasyonu hiyerarşisi ve işlerle ilişkisi."""

import tempfile
import threading
import unittest
from contextlib import closing
from datetime import date
from unittest import mock
from urllib.parse import quote, urlsplit

from fototakip import api, db
from fototakip.server import Config, make_server
import ornek_veri as seed
from test_api import Client, PNG_1PX


class LokasyonlarTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cfg = Config(host="127.0.0.1", port=0, data_dir=tmp.name, quiet=True, geocoder="off")
        server = make_server(self.cfg)
        self.addCleanup(server.server_close)
        seed.seed_demo(self.cfg.db_path, self.cfg.data_dir)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.base = f"http://127.0.0.1:{server.server_address[1]}"
        self.owner = Client(self.base).login("yonetici")
        jobs = {t["no"]: t for t in self.owner.boot()["tasks"]}
        self.project = jobs[141]["project_id"]
        self.assignee = jobs[141]["assignee_id"]
        self.p = f"/api/projects/{self.project}/locations"
        self.other = f"/api/projects/{jobs[144]['project_id']}/locations"

    def add(self, name, kind="şube", path=None, **extra):
        status, data = self.owner.call("POST", path or self.p, {"kind": kind, "name": name, **extra})
        self.assertEqual(status, 200, data)
        return data["id"]

    def test_create_update_hierarchy_delete_and_audit(self):
        parent = self.add("Merkez")
        child = self.add("Arka bina", "bina", parent_id=parent, lat=0, lng=0, address="Örnek adres")
        leaf = self.add("Bölüm", "bölüm", parent_id=child)
        foreign = self.add("Başka müşteri", path=self.other)
        for wrong in (parent, child, leaf, foreign):
            self.assertEqual(self.owner.call("PATCH", f"{self.p}/{parent}", {"parent_id": wrong})[0], 400)
        for body in ({"lat": 3}, {"lat": 95, "lng": 1}, {"lat": True, "lng": 1}, {"kind": "kat"},
                     {"notes": "x" * 1001}, {"name": []}, {"parent_id": []}):
            self.assertEqual(self.owner.call("PATCH", f"{self.p}/{child}", body)[0], 400)
        self.assertEqual(self.owner.call("PATCH", f"{self.p}/{child}", {"name": "Kuzey bina", "notes": "Yan kapı"})[0], 200)
        rows = {r["id"]: r for r in self.owner.call("GET", self.p)[1]["locations"]}
        self.assertEqual(set(rows), {parent, child, leaf})
        self.assertEqual((rows[child]["name"], rows[child]["parent_id"], rows[child]["lat"], rows[child]["lng"]),
                         ("Kuzey bina", parent, 0, 0))
        self.assertEqual(self.owner.call("DELETE", f"{self.p}/{parent}")[0], 409)
        for lid in (leaf, child, parent):
            self.assertEqual(self.owner.call("DELETE", f"{self.p}/{lid}")[0], 200)
        self.assertEqual(self.owner.call("GET", self.p)[1]["locations"], [])
        audit = self.owner.call("GET", "/api/audit?group=customers")[1]["items"]
        self.assertEqual({r["action"] for r in audit}, {"location_created", "location_updated", "location_deleted"})
        self.assertEqual(sum(r["action"] == "location_updated" for r in audit), 1)

    def test_task_validation_search_projection_and_public_name(self):
        loc = self.add("Kuzey depo", address="Özel adres", notes="Özel not", lat=13.123, lng=23.321)
        no_coords = self.add("Güney depo")
        foreign = self.add("Dış lokasyon", path=self.other)
        create = {"project_id": self.project, "title": "Kontrol", "assignee_id": self.assignee}
        for wrong in (foreign, "yok", True, []):
            self.assertEqual(self.owner.call("POST", "/api/tasks", dict(create, location_id=wrong))[0], 400)
        status, data = self.owner.call("POST", "/api/tasks", dict(create, location_id=loc))
        self.assertEqual(status, 200, data)
        tid = data["id"]
        path = "/api/tasks/" + tid
        job = lambda: next(t for t in self.owner.boot()["tasks"] if t["id"] == tid)
        t = job()
        self.assertEqual((t["location_name"], t["location_lat"], t["location_lng"]), ("Kuzey depo", 13.123, 23.321))
        self.assertIn(tid, self.owner.call("GET", "/api/search?q=" + quote("KUZEY DEPO"))[1]["ids"])
        saha2 = Client(self.base).login("saha2")
        self.assertNotIn(tid, saha2.call("GET", "/api/search?q=" + quote("Kuzey depo"))[1]["ids"])
        self.assertEqual(saha2.call("PATCH", path, {"location_id": loc})[0], 404)
        self.assertEqual(self.owner.call("PATCH", path, {"location_id": foreign})[0], 400)
        self.assertEqual(job()["location_id"], loc)
        with mock.patch.object(api, "share_address", return_value="https://takip.example.test"), mock.patch.object(api, "_TRACK_HITS", {}):
            share = self.owner.call("POST", path + "/share", {})[1]
            body = Client(self.base).call("POST", "/api/takip", {"ticket": urlsplit(share["url"]).fragment})[1]
        self.assertEqual(body["location_name"], "Kuzey depo")
        for secret in ("Özel adres", "Özel not", "13.123", "23.321", loc):
            self.assertNotIn(secret, str(body))
        saha1 = Client(self.base).login("saha1")
        self.assertEqual(saha1.call("PATCH", path, {"location_id": no_coords})[0], 200)
        self.assertIsNone(job()["location_lat"])
        self.assertIn(tid, self.owner.call("GET", "/api/search?q=" + quote("GÜNEY DEPO"))[1]["ids"])
        self.assertEqual(self.owner.call("DELETE", f"{self.p}/{no_coords}")[0], 409)
        self.assertEqual(self.owner.call("DELETE", path)[0], 200)
        self.assertEqual(self.owner.call("DELETE", f"{self.p}/{no_coords}")[0], 409)
        self.assertEqual(self.owner.call("DELETE", "/api/trash/" + tid)[0], 200)
        self.assertEqual(self.owner.call("DELETE", f"{self.p}/{no_coords}")[0], 200)

    def test_photo_and_scheduled_creation_can_use_location(self):
        lid = self.add("Giriş", lat=1, lng=2)
        status, result = self.owner.call("POST", f"/api/photos?type=before&new_task=1&project_id={self.project}&location_id={lid}",
                                         raw=PNG_1PX, ctype="image/png")
        self.assertEqual(status, 200, result)
        boot = self.owner.boot()
        tid = result["task_id"]
        photo = boot["photos"][result["photo_id"]]
        self.assertEqual((photo["lat"], photo["lng"]), (1, 2))
        self.assertEqual(next(t for t in boot["tasks"] if t["id"] == tid)["location_id"], lid)
        today = date.today().isoformat()
        with closing(db.connect(self.cfg.db_path)) as con:
            con.execute("UPDATE tasks SET planner=?,repeat_days=7,repeat_on=? WHERE id=?", (boot["me"]["id"], today, tid))
            self.assertTrue(api.scheduled_jobs(con, today))
            self.assertEqual(con.execute("SELECT COUNT(*) FROM tasks WHERE location_id=?", (lid,)).fetchone()[0], 2)

    def test_customer_delete_cascades_unused_location_tree(self):
        status, project = self.owner.call("POST", "/api/projects", {"name": "Kullanılmayan müşteri"})
        self.assertEqual(status, 200)
        path = f"/api/projects/{project['id']}"
        lid = self.add("Şube", path=path + "/locations")
        self.add("Blok", "blok", path=path + "/locations", parent_id=lid)
        self.assertEqual(self.owner.call("DELETE", path)[0], 200)
        self.assertEqual(self.owner.call("GET", path + "/locations")[0], 404)
        with closing(db.connect(self.cfg.db_path)) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM locations WHERE project_id=?", (project["id"],)).fetchone()[0], 0)
