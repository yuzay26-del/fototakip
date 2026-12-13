"""Stok, teklif ve tahsilat için HTTP, hesap, göç ve eşzamanlılık testleri."""

import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, timedelta
from unittest import mock
from urllib.parse import urlsplit

from fototakip import api, commercial, db, documents
from fototakip.server import Config, make_server
import ornek_veri as seed
from test_api import Client


ROOT = "/api/commercial"
QUOTE = ROOT + "/quotes"
DEBTS = ROOT + "/receivables"


def day(delta=0):
    return (date.today() + timedelta(days=delta)).isoformat()


class TicariModullerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cfg = Config(host="127.0.0.1", port=0, data_dir=tmp.name, quiet=True, geocoder="off")
        server = self.server = make_server(self.cfg)
        seed.seed_demo(self.cfg.db_path, self.cfg.data_dir)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.base = f"http://127.0.0.1:{server.server_address[1]}"
        self.guest = Client(self.base)
        self.owner = self.client("yonetici")
        self.manager = self.client("yonetici2")
        self.tasks = {t["no"]: t for t in self.owner.boot()["tasks"]}
        self.pid = self.tasks[141]["project_id"]
        self.state = {"status": "running", "url": "https://teklif.example.test", "mode": "signature"}
        for patcher in (mock.patch.object(server.tunnel, "snapshot", return_value=self.state),
                        mock.patch.object(api, "_TRACK_HITS", {})):
            patcher.start()
            self.addCleanup(patcher.stop)

    def client(self, username):
        password = seed.STRONG_PASSWORD if username in ("yonetici2", "lider") else seed.DEMO_PASSWORD
        return Client(self.base).login(username, password)

    def ok(self, client, method, path, body=None):
        status, data = client.call(method, path, body)
        self.assertEqual(status, 200, data)
        return data

    def enable(self):
        self.ok(self.owner, "PATCH", "/api/settings", {"commercial_enabled": True})

    def material(self, name="Kablo", code="QR-451", **fields):
        return self.ok(self.manager, "POST", ROOT + "/materials",
                       dict({"name": name, "unit": "metre", "code": code, "purchase": 501, "sale": 977}, **fields))["id"]

    def warehouse(self, client):
        return self.ok(self.manager, "POST", ROOT + "/warehouses", {"user_id": client.boot()["me"]["id"]})["id"]

    def movement(self, mid, kind, quantity, store="central", **fields):
        return self.manager.call("POST", ROOT + "/moves",
            dict({"material_id": mid, "warehouse_id": store, "kind": kind, "quantity": quantity, "reason": "Sayım"}, **fields))

    def usage(self, client, no, mid, quantity):
        return client.call("POST", self.job_path(no), {"material_id": mid, "quantity": quantity, "reason": "Montaj"})

    def job_path(self, no):
        return f"{ROOT}/tasks/{self.tasks[no]['id']}/materials"

    def quote(self, lines=None, **fields):
        if lines is None:
            lines = [{"kind": "labor", "label": "Montaj", "quantity": 1000, "unit_price": 499, "vat_rate": 20}]
        return self.ok(self.manager, "POST", QUOTE,
                       dict({"project_id": self.pid, "title": "Montaj teklifi", "valid_until": day(12), "lines": lines}, **fields))

    def shared(self, qid, **options):
        link = self.ok(self.manager, "POST", f"{QUOTE}/{qid}/links", options)
        return link, urlsplit(link["url"]).fragment

    def approve(self, ticket, client=None, **body):
        return (client or self.guest).call("POST", "/api/teklif/onay",
                                         dict({"ticket": ticket, "approve": True, "name": "Onay örneği"}, **body))

    def test_feature_flag_all_endpoints_off_and_audited(self):
        self.assertFalse(self.owner.boot()["settings"]["commercial_enabled"])
        self.assertEqual(self.manager.call("PATCH", "/api/settings", {"commercial_enabled": True})[0], 403)
        self.assertEqual(self.owner.call("PATCH", "/api/settings", {"commercial_enabled": 1})[0], 400)
        for method, path in (("GET", ROOT + "/stock"), ("POST", ROOT + "/materials"),
                             ("POST", ROOT + "/warehouses"), ("GET", ROOT + "/moves"),
                             ("GET", self.job_path(141)), ("POST", self.job_path(141)),
                             ("POST", QUOTE + "/unknown/convert"), ("GET", DEBTS),
                             ("POST", "/api/teklif"), ("POST", "/api/teklif/onay"), ("GET", "/teklif.html")):
            with self.subTest(path=path, method=method):
                for client in (self.guest, self.owner):
                    self.assertEqual(client.call(method, path, {} if method == "POST" else None)[0], 404)
        self.enable()
        self.assertTrue(self.manager.boot()["settings"]["commercial_enabled"])
        quote = self.quote()
        _, ticket = self.shared(quote["id"])
        self.ok(self.owner, "PATCH", "/api/settings", {"commercial_enabled": False})
        self.assertEqual(self.guest.call("POST", "/api/teklif", {"ticket": ticket})[0], 404)
        self.assertNotIn("balance", self.ok(self.owner, "GET", f"/api/projects/{self.pid}/profile"))
        with closing(db.connect(self.cfg.db_path)) as con:
            changes = [r["detail"] for r in con.execute("SELECT detail FROM audit WHERE action='settings'")]
            self.assertEqual(len([s for s in changes if "Ticari modüller" in s]), 2)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM quotes").fetchone()[0], 1)

    def test_stock_history_isolation_and_cost_snapshot(self):
        self.enable()
        field, other, lead = (self.client(u) for u in ("saha1", "saha2", "lider"))
        mid, unknown = self.material(critical=3000), self.material("Vida", None)
        field_store, lead_store = self.warehouse(field), self.warehouse(lead)
        self.assertEqual(self.warehouse(field), field_store)
        self.assertEqual(self.movement(mid, "in", 5000)[0], 200)
        self.assertEqual(self.movement(mid, "transfer", 3500, to_id=field_store)[0], 200)
        self.assertEqual(self.movement(mid, "transfer", 1000, to_id=lead_store)[0], 200)
        self.assertEqual(self.movement(mid, "out", 501)[0], 409)
        self.assertEqual(self.movement(mid, "transfer", 500, to_id="central")[0], 400)
        self.assertEqual(self.movement(unknown, "adjust", 2000)[0], 200)
        self.assertEqual(self.movement(unknown, "adjust", -1)[0], 409)
        self.assertEqual(self.movement(unknown, "adjust", 1200)[0], 200)
        self.assertEqual(self.movement(unknown, "out", 200)[0], 200)
        self.assertEqual(self.ok(self.manager, "GET", ROOT + "/stock?q=qr-451")["materials"][0]["id"], mid)
        self.assertEqual(self.manager.call("PATCH", ROOT + f"/materials/{unknown}", {"code": "qr-451"})[0], 409)
        stock = self.ok(field, "GET", ROOT + "/stock")
        item, = stock["materials"]
        self.assertEqual(stock["warehouses"], [])
        self.assertEqual(item["stock"], {field_store: 3500})
        self.assertNotIn("purchase", item)
        self.assertNotIn("sale", item)
        self.assertEqual(self.ok(other, "GET", ROOT + "/stock")["materials"], [])
        self.assertEqual(self.usage(field, 141, unknown, 1000)[0], 404)
        for actor in (field, lead):
            self.assertEqual(actor.call("GET", self.job_path(142))[0], 404)
            self.assertEqual(self.usage(actor, 142, mid, 1000)[0], 404)
            self.assertEqual(actor.call("GET", ROOT + "/moves")[0], 403)
            self.assertEqual(actor.call("POST", ROOT + "/moves", {})[0], 403)
        self.assertEqual(self.usage(field, 141, mid, 2500)[0], 200)
        self.assertEqual(self.usage(field, 141, mid, 1001)[0], 409)
        self.ok(self.manager, "PATCH", ROOT + f"/materials/{mid}", {"purchase": 700})
        self.assertEqual(self.usage(lead, 141, mid, 500)[0], 200)
        mine = self.ok(field, "GET", self.job_path(141))
        spent, = mine["usage"]
        self.assertEqual(spent["quantity"], 2500)
        self.assertNotIn("cost", mine)
        self.assertNotIn("cost", spent)
        manager = self.ok(self.manager, "GET", self.job_path(141))
        self.assertEqual(manager["cost"], 1253 + 350)
        self.assertEqual([m["unit_cost"] for m in manager["usage"]], [700, 501])
        history = self.ok(self.manager, "GET", ROOT + f"/moves?material={mid}")["moves"]
        self.assertEqual([r["kind"] for r in history], ["use", "use", "transfer", "transfer", "in"])
        self.assertTrue(all(r["actor"] and r["reason"] and r["created_at"] for r in history))
        self.assertEqual(self.usage(field, 141, mid, 1000)[0], 200)
        self.assertEqual(self.usage(field, 141, mid, 1)[0], 409)
        with closing(db.connect(self.cfg.db_path)) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM notices WHERE commercial_kind='stock'").fetchone()[0], 1)
            self.assertEqual(commercial.balance(con, mid), 1000)
            self.assertEqual(commercial.balance(con, unknown), 1000)
        self.assertIn("Kritik stok", json.dumps(self.ok(self.manager, "GET", "/api/notices"), ensure_ascii=False))
        self.assertNotIn("Kritik stok", json.dumps(self.ok(field, "GET", "/api/notices"), ensure_ascii=False))

    def test_parallel_stock_writes_cannot_overdraw(self):
        self.enable()
        mid = self.material()
        self.assertEqual(self.movement(mid, "in", 1000)[0], 200)
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(lambda _: self.movement(mid, "out", 750)[0], range(2)))
        self.assertEqual(sorted(outcomes), [200, 409])
        self.assertEqual(self.ok(self.manager, "GET", ROOT + "/stock")["materials"][0]["quantity"], 250)

    def test_quote_amounts_are_rounded_per_line_and_ignore_client_totals(self):
        self.enable()
        mid = self.material()
        lines = [
            {"kind": "material", "material_id": mid, "quantity": 500, "unit_price": 1, "vat_rate": 0},
            {"kind": "labor", "label": "A", "quantity": 1000, "unit_price": 201, "discount_rate": 5000, "vat_rate": 1},
            {"kind": "custom", "label": "B", "quantity": 1000, "unit_price": 5, "discount_rate": 1000, "vat_rate": 10},
            {"kind": "labor", "label": "C", "quantity": 1000, "unit_price": 3, "vat_rate": 20, "total": 999999},
        ]
        q = self.quote(lines, total=999999, currency="USD")
        self.assertEqual(q["currency"], "TRY")
        self.assertEqual(q["totals"], {"subtotal": 210, "discount": 102, "vat": 2, "total": 110})
        self.assertEqual([line["total"] for line in q["lines"]], [1, 101, 4, 4])
        self.assertTrue(all(type(v) is int for v in q["totals"].values()))
        path = f"{QUOTE}/{q['id']}"
        for invalid in ({"vat_rate": 8}, {"vat_rate": False}, {"quantity": 1.5},
                        {"unit_price": 1.0}, {"discount_rate": 10001}, {"discount_rate": -1}):
            with self.subTest(invalid=invalid):
                body = {"project_id": self.pid, "title": "Değişiklik", "valid_until": day(2),
                        "lines": [dict(lines[1], **invalid)]}
                self.assertEqual(self.manager.call("PATCH", path, body)[0], 400)
        self.assertEqual(self.ok(self.manager, "GET", path)["totals"], q["totals"])
        self.assertEqual(self.manager.call("POST", path + "/convert", {})[0], 409)

    def test_quote_link_allowlist_scope_token_rotation_and_approval(self):
        self.enable()
        self.ok(self.owner, "PATCH", f"/api/projects/{self.pid}", {"notes": "İç not örneği", "phone": "5550000000"})
        mid = self.material()
        quote = self.quote([{"kind": "material", "material_id": mid, "quantity": 1500, "vat_rate": 20}])
        qid = quote["id"]
        old, old_ticket = self.shared(qid, days=1)
        link, ticket = self.shared(qid)
        expiring, expires = self.shared(qid)
        other = self.quote(title="Başka teklif")
        second, _ = self.shared(other["id"])
        public = Client(f"http://127.0.0.1:{self.server.signature_port()}")
        for path in ("/teklif.html", "/teklif.js"):
            self.assertEqual(public.call("GET", path)[0], 200)
        for method, path in (("GET", ROOT + "/stock"), ("POST", "/api/login"), ("GET", QUOTE)):
            self.assertEqual(public.call(method, path)[0], 404)
        self.assertEqual(urlsplit(link["url"]).path, "/teklif.html")
        item = self.ok(public, "POST", "/api/teklif", {"ticket": ticket, "quote_id": other["id"]})
        self.assertEqual(set(item), {"title", "customer", "valid_until", "currency", "lines", "totals", "approved"})
        self.assertEqual(item["title"], quote["title"])
        self.assertNotIn("material_id", item["lines"][0])
        for leak in (mid, qid, self.pid, "5550000000", "İç not örneği", ticket):
            self.assertNotIn(leak, json.dumps(item, ensure_ascii=False))
        gone = public.call("POST", "/api/teklif", {"ticket": None})
        self.assertEqual(gone[0], 410)
        self.assertEqual(public.call("POST", "/api/teklif", {"ticket": second["id"] + "." + ticket.split(".")[1]}), gone)
        self.assertEqual(self.manager.call("DELETE", f"{QUOTE}/{qid}/links/{second['id']}")[0], 404)
        self.ok(self.manager, "DELETE", f"{QUOTE}/{qid}/links/{old['id']}")
        self.assertEqual(public.call("POST", "/api/teklif", {"ticket": old_ticket}), gone)
        with closing(db.connect(self.cfg.db_path)) as con:
            con.execute("UPDATE quote_links SET expires_at=? WHERE id=?", (db.now(), expiring["id"]))
            value = con.execute("SELECT token_hash FROM quote_links WHERE id=?", (link["id"],)).fetchone()[0]
            self.assertEqual(value, documents.digest(ticket.split(".")[1]))
            self.assertNotIn(ticket, json.dumps([tuple(r) for r in con.execute("SELECT * FROM audit")]))
        self.assertEqual(public.call("POST", "/api/teklif", {"ticket": expires}), gone)
        self.assertEqual(self.approve(old_ticket, client=public), gone)
        self.assertEqual(self.approve(ticket, client=public, approve=1)[0], 400)
        self.assertEqual(self.approve(ticket, client=public, name="  ")[0], 400)
        self.assertEqual(self.approve(ticket, client=public)[0], 200)
        self.assertEqual(self.approve(ticket, client=public, name="Başka ad")[0], 200)
        current = self.ok(self.manager, "GET", f"{QUOTE}/{qid}")
        self.assertEqual((current["status"], current["approved_by"]), ("approved", "Onay örneği"))
        approved = self.ok(public, "POST", "/api/teklif", {"ticket": ticket})
        self.assertTrue(approved["approved"])
        self.assertNotIn("Onay örneği", json.dumps(approved, ensure_ascii=False))

    def test_public_rate_limit_and_expired_quote(self):
        self.enable()
        qid = self.quote()["id"]
        _, ticket = self.shared(qid)
        with closing(db.connect(self.cfg.db_path)) as con:
            con.execute("UPDATE quotes SET valid_until=? WHERE id=?", (day(-1), qid))
        with mock.patch.object(api.time, "monotonic", return_value=6000):
            for attempt in range(30):
                path = "/api/teklif" if attempt % 2 else "/api/teklif/onay"
                self.assertEqual(self.guest.call("POST", path, {"ticket": ticket})[0], 410)
            self.assertEqual(self.guest.call("POST", "/api/teklif", {"ticket": ticket})[0], 429)
        self.assertEqual(self.ok(self.manager, "GET", f"{QUOTE}/{qid}")["status"], "expired")
        self.assertEqual(self.manager.call("POST", f"{QUOTE}/{qid}/links", {})[0], 409)

    def test_document_and_idempotent_quote_conversion_preserve_plan(self):
        self.enable()
        mid = self.material()
        q = self.quote([{"kind": "material", "material_id": mid, "quantity": 1500, "vat_rate": 10},
                        {"kind": "labor", "label": "Montaj", "quantity": 1000, "unit_price": 100, "vat_rate": 20}])
        path = f"{QUOTE}/{q['id']}"
        doc = self.ok(self.manager, "POST", path + "/document")
        self.assertRegex(doc["document"]["number"], r"^BL-\d{4}-\d{6}$")
        key = urlsplit(doc["document"]["url"]).fragment
        verify = lambda: self.guest.call("POST", "/api/dogrula", {"ticket": key})
        self.assertEqual(verify()[1]["status"], "Geçerli")
        edit = {"title": "Düzenlenen teklif", "project_id": self.pid, "valid_until": day(7), "lines": q["lines"]}
        self.ok(self.manager, "PATCH", path, edit)
        self.assertEqual(verify()[1]["status"], "Belge sonradan değişti")
        _, ticket = self.shared(q["id"])
        self.assertEqual(self.manager.call("PATCH", path, edit)[0], 409)
        self.assertEqual(self.approve(ticket)[0], 200)
        with ThreadPoolExecutor(max_workers=2) as pool:
            converted = list(pool.map(lambda _: self.ok(self.manager, "POST", path + "/convert", {}), range(2)))
        self.assertEqual(converted[0], converted[1])
        tid = converted[0]["id"]
        job = self.ok(self.manager, "GET", f"{ROOT}/tasks/{tid}/materials")
        self.assertEqual(job["plan"], q["lines"])
        self.assertEqual(job["cost"], 0)
        self.assertIn(tid, {t["id"] for t in self.manager.boot()["tasks"]})
        self.ok(self.owner, "DELETE", f"/api/tasks/{tid}")
        self.assertEqual(self.manager.call("GET", f"{ROOT}/tasks/{tid}/materials")[0], 404)
        self.assertIsNone(self.ok(self.manager, "GET", path)["task_id"])
        self.ok(self.owner, "DELETE", f"/api/trash/{tid}")
        self.assertEqual(self.manager.call("POST", path + "/convert", {})[0], 409)
        self.ok(self.owner, "PATCH", "/api/settings", {"commercial_enabled": False})
        self.assertEqual(verify()[0], 404)

    def test_payments_status_balance_filters_and_daily_reminders(self):
        self.enable()
        first = self.ok(self.manager, "POST", DEBTS, {"source": "task", "source_id": self.tasks[141]["id"],
                                                    "due": day(1), "amount": 1100, "label": "FT-1"})["id"]
        second = self.ok(self.manager, "POST", DEBTS, {"source": "task", "source_id": self.tasks[142]["id"],
                                                     "due": day(-1), "amount": 900, "label": "FT-2"})["id"]
        pay = {"amount": 300, "paid_on": day(), "method": "transfer", "note": "Kısmi ödeme"}
        one, two = f"{DEBTS}/{first}", f"{DEBTS}/{second}"
        self.assertEqual(self.ok(self.manager, "GET", one)["status"], "pending")
        self.assertEqual(self.ok(self.manager, "GET", two)["status"], "overdue")
        self.ok(self.manager, "POST", one + "/payments", pay)
        self.ok(self.manager, "POST", two + "/payments", pay)
        self.assertEqual(self.ok(self.manager, "GET", one)["status"], "partial")
        self.assertEqual(self.ok(self.manager, "GET", two)["status"], "overdue")
        self.assertEqual(self.manager.call("POST", one + "/payments", dict(pay, amount=801))[0], 400)
        self.assertEqual(self.manager.call("POST", one + "/payments", dict(pay, amount=300.0))[0], 400)
        profile = f"/api/projects/{self.pid}/profile"
        self.assertEqual(self.ok(self.manager, "GET", profile)["balance"], 1400)
        self.assertNotIn("balance", self.ok(self.client("lider"), "GET", profile))
        rows = self.ok(self.manager, "GET", f"{DEBTS}?status=overdue&customer={self.pid}&due_to={day()}")["receivables"]
        self.assertEqual([r["id"] for r in rows], [second])
        with closing(db.connect(self.cfg.db_path)) as con:
            self.assertTrue(commercial.scheduled_reminders(con, day()))
            self.assertFalse(commercial.scheduled_reminders(con, day()))
            self.assertEqual(con.execute("SELECT COUNT(*) FROM notices WHERE commercial_kind='receivable'").fetchone()[0], 2)
        self.ok(self.manager, "POST", one + "/payments", dict(pay, amount=800, method="card"))
        issued = self.ok(self.manager, "GET", one)
        self.assertEqual((issued["remaining"], issued["status"]), (0, "paid"))
        self.assertEqual([p["method"] for p in issued["payments"]], ["card", "transfer"])
        with closing(db.connect(self.cfg.db_path)) as con:
            self.assertTrue(commercial.scheduled_reminders(con, day(1)))
            self.assertEqual(con.execute("SELECT COUNT(*) FROM notices WHERE commercial_kind='receivable'").fetchone()[0], 3)
        self.assertEqual(self.ok(self.owner, "GET", profile)["balance"], 600)
        self.ok(self.owner, "PATCH", "/api/settings", {"commercial_enabled": False})
        self.assertNotIn("alacak", json.dumps(self.ok(self.manager, "GET", "/api/notices"), ensure_ascii=False))

    def test_quote_receivable_attaches_on_conversion_and_rejects_duplicate(self):
        self.enable()
        quote = self.quote()
        qid = quote["id"]
        data = {"source": "quote", "source_id": qid, "due": day(10), "amount": 1}
        self.assertEqual(self.manager.call("POST", DEBTS, data)[0], 409)
        _, ticket = self.shared(qid)
        self.assertEqual(self.approve(ticket)[0], 200)
        rid = self.ok(self.manager, "POST", DEBTS, data)["id"]
        task = self.ok(self.manager, "POST", f"{QUOTE}/{qid}/convert")
        r = self.ok(self.manager, "GET", f"{DEBTS}/{rid}")
        self.assertEqual((r["amount"], r["task_id"], r["job_no"]), (quote["totals"]["total"], task["id"], task["no"]))
        self.assertEqual(self.manager.call("POST", DEBTS, dict(data, source="task", source_id=task["id"]))[0], 409)


class TicariGocTest(unittest.TestCase):
    def test_version_12_data_migrates_without_enabling_modules(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Config(data_dir=tmp)
            with mock.patch.object(db, "SCHEMA_VERSION", 12):
                db.init(cfg.db_path)
                seed.seed_demo(cfg.db_path, cfg.data_dir)
            with closing(db.connect(cfg.db_path)) as con:
                task = tuple(con.execute("SELECT * FROM tasks WHERE no=141").fetchone())
                user_count = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                task_id, user_id = con.execute("SELECT id,assignee_id FROM tasks WHERE no=141").fetchone()
                con.execute("""INSERT INTO notices(id,title,message,due,require_ack,created_at,hold_task_id,hold_day)
                    VALUES ('once','Hatırlatma','Örnek',0,0,?,?,?)""", (db.now(), task_id, day()))
                con.execute("INSERT INTO recipients(notice_id,user_id) VALUES ('once',?)", (user_id,))
                db.set_setting(con, "auto_rule", "0")
            db.init(cfg.db_path)
            db.init(cfg.db_path)
            with closing(db.connect(cfg.db_path)) as con:
                self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 13)
                self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])
                self.assertEqual(tuple(con.execute("SELECT * FROM tasks WHERE no=141").fetchone()), task)
                self.assertEqual(con.execute("SELECT COUNT(*) FROM users").fetchone()[0], user_count)
                self.assertEqual(db.setting(con, "auto_rule"), "0")
                self.assertFalse(commercial.enabled(con))
                self.assertEqual(tuple(con.execute(
                    "SELECT hold_task_id,hold_day,commercial_kind FROM notices WHERE id='once'").fetchone()),
                    (task_id, day(), None))
                self.assertEqual(con.execute("SELECT user_id FROM recipients WHERE notice_id='once'").fetchone()[0], user_id)
                self.assertEqual(tuple(con.execute("SELECT id,user_id FROM warehouses").fetchone()), ("central", None))
                for table in ("materials", "stock_moves", "quotes", "quote_lines", "quote_links",
                              "task_cost_plan", "receivables", "payments"):
                    self.assertEqual(con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], 0)
