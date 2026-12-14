"""API uç noktaları. Her fonksiyon (req) alır, dict döner ya da ApiError fırlatır."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets as random_secrets
import shutil
import sqlite3
import tempfile
import threading
import time
import zipfile
from datetime import date, datetime, timedelta, timezone

from . import __version__, ai_review, audit, auth, backups, commercial, db, documents, geo, images, perms, reports, secrets, signing, tunnel

STATUSES = ("open", "progress", "hold", "review", "done")
STATUS_NAMES = {"open": "Açık", "progress": "Devam ediyor", "hold": "Beklemede",
                "review": "Onay bekliyor", "done": "Tamamlandı"}
HOLD_REASONS = {"material": "Malzeme", "spare_part": "Yedek parça", "customer": "Müşteri",
                "weather": "Hava koşulları", "other_team": "Başka ekip",
                "manager_approval": "Yönetici onayı", "other": "Diğer"}
TYPES = {"before": "önce", "progress": "süreç", "after": "sonra", "issue": "sorun"}
RATING_FIELDS = ("service", "staff", "timeliness", "overall")
RATING_LABELS = dict(zip(RATING_FIELDS, ("Hizmet", "Personel", "Zamanında teslim", "Genel deneyim")))
LOCATION_FIELDS = {"parent_id": "Üst lokasyon", "kind": "Tür", "name": "Ad", "address": "Adres",
                   "lat": "Enlem", "lng": "Boylam", "notes": "Notlar"}
ROUTES: list[tuple[str, re.Pattern, object, bool]] = []


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, extra: dict | None = None):
        super().__init__(message)
        self.status, self.code, self.message, self.extra = status, code, message, extra or {}

    @classmethod
    def formatted(cls, status, code, message_key, /, *, labels=(), **values):
        display = {key: ", ".join(value) if isinstance(value, list) else value for key, value in values.items()}
        return cls(status, code, message_key.format(**display), {
            "message_key": message_key, "message_vars": values, "message_labels": labels,
        })


def route(method: str, pattern: str, auth_required: bool = True):
    def deco(fn):
        ROUTES.append((method, re.compile("^" + pattern + "$"), fn, auth_required))
        return fn
    return deco


# ---------- yardımcılar ----------

def wo(no: int) -> str:
    return f"İE-{no:04d}"


def need_manager(req):
    """Sahip ya da yönetici."""
    if not perms.is_admin(req.user):
        raise ApiError(403, "forbidden", "Bu işlem için yönetici yetkisi gerekiyor.")


def need_owner(req):
    if not perms.is_owner(req.user):
        raise ApiError(403, "forbidden", "Bu işlem yalnızca sahip hesabına açık.")


THEMES = ("", "auto", "sade", "gece", "saha", "okyanus", "orman")
PALETTES_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "palettes.json")


def load_palettes() -> list[dict]:
    """Simge paletleri tek kaynaktan (web/palettes.json) okunur; istemci de aynı dosyayı kullanır."""
    with open(PALETTES_PATH, encoding="utf-8") as f:
        return json.load(f)["palettes"]


PALETTES = load_palettes()
PALETTE_IDS = frozenset(p["id"] for p in PALETTES)
SKILL_ICONS = tuple(i for p in PALETTES for i in p["icons"])
BG_SETTINGS = ("bg_enabled", "bg_choice", "bg_upload")
BG_NAMES = {"bg_enabled": "Meslek arka planları", "bg_choice": "Kişiler arka planı değiştirebilir",
            "bg_upload": "Kendi fotoğrafını arka plan yapma"}
RIGHT_NAMES = {"due": "Son tarih", "priority": "Öncelik", "review": "Onay ve kapatma", "delete": "İş silme"}
HEX_RE = re.compile(r"#[0-9A-Fa-f]{6}")


def text_field(body: dict, key: str, required=True, max_len=500) -> str:
    v = body.get(key)
    if v is None or (isinstance(v, str) and not v.strip()):
        if required:
            raise ApiError.formatted(400, "missing_field", "'{key}' alanı gerekli.",
                                     key=key)
        return ""
    if not isinstance(v, str):
        raise ApiError.formatted(400, "bad_field", "'{key}' metin olmalı.",
                                 key=key)
    v = v.strip()
    if len(v) > max_len:
        raise ApiError.formatted(400, "too_long", "'{key}' en fazla {n} karakter olabilir.",
                                 key=key, n=max_len)
    return v


def password_field(body: dict, key: str = "password") -> str:
    """Parola alanı; metin değilse (sayı, liste…) boş sayılır ki doğrulama 500 yerine 400/401 dönsün."""
    v = body.get(key)
    return v if isinstance(v, str) else ""


def get_task(req, task_id: str, for_write=False):
    t = req.con.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if not t or not perms.can_see_task(req.con, req.user, t):
        raise ApiError(404, "not_found", "İş bulunamadı.")
    if for_write and not perms.can_write_task(req.con, req.user, t):
        raise ApiError(403, "forbidden", "Bu iş sana atanmamış. Önce işi üstlen.")
    return t


def skill_or_none(con, sid):
    if sid in (None, ""):
        return None
    if not isinstance(sid, str) or not con.execute("SELECT 1 FROM skills WHERE id = ?", (sid,)).fetchone():
        raise ApiError(400, "bad_skill", "Yetenek bulunamadı.")
    return sid


def log(con, task_id: str, by: str, text: str):
    con.execute("INSERT INTO activity(task_id, by_id, text, created_at) VALUES (?, ?, ?, ?)",
                (task_id, by, text, db.now()))


def touch(con, task_id: str):
    con.execute("UPDATE tasks SET updated_at = ?, version = version + 1 WHERE id = ?", (db.now(), task_id))


def valid_date(s) -> str:
    try:
        return date.fromisoformat(str(s)).isoformat()
    except ValueError:
        raise ApiError(400, "bad_date", "Tarih YYYY-AA-GG biçiminde olmalı.")


def user_name(con, uid: str | None) -> str:
    if not uid:
        return "Atanmamış"
    r = con.execute("SELECT name FROM users WHERE id = ?", (uid,)).fetchone()
    return r["name"] if r else "?"


def user_label(u) -> str:
    """İşlem geçmişi için kişi adı; kişi sonradan değişse de kayıt okunur kalsın diye o anki ad yazılır."""
    try:
        return f"{u['name']} ({u['username']})"
    except (IndexError, KeyError):
        return u["name"]


def lead_name(con, uid) -> str:
    return user_name(con, uid) if uid else "Yok"


def skill_names(con, uid) -> list[str]:
    return [r[0] for r in con.execute(
        "SELECT s.name FROM user_skills us JOIN skills s ON s.id = us.skill_id WHERE us.user_id = ? ORDER BY s.sort, s.name",
        (uid,))]


def task_label(t) -> str:
    return f"{wo(t['no'])} · {t['title']}"


def run_automation(con, task_id: str) -> dict:
    """'Sonra' fotoğrafı geldiğinde işi onaya taşır; koşul tutmazsa nedenini söyler."""
    t = con.execute("SELECT status, required_photos FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if db.setting(con, "auto_rule", "1") != "1" or t["status"] not in ("open", "progress"):
        return {"moved": False, "message": None}
    has_before = con.execute(
        "SELECT 1 FROM task_photos WHERE task_id = ? AND type = 'before' LIMIT 1", (task_id,)).fetchone()
    if not has_before:
        return {"moved": False, "message": "Önce fotoğrafı olmadığı için iş onaya taşınmadı."}
    missing = con.execute(
        "SELECT COUNT(*) FROM checklist WHERE task_id = ? AND require_proof = 1 AND (done = 0 OR proof_photo_id IS NULL)",
        (task_id,)).fetchone()[0]
    if missing:
        key = "{n} zorunlu kontrol maddesi kanıtsız; iş onaya taşınmadı."
        return {"moved": False, "message": key.format(n=missing),
                "message_key": key, "message_vars": {"n": missing}}
    if missing_required_photos(con, task_id, t["required_photos"]):
        return {"moved": False, "message": "Şablondaki zorunlu fotoğraflar eksik; iş onaya taşınmadı."}
    con.execute("UPDATE tasks SET status = 'review', hold_reason='', hold_note='', remind_on=NULL, rejected_reason = NULL WHERE id = ?", (task_id,))
    log(con, task_id, "sys", "Otomasyon: “Onay bekliyor”a taşındı")
    return {"moved": True, "message": "Otomasyon: iş “Onay bekliyor”a taşındı."}


# ---------- sağlık ve oturum ----------

@route("GET", "/api/health", auth_required=False)
def health(req):
    return {"status": "ok", "version": __version__, "needs_setup": needs_setup(req.con),
            "pillow": images.HAVE_PIL}


# ---------- ilk kurulum ----------
# Boş veritabanında kimse giriş yapamaz. Sunucu başlarken Termux ekranına (ve veri klasöründeki
# kurulum-kodu.txt dosyasına) tek kullanımlık bir kod yazar; ilk yönetici bu kodla açılır.
# Kod veritabanında yalnızca özet (SHA-256) olarak durur; 5 hatalı denemede geçersiz olur.
SETUP_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
SETUP_MAX_FAILS = 5


def needs_setup(con) -> bool:
    return con.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0


def _code_hash(code: str) -> str:
    return hashlib.sha256(code.strip().upper().replace("-", "").replace(" ", "").encode()).hexdigest()


def new_setup_code(con) -> str:
    import secrets as _rnd
    raw = "".join(_rnd.choice(SETUP_ALPHABET) for _ in range(8))
    with db.tx(con):
        db.set_setting(con, "setup_code", _code_hash(raw))
        db.set_setting(con, "setup_fails", "0")
    return raw[:4] + "-" + raw[4:]


def setup_code_file(cfg) -> str:
    return os.path.join(cfg.data_dir, "kurulum-kodu.txt")


@route("POST", "/api/setup", auth_required=False)
def first_setup(req):
    con = req.con
    if not needs_setup(con):
        raise ApiError(409, "already_setup", "Kurulum zaten yapılmış. Giriş ekranını kullan.")
    body = req.json()
    stored = db.setting(con, "setup_code", "")
    fails = int(db.setting(con, "setup_fails", "0") or 0)
    if not stored or fails >= SETUP_MAX_FAILS:
        raise ApiError(423, "setup_locked", "Kurulum kodu geçersiz oldu. Termux'ta FotoTakip'i yeniden başlat; yeni kod ekrana yazılır.")
    if not hmac.compare_digest(_code_hash(str(body.get("code") or "")), stored):
        with db.tx(con):
            db.set_setting(con, "setup_fails", str(fails + 1))
        left = SETUP_MAX_FAILS - fails - 1
        if left:
            raise ApiError.formatted(403, "bad_setup_code", "Kurulum kodu hatalı. Kalan deneme: {n}.", n=left)
        raise ApiError(403, "bad_setup_code", "Kurulum kodu hatalı ve artık geçersiz. FotoTakip'i yeniden başlat.")
    name = text_field(body, "name", max_len=80)
    username = text_field(body, "username", max_len=32).lower()
    if not re.fullmatch(r"[a-z0-9._-]{3,32}", username):
        raise ApiError(400, "bad_username", "Kullanıcı adı 3-32 karakter: küçük harf, rakam, nokta, tire.")
    password = password_field(body)
    if len(password) < 8:
        raise ApiError(400, "weak_password", "Yönetici parolası en az 8 karakter olmalı.")
    if password.lower() in (DEMO_PASSWORD, username, "12345678", "password", "parola123"):
        raise ApiError(400, "weak_password", "Bu parola kolay tahmin edilir; başka bir parola seç.")
    uid = db.new_id()
    with db.tx(con):
        if not needs_setup(con):  # aynı anda iki kurulum isteği
            raise ApiError(409, "already_setup", "Kurulum zaten yapılmış.")
        con.execute("INSERT INTO users(id, username, name, short, role, pw_hash, created_at) VALUES (?,?,?,?,?,?,?)",
                    (uid, username, name, auth.initials(name), "owner", auth.hash_password(password), db.now()))
        con.execute("DELETE FROM settings WHERE key IN ('setup_code', 'setup_fails')")
        audit.record(con, uid, "setup", f"user:{uid}", f"{name} ({username})", [("Rol", None, perms.ROLE_NAMES["owner"])])
    try:
        os.remove(setup_code_file(req.cfg))
    except OSError:
        pass
    token = auth.create_session(con, uid)
    req.set_cookie = token
    req.publish({"type": "users"})
    row = con.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    return {"token": token, "user": {k: row[k] for k in ("id", "username", "name", "short", "role")}}


# İnternete açıldığında parola denemesini yavaşlatır: kullanıcı başına 10 dakikada 5 hatalı deneme.
MAX_FAILS, LOCK_SECONDS = 5, 600
_FAILS: dict[str, list[float]] = {}
_FAIL_LOCK = threading.Lock()


@route("POST", "/api/login", auth_required=False)
def login(req):
    body = req.json()
    username = text_field(body, "username", max_len=64)
    password = password_field(body)
    key = username.lower()
    now = time.monotonic()
    with _FAIL_LOCK:
        recent = [t for t in _FAILS.get(key, []) if now - t < LOCK_SECONDS]
        _FAILS[key] = recent
    if len(recent) >= MAX_FAILS:
        wait = int(LOCK_SECONDS - (now - recent[0])) // 60 + 1
        raise ApiError.formatted(429, "too_many_attempts", "Çok fazla hatalı deneme. {n} dakika sonra tekrar dene.", n=wait)
    row = req.con.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    if not row or not auth.verify_password(password, row["pw_hash"]):
        with _FAIL_LOCK:
            _FAILS.setdefault(key, []).append(now)
            locked = len(_FAILS[key]) >= MAX_FAILS
        if locked or audit.allow_noise():
            with db.tx(req.con):
                audit.record(req.con, None, "login_locked" if locked else "login_failed",
                             f"user:{row['id']}" if row else "", key[:32] if row else f"{key[:32]} (kayıtlı değil)")
        raise ApiError(401, "bad_credentials", "Kullanıcı adı veya parola hatalı.")
    with _FAIL_LOCK:
        _FAILS.pop(key, None)
    if not row["active"]:
        with db.tx(req.con):
            audit.record(req.con, None, "login_failed", f"user:{row['id']}", user_label(row), reason="Pasif hesap")
        raise ApiError(403, "account_disabled", "Bu hesap pasif. Yöneticine başvur.")
    token = auth.create_session(req.con, row["id"])
    req.set_cookie = token
    return {"token": token, "user": {k: row[k] for k in ("id", "username", "name", "short", "role")}}


def session_id(token):
    return hashlib.sha256(token.encode()).hexdigest()[:32]


@route("GET", "/api/me/sessions")
def my_sessions(req):
    rows = req.con.execute(
        "SELECT token,created_at,expires_at FROM sessions WHERE user_id=? AND expires_at>? ORDER BY created_at DESC",
        (req.user["id"], db.now()))
    return {"sessions": [{"id": session_id(r["token"]), "current": r["token"] == req.token,
                          "created": r["created_at"], "expires": r["expires_at"]} for r in rows]}


@route("POST", "/api/me/sessions/revoke")
def revoke_session(req):
    target = text_field(req.json(), "id", max_len=32)
    with db.tx(req.con):
        uid = req.user["id"]
        if target == "others":
            req.con.execute("DELETE FROM sessions WHERE user_id=? AND token<>?", (uid, req.token))
        else:
            rows = req.con.execute("SELECT token FROM sessions WHERE user_id=? AND token<>? AND expires_at>?",
                                   (uid, req.token, db.now()))
            token = next((r[0] for r in rows if session_id(r[0]) == target), None)
            if not token:
                raise ApiError(404, "missing", "Oturum bulunamadı.")
            req.con.execute("DELETE FROM sessions WHERE user_id=? AND token=?", (uid, token))
        audit.record(req.con, uid, "sessions_revoked", f"user:{uid}", user_label(req.user),
                     [("Oturum", None, "Diğer tüm oturumlar" if target == "others" else "Bir oturum")])
    return {"ok": True}


@route("POST", "/api/logout")
def logout(req):
    auth.delete_session(req.con, req.token)
    req.set_cookie = ""
    return {"ok": True}


@route("PATCH", "/api/me/password")
def change_password(req):
    body = req.json()
    row = req.con.execute("SELECT pw_hash FROM users WHERE id = ?", (req.user["id"],)).fetchone()
    if not auth.verify_password(password_field(body, "old"), row["pw_hash"]):
        raise ApiError(400, "bad_credentials", "Mevcut parola hatalı.")
    new = password_field(body, "new")
    if len(new) < 8:
        raise ApiError(400, "weak_password", "Yeni parola en az 8 karakter olmalı.")
    with db.tx(req.con):
        req.con.execute("UPDATE users SET pw_hash = ? WHERE id = ?", (auth.hash_password(new), req.user["id"]))
        req.con.execute("DELETE FROM sessions WHERE user_id = ? AND token != ?", (req.user["id"], req.token))
        audit.record(req.con, req.user["id"], "password_changed", f"user:{req.user['id']}", user_label(req.user),
                     [("Parola", audit.SECRET, audit.SECRET), ("Diğer oturumlar", None, "Kapatıldı")])
    return {"ok": True}


# Duyuru tarihi UTC saniyesidir. Bekleyen içerik alıcı cihazına gönderilmez.
def notice_targets(con, actor):
    return {r["id"]: r["name"] for r in con.execute(
        "SELECT id, name, role, lead_id FROM users WHERE active=1 ORDER BY name")
        if perms.can_notify(actor, r)}


def inbox_notices(con, user, nid=None):
    rows = con.execute("""SELECT n.id, n.sender, n.title, n.message, n.due, n.require_ack, n.created_at,
            r.delivered, r.opened, r.confirmed, COALESCE(u.name, 'Sistem') AS name,
            u.role, u.active, t.id AS task_id, t.assignee_id, t.created_by, t.deleted_at,
            run.notice_id AS report_id, n.hold_task_id, n.commercial_kind,
            a.role AS assignee_role, a.lead_id
        FROM recipients r JOIN notices n ON n.id=r.notice_id LEFT JOIN users u ON n.sender=u.id
        LEFT JOIN share_links s ON s.id=n.rating_id LEFT JOIN tasks t ON t.id=COALESCE(n.hold_task_id,s.task_id)
        LEFT JOIN users a ON a.id=t.assignee_id
        LEFT JOIN report_runs run ON run.notice_id=n.id
        WHERE r.user_id=? AND n.due<=? AND (? IS NULL OR n.id=?) ORDER BY n.due DESC""",
        (user["id"], int(time.time()), nid, nid))
    for r in rows:
        if r["commercial_kind"]:
            if not perms.is_admin(user) or not commercial.enabled(con):
                continue
        elif r["report_id"]:
            if not perms.is_admin(user) or r["sender"] != user["id"]:
                continue
        elif r["hold_task_id"]:
            if not perms.can_see_task(con, user, r):
                continue
        elif r["sender"] is not None:
            if not r["active"] or not perms.can_notify({"role": r["role"], "id": r["sender"]}, user):
                continue
        else:
            assignee = ({"id": r["assignee_id"], "role": r["assignee_role"], "lead_id": r["lead_id"]}
                        if r["assignee_role"] else None)
            if not r["task_id"] or not perms.can_receive_rating_notice(con, user, r, assignee):
                continue
        item = {key: r[key] for key in ("id", "sender", "title", "message", "due", "require_ack", "created_at",
                                      "delivered", "opened", "confirmed", "name", "role", "active")}
        if r["task_id"]:
            item["task_id"] = r["task_id"]
        if r["report_id"]:
            item.update(name="Sistem", sender=None, role=None, report_id=r["report_id"])
        yield item


@route("GET", "/api/notices")
def notices(req):
    con, uid = req.con, req.user["id"]
    now = int(time.time())
    targets = notice_targets(con, req.user)
    inbox = list(inbox_notices(con, req.user))
    sent = []
    if req.user["role"] != "field":
        for r in con.execute("""SELECT id,sender,title,message,due,require_ack,created_at
                              FROM notices n WHERE sender=? AND NOT EXISTS
                              (SELECT 1 FROM report_runs r WHERE r.notice_id=n.id) ORDER BY due DESC""", (uid,)):
            people = [dict(p) for p in con.execute(
                "SELECT user_id,delivered,opened,confirmed FROM recipients WHERE notice_id=?", (r["id"],))
                if p["user_id"] in targets]
            sent.append({**dict(r), "people": people, "pending": r["due"] > now})
    return {"targets": targets, "inbox": inbox, "sent": sent}


@route("POST", "/api/notices")
def send_notice(req):
    b = req.json()
    title = text_field(b, "title", max_len=100)
    message = text_field(b, "message", max_len=3000)
    ids = b.get("users")
    due = b.get("due")
    now = int(time.time())
    if due is not None and (type(due) is not int or not now-60 <= due <= now+366*86400):
        raise ApiError(400, "bad_date", "Gönderim zamanı önümüzdeki bir yıl içinde olmalı.")
    with db.tx(req.con):
        targets = notice_targets(req.con, req.user)
        if not isinstance(ids, list) or not ids or not all(isinstance(i, str) and i in targets for i in ids):
            raise ApiError(403, "audience", "Yalnızca yetkin olan aktif alıcıları seç.")
        nid = db.new_id()
        if b.get("replace"):
            remove_pending(req, text_field(b, "replace"))
        req.con.execute("INSERT INTO notices(id,sender,title,message,due,require_ack,created_at) VALUES (?,?,?,?,?,?,?)", (
            nid, req.user["id"], title, message, due or now, int(b.get("ack") is True), db.now()))
        req.con.executemany("INSERT INTO recipients(notice_id,user_id) VALUES (?,?)",
                            [(nid, i) for i in set(ids)])
    req.publish({"type": "refresh"})
    return {"id": nid}


def remove_pending(req, nid):
    cur = req.con.execute("""DELETE FROM notices WHERE id=? AND sender=? AND due>? AND NOT EXISTS
        (SELECT 1 FROM report_runs WHERE notice_id=notices.id)""",
                          (nid, req.user["id"], int(time.time())))
    if not cur.rowcount:
        raise ApiError(404, "not_found", "Planlanmış duyuru bulunamadı.")


@route("POST", "/api/notices/action")
def notice_action(req):
    b = req.json()
    nid, action = text_field(b, "id"), text_field(b, "action")
    with db.tx(req.con):
        if action == "cancel":
            remove_pending(req, nid)
        else:
            r = next(inbox_notices(req.con, req.user, nid), None)
            if not r:
                raise ApiError(404, "not_found", "Duyuru bulunamadı.")
            if action not in ("deliver", "open", "confirm") or (action == "confirm" and not r["require_ack"]):
                raise ApiError(400, "action", "Geçersiz işlem.")
            now = db.now()
            req.con.execute("""UPDATE recipients SET delivered=COALESCE(delivered,?),
                opened=COALESCE(opened,?), confirmed=COALESCE(confirmed,?)
                WHERE notice_id=? AND user_id=?""", (now, now if action != "deliver" else None,
                now if action == "confirm" else None, nid, req.user["id"]))
    return {"ok": True}


@route("POST", "/api/me/availability")
def availability(req):
    state = req.json().get("state")
    if state not in ("available", "working", "break", "travel", "busy", "leave", "off"):
        raise ApiError(400, "state", "Geçersiz çalışma durumu.")
    with db.tx(req.con):
        req.con.execute("UPDATE users SET availability=? WHERE id=?", (state, req.user["id"]))
    req.publish({"type": "refresh"})
    return {"ok": True}


# ---------- toplu veri ----------

@route("GET", "/api/bootstrap")
def bootstrap(req):
    con, user = req.con, req.user
    where, params = perms.task_filter(con, user)
    rows = con.execute(f"""SELECT t.*, l.name AS location_name, l.lat AS location_lat, l.lng AS location_lng
        FROM tasks t LEFT JOIN locations l ON l.id=t.location_id WHERE {where} ORDER BY t.no""", params).fetchall()
    vis_p = perms.visible_project_ids(con, user)
    projects = [dict(r) for r in con.execute("SELECT * FROM projects ORDER BY created_at") if vis_p is None or r["id"] in vis_p]
    locations = [dict(r) for r in con.execute("SELECT id,project_id,parent_id,kind,name FROM locations")
                 if vis_p is None or r["project_id"] in vis_p]
    users = visible_users(con, user, [r["id"] for r in rows])
    skills = [dict(r) for r in con.execute("SELECT * FROM skills ORDER BY sort, name")]
    tasks = {r["id"]: {**dict(r), "no_label": wo(r["no"]), "photos": [], "comments": [], "checklist": [],
                       "activity": [], "signature": None, "ratings": []} for r in rows}
    for item in tasks.values():
        if item["parent_id"] not in tasks:
            item["parent_id"] = None
        item.pop("planner", None)
        item.pop("trash_root_id", None)
        item["required_photos"] = json.loads(item["required_photos"])
    ids = list(tasks)
    photos: dict = {}
    if ids:
        marks = ",".join("?" * len(ids))
        for r in con.execute(f"SELECT * FROM task_photos WHERE task_id IN ({marks}) ORDER BY created_at", ids):
            tasks[r["task_id"]]["photos"].append({"pid": r["photo_id"], "type": r["type"]})
            photos[r["photo_id"]] = None
        for r in con.execute(f"SELECT * FROM comments WHERE task_id IN ({marks}) ORDER BY created_at", ids):
            tasks[r["task_id"]]["comments"].append({"id": r["id"], "by": r["by_id"], "text": r["text"], "at": r["created_at"]})
        for r in con.execute(f"SELECT * FROM checklist WHERE task_id IN ({marks}) ORDER BY sort, rowid", ids):
            tasks[r["task_id"]]["checklist"].append({"id": r["id"], "text": r["text"], "done": bool(r["done"]),
                                                     "require_proof": bool(r["require_proof"]), "proof": r["proof_photo_id"]})
            if r["proof_photo_id"]:
                photos[r["proof_photo_id"]] = None
        for r in con.execute(f"SELECT * FROM activity WHERE task_id IN ({marks}) ORDER BY id", ids):
            tasks[r["task_id"]]["activity"].append({"by": r["by_id"], "text": r["text"], "at": r["created_at"]})
        for r in con.execute(f"SELECT task_id, signer, created_at FROM signatures WHERE task_id IN ({marks})", ids):
            tasks[r["task_id"]]["signature"] = {"signer": r["signer"], "at": r["created_at"]}
        for r in con.execute(f"""SELECT s.task_id, r.service, r.staff, r.timeliness, r.overall, r.comment, r.updated_at
                FROM satisfaction r JOIN share_links s ON s.id=r.share_id
                WHERE s.task_id IN ({marks}) ORDER BY r.updated_at DESC, r.share_id""", ids):
            tasks[r["task_id"]]["ratings"].append(rating_data(r))
    if photos:
        pids = list(photos)
        marks = ",".join("?" * len(pids))
        for r in con.execute(f"SELECT id, mime, width, height, taken_at, lat, lng, gps_source, gps_accuracy, address, uploaded_by FROM photos WHERE id IN ({marks})", pids):
            photos[r["id"]] = {**dict(r), "annotations": []}
        for r in con.execute(f"SELECT * FROM annotations WHERE photo_id IN ({marks}) ORDER BY created_at", pids):
            photos[r["photo_id"]]["annotations"].append({"id": r["id"], "x": r["x"], "y": r["y"], "text": r["text"], "by": r["by_id"]})
        for r in con.execute(f"SELECT * FROM ai_reviews WHERE photo_id IN ({marks})", pids):
            photos[r["photo_id"]]["ai"] = {**json.loads(r["result"]), "by": r["by_id"], "at": r["created_at"]}
    my_skills = [r[0] for r in con.execute(
        "SELECT us.skill_id FROM user_skills us JOIN skills s ON s.id = us.skill_id WHERE us.user_id = ? ORDER BY s.sort, s.name",
        (user["id"],))]
    me = {**user, "skills": my_skills, "perms": {"admin": perms.is_admin(user), "owner": perms.is_owner(user), "lead": user["role"] == "lead",
                            "customers": perms.can_manage_customers(user), "roles": list(perms.creatable_roles(user)),
                            "trash": perms.is_admin(user) and perms.can_use_trash(con, user),
                            "audit": perms.is_owner(user)}}
    return {"me": me, "users": users, "projects": projects, "locations": locations,
            "skills": skills, "tasks": list(tasks.values()), "photos": photos, "hold_reasons": HOLD_REASONS,
            "task_templates": template_rows(con) if perms.can_manage_customers(user) else [],
            "settings": {"task_rights": perms.task_matrix(con), "auto_rule": db.setting(con, "auto_rule", "1") == "1",
                         "ai_enabled": db.setting(con, "ai_enabled", "0") == "1", "trash_days": trash_days(con),
                         "commercial_enabled": commercial.enabled(con),
                         **{k: db.setting(con, k, "1") == "1" for k in BG_SETTINGS}},
            "server_time": db.now(), "version": __version__}


def visible_users(con, user, task_ids: list[str]) -> list[dict]:
    """Rol ve izolasyona göre kullanıcı listesi. Teknisyen yalnızca işlerinde adı geçenleri görür."""
    vis = perms.visible_user_ids(con, user, task_ids)
    admin = perms.is_admin(user)
    team = perms.team_ids(con, user)
    skills: dict[str, list[str]] = {}
    for r in con.execute("SELECT user_id, skill_id FROM user_skills"):
        skills.setdefault(r[0], []).append(r[1])
    last = {r[0]: r[1] for r in con.execute("SELECT user_id, MAX(created_at) FROM sessions GROUP BY user_id")} if admin else {}
    out = []
    for r in con.execute("SELECT * FROM users ORDER BY name"):
        if vis is not None and r["id"] not in vis:
            continue
        u = {k: r[k] for k in ("id", "name", "short", "role", "lead_id")}
        u["active"] = bool(r["active"])
        if admin or r["id"] in team:
            u["availability"] = r["availability"]
        if admin or r["id"] in team:  # ayrıntılar: yönetici herkesi, ekip lideri kendi ekibini görür
            u.update(username=r["username"], phone=r["phone"], skills=skills.get(r["id"], []))
        if admin:
            u.update(created_at=r["created_at"], last_seen=last.get(r["id"]))
        out.append(u)
    return out


@route("GET", "/api/search")
def search(req):
    q = (req.query.get("q") or "").strip()
    if len(q) < 2:
        return {"ids": []}
    like = f"%{q}%"
    req.con.create_function("tr_key", 1, tr_key)
    rows = req.con.execute(
        """SELECT DISTINCT t.id, t.assignee_id, t.created_by, t.deleted_at FROM tasks t
           LEFT JOIN comments c ON c.task_id = t.id
           LEFT JOIN task_photos tp ON tp.task_id = t.id
           LEFT JOIN annotations a ON a.photo_id = tp.photo_id
           LEFT JOIN locations l ON l.id = t.location_id
           WHERE t.title LIKE ? OR ('İE-' || printf('%04d', t.no)) LIKE ? OR c.text LIKE ? OR a.text LIKE ?
                 OR INSTR(tr_key(COALESCE(l.name, '')), ?) > 0""",
        (like, like, like, like, tr_key(q))).fetchall()
    return {"ids": [r["id"] for r in rows if perms.can_see_task(req.con, req.user, r)]}


# ---------- kullanıcılar ve projeler ----------

def _lead_or_none(con, lead_id, self_id=None):
    if lead_id in (None, ""):
        return None
    row = con.execute("SELECT role, active FROM users WHERE id = ?", (lead_id,)).fetchone()
    if not row or row["role"] != "lead" or lead_id == self_id:
        raise ApiError(400, "bad_lead", "Ekip lideri olarak yalnızca 'Ekip lideri' rolündeki biri seçilebilir.")
    return lead_id


def _set_skills(con, uid, skill_ids):
    if not isinstance(skill_ids, list):
        raise ApiError(400, "bad_skill", "Yetenekler liste olmalı.")
    con.execute("DELETE FROM user_skills WHERE user_id = ?", (uid,))
    for sid in dict.fromkeys(skill_ids):
        skill_or_none(con, sid)
        con.execute("INSERT INTO user_skills(user_id, skill_id) VALUES (?, ?)", (uid, sid))


@route("POST", "/api/users")
def create_user(req):
    body, con = req.json(), req.con
    role = body.get("role", "field")
    allowed = perms.creatable_roles(req.user)
    if not allowed:
        raise ApiError(403, "forbidden", "Kişi eklemek için yönetici yetkisi gerekiyor.")
    if role not in allowed:
        raise ApiError(403, "bad_role", "Bu rolde kişi ekleme yetkin yok.")
    username = text_field(body, "username", max_len=32).lower()
    if not re.fullmatch(r"[a-z0-9._-]{3,32}", username):
        raise ApiError(400, "bad_username", "Kullanıcı adı 3-32 karakter: küçük harf, rakam, nokta, tire.")
    name = text_field(body, "name", max_len=80)
    password = password_field(body)
    if len(password) < 8:
        raise ApiError(400, "weak_password", "Parola en az 8 karakter olmalı.")
    uid = db.new_id()
    try:
        with db.tx(con):
            lead = _lead_or_none(con, body.get("lead_id")) if role == "field" else None
            con.execute("""INSERT INTO users(id, username, name, short, role, pw_hash, created_at, lead_id, phone)
                           VALUES (?,?,?,?,?,?,?,?,?)""",
                        (uid, username, name, auth.initials(name), role, auth.hash_password(password), db.now(), lead,
                         text_field(body, "phone", False, 40)))
            if body.get("skills"):
                _set_skills(con, uid, body["skills"])
            audit.record(con, req.user["id"], "user_created", f"user:{uid}", f"{name} ({username})",
                         [("Rol", None, perms.ROLE_NAMES[role]), ("Ekip lideri", None, lead_name(con, lead)),
                          ("Yetenekler", None, skill_names(con, uid))])
    except sqlite3.IntegrityError:
        raise ApiError(409, "username_taken", "Bu kullanıcı adı kullanılıyor.")
    req.publish({"type": "users"})
    return {"id": uid}


@route("PATCH", r"/api/users/(?P<uid>\w+)")
def update_user(req):
    body, con, actor = req.json(), req.con, req.user
    with db.tx(con):
        target = con.execute("SELECT * FROM users WHERE id = ?", (req.match["uid"],)).fetchone()
        if not target:
            raise ApiError(404, "not_found", "Kişi bulunamadı.")
        if not perms.can_manage_user(actor, target):
            raise ApiError(403, "forbidden", "Bu kişiyi düzenleme yetkin yok.")
        sets = {}
        if "name" in body:
            sets["name"] = text_field(body, "name", max_len=80)
            sets["short"] = auth.initials(sets["name"])
        if "phone" in body:
            sets["phone"] = text_field(body, "phone", False, 40)
        role = target["role"]
        if "role" in body and body["role"] != role:
            if body["role"] not in perms.creatable_roles(actor):
                raise ApiError(403, "bad_role", "Bu rolü verme yetkin yok.")
            if role == "owner" and con.execute("SELECT COUNT(*) FROM users WHERE role = 'owner' AND active = 1").fetchone()[0] < 2:
                raise ApiError(409, "last_owner", "Son sahip hesabının rolü değiştirilemez.")
            if role == "lead":  # ekip dağılır
                con.execute("UPDATE users SET lead_id = NULL WHERE lead_id = ?", (target["id"],))
            role = sets["role"] = body["role"]
        if role != "field":
            sets["lead_id"] = None
        elif "lead_id" in body:
            sets["lead_id"] = _lead_or_none(con, body["lead_id"], target["id"])
        if "active" in body:
            active = bool(body["active"])
            if not active and target["role"] == "owner" and con.execute(
                    "SELECT COUNT(*) FROM users WHERE role = 'owner' AND active = 1").fetchone()[0] < 2:
                raise ApiError(409, "last_owner", "Son sahip hesabı pasifleştirilemez.")
            sets["active"] = 1 if active else 0
            if not active:
                con.execute("DELETE FROM sessions WHERE user_id = ?", (target["id"],))
        if body.get("revoke_sessions"):
            con.execute("DELETE FROM sessions WHERE user_id = ?", (target["id"],))
        old_skills = skill_names(con, target["id"])
        if "skills" in body:
            _set_skills(con, target["id"], body["skills"])
        if sets:
            cols = ", ".join(f"{k} = ?" for k in sets)
            con.execute(f"UPDATE users SET {cols} WHERE id = ?", (*sets.values(), target["id"]))
        diff = [(name, target[k], sets[k]) for k, name in (("name", "Ad"), ("phone", "Telefon"))
                if k in sets and sets[k] != target[k]]
        if sets.get("role", target["role"]) != target["role"]:
            diff.append(("Rol", perms.ROLE_NAMES[target["role"]], perms.ROLE_NAMES[sets["role"]]))
        if "lead_id" in sets and sets["lead_id"] != target["lead_id"]:
            diff.append(("Ekip lideri", lead_name(con, target["lead_id"]), lead_name(con, sets["lead_id"])))
        if "active" in sets and sets["active"] != target["active"]:
            diff.append(("Durum", "Etkin" if target["active"] else "Pasif", "Etkin" if sets["active"] else "Pasif"))
        if skill_names(con, target["id"]) != old_skills:
            diff.append(("Yetenekler", old_skills, skill_names(con, target["id"])))
        if body.get("revoke_sessions"):
            diff.append(("Oturumlar", None, "Kapatıldı"))
        if diff:
            audit.record(con, actor["id"], "user_updated", f"user:{target['id']}", user_label(target), diff)
    req.publish({"type": "users"})
    return {"ok": True}


@route("PATCH", "/api/me")
def update_me(req):
    body, con = req.json(), req.con
    sets = {}
    if "theme" in body:
        if body["theme"] not in THEMES:
            raise ApiError(400, "bad_theme", "Bilinmeyen tema.")
        sets["theme"] = body["theme"]
    if "name" in body:
        sets["name"] = text_field(body, "name", max_len=80)
        sets["short"] = auth.initials(sets["name"])
    if "phone" in body:
        sets["phone"] = text_field(body, "phone", False, 40)
    drop_photo = False
    if "bg" in body:
        bg = body["bg"]
        if not isinstance(bg, str) or not (bg in ("", "none") or (bg.startswith("pal:") and bg[4:] in PALETTE_IDS)):
            raise ApiError(400, "bad_bg", "Bilinmeyen arka plan.")
        if bg and not bg_allowed(con, "bg_choice"):
            raise ApiError(403, "bg_locked", "Arka planı sahip belirliyor; değiştirilemez.")
        sets["bg"], drop_photo = bg, True
    if drop_photo:
        images.remove_background(bg_dir(req.cfg), req.user["id"])
    if sets:
        with db.tx(con):
            cols = ", ".join(f"{k} = ?" for k in sets)
            con.execute(f"UPDATE users SET {cols} WHERE id = ?", (*sets.values(), req.user["id"]))
    return {"ok": True}


# ---------- kişisel arka plan ----------

def bg_dir(cfg) -> str:
    return os.path.join(cfg.data_dir, "backgrounds")


def bg_allowed(con, *keys: str) -> bool:
    """Sahibin arka plan kuralları: bg_enabled her zaman, ardından istenen anahtarlar açık olmalı."""
    return all(db.setting(con, k, "1") == "1" for k in ("bg_enabled", *keys))


@route("POST", "/api/me/background")
def upload_background(req):
    """Gövde = ham fotoğraf baytları. Yalnızca kendi arka planı; sahip izin vermediyse 403."""
    if not bg_allowed(req.con, "bg_choice", "bg_upload"):
        raise ApiError(403, "bg_locked", "Kendi fotoğrafını arka plan yapmaya sahip izin vermiyor.")
    data = req.body(limit=req.cfg.max_upload_mb * 1024 * 1024)
    if not data:
        raise ApiError(400, "empty_body", "Fotoğraf verisi boş.")
    try:
        images.store_background(data, bg_dir(req.cfg), req.user["id"])
    except images.ImageError as e:
        raise ApiError(415, e.code, e.message, e.extra)
    bg = "photo:" + db.new_id()[:8]
    with db.tx(req.con):
        req.con.execute("UPDATE users SET bg = ? WHERE id = ?", (bg, req.user["id"]))
    return {"bg": bg}


@route("DELETE", "/api/me/background")
def delete_background(req):
    images.remove_background(bg_dir(req.cfg), req.user["id"])
    with db.tx(req.con):
        req.con.execute("UPDATE users SET bg = '' WHERE id = ? AND bg LIKE 'photo:%'", (req.user["id"],))
    return {"ok": True}


@route("GET", r"/files/bg/(?P<uid>\w+)")
def background_file(req):
    """Kişisel arka plan yalnızca sahibine görünür; başkasına 404."""
    path = images.background_path(bg_dir(req.cfg), req.user["id"]) if req.match["uid"] == req.user["id"] else None
    if not path:
        raise ApiError(404, "not_found", "Arka plan bulunamadı.")
    mime = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}[path.rsplit(".", 1)[1]]
    return req.file(path, mime, immutable=True)


# ---------- yetenekler ----------

def tr_key(s: str) -> str:
    """Türkçe büyük/küçük harf duyarsız karşılaştırma anahtarı (SQLite NOCASE yalnızca ASCII'yi bilir)."""
    return s.replace("İ", "i").replace("I", "ı").lower().strip()


def _skill_name_free(con, name: str, except_id: str | None = None):
    for r in con.execute("SELECT id, name FROM skills"):
        if r["id"] != except_id and tr_key(r["name"]) == tr_key(name):
            raise ApiError(409, "skill_exists", "Bu adda bir yetenek var.")


def _skill_body(body, partial=False) -> dict:
    out = {}
    if not partial or "name" in body:
        out["name"] = text_field(body, "name", max_len=40)
    if "icon" in body or not partial:
        icon = body.get("icon") or "wrench"
        if icon not in SKILL_ICONS:
            raise ApiError(400, "bad_icon", "Bilinmeyen simge.")
        out["icon"] = icon
    if "color" in body or not partial:
        color = body.get("color") or "#64748B"
        if not HEX_RE.fullmatch(color):
            raise ApiError(400, "bad_color", "Renk #RRGGBB biçiminde olmalı.")
        out["color"] = color.upper()
    return out


@route("POST", "/api/skills")
def create_skill(req):
    need_manager(req)
    v = _skill_body(req.json())
    sid = "sk_" + db.new_id()[:12]
    try:
        with db.tx(req.con):
            _skill_name_free(req.con, v["name"])
            sort = req.con.execute("SELECT COALESCE(MAX(sort), 0) + 1 FROM skills").fetchone()[0]
            req.con.execute("INSERT INTO skills(id, name, icon, color, sort) VALUES (?,?,?,?,?)",
                            (sid, v["name"], v["icon"], v["color"], sort))
            audit.record(req.con, req.user["id"], "skill_created", f"skill:{sid}", v["name"])
    except sqlite3.IntegrityError:
        raise ApiError(409, "skill_exists", "Bu adda bir yetenek var.")
    req.publish({"type": "skills"})
    return {"id": sid}


@route("PATCH", r"/api/skills/(?P<sid>\w+)")
def update_skill(req):
    need_manager(req)
    v = _skill_body(req.json(), partial=True)
    try:
        with db.tx(req.con):
            old = req.con.execute("SELECT * FROM skills WHERE id = ?", (req.match["sid"],)).fetchone()
            if not old:
                raise ApiError(404, "not_found", "Yetenek bulunamadı.")
            if "name" in v:
                _skill_name_free(req.con, v["name"], req.match["sid"])
            if v:
                cols = ", ".join(f"{k} = ?" for k in v)
                req.con.execute(f"UPDATE skills SET {cols} WHERE id = ?", (*v.values(), req.match["sid"]))
            diff = [(name, old[k], v[k]) for k, name in (("name", "Ad"), ("icon", "Simge"), ("color", "Renk"))
                    if k in v and v[k] != old[k]]
            if diff:
                audit.record(req.con, req.user["id"], "skill_updated", f"skill:{old['id']}", old["name"], diff)
    except sqlite3.IntegrityError:
        raise ApiError(409, "skill_exists", "Bu adda bir yetenek var.")
    req.publish({"type": "skills"})
    return {"ok": True}


@route("DELETE", r"/api/skills/(?P<sid>\w+)")
def delete_skill(req):
    need_manager(req)
    with db.tx(req.con):
        old = req.con.execute("SELECT * FROM skills WHERE id = ?", (req.match["sid"],)).fetchone()
        if not old:
            raise ApiError(404, "not_found", "Yetenek bulunamadı.")
        people = req.con.execute("SELECT COUNT(*) FROM user_skills WHERE skill_id = ?", (old["id"],)).fetchone()[0]
        req.con.execute("DELETE FROM skills WHERE id = ?", (old["id"],))
        audit.record(req.con, req.user["id"], "skill_deleted", f"skill:{old['id']}", old["name"],
                     [("Kişilerden kaldırıldı", None, people)])
    req.publish({"type": "skills"})
    return {"ok": True}


def need_customers(req):
    if not perms.can_manage_customers(req.user):
        raise ApiError(403, "forbidden", "Müşteri eklemek ve düzenlemek için ekip lideri ya da yönetici olmalısın.")


def visible_project(req, pid):
    visible = perms.visible_project_ids(req.con, req.user)
    if visible is not None and pid not in visible:
        raise ApiError(404, "not_found", "Müşteri bulunamadı.")
    project = req.con.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if project is None:
        raise ApiError(404, "not_found", "Müşteri bulunamadı.")
    return project


@route("GET", r"/api/projects/(?P<pid>\w+)/profile")
def project_profile(req):
    con, user, pid = req.con, req.user, req.match["pid"]
    today = date.today().isoformat()
    # Yetki denetimi ve tüm bölümler aynı okuma anındaki kayıtları kullanır.
    with con:
        con.execute("BEGIN")
        project = visible_project(req, pid)

        where, params = perms.task_filter(con, user)
        scope = f"t.project_id = ? AND {where}"
        args = (pid, *params)
        stats = con.execute(f"""SELECT COUNT(*) AS total,
            COUNT(CASE WHEN t.status != 'done' THEN 1 END) AS open,
            COUNT(CASE WHEN t.status != 'done' AND t.due < ? THEN 1 END) AS late,
            COUNT(CASE WHEN t.status = 'done' THEN 1 END) AS done
            FROM tasks t WHERE {scope}""", (today, *args)).fetchone()
        tasks = [{**dict(r), "no_label": wo(r["no"])} for r in con.execute(f"""
            SELECT t.id, t.no, t.project_id, t.title, t.status, t.assignee_id, t.due, t.priority,
                   t.created_at, t.updated_at, t.archived, t.location_id, l.name AS location_name
            FROM tasks t LEFT JOIN locations l ON l.id=t.location_id
            WHERE {scope} ORDER BY t.created_at DESC, t.no DESC LIMIT 50""", args)]
        satisfaction = con.execute(f"""SELECT COUNT(*) AS count,
            ROUND(AVG((r.service+r.staff+r.timeliness+r.overall)/4.0), 2) AS average
            FROM satisfaction r JOIN share_links s ON s.id=r.share_id JOIN tasks t ON t.id=s.task_id
            WHERE {scope}""", args).fetchone()

        photos = [{**dict(r), "thumb": f"/files/{r['id']}?s=t", "url": f"/files/{r['id']}"}
                  for r in con.execute(f"""
            SELECT p.id, MIN(t.id) AS task_id, p.taken_at
            FROM photos p JOIN task_photos tp ON tp.photo_id = p.id JOIN tasks t ON t.id = tp.task_id
            WHERE {scope} GROUP BY p.id ORDER BY julianday(p.taken_at) DESC, p.id DESC LIMIT 24""", args)]
        warranties = [{**dict(r), "active": r["warranty"] >= today} for r in con.execute(f"""
            SELECT t.id AS task_id, t.no AS number, t.title, t.warranty
            FROM tasks t WHERE {scope} AND t.warranty IS NOT NULL AND t.warranty != ''
            ORDER BY t.warranty DESC, t.no DESC""", args)]
        # Eski kapanışlarda etkinlik kaydı yoksa kapanış tarihi boş kalır.
        documents = [{**dict(r), "signed": True} for r in con.execute(f"""
            SELECT t.id AS task_id, t.no AS number, t.title,
                   (SELECT a.created_at FROM activity a WHERE a.task_id = t.id
                    AND (a.text = 'Onayladı' OR a.text LIKE 'Onayladı: %' OR a.text LIKE ?)
                    ORDER BY a.id DESC LIMIT 1) AS closed_at
            FROM tasks t JOIN signatures s ON s.task_id = t.id
            WHERE {scope} AND t.status = 'done'
            ORDER BY closed_at DESC, t.no DESC""", (f"Durumu “{STATUS_NAMES['done']}” yaptı%", *args))]
        balance = ({"balance": commercial.customer_balance(con, pid), "currency": "TRY"}
                   if perms.is_admin(user) and commercial.enabled(con) else {})
    return {"project": dict(project), "stats": dict(stats), "tasks": tasks, "photos": photos, **balance,
            "warranties": warranties, "documents": documents, "satisfaction": dict(satisfaction)}


@route("GET", r"/api/projects/(?P<pid>\w+)/locations")
def project_locations(req):
    pid = req.match["pid"]
    with req.con:
        req.con.execute("BEGIN")
        visible_project(req, pid)
        locations = [dict(r) for r in req.con.execute(
            "SELECT * FROM locations WHERE project_id=? ORDER BY name COLLATE NOCASE, id", (pid,))]
    return {"locations": locations}


def location_or_none(con, pid, lid):
    if lid is None or lid == "":
        return None
    if not isinstance(lid, str) or not con.execute(
            "SELECT 1 FROM locations WHERE id=? AND project_id=?", (lid, pid)).fetchone():
        raise ApiError(400, "bad_location", "Bu müşteriye ait bir lokasyon seç.")
    return lid


def location_values(con, pid, body, previous=None):
    values = {key: previous[key] for key in LOCATION_FIELDS} if previous else {}
    if "parent_id" in body or not previous:
        values["parent_id"] = location_or_none(con, pid, body.get("parent_id"))
        if previous and values["parent_id"] and con.execute("""WITH RECURSIVE tree(id) AS (
            SELECT ? UNION SELECT l.id FROM locations l JOIN tree ON l.parent_id=tree.id
        ) SELECT 1 FROM tree WHERE id=?""", (previous["id"], values["parent_id"])).fetchone():
            raise ApiError(400, "location_cycle", "Üst lokasyon olarak kendisini veya alt lokasyonunu seçemezsin.")
    if "kind" in body or not previous:
        if body.get("kind") not in ("şube", "bina", "blok", "bölüm"):
            raise ApiError(400, "bad_kind", "Lokasyon türü şube, bina, blok veya bölüm olmalı.")
        values["kind"] = body["kind"]
    for key, limit in (("name", 120), ("address", 200), ("notes", 1000)):
        if key in body or not previous:
            value = text_field(body, key, key == "name", limit)
            if re.search(r"[\ud800-\udfff]", value):
                raise ApiError(400, "bad_field", "Lokasyon metninde geçersiz karakter var.")
            values[key] = value
    if "lat" in body or "lng" in body or not previous:
        if any(isinstance(body.get(key), bool) for key in ("lat", "lng")):
            raise ApiError(400, "bad_gps", "Enlem ve boylam sayı olmalı.")
        values["lat"], values["lng"] = _coords(body)
    return values


def change_location(req, action):
    con, pid = req.con, req.match["pid"]
    lid = req.match.get("lid") or db.new_id()
    with db.tx(con):
        visible_project(req, pid)
        previous = None
        if action != "location_created":
            previous = con.execute("SELECT * FROM locations WHERE project_id=? AND id=?", (pid, lid)).fetchone()
            if previous is None:
                raise ApiError(404, "not_found", "Lokasyon bulunamadı.")
        need_customers(req)
        if action == "location_deleted":
            if con.execute("SELECT 1 FROM tasks WHERE location_id=?", (lid,)).fetchone():
                raise ApiError(409, "location_in_use", "Bu lokasyonda iş olduğu için silinemez.")
            if con.execute("SELECT 1 FROM locations WHERE parent_id=?", (lid,)).fetchone():
                raise ApiError(409, "location_has_children", "Önce alt lokasyonları taşı veya sil.")
            con.execute("DELETE FROM locations WHERE id=?", (lid,))
            values = {}
        else:
            values = location_values(con, pid, req.json(), previous)
            if action == "location_created":
                con.execute("""INSERT INTO locations(id,project_id,parent_id,kind,name,address,lat,lng,notes,created_at)
                    VALUES(:id,:project_id,:parent_id,:kind,:name,:address,:lat,:lng,:notes,:created_at)""",
                    dict(values, id=lid, project_id=pid, created_at=db.now()))
            else:
                con.execute("""UPDATE locations SET parent_id=:parent_id,kind=:kind,name=:name,address=:address,
                    lat=:lat,lng=:lng,notes=:notes WHERE id=:id""", dict(values, id=lid))
        changes = [(label, previous[key] if previous else None, values.get(key))
                   for key, label in LOCATION_FIELDS.items()]
        audit.record(con, req.user["id"], action, lid, values.get("name") or previous["name"], changes)
    req.publish({"type": "refresh"})
    return {"id": lid}


@route("POST", r"/api/projects/(?P<pid>\w+)/locations")
def create_location(req):
    return change_location(req, "location_created")


@route("PATCH", r"/api/projects/(?P<pid>\w+)/locations/(?P<lid>\w+)")
def update_location(req):
    return change_location(req, "location_updated")


@route("DELETE", r"/api/projects/(?P<pid>\w+)/locations/(?P<lid>\w+)")
def delete_location(req):
    return change_location(req, "location_deleted")


@route("POST", "/api/projects")
def create_project(req):
    need_customers(req)
    body = req.json()
    name = text_field(body, "name", max_len=120)
    short = text_field(body, "short", required=False, max_len=40) or name.split("·")[0].strip()[:40]
    lat, lng = _coords(body)
    pid = db.new_id()
    address = text_field(body, "address", False, 200)
    loc_src = body.get("location_source") if body.get("location_source") in ("manual", "device", "map", "photo") else "manual"
    addr_src = body.get("address_source") if body.get("address_source") in ("manual", "geocode") else "manual"
    with db.tx(req.con):
        req.con.execute("""INSERT INTO projects(id, name, short, client, contact, address, lat, lng, created_at,
                           address_source, location_source, phone, email, notes) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (pid, name, short, text_field(body, "client", False, 120), text_field(body, "contact", False, 120),
                         address, lat, lng, db.now(), addr_src if address else "none", loc_src if lat is not None else "none",
                         text_field(body, "phone", False, 40), text_field(body, "email", False, 120), text_field(body, "notes", False, 1000)))
        audit.record(req.con, req.user["id"], "customer_created", f"project:{pid}", name)
    req.publish({"type": "projects"})
    return {"id": pid}


def _coords(body):
    lat, lng = body.get("lat"), body.get("lng")
    try:
        lat = float(lat) if lat not in (None, "") else None
        lng = float(lng) if lng not in (None, "") else None
    except (TypeError, ValueError, OverflowError):
        raise ApiError(400, "bad_gps", "Enlem ve boylam sayı olmalı.")
    if (lat is None) != (lng is None):
        raise ApiError(400, "bad_gps", "Enlem ve boylam birlikte girilmeli.")
    if lat is not None and not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise ApiError(400, "bad_gps", "Enlem -90..90, boylam -180..180 aralığında olmalı.")
    return lat, lng


@route("PATCH", r"/api/projects/(?P<pid>\w+)")
def update_project(req):
    need_customers(req)
    body = req.json()
    with db.tx(req.con):
        p = req.con.execute("SELECT * FROM projects WHERE id = ?", (req.match["pid"],)).fetchone()
        if not p:
            raise ApiError(404, "not_found", "Müşteri bulunamadı.")
        sets = {}
        for key, n in (("name", 120), ("short", 40), ("client", 120), ("contact", 120), ("phone", 40), ("email", 120), ("notes", 1000)):
            if key in body:
                sets[key] = text_field(body, key, required=key == "name", max_len=n)
        if "archived" in body:
            sets["archived"] = 1 if body["archived"] else 0
        if "address" in body:
            sets["address"] = text_field(body, "address", False, 200)
            sets["address_source"] = "manual" if sets["address"] else "none"
            sets["suggested_address"] = None
        if body.get("apply_suggestion"):
            if not p["suggested_address"]:
                raise ApiError(409, "no_suggestion", "Uygulanacak adres önerisi yok.")
            sets.update(address=p["suggested_address"], address_source="photo", suggested_address=None)
        if body.get("dismiss_suggestion"):
            sets["suggested_address"] = None
        if "lat" in body or "lng" in body:
            lat, lng = _coords(body)
            src = body.get("location_source") if body.get("location_source") in ("manual", "device", "map", "photo") else "manual"
            sets.update(lat=lat, lng=lng, location_source=src if lat is not None else "none")
        if sets:
            cols = ", ".join(f"{k} = ?" for k in sets)
            req.con.execute(f"UPDATE projects SET {cols} WHERE id = ?", (*sets.values(), p["id"]))
        diff = [(PROJECT_FIELDS[k], p[k], sets[k]) for k in PROJECT_FIELDS if k in sets and sets[k] != p[k]]
        if "archived" in sets and sets["archived"] != p["archived"]:
            diff.append(("Arşiv", bool(p["archived"]), bool(sets["archived"])))
        if "lat" in sets and (sets["lat"], sets["lng"]) != (p["lat"], p["lng"]):
            coords = lambda a, b: f"{a:.5f}, {b:.5f}" if a is not None else None  # noqa: E731
            diff.append(("Konum", coords(p["lat"], p["lng"]), coords(sets["lat"], sets["lng"])))
        if diff:
            audit.record(req.con, req.user["id"], "customer_updated", f"project:{p['id']}", p["name"], diff)
    req.publish({"type": "projects"})
    return {"ok": True}


PROJECT_FIELDS = {"name": "Ad", "short": "Kısa ad", "client": "Firma", "contact": "Yetkili", "phone": "Telefon",
                  "email": "E-posta", "notes": "Notlar", "address": "Adres"}


@route("DELETE", r"/api/projects/(?P<pid>\w+)")
def delete_project(req):
    need_manager(req)
    with db.tx(req.con):
        live, trashed = req.con.execute(
            "SELECT COUNT(*) - COUNT(deleted_at), COUNT(deleted_at) FROM tasks WHERE project_id = ?",
            (req.match["pid"],)).fetchone()
        if live:
            raise ApiError.formatted(409, "has_tasks", "Bu müşterinin {n} işi var; silmek yerine arşivle.",
                                     n=live)
        if trashed:
            raise ApiError.formatted(409, "has_trashed_tasks", "Bu müşterinin {n} işi çöp kutusunda. Önce çöp kutusunu boşalt ya da arşivle.",
                                     n=trashed)
        p = req.con.execute("SELECT name FROM projects WHERE id = ?", (req.match["pid"],)).fetchone()
        if not p:
            raise ApiError(404, "not_found", "Müşteri bulunamadı.")
        if req.con.execute("""SELECT 1 FROM quotes WHERE project_id=?
            UNION ALL SELECT 1 FROM receivables WHERE project_id=? LIMIT 1""", (req.match["pid"], req.match["pid"])).fetchone():
            raise ApiError(409, "has_commercial_records", "Bu müşterinin ticari kayıtları var. Müşteriyi arşivle.")
        req.con.execute("DELETE FROM projects WHERE id = ?", (req.match["pid"],))
        audit.record(req.con, req.user["id"], "customer_deleted", f"project:{req.match['pid']}", p["name"])
    req.publish({"type": "projects"})
    return {"ok": True}


@route("GET", "/api/geocode")
def geocode(req):
    try:
        lat, lng = float(req.query.get("lat", "")), float(req.query.get("lng", ""))
    except ValueError:
        raise ApiError(400, "bad_gps", "lat ve lng gerekli.")
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise ApiError(400, "bad_gps", "Koordinat aralık dışında.")
    if not req.geo.enabled:
        row = req.con.execute("SELECT address FROM geocode_cache WHERE key = ?", (req.geo.key(lat, lng),)).fetchone()
        if not row:
            raise ApiError(503, "geocoder_off", "Adres bulma kapalı. Adresi elle yaz.")
    address = req.geo.reverse(req.con, lat, lng)
    if not address:
        raise ApiError(503, "geocoder_unreachable", "Adres bulunamadı: adres servisine ulaşılamadı veya bu noktada adres yok. Elle yazabilirsin.")
    return {"address": address}


@route("PATCH", "/api/settings")
def update_settings(req):
    need_manager(req)
    body = req.json()
    if any(k in body for k in BG_SETTINGS):
        need_owner(req)  # arka plan kurallarını yalnızca sahip belirler
    with db.tx(req.con):
        diff = []
        def flag(key, value, label, default="1"):
            old = db.setting(req.con, key, default) == "1"
            db.set_setting(req.con, key, "1" if value else "0")
            if old != bool(value):
                diff.append((label, old, bool(value)))
        if "task_right" in body:
            need_owner(req)
            rule = body["task_right"]
            if not isinstance(rule, dict):
                raise ApiError(400, "bad_rule", "Geçersiz yetki.")
            role, action = rule.get("role"), rule.get("action")
            if (not isinstance(action, str) or role not in perms.TASK_RULES.get(action, ())
                    or type(rule.get("enabled")) is not bool):
                raise ApiError(400, "bad_rule", "Bu yetki değiştirilemez.")
            flag(f"task_right.{role}.{action}", rule["enabled"],
                 f"İş yetkisi · {perms.ROLE_NAMES[role]} · {RIGHT_NAMES[action]}")
        if "auto_rule" in body:
            flag("auto_rule", body["auto_rule"], "Otomatik onaya taşı")
        if commercial.SETTING in body:
            need_owner(req)
            if type(body[commercial.SETTING]) is not bool:
                raise ApiError(400, "commercial_setting", "Ticari modüller için açık veya kapalı seç.")
            flag(commercial.SETTING, body[commercial.SETTING], "Ticari modüller", default="0")
        if "trash_days" in body:
            need_owner(req)
            if type(body["trash_days"]) is not int or body["trash_days"] not in TRASH_DAYS:
                raise ApiError(400, "trash_days", "Saklama süresi 7, 14, 30, 60 ya da 90 gün olabilir.")
            old = trash_days(req.con)
            db.set_setting(req.con, "trash_days", str(body["trash_days"]))
            if old != body["trash_days"]:
                diff.append(("Çöp kutusu saklama süresi", f"{old} gün", f"{body['trash_days']} gün"))
        for k in BG_SETTINGS:
            if k in body:
                flag(k, body[k], BG_NAMES[k])
        if diff:
            audit.record(req.con, req.user["id"], "settings", "settings", "Sistem ayarları", diff)
    req.publish({"type": "settings"})
    return {"ok": True}


# ---------- işler ----------

def insert_task(con, user, project_id: str, title: str, due: str | None = None, priority="normal",
                assignee_id: str | None = "self", skill_id: str | None = None, location_id=None) -> dict:
    vis = perms.visible_project_ids(con, user)
    if (not isinstance(project_id, str) or (vis is not None and project_id not in vis)
            or not con.execute("SELECT 1 FROM projects WHERE id = ?", (project_id,)).fetchone()):
        raise ApiError(400, "bad_project", "Müşteri bulunamadı.")
    location_id = location_or_none(con, project_id, location_id)
    no = db.next_task_no(con)
    untitled = 0
    if not title:
        title = f"Başlıksız iş · {datetime.now().strftime('%H:%M')}"
        untitled = 1
    if assignee_id == "self":
        assignee_id = user["id"] if user["role"] == "field" else None
    tid = db.new_id()
    ts = db.now()
    con.execute("""INSERT INTO tasks(id, no, project_id, title, untitled, status, assignee_id, due, priority,
                   created_by, created_at, updated_at, skill_id, location_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (tid, no, project_id, title, untitled, "progress" if assignee_id else "open",
                 assignee_id, due or (date.today() + timedelta(days=3)).isoformat(),
                 priority, user["id"], ts, ts, skill_or_none(con, skill_id), location_id))
    return {"id": tid, "no": no}


def copy_checklist(con, old, new):
    for item in con.execute("SELECT text, require_proof, sort FROM checklist WHERE task_id=?", (old,)):
        con.execute("INSERT INTO checklist(id,task_id,text,require_proof,sort) VALUES (?,?,?,?,?)",
                    (db.new_id(), new, item["text"], item["require_proof"], item["sort"]))


def checklist_texts(items):
    if not isinstance(items, list) or len(items) > 50:
        raise ApiError(400, "checklist", "Kontrol listesi en fazla 50 madde içerebilir.")
    if any(not isinstance(item, str) or not item.strip() or len(item.strip()) > 160 for item in items):
        raise ApiError(400, "checklist", "Her kontrol maddesi 1–160 karakter olmalı.")
    return [item.strip() for item in items]


def estimate_minutes(value):
    if value is not None and (type(value) is not int or not 1 <= value <= 525600):
        raise ApiError(400, "estimate", "Tahmini süre 1–525600 dakika arasında bir tam sayı olmalı.")
    return value


def task_priority(value):
    if value not in ("normal", "high"):
        raise ApiError(400, "bad_priority", "Normal veya acil önceliği seç.")
    return value


def template_rows(con, tid=None):
    return [{**dict(row), "checklist": json.loads(row["checklist"]),
             "required_photos": json.loads(row["required_photos"])}
            for row in con.execute("SELECT * FROM task_templates WHERE (? IS NULL OR id=?) ORDER BY name,id", (tid, tid))]


def get_template(con, user, tid):
    rows = template_rows(con, tid) if isinstance(tid, str) and perms.can_manage_customers(user) else []
    if not rows:
        raise ApiError(404, "not_found", "İş şablonu bulunamadı.")
    return rows[0]


def template_values(con, body):
    counts = body.get("required_photos", {})
    if not isinstance(counts, dict) or any(
            kind not in TYPES or type(count) is not int or not 1 <= count <= 100 for kind, count in counts.items()):
        raise ApiError(400, "required_photos", "Geçerli fotoğraf türleri için 1–100 arasında bir adet gir.")
    return {"name": text_field(body, "name", max_len=120),
            "title": text_field(body, "title", max_len=160),
            "description": text_field(body, "description", False, 1200),
            "skill_id": skill_or_none(con, body.get("skill_id")),
            "checklist": checklist_texts(body.get("checklist", [])),
            "required_photos": counts, "estimate_minutes": estimate_minutes(body.get("estimate_minutes")),
            "priority": task_priority(body.get("priority", "normal"))}


def template_changes(con, before, after):
    fields = {"name": "Ad", "title": "Başlık", "description": "Açıklama", "skill_id": "Yetenek",
              "checklist": "Kontrol listesi", "required_photos": "Zorunlu fotoğraflar",
              "estimate_minutes": "Tahmini süre (dakika)", "priority": "Öncelik"}

    def display(key, value):
        if key == "skill_id" and value:
            return con.execute("SELECT name FROM skills WHERE id=?", (value,)).fetchone()[0]
        if key == "required_photos" and value:
            return {TYPES[k]: n for k, n in value.items()}
        if key == "priority" and value:
            return "Acil" if value == "high" else "Normal"
        return value

    return [(label, display(key, before.get(key)), display(key, after.get(key)))
            for key, label in fields.items() if before.get(key) != after.get(key)]


@route("GET", "/api/task-templates")
def list_task_templates(req):
    need_manager(req)
    return {"items": template_rows(req.con)}


@route("POST", "/api/task-templates")
@route("PATCH", r"/api/task-templates/(?P<template_id>\w+)")
def edit_task_template(req):
    con = req.con
    with db.tx(con):
        tid = req.match.get("template_id")
        before = get_template(con, req.user, tid) if tid else {}
        need_manager(req)
        after = template_values(con, {**before, **req.json()})
        values = {**after, "checklist": json.dumps(after["checklist"], ensure_ascii=False),
                  "required_photos": json.dumps(after["required_photos"])}
        if tid:
            con.execute("""UPDATE task_templates SET name=:name, title=:title, description=:description,
                skill_id=:skill_id, checklist=:checklist, required_photos=:required_photos,
                estimate_minutes=:estimate_minutes, priority=:priority WHERE id=:id""", {**values, "id": tid})
            action = "template_updated"
        else:
            tid = db.new_id()
            con.execute("""INSERT INTO task_templates
                (id,name,title,description,skill_id,checklist,required_photos,estimate_minutes,priority)
                VALUES (:id,:name,:title,:description,:skill_id,:checklist,:required_photos,:estimate_minutes,:priority)""",
                {**values, "id": tid})
            action = "template_created"
        audit.record(con, req.user["id"], action, f"template:{tid}", after["name"],
                     template_changes(con, before, after))
    req.publish({"type": "refresh"})
    return {"ok": True, "id": tid}


@route("DELETE", r"/api/task-templates/(?P<template_id>\w+)")
def delete_task_template(req):
    con, tid = req.con, req.match["template_id"]
    with db.tx(con):
        before = get_template(con, req.user, tid)
        need_manager(req)
        con.execute("DELETE FROM task_templates WHERE id=?", (tid,))
        audit.record(con, req.user["id"], "template_deleted", f"template:{tid}", before["name"],
                     template_changes(con, before, {}))
    req.publish({"type": "refresh"})
    return {"ok": True}


def scheduled_jobs(con, today):
    """Sunucu kapalı kaldıysa eski dönemleri tek bir bakım işinde birleştir."""
    if not con.execute("SELECT 1 FROM tasks WHERE repeat_on<=? AND deleted_at IS NULL", (today,)).fetchone():
        return False
    changed = False
    with db.tx(con):
        for row in con.execute("""SELECT t.* FROM tasks t JOIN projects p ON t.project_id=p.id
                WHERE t.repeat_on<=? AND t.repeat_days>0 AND t.archived=0 AND p.archived=0
                AND t.deleted_at IS NULL""", (today,)).fetchall():
            actor = con.execute("SELECT * FROM users WHERE id=? AND active=1", (row["planner"],)).fetchone()
            if not actor or actor["role"] == "field" or not perms.can_see_task(con, actor, row):
                continue
            assignee = row["assignee_id"]
            if not perms.can_assign_to(con, actor, assignee):
                assignee = None
            job = insert_task(con, actor, row["project_id"], row["title"], today, row["priority"], assignee,
                              row["skill_id"], row["location_id"])
            copy_checklist(con, row["id"], job["id"])
            copy_job_rules(con, row, job["id"])
            log(con, job["id"], actor["id"], f"Planlı bakım oluşturuldu · {wo(row['no'])}")
            following = date.fromisoformat(today) + timedelta(days=row["repeat_days"])
            con.execute("UPDATE tasks SET repeat_on=? WHERE id=?", (following.isoformat(), row["id"]))
            log(con, row["id"], actor["id"], f"Bakım işi açıldı · {wo(job['no'])}")
            touch(con, row["id"])
            changed = True
    return changed


def copy_job_rules(con, source, tid):
    con.execute("""UPDATE tasks SET strict_close=?,description=?,estimate_minutes=?,required_photos=? WHERE id=?""",
                (source["strict_close"], source["description"], source["estimate_minutes"],
                 source["required_photos"], tid))


def missing_required_photos(con, tid, requirements, strict=False):
    required = json.loads(requirements)
    if strict:
        for kind in ("before", "after"):
            required.setdefault(kind, 1)
    if not required:
        return []
    counts = dict(con.execute("SELECT type,COUNT(*) FROM task_photos WHERE task_id=? GROUP BY type", (tid,)))
    return [f"{goal - counts.get(kind, 0)} {TYPES[kind]} fotoğrafı" for kind, goal in required.items()
            if counts.get(kind, 0) < goal]


def check_closure(con, t):
    tid = t["id"]
    if con.execute("""WITH RECURSIVE children(id,status) AS (
            SELECT id,status FROM tasks WHERE parent_id=? AND deleted_at IS NULL
            UNION ALL
            SELECT t.id,t.status FROM tasks t JOIN children ON t.parent_id=children.id WHERE t.deleted_at IS NULL
        ) SELECT 1 FROM children WHERE status!='done' LIMIT 1""", (tid,)).fetchone():
        raise ApiError(409, "open_subtasks", "Açık alt görevler varken iş tamamlanamaz.")
    missing = missing_required_photos(con, tid, t["required_photos"], t["strict_close"])
    if t["strict_close"]:
        if con.execute("SELECT 1 FROM checklist WHERE task_id=? AND (done=0 OR (require_proof=1 AND proof_photo_id IS NULL))",
                       (tid,)).fetchone():
            missing.append("kontrol listesi ve kanıtlar")
        if not con.execute("SELECT 1 FROM signatures WHERE task_id=?", (tid,)).fetchone():
            missing.append("müşteri imzası")
    if missing:
        raise ApiError.formatted(409, "incomplete", "Eksik olanlar: {items}",
                                 labels=("items",), items=missing)


@route("POST", "/api/bulk-tasks")
def bulk_tasks(req):
    body = req.json()
    items = body.get("items")
    key = body.get("field")
    val = body.get("value")
    if not isinstance(items, list) or not 1 <= len(items) <= 100 or key not in ("priority", "due", "assignee_id", "archived"):
        raise ApiError(400, "bad_batch", "1–100 iş ve geçerli bir işlem seç.")
    with db.tx(req.con):
        if req.user["role"] == "field":
            raise ApiError(403, "forbidden", "Toplu işlem yetkin yok.")
        if key in ("priority", "due") and not perms.task_right(req.con, req.user["role"], key):
            raise ApiError(403, "forbidden", "Bu işlem için yetkin yok.")
        if key == "priority" and val not in ("normal", "high"):
            raise ApiError(400, "priority", "Öncelik geçersiz.")
        if key == "due":
            val = valid_date(val)
        if key == "assignee_id" and (not isinstance(val, str) or not perms.can_assign_to(req.con, req.user, val)):
            raise ApiError(403, "forbidden", "Atama yetkin yok.")
        if key == "archived" and (type(val) is not bool or not perms.task_right(req.con, req.user["role"], "delete")):
            raise ApiError(403, "forbidden", "Arşivleme yetkin yok.")
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                raise ApiError(400, "item", "İş kimliği gerekli.")
            t = get_task(req, item["id"], for_write=True)
            if t["version"] != item.get("version"):
                raise ApiError(409, "conflict", "Bir iş değişmiş. Hiçbir işlem uygulanmadı.")
            if key == "archived" and t["status"] != "done":
                raise ApiError(409, "unfinished", "Sadece tamamlanan işler arşivlenebilir.")
            req.con.execute(f"UPDATE tasks SET {key}=? WHERE id=?", (val, t["id"]))
            if key == "assignee_id" and t["status"] == "open":
                req.con.execute("UPDATE tasks SET status='progress' WHERE id=?", (t["id"],))
            label = {"due": "Son tarih", "priority": "Öncelik", "archived": "Arşiv", "assignee_id": "Atanan"}[key]
            def display(v):
                if key == "assignee_id":
                    return user_name(req.con, v)
                if key == "archived":
                    return "Evet" if v else "Hayır"
                if key == "priority":
                    return "Acil" if v == "high" else "Normal"
                return str(v)
            log(req.con, t["id"], req.user["id"], f"{label}: {display(t[key])} → {display(val)}")
            touch(req.con, t["id"])
        audit.record(req.con, req.user["id"], "bulk", "tasks", f"{len(items)} iş",
                     [(label, None, display(val)), ("İşler", None, [wo(get_task(req, i["id"])["no"]) for i in items])])
    req.publish({"type": "refresh"})
    return {"ok": True}


@route("POST", "/api/tasks")
def create_task(req):
    body = req.json()
    due = valid_date(body["due"]) if body.get("due") else None
    assignee = body.get("assignee_id", "self")
    con, user = req.con, req.user
    with db.tx(con):
        source = get_task(req, text_field(body, "source"), for_write=True) if body.get("source") else None
        subtask = body.get("subtask", False)
        if type(subtask) is not bool or (subtask and not source):
            raise ApiError(400, "parent", "Alt görev için ana işi seç.")
        if source and not perms.can_manage_customers(user):
            raise ApiError(403, "forbidden", "Ekip lideri veya yönetici gerekli.")
        if subtask and (source["project_id"] != body.get("project_id") or source["status"] == "done"):
            raise ApiError(409, "parent", "Alt görev için aynı müşteride açık bir iş seç.")
        template = {}
        if body.get("template_id") not in (None, ""):
            template = get_template(con, user, body["template_id"])
            if source and not subtask:
                raise ApiError(400, "template", "İş kopyalama ve şablon seçimi birlikte kullanılamaz.")
        if assignee != "self" and (assignee is not None and not isinstance(assignee, str)
                                   or not perms.can_assign_to(con, user, assignee)):
            raise ApiError(403, "forbidden", "Bu kişiye iş atama yetkin yok.")
        fields = {**template, **body}
        t = insert_task(con, user, body.get("project_id"), text_field(fields, "title", False, 160), due,
                        task_priority(fields.get("priority", "normal")), assignee,
                        fields.get("skill_id"), body.get("location_id"))
        tid = t["id"]
        con.execute("""UPDATE tasks SET description=?,estimate_minutes=?,required_photos=?,parent_id=? WHERE id=?""",
                    (text_field(fields, "description", False, 1200), estimate_minutes(fields.get("estimate_minutes")),
                     json.dumps(template.get("required_photos", {})), source["id"] if subtask else None, tid))
        if subtask:
            log(con, source["id"], user["id"], "Alt görev eklendi")
            touch(con, source["id"])
        elif source:
            copy_checklist(con, source["id"], tid)
            con.execute("UPDATE tasks SET skill_id=? WHERE id=?", (source["skill_id"], tid))
            copy_job_rules(con, source, tid)
        if not source or subtask:
            for order, label in enumerate(checklist_texts(fields.get("checklist", []))):
                con.execute("INSERT INTO checklist(id,task_id,text,sort) VALUES (?,?,?,?)", (db.new_id(), tid, label, order))
        log(con, tid, user["id"], "İşi oluşturdu")
        if template:
            log(con, tid, user["id"], f"İş şablonu uygulandı · {template['name']}")
    req.publish({"type": "task", "id": t["id"]})
    return {"id": t["id"], "no_label": wo(t["no"])}


def closing_reason(body):
    reason = text_field(body, "reason", required=False)
    if not reason:
        raise ApiError(400, "missing_reason", "İşi kapatmak için açıklama yaz.")
    return reason


def hold_fields(body):
    kind = body.get("hold_reason")
    if kind is None and body.get("work") == "pause" and "reason" in body:
        # Önceki istemcilerin serbest metni de “Diğer” açıklaması olarak saklanır.
        kind, note = "other", text_field(body, "reason", False, 300)
    else:
        note = text_field(body, "hold_note", False, 300)
    if not isinstance(kind, str) or kind not in HOLD_REASONS:
        raise ApiError(400, "hold_reason", "Bekleme nedenini seç.")
    if kind == "other" and not note:
        raise ApiError(400, "hold_note", "Diğer bekleme nedeni için açıklama yaz.")
    reminder = body.get("remind")
    return kind, note, valid_date(reminder) if reminder not in (None, "") else None


def hold_label(reason, note):
    return HOLD_REASONS.get(reason, reason) + (f" · {note}" if note else "")


def scheduled_hold_reminders(con, today):
    due = """SELECT t.* FROM tasks t JOIN projects p ON p.id=t.project_id
        WHERE t.status='hold' AND t.remind_on<=? AND t.deleted_at IS NULL AND t.archived=0 AND p.archived=0
        AND NOT EXISTS (SELECT 1 FROM notices n WHERE n.hold_task_id=t.id AND n.hold_day=?)"""
    if not con.execute(due + " LIMIT 1", (today, today)).fetchone():
        return False
    changed = False
    with db.tx(con):
        people = con.execute("SELECT id,role,lead_id,active FROM users").fetchall()
        by_id = {u["id"]: u for u in people}
        for t in con.execute(due, (today, today)).fetchall():
            assignee = by_id.get(t["assignee_id"])
            recipients = [u["id"] for u in people if u["active"] and perms.can_receive_hold_notice(con, u, t, assignee)]
            if not recipients:
                continue
            nid = db.new_id()
            message = hold_label(t["hold_reason"], t["hold_note"])
            con.execute("""INSERT INTO notices(id,title,message,due,require_ack,created_at,hold_task_id,hold_day)
                VALUES (?,?,?,?,0,?,?,?)""",
                        (nid, f"Bekleme hatırlatması · {task_label(t)}", message, int(time.time()), db.now(), t["id"], today))
            con.executemany("INSERT INTO recipients(notice_id,user_id) VALUES (?,?)", ((nid, uid) for uid in recipients))
            changed = True
    return changed


def check_parent_active(con, parent_id, status):
    parent = con.execute("SELECT status,deleted_at FROM tasks WHERE id=?", (parent_id,)).fetchone()
    if parent and (parent["deleted_at"] or (status != "done" and parent["status"] == "done")):
        raise ApiError(409, "parent_state", "Önce ana işi etkin duruma getir.")


@route("PATCH", r"/api/tasks/(?P<tid>\w+)")
def update_task(req):
    body = req.json()
    con, user = req.con, req.user
    with db.tx(con):
        t = get_task(req, req.match["tid"], for_write=True)
        if "version" in body and body["version"] != t["version"]:
            raise ApiError(409, "conflict", "Bu iş sen bakarken başka biri tarafından değiştirildi. Güncel hali yüklendi; değişikliğini tekrar yap.")
        msgs = []
        work = body.get("work")
        if "work" in body:
            if work not in ("pause", "start") or "status" in body:
                raise ApiError(400, "work", "Geçersiz çalışma işlemi.")
            if t["status"] in ("review", "done"):
                raise ApiError(409, "state", "Onaydaki veya bitmiş işte çalışma işlemi yapılamaz.")
            body["status"] = "hold" if work == "pause" else "progress"
        if "location_id" in body:
            lid = location_or_none(con, t["project_id"], body["location_id"])
            if lid != t["location_id"]:
                con.execute("UPDATE tasks SET location_id=? WHERE id=?", (lid, t["id"]))
                msgs.append("İş lokasyonunu değiştirdi" if lid else "İş lokasyonunu kaldırdı")
        if any(k in body for k in ("warranty", "repeat_days", "strict_close")):
            if user["role"] == "field":
                raise ApiError(403, "forbidden", "Planlama yetkin yok.")
            if "warranty" in body:
                warranty = valid_date(body["warranty"]) if body["warranty"] else None
                con.execute("UPDATE tasks SET warranty=? WHERE id=?", (warranty, t["id"]))
                msgs.append("Garanti tarihini güncelledi")
            if "strict_close" in body:
                if type(body["strict_close"]) is not bool or not perms.can_review(con, user, t):
                    raise ApiError(403, "forbidden", "Kapatma kuralları için onay yetkisi gerekli.")
                con.execute("UPDATE tasks SET strict_close=? WHERE id=?", (body["strict_close"], t["id"]))
                msgs.append("Teslim kontrollerini " + ("açtı" if body["strict_close"] else "kapattı"))
            if "repeat_days" in body:
                days = body["repeat_days"]
                if type(days) is not int or days not in (0, 1, 7, 30, 90, 365):
                    raise ApiError(400, "interval", "Geçersiz bakım aralığı.")
                start = valid_date(body.get("repeat_on")) if days else None
                if start and start < date.today().isoformat():
                    raise ApiError(400, "date", "Başlangıç geçmişte olamaz.")
                con.execute("UPDATE tasks SET repeat_on=?, repeat_days=?, planner=? WHERE id=?",
                            (start, days, user["id"], t["id"]))
                msgs.append("Bakım planını güncelledi")
        for field in ("delivery", "materials", "advice"):
            if field in body:
                value = text_field(body, field, False, 1200)
                con.execute(f"UPDATE tasks SET {field}=? WHERE id=?", (value, t["id"]))
                if "Teslim bilgilerini güncelledi" not in msgs:
                    msgs.append("Teslim bilgilerini güncelledi")
        if "public_note" in body:
            note = body["public_note"]
            if not isinstance(note, str) or len(note) > 1000:
                raise ApiError(400, "public_note", "Müşteriye açık açıklama en fazla 1000 karakterlik bir metin olmalı.")
            if note != t["public_note"]:
                con.execute("UPDATE tasks SET public_note=? WHERE id=?", (note, t["id"]))
                msgs.append("Müşteri açıklamasını değiştirdi")
        for field in ("due", "priority"):
            if field in body and not perms.task_right(con, user["role"], field):
                raise ApiError(403, "forbidden", "Bu alanı değiştirme yetkin yok.")
        if "title" in body:
            title = text_field(body, "title", max_len=160)
            if title != t["title"]:
                con.execute("UPDATE tasks SET title = ?, untitled = 0 WHERE id = ?", (title, t["id"]))
                msgs.append("Başlığı değiştirdi")
        if "due" in body:
            due = valid_date(body["due"])
            if due != t["due"]:
                con.execute("UPDATE tasks SET due = ? WHERE id = ?", (due, t["id"]))
                msgs.append(f"Son tarihi {due} yaptı")
        if "priority" in body:
            if body["priority"] not in ("normal", "high"):
                raise ApiError(400, "bad_priority", "Öncelik 'normal' veya 'high' olmalı.")
            con.execute("UPDATE tasks SET priority = ? WHERE id = ?", (body["priority"], t["id"]))
            msgs.append("Önceliği " + ("acil" if body["priority"] == "high" else "normal") + " yaptı")
        if "skill_id" in body:
            if user["role"] == "field":
                raise ApiError(403, "forbidden", "Yeteneği ekip lideri ya da yönetici belirler.")
            sk = skill_or_none(con, body["skill_id"])
            if sk != t["skill_id"]:
                con.execute("UPDATE tasks SET skill_id = ? WHERE id = ?", (sk, t["id"]))
                name = con.execute("SELECT name FROM skills WHERE id = ?", (sk,)).fetchone() if sk else None
                msgs.append(f"Yeteneği {name['name']} yaptı" if name else "Yeteneği kaldırdı")
        if "assignee_id" in body:
            a = body["assignee_id"] or None
            if a != t["assignee_id"] and not perms.can_assign_to(con, user, a):
                raise ApiError(403, "forbidden", "Bu kişiye iş atama yetkin yok.")
            if a != t["assignee_id"]:
                con.execute("UPDATE tasks SET assignee_id = ? WHERE id = ?", (a, t["id"]))
                if a and t["status"] == "open" and body.get("status", "open") == "open":
                    body["status"] = "progress"
                msgs.append(f"{user_name(con, a)} kişisine atadı" if a else "Atamayı kaldırdı")
        if "status" in body:
            s = body["status"]
            if s not in STATUSES:
                raise ApiError(400, "bad_status", "Geçersiz durum.")
            if s == "hold":
                if t["status"] in ("review", "done"):
                    raise ApiError(409, "state", "Onaydaki veya bitmiş iş beklemeye alınamaz.")
                kind, note, remind = hold_fields(body)
                con.execute("UPDATE tasks SET status='hold',hold_reason=?,hold_note=?,remind_on=? WHERE id=?",
                            (kind, note, remind, t["id"]))
                reminder = f" · Hatırlatma {remind}" if remind else ""
                msgs.append(f"Beklemeye aldı · {hold_label(kind, note)}{reminder}")
            elif s != t["status"]:
                if not perms.can_review(con, user, t):
                    if s == "done":
                        raise ApiError(403, "forbidden", "İşi kapatma yetkin yok. Onaya gönder.")
                    if t["status"] == "done":
                        raise ApiError(403, "forbidden", "Tamamlanmış işi yalnızca ekip lideri ya da yönetici yeniden açabilir.")
                if s == "done":
                    check_closure(con, get_task(req, t["id"]) if "strict_close" in body else t)
                elif t["status"] == "done":
                    check_parent_active(con, t["parent_id"], s)
                rejected = t["rejected_reason"] if s == "progress" else None
                con.execute("""UPDATE tasks SET status=?,hold_reason='',hold_note='',remind_on=NULL,
                            rejected_reason=? WHERE id=?""", (s, rejected, t["id"]))
                detail = f": {closing_reason(body)}" if s == "done" else ""
                msgs.append(f"Durumu “{STATUS_NAMES[s]}” yaptı{detail}")
            if work == "start":
                con.execute("UPDATE tasks SET started=COALESCE(started,?) WHERE id=?", (db.now(), t["id"]))
                msgs.append("Çalışmaya devam etti" if t["started"] else "Sahada çalışmaya başladı")
        for m in msgs:
            log(con, t["id"], user["id"], m)
        if msgs:
            touch(con, t["id"])
    req.publish({"type": "task", "id": t["id"]})
    return {"ok": True}


@route("POST", r"/api/tasks/(?P<tid>\w+)/claim")
def claim_task(req):
    with db.tx(req.con):
        t = get_task(req, req.match["tid"])
        if t["assignee_id"]:
            raise ApiError.formatted(409, "already_assigned", "Bu iş zaten {name} kişisine atanmış.",
                                     name=user_name(req.con, t["assignee_id"]))
        req.con.execute("""UPDATE tasks SET assignee_id = ?,
                           status = CASE WHEN status = 'open' THEN 'progress' ELSE status END
                           WHERE id = ?""", (req.user["id"], t["id"]))
        log(req.con, t["id"], req.user["id"], "İşi üstlendi")
        touch(req.con, t["id"])
    req.publish({"type": "task", "id": t["id"]})
    return {"ok": True}


@route("POST", r"/api/tasks/(?P<tid>\w+)/review")
def review_task(req):
    body = req.json()
    decision = body.get("decision")
    with db.tx(req.con):
        t = get_task(req, req.match["tid"])
        if not perms.can_review(req.con, req.user, t):
            raise ApiError(403, "forbidden", "Bu işi onaylama yetkin yok.")
        if t["status"] != "review":
            raise ApiError(409, "not_in_review", "Yalnızca “Onay bekliyor” durumundaki iş onaylanabilir.")
        if decision == "approve":
            check_closure(req.con, t)
            reason = closing_reason(body)
            req.con.execute("UPDATE tasks SET status = 'done', rejected_reason = NULL WHERE id = ?", (t["id"],))
            log(req.con, t["id"], req.user["id"], f"Onayladı: {reason}")
        elif decision == "reject":
            reason = text_field(body, "reason", max_len=300)
            req.con.execute("UPDATE tasks SET status = 'progress', rejected_reason = ? WHERE id = ?", (reason, t["id"]))
            req.con.execute("INSERT INTO comments(id, task_id, by_id, text, created_at) VALUES (?,?,?,?,?)",
                            (db.new_id(), t["id"], req.user["id"], f"Geri gönderildi: {reason}", db.now()))
            log(req.con, t["id"], req.user["id"], f"Geri gönderdi: {reason}")
        else:
            raise ApiError(400, "bad_decision", "Karar 'approve' veya 'reject' olmalı.")
        touch(req.con, t["id"])
    req.publish({"type": "task", "id": t["id"]})
    return {"ok": True}


@route("DELETE", r"/api/tasks/(?P<tid>\w+)")
def delete_task(req):
    """İşi çöp kutusuna taşır. Fotoğraflar ve imza saklama süresi dolana kadar diskte kalır."""
    with db.tx(req.con):
        t = get_task(req, req.match["tid"])
        if not perms.task_right(req.con, req.user["role"], "delete"):
            raise ApiError(403, "forbidden", "İş silme yetkin yok.")
        deleted_at, actor = db.now(), req.user["id"]
        for item in task_tree(req.con, t["id"]):
            if item["deleted_at"]:
                continue
            tid = item["id"]
            req.con.execute("UPDATE tasks SET deleted_at=?,deleted_by=?,trash_root_id=? WHERE id=?",
                            (deleted_at, actor, t["id"] if tid != t["id"] else None, tid))
            log(req.con, tid, actor, "Çöp kutusuna taşıdı")
            audit.record(req.con, actor, "task_trashed", f"task:{tid}", task_label(item))
            touch(req.con, tid)
    req.publish({"type": "task", "id": t["id"]})
    return {"ok": True, "trash_days": trash_days(req.con)}


TRASH_DAYS = (7, 14, 30, 60, 90)


def trash_days(con) -> int:
    try:
        n = int(db.setting(con, "trash_days", "30"))
    except ValueError:
        n = 30
    return n if n in TRASH_DAYS else 30


def purge_date(deleted_at: str, days: int) -> str:
    return (datetime.fromisoformat(deleted_at) + timedelta(days=days)).isoformat(timespec="seconds")


def task_tree(con, tid):
    return con.execute("""WITH RECURSIVE tree(id) AS (
        SELECT ? UNION SELECT t.id FROM tasks t JOIN tree ON t.parent_id=tree.id
    ) SELECT t.* FROM tasks t JOIN tree ON t.id=tree.id""", (tid,)).fetchall()


def hard_delete_tree(con, root, actor, action):
    """Alt görevleriyle birlikte siler. Dosyalar işlem tamamlandıktan sonra silinir."""
    removed = []
    for t in task_tree(con, root):
        tid = t["id"]
        pids = [r[0] for r in con.execute("SELECT photo_id FROM task_photos WHERE task_id=?", (tid,))]
        con.execute("DELETE FROM tasks WHERE id=?", (tid,))
        removed.append((tid, purge_orphans(con, pids)))
        audit.record(con, actor, action, f"task:{tid}", task_label(t))
    return removed


def remove_task_files(cfg, tid: str, names) -> None:
    remove_photo_files(cfg, names)
    try:
        os.remove(os.path.join(cfg.data_dir, "signatures", f"{tid}.png"))
    except OSError:
        pass


def purge_trash(cfg, con, now: datetime | None = None) -> int:
    """Saklama süresi dolan işleri kalıcı siler. Bakım iş parçacığından dakikada bir çağrılır."""
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)  # deleted_at UTC; metin karşılaştırması aynı biçimde olmalı
    cutoff = (now - timedelta(days=trash_days(con))).isoformat(timespec="seconds")
    if not con.execute("SELECT 1 FROM tasks WHERE deleted_at IS NOT NULL AND deleted_at <= ? LIMIT 1", (cutoff,)).fetchone():
        return 0
    removed: list[tuple[str, list[str]]] = []
    with db.tx(con):
        roots = con.execute("""SELECT id FROM tasks WHERE trash_root_id IS NULL AND deleted_at<=?
            ORDER BY deleted_at""", (cutoff,)).fetchall()
        for t in roots:
            removed.extend(hard_delete_tree(con, t["id"], None, "trash_expired"))
    for tid, names in removed:
        remove_task_files(cfg, tid, names)
    return len(removed)


def need_trash(req):
    if not perms.can_use_trash(req.con, req.user):
        raise ApiError(403, "forbidden", "Çöp kutusu için iş silme yetkisi gerekiyor.")


def trashed_task(req):
    t = req.con.execute("SELECT * FROM tasks WHERE id = ? AND deleted_at IS NOT NULL", (req.match["tid"],)).fetchone()
    if not t:
        raise ApiError(404, "not_found", "Çöp kutusunda böyle bir iş yok.")
    return t


@route("GET", "/api/trash")
def list_trash(req):
    need_trash(req)
    days = trash_days(req.con)
    rows = req.con.execute(
        """SELECT t.id, t.no, t.title, t.status, t.deleted_at, t.deleted_by, t.assignee_id,
                  p.name AS project, (SELECT COUNT(*) FROM task_photos tp WHERE tp.task_id = t.id) AS photos,
                  (SELECT COUNT(*) FROM tasks child WHERE child.trash_root_id=t.id) AS subtasks
           FROM tasks t JOIN projects p ON p.id = t.project_id
           WHERE t.deleted_at IS NOT NULL AND t.trash_root_id IS NULL ORDER BY t.deleted_at DESC""").fetchall()
    items = [{"id": r["id"], "no_label": wo(r["no"]), "title": r["title"], "status": r["status"], "project": r["project"],
              "photos": r["photos"], "subtasks": r["subtasks"], "deleted_at": r["deleted_at"],
              "deleted_by": user_name(req.con, r["deleted_by"]),
              "assignee": user_name(req.con, r["assignee_id"]), "purge_on": purge_date(r["deleted_at"], days)}
             for r in rows]
    return {"items": items, "days": days, "can_purge": perms.is_owner(req.user)}


@route("GET", "/api/audit")
def audit_log(req):
    """İşlem geçmişi: yalnızca sahip. ?before=<kimlik> ile sayfalanır, ?group= ile süzülür."""
    need_owner(req)
    before, group = req.query.get("before") or "", req.query.get("group") or ""
    if before and not before.isdigit():
        raise ApiError(400, "before", "Geçersiz sayfa.")
    if group and group not in audit.GROUPS:
        raise ApiError(400, "group", "Geçersiz grup.")
    items, more = audit.rows(req.con, int(before) if before else None, group or None)
    return {"items": items, "more": more, "groups": audit.GROUPS, "keep_days": audit.KEEP_DAYS}


@route("POST", r"/api/trash/(?P<tid>\w+)/restore")
def restore_task(req):
    need_trash(req)
    with db.tx(req.con):
        t = trashed_task(req)
        if t["trash_root_id"]:
            raise ApiError(409, "parent_trash", "Alt görevi geri almak için ana işi geri al.")
        check_parent_active(req.con, t["parent_id"], t["status"])
        if not req.con.execute("SELECT 1 FROM projects WHERE id = ?", (t["project_id"],)).fetchone():
            raise ApiError(409, "no_project", "İşin müşterisi bulunamadı.")
        items = req.con.execute("SELECT * FROM tasks WHERE id=? OR trash_root_id=?", (t["id"], t["id"])).fetchall()
        for item in items:
            tid = item["id"]
            req.con.execute("UPDATE tasks SET deleted_at=NULL,deleted_by=NULL,trash_root_id=NULL WHERE id=?", (tid,))
            log(req.con, tid, req.user["id"], "Çöp kutusundan geri aldı")
            audit.record(req.con, req.user["id"], "task_restored", f"task:{tid}", task_label(item))
            touch(req.con, tid)
    req.publish({"type": "task", "id": t["id"]})
    return {"ok": True, "id": t["id"]}


@route("DELETE", r"/api/trash/(?P<tid>\w+)")
def purge_task(req):
    """Kalıcı silme geri alınamaz; yalnızca sahip yapabilir."""
    need_owner(req)
    with db.tx(req.con):
        t = trashed_task(req)
        if t["trash_root_id"]:
            raise ApiError(409, "parent_trash", "Bu alt görev ana işle birlikte silinebilir.")
        removed = hard_delete_tree(req.con, t["id"], req.user["id"], "task_purged")
    for tid, names in removed:
        remove_task_files(req.cfg, tid, names)
    req.publish({"type": "trash"})
    return {"ok": True}


def purge_orphans(con, photo_ids) -> list[str]:
    """Hiçbir işe bağlı kalmayan fotoğrafların kaydını siler (tx içinde çağrılır).

    Silinecek dosya adlarını döner; dosyalar işlem tamamlandıktan sonra remove_photo_files ile silinir.
    Başka bir işe de bağlı olan fotoğrafa dokunulmaz.
    """
    names: list[str] = []
    for pid in dict.fromkeys(photo_ids):
        if con.execute("SELECT 1 FROM task_photos WHERE photo_id = ? LIMIT 1", (pid,)).fetchone():
            continue
        row = con.execute("SELECT path, thumb_path FROM photos WHERE id = ?", (pid,)).fetchone()
        if not row:
            continue
        con.execute("UPDATE checklist SET proof_photo_id = NULL WHERE proof_photo_id = ?", (pid,))
        con.execute("DELETE FROM photos WHERE id = ?", (pid,))  # işaretler ve AI gözlemi birlikte silinir
        names += [row["path"], row["thumb_path"]]
    return names


def remove_photo_files(cfg, names) -> None:
    for name in set(names):
        try:
            os.remove(os.path.join(cfg.data_dir, "photos", name))
        except OSError:
            pass


# ---------- fotoğraflar ----------

@route("POST", "/api/photos")
def upload_photo(req):
    """Gövde = ham fotoğraf baytları. Parametreler sorgu dizesinde.

    type=before|progress|after|issue, task_id=... ya da new_task=1&project_id=...&title=...
    lat/lng: cihaz konumu (EXIF'te konum yoksa kullanılır).
    """
    q, con, user = req.query, req.con, req.user
    if q.get("account", user["id"]) != user["id"]:
        raise ApiError(409, "account_changed", "Hesap değişti. Gönderim durduruldu.")
    ptype = q.get("type", "issue")
    if ptype not in TYPES:
        raise ApiError(400, "bad_type", "Fotoğraf türü before, progress, after veya issue olmalı.")
    data = req.body(limit=req.cfg.max_upload_mb * 1024 * 1024)
    if not data:
        raise ApiError(400, "empty_body", "Fotoğraf verisi boş.")
    digest = hashlib.sha256(data).hexdigest()

    device = None
    try:
        if q.get("lat") and q.get("lng"):
            lat, lng = float(q["lat"]), float(q["lng"])
            acc = float(q["acc"]) if q.get("acc") else None
            if -90 <= lat <= 90 and -180 <= lng <= 180:
                device = (lat, lng, acc)
    except ValueError:
        device = None

    existing = con.execute("SELECT id FROM photos WHERE sha256 = ?", (digest,)).fetchone()
    meta, photo_id = None, None
    if not existing:
        photo_id = db.new_id()
        try:
            meta = images.store(data, os.path.join(req.cfg.data_dir, "photos"), photo_id)
        except images.ImageError as e:
            raise ApiError(415, e.code, e.message, e.extra)

    try:
        result = _link_photo(req, q, ptype, digest, existing, meta, device, photo_id)
    except BaseException as exc:
        if meta:  # kaydedilen ama veritabanına girmeyen dosyaları temizle
            remove_photo_files(req.cfg, [meta["path"], meta["thumb_path"]])
        if isinstance(exc, sqlite3.IntegrityError):  # aynı fotoğraf aynı anda iki istekle geldi ya da o sırada silindi
            raise ApiError(409, "upload_conflict", "Bu fotoğraf o anda başka bir istekle işleniyordu. Tekrar dene.") from exc
        raise
    req.publish({"type": "task", "id": result["task_id"]})
    if result.pop("_geocode", False):
        req.geo.enqueue(result["photo_id"])
    return result


def _link_photo(req, q, ptype, digest, existing, meta, device, photo_id):
    con, user = req.con, req.user
    with db.tx(con):
        if q.get("new_task") == "1":
            t = insert_task(con, user, q.get("project_id"), (q.get("title") or "").strip()[:160],
                            location_id=q.get("location_id"))
            task_id = t["id"]
            log(con, task_id, user["id"], "Fotoğraftan iş oluşturdu" + ("" if q.get("title") else " (başlık girilmedi)"))
        else:
            task_id = get_task(req, q.get("task_id", ""), for_write=True)["id"]
        trow = con.execute("""SELECT t.project_id, l.name, l.lat, l.lng FROM tasks t
                              LEFT JOIN locations l ON l.id=t.location_id WHERE t.id=?""", (task_id,)).fetchone()
        prow = con.execute("SELECT * FROM projects WHERE id = ?", (trow["project_id"],)).fetchone()
        place = trow if trow["lat"] is not None else prow
        place_name = trow["name"] if place is trow else prow["short"]
        warning, geocode = None, False

        duplicate = False
        if existing:
            photo_id = existing["id"]
            duplicate = bool(con.execute("SELECT 1 FROM task_photos WHERE task_id = ? AND photo_id = ?",
                                         (task_id, photo_id)).fetchone())
        else:
            lat, lng, src, acc = meta.get("lat"), meta.get("lng"), "exif", None
            if lat is None and device:
                lat, lng, acc, src = device[0], device[1], device[2], "device"
            if lat is None:
                if place["lat"] is not None:
                    lat, lng, src = place["lat"], place["lng"], "project"
                else:
                    src = "none"
            con.execute("""INSERT INTO photos(id, sha256, path, thumb_path, mime, width, height, taken_at, lat, lng,
                           gps_source, gps_accuracy, uploaded_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (photo_id, digest, meta["path"], meta["thumb_path"], meta["mime"], meta["width"], meta["height"],
                         meta.get("taken_at") or db.now(), lat, lng, src, acc, user["id"], db.now()))
            if src in ("exif", "device"):
                geocode = True
                if place["lat"] is None:
                    # müşterinin konumu yoksa ilk konumlu fotoğraf müşterinin konumu olur
                    con.execute("UPDATE projects SET lat = ?, lng = ?, location_source = 'photo' WHERE id = ?",
                                (round(lat, 6), round(lng, 6), prow["id"]))
                    log(con, task_id, user["id"], f"Müşteri konumu bu fotoğraftan alındı ({prow['short']})")
                else:
                    d = geo.distance_m(place["lat"], place["lng"], lat, lng)
                    if d > geo.FAR_METERS:
                        warning = f"Fotoğraf {place_name} konumundan {geo.fmt_distance(d)} uzakta çekilmiş. Seçimini kontrol et."
                        log(con, task_id, user["id"], f"Uyarı: fotoğraf iş konumundan {geo.fmt_distance(d)} uzakta")
        automation = {"moved": False, "message": None}
        if not duplicate:
            con.execute("INSERT INTO task_photos(task_id, photo_id, type, created_at) VALUES (?,?,?,?)",
                        (task_id, photo_id, ptype, db.now()))
            log(con, task_id, user["id"], f"{TYPES[ptype].capitalize()} fotoğrafı ekledi")
            if ptype == "after":
                automation = run_automation(con, task_id)
            touch(con, task_id)
    no = con.execute("SELECT no FROM tasks WHERE id = ?", (task_id,)).fetchone()["no"]
    return {"task_id": task_id, "no_label": wo(no), "photo_id": photo_id, "duplicate": duplicate,
            "already_stored": bool(existing), "automation": automation, "warning": warning, "_geocode": geocode}


@route("DELETE", r"/api/tasks/(?P<tid>\w+)/photos/(?P<pid>\w+)")
def unlink_photo(req):
    with db.tx(req.con):
        t = get_task(req, req.match["tid"], for_write=True)
        req.con.execute("UPDATE checklist SET proof_photo_id = NULL, done = CASE WHEN require_proof = 1 THEN 0 ELSE done END "
                        "WHERE task_id = ? AND proof_photo_id = ?", (t["id"], req.match["pid"]))
        cur = req.con.execute("DELETE FROM task_photos WHERE task_id = ? AND photo_id = ?", (t["id"], req.match["pid"]))
        names = []
        if cur.rowcount:
            log(req.con, t["id"], req.user["id"], "Bir fotoğrafı işten kaldırdı")
            touch(req.con, t["id"])
            names = purge_orphans(req.con, [req.match["pid"]])
    remove_photo_files(req.cfg, names)
    req.publish({"type": "task", "id": t["id"]})
    return {"ok": True}


def photo_visible(req, pid: str) -> bool:
    if perms.is_admin(req.user):
        return True
    where, params = perms.task_filter(req.con, req.user)
    row = req.con.execute(
        f"""SELECT 1 FROM task_photos tp JOIN tasks t ON t.id = tp.task_id
           WHERE tp.photo_id = ? AND {where} LIMIT 1""", (pid, *params)).fetchone()
    if row:
        return True
    return bool(req.con.execute("SELECT 1 FROM photos WHERE id = ? AND uploaded_by = ?", (pid, req.user["id"])).fetchone())


@route("GET", r"/files/(?P<pid>\w+)")
def photo_file(req):
    pid = req.match["pid"]
    row = req.con.execute("SELECT * FROM photos WHERE id = ?", (pid,)).fetchone()
    if not row or not photo_visible(req, pid):
        raise ApiError(404, "not_found", "Fotoğraf bulunamadı.")
    name = row["thumb_path"] if req.query.get("s") == "t" else row["path"]
    return req.file(os.path.join(req.cfg.data_dir, "photos", name), row["mime"], immutable=True)


@route("POST", r"/api/photos/(?P<pid>\w+)/annotations")
def add_annotation(req):
    body = req.json()
    try:
        x, y = float(body.get("x")), float(body.get("y"))
    except (TypeError, ValueError):
        raise ApiError(400, "bad_point", "x ve y sayı olmalı.")
    if not (0 <= x <= 100 and 0 <= y <= 100):
        raise ApiError(400, "bad_point", "x ve y 0-100 arasında olmalı.")
    text = text_field(body, "text", max_len=300)
    with db.tx(req.con):
        t = get_task(req, body.get("task_id", ""))
        if not req.con.execute("SELECT 1 FROM task_photos WHERE task_id = ? AND photo_id = ?", (t["id"], req.match["pid"])).fetchone():
            raise ApiError(404, "not_found", "Fotoğraf bu işe ait değil.")
        n = req.con.execute("SELECT COUNT(*) FROM annotations WHERE photo_id = ?", (req.match["pid"],)).fetchone()[0] + 1
        req.con.execute("INSERT INTO annotations(id, photo_id, x, y, text, by_id, created_at) VALUES (?,?,?,?,?,?,?)",
                        (db.new_id(), req.match["pid"], round(x, 2), round(y, 2), text, req.user["id"], db.now()))
        req.con.execute("INSERT INTO comments(id, task_id, by_id, text, created_at) VALUES (?,?,?,?,?)",
                        (db.new_id(), t["id"], req.user["id"], f"İşaret {n}: {text}", db.now()))
        log(req.con, t["id"], req.user["id"], f"Fotoğrafa {n}. işareti koydu")
        touch(req.con, t["id"])
    req.publish({"type": "task", "id": t["id"]})
    return {"ok": True}


@route("DELETE", r"/api/annotations/(?P<aid>\w+)")
def delete_annotation(req):
    with db.tx(req.con):
        a = req.con.execute("SELECT * FROM annotations WHERE id = ?", (req.match["aid"],)).fetchone()
        if not a:
            raise ApiError(404, "not_found", "İşaret bulunamadı.")
        if not perms.is_admin(req.user) and a["by_id"] != req.user["id"]:
            raise ApiError(403, "forbidden", "Yalnızca kendi işaretini silebilirsin.")
        req.con.execute("DELETE FROM annotations WHERE id = ?", (a["id"],))
    req.publish({"type": "photo", "id": a["photo_id"]})
    return {"ok": True}


# ---------- yorum, kontrol listesi, imza ----------

@route("POST", r"/api/tasks/(?P<tid>\w+)/comments")
def add_comment(req):
    text = text_field(req.json(), "text", max_len=2000)
    with db.tx(req.con):
        t = get_task(req, req.match["tid"])
        req.con.execute("INSERT INTO comments(id, task_id, by_id, text, created_at) VALUES (?,?,?,?,?)",
                        (db.new_id(), t["id"], req.user["id"], text, db.now()))
        touch(req.con, t["id"])
    req.publish({"type": "task", "id": t["id"]})
    return {"ok": True}


@route("POST", r"/api/tasks/(?P<tid>\w+)/checklist")
def add_check(req):
    body = req.json()
    text = text_field(body, "text", max_len=200)
    with db.tx(req.con):
        t = get_task(req, req.match["tid"], for_write=True)
        sort = req.con.execute("SELECT COALESCE(MAX(sort), 0) + 1 FROM checklist WHERE task_id = ?", (t["id"],)).fetchone()[0]
        req.con.execute("INSERT INTO checklist(id, task_id, text, require_proof, sort) VALUES (?,?,?,?,?)",
                        (db.new_id(), t["id"], text, 1 if body.get("require_proof") else 0, sort))
        log(req.con, t["id"], req.user["id"], f"Kontrol maddesi ekledi: {text}")
        touch(req.con, t["id"])
    req.publish({"type": "task", "id": t["id"]})
    return {"ok": True}


@route("PATCH", r"/api/checklist/(?P<cid>\w+)")
def update_check(req):
    body = req.json()
    with db.tx(req.con):
        c = req.con.execute("SELECT * FROM checklist WHERE id = ?", (req.match["cid"],)).fetchone()
        if not c:
            raise ApiError(404, "not_found", "Madde bulunamadı.")
        t = get_task(req, c["task_id"], for_write=True)
        proof = c["proof_photo_id"]
        if "proof_photo_id" in body:
            proof = body["proof_photo_id"] or None
            if proof and not req.con.execute("SELECT 1 FROM task_photos WHERE task_id = ? AND photo_id = ?", (t["id"], proof)).fetchone():
                raise ApiError(400, "bad_photo", "Kanıt fotoğrafı bu işe ait olmalı.")
        done = bool(body.get("done", c["done"]))
        if done and c["require_proof"] and not proof:
            raise ApiError.formatted(400, "proof_required", "“{item}” maddesi için kanıt fotoğrafı zorunlu. Önce fotoğraf bağla.",
                                     item=c["text"])
        req.con.execute("UPDATE checklist SET done = ?, proof_photo_id = ? WHERE id = ?", (1 if done else 0, proof, c["id"]))
        if "proof_photo_id" in body and proof:
            log(req.con, t["id"], req.user["id"], f"“{c['text']}” maddesine kanıt fotoğrafı bağladı")
        if done != bool(c["done"]):
            log(req.con, t["id"], req.user["id"], f"“{c['text']}” {'tamamlandı' if done else 'geri alındı'}")
        automation = {"moved": False, "message": None}
        if req.con.execute("SELECT 1 FROM task_photos WHERE task_id = ? AND type = 'after' LIMIT 1", (t["id"],)).fetchone():
            automation = run_automation(req.con, t["id"])  # son eksik kanıt tamamlandıysa işi onaya taşı
            if not automation["moved"]:
                automation["message"] = None
        touch(req.con, t["id"])
    req.publish({"type": "task", "id": t["id"]})
    return {"ok": True, "automation": automation}


@route("DELETE", r"/api/checklist/(?P<cid>\w+)")
def delete_check(req):
    with db.tx(req.con):
        c = req.con.execute("SELECT * FROM checklist WHERE id = ?", (req.match["cid"],)).fetchone()
        if not c:
            raise ApiError(404, "not_found", "Madde bulunamadı.")
        t = get_task(req, c["task_id"], for_write=True)
        req.con.execute("DELETE FROM checklist WHERE id = ?", (c["id"],))
        log(req.con, t["id"], req.user["id"], f"Kontrol maddesini sildi: {c['text']}")
        touch(req.con, t["id"])
    req.publish({"type": "task", "id": t["id"]})
    return {"ok": True}


def share_address(req, *, signing_only=False):
    state = req.tunnel.snapshot()
    if state["status"] != "running" or not state["url"].startswith("https://"):
        raise ApiError(409, "offline", "Önce Yönetim › Bağlantılar bölümünden tüneli başlat.")
    if state["mode"] == "signature" and not signing_only:
        raise ApiError(409, "sign_only", "İmza tüneli girişe kapalı. Ekip için hızlı veya alan adlı tünel aç.")
    return state["url"]


@route("POST", "/api/share/login")
def share_login(req):
    uid = text_field(req.json(), "user_id", max_len=64)
    u = req.con.execute("SELECT * FROM users WHERE id=? AND active=1", (uid,)).fetchone()
    if not u or (u["id"] != req.user["id"] and not perms.can_manage_user(req.user, u)):
        raise ApiError(404, "not_found", "Kullanıcı bulunamadı.")
    local = req.h.server.lan_url() if getattr(req.h, "device", False) else ""
    return {"url": (share_address(req) if req.tunnel.status == "running" and req.tunnel.mode != "signature" else local or share_address(req)), "username": u["username"], "name": u["name"]}


# ---------- müşteri takip bağlantıları ----------

_TRACK_TICKET = re.compile(r"([0-9a-f]{32})\.([A-Za-z0-9_-]{32})")
_TRACK_PHOTO_KEY = random_secrets.token_bytes(32)
_TRACK_PHOTO_SECONDS = 300
_TRACK_MIMES = ",".join("?" for _ in images.PUBLIC_MIMES)
_TRACK_LOCK = threading.Lock()
_TRACK_HITS = {}
_TRACK_MINUTE = None


@route("POST", r"/api/tasks/(?P<tid>\w+)/share")
def create_share(req):
    body = req.json()
    days, photos = body.get("days", 7), body.get("show_photos", False)
    with db.tx(req.con):
        t = get_task(req, req.match["tid"], for_write=True)
        if type(days) is not int or days not in (1, 7, 30) or type(photos) is not bool:
            raise ApiError(400, "share_options", "1, 7 veya 30 gün seç ve fotoğraf tercihini belirt.")
        address = share_address(req, signing_only=True)
        sid, token = db.new_id(), random_secrets.token_urlsafe(24)
        digest = hashlib.sha256(token.encode("ascii")).hexdigest()
        now = datetime.now(timezone.utc)
        expires = (now + timedelta(days=days)).isoformat(timespec="seconds")
        req.con.execute("""INSERT INTO share_links(id, task_id, token_hash, created_by, created_at, expires_at, show_photos)
                           VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (sid, t["id"], digest, req.user["id"], now.isoformat(timespec="seconds"), expires, photos))
        audit.record(req.con, req.user["id"], "share_created", sid, task_label(t),
                     [("Bitiş", None, expires), ("Fotoğraflar", None, photos)])
    return {"id": sid, "url": address.rstrip("/") + "/takip.html#" + sid + "." + token, "expires_at": expires}


@route("GET", r"/api/tasks/(?P<tid>\w+)/shares")
def list_shares(req):
    t = get_task(req, req.match["tid"])
    now = db.now()
    rows = req.con.execute("""SELECT s.id, u.name AS created_by, s.created_at, s.expires_at, s.revoked_at,
                                     s.show_photos, s.views, s.last_seen_at
                              FROM share_links s LEFT JOIN users u ON u.id=s.created_by
                              WHERE s.task_id=? ORDER BY s.created_at DESC, s.rowid DESC""", (t["id"],))
    return {"shares": [{**dict(row), "show_photos": bool(row["show_photos"]),
                        "active": row["revoked_at"] is None and row["expires_at"] > now} for row in rows]}


@route("DELETE", r"/api/shares/(?P<sid>\w+)")
def revoke_share(req):
    sid = req.match["sid"]
    with db.tx(req.con):
        share = req.con.execute("SELECT task_id, revoked_at FROM share_links WHERE id=?", (sid,)).fetchone()
        if not share:
            raise ApiError(404, "not_found", "İş bulunamadı.")
        t = get_task(req, share["task_id"], for_write=True)
        if share["revoked_at"] is None:
            req.con.execute("UPDATE share_links SET revoked_at=? WHERE id=?", (db.now(), sid))
            audit.record(req.con, req.user["id"], "share_revoked", sid, task_label(t))
    return {"ok": True}


def _track_limit(req, photo=False, channel="track"):
    global _TRACK_MINUTE
    ip = ipaddress.ip_address(req.h.client_address[0])
    # Cloudflared yerel dinleyiciye bağlanır. Ağdan doğrudan gelen başlıklara güvenilmez.
    if (ip.is_loopback and req.h._https() and req.tunnel.status == "running"
            and req.tunnel.url == "https://" + req.h.headers.get("Host", "").lower()):
        try:
            ip = ipaddress.ip_address(req.h.headers.get("CF-Connecting-IP", ""))
        except ValueError:
            pass
    key = (ip, photo, channel)
    minute = time.monotonic() // 60
    with _TRACK_LOCK:
        if _TRACK_MINUTE != minute:
            _TRACK_HITS.clear()
            _TRACK_MINUTE = minute
        hits = _TRACK_HITS.get(key, 0)
        if hits >= (120 if photo else 30) or (hits == 0 and len(_TRACK_HITS) >= 10000):
            raise ApiError(429, "too_many_requests", "Çok fazla istek. Bir dakika sonra tekrar deneyin.")
        _TRACK_HITS[key] = hits + 1


def _track_gone():
    return ApiError(410, "share_unavailable", "Bu takip bağlantısı artık kullanılamıyor.")


def _active_share(con, sid, now):
    row = con.execute("""SELECT s.id, s.task_id, s.token_hash, s.expires_at, s.show_photos, t.no, t.title, t.untitled,
                                t.status, t.due, t.public_note, p.client, p.name AS site,
                                l.name AS location_name,
                                EXISTS(SELECT 1 FROM signatures WHERE task_id=t.id) AS signed
                         FROM share_links s JOIN tasks t ON t.id=s.task_id JOIN projects p ON p.id=t.project_id
                         LEFT JOIN locations l ON l.id=t.location_id
                         WHERE s.id=? AND s.revoked_at IS NULL AND s.expires_at>? AND t.deleted_at IS NULL""",
                      (sid, now)).fetchone()
    if not row:
        raise _track_gone()
    return row


def _track_photo_signature(sid, pid, expiry):
    return hmac.new(_TRACK_PHOTO_KEY, f"{sid}.{pid}.{expiry}".encode(), hashlib.sha256).hexdigest()


def _verified_share(con, ticket, timestamp):
    match = _TRACK_TICKET.fullmatch(ticket) if isinstance(ticket, str) else None
    if not match:
        raise _track_gone()
    sid, token = match.groups()
    row = _active_share(con, sid, timestamp)
    if not hmac.compare_digest(row["token_hash"], hashlib.sha256(token.encode("ascii")).hexdigest()):
        raise _track_gone()
    return row


def rating_data(row):
    scores = {key: row[key] for key in RATING_FIELDS}
    return {**scores, "average": sum(scores.values()) / 4, "comment": row["comment"], "updated_at": row["updated_at"]}


def tracking_details(row):
    result = {"no": wo(row["no"]), "title": row["title"], "client": row["client"], "site": row["site"],
              "status": STATUS_NAMES[row["status"]], "due": row["due"], "public_note": row["public_note"]}
    if row["untitled"]:
        result["untitled"] = True
    if row["location_name"]:
        result["location_name"] = row["location_name"]
    return result


@route("POST", "/api/takip", auth_required=False)
def track_task(req):
    _track_limit(req)
    ticket = req.json().get("ticket")
    with db.tx(req.con):
        now = datetime.now(timezone.utc)
        timestamp = now.isoformat(timespec="seconds")
        row = _verified_share(req.con, ticket, timestamp)
        sid = row["id"]
        photos = []
        if row["show_photos"]:
            expiry = min(int(now.timestamp()) + _TRACK_PHOTO_SECONDS,
                         int(datetime.fromisoformat(row["expires_at"]).timestamp()))
            ids = req.con.execute(f"""SELECT p.id FROM task_photos tp JOIN photos p ON p.id=tp.photo_id
                                      WHERE tp.task_id=? AND p.mime IN ({_TRACK_MIMES}) ORDER BY tp.created_at, p.id""",
                                  (row["task_id"], *images.PUBLIC_MIMES))
            for photo in ids:
                pid = photo["id"]
                sig = _track_photo_signature(sid, pid, expiry)
                photos.append(f"/api/takip/foto/{pid}?l={sid}&e={expiry}&sig={sig}")
        req.con.execute("UPDATE share_links SET views=views+1, last_seen_at=? WHERE id=?", (timestamp, sid))
        done = row["status"] == "done"
        rating = req.con.execute("SELECT * FROM satisfaction WHERE share_id=?", (sid,)).fetchone() if done else None
    result = dict(tracking_details(row), photos=photos,
                  delivery_url="#teslim-belgesi" if done and row["signed"] else None)
    if done:
        result["rating"] = rating_data(rating) if rating else None
    return result


@route("POST", "/api/takip/belge", auth_required=False)
def tracking_document(req):
    """Aktif bağlantıda aynı içerik için müşteriye açık teslim belgesini yeniden kullanır."""
    _track_limit(req, channel="tracking_document")
    req.body(limit=4096)
    with db.tx(req.con):
        row = _verified_share(req.con, req.json().get("ticket"), db.now())
        if row["status"] != "done" or not row["signed"]:
            raise _track_gone()
        doc = documents.issue(req.con, {"kind": "tracking", "tasks": [row["task_id"]]},
                              row["title"], row["client"] or row["site"], row["no"], share_id=row["id"])
        return {"document": documents.export(req.con, doc, req.tunnel.snapshot()),
                "details": tracking_details(row)}


def notify_low_rating(con, share, rating):
    sid = share["id"]
    if rating["average"] > 2 and all(rating[key] > 1 for key in RATING_FIELDS):
        con.execute("DELETE FROM notices WHERE rating_id=?", (sid,))
        return
    t = con.execute("SELECT * FROM tasks WHERE id=?", (share["task_id"],)).fetchone()
    assignee = con.execute("SELECT id,role,lead_id FROM users WHERE id=?", (t["assignee_id"],)).fetchone()
    recipients = [r["id"] for r in con.execute("SELECT id,role,lead_id FROM users WHERE active=1")
                  if perms.can_receive_rating_notice(con, r, t, assignee)]
    if not recipients:
        return
    con.execute("""INSERT OR IGNORE INTO notices(id,title,message,due,require_ack,created_at,rating_id)
        VALUES(?,?,?,?,0,?,?)""", (db.new_id(), "Düşük müşteri puanı",
        f"{wo(t['no'])} için düşük müşteri puanı verildi.", int(time.time()), rating["updated_at"], sid))
    nid = con.execute("SELECT id FROM notices WHERE rating_id=?", (sid,)).fetchone()["id"]
    con.executemany("INSERT OR IGNORE INTO recipients(notice_id,user_id) VALUES(?,?)",
                    [(nid, uid) for uid in recipients])


@route("POST", "/api/takip/puan", auth_required=False)
def track_rating(req):
    _track_limit(req)
    body = req.json()
    with db.tx(req.con):
        now = datetime.now(timezone.utc)
        share = _verified_share(req.con, body.get("ticket"), now.isoformat(timespec="seconds"))
        if share["status"] != "done":
            raise ApiError(409, "task_not_done", "İş tamamlandığında değerlendirme yapabilirsin.")
        for key in RATING_FIELDS:
            if type(body.get(key)) is not int or not 1 <= body[key] <= 5:
                raise ApiError.formatted(400, "bad_rating", "{label} için 1 ile 5 arasında bir puan seç.",
                                         labels=("label",), label=RATING_LABELS[key])
        comment = body.get("comment", "")
        if not isinstance(comment, str) or len(comment) > 1000 or re.search(r"[\ud800-\udfff]", comment):
            raise ApiError(400, "bad_comment", "Yorum en fazla 1000 karakterlik bir metin olmalı.")
        values = {key: body[key] for key in RATING_FIELDS}
        rating = rating_data(dict(values, comment=comment.strip(), updated_at=now.isoformat(timespec="microseconds")))
        req.con.execute("""INSERT INTO satisfaction(share_id,service,staff,timeliness,overall,comment,updated_at)
            VALUES(:share_id,:service,:staff,:timeliness,:overall,:comment,:updated_at)
            ON CONFLICT(share_id) DO UPDATE SET service=excluded.service,staff=excluded.staff,
            timeliness=excluded.timeliness,overall=excluded.overall,comment=excluded.comment,updated_at=excluded.updated_at""",
            dict(rating, share_id=share["id"]))
        notify_low_rating(req.con, share, rating)
    req.publish({"type": "task", "id": share["task_id"]})
    return {"rating": rating}


@route("GET", "/api/admin/satisfaction")
def low_ratings(req):
    need_manager(req)
    where, params = perms.task_filter(req.con, req.user)
    rows = req.con.execute(f"""SELECT t.id AS task_id, t.no, t.title, p.client, p.name AS site,
        r.service, r.staff, r.timeliness, r.overall, r.comment, r.updated_at
        FROM satisfaction r JOIN share_links s ON s.id=r.share_id JOIN tasks t ON t.id=s.task_id
        JOIN projects p ON p.id=t.project_id
        WHERE {where} AND (r.service+r.staff+r.timeliness+r.overall<=8 OR
            MIN(r.service,r.staff,r.timeliness,r.overall)=1)
        ORDER BY r.updated_at DESC, r.share_id LIMIT 20""", params)
    return {"ratings": [{**rating_data(r), "task_id": r["task_id"], "no_label": wo(r["no"]),
                         "title": r["title"], "customer": r["client"] or r["site"]} for r in rows]}


@route("GET", r"/api/takip/foto/(?P<pid>\w+)", auth_required=False)
def track_photo(req):
    _track_limit(req, photo=True)
    pid = req.match["pid"]
    sid, expiry, sig = (req.query.get(k, "") for k in ("l", "e", "sig"))
    missing = ApiError(404, "not_found", "Fotoğraf bulunamadı.")
    if not (re.fullmatch(r"[0-9a-f]{32}", sid) and re.fullmatch(r"[0-9]{1,12}", expiry)
            and re.fullmatch(r"[0-9a-f]{64}", sig)):
        raise missing
    if not hmac.compare_digest(sig, _track_photo_signature(sid, pid, expiry)) or int(expiry) <= time.time():
        raise missing
    # Bağlantının etkinliği ve fotoğraf üyeliği aynı sorguda denetlenir.
    row = req.con.execute("""SELECT p.thumb_path, p.mime FROM share_links s JOIN tasks t ON t.id=s.task_id
                             JOIN task_photos tp ON tp.task_id=t.id JOIN photos p ON p.id=tp.photo_id
                             WHERE s.id=? AND s.revoked_at IS NULL AND s.expires_at>? AND t.deleted_at IS NULL
                               AND s.show_photos=1 AND p.id=?""", (sid, db.now(), pid)).fetchone()
    if not row or row["mime"] not in images.PUBLIC_MIMES:
        raise missing
    try:
        with open(os.path.join(req.cfg.data_dir, "photos", row["thumb_path"]), "rb") as file:
            data = images.public_photo(file.read(), row["mime"])
    except FileNotFoundError:
        raise missing
    if data is None:
        raise missing
    return req.image(data, row["mime"])


@route("POST", r"/api/tasks/(?P<tid>\w+)/invite")
def invite(req):
    with db.tx(req.con):
        t = get_task(req, req.match["tid"], for_write=True)
        if req.json().get("cancel"):
            req.tunnel.invites.pop(t["id"], None)
            return {"ok": True}
        if req.con.execute("SELECT 1 FROM signatures WHERE task_id=?", (t["id"],)).fetchone():
            raise ApiError(409, "signed", "Bu iş zaten imzalandı.")
        base = share_address(req, signing_only=True)
        key = signing.issue(req.tunnel, t, req.user["id"])
    return {"url": base + "/imza.html#" + t["id"] + "." + key}


@route("POST", "/api/imza", auth_required=False)
def remote_signature(req):
    body = req.json()
    tid, _, key = text_field(body, "ticket", max_len=150).partition(".")
    invalid = ApiError(410, "expired", "İstek geçersiz veya süresi dolmuş. Yeni QR kod isteyin.")
    def validate():
        item = req.tunnel.invites.get(tid)
        if (not item or time.monotonic() >= item.expires or item.started != req.tunnel.started_at
                or req.tunnel.status != "running"
                or not hmac.compare_digest(item.digest, hashlib.sha256(key.encode()).digest())):
            raise invalid
        t = req.con.execute("SELECT * FROM tasks WHERE id=?", (tid,)).fetchone()
        actor = req.con.execute("SELECT * FROM users WHERE id=? AND active=1", (item.user_id,)).fetchone()
        if (not actor or not t or t["version"] != item.version or not perms.can_see_task(req.con, actor, t)
                or not perms.can_write_task(req.con, actor, t)
                or req.con.execute("SELECT 1 FROM signatures WHERE task_id=?", (tid,)).fetchone()):
            raise invalid
        return item, t

    item, t = validate()
    if body.get("preview") is True:
        result = {"no": wo(t["no"]), "title": t["title"]}
        if t["untitled"]:
            result["untitled"] = True
        return result
    signer = text_field(body, "signer", max_len=80)
    try:
        png = signing.render(body.get("strokes"))
    except ValueError:
        raise ApiError(400, "bad_signature", "Lütfen imzanızı yeniden çizin.")
    with db.tx(req.con):
        item, t = validate()  # çizim sırasında iptal veya ikinci gönderim olabilir
        folder = os.path.join(req.cfg.data_dir, "signatures")
        os.makedirs(folder, exist_ok=True)
        name = f"{tid}.png"
        with open(os.path.join(folder, name), "wb") as f:
            f.write(png)
        req.con.execute("INSERT INTO signatures(task_id,path,signer,created_at) VALUES (?,?,?,?)",
                        (tid, name, signer, db.now()))
        log(req.con, tid, item.user_id, f"QR ile müşteri imzası alındı: {signer}")
        touch(req.con, tid)
        req.tunnel.invites.pop(tid, None)
    req.publish({"type": "task", "id": tid})
    return {"ok": True}


@route("POST", r"/api/tasks/(?P<tid>\w+)/signature")
def save_signature(req):
    signer = (req.query.get("signer") or "").strip()[:80]
    if not signer:
        raise ApiError(400, "missing_field", "İmzalayan kişinin adı gerekli.")
    data = req.body(limit=2 * 1024 * 1024)
    if images.sniff(data) != "png":
        raise ApiError(415, "unsupported_type", "İmza PNG olmalı.")
    with db.tx(req.con):
        t = get_task(req, req.match["tid"], for_write=True)
        sig_dir = os.path.join(req.cfg.data_dir, "signatures")
        os.makedirs(sig_dir, exist_ok=True)
        name = f"{t['id']}.png"
        with open(os.path.join(sig_dir, name), "wb") as f:
            f.write(data)
        req.con.execute("INSERT INTO signatures(task_id, path, signer, created_at) VALUES (?,?,?,?) "
                        "ON CONFLICT(task_id) DO UPDATE SET path = excluded.path, signer = excluded.signer, created_at = excluded.created_at",
                        (t["id"], name, signer, db.now()))
        log(req.con, t["id"], req.user["id"], f"Müşteri imzası alındı: {signer}")
        touch(req.con, t["id"])
    req.publish({"type": "task", "id": t["id"]})
    return {"ok": True}


@route("GET", r"/files/signature/(?P<tid>\w+)")
def signature_file(req):
    get_task(req, req.match["tid"])
    row = req.con.execute("SELECT path FROM signatures WHERE task_id = ?", (req.match["tid"],)).fetchone()
    if not row:
        raise ApiError(404, "not_found", "İmza yok.")
    return req.file(os.path.join(req.cfg.data_dir, "signatures", row["path"]), "image/png")


# ---------- belge doğrulama ve raporlar ----------

_DOCUMENT_TICKET = re.compile(r"(BL-[0-9]{4}-[0-9]{6,})\.([A-Za-z0-9_-]{22})")


@route("POST", "/api/dogrula", auth_required=False)
def verify_document(req):
    """Anahtar doğruysa belgeyi kaynak kayıtlarından yeniden hesaplar."""
    _track_limit(req, channel="document")
    req.body(limit=4096)
    ticket = req.json().get("ticket")
    match = _DOCUMENT_TICKET.fullmatch(ticket) if isinstance(ticket, str) else None
    missing = ApiError(404, "not_found", "Belge bulunamadı.")
    if not match:
        raise missing
    number, key = match.groups()
    with req.con:
        req.con.execute("BEGIN")
        row = req.con.execute("""SELECT d.* FROM document_keys k JOIN documents d ON d.number=k.document_no
            WHERE k.token_hash=? AND k.document_no=?""", (documents.digest(key), number)).fetchone()
        if not row:
            raise missing
        scope = json.loads(row["scope"])
        if scope.get("kind") == "quote" and not commercial.enabled(req.con):
            raise missing
        current = documents.source(req.con, scope)
        if current is None or (row["job_no"] is not None and current["tasks"] == [None]):
            raise missing
        unchanged = hmac.compare_digest(row["content_hash"], documents.digest(documents.canonical(current)))
    return {"status": "Geçerli" if unchanged else "Belge sonradan değişti",
            "number": row["number"], "job_no": wo(row["job_no"]) if row["job_no"] is not None else None,
            "title": row["title"], "customer": row["customer"], "issued_at": row["issued_at"]}


@route("POST", "/api/documents")
def issue_print_document(req):
    """Mevcut teslim ve fotoğraflı müşteri önizlemelerini numaralandırır."""
    body = req.json()
    kind, items = body.get("kind"), body.get("items")
    if (kind not in ("delivery", "customer_preview") or not isinstance(items, list)
            or not all(isinstance(item, dict) and isinstance(item.get("id"), str)
                       and type(item.get("version")) is int for item in items)
            or (kind == "delivery" and not 1 <= len(items) <= 100)):
        raise ApiError(400, "document_scope", "Rapor için geçerli işler seç.")
    uid = req.user["id"]
    with db.tx(req.con):
        tasks = [get_task(req, item["id"]) for item in items]
        ids = sorted({t["id"] for t in tasks})
        stale = ApiError(409, "report_stale", "Rapor verisi değişti. Güncellenen raporu yeniden aç.")
        if len(tasks) != len(ids) or any(t["version"] != item["version"] for t, item in zip(tasks, items)):
            raise stale
        scope = {"kind": kind, "tasks": ids}
        job_no, title, customer = None, "Toplu teslim raporu", ""
        if kind == "customer_preview":
            pid = text_field(body, "project_id", max_len=64)
            project = visible_project(req, pid)
            if ids != sorted(t["id"] for t in reports.jobs(req.con, req.user, pid)):
                raise stale
            scope["project"] = pid
            title, customer = "Fotoğraflı müşteri raporu", project["client"] or project["name"]
        elif len(tasks) == 1:
            task = tasks[0]
            project = documents.project_source(req.con, task["project_id"])
            job_no, title, customer = task["no"], task["title"], project["client"] or project["name"]
        doc = documents.issue(req.con, scope, title, customer, job_no, uid)
        return documents.export(req.con, doc, req.tunnel.snapshot())


@route("POST", "/api/reports")
def create_report(req):
    """Tür ve tarih seçimine göre, yalnızca görünür işlerden rapor düzenler."""
    body = req.json()
    kind = text_field(body, "kind", max_len=30)
    if kind not in reports.TITLES or kind == "automatic":
        raise ApiError(400, "report_kind", "Geçerli bir rapor türü seç.")
    period = kind in ("daily", "weekly", "monthly")
    day = date.fromisoformat(valid_date(body["date"])) if period and "date" in body else date.today()
    if not 2 <= day.year <= 9998:
        raise ApiError(400, "bad_date", "Desteklenen bir rapor tarihi seç.")
    with db.tx(req.con):
        customer, pid = "", None
        if kind == "customer":
            pid = text_field(body, "project_id", max_len=64)
            project = visible_project(req, pid)
            customer = project["client"] or project["name"]
        report, ids = reports.generate(req.con, req.user, kind, day, pid)
        scope = {"kind": kind, "day": day.isoformat(), "project": pid, "tasks": ids}
        doc = documents.issue(req.con, scope, report["title"], customer, actor=req.user["id"])
        return {"report": dict(report, customer=customer),
                "document": documents.export(req.con, doc, req.tunnel.snapshot())}


@route("GET", "/api/reports/schedule")
def get_report_schedule(req):
    """Yöneticinin kendi otomatik rapor ayarını okur."""
    need_manager(req)
    return reports.schedule(req.con, req.user["id"])


@route("PATCH", "/api/reports/schedule")
def update_report_schedule(req):
    """Yöneticinin günlük ya da haftalık teslimat saatini kaydeder."""
    need_manager(req)
    body = req.json()
    freq, clock, weekday = (body.get(key) for key in ("frequency", "send_at", "weekday"))
    if (freq not in ("off", "daily", "weekly") or not isinstance(clock, str)
            or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", clock)
            or type(weekday) is not int or not 0 <= weekday <= 6):
        raise ApiError(400, "report_schedule", "Geçerli bir sıklık, saat ve gün seç.")
    uid = req.user["id"]
    with db.tx(req.con):
        before = reports.schedule(req.con, uid)
        after = {"frequency": freq, "send_at": clock, "weekday": weekday}
        if before != after:
            req.con.execute("""INSERT INTO report_schedules(user_id,frequency,send_at,weekday) VALUES(?,?,?,?)
                ON CONFLICT(user_id) DO UPDATE SET frequency=excluded.frequency,
                    send_at=excluded.send_at,weekday=excluded.weekday""", (uid, freq, clock, weekday))
            audit.record(req.con, uid, "report_schedule", uid, changes=reports.schedule_changes(before, after))
    return after


@route("POST", r"/api/reports/automatic/(?P<nid>\w+)")
def open_automatic_report(req):
    """Yalnızca oturum sahibine gönderilmiş raporun düzenlendiği andaki çıktısını açar."""
    need_manager(req)
    with db.tx(req.con):
        row = req.con.execute("""SELECT d.*,r.report FROM report_runs r JOIN documents d ON d.number=r.document_no
            WHERE r.user_id=? AND r.notice_id=?""", (req.user["id"], req.match["nid"])).fetchone()
        missing = ApiError(404, "not_found", "Otomatik rapor bulunamadı.")
        if not row:
            raise missing
        scope = json.loads(row["scope"])
        visible = {t["id"] for t in reports.jobs(req.con, req.user)}
        if not visible.issuperset(scope["tasks"]):
            raise missing
        return {"report": json.loads(row["report"]), "document": documents.export(req.con, row, req.tunnel.snapshot())}


# ---------- yedek ----------

@route("GET", "/api/backup")
def backup(req):
    need_owner(req)
    tmp = tempfile.mkdtemp(prefix="fototakip-backup-")
    try:
        stamp = datetime.now().strftime("%Y%m%d-%H%M")
        zpath = os.path.join(tmp, f"fototakip-yedek-{stamp}.zip")
        try:
            backups.create(req.con, req.cfg.data_dir, zpath)
            with db.tx(req.con):
                audit.record(req.con, req.user["id"], "backup_downloaded", "backup", os.path.basename(zpath))
        except (ValueError, sqlite3.Error, OSError, zipfile.BadZipFile) as exc:
            raise ApiError(409, "backup_invalid", "Yedek doğrulanamadı. Medya dosyalarını ve boş alanı kontrol edin.") from exc
        return req.file(zpath, "application/zip", download=os.path.basename(zpath), cleanup=tmp)
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


# ---------- AI fotoğraf incelemesi ----------

@route("POST", r"/api/photos/(?P<pid>\w+)/ai-review")
def ai_review_photo(req):
    """Fotoğraf için AI gözlemi. Karar vermez; yalnızca insan incelemesine not üretir."""
    body = req.json()
    con, pid = req.con, req.match["pid"]
    if db.setting(con, "ai_enabled", "0") != "1":
        raise ApiError(409, "ai_disabled", "AI inceleme kapalı. Sahip hesabı Yönetim › Bağlantılar'dan açabilir.")
    t = get_task(req, body.get("task_id", ""))
    if not con.execute("SELECT 1 FROM task_photos WHERE task_id = ? AND photo_id = ?", (t["id"], pid)).fetchone():
        raise ApiError(404, "not_found", "Fotoğraf bu işe ait değil.")
    cached = con.execute("SELECT * FROM ai_reviews WHERE photo_id = ?", (pid,)).fetchone()
    if cached and not (body.get("force") and perms.is_admin(req.user)):
        return {**json.loads(cached["result"]), "by": cached["by_id"], "at": cached["created_at"], "cached": True}
    ph = con.execute("SELECT * FROM photos WHERE id = ?", (pid,)).fetchone()
    p = con.execute("SELECT name FROM projects WHERE id = ?", (t["project_id"],)).fetchone()
    ptype = con.execute("SELECT type FROM task_photos WHERE task_id = ? AND photo_id = ?", (t["id"], pid)).fetchone()["type"]
    context = f"İş: {t['title']}. Müşteri/saha: {p['name'] if p else ''}. Fotoğraf türü: {TYPES[ptype]}."
    try:
        result = ai_review.review_photo(os.path.join(req.cfg.data_dir, "photos", ph["path"]), ph["mime"], context,
                                        api_key=secrets.get(req.cfg.data_dir, "openai_api_key"),
                                        model=db.setting(con, "ai_model", ai_review.DEFAULT_MODEL))
    except ai_review.ReviewError as e:
        raise ApiError(502 if "servis" in str(e) or "limit" in str(e) else 400, "ai_error", str(e), e.extra)
    at = db.now()
    with db.tx(con):
        con.execute("INSERT OR REPLACE INTO ai_reviews(photo_id, model, result, by_id, created_at) VALUES (?,?,?,?,?)",
                    (pid, result["model"], json.dumps(result, ensure_ascii=False), req.user["id"], at))
        crit = sum(1 for o in result["observations"] if o["level"] == "critical")
        log(con, t["id"], req.user["id"], f"AI gözlemi alındı ({TYPES[ptype]} fotoğrafı{f', {crit} kritik not' if crit else ''})")
        touch(con, t["id"])
    req.publish({"type": "task", "id": t["id"]})
    return {**result, "by": req.user["id"], "at": at, "cached": False}


# ---------- entegrasyonlar: AI, tünel, DNS ----------

DEMO_PASSWORD = "demo1234"


def demo_password_users(con) -> list[str]:
    return [r["username"] for r in con.execute("SELECT username, pw_hash FROM users")
            if auth.verify_password(DEMO_PASSWORD, r["pw_hash"])]


def integrations_state(req) -> dict:
    con, d = req.con, req.cfg.data_dir
    key, token = secrets.get(d, "openai_api_key"), secrets.get(d, "tunnel_token")
    return {
        "ai": {"enabled": db.setting(con, "ai_enabled", "0") == "1", "model": db.setting(con, "ai_model", ai_review.DEFAULT_MODEL),
               "key_set": bool(key), "key_hint": secrets.hint(key)},
        "tunnel": {"mode": db.setting(con, "tunnel_mode", "off"), "hostname": db.setting(con, "tunnel_hostname", ""),
                   "autostart": db.setting(con, "tunnel_autostart", "0") == "1", "token_set": bool(token),
                   "token_hint": secrets.hint(token), **{f"run_{k}": v for k, v in req.tunnel.snapshot().items()}},
        "dns": tunnel.read_dns(),
        "demo_password_users": demo_password_users(con),
        "local_port": req.tunnel.port,
        "lan_url": req.h.server.lan_url() if getattr(req.h, "device", False) else None,
        "device_backup": req.h.server.device_backup() if getattr(req.h, "device", False) else None,
    }


@route("GET", "/api/admin/integrations")
def get_integrations(req):
    need_owner(req)
    return integrations_state(req)


@route("PATCH", "/api/admin/integrations")
def update_integrations(req):
    need_owner(req)
    body, con, d = req.json(), req.con, req.cfg.data_dir
    ai = body.get("ai") or {}
    tn = body.get("tunnel") or {}
    def log_integration(changes):
        """Gizli değerler dosyaya hemen yazıldığı için kaydı da ayrı ve hemen yazılır."""
        if changes:
            with db.tx(con):
                audit.record(con, req.user["id"], "integrations", "integrations", "Bağlantılar", changes)
    def secret_change(name, key, value):
        had = bool(secrets.get(d, key))
        secrets.put(d, key, value or None)
        if had or value:
            return [(name, audit.SECRET if had else None, audit.SECRET if value else "Silindi")]
        return []
    if "openai_key" in ai:
        k = (ai["openai_key"] or "").strip()
        if k and not re.fullmatch(r"sk-[A-Za-z0-9_\-]{20,}", k):
            raise ApiError(400, "bad_key", "Bu bir OpenAI API anahtarına benzemiyor (sk- ile başlamalı).")
        log_integration(secret_change("OpenAI anahtarı", "openai_api_key", k))
    if "tunnel_token" in tn:
        tok = (tn["tunnel_token"] or "").strip()
        if tok and not re.fullmatch(r"[A-Za-z0-9_\-=.]{40,}", tok):
            raise ApiError(400, "bad_token", "Cloudflare tünel token'ı geçersiz görünüyor. Zero Trust panelindeki 'cloudflared tunnel run --token' satırının sonundaki uzun değeri yapıştır.")
        log_integration(secret_change("Tünel token'ı", "tunnel_token", tok))
    with db.tx(con):
        diff = []
        def put(key, value, label, default=""):
            old = db.setting(con, key, default)
            db.set_setting(con, key, value)
            if old != value:
                diff.append((label, old == "1" if value in ("0", "1") else old, value == "1" if value in ("0", "1") else value))
        if "enabled" in ai:
            put("ai_enabled", "1" if ai["enabled"] else "0", "Yapay zekâ gözlemi", "0")
        if "model" in ai:
            m = (ai["model"] or "").strip()
            if not re.fullmatch(r"[A-Za-z0-9._:\-]{2,64}", m):
                raise ApiError(400, "bad_model", "Model adı geçersiz.")
            put("ai_model", m, "Yapay zekâ modeli")
        if "mode" in tn:
            if tn["mode"] not in ("off", "quick", "signature", "named"):
                raise ApiError(400, "bad_mode", "Tünel türü off, quick, signature veya named olmalı.")
            put("tunnel_mode", tn["mode"], "Tünel türü", "off")
        if "hostname" in tn:
            h = (tn["hostname"] or "").strip().lower()
            for prefix in ("https://", "http://"):
                if h.startswith(prefix):
                    h = h[len(prefix):]
            h = h.strip("/")
            if h and not re.fullmatch(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+", h):
                raise ApiError(400, "bad_hostname", "Alan adı geçersiz (ör. is.alanadin.com).")
            put("tunnel_hostname", h, "Tünel alan adı")
        if "autostart" in tn:
            put("tunnel_autostart", "1" if tn["autostart"] else "0", "Tüneli açılışta başlat", "0")
        if diff:
            audit.record(con, req.user["id"], "integrations", "integrations", "Bağlantılar", diff)
    if body.get("dns"):
        try:
            tunnel.write_dns(body["dns"])
        except ValueError as e:
            raise ApiError(400, "dns", str(e))
        except OSError as e:
            raise ApiError.formatted(500, "dns_write", "DNS dosyası yazılamadı: {reason}",
                                     reason=e.strerror)
        log_integration([("DNS sunucuları", None, "Güncellendi")])
    req.publish({"type": "settings"})
    return integrations_state(req)


def start_tunnel(con, cfg, tun) -> dict:
    mode = db.setting(con, "tunnel_mode", "off")
    if mode == "off":
        raise ApiError(400, "tunnel_off", "Önce tünel türünü seç.")
    users = demo_password_users(con)
    if users:
        raise ApiError.formatted(409, "demo_passwords", "Örnek hesapların parolası hâlâ demo1234: {users}. İnternete açmadan önce bu hesapların parolasını değiştir ya da hesapları kullanma.",
                                 users=users)
    return tun.start(mode, secrets.get(cfg.data_dir, "tunnel_token"), db.setting(con, "tunnel_hostname", ""))


@route("POST", "/api/admin/tunnel/start")
def tunnel_start(req):
    need_owner(req)
    start_tunnel(req.con, req.cfg, req.tunnel)
    with db.tx(req.con):
        audit.record(req.con, req.user["id"], "tunnel_started", "tunnel", "Tünel",
                     [("Tür", None, db.setting(req.con, "tunnel_mode", "off"))])
    return integrations_state(req)


@route("POST", "/api/admin/tunnel/stop")
def tunnel_stop(req):
    need_owner(req)
    req.tunnel.stop()
    with db.tx(req.con):
        audit.record(req.con, req.user["id"], "tunnel_stopped", "tunnel", "Tünel")
    return integrations_state(req)


@route("POST", r"/api/admin/users/(?P<uid>\w+)/password")
def reset_user_password(req):
    """Yönetici, yönetebildiği bir kişinin parolasını sıfırlar."""
    new = password_field(req.json())
    target = req.con.execute("SELECT * FROM users WHERE id = ?", (req.match["uid"],)).fetchone()
    if not target:
        raise ApiError(404, "not_found", "Kişi bulunamadı.")
    if not perms.can_manage_user(req.user, target):
        raise ApiError(403, "forbidden", "Bu kişinin parolasını değiştirme yetkin yok.")
    if len(new) < 8:
        raise ApiError(400, "weak_password", "Yeni parola en az 8 karakter olmalı.")
    with db.tx(req.con):
        req.con.execute("UPDATE users SET pw_hash = ? WHERE id = ?", (auth.hash_password(new), req.match["uid"]))
        # o kişinin diğer oturumları kapanır; kendi parolasını değiştiren yönetici açık kalır
        req.con.execute("DELETE FROM sessions WHERE user_id = ? AND token != ?", (req.match["uid"], req.token or ""))
        audit.record(req.con, req.user["id"], "password_reset", f"user:{target['id']}", user_label(target),
                     [("Parola", audit.SECRET, audit.SECRET), ("Oturumlar", None, "Kapatıldı")])
    return {"ok": True}


# ---------- ticari modüller: malzeme ve stok ----------

def need_commercial(con):
    if not commercial.enabled(con):
        raise ApiError(404, "not_found", "Böyle bir uç nokta yok.")


def bounded_integer(value, label, maximum, minimum=0):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ApiError.formatted(400, "bad_number", "{label} için geçerli bir değer gir.",
                                 labels=("label",), label=label)
    return value


def commercial_choice(value, choices, label):
    if value not in choices:
        raise ApiError.formatted(400, "bad_choice", "{label} için geçerli bir seçenek seç.",
                                 labels=("label",), label=label)
    return value


def commercial_id(body, key):
    value = body.get(key)
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_]{1,64}", value):
        raise ApiError(400, "bad_id", "Geçerli bir kayıt seç.")
    return value


def commercial_material(con, mid):
    row = con.execute("SELECT * FROM materials WHERE id=?", (mid,)).fetchone()
    if row is None:
        raise ApiError(404, "not_found", "Malzeme bulunamadı.")
    return row


@route("GET", "/api/commercial/stock")
def commercial_stock(req):
    """Yönetici tüm depoları, diğer roller yalnızca kendi zimmetindeki stoğu görür."""
    con = req.con
    with con:
        con.execute("BEGIN")
        need_commercial(con)
        admin = perms.is_admin(req.user)
        own = commercial.own_warehouse(con, req.user["id"])
        stores = con.execute("""SELECT w.id,w.user_id,u.name AS person FROM warehouses w
            LEFT JOIN users u ON u.id=w.user_id ORDER BY w.user_id IS NOT NULL,u.name,w.id""") if admin else ()
        warehouses = [dict(id=row["id"], user_id=row["user_id"], name=commercial.store_label(row)) for row in stores]
        rows = list(commercial.stock_rows(con, None if admin else own["id"])) if admin or own else []
        stock = {}
        for row in rows:
            stock.setdefault(row["material_id"], {})[row["warehouse_id"]] = row["quantity"]
        query = tr_key(req.query.get("q", "").strip())
        items = []
        for material in con.execute("SELECT * FROM materials ORDER BY name,id"):
            amounts = stock.get(material["id"], {})
            if not admin and not amounts:
                continue
            if query and not any(query in tr_key(material[k] or "") for k in ("name", "code")):
                continue
            keys = material.keys() if admin else ("id", "name", "unit", "code")
            items.append({**{k: material[k] for k in keys}, "stock": amounts, "quantity": sum(amounts.values())})
        return {"materials": items, "warehouses": warehouses, "own_warehouse": own["id"] if own else None}


@route("POST", "/api/commercial/materials")
@route("PATCH", r"/api/commercial/materials/(?P<mid>\w+)")
def edit_commercial_material(req):
    need_manager(req)
    con, body = req.con, req.json()
    mid = req.match.get("mid")
    with db.tx(con):
        need_commercial(con)
        before = dict(commercial_material(con, mid)) if mid else {}
        data = {**before, **body}
        name = text_field(data, "name", max_len=120)
        unit = text_field(data, "unit", max_len=24)
        code = text_field(data, "code", required=False, max_len=120) or None
        critical = bounded_integer(data.get("critical", 0), "Kritik seviye", commercial.MAX_QUANTITY)
        purchase = bounded_integer(data.get("purchase", 0), "Alış fiyatı", commercial.MAX_PRICE)
        sale = bounded_integer(data.get("sale", 0), "Satış fiyatı", commercial.MAX_PRICE)
        if code and con.execute("SELECT 1 FROM materials WHERE code=? AND id<>?", (code, mid or "")).fetchone():
            raise ApiError(409, "duplicate_code", "Bu kod başka bir malzemeye ait.")
        mid = mid or db.new_id()
        con.execute("""INSERT INTO materials(id,name,unit,code,critical,purchase,sale) VALUES (?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET name=excluded.name,unit=excluded.unit,code=excluded.code,
            critical=excluded.critical,purchase=excluded.purchase,sale=excluded.sale""",
                    (mid, name, unit, code, critical, purchase, sale))
        after = dict(commercial_material(con, mid))
        labels = {"name": "Ad", "unit": "Birim", "code": "Kod", "critical": "Kritik seviye (binde)",
                  "purchase": "Alış fiyatı (kuruş)", "sale": "Satış fiyatı (kuruş)"}
        diff = [(label, before.get(k), after[k]) for k, label in labels.items() if before.get(k) != after[k]]
        if diff:
            audit.record(con, req.user["id"], "material_updated" if before else "material_created", mid, name, diff)
    req.publish({"type": "refresh"})
    return after


@route("POST", "/api/commercial/warehouses")
def create_commercial_warehouse(req):
    need_manager(req)
    uid = commercial_id(req.json(), "user_id")
    con = req.con
    with db.tx(con):
        need_commercial(con)
        person = con.execute("SELECT name FROM users WHERE id=? AND active=1", (uid,)).fetchone()
        if not person:
            raise ApiError(404, "not_found", "Kişi bulunamadı.")
        existing = commercial.own_warehouse(con, uid)
        if existing:
            return {"id": existing["id"]}
        wid = db.new_id()
        con.execute("INSERT INTO warehouses(id,user_id) VALUES (?,?)", (wid, uid))
        audit.record(con, req.user["id"], "warehouse_created", wid, person["name"])
    req.publish({"type": "refresh"})
    return {"id": wid}


def commercial_warehouse(con, wid):
    row = con.execute("SELECT * FROM warehouses WHERE id=?", (wid,)).fetchone()
    if row is None:
        raise ApiError(404, "not_found", "Depo bulunamadı.")
    return row["id"]


def record_stock_move(req, material, kind, quantity, source, destination, reason, task=None):
    con, uid = req.con, req.user["id"]
    if source and commercial.balance(con, material["id"], source) < quantity:
        raise ApiError(409, "negative_stock", "Depodaki stok bu işlem için yetersiz.")
    before = commercial.balance(con, material["id"])
    cost = commercial.half_up(quantity * material["purchase"], commercial.UNIT_SCALE)
    mid, now = db.new_id(), db.now()
    con.execute("""INSERT INTO stock_moves(id,material_id,source_id,destination_id,kind,quantity,unit_cost,cost,
        task_id,job_no,actor_id,created_at,reason) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (mid, material["id"], source, destination, kind, quantity, material["purchase"], cost,
                 task["id"] if task else None, task["no"] if task else None, uid, now, reason))
    after = before + quantity * (int(destination is not None) - int(source is not None))
    if after < material["critical"] <= before:
        amount = f"{after // 1000},{after % 1000:03d}".rstrip("0").rstrip(",")
        commercial.manager_notice(con, "stock", "Kritik stok", f"{material['name']} · {amount} {material['unit']}")
    kinds = {"in": "Giriş", "out": "Çıkış", "transfer": "Transfer", "use": "İşe kullanım", "adjust": "Düzeltme"}
    audit.record(con, uid, "stock_moved", mid, material["name"],
                 [("Hareket", None, kinds[kind]), ("Miktar (binde)", None, quantity),
                  ("Kaynak depo", None, source), ("Hedef depo", None, destination),
                  ("İş", None, wo(task["no"]) if task else None)], reason=reason)
    return mid


@route("GET", "/api/commercial/moves")
def list_commercial_moves(req):
    need_manager(req)
    before = req.query.get("before")
    if before is not None:
        if not re.fullmatch(r"[0-9]{1,18}", before):
            raise ApiError(400, "bad_cursor", "Geçersiz hareket sayfası.")
        before = int(before)
    with req.con:
        req.con.execute("BEGIN")
        need_commercial(req.con)
        mid = req.query.get("material")
        if mid:
            commercial_material(req.con, mid)
        rows = req.con.execute("""SELECT s.rowid AS cursor,s.*,m.name,m.unit,u.name AS actor FROM stock_moves s
            JOIN materials m ON m.id=s.material_id JOIN users u ON u.id=s.actor_id
            WHERE (? IS NULL OR s.material_id=?) AND (? IS NULL OR s.rowid<?)
            ORDER BY s.rowid DESC LIMIT 101""", (mid, mid, before, before)).fetchall()
        return {"moves": [{k: row[k] for k in row.keys() if k != "cursor"} for row in rows[:100]],
                "before": str(rows[99]["cursor"]) if len(rows) > 100 else None}


@route("POST", "/api/commercial/moves")
def create_commercial_move(req):
    need_manager(req)
    body, con = req.json(), req.con
    kind = commercial_choice(body.get("kind"), ("in", "out", "transfer", "adjust"), "Hareket türü")
    reason = text_field(body, "reason", max_len=300)
    raw_quantity = body.get("quantity")
    if kind == "adjust" and type(raw_quantity) is int and raw_quantity < 0:
        raise ApiError(409, "negative_stock", "Depo stoğu sıfırın altına inemez.")
    quantity = bounded_integer(raw_quantity, "Miktar", commercial.MAX_QUANTITY, int(kind != "adjust"))
    with db.tx(con):
        need_commercial(con)
        material = commercial_material(con, commercial_id(body, "material_id"))
        warehouse = commercial_warehouse(con, commercial_id(body, "warehouse_id"))
        source = warehouse if kind in ("out", "transfer") else None
        destination = warehouse if kind == "in" else None
        if kind == "transfer":
            destination = commercial_warehouse(con, commercial_id(body, "to_id"))
            if source == destination:
                raise ApiError(400, "same_warehouse", "Transfer için farklı iki depo seç.")
        if kind == "adjust":
            delta = quantity - commercial.balance(con, material["id"], warehouse)
            if delta == 0:
                raise ApiError(400, "no_adjustment", "Depo stoğu zaten bu miktarda.")
            source, destination = (warehouse, None) if delta < 0 else (None, warehouse)
            quantity = abs(delta)
        mid = record_stock_move(req, material, kind, quantity, source, destination, reason)
    req.publish({"type": "refresh"})
    return {"id": mid}


@route("GET", r"/api/commercial/tasks/(?P<tid>\w+)/materials")
def task_commercial_materials(req):
    con = req.con
    with con:
        con.execute("BEGIN")
        need_commercial(con)
        task = get_task(req, req.match["tid"])
        admin = perms.is_admin(req.user)
        rows = con.execute("""SELECT s.id,s.material_id,s.quantity,s.reason,s.created_at,s.cost,s.unit_cost,
                m.name,m.unit,u.name AS actor FROM stock_moves s
            JOIN materials m ON m.id=s.material_id JOIN users u ON u.id=s.actor_id
            WHERE s.task_id=? AND (? OR s.actor_id=?) ORDER BY s.created_at DESC,s.rowid DESC""",
                           (task["id"], admin, req.user["id"])).fetchall()
        items = [{k: row[k] for k in row.keys() if admin or k not in ("cost", "unit_cost")} for row in rows]
        result = {"usage": items}
        if admin:
            plan = commercial.lines_with_amounts(con.execute("SELECT " + commercial.LINE_COLUMNS +
                " FROM task_cost_plan WHERE task_id=? ORDER BY position", (task["id"],)))
            result.update(cost=sum(row["cost"] for row in rows), currency="TRY", plan=plan)
        return result


@route("POST", r"/api/commercial/tasks/(?P<tid>\w+)/materials")
def use_commercial_material(req):
    con, tid = req.con, req.match["tid"]
    get_task(req, tid, for_write=True)
    body = req.json()
    with db.tx(con):
        need_commercial(con)
        task = get_task(req, tid, for_write=True)
        mid = commercial_id(body, "material_id")
        own = commercial.own_warehouse(con, req.user["id"])
        if not own or not con.execute("""SELECT 1 FROM stock_moves WHERE material_id=? AND destination_id=?
            LIMIT 1""", (mid, own["id"])).fetchone():
            raise ApiError(404, "not_found", "Zimmette malzeme bulunamadı.")
        quantity = bounded_integer(body.get("quantity"), "Miktar", commercial.MAX_QUANTITY, 1)
        reason = text_field(body, "reason", max_len=300)
        material = commercial_material(con, mid)
        movement = record_stock_move(req, material, "use", quantity, own["id"], None, reason, task)
        log(con, tid, req.user["id"], f"Malzeme kullandı: {material['name']}")
        touch(con, tid)
    req.publish({"type": "task", "id": tid})
    return {"id": movement}


# ---------- ticari modüller: teklif ----------

def get_quote(req):
    row = commercial.quote_row(req.con, req.match["qid"])
    if not row:
        raise ApiError(404, "not_found", "Teklif bulunamadı.")
    return row


def quote_summary(row, today):
    return {**{k: row[k] for k in ("id", "project_id", "title", "customer", "valid_until", "updated_at",
                                    "approved_at", "approved_by", "task_id", "converted_at")},
            "status": commercial.quote_status(row, today)}


def quote_detail(con, row):
    today, now = date.today().isoformat(), db.now()
    lines = commercial.quote_lines(con, row["id"])
    links = con.execute("""SELECT id,created_at,expires_at,revoked_at FROM quote_links
        WHERE quote_id=? ORDER BY created_at DESC,rowid DESC""", (row["id"],))
    summary = quote_summary(row, today)
    if summary["task_id"] and not con.execute("SELECT 1 FROM tasks WHERE id=? AND deleted_at IS NULL",
                                               (summary["task_id"],)).fetchone():
        summary["task_id"] = None
    return dict(summary, lines=lines, totals=commercial.totals(lines), currency="TRY", editable=row["status"] == "draft",
                links=[dict(r, active=not r["revoked_at"] and r["expires_at"] > now
                            and row["valid_until"] >= today and row["status"] in ("sent", "approved"))
                       for r in links])


def validate_quote_lines(con, rows):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 100:
        raise ApiError(400, "bad_lines", "Teklife 1 ile 100 arasında kalem ekle.")
    for row in rows:
        if not isinstance(row, dict):
            raise ApiError(400, "bad_lines", "Teklif kalemlerini kontrol et.")
        kind = commercial_choice(row.get("kind"), commercial.LINE_KINDS, "Kalem türü")
        material = None
        if kind == "material":
            material = commercial_material(con, commercial_id(row, "material_id"))
        label = text_field(row, "label", required=material is None, max_len=160)
        unit = text_field(row, "unit", required=False, max_len=24)
        quantity = bounded_integer(row.get("quantity"), "Miktar", commercial.MAX_QUANTITY, 1)
        price = bounded_integer(row.get("unit_price", material["sale"] if material else None),
                                "Birim fiyat", commercial.MAX_PRICE)
        discount = bounded_integer(row.get("discount_rate", 0), "Satır indirimi", commercial.RATE_SCALE)
        vat = row.get("vat_rate")
        if type(vat) is not int or vat not in (0, 1, 10, 20):
            raise ApiError(400, "bad_vat", "KDV oranı %0, %1, %10 veya %20 olabilir.")
        yield (kind, label or material["name"], material["id"] if material else None,
               unit or (material["unit"] if material else "adet"), quantity, price, discount, vat)


@route("GET", "/api/commercial/quotes")
def list_commercial_quotes(req):
    need_manager(req)
    today = date.today().isoformat()
    with req.con:
        req.con.execute("BEGIN")
        need_commercial(req.con)
        rows = req.con.execute("SELECT *,customer_name AS customer FROM quotes ORDER BY updated_at DESC,rowid DESC")
        return {"quotes": [{k: v for k, v in quote_summary(row, today).items() if k != "task_id"} for row in rows]}


@route("GET", r"/api/commercial/quotes/(?P<qid>\w+)")
def show_commercial_quote(req):
    need_manager(req)
    with req.con:
        req.con.execute("BEGIN")
        need_commercial(req.con)
        return quote_detail(req.con, get_quote(req))


@route("POST", "/api/commercial/quotes")
@route("PATCH", r"/api/commercial/quotes/(?P<qid>\w+)")
def save_commercial_quote(req):
    need_manager(req)
    con, body = req.con, req.json()
    existing = req.match.get("qid")
    title = text_field(body, "title", max_len=160)
    valid_until = valid_date(body.get("valid_until"))
    if valid_until < date.today().isoformat():
        raise ApiError(400, "bad_validity", "Geçerlilik tarihi bugün veya sonrası olmalı.")
    with db.tx(con):
        need_commercial(con)
        before = get_quote(req) if existing else None
        if before and before["status"] != "draft":
            raise ApiError(409, "quote_locked", "Yalnızca taslak teklif düzenlenebilir.")
        pid = commercial_id(body, "project_id")
        customer = visible_project(req, pid)
        customer_name = customer["client"] or customer["name"]
        lines = list(validate_quote_lines(con, body.get("lines")))
        qid, now = existing or db.new_id(), db.now()
        if before:
            con.execute("""UPDATE quotes SET project_id=?,title=?,customer_name=?,valid_until=?,updated_at=?
                WHERE id=?""", (pid, title, customer_name, valid_until, now, qid))
            con.execute("DELETE FROM quote_lines WHERE quote_id=?", (qid,))
        else:
            con.execute("""INSERT INTO quotes(id,project_id,title,customer_name,valid_until,status,created_at,updated_at)
                VALUES (?,?,?,?,?,'draft',?,?)""", (qid, pid, title, customer_name, valid_until, now, now))
        con.executemany("INSERT INTO quote_lines(quote_id,position," + commercial.LINE_COLUMNS +
                        ") VALUES (?,?,?,?,?,?,?,?,?,?)", ((qid, pos, *line) for pos, line in enumerate(lines)))
        result = quote_detail(con, commercial.quote_row(con, qid))
        audit.record(con, req.user["id"], "quote_updated" if existing else "quote_created", qid, title,
                     [("Kalem sayısı", None, len(lines)), ("Toplam (kuruş)", None, result["totals"]["total"])])
    req.publish({"type": "refresh"})
    return result


def set_commercial_quote_status(con, quote, status, actor, approver=None):
    now = db.now()
    con.execute("UPDATE quotes SET status=?,updated_at=?,approved_at=?,approved_by=? WHERE id=?",
                (status, now, now if status == "approved" else None, approver, quote["id"]))
    labels = {"draft": "Taslak", "sent": "Gönderildi", "approved": "Onaylandı", "rejected": "Reddedildi"}
    audit.record(con, actor, "quote_status", quote["id"], quote["title"],
                 [("Durum", labels[quote["status"]], labels[status])])


@route("POST", r"/api/commercial/quotes/(?P<qid>\w+)/status")
def change_commercial_quote_status(req):
    need_manager(req)
    status = commercial_choice(req.json().get("status"), ("sent", "rejected"), "Teklif durumu")
    with db.tx(req.con):
        need_commercial(req.con)
        quote = get_quote(req)
        current = commercial.quote_status(quote, date.today().isoformat())
        if (current, status) not in (("draft", "sent"), ("sent", "rejected")):
            raise ApiError(409, "quote_status", "Teklif bu duruma geçirilemez.")
        set_commercial_quote_status(req.con, quote, status, req.user["id"])
    req.publish({"type": "refresh"})
    return {"ok": True}


@route("POST", r"/api/commercial/quotes/(?P<qid>\w+)/links")
def create_commercial_quote_link(req):
    need_manager(req)
    days = req.json().get("days", 7)
    if type(days) is not int or days not in (1, 7, 30):
        raise ApiError(400, "bad_days", "Bağlantı için 1, 7 veya 30 gün seç.")
    con, uid = req.con, req.user["id"]
    with db.tx(con):
        need_commercial(con)
        quote = get_quote(req)
        if commercial.quote_status(quote, date.today().isoformat()) not in ("draft", "sent", "approved"):
            raise ApiError(409, "quote_status", "Bu teklif için bağlantı oluşturulamaz.")
        address = share_address(req, signing_only=True)
        lid, token = db.new_id(), random_secrets.token_urlsafe(24)
        now = datetime.now(timezone.utc)
        expiry = now + timedelta(days=days)
        if quote["valid_until"] <= expiry.astimezone().date().isoformat():
            end_day = date.fromisoformat(quote["valid_until"]) + timedelta(days=1)
            expiry = min(expiry, datetime.combine(end_day, datetime.min.time()).astimezone(timezone.utc))
        expires = expiry.isoformat(timespec="seconds")
        if quote["status"] == "draft":
            set_commercial_quote_status(con, quote, "sent", uid)
        con.execute("""INSERT INTO quote_links(id,quote_id,token_hash,created_at,expires_at) VALUES (?,?,?,?,?)""",
                    (lid, quote["id"], documents.digest(token), now.isoformat(timespec="seconds"), expires))
        audit.record(con, uid, "quote_link_created", lid, quote["title"], [("Geçerlilik", None, expires)])
    req.publish({"type": "refresh"})
    return {"id": lid, "expires_at": expires, "url": f"{address}/teklif.html#{lid}.{token}"}


@route("DELETE", r"/api/commercial/quotes/(?P<qid>\w+)/links/(?P<lid>\w+)")
def revoke_commercial_quote_link(req):
    need_manager(req)
    con, lid = req.con, req.match["lid"]
    with db.tx(con):
        need_commercial(con)
        quote = get_quote(req)
        row = con.execute("SELECT revoked_at FROM quote_links WHERE id=? AND quote_id=?", (lid, quote["id"])).fetchone()
        if row is None:
            raise ApiError(404, "not_found", "Teklif bağlantısı bulunamadı.")
        if row["revoked_at"] is None:
            con.execute("UPDATE quote_links SET revoked_at=? WHERE id=?", (db.now(), lid))
            audit.record(con, req.user["id"], "quote_link_revoked", lid, quote["title"])
    req.publish({"type": "refresh"})
    return {"ok": True}


def public_quote(req, ticket):
    need_commercial(req.con)
    match = _TRACK_TICKET.fullmatch(ticket) if isinstance(ticket, str) else None
    if match:
        lid, token = match.groups()
        link = req.con.execute("""SELECT quote_id,token_hash FROM quote_links WHERE id=?
            AND revoked_at IS NULL AND expires_at>?""", (lid, db.now())).fetchone()
        if link and hmac.compare_digest(link["token_hash"], documents.digest(token)):
            quote = commercial.quote_row(req.con, link["quote_id"])
            if quote["status"] in ("sent", "approved") and quote["valid_until"] >= date.today().isoformat():
                return quote
    raise _track_gone()


@route("POST", "/api/teklif", auth_required=False)
def view_public_quote(req):
    _track_limit(req, channel="quote")
    req.body(limit=4096)
    ticket = req.json().get("ticket")
    with req.con:
        req.con.execute("BEGIN")
        quote = public_quote(req, ticket)
        return dict(commercial.quote_terms(req.con, quote), approved=quote["status"] == "approved")


@route("POST", "/api/teklif/onay", auth_required=False)
def approve_public_quote(req):
    _track_limit(req, channel="quote")
    req.body(limit=4096)
    body = req.json()
    with db.tx(req.con):
        quote = public_quote(req, body.get("ticket"))
        if quote["status"] == "sent":
            if body.get("approve") is not True:
                raise ApiError(400, "quote_consent", "“Onaylıyorum” kutusunu işaretle.")
            name = text_field(body, "name", max_len=120)
            set_commercial_quote_status(req.con, quote, "approved", None, name)
    req.publish({"type": "refresh"})
    return {"approved": True}


@route("POST", r"/api/commercial/quotes/(?P<qid>\w+)/document")
def print_commercial_quote(req):
    need_manager(req)
    with db.tx(req.con):
        need_commercial(req.con)
        quote = get_quote(req)
        doc = documents.issue(req.con, {"kind": "quote", "quote": quote["id"]}, quote["title"],
                              quote["customer"], actor=req.user["id"])
        return {"terms": commercial.quote_terms(req.con, quote),
                "document": documents.export(req.con, doc, req.tunnel.snapshot())}


@route("POST", r"/api/commercial/quotes/(?P<qid>\w+)/convert")
def convert_commercial_quote(req):
    need_manager(req)
    con, uid = req.con, req.user["id"]
    with db.tx(con):
        need_commercial(con)
        quote = get_quote(req)
        if quote["status"] != "approved":
            raise ApiError(409, "quote_status", "Yalnızca onaylı teklif işe dönüştürülebilir.")
        if quote["converted_at"]:
            if not quote["task_id"]:
                raise ApiError(409, "quote_converted", "Bu tekliften oluşturulan iş kalıcı olarak silindi.")
            task = get_task(req, quote["task_id"])
            return {"id": task["id"], "no": task["no"]}
        task = insert_task(con, req.user, quote["project_id"], quote["title"])
        tid, now = task["id"], db.now()
        con.execute("UPDATE quotes SET task_id=?,converted_at=?,updated_at=? WHERE id=?", (tid, now, now, quote["id"]))
        columns = commercial.LINE_COLUMNS
        con.execute("INSERT INTO task_cost_plan(task_id,position," + columns + ") SELECT ?,position," +
                    columns + " FROM quote_lines WHERE quote_id=?", (tid, quote["id"]))
        con.execute("UPDATE receivables SET task_id=?,job_no=? WHERE quote_id=?", (tid, task["no"], quote["id"]))
        log(con, tid, uid, "Onaylı tekliften oluşturdu")
        audit.record(con, uid, "quote_converted", quote["id"], quote["title"], [("İş", None, wo(task["no"]))])
    req.publish({"type": "task", "id": tid})
    return task


# ---------- ticari modüller: tahsilat ----------

def get_receivable(req):
    row = req.con.execute(commercial.RECEIVABLE_ROWS + " WHERE r.id=?", (req.match["rid"],)).fetchone()
    if not row:
        raise ApiError(404, "not_found", "Alacak bulunamadı.")
    return row


@route("GET", "/api/commercial/receivables")
def list_commercial_receivables(req):
    need_manager(req)
    today = date.today().isoformat()
    status = req.query.get("status")
    if status:
        commercial_choice(status, commercial.RECEIVABLE_STATUSES, "Alacak durumu")
    lower = valid_date(req.query["due_from"]) if "due_from" in req.query else None
    upper = valid_date(req.query["due_to"]) if "due_to" in req.query else None
    if lower and upper and lower > upper:
        raise ApiError(400, "bad_range", "Vade başlangıcı bitişten sonra olamaz.")
    pid = req.query.get("customer")
    with req.con:
        req.con.execute("BEGIN")
        need_commercial(req.con)
        if pid:
            visible_project(req, pid)
        rows = req.con.execute(commercial.RECEIVABLE_ROWS + """
            WHERE (? IS NULL OR r.project_id=?) AND (? IS NULL OR r.due>=?) AND (? IS NULL OR r.due<=?)
            ORDER BY r.due,r.created_at DESC,r.id""", (pid, pid, lower, lower, upper, upper))
        items = [commercial.receivable_data(row, today) for row in rows]
        return {"receivables": [row for row in items if not status or row["status"] == status]}


@route("GET", r"/api/commercial/receivables/(?P<rid>\w+)")
def show_commercial_receivable(req):
    need_manager(req)
    with req.con:
        req.con.execute("BEGIN")
        need_commercial(req.con)
        row = get_receivable(req)
        rows = req.con.execute("""SELECT p.id,p.paid_on,p.amount,p.method,p.note,p.created_at,u.name AS actor
            FROM payments p JOIN users u ON u.id=p.actor_id WHERE p.receivable_id=?
            ORDER BY p.paid_on DESC,p.created_at DESC,p.rowid DESC""", (row["id"],))
        return dict(commercial.receivable_data(row, date.today().isoformat()), payments=[dict(p) for p in rows])


@route("POST", "/api/commercial/receivables")
def create_commercial_receivable(req):
    need_manager(req)
    con, body = req.con, req.json()
    source = commercial_choice(body.get("source"), ("task", "quote"), "Alacak kaynağı")
    source_id = commercial_id(body, "source_id")
    due = valid_date(body.get("due"))
    label = text_field(body, "label", required=False, max_len=160)
    with db.tx(con):
        need_commercial(con)
        task, quote = None, None
        if source == "task":
            task = get_task(req, source_id)
            linked = con.execute("SELECT id FROM quotes WHERE task_id=?", (source_id,)).fetchone()
            if linked:
                quote = commercial.quote_row(con, linked["id"])
        else:
            quote = commercial.quote_row(con, source_id)
            if not quote:
                raise ApiError(404, "not_found", "Teklif bulunamadı.")
            if quote["task_id"]:
                task = con.execute("SELECT id,no,title,project_id FROM tasks WHERE id=?", (quote["task_id"],)).fetchone()
        if quote:
            if quote["status"] != "approved":
                raise ApiError(409, "quote_status", "Alacak için onaylı teklif seç.")
            amount = commercial.totals(commercial.quote_lines(con, quote["id"]))["total"]
            if not amount:
                raise ApiError(400, "bad_amount", "Teklif tutarı sıfır. Bu tekliften alacak oluşturulamaz.")
        else:
            amount = bounded_integer(body.get("amount"), "Alacak tutarı", commercial.MAX_TOTAL, 1)
        tid, qid = task["id"] if task else None, quote["id"] if quote else None
        if con.execute("SELECT 1 FROM receivables WHERE task_id=? OR quote_id=?", (tid, qid)).fetchone():
            raise ApiError(409, "duplicate_receivable", "Bu iş veya teklif için alacak zaten kayıtlı.")
        rid, origin = db.new_id(), quote if quote else task
        label = label or origin["title"]
        con.execute("""INSERT INTO receivables(id,project_id,task_id,job_no,quote_id,label,amount,due,created_at)
            VALUES (?,?,?,?,?,?,?,?,?)""",
                    (rid, origin["project_id"], tid, task["no"] if task else None, qid, label, amount, due, db.now()))
        audit.record(con, req.user["id"], "receivable_created", rid, label,
                     [("Tutar (kuruş)", None, amount), ("Vade", None, due)])
    req.publish({"type": "refresh"})
    return {"id": rid}


@route("POST", r"/api/commercial/receivables/(?P<rid>\w+)/payments")
def create_commercial_payment(req):
    need_manager(req)
    con, body = req.con, req.json()
    amount = bounded_integer(body.get("amount"), "Ödeme tutarı", commercial.MAX_TOTAL, 1)
    method = commercial_choice(body.get("method"), commercial.PAYMENT_METHODS, "Ödeme yöntemi")
    paid_on = valid_date(body.get("paid_on"))
    note = text_field(body, "note", required=False, max_len=300)
    with db.tx(con):
        need_commercial(con)
        row = get_receivable(req)
        if amount > row["amount"] - row["paid"]:
            raise ApiError(400, "overpayment", "Ödeme kalan alacak tutarını aşamaz.")
        pid = db.new_id()
        con.execute("""INSERT INTO payments(id,receivable_id,paid_on,amount,method,note,actor_id,created_at)
            VALUES (?,?,?,?,?,?,?,?)""", (pid, row["id"], paid_on, amount, method, note, req.user["id"], db.now()))
        methods = {"cash": "Nakit", "transfer": "Havale", "card": "Kart", "other": "Diğer"}
        audit.record(con, req.user["id"], "payment_created", pid, row["label"],
                     [("Tutar (kuruş)", None, amount), ("Yöntem", None, methods[method]), ("Tarih", None, paid_on)])
    req.publish({"type": "refresh"})
    return {"id": pid}
