"""Bekleme, iş şablonları ve alt görevlerin uçtan uca sınamaları."""

import os
import tempfile
import threading
import unittest
from contextlib import closing
from datetime import datetime, timedelta, timezone
from unittest import mock

import ornek_veri as seed
from test_api import Client, JPEG_A, JPEG_B, PNG_1PX

from fototakip import api, db
from fototakip.server import Config, make_server


class IsAkisiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        api._FAILS.clear()
        cls.tmp = tempfile.TemporaryDirectory()
        cls.cfg = Config(host="127.0.0.1", port=0, data_dir=cls.tmp.name, quiet=True, geocoder="off")
        cls.server = make_server(cls.cfg)
        seed.seed_demo(cls.cfg.db_path, cls.cfg.data_dir)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.owner = Client(base).login("yonetici")
        cls.manager = Client(base).login("yonetici2", seed.STRONG_PASSWORD)
        cls.lead = Client(base).login("lider", seed.STRONG_PASSWORD)
        cls.field = Client(base).login("saha1")
        cls.other = Client(base).login("saha2")
        cls.field_id = cls.field.boot()["me"]["id"]
        cls.other_id = cls.other.boot()["me"]["id"]
        cls.project = cls.owner.boot()["projects"][0]["id"]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def call(self, client, method, path, body=None, status=200, **kwargs):
        code, result = client.call(method, path, body, **kwargs)
        self.assertEqual(code, status, result)
        return result

    def job(self, title="Saha işi", client=None, **fields):
        return self.call(client or self.owner, "POST", "/api/tasks",
                         {"project_id": self.project, "title": title, **fields})["id"]

    def child(self, parent, **fields):
        return self.job("Alt görev", source=parent, subtask=True, **fields)

    def patch(self, tid, expected=200, client=None, **fields):
        return self.call(client or self.owner, "PATCH", f"/api/tasks/{tid}", fields, expected)

    def jobs(self, client=None):
        return {t["id"]: t for t in (client or self.owner).boot()["tasks"]}

    def photo(self, tid, kind, raw):
        return self.call(self.owner, "POST", f"/api/photos?task_id={tid}&type={kind}", raw=raw)["photo_id"]

    def test_waiting_status_requires_reason_and_keeps_history(self):
        tid = self.job(assignee_id=self.field_id)
        for extra in ({}, {"hold_reason": "yanlış"}, {"hold_reason": []}, {"hold_reason": "other", "hold_note": " \t"},
                      {"hold_reason": "customer", "remind": "2099-02-29"}):
            self.patch(tid, 400, self.field, status="hold", **extra)
        self.assertEqual(self.jobs()[tid]["status"], "progress")
        self.call(self.other, "PATCH", f"/api/tasks/{tid}", {"status": "hold", "hold_reason": "weather"}, 404)
        for reason, label in api.HOLD_REASONS.items():
            fields = {"status": "hold", "hold_reason": reason, "hold_note": "Servis bekleniyor" if reason == "other" else ""}
            self.call(self.field, "PATCH", f"/api/tasks/{tid}", fields)
            job = self.jobs(self.field)[tid]
            self.assertEqual((job["status"], job["hold_reason"]), ("hold", reason))
            self.assertIn(label, job["activity"][-1]["text"])
        self.assertIn("Servis bekleniyor", job["activity"][-1]["text"])
        self.patch(tid, work="start")
        job = self.jobs()[tid]
        self.assertEqual((job["status"], job["hold_reason"], job["hold_note"], job["remind_on"]),
                         ("progress", "", "", None))

    def test_reminders_are_daily_and_follow_visibility(self):
        tid = self.job("Bekleme bildirimi", assignee_id=self.field_id)
        path = f"/api/tasks/{tid}"
        self.call(self.field, "PATCH", path, {"status": "hold", "hold_reason": "material", "remind": "2099-01-02"})

        def inbox(client):
            data = self.call(client, "GET", "/api/notices")
            return [n for n in data["inbox"] if n.get("task_id") == tid]

        with closing(db.connect(self.cfg.db_path)) as con:
            self.assertFalse(api.scheduled_hold_reminders(con, "2099-01-01"))
            self.assertTrue(api.scheduled_hold_reminders(con, "2099-01-02"))
            self.assertFalse(api.scheduled_hold_reminders(con, "2099-01-02"))
            for client in (self.field, self.lead, self.owner, self.manager):
                notice, = inbox(client)
                self.assertEqual((notice["name"], notice["message"]), ("Sistem", "Malzeme"))
                self.call(client, "POST", "/api/notices/action", {"action": "open", "id": notice["id"]})
            self.assertEqual(inbox(self.other), [])
            self.assertTrue(api.scheduled_hold_reminders(con, "2099-01-03"))
            self.assertEqual(len(inbox(self.field)), 2)
            self.patch(tid, assignee_id=self.other_id)
            self.assertEqual(inbox(self.field), [])
            self.assertEqual(inbox(self.lead), [])
            self.patch(tid, work="start")
            self.assertFalse(api.scheduled_hold_reminders(con, "2099-01-04"))

    def test_templates_crud_permissions_and_audit(self):
        path = "/api/task-templates"
        data = {"name": "Bakım şablonu", "title": "Filtreyi değiştir", "skill_id": "sk_klima"}
        self.call(Client(self.owner.base), "GET", path, status=401)
        tid = self.call(self.manager, "POST", path, data)["id"]
        item = f"{path}/{tid}"
        for client in (self.lead, self.field):
            self.call(client, "GET", path, status=403)
            self.call(client, "POST", path, data, 403)
        for method, body in (("PATCH", {"title": "Yetkisiz"}), ("DELETE", None)):
            self.call(self.lead, method, item, body, 403)
            self.call(self.field, method, item, body, 404)
        for method in ("PATCH", "DELETE"):
            self.call(self.manager, method, path + "/bilinmeyen", status=404)
        self.assertNotIn(tid, {t["id"] for t in self.field.boot()["task_templates"]})
        self.assertIn(tid, {t["id"] for t in self.lead.boot()["task_templates"]})
        self.call(self.field, "POST", "/api/tasks", {"project_id": self.project, "template_id": tid}, 404)
        for values in ({"name": "  "}, {"title": ""}, {"skill_id": []}, {"checklist": [" "]},
                       {"checklist": "Madde"}, {"required_photos": {"sonra": 1}},
                       {"required_photos": {"after": True}}, {"required_photos": {"before": 101}},
                       {"estimate_minutes": True}):
            self.call(self.manager, "PATCH", item, values, 400)
        self.call(self.manager, "PATCH", item, {"priority": "high"})
        templates = self.call(self.manager, "GET", path)["items"]
        self.assertEqual(next(t["priority"] for t in templates if t["id"] == tid), "high")
        self.call(self.manager, "DELETE", item)
        self.call(self.manager, "POST", "/api/tasks", {"project_id": self.project, "template_id": tid}, 404)
        audit = self.call(self.owner, "GET", "/api/audit?group=tasks")["items"]
        self.assertEqual({row["action"] for row in audit if row["label"] == data["name"]},
                         {"template_created", "template_updated", "template_deleted"})

    def test_template_defaults_snapshot_and_photo_counts_at_close(self):
        path = "/api/task-templates"
        data = {"name": "Elektrik kontrolü", "title": "Pano bakımı", "description": "Bağlantıları denetle.",
                "skill_id": "sk_elektrik", "estimate_minutes": 45, "priority": "high",
                "checklist": ["Enerjiyi kes", "Bağlantıları kontrol et"], "required_photos": {"before": 1, "after": 2}}
        template = self.call(self.manager, "POST", path, data)["id"]
        tid = self.call(self.lead, "POST", "/api/tasks", {"project_id": self.project, "template_id": template})["id"]
        job = self.jobs()[tid]
        for key in ("title", "description", "skill_id", "estimate_minutes", "priority", "required_photos"):
            self.assertEqual(job[key], data[key], key)
        self.assertEqual([row["text"] for row in job["checklist"]], data["checklist"])
        self.call(self.manager, "PATCH", f"{path}/{template}", {"required_photos": {"issue": 1}})
        self.call(self.manager, "DELETE", f"{path}/{template}")
        self.photo(tid, "before", JPEG_A)
        self.photo(tid, "after", JPEG_B)
        self.assertNotEqual(self.jobs()[tid]["status"], "review")
        result = self.call(self.owner, "PATCH", f"/api/tasks/{tid}", {"status": "done", "reason": "Bitti"}, 409)
        self.assertIn("1 sonra fotoğrafı", result["error"]["message"])
        self.call(self.owner, "PATCH", f"/api/tasks/{tid}", {"status": "review"})
        self.call(self.owner, "POST", f"/api/tasks/{tid}/review", {"decision": "approve", "reason": "Teslim"}, 409)
        self.photo(tid, "after", PNG_1PX)
        self.call(self.owner, "POST", f"/api/tasks/{tid}/review", {"decision": "approve", "reason": "Teslim"})
        self.assertEqual(self.jobs()[tid]["status"], "done")

    def test_subtask_assignments_visibility_and_completion(self):
        parent = self.job(assignee_id=self.field_id)
        hidden = self.child(parent, assignee_id=self.other_id)
        visible = self.child(parent, assignee_id=self.field_id)
        lead_path = {"source": parent, "subtask": True, "project_id": self.project, "assignee_id": self.other_id}
        self.call(self.lead, "POST", "/api/tasks", lead_path, 403)
        self.call(self.field, "POST", "/api/tasks", lead_path, 403)
        self.call(self.other, "POST", "/api/tasks", lead_path, 404)
        mine = self.jobs(self.field)
        self.assertNotIn(hidden, mine)
        self.assertEqual(mine[visible]["parent_id"], parent)
        self.call(self.field, "DELETE", f"/api/tasks/{hidden}", status=404)
        self.call(self.field, "DELETE", f"/api/tasks/{visible}", status=403)
        others = self.jobs(self.other)
        self.assertNotIn(parent, others)
        self.assertIsNone(others[hidden]["parent_id"])
        self.assertEqual(others[hidden]["assignee_id"], self.other_id)
        photo = self.photo(hidden, "issue", JPEG_A)
        self.call(self.field, "GET", f"/files/{photo}", status=404)
        self.call(self.other, "GET", f"/files/{photo}")
        self.assertEqual(mine[parent]["photos"], [])
        close = {"status": "done", "reason": "Teslim"}
        path = f"/api/tasks/{parent}"
        self.call(self.owner, "PATCH", f"/api/tasks/{visible}", close)
        result = self.call(self.lead, "PATCH", path, close, 409)
        self.assertEqual(result["error"]["code"], "open_subtasks")
        self.assertNotIn(hidden, str(result))
        self.call(self.owner, "PATCH", path, {"status": "review"})
        self.call(self.owner, "POST", path + "/review", {"decision": "approve", "reason": "Bitti"}, 409)
        self.call(self.owner, "PATCH", f"/api/tasks/{hidden}", close)
        self.call(self.owner, "POST", path + "/review", {"decision": "approve", "reason": "Bitti"})
        self.call(self.owner, "PATCH", f"/api/tasks/{visible}", {"status": "progress"}, 409)
        self.call(self.owner, "POST", "/api/tasks", lead_path, 409)

    def test_subtask_trash_restore_and_permanent_delete(self):
        parent = self.job()
        child = self.child(parent, assignee_id=self.field_id)
        grandchild = self.child(child, assignee_id=self.field_id)
        independent = self.child(parent)
        shared = self.photo(parent, "issue", JPEG_B)
        self.assertEqual(self.photo(child, "issue", JPEG_B), shared)
        private = self.photo(grandchild, "before", PNG_1PX)
        self.call(self.owner, "POST", f"/api/tasks/{grandchild}/signature?signer=Deneme", raw=PNG_1PX, ctype="image/png")
        signature = os.path.join(self.cfg.data_dir, "signatures", grandchild + ".png")
        with closing(db.connect(self.cfg.db_path)) as con:
            filenames = con.execute("SELECT path,thumb_path FROM photos WHERE id=?", (private,)).fetchone()
        self.call(self.owner, "DELETE", f"/api/tasks/{independent}")
        for _ in range(2):
            self.call(self.manager, "DELETE", f"/api/tasks/{parent}")
            self.assertTrue({parent, child, grandchild}.isdisjoint(self.jobs()))
            self.assertTrue({child, grandchild}.isdisjoint(self.jobs(self.field)))
            self.call(self.field, "GET", f"/files/{private}", status=404)
            trash = {t["id"]: t for t in self.call(self.manager, "GET", "/api/trash")["items"]}
            self.assertEqual(trash[parent]["subtasks"], 2)
            self.assertIn(independent, trash)
            for tid in (child, independent):
                self.call(self.manager, "POST", f"/api/trash/{tid}/restore", status=409)
            self.call(self.manager, "POST", f"/api/trash/{parent}/restore")
            self.call(self.field, "GET", f"/files/{private}")
            self.assertNotIn(independent, self.jobs())
        self.call(self.owner, "DELETE", f"/api/tasks/{parent}")
        self.call(self.manager, "DELETE", f"/api/trash/{parent}", status=403)
        self.call(self.owner, "DELETE", f"/api/trash/{child}", status=409)
        self.call(self.owner, "DELETE", f"/api/trash/{parent}")
        for tid in (parent, child, grandchild, independent):
            self.call(self.owner, "POST", f"/api/trash/{tid}/restore", status=404)
        self.assertFalse(os.path.exists(signature))
        for name in filenames:
            self.assertFalse(os.path.exists(os.path.join(self.cfg.data_dir, "photos", name)))

    def test_automatic_purge_deletes_entire_subtree_once(self):
        parent = self.job()
        child = self.child(parent)
        self.call(self.owner, "DELETE", f"/api/tasks/{child}")
        self.call(self.owner, "DELETE", f"/api/tasks/{parent}")
        later = datetime.now(timezone.utc) + timedelta(days=31)
        with closing(db.connect(self.cfg.db_path)) as con:
            self.assertEqual(api.purge_trash(self.cfg, con, later), 2)
            self.assertEqual(api.purge_trash(self.cfg, con, later), 0)
            self.assertFalse(con.execute("SELECT 1 FROM tasks WHERE id IN (?,?)", (parent, child)).fetchone())

    def test_open_child_cannot_be_restored_under_completed_parent(self):
        parent = self.job()
        child = self.child(parent)
        self.call(self.owner, "DELETE", f"/api/tasks/{child}")
        self.patch(parent, status="done", reason="Teslim")
        self.call(self.owner, "POST", f"/api/trash/{child}/restore", status=409)
        self.patch(parent, status="progress")
        self.call(self.owner, "POST", f"/api/trash/{child}/restore")
        self.assertEqual(self.jobs()[child]["parent_id"], parent)
        self.patch(parent, 409, status="done", reason="Teslim")


class IsAkisiGocTest(unittest.TestCase):
    def test_schema_11_migrates_waiting_jobs_and_keeps_references(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "old.sqlite")
            with mock.patch.object(db, "SCHEMA_VERSION", 11):
                db.init(path)
            with closing(db.connect(path)) as con, db.tx(con):
                ts = "2026-01-01T10:00:00+00:00"
                con.execute("INSERT INTO projects(id,name,short,created_at) VALUES ('p','Müşteri','M',?)", (ts,))
                con.execute("""INSERT INTO users(id,username,name,short,role,pw_hash,created_at)
                    VALUES ('u','deneme','Deneme','D','owner','',?)""", (ts,))
                con.execute("""INSERT INTO tasks(id,no,project_id,title,status,assignee_id,due,created_by,created_at,updated_at,hold_reason,remind_on)
                    VALUES ('held',51,'p','Eski iş','progress','u','2026-02-01','u',?,?,'Malzeme bekleniyor','2026-01-09')""", (ts, ts))
                con.execute("""INSERT INTO tasks(id,no,project_id,title,status,due,created_by,created_at,updated_at,parent_id)
                    VALUES ('child',52,'p','Alt iş','open','2026-02-01','u',?,?,'held')""", (ts, ts))
                con.execute("UPDATE tasks SET deleted_at=?,deleted_by='u' WHERE id='held'", (ts,))
                con.execute("INSERT INTO checklist(id,task_id,text) VALUES ('check','child','Bağlı madde')")
                con.execute("INSERT INTO activity(task_id,by_id,text,created_at) VALUES ('held','u','Eski geçmiş',?)", (ts,))
                con.execute("INSERT INTO notices(id,sender,title,message,due,require_ack,created_at) VALUES ('n','u','Duyuru','Deneme',1,0,?)", (ts,))
                con.execute("INSERT INTO recipients(notice_id,user_id) VALUES ('n','u')")
            db.init(path)
            with closing(db.connect(path)) as con:
                task = con.execute("SELECT * FROM tasks WHERE id='held'").fetchone()
                self.assertEqual((task["status"], task["hold_reason"], task["hold_note"], task["remind_on"]),
                                 ("hold", "other", "Malzeme bekleniyor", "2026-01-09"))
                self.assertEqual(task["required_photos"], "{}")
                child = con.execute("SELECT * FROM tasks WHERE id='child'").fetchone()
                self.assertEqual((child["parent_id"], child["trash_root_id"], child["deleted_at"]), ("held", "held", ts))
                self.assertEqual(con.execute("SELECT text FROM checklist").fetchone()[0], "Bağlı madde")
                self.assertEqual(con.execute("SELECT text FROM activity").fetchone()[0], "Eski geçmiş")
                self.assertEqual(con.execute("SELECT notice_id FROM recipients").fetchone()[0], "n")
                self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], db.SCHEMA_VERSION)
                self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])
