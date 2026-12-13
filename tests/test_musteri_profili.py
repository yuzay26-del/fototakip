"""Müşteri profilinin kapsamı, görünürlük kuralları ve sıralama sınırları."""

import os
import sys
import tempfile
import threading
import unittest
from contextlib import closing
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fototakip import api, db  # noqa: E402
from fototakip.server import Config, make_server  # noqa: E402
import ornek_veri as seed  # noqa: E402
from test_api import Client, PNG_1PX  # noqa: E402


class MusteriProfiliTest(unittest.TestCase):
    def setUp(self):
        api._FAILS.clear()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cfg = Config(host="127.0.0.1", port=0, data_dir=tmp.name, quiet=True, geocoder="off")
        server = make_server(self.cfg)
        self.addCleanup(server.server_close)
        seed.seed_demo(self.cfg.db_path, self.cfg.data_dir)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.base = f"http://127.0.0.1:{server.server_address[1]}"
        self.owner = self.client("yonetici")
        self.boot = self.owner.boot()
        self.tasks = {t["no"]: t for t in self.boot["tasks"]}
        self.pid = self.tasks[141]["project_id"]

    def client(self, username):
        return Client(self.base).login(username)

    def profile(self, client, pid=None):
        status, body = client.call("GET", f"/api/projects/{pid or self.pid}/profile")
        self.assertEqual(status, 200, body)
        return body

    def test_owner_sees_all_project_tasks_and_photos(self):
        self.assertEqual(self.owner.call("PATCH", f"/api/projects/{self.pid}", {"notes": "Servis notu"})[0], 200)
        other = self.tasks[144]
        profile = self.profile(self.owner, other["project_id"])
        self.assertEqual(profile["stats"], {"open": 2, "late": 0, "done": 1, "total": 3})
        self.assertEqual({t["no"] for t in profile["tasks"]}, {143, 144, 149})
        self.assertEqual(profile["documents"], [])
        profile = self.profile(self.owner)
        self.assertEqual(profile["project"]["notes"], "Servis notu")
        expected = [t for t in self.tasks.values() if t["project_id"] == self.pid]
        expected.sort(key=lambda t: (t["created_at"], t["no"]), reverse=True)
        self.assertEqual([t["id"] for t in profile["tasks"]], [t["id"] for t in expected])
        self.assertEqual(profile["stats"], {"open": 4, "late": 1, "done": 0, "total": 4})
        self.assertEqual({p["id"] for p in profile["photos"]}, {p["pid"] for t in expected for p in t["photos"]})
        for photo in profile["photos"]:
            self.assertEqual(photo["thumb"], f"/files/{photo['id']}?s=t")
            self.assertEqual(photo["url"], f"/files/{photo['id']}")

    def test_field_sees_only_assigned_tasks_and_photos(self):
        profile = self.profile(self.client("saha1"))
        expected = [self.tasks[n] for n in (141, 147)]
        self.assertEqual({t["id"] for t in profile["tasks"]}, {t["id"] for t in expected})
        self.assertEqual(profile["stats"], {"open": 2, "late": 1, "done": 0, "total": 2})
        self.assertEqual({(p["task_id"], p["id"]) for p in profile["photos"]},
                         {(t["id"], p["pid"]) for t in expected for p in t["photos"]})

    def test_invisible_and_missing_projects_return_same_404(self):
        field = self.client("saha2")
        hidden = self.tasks[148]["project_id"]
        missing_result = field.call("GET", "/api/projects/yok/profile")
        self.assertEqual(missing_result[0], 404)
        self.assertEqual(field.call("GET", f"/api/projects/{hidden}/profile"), missing_result)

    def test_trashed_task_and_its_photo_are_hidden(self):
        t = self.tasks[141]
        self.assertEqual(self.owner.call("DELETE", f"/api/tasks/{t['id']}")[0], 200)
        for client, count in ((self.owner, 3), (self.client("saha1"), 1)):
            profile = self.profile(client)
            self.assertEqual(profile["stats"], {"open": count, "late": 0, "done": 0, "total": count})
            self.assertNotIn(t["id"], {task["id"] for task in profile["tasks"]})
            self.assertNotIn(t["photos"][0]["pid"], {p["id"] for p in profile["photos"]})

    def test_warranty_expiry_is_inclusive_and_visibility_applies(self):
        today = date.today()
        dates = {141: today.isoformat(), 147: (today - timedelta(days=1)).isoformat(),
                 142: (today + timedelta(days=1)).isoformat()}
        for no, expiry in dates.items():
            tid = self.tasks[no]["id"]
            self.assertEqual(self.owner.call("PATCH", f"/api/tasks/{tid}", {"warranty": expiry})[0], 200)
        warranties = self.profile(self.owner)["warranties"]
        self.assertEqual({w["number"]: w["active"] for w in warranties}, {141: True, 142: True, 147: False})
        self.assertEqual({w["number"]: w["warranty"] for w in warranties}, dates)
        self.assertEqual({w["number"] for w in self.profile(self.client("saha1"))["warranties"]}, {141, 147})

    def test_only_visible_signed_closures_are_listed(self):
        for no in (141, 142):
            tid = self.tasks[no]["id"]
            self.assertEqual(self.owner.call("POST", f"/api/tasks/{tid}/signature?signer=Deneme",
                                             raw=PNG_1PX, ctype="image/png")[0], 200)
        tid = self.tasks[142]["id"]
        self.assertEqual(self.owner.call("POST", f"/api/tasks/{tid}/review",
                                         {"decision": "approve", "reason": "Teslim edildi"})[0], 200)
        unsigned = self.tasks[150]["id"]
        self.assertEqual(self.owner.call("PATCH", f"/api/tasks/{unsigned}",
                                         {"status": "done", "reason": "Teslim edildi"})[0], 200)
        with closing(db.connect(self.cfg.db_path)) as con:
            closed = con.execute("SELECT created_at FROM activity WHERE task_id = ? ORDER BY id DESC", (tid,)).fetchone()[0]
            con.execute("UPDATE tasks SET updated_at = ? WHERE id = ?", ("2099-01-01T10:00:00+00:00", tid))
        expected = [{"task_id": tid, "number": 142, "title": self.tasks[142]["title"], "closed_at": closed, "signed": True}]
        self.assertEqual(self.profile(self.owner)["documents"], expected)
        self.assertEqual(self.profile(self.client("saha1"))["documents"], [])
        self.assertEqual(self.profile(self.client("saha2"))["documents"], expected)

        direct = self.tasks[141]["id"]
        self.assertEqual(self.owner.call("PATCH", f"/api/tasks/{direct}",
                                         {"status": "done", "reason": "Teslim edildi"})[0], 200)
        with closing(db.connect(self.cfg.db_path)) as con:
            closed = con.execute("SELECT created_at FROM activity WHERE task_id = ? ORDER BY id DESC",
                                 (direct,)).fetchone()[0]
        self.assertEqual(self.profile(self.client("saha1"))["documents"],
                         [{"task_id": direct, "number": 141, "title": self.tasks[141]["title"],
                           "closed_at": closed, "signed": True}])

    def test_limits_keep_counts_and_photos_from_older_jobs(self):
        actor = self.boot["me"]["id"]
        older, other = (self.tasks[n]["id"] for n in (141, 147))
        with closing(db.connect(self.cfg.db_path)) as con, db.tx(con):
            for i in range(52):
                con.execute("""INSERT INTO tasks(id, no, project_id, title, status, due, created_by, created_at, updated_at)
                               VALUES (?, ?, ?, 'Deneme işi', 'open', '2099-02-01', ?, '2099-01-01', '2099-01-01')""",
                            (f"is{i}", 200 + i, self.pid, actor))
            for i in range(25):
                photo = f"foto{i}"
                at = f"2099-01-{i + 1:02d}T12:00:00+00:00"
                con.execute("""INSERT INTO photos(id, sha256, path, thumb_path, mime, taken_at, uploaded_by, created_at)
                               VALUES (?, ?, '', '', 'image/png', ?, ?, ?)""", (photo, photo, at, actor, at))
                con.execute("INSERT INTO task_photos VALUES (?, ?, 'before', ?)", (older, photo, at))
            con.execute("INSERT INTO task_photos VALUES (?, 'foto24', 'before', ?)", (other, at))
        profile = self.profile(self.owner)
        self.assertEqual(profile["stats"]["total"], 56)
        self.assertEqual([t["no"] for t in profile["tasks"]], list(range(251, 201, -1)))
        self.assertEqual([p["id"] for p in profile["photos"]], [f"foto{i}" for i in range(24, 0, -1)])
        self.assertTrue(all(p["task_id"] == older for p in profile["photos"][1:]))

    def test_unauthenticated_returns_401(self):
        self.assertEqual(Client(self.base).call("GET", f"/api/projects/{self.pid}/profile")[0], 401)


if __name__ == "__main__":
    unittest.main()
