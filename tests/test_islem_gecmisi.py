"""İşlem geçmişi (yol haritası 56): kim, ne zaman, ne değişti; gizli değer yazılmaz; yalnızca sahip görür."""

import os
import sys
import tempfile
import threading
import unittest
import unittest.mock
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fototakip import api, audit, db  # noqa: E402
from fototakip.server import Config, make_server  # noqa: E402
import ornek_veri as seed  # noqa: E402
from test_api import Client  # noqa: E402

PW = {"yonetici2": seed.STRONG_PASSWORD, "lider": seed.STRONG_PASSWORD}
OPENAI_KEY = "sk-" + "A1b2C3d4E5f6G7h8I9j0" * 2


class IslemGecmisiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        api._FAILS.clear()
        audit._noise.clear()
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

    def setUp(self):
        api._FAILS.clear()
        audit._noise.clear()

    def c(self, user):
        return Client(self.base).login(user, PW.get(user, seed.DEMO_PASSWORD))

    def log(self, cl, **query):
        qs = "&".join(f"{k}={v}" for k, v in query.items())
        st, body = cl.call("GET", "/api/audit" + ("?" + qs if qs else ""))
        self.assertEqual(st, 200, body)
        return body

    def latest(self, cl, action):
        return next(i for i in self.log(cl)["items"] if i["action"] == action)

    def raw_audit(self) -> str:
        con = db.connect(self.cfg.db_path)
        try:
            return "\n".join(" ".join(str(x) for x in r) for r in con.execute("SELECT * FROM audit"))
        finally:
            con.close()

    def test_only_owner_sees_log(self):
        owner = self.c("yonetici")
        self.assertTrue(owner.boot()["me"]["perms"]["audit"])
        for user in ("yonetici2", "lider", "saha1"):
            cl = self.c(user)
            self.assertFalse(cl.boot()["me"]["perms"]["audit"], user)
            self.assertEqual(cl.call("GET", "/api/audit")[0], 403, user)
        self.assertEqual(Client(self.base).call("GET", "/api/audit")[0], 401)
        self.assertEqual(owner.call("GET", "/api/audit?before=abc")[0], 400)
        self.assertEqual(owner.call("GET", "/api/audit?group=yok")[0], 400)

    def test_user_lifecycle_is_recorded_without_passwords(self):
        owner, manager = self.c("yonetici"), self.c("yonetici2")
        secret_pw = "Gizli-Parola-12345"
        st, r = manager.call("POST", "/api/users", {"username": "kayit.deneme", "name": "Kayıt Deneme",
                                                    "password": secret_pw, "role": "field", "skills": ["sk_klima"]})
        self.assertEqual(st, 200, r)
        uid = r["id"]
        created = self.latest(owner, "user_created")
        self.assertEqual((created["label"], created["actor"]), ("Kayıt Deneme (kayit.deneme)", "Yönetici İki"))
        self.assertIn({"f": "Rol", "o": "—", "n": "Teknisyen"}, created["changes"])
        self.assertIn({"f": "Yetenekler", "o": "—", "n": "Klima"}, created["changes"])

        lead = next(u for u in owner.boot()["users"] if u.get("username") == "lider")
        self.assertEqual(manager.call("PATCH", f"/api/users/{uid}", {"name": "Kayıt Yeni", "lead_id": lead["id"],
                                                                     "skills": [], "active": False})[0], 200)
        upd = self.latest(owner, "user_updated")
        self.assertEqual(upd["label"], "Kayıt Deneme (kayit.deneme)", "Kayıt değişiklik anındaki adı tutar")
        fields = {c["f"]: (c["o"], c["n"]) for c in upd["changes"]}
        self.assertEqual(fields["Ad"], ("Kayıt Deneme", "Kayıt Yeni"))
        self.assertEqual(fields["Ekip lideri"], ("Yok", lead["name"]))
        self.assertEqual(fields["Durum"], ("Etkin", "Pasif"))
        self.assertEqual(fields["Yetenekler"], ("Klima", "—"))

        # değişiklik yoksa kayıt da yok
        before = self.log(owner)["items"][0]["id"]
        self.assertEqual(manager.call("PATCH", f"/api/users/{uid}", {"name": "Kayıt Yeni"})[0], 200)
        self.assertEqual(self.log(owner)["items"][0]["id"], before)

        new_pw = "Baska-Gizli-67890"
        self.assertEqual(manager.call("POST", f"/api/admin/users/{uid}/password", {"password": new_pw})[0], 200)
        reset = self.latest(owner, "password_reset")
        self.assertIn({"f": "Parola", "o": audit.SECRET, "n": audit.SECRET}, reset["changes"])
        raw = self.raw_audit()
        for leaked in (secret_pw, new_pw):
            self.assertNotIn(leaked, raw)

    def test_failed_logins_and_lock(self):
        owner = self.c("yonetici")
        anon = Client(self.base)
        self.assertEqual(anon.call("POST", "/api/login", {"username": "boyle.biri.yok", "password": "x"})[0], 401)
        miss = self.latest(owner, "login_failed")
        self.assertEqual((miss["label"], miss["actor"]), ("boyle.biri.yok (kayıtlı değil)", "Bilinmeyen"))
        for _ in range(api.MAX_FAILS):
            anon.call("POST", "/api/login", {"username": "saha2", "password": "yanlis-parola"})
        self.assertEqual(anon.call("POST", "/api/login", {"username": "saha2", "password": seed.DEMO_PASSWORD})[0], 429)
        items = self.log(owner, group="security")["items"]
        self.assertEqual(items[0]["action"], "login_locked", "Kilit yalnızca bir kez yazılır")
        self.assertEqual(sum(1 for i in items if i["label"] == "saha2" and i["action"] == "login_failed"), api.MAX_FAILS - 1)
        self.assertNotIn("yanlis-parola", self.raw_audit())
        api._FAILS.clear()

    def test_failed_login_flood_is_capped(self):
        audit._noise.clear()
        self.assertTrue(all(audit.allow_noise(100.0) for _ in range(audit.NOISE_PER_MINUTE)))
        self.assertFalse(audit.allow_noise(100.5))
        self.assertTrue(audit.allow_noise(161.0), "Bir dakika sonra yeniden yazılır")
        audit._noise.clear()

    def test_settings_and_integrations(self):
        owner = self.c("yonetici")
        rule = {"task_right": {"role": "lead", "action": "review", "enabled": False}}
        try:
            self.assertEqual(owner.call("PATCH", "/api/settings", rule)[0], 200)
            ch = self.latest(owner, "settings")["changes"]
            self.assertEqual(ch, [{"f": "İş yetkisi · Ekip lideri · Onay ve kapatma", "o": "Açık", "n": "Kapalı"}])
        finally:
            rule["task_right"]["enabled"] = True
            self.assertEqual(owner.call("PATCH", "/api/settings", rule)[0], 200)
        self.assertEqual(owner.call("PATCH", "/api/settings", {"trash_days": 14})[0], 200)
        self.assertEqual(self.latest(owner, "settings")["changes"], [{"f": "Çöp kutusu saklama süresi", "o": "30 gün", "n": "14 gün"}])
        self.assertEqual(owner.call("PATCH", "/api/settings", {"trash_days": 30})[0], 200)

        st, _ = owner.call("PATCH", "/api/admin/integrations", {"ai": {"openai_key": OPENAI_KEY, "model": "gpt-test-1"}})
        self.assertEqual(st, 200)
        logs = [i for i in self.log(owner, group="settings")["items"] if i["action"] == "integrations"][:2]
        changes = [c for i in logs for c in i["changes"]]
        self.assertIn({"f": "OpenAI anahtarı", "o": "—", "n": audit.SECRET}, changes)
        self.assertIn({"f": "Yapay zekâ modeli", "o": "gpt-4.1-mini", "n": "gpt-test-1"}, changes)
        self.assertEqual(owner.call("PATCH", "/api/admin/integrations", {"ai": {"openai_key": ""}})[0], 200)
        self.assertIn({"f": "OpenAI anahtarı", "o": audit.SECRET, "n": "Silindi"}, self.latest(owner, "integrations")["changes"])
        self.assertNotIn(OPENAI_KEY, self.raw_audit())
        # geçersiz istek hiçbir kayıt bırakmaz
        top = self.log(owner)["items"][0]["id"]
        self.assertEqual(owner.call("PATCH", "/api/admin/integrations", {"tunnel": {"mode": "quick", "hostname": "geçersiz ad"}})[0], 400)
        self.assertEqual(self.log(owner)["items"][0]["id"], top)

    def test_customers_skills_and_trash(self):
        owner, manager = self.c("yonetici"), self.c("yonetici2")
        _, p = manager.call("POST", "/api/projects", {"name": "Geçmiş Müşterisi"})
        self.assertEqual(manager.call("PATCH", f"/api/projects/{p['id']}", {"phone": "0212 000 00 00", "archived": True})[0], 200)
        upd = self.latest(owner, "customer_updated")
        self.assertIn({"f": "Telefon", "o": "—", "n": "0212 000 00 00"}, upd["changes"])
        self.assertIn({"f": "Arşiv", "o": "Kapalı", "n": "Açık"}, upd["changes"])
        _, t = owner.call("POST", "/api/tasks", {"project_id": p["id"], "title": "Geçmiş işi"})
        self.assertEqual(manager.call("DELETE", f"/api/tasks/{t['id']}")[0], 200)
        self.assertEqual(manager.call("POST", f"/api/trash/{t['id']}/restore")[0], 200)
        self.assertEqual(manager.call("DELETE", f"/api/tasks/{t['id']}")[0], 200)
        self.assertEqual(owner.call("DELETE", f"/api/trash/{t['id']}")[0], 200)
        self.assertEqual(owner.call("DELETE", f"/api/projects/{p['id']}")[0], 200)
        names = [i["action"] for i in self.log(owner)["items"][:6]]
        self.assertEqual(names, ["customer_deleted", "task_purged", "task_trashed", "task_restored", "task_trashed",
                                 "customer_updated"])
        self.assertTrue(self.latest(owner, "task_purged")["label"].endswith("· Geçmiş işi"))

        _, s = manager.call("POST", "/api/skills", {"name": "Çatı", "icon": "wrench"})
        self.assertEqual(manager.call("PATCH", f"/api/skills/{s['id']}", {"name": "Çatı ve cephe"})[0], 200)
        self.assertEqual(manager.call("DELETE", f"/api/skills/{s['id']}")[0], 200)
        self.assertEqual(self.latest(owner, "skill_updated")["changes"], [{"f": "Ad", "o": "Çatı", "n": "Çatı ve cephe"}])
        self.assertEqual(self.latest(owner, "skill_deleted")["label"], "Çatı ve cephe")

    def test_expired_trash_is_logged_as_system(self):
        owner = self.c("yonetici")
        project = owner.boot()["projects"][0]["id"]
        _, t = owner.call("POST", "/api/tasks", {"project_id": project, "title": "Süresi dolan"})
        self.assertEqual(owner.call("DELETE", f"/api/tasks/{t['id']}")[0], 200)
        con = db.connect(self.cfg.db_path)
        try:
            when = (datetime.now(timezone.utc) - timedelta(days=40)).isoformat(timespec="seconds")
            with db.tx(con):
                con.execute("UPDATE tasks SET deleted_at = ? WHERE id = ?", (when, t["id"]))
            api.purge_trash(self.cfg, con)
        finally:
            con.close()
        item = next(i for i in self.log(owner, group="tasks")["items"] if i["action"] == "trash_expired")
        self.assertEqual(item["actor"], "Sistem")
        self.assertIn("Süresi dolan", item["label"])

    def test_paging_and_group_filter(self):
        owner = self.c("yonetici")
        con = db.connect(self.cfg.db_path)
        try:
            with db.tx(con):
                for n in range(60):
                    audit.record(con, None, "tunnel_stopped", "tunnel", f"Sayfa {n}")
        finally:
            con.close()
        first = self.log(owner)
        self.assertEqual(len(first["items"]), 50)
        self.assertTrue(first["more"])
        second = self.log(owner, before=first["items"][-1]["id"])
        self.assertTrue(second["items"])
        self.assertLess(second["items"][0]["id"], first["items"][-1]["id"])
        self.assertFalse({i["id"] for i in first["items"]} & {i["id"] for i in second["items"]})
        users = self.log(owner, group="users")["items"]
        self.assertTrue(all(i["group"] == "users" for i in users))

    def test_purge_old_and_cap(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = os.path.join(tmp.name, "a.db")
        db.init(path)
        con = db.connect(path)
        self.addCleanup(con.close)
        old = (datetime.now(timezone.utc) - timedelta(days=audit.KEEP_DAYS + 1)).isoformat(timespec="seconds")
        with db.tx(con):
            audit.record(con, None, "setup", label="eski")
            con.execute("UPDATE audit SET at = ?", (old,))
            for n in range(5):
                audit.record(con, None, "setup", label=f"yeni {n}")
        self.assertEqual(audit.purge(con), 1)
        self.assertEqual(audit.purge(con), 0)
        with unittest.mock.patch.object(audit, "MAX_ROWS", 3):
            self.assertEqual(audit.purge(con), 2)
        labels = [r[0] for r in con.execute("SELECT label FROM audit ORDER BY id")]
        self.assertEqual(labels, ["yeni 2", "yeni 3", "yeni 4"])
        with self.assertRaises(ValueError):
            audit.record(con, None, "bilinmeyen")

    def test_migration_from_v7_keeps_data(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = os.path.join(tmp.name, "eski.db")
        with unittest.mock.patch.object(db, "SCHEMA_VERSION", 7):
            db.init(path)
            seed.seed_demo(path, tmp.name)
        con = db.connect(path)
        try:
            self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 7)
            tasks = con.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        finally:
            con.close()
        db.init(path)
        con = db.connect(path)
        try:
            self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], db.SCHEMA_VERSION)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM tasks").fetchone()[0], tasks)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM audit").fetchone()[0], 0)
        finally:
            con.close()


if __name__ == "__main__":
    unittest.main()
