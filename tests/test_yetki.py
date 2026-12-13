"""Yetki hiyerarşisi ve izolasyon testleri: sahip > yönetici > ekip lideri > teknisyen."""

import os
import sqlite3
import sys
import tempfile
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fototakip import api, auth, db, perms  # noqa: E402
from fototakip.server import Config, make_server  # noqa: E402
import ornek_veri as seed  # noqa: E402
from test_api import JPEG_GPS, Client  # noqa: E402

PW = {"lider": seed.STRONG_PASSWORD, "yonetici2": seed.STRONG_PASSWORD}


class YetkiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        api._FAILS.clear()
        cls.tmp = tempfile.TemporaryDirectory()
        cls.cfg = Config(host="127.0.0.1", port=0, data_dir=cls.tmp.name, quiet=True, geocoder="off")
        cls.server = make_server(cls.cfg)
        seed.seed_demo(cls.cfg.db_path, cls.cfg.data_dir)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def c(self, user):
        return Client(self.base).login(user, PW.get(user, seed.DEMO_PASSWORD))

    def uid(self, username):
        return next(u["id"] for u in self.c("yonetici").boot()["users"] if u.get("username") == username)

    # ---- görünürlük ----
    def test_field_isolation_everywhere(self):
        own, other = self.c("saha1"), self.c("saha2")
        mine, theirs = own.boot(), other.boot()
        mine_ids = {t["id"] for t in mine["tasks"]}
        their_only = [t for t in theirs["tasks"] if t["id"] not in mine_ids]
        self.assertTrue(their_only)
        t = their_only[0]
        # ayrıntı, yazma, yorum, imza dosyası, arama
        self.assertEqual(own.call("PATCH", f"/api/tasks/{t['id']}", {"title": "x"})[0], 404)
        self.assertEqual(own.call("POST", f"/api/tasks/{t['id']}/comments", {"text": "x"})[0], 404)
        self.assertEqual(own.call("GET", f"/files/signature/{t['id']}")[0], 404)
        if t["photos"]:
            self.assertEqual(own.call("GET", f"/files/{t['photos'][0]['pid']}")[0], 404)
        ids = own.call("GET", "/api/search?q=%C4%B0E-")[1]["ids"]
        self.assertTrue(set(ids) <= mine_ids)
        # müşteriler: yalnızca kendi işlerinin müşterileri
        self.assertEqual({p["id"] for p in mine["projects"]}, {x["project_id"] for x in mine["tasks"]})
        # kişiler: kullanıcı adı, telefon, yetenek gibi ayrıntılar başkaları için gizli
        for u in mine["users"]:
            if u["id"] != mine["me"]["id"]:
                self.assertNotIn("username", u)
        self.assertNotIn("yonetici2", [u.get("username") for u in mine["users"]])
        # başka bir müşteride iş açamaz
        foreign = [p for p in theirs["projects"] if p["id"] not in {x["id"] for x in mine["projects"]}]
        if foreign:
            st, body = own.call("POST", "/api/tasks", {"project_id": foreign[0]["id"], "title": "x"})
            self.assertEqual((st, body["error"]["code"]), (400, "bad_project"))

    def test_field_permissions(self):
        cl = self.c("saha1")
        me = cl.boot()["me"]
        self.assertEqual(me["perms"], {"admin": False, "owner": False, "lead": False, "customers": False, "roles": [], "trash": False,
                                       "audit": False})
        self.assertEqual(cl.call("GET", "/api/trash")[0], 403)
        self.assertEqual(cl.call("POST", "/api/users", {"username": "x1", "name": "X", "password": "uzun-parola"})[0], 403)
        self.assertEqual(cl.call("POST", "/api/projects", {"name": "Yeni"})[0], 403)
        self.assertEqual(cl.call("POST", "/api/skills", {"name": "Çatı"})[0], 403)
        self.assertEqual(cl.call("GET", "/api/admin/integrations")[0], 403)
        self.assertEqual(cl.call("GET", "/api/backup")[0], 403)
        # kendi işini başkasına atayamaz, yeteneği değiştiremez, tamamlayamaz
        t = cl.boot()["tasks"][0]
        self.assertEqual(cl.call("PATCH", f"/api/tasks/{t['id']}", {"assignee_id": self.uid("saha2")})[0], 403)
        self.assertEqual(cl.call("PATCH", f"/api/tasks/{t['id']}", {"skill_id": "sk_boya"})[0], 403)
        self.assertEqual(cl.call("PATCH", f"/api/tasks/{t['id']}", {"status": "done"})[0], 403)

    def test_customer_profile_role_boundaries(self):
        boot = self.c("yonetici").boot()
        jobs = {t["no"]: t for t in boot["tasks"]}
        pid = jobs[141]["project_id"]
        path = f"/api/projects/{pid}/profile"
        manager, lead, field = (self.c(name) for name in ("yonetici2", "lider", "saha1"))
        for client, hidden in ((manager, set()), (lead, {142, 150}), (field, {142, 150})):
            status, body = client.call("GET", path)
            self.assertEqual(status, 200, body)
            expected = {141, 142, 147, 150} - hidden
            self.assertEqual({t["no"] for t in body["tasks"]}, expected)
            self.assertEqual({p["id"] for p in body["photos"]},
                             {p["pid"] for no in expected for p in jobs[no]["photos"]})
            self.assertEqual(client.call("GET", "/api/projects/yok/profile")[0], 404)

    def test_commercial_endpoint_role_boundaries(self):
        owner, manager, lead, field = (self.c(name) for name in ("yonetici", "yonetici2", "lider", "saha1"))
        path = "/api/commercial"
        self.assertEqual(manager.call("PATCH", "/api/settings", {"commercial_enabled": True})[0], 403)
        self.assertEqual(owner.call("PATCH", "/api/settings", {"commercial_enabled": True})[0], 200)
        try:
            for actor in (lead, field):
                for method, suffix in (("POST", "/materials"), ("PATCH", "/materials/unknown"),
                                       ("POST", "/warehouses"), ("GET", "/moves"), ("GET", "/quotes"),
                                       ("GET", "/quotes/unknown"), ("POST", "/quotes/unknown/status"),
                                       ("POST", "/quotes/unknown/links"), ("DELETE", "/quotes/unknown/links/unknown"),
                                       ("POST", "/quotes/unknown/document"), ("POST", "/quotes/unknown/convert"),
                                       ("POST", "/receivables"), ("GET", "/receivables/unknown"),
                                       ("POST", "/receivables/unknown/payments")):
                    with self.subTest(method=method, endpoint=suffix):
                        self.assertEqual(actor.call(method, path + suffix)[0], 403)
            self.assertEqual(manager.call("GET", path + "/stock")[0], 200)
            self.assertEqual(manager.call("GET", path + "/quotes/unknown")[0], 404)
            self.assertEqual(manager.call("GET", path + "/receivables/unknown")[0], 404)
            self.assertEqual(manager.call("GET", path + "/tasks/unknown/materials")[0], 404)
        finally:
            self.assertEqual(owner.call("PATCH", "/api/settings", {"commercial_enabled": False})[0], 200)

    def test_satisfaction_and_location_endpoint_role_boundaries(self):
        owner, manager, lead, field = (self.c(n) for n in ("yonetici", "yonetici2", "lider", "saha1"))
        guest = Client(self.base)
        foreign = owner.call("POST", "/api/projects", {"name": "Yeni müşteri"})[1]["id"]
        pid = next(t["project_id"] for t in field.boot()["tasks"] if t["no"] == 141)
        own, other = f"/api/projects/{pid}/locations", f"/api/projects/{foreign}/locations"
        body = {"name": "Örnek bina", "kind": "bina"}
        try:
            status, foreign_row = manager.call("POST", other, body)
            self.assertEqual(status, 200, foreign_row)
            status, row = lead.call("POST", own, body)
            self.assertEqual(status, 200, row)
            own_item, other_item = f"{own}/{row['id']}", f"{other}/{foreign_row['id']}"
            self.assertEqual(field.call("GET", own)[0], 200)
            self.assertEqual(field.call("GET", other)[0], 404)
            self.assertNotIn(foreign_row["id"], {l["id"] for l in field.boot()["locations"]})
            for method, visible_path, hidden_path in (("POST", own, other), ("PATCH", own_item, other_item),
                                                      ("DELETE", own_item, other_item)):
                self.assertEqual(guest.call(method, visible_path, body)[0], 401)
                self.assertEqual(field.call(method, visible_path, body)[0], 403)
                self.assertEqual(field.call(method, hidden_path, body)[0], 404)
            self.assertEqual(guest.call("GET", own)[0], 401)
            self.assertEqual(lead.call("PATCH", f"{other}/{row['id']}", body)[0], 404)
            self.assertEqual(manager.call("PATCH", own_item, {"name": "Yeni ad"})[0], 200)
            self.assertEqual(manager.call("DELETE", own_item)[0], 200)
            for actor, expected in ((guest, 401), (field, 403), (lead, 403), (manager, 200), (owner, 200)):
                self.assertEqual(actor.call("GET", "/api/admin/satisfaction")[0], expected)
        finally:
            owner.call("DELETE", f"/api/projects/{foreign}")

    def test_lead_sees_team_and_pool(self):
        mgr, lead = self.c("yonetici").boot(), self.c("lider")
        lb = lead.boot()
        team = {u["id"] for u in mgr["users"] if u.get("username") in ("lider", "saha1")}
        expected = {t["id"] for t in mgr["tasks"] if t["assignee_id"] is None or t["assignee_id"] in team}
        self.assertEqual({t["id"] for t in lb["tasks"]}, expected)
        self.assertEqual(len(lb["projects"]), len(mgr["projects"]))  # müşteri rehberi ortak
        self.assertTrue(lb["me"]["perms"]["customers"])
        saha1 = next(u for u in lb["users"] if u["id"] in team and u["role"] == "field")
        self.assertIn("phone", saha1)  # ekip üyesinin iletişim bilgisi
        saha2 = next((u for u in lb["users"] if u["name"] == "Saha İki"), None)
        self.assertTrue(saha2 is None or "phone" not in saha2)

    def test_share_visibility_for_field_lead_and_manager(self):
        owner = self.c("yonetici")
        project = owner.boot()["projects"][0]["id"]
        assignee = self.uid("saha2")
        task = owner.call("POST", "/api/tasks", {"project_id": project, "title": "Takip yetkisi",
                                                 "assignee_id": assignee})[1]
        path = "/api/tasks/" + task["id"]
        with mock.patch.object(api, "share_address", return_value="https://takip.example.test"):
            status, share = owner.call("POST", path + "/share", {})
        self.assertEqual(status, 200, share)
        link = "/api/shares/" + share["id"]
        for username in ("saha1", "lider"):
            client = self.c(username)
            self.assertEqual(client.call("GET", path + "/shares")[0], 404)
            self.assertEqual(client.call("DELETE", link)[0], 404)
        manager = self.c("yonetici2")
        self.assertEqual(manager.call("GET", path + "/shares")[0], 200)
        self.assertEqual(owner.call("DELETE", path)[0], 200)
        self.assertEqual(manager.call("GET", path + "/shares")[0], 404)
        self.assertEqual(manager.call("DELETE", link)[0], 404)

    def test_notice_hierarchy_and_schedule(self):
        import time
        owner, lead, field, other = (self.c(n) for n in ("yonetici", "lider", "saha1", "saha2"))
        body = {"title": "Bilgi", "message": "Toplantı", "users": [self.uid("saha1")], "ack": True}
        path = "/api/notices"
        self.assertEqual(field.call("POST", path, body)[0], 403)
        self.assertEqual(lead.call("POST", path, {**body, "users": [self.uid("saha2")]})[0], 403)
        future = lead.call("POST", path, {**body, "due": int(time.time())+600})[1]["id"]
        inbox = lambda c: [n["id"] for n in c.call("GET", path)[1]["inbox"]]
        self.assertNotIn(future, inbox(field))
        action = lambda c, i, a: c.call("POST", path+"/action", {"id": i, "action": a})[0]
        self.assertEqual(action(owner, future, "cancel"), 404)
        self.assertEqual(action(field, future, "confirm"), 404)
        nid = lead.call("POST", path, {**body, "replace": future})[1]["id"]
        self.assertIn(nid, inbox(field))
        self.assertNotIn(nid, inbox(other))
        self.assertEqual(action(other, nid, "open"), 404)
        self.assertEqual(action(field, nid, "confirm"), 200)
        sent = lead.call("GET", path)[1]["sent"]
        self.assertTrue(next(n for n in sent if n["id"] == nid)["people"][0]["confirmed"])
        self.assertEqual(action(lead, nid, "cancel"), 404)

    def test_work_and_delivery(self):
        cl = self.c("yonetici")
        project = cl.boot()["projects"][0]["id"]
        tid = cl.call("POST", "/api/tasks", {"project_id": project, "title": "İşlem"})[1]["id"]
        path = "/api/tasks/"+tid
        self.assertEqual(cl.call("PATCH", path, {"work": "pause"})[0], 400)
        for data in ({"work": "start"}, {"work": "pause", "reason": "Parça", "remind": "2030-01-02"},
                     {"work": "start"}, {"delivery": "Kontrol", "materials": "Kablo", "advice": "Bakım"}):
            self.assertEqual(cl.call("PATCH", path, data)[0], 200)
        t = next(t for t in cl.boot()["tasks"] if t["id"] == tid)
        self.assertTrue(t["started"])
        self.assertFalse(t["hold_reason"])
        self.assertEqual(t["materials"], "Kablo")
        self.assertEqual(cl.call("POST", "/api/me/availability", {"state":"invalid"})[0], 400)

    def test_planning_and_bulk(self):
        from datetime import date
        owner = self.c("yonetici")
        project = owner.boot()["projects"][0]["id"]
        create = {"project_id": project, "title": "Planlı kontrol"}
        tid = owner.call("POST", "/api/tasks", create)[1]["id"]
        path = "/api/tasks/"+tid
        self.assertEqual(owner.call("PATCH", path, {"strict_close":True})[0], 200)
        self.assertEqual(owner.call("PATCH", path, {"status":"done","reason":"Tamam"})[0], 409)
        self.assertEqual(owner.call("POST", path+"/checklist", {"text":"Denetle"})[0], 200)
        copy = owner.call("POST", "/api/tasks", {**create, "source":tid})[1]["id"]
        child = owner.call("POST", "/api/tasks", {**create, "source":tid, "subtask":True})[1]["id"]
        jobs = {t["id"]:t for t in owner.boot()["tasks"]}
        self.assertEqual(jobs[child]["parent_id"], tid)
        self.assertEqual(jobs[copy]["checklist"][0]["text"], "Denetle")
        batch = {"field":"priority","value":"high","items":[{"id":copy,"version":1},{"id":child,"version":-1}]}
        self.assertEqual(owner.call("POST", "/api/bulk-tasks", batch)[0],409)
        batch["items"][1]["version"]=1
        self.assertEqual(owner.call("POST", "/api/bulk-tasks", batch)[0],200)
        today = date.today().isoformat()
        planner = owner.boot()["me"]["id"]
        with db.tx(con := db.connect(self.server.cfg.db_path)):
            con.execute("UPDATE tasks SET planner=?,repeat_days=7,repeat_on=? WHERE id=?", (planner,today,tid))
        self.assertTrue(api.scheduled_jobs(con,today))
        self.assertFalse(api.scheduled_jobs(con,today))
        con.close()

    def test_task_rights(self):
        owner, manager = self.c("yonetici"), self.c("yonetici2")
        project = owner.boot()["projects"][0]["id"]
        tid = owner.call("POST", "/api/tasks", {"project_id": project, "title": "Yetki testi"})[1]["id"]
        path = "/api/tasks/" + tid
        def change(actor, action, enabled, role="manager"):
            return actor.call("PATCH", "/api/settings", {"task_right": {
                "role": role, "action": action, "enabled": enabled}})[0]
        self.assertEqual(change(manager, "due", False), 403)
        self.assertEqual(change(owner, "review", True, "field"), 400)
        try:
            for action in ("due", "priority", "review", "delete"):
                self.assertEqual(change(owner, action, False), 200)
            for body in ({"due": "2030-01-01"}, {"priority": "high"}, {"status": "done", "reason": "Bitti"}):
                self.assertEqual(manager.call("PATCH", path, body)[0], 403)
            self.assertEqual(owner.call("PATCH", path, {"status": "review"})[0], 200)
            self.assertEqual(manager.call("POST", path + "/review", {"decision": "approve", "reason": "Bitti"})[0], 403)
            self.assertEqual(manager.call("DELETE", path)[0], 403)
            self.assertFalse(manager.boot()["me"]["perms"]["trash"])
            self.assertEqual(manager.call("GET", "/api/trash")[0], 403, "Silme hakkı kapalı yönetici çöpü göremez")
        finally:
            for action in ("due", "priority", "review", "delete"):
                self.assertEqual(change(owner, action, True), 200)
        self.assertEqual(manager.call("DELETE", path)[0], 200)

    def test_trash_rights_and_hiding(self):
        """Yol haritası 49: silinen iş görünmez, yönetici geri alır, kalıcı silmeyi yalnızca sahip yapar."""
        owner, manager, lead, field = self.c("yonetici"), self.c("yonetici2"), self.c("lider"), self.c("saha1")
        boot = owner.boot()
        project = boot["projects"][0]["id"]
        me = self.uid("saha1")
        _, r = owner.call("POST", "/api/tasks", {"project_id": project, "title": "Çöp kutusu denemesi", "assignee_id": me})
        tid, path = r["id"], "/api/tasks/" + r["id"]
        self.assertIn(tid, {t["id"] for t in field.boot()["tasks"]})
        self.assertTrue(manager.boot()["me"]["perms"]["trash"])
        self.assertFalse(lead.boot()["me"]["perms"]["trash"])

        self.assertEqual(lead.call("DELETE", path)[0], 403)
        st, body = manager.call("DELETE", path)
        self.assertEqual((st, body["trash_days"]), (200, 30))
        # hiçbir yerde görünmez: liste, ayrıntı, yazma, arama
        for cl in (owner, manager, lead, field):
            self.assertNotIn(tid, {t["id"] for t in cl.boot()["tasks"]})
            self.assertNotIn(tid, cl.call("GET", "/api/search?q=%C3%87%C3%B6p%20kutusu")[1]["ids"])
        self.assertEqual(field.call("PATCH", path, {"title": "x"})[0], 404)
        self.assertEqual(owner.call("PATCH", path, {"title": "x"})[0], 404)
        self.assertEqual(owner.call("POST", path + "/comments", {"text": "x"})[0], 404)
        self.assertEqual(manager.call("DELETE", path)[0], 404, "İkinci silme çöpü atlayıp kalıcı silmemeli")

        # çöp listesi: yönetici görür, teknisyen ve lider göremez
        self.assertEqual(field.call("GET", "/api/trash")[0], 403)
        self.assertEqual(lead.call("GET", "/api/trash")[0], 403)
        st, trash = manager.call("GET", "/api/trash")
        item = next(i for i in trash["items"] if i["id"] == tid)
        self.assertFalse(trash["can_purge"])
        self.assertEqual(item["deleted_by"], next(u["name"] for u in boot["users"] if u.get("username") == "yonetici2"))
        self.assertTrue(owner.call("GET", "/api/trash")[1]["can_purge"])

        # geri alma: lider yapamaz, yönetici yapar; iş eski haliyle döner
        self.assertEqual(lead.call("POST", f"/api/trash/{tid}/restore")[0], 403)
        self.assertEqual(manager.call("POST", f"/api/trash/{tid}/restore")[0], 200)
        self.assertEqual(manager.call("POST", f"/api/trash/{tid}/restore")[0], 404, "Çöpte olmayan iş geri alınamaz")
        back = next(t for t in field.boot()["tasks"] if t["id"] == tid)
        self.assertEqual(back["assignee_id"], me)
        self.assertEqual([a["text"] for a in back["activity"]][-2:], ["Çöp kutusuna taşıdı", "Çöp kutusundan geri aldı"])

        # kalıcı silme: yalnızca sahip, yalnızca çöpteki iş
        self.assertEqual(owner.call("DELETE", f"/api/trash/{tid}")[0], 404, "Canlı iş doğrudan kalıcı silinmemeli")
        self.assertEqual(manager.call("DELETE", path)[0], 200)
        self.assertEqual(manager.call("DELETE", f"/api/trash/{tid}")[0], 403)
        self.assertEqual(owner.call("DELETE", f"/api/trash/{tid}")[0], 200)
        self.assertNotIn(tid, {i["id"] for i in owner.call("GET", "/api/trash")[1]["items"]})
        self.assertEqual(manager.call("POST", f"/api/trash/{tid}/restore")[0], 404)

    def test_trash_days_setting(self):
        owner, manager = self.c("yonetici"), self.c("yonetici2")
        self.assertEqual(manager.call("PATCH", "/api/settings", {"trash_days": 7})[0], 403)
        for bad in (5, "30", True, None, 365):
            self.assertEqual(owner.call("PATCH", "/api/settings", {"trash_days": bad})[0], 400, bad)
        try:
            self.assertEqual(owner.call("PATCH", "/api/settings", {"trash_days": 7})[0], 200)
            self.assertEqual(owner.boot()["settings"]["trash_days"], 7)
            self.assertEqual(owner.call("GET", "/api/trash")[1]["days"], 7)
        finally:
            self.assertEqual(owner.call("PATCH", "/api/settings", {"trash_days": 30})[0], 200)

    def test_trashed_task_blocks_customer_delete(self):
        owner = self.c("yonetici")
        _, p = owner.call("POST", "/api/projects", {"name": "Çöp müşterisi"})
        _, t = owner.call("POST", "/api/tasks", {"project_id": p["id"], "title": "Tek iş"})
        self.assertEqual(owner.call("DELETE", f"/api/tasks/{t['id']}")[0], 200)
        st, body = owner.call("DELETE", f"/api/projects/{p['id']}")
        self.assertEqual((st, body["error"]["code"]), (409, "has_trashed_tasks"))
        self.assertEqual(owner.call("DELETE", f"/api/trash/{t['id']}")[0], 200)
        self.assertEqual(owner.call("DELETE", f"/api/projects/{p['id']}")[0], 200)

    def test_assignment_and_closing(self):
        mgr = self.c("yonetici")
        project = mgr.boot()["projects"][-1]["id"]
        for mode in ("claim", "assign", "create"):
            body = {"project_id": project, "title": "Atama testi"}
            assignment = {"assignee_id": self.uid("saha1")}
            if mode == "create":
                body.update(assignment)
            status, r = mgr.call("POST", "/api/tasks", body)
            self.assertEqual(status, 200)
            path = "/api/tasks/" + r["id"]
            if mode == "claim":
                self.assertEqual(mgr.call("POST", path + "/claim", {})[0], 200)
            elif mode == "assign":
                self.assertEqual(mgr.call("PATCH", path, assignment)[0], 200)
            task = next(t for t in mgr.boot()["tasks"] if t["id"] == r["id"])
            self.assertEqual((task["project_id"], task["status"]), (project, "progress"))
            self.assertEqual(mgr.call("PATCH", path, {"status": "done", "reason": "   "})[0], 400)
            self.assertEqual(mgr.call("PATCH", path, {"status": "done", "reason": "Teslim edildi"})[0], 200)

    def test_lead_assigns_and_reviews_only_team(self):
        lead = self.c("lider")
        mgr = self.c("yonetici")
        p = mgr.boot()["projects"][0]
        st, r = lead.call("POST", "/api/tasks", {"project_id": p["id"], "title": "Lider işi", "skill_id": "sk_elektrik",
                                                 "assignee_id": self.uid("saha1")})
        self.assertEqual(st, 200, r)
        st, body = lead.call("PATCH", f"/api/tasks/{r['id']}", {"assignee_id": self.uid("saha2")})
        self.assertEqual(st, 403)
        self.assertEqual(lead.call("PATCH", f"/api/tasks/{r['id']}", {"status": "review"})[0], 200)
        self.assertEqual(lead.call("POST", f"/api/tasks/{r['id']}/review", {"decision": "approve"})[0], 400)
        self.assertEqual(lead.call("POST", f"/api/tasks/{r['id']}/review", {"decision": "approve", "reason": "Kontroller tamamlandı"})[0], 200)
        # ekip dışına atanmış iş görünmez
        other = next(t for t in mgr.boot()["tasks"] if t["assignee_id"] == self.uid("saha2"))
        self.assertEqual(lead.call("POST", f"/api/tasks/{other['id']}/review", {"decision": "approve", "reason": "Kontroller tamamlandı"})[0], 404)
        # müşteri ekler ama silemez, kişi ekleyemez
        st, np = lead.call("POST", "/api/projects", {"name": "Lider müşterisi", "phone": "0212 555 01 01"})
        self.assertEqual(st, 200)
        self.assertEqual(lead.call("DELETE", f"/api/projects/{np['id']}")[0], 403)
        self.assertEqual(lead.call("POST", "/api/users", {"username": "x2", "name": "X", "password": "uzun-parola"})[0], 403)

    def test_manager_limits(self):
        m2 = self.c("yonetici2")
        self.assertEqual(m2.boot()["me"]["perms"]["roles"], ["lead", "field"])
        self.assertEqual(m2.call("POST", "/api/users", {"username": "sahip2", "name": "S", "password": "uzun-parola-1", "role": "owner"})[0], 403)
        self.assertEqual(m2.call("PATCH", f"/api/users/{self.uid('yonetici')}", {"name": "Değişti"})[0], 403)
        self.assertEqual(m2.call("POST", f"/api/admin/users/{self.uid('yonetici')}/password", {"password": "uzun-parola-1"})[0], 403)
        self.assertEqual(m2.call("GET", "/api/admin/integrations")[0], 403)  # bağlantılar yalnızca sahip
        self.assertEqual(m2.call("GET", "/api/backup")[0], 403)
        st, r = m2.call("POST", "/api/users", {"username": "yeni.tekn", "name": "Yeni Teknisyen", "password": "uzun-parola-1",
                                               "role": "field", "lead_id": self.uid("lider"), "skills": ["sk_klima"], "phone": "0212 555 02 02"})
        self.assertEqual(st, 200, r)
        u = next(x for x in m2.boot()["users"] if x["id"] == r["id"])
        self.assertEqual((u["lead_id"], u["skills"], u["phone"]), (self.uid("lider"), ["sk_klima"], "0212 555 02 02"))
        # lider olmayan birini lider seçemez
        self.assertEqual(m2.call("PATCH", f"/api/users/{r['id']}", {"lead_id": self.uid("saha2")})[0], 400)

    def test_deactivate_and_sessions(self):
        owner = self.c("yonetici")
        st, r = owner.call("POST", "/api/users", {"username": "gecici", "name": "Geçici Kişi", "password": "uzun-parola-1"})
        self.assertEqual(st, 200)
        tmp = Client(self.base).login("gecici", "uzun-parola-1")
        self.assertEqual(owner.call("PATCH", f"/api/users/{r['id']}", {"active": False})[0], 200)
        self.assertEqual(tmp.call("GET", "/api/bootstrap")[0], 401)  # oturum kapandı
        st, body = Client(self.base).call("POST", "/api/login", {"username": "gecici", "password": "uzun-parola-1"})
        self.assertEqual((st, body["error"]["code"]), (403, "account_disabled"))
        self.assertEqual(owner.call("PATCH", f"/api/users/{r['id']}", {"active": True})[0], 200)
        tmp = Client(self.base).login("gecici", "uzun-parola-1")
        self.assertEqual(owner.call("PATCH", f"/api/users/{r['id']}", {"revoke_sessions": True})[0], 200)
        self.assertEqual(tmp.call("GET", "/api/bootstrap")[0], 401)
        # pasif kişiye iş atanamaz
        owner.call("PATCH", f"/api/users/{r['id']}", {"active": False})
        t = owner.boot()["tasks"][0]
        self.assertEqual(owner.call("PATCH", f"/api/tasks/{t['id']}", {"assignee_id": r["id"]})[0], 403)

    def test_last_owner_and_self(self):
        owner = self.c("yonetici")
        me = owner.boot()["me"]["id"]
        self.assertEqual(owner.call("PATCH", f"/api/users/{me}", {"role": "field"})[0], 403)  # kendini düzenleyemez

    def test_lead_role_change_dissolves_team(self):
        owner = self.c("yonetici")
        st, r = owner.call("POST", "/api/users", {"username": "lider2", "name": "Lider İki", "password": "uzun-parola-1", "role": "lead"})
        st, f = owner.call("POST", "/api/users", {"username": "tekn2", "name": "Teknisyen İki", "password": "uzun-parola-1", "lead_id": r["id"]})
        self.assertEqual(owner.call("PATCH", f"/api/users/{r['id']}", {"role": "field"})[0], 200)
        u = next(x for x in owner.boot()["users"] if x["id"] == f["id"])
        self.assertIsNone(u["lead_id"])

    def test_skills_crud(self):
        owner = self.c("yonetici")
        st, r = owner.call("POST", "/api/skills", {"name": "Güneş paneli", "icon": "sun", "color": "#EAB308"})
        self.assertEqual(st, 200)
        self.assertEqual(owner.call("POST", "/api/skills", {"name": "güneş PANELİ"})[0], 409)
        self.assertEqual(owner.call("POST", "/api/skills", {"name": "Kötü", "icon": "<svg>"})[0], 400)
        self.assertEqual(owner.call("PATCH", f"/api/skills/{r['id']}", {"color": "kırmızı"})[0], 400)
        self.assertEqual(owner.call("PATCH", f"/api/skills/{r['id']}", {"color": "#16a34a"})[0], 200)
        sk = next(s for s in owner.boot()["skills"] if s["id"] == r["id"])
        self.assertEqual(sk["color"], "#16A34A")
        self.assertEqual(owner.call("DELETE", f"/api/skills/{r['id']}")[0], 200)

    def test_customer_fields_and_delete(self):
        owner = self.c("yonetici")
        st, r = owner.call("POST", "/api/projects", {"name": "Yeni Müşteri", "phone": "0212 555 03 03", "email": "a@b.co", "notes": "Kapı kodu yok"})
        self.assertEqual(owner.call("PATCH", f"/api/projects/{r['id']}", {"archived": True})[0], 200)
        p = next(x for x in owner.boot()["projects"] if x["id"] == r["id"])
        self.assertEqual((p["phone"], p["email"], p["archived"]), ("0212 555 03 03", "a@b.co", 1))
        self.assertEqual(owner.call("DELETE", f"/api/projects/{r['id']}")[0], 200)
        busy = owner.boot()["tasks"][0]["project_id"]
        self.assertEqual(owner.call("DELETE", f"/api/projects/{busy}")[1]["error"]["code"], "has_tasks")

    def test_theme_preference(self):
        cl = self.c("saha2")
        self.assertEqual(cl.call("PATCH", "/api/me", {"theme": "saha"})[0], 200)
        self.assertEqual(cl.boot()["me"]["theme"], "saha")
        self.assertEqual(cl.call("PATCH", "/api/me", {"theme": "neon"})[0], 400)

    def test_field_new_task_from_photo_on_own_customer(self):
        cl = self.c("saha1")
        p = cl.boot()["projects"][0]
        st, r = cl.call("POST", f"/api/photos?type=before&new_task=1&project_id={p['id']}", raw=JPEG_GPS)
        self.assertEqual(st, 200, r)
        t = next(x for x in cl.boot()["tasks"] if x["id"] == r["task_id"])
        self.assertEqual(t["assignee_id"], cl.boot()["me"]["id"])

    def test_event_filter(self):
        con = db.connect(self.cfg.db_path)
        try:
            users = {r["username"]: dict(r) for r in con.execute("SELECT * FROM users")}
            other = con.execute("SELECT id FROM tasks WHERE assignee_id = ?", (users["saha2"]["id"],)).fetchone()["id"]
            ev = {"type": "task", "id": other, "by": users["saha2"]["id"]}
            self.assertEqual(perms.event_for(con, users["saha1"], ev), {"type": "refresh"})
            self.assertEqual(perms.event_for(con, users["saha2"], ev), ev)
            self.assertEqual(perms.event_for(con, users["yonetici"], ev), ev)
        finally:
            con.close()


class MigrationTest(unittest.TestCase):
    def test_v3_to_v4_keeps_data(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "eski.db")
            con = sqlite3.connect(path)
            con.executescript(db.SCHEMA)
            for v in (2, 3):
                for stmt in [x for x in db.MIGRATIONS[v].split(";") if x.strip()]:
                    con.execute(stmt)
            con.execute("PRAGMA user_version = 3")
            pw = auth.hash_password("eski-parola-1")
            con.execute("INSERT INTO users VALUES ('m1','patron','Patron','PA','manager',?, '2026-01-01')", (pw,))
            con.execute("INSERT INTO users VALUES ('m2','ikinci','İkinci','İK','manager',?, '2026-02-01')", (pw,))
            con.execute("INSERT INTO users VALUES ('f1','tekn','Tekn','TE','field',?, '2026-03-01')", (pw,))
            con.execute("INSERT INTO sessions VALUES ('tok','f1','2026-01-01','2999-01-01')")
            con.execute("INSERT INTO projects(id,name,short,created_at) VALUES ('p1','Müşteri','M','2026-01-01')")
            con.execute("INSERT INTO tasks(id,no,project_id,title,status,assignee_id,due,created_by,created_at,updated_at) "
                        "VALUES ('t1',1,'p1','İş','open','f1','2026-01-05','m1','2026-01-01','2026-01-01')")
            con.commit()
            con.close()
            db.init(path)
            con = db.connect(path)
            roles = {r["username"]: r["role"] for r in con.execute("SELECT * FROM users")}
            self.assertEqual(roles, {"patron": "owner", "ikinci": "manager", "tekn": "field"})
            self.assertEqual(con.execute("SELECT user_id FROM sessions").fetchone()[0], "f1")  # oturum silinmedi
            self.assertEqual(con.execute("SELECT assignee_id FROM tasks").fetchone()[0], "f1")
            self.assertEqual(con.execute("SELECT COUNT(*) FROM skills").fetchone()[0], 6)
            self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], db.SCHEMA_VERSION)
            self.assertEqual(con.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            con.close()


if __name__ == "__main__":
    unittest.main()
