"""Düzenlenen belgelerin kaynak kayıtları ve doğrulama anahtarları."""

import hashlib
import json
import secrets
from datetime import date

from . import audit, commercial, db

KEYS_PER_DOCUMENT = 20


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def task_sources(con, ids):
    """Belge kapsamındaki işlerin güncel içeriği, her çağrıda aynı sırada."""
    for tid in sorted(ids):
        task = con.execute("""SELECT t.no, t.title, t.status, t.created_at, t.started, t.due,
                    t.delivery, t.materials, t.advice, t.warranty, t.hold_reason, t.public_note,
                    p.client, p.name AS site, p.address, l.name AS location_name,
                    u.id AS assignee_id, u.name AS assignee, u.role AS assignee_role,
                    lead.id AS lead_id, lead.name AS team_lead,
                    s.signer, s.created_at AS signed_at
                FROM tasks t JOIN projects p ON t.project_id=p.id
                LEFT JOIN locations l ON l.id=t.location_id
                LEFT JOIN signatures s ON s.task_id=t.id
                LEFT JOIN users u ON u.id=t.assignee_id
                LEFT JOIN users lead ON lead.id=u.lead_id
                WHERE t.id=? AND t.deleted_at IS NULL""", (tid,)).fetchone()
        if not task:
            yield None
            continue
        history = [dict(row) for row in con.execute("""
            SELECT text, created_at FROM activity WHERE task_id=? AND
            (text LIKE 'Durumu “%' OR text LIKE 'Onayladı%' OR text LIKE 'Beklemeye aldı%'
             OR text LIKE 'Geri gönderdi%' OR text='Çalışmaya devam etti') ORDER BY id""", (tid,))]
        photos = [dict(row) for row in con.execute("""
            SELECT p.id, p.sha256, p.taken_at, tp.type, tp.created_at
            FROM task_photos tp JOIN photos p ON tp.photo_id=p.id
            WHERE tp.task_id=? ORDER BY tp.created_at, p.id""", (tid,))]
        checklist = [dict(row) for row in con.execute("""
            SELECT text, done FROM checklist WHERE task_id=? ORDER BY sort, rowid""", (tid,))]
        yield dict(task, history=history, photos=photos, checklist=checklist)


def project_source(con, pid):
    if pid is None:
        return None
    row = con.execute("SELECT client, name, address FROM projects WHERE id=?", (pid,)).fetchone()
    return dict(row) if row else None


def source(con, scope):
    if scope.get("kind") == "quote":
        quote = commercial.quote_row(con, scope["quote"])
        return commercial.quote_terms(con, quote) if quote else None
    return {"scope": scope, "project": project_source(con, scope.get("project")),
            "tasks": list(task_sources(con, scope["tasks"]))}


def issue(con, scope, title, customer="", job_no=None, actor=None, *, share_id=None):
    """Takip belgesini içerik değişene kadar aynı yazma işlemi içinde yeniden kullanır."""
    content_hash = digest(canonical(source(con, scope)))
    if share_id is not None:
        existing = con.execute("SELECT * FROM documents WHERE share_id=? AND content_hash=?",
                               (share_id, content_hash)).fetchone()
        if existing:
            return existing

    number = int(db.setting(con, "next_document_no", "1"))
    db.set_setting(con, "next_document_no", str(number + 1))
    label = f"BL-{date.today().year}-{number:06d}"
    issued_at = db.now()
    con.execute("""INSERT INTO documents(number,issued_at,scope,content_hash,job_no,title,customer,share_id)
        VALUES(?,?,?,?,?,?,?,?)""",
        (label, issued_at, canonical(scope), content_hash, job_no, title, customer, share_id))
    if actor is not None:
        audit.record(con, actor, "document_issued", label, label)
    return con.execute("SELECT * FROM documents WHERE number=?", (label,)).fetchone()


def export(con, document, tunnel_state):
    """Dışa aktarımda belgeye ait son 20 doğrulama anahtarını saklar."""
    url = None
    if tunnel_state["status"] == "running" and tunnel_state["url"].startswith("https://"):
        token = secrets.token_urlsafe(16)
        con.execute("INSERT INTO document_keys(token_hash,document_no) VALUES(?,?)",
                    (digest(token), document["number"]))
        con.execute("""DELETE FROM document_keys WHERE id IN (
            SELECT id FROM document_keys WHERE document_no=? ORDER BY id DESC LIMIT -1 OFFSET ?
        )""", (document["number"], KEYS_PER_DOCUMENT))
        url = f"{tunnel_state['url']}/dogrula.html#{document['number']}.{token}"
    return {"number": document["number"], "issued_at": document["issued_at"], "url": url}
