"""SQLite bağlantısı, şema ve küçük yardımcılar.

Yalnızca Python standart kütüphanesi kullanılır; Termux'ta derleme gerektiren paket yoktur.
"""

from __future__ import annotations

import contextlib
import sqlite3
import threading
import uuid
from datetime import datetime, timezone

SCHEMA_VERSION = 13

SCHEMA = """
CREATE TABLE users (
    id          TEXT PRIMARY KEY,
    username    TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name        TEXT NOT NULL,
    short       TEXT NOT NULL,
    role        TEXT NOT NULL CHECK (role IN ('manager', 'field')),
    pw_hash     TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE TABLE sessions (
    token       TEXT PRIMARY KEY,
    user_id     TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at  TEXT NOT NULL,
    expires_at  TEXT NOT NULL
);
CREATE TABLE projects (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    short       TEXT NOT NULL,
    client      TEXT NOT NULL DEFAULT '',
    contact     TEXT NOT NULL DEFAULT '',
    address     TEXT NOT NULL DEFAULT '',
    lat         REAL,
    lng         REAL,
    created_at  TEXT NOT NULL
);
CREATE TABLE tasks (
    id              TEXT PRIMARY KEY,
    no              INTEGER NOT NULL UNIQUE,
    project_id      TEXT NOT NULL REFERENCES projects(id),
    title           TEXT NOT NULL,
    untitled        INTEGER NOT NULL DEFAULT 0,
    status          TEXT NOT NULL CHECK (status IN ('open', 'progress', 'review', 'done')),
    assignee_id     TEXT REFERENCES users(id),
    due             TEXT NOT NULL,
    priority        TEXT NOT NULL DEFAULT 'normal' CHECK (priority IN ('normal', 'high')),
    rejected_reason TEXT,
    created_by      TEXT NOT NULL,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL,
    version         INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE photos (
    id          TEXT PRIMARY KEY,
    sha256      TEXT NOT NULL UNIQUE,
    path        TEXT NOT NULL,
    thumb_path  TEXT NOT NULL,
    mime        TEXT NOT NULL,
    width       INTEGER,
    height      INTEGER,
    taken_at    TEXT NOT NULL,
    lat         REAL,
    lng         REAL,
    gps_source  TEXT NOT NULL DEFAULT 'none' CHECK (gps_source IN ('exif', 'device', 'project', 'none')),
    uploaded_by TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE TABLE task_photos (
    task_id     TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    photo_id    TEXT NOT NULL REFERENCES photos(id),
    type        TEXT NOT NULL CHECK (type IN ('before', 'progress', 'after', 'issue')),
    created_at  TEXT NOT NULL,
    PRIMARY KEY (task_id, photo_id)
);
CREATE TABLE annotations (
    id          TEXT PRIMARY KEY,
    photo_id    TEXT NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
    x           REAL NOT NULL CHECK (x BETWEEN 0 AND 100),
    y           REAL NOT NULL CHECK (y BETWEEN 0 AND 100),
    text        TEXT NOT NULL,
    by_id       TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE TABLE comments (
    id          TEXT PRIMARY KEY,
    task_id     TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    by_id       TEXT NOT NULL,
    text        TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE TABLE checklist (
    id              TEXT PRIMARY KEY,
    task_id         TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    text            TEXT NOT NULL,
    done            INTEGER NOT NULL DEFAULT 0,
    require_proof   INTEGER NOT NULL DEFAULT 0,
    proof_photo_id  TEXT REFERENCES photos(id),
    sort            INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE activity (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id     TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    by_id       TEXT NOT NULL,
    text        TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE TABLE signatures (
    task_id     TEXT PRIMARY KEY REFERENCES tasks(id) ON DELETE CASCADE,
    path        TEXT NOT NULL,
    signer      TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE TABLE settings (
    key         TEXT PRIMARY KEY,
    value       TEXT NOT NULL
);
CREATE INDEX idx_tasks_project ON tasks(project_id);
CREATE INDEX idx_tasks_assignee ON tasks(assignee_id);
CREATE INDEX idx_tp_photo ON task_photos(photo_id);
CREATE INDEX idx_activity_task ON activity(task_id);
INSERT INTO settings(key, value) VALUES ('auto_rule', '1'), ('next_no', '1');
"""

# Sürüm sürüm göçler. Var olan veriler korunur; yalnızca sütun ve tablo eklenir.
MIGRATIONS = {
    2: """
    ALTER TABLE photos ADD COLUMN gps_accuracy REAL;
    ALTER TABLE photos ADD COLUMN address TEXT;
    ALTER TABLE projects ADD COLUMN address_source TEXT NOT NULL DEFAULT 'manual';
    ALTER TABLE projects ADD COLUMN location_source TEXT NOT NULL DEFAULT 'manual';
    ALTER TABLE projects ADD COLUMN suggested_address TEXT;
    CREATE TABLE geocode_cache (
        key         TEXT PRIMARY KEY,
        address     TEXT NOT NULL,
        raw         TEXT NOT NULL,
        created_at  TEXT NOT NULL
    );
    UPDATE projects SET location_source = 'none' WHERE lat IS NULL;
    UPDATE projects SET address_source = 'none' WHERE address = '';
    """,
    3: """
    CREATE TABLE ai_reviews (
        photo_id    TEXT PRIMARY KEY REFERENCES photos(id) ON DELETE CASCADE,
        model       TEXT NOT NULL,
        result      TEXT NOT NULL,
        by_id       TEXT NOT NULL,
        created_at  TEXT NOT NULL
    );
    INSERT OR IGNORE INTO settings(key, value) VALUES ('ai_enabled', '0'), ('ai_model', 'gpt-4.1-mini'),
        ('tunnel_mode', 'off'), ('tunnel_hostname', ''), ('tunnel_autostart', '0');
    """,
    # 4: rol hiyerarşisi (sahip/yönetici/ekip lideri/teknisyen), ekipler, yetenekler, müşteri ayrıntıları.
    # users tablosundaki rol kısıtı değiştiği için tablo yeniden kurulur (veriler kopyalanır).
    4: """
    CREATE TABLE users_new (
        id          TEXT PRIMARY KEY,
        username    TEXT NOT NULL UNIQUE COLLATE NOCASE,
        name        TEXT NOT NULL,
        short       TEXT NOT NULL,
        role        TEXT NOT NULL CHECK (role IN ('owner', 'manager', 'lead', 'field')),
        pw_hash     TEXT NOT NULL,
        created_at  TEXT NOT NULL,
        lead_id     TEXT REFERENCES users(id) ON DELETE SET NULL,
        phone       TEXT NOT NULL DEFAULT '',
        active      INTEGER NOT NULL DEFAULT 1,
        theme       TEXT NOT NULL DEFAULT ''
    );
    INSERT INTO users_new(id, username, name, short, role, pw_hash, created_at)
        SELECT id, username, name, short, role, pw_hash, created_at FROM users;
    DROP TABLE users;
    ALTER TABLE users_new RENAME TO users;
    CREATE INDEX idx_users_lead ON users(lead_id);
    UPDATE users SET role = 'owner' WHERE id = (SELECT id FROM users WHERE role = 'manager' ORDER BY created_at LIMIT 1);
    ALTER TABLE projects ADD COLUMN phone TEXT NOT NULL DEFAULT '';
    ALTER TABLE projects ADD COLUMN email TEXT NOT NULL DEFAULT '';
    ALTER TABLE projects ADD COLUMN notes TEXT NOT NULL DEFAULT '';
    ALTER TABLE projects ADD COLUMN archived INTEGER NOT NULL DEFAULT 0;
    CREATE TABLE skills (
        id      TEXT PRIMARY KEY,
        name    TEXT NOT NULL UNIQUE COLLATE NOCASE,
        icon    TEXT NOT NULL DEFAULT 'wrench',
        color   TEXT NOT NULL DEFAULT '#64748B',
        sort    INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE user_skills (
        user_id   TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        skill_id  TEXT NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
        PRIMARY KEY (user_id, skill_id)
    );
    ALTER TABLE tasks ADD COLUMN skill_id TEXT REFERENCES skills(id) ON DELETE SET NULL;
    INSERT INTO skills(id, name, icon, color, sort) VALUES
        ('sk_elektrik', 'Elektrik', 'bolt', '#D97706', 1),
        ('sk_tesisat', 'Tesisat', 'drop', '#0284C7', 2),
        ('sk_klima', 'Klima', 'snow', '#0891B2', 3),
        ('sk_boya', 'Boya', 'brush', '#C026D3', 4),
        ('sk_yapi', 'Yapı', 'brick', '#B45309', 5),
        ('sk_ag', 'Ağ ve telekom', 'wifi', '#4F46E5', 6)
    """,
    # 5: kişisel arka plan ('' = mesleğe göre, 'none', 'pal:<palet>', 'photo:<sürüm>') ve sahibin arka plan kuralları.
    5: """
    ALTER TABLE users ADD COLUMN bg TEXT NOT NULL DEFAULT '';
    INSERT OR IGNORE INTO settings(key, value) VALUES ('bg_enabled', '1'), ('bg_choice', '1'), ('bg_upload', '1')
    """,
    6: """
    CREATE TABLE notices(
        id TEXT PRIMARY KEY, sender TEXT NOT NULL REFERENCES users(id),
        title TEXT NOT NULL, message TEXT NOT NULL, due INTEGER NOT NULL,
        require_ack INTEGER NOT NULL, created_at TEXT NOT NULL
    );
    CREATE TABLE recipients(
        notice_id TEXT NOT NULL REFERENCES notices(id) ON DELETE CASCADE,
        user_id TEXT NOT NULL REFERENCES users(id),
        delivered TEXT, opened TEXT, confirmed TEXT,
        PRIMARY KEY(notice_id,user_id)
    );
    CREATE INDEX recipients_inbox ON recipients(user_id,notice_id);
    ALTER TABLE tasks ADD COLUMN archived INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE tasks ADD COLUMN strict_close INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE tasks ADD COLUMN warranty TEXT;
    ALTER TABLE tasks ADD COLUMN parent_id TEXT REFERENCES tasks(id) ON DELETE SET NULL;
    ALTER TABLE tasks ADD COLUMN repeat_days INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE tasks ADD COLUMN repeat_on TEXT;
    ALTER TABLE tasks ADD COLUMN planner TEXT;
    CREATE INDEX jobs_repeat ON tasks(repeat_on);
    ALTER TABLE tasks ADD COLUMN delivery TEXT NOT NULL DEFAULT '';
    ALTER TABLE tasks ADD COLUMN materials TEXT NOT NULL DEFAULT '';
    ALTER TABLE tasks ADD COLUMN advice TEXT NOT NULL DEFAULT '';
    ALTER TABLE tasks ADD COLUMN started TEXT;
    ALTER TABLE tasks ADD COLUMN hold_reason TEXT NOT NULL DEFAULT '';
    ALTER TABLE tasks ADD COLUMN remind_on TEXT;
    ALTER TABLE users ADD COLUMN availability TEXT NOT NULL DEFAULT 'available'
    """,
    # 7: çöp kutusu. Silinen iş deleted_at ile işaretlenir, saklama süresi dolunca kalıcı silinir.
    7: """
    ALTER TABLE tasks ADD COLUMN deleted_at TEXT;
    ALTER TABLE tasks ADD COLUMN deleted_by TEXT;
    CREATE INDEX tasks_deleted ON tasks(deleted_at);
    INSERT OR IGNORE INTO settings(key, value) VALUES ('trash_days', '30')
    """,
    # 8: işlem geçmişi (fototakip/audit.py). actor_id yabancı anahtar değil: kayıt kişiden bağımsız kalır.
    8: """
    CREATE TABLE audit (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        at        TEXT NOT NULL,
        actor_id  TEXT,
        action    TEXT NOT NULL,
        target    TEXT NOT NULL DEFAULT '',
        label     TEXT NOT NULL DEFAULT '',
        detail    TEXT NOT NULL DEFAULT '[]',
        reason    TEXT NOT NULL DEFAULT ''
    );
    CREATE INDEX audit_at ON audit(at);
    CREATE INDEX audit_action ON audit(action)
    """,
    9: """
    ALTER TABLE tasks ADD COLUMN public_note TEXT NOT NULL DEFAULT '';
    CREATE TABLE share_links (
        id           TEXT PRIMARY KEY,
        task_id      TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
        token_hash   TEXT NOT NULL,
        created_by   TEXT,
        created_at   TEXT NOT NULL,
        expires_at   TEXT NOT NULL,
        revoked_at   TEXT,
        show_photos  INTEGER NOT NULL DEFAULT 0,
        last_seen_at TEXT,
        views        INTEGER NOT NULL DEFAULT 0
    );
    CREATE INDEX idx_share_links_task ON share_links(task_id)
    """,
    10: """
    CREATE TABLE locations (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        parent_id TEXT REFERENCES locations(id),
        kind TEXT NOT NULL CHECK(kind IN ('şube', 'bina', 'blok', 'bölüm')),
        name TEXT NOT NULL,
        address TEXT NOT NULL DEFAULT '',
        lat REAL,
        lng REAL,
        notes TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    );
    CREATE INDEX locations_project ON locations(project_id);
    CREATE INDEX locations_parent ON locations(parent_id);
    ALTER TABLE tasks ADD COLUMN location_id TEXT REFERENCES locations(id);
    CREATE INDEX tasks_location ON tasks(location_id);
    CREATE TABLE satisfaction (
        share_id TEXT PRIMARY KEY REFERENCES share_links(id) ON DELETE CASCADE,
        service INTEGER NOT NULL CHECK(service BETWEEN 1 AND 5),
        staff INTEGER NOT NULL CHECK(staff BETWEEN 1 AND 5),
        timeliness INTEGER NOT NULL CHECK(timeliness BETWEEN 1 AND 5),
        overall INTEGER NOT NULL CHECK(overall BETWEEN 1 AND 5),
        comment TEXT NOT NULL CHECK(length(comment) <= 1000),
        updated_at TEXT NOT NULL
    );
    CREATE TABLE notices_new (
        id TEXT PRIMARY KEY, sender TEXT REFERENCES users(id),
        title TEXT NOT NULL, message TEXT NOT NULL, due INTEGER NOT NULL,
        require_ack INTEGER NOT NULL, created_at TEXT NOT NULL,
        rating_id TEXT UNIQUE REFERENCES satisfaction(share_id) ON DELETE CASCADE,
        CHECK ((sender IS NULL) != (rating_id IS NULL))
    );
    INSERT INTO notices_new(id,sender,title,message,due,require_ack,created_at)
        SELECT id,sender,title,message,due,require_ack,created_at FROM notices;
    DROP TABLE notices;
    ALTER TABLE notices_new RENAME TO notices
    """,
    # 11: doğrulanabilir belgeler ve kişiye özel rapor zamanlaması.
    11: """
    CREATE TABLE documents (
        number TEXT PRIMARY KEY,
        issued_at TEXT NOT NULL,
        scope TEXT NOT NULL,
        content_hash TEXT NOT NULL,
        job_no INTEGER,
        title TEXT NOT NULL,
        customer TEXT NOT NULL,
        share_id TEXT REFERENCES share_links(id) ON DELETE SET NULL
    );
    CREATE UNIQUE INDEX documents_share_content ON documents(share_id, content_hash) WHERE share_id IS NOT NULL;
    CREATE TABLE document_keys (
        id INTEGER PRIMARY KEY,
        token_hash TEXT NOT NULL UNIQUE,
        document_no TEXT NOT NULL REFERENCES documents(number) ON DELETE CASCADE
    );
    CREATE INDEX document_keys_by_document ON document_keys(document_no, id DESC);
    CREATE TABLE report_schedules (
        user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
        frequency TEXT NOT NULL CHECK (frequency IN ('off', 'daily', 'weekly')),
        send_at TEXT NOT NULL,
        weekday INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6)
    );
    CREATE TABLE report_runs (
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        run_date TEXT NOT NULL,
        notice_id TEXT NOT NULL UNIQUE REFERENCES notices(id) ON DELETE CASCADE,
        document_no TEXT NOT NULL REFERENCES documents(number),
        report TEXT NOT NULL,
        PRIMARY KEY (user_id, run_date)
    )
    """,
    12: """
    CREATE TABLE tasks_new (
        id TEXT PRIMARY KEY,
        no INTEGER NOT NULL UNIQUE,
        project_id TEXT NOT NULL REFERENCES projects(id),
        title TEXT NOT NULL,
        untitled INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL CHECK (status IN ('open','progress','hold','review','done')),
        assignee_id TEXT REFERENCES users(id),
        due TEXT NOT NULL,
        priority TEXT NOT NULL DEFAULT 'normal' CHECK (priority IN ('normal','high')),
        rejected_reason TEXT,
        created_by TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        version INTEGER NOT NULL DEFAULT 1,
        skill_id TEXT REFERENCES skills(id) ON DELETE SET NULL,
        archived INTEGER NOT NULL DEFAULT 0,
        strict_close INTEGER NOT NULL DEFAULT 0,
        warranty TEXT,
        parent_id TEXT REFERENCES tasks(id) ON DELETE SET NULL,
        repeat_days INTEGER NOT NULL DEFAULT 0,
        repeat_on TEXT,
        planner TEXT,
        delivery TEXT NOT NULL DEFAULT '',
        materials TEXT NOT NULL DEFAULT '',
        advice TEXT NOT NULL DEFAULT '',
        started TEXT,
        hold_reason TEXT NOT NULL DEFAULT '',
        remind_on TEXT,
        deleted_at TEXT,
        deleted_by TEXT,
        public_note TEXT NOT NULL DEFAULT '',
        location_id TEXT REFERENCES locations(id),
        hold_note TEXT NOT NULL DEFAULT '',
        description TEXT NOT NULL DEFAULT '',
        estimate_minutes INTEGER,
        required_photos TEXT NOT NULL DEFAULT '{}',
        trash_root_id TEXT REFERENCES tasks(id) ON DELETE SET NULL
    );
    INSERT INTO tasks_new
        SELECT id,no,project_id,title,untitled,
            CASE WHEN status IN ('open','progress') AND hold_reason<>'' THEN 'hold' ELSE status END,
            assignee_id,due,priority,rejected_reason,created_by,created_at,updated_at,version,skill_id,
            archived,strict_close,warranty,parent_id,repeat_days,repeat_on,planner,delivery,materials,advice,
            started,CASE WHEN hold_reason<>'' THEN 'other' ELSE '' END,remind_on,deleted_at,deleted_by,
            public_note,location_id,hold_reason,'',NULL,'{}',NULL FROM tasks;
    DROP TABLE tasks;
    ALTER TABLE tasks_new RENAME TO tasks;
    CREATE INDEX idx_tasks_project ON tasks(project_id);
    CREATE INDEX idx_tasks_assignee ON tasks(assignee_id);
    CREATE INDEX jobs_repeat ON tasks(repeat_on);
    CREATE INDEX tasks_deleted ON tasks(deleted_at);
    CREATE INDEX tasks_location ON tasks(location_id);
    CREATE INDEX tasks_parent ON tasks(parent_id);
    CREATE INDEX tasks_trash_root ON tasks(trash_root_id);
    CREATE INDEX tasks_remind ON tasks(remind_on) WHERE status='hold' AND deleted_at IS NULL;
    WITH RECURSIVE tree(id, root, deleted_at, deleted_by) AS (
        SELECT id,id,deleted_at,deleted_by FROM tasks WHERE deleted_at IS NOT NULL
        UNION ALL
        SELECT t.id, tree.root, tree.deleted_at, tree.deleted_by FROM tasks t JOIN tree ON t.parent_id=tree.id
        WHERE t.deleted_at IS NULL
    )
    UPDATE tasks SET (trash_root_id,deleted_at,deleted_by) =
        (SELECT root,deleted_at,deleted_by FROM tree WHERE tree.id=tasks.id)
    WHERE tasks.deleted_at IS NULL AND tasks.id IN (SELECT id FROM tree);
    CREATE TABLE task_templates (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        skill_id TEXT REFERENCES skills(id) ON DELETE SET NULL,
        title TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        checklist TEXT NOT NULL DEFAULT '[]',
        required_photos TEXT NOT NULL DEFAULT '{}',
        estimate_minutes INTEGER,
        priority TEXT NOT NULL DEFAULT 'normal' CHECK (priority IN ('normal','high'))
    );
    CREATE TABLE notices_new (
        id TEXT PRIMARY KEY, sender TEXT REFERENCES users(id),
        title TEXT NOT NULL, message TEXT NOT NULL, due INTEGER NOT NULL,
        require_ack INTEGER NOT NULL, created_at TEXT NOT NULL,
        rating_id TEXT UNIQUE REFERENCES satisfaction(share_id) ON DELETE CASCADE,
        hold_task_id TEXT REFERENCES tasks(id) ON DELETE CASCADE,
        hold_day TEXT,
        UNIQUE (hold_task_id,hold_day),
        CHECK ((sender IS NOT NULL) + (rating_id IS NOT NULL) + (hold_task_id IS NOT NULL) = 1),
        CHECK ((hold_task_id IS NULL) = (hold_day IS NULL))
    );
    INSERT INTO notices_new(id,sender,title,message,due,require_ack,created_at,rating_id)
        SELECT id,sender,title,message,due,require_ack,created_at,rating_id FROM notices;
    DROP TABLE notices;
    ALTER TABLE notices_new RENAME TO notices
    """,
    13: """
    INSERT OR IGNORE INTO settings(key,value) VALUES ('commercial_enabled','0');
    CREATE TABLE materials (
        id TEXT PRIMARY KEY, name TEXT NOT NULL, unit TEXT NOT NULL, code TEXT COLLATE NOCASE UNIQUE,
        critical INTEGER NOT NULL CHECK(critical >= 0),
        purchase INTEGER NOT NULL CHECK(purchase >= 0), sale INTEGER NOT NULL CHECK(sale >= 0)
    );
    CREATE TABLE warehouses (
        id TEXT PRIMARY KEY, user_id TEXT UNIQUE REFERENCES users(id),
        CHECK((id = 'central') = (user_id IS NULL))
    );
    INSERT INTO warehouses(id) VALUES ('central');
    CREATE TABLE stock_moves (
        id TEXT PRIMARY KEY, material_id TEXT NOT NULL REFERENCES materials(id),
        source_id TEXT REFERENCES warehouses(id), destination_id TEXT REFERENCES warehouses(id),
        kind TEXT NOT NULL CHECK(kind IN ('in','out','transfer','use','adjust')),
        quantity INTEGER NOT NULL CHECK(quantity > 0),
        unit_cost INTEGER NOT NULL CHECK(unit_cost >= 0), cost INTEGER NOT NULL CHECK(cost >= 0),
        task_id TEXT REFERENCES tasks(id) ON DELETE SET NULL, job_no INTEGER,
        actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL, reason TEXT NOT NULL,
        CHECK(source_id IS NOT NULL OR destination_id IS NOT NULL),
        CHECK(source_id IS NULL OR destination_id IS NULL OR source_id <> destination_id)
    );
    CREATE INDEX stock_moves_source ON stock_moves(material_id,source_id);
    CREATE INDEX stock_moves_destination ON stock_moves(material_id,destination_id);
    CREATE INDEX stock_moves_task ON stock_moves(task_id);
    CREATE TABLE quotes (
        id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
        title TEXT NOT NULL, customer_name TEXT NOT NULL, valid_until TEXT NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('draft','sent','approved','rejected')),
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
        approved_at TEXT, approved_by TEXT,
        task_id TEXT UNIQUE REFERENCES tasks(id) ON DELETE SET NULL, converted_at TEXT
    );
    CREATE INDEX quotes_customer ON quotes(project_id);
    CREATE TABLE quote_lines (
        quote_id TEXT NOT NULL REFERENCES quotes(id) ON DELETE CASCADE, position INTEGER NOT NULL,
        kind TEXT NOT NULL CHECK(kind IN ('labor','material','custom')), label TEXT NOT NULL,
        material_id TEXT REFERENCES materials(id), unit TEXT NOT NULL,
        quantity INTEGER NOT NULL CHECK(quantity > 0), unit_price INTEGER NOT NULL CHECK(unit_price >= 0),
        discount_rate INTEGER NOT NULL CHECK(discount_rate BETWEEN 0 AND 10000),
        vat_rate INTEGER NOT NULL CHECK(vat_rate IN (0,1,10,20)),
        PRIMARY KEY(quote_id,position)
    );
    CREATE TABLE quote_links (
        id TEXT PRIMARY KEY, quote_id TEXT NOT NULL REFERENCES quotes(id) ON DELETE CASCADE,
        token_hash TEXT NOT NULL, created_at TEXT NOT NULL, expires_at TEXT NOT NULL, revoked_at TEXT
    );
    CREATE INDEX quote_links_quote ON quote_links(quote_id);
    CREATE TABLE task_cost_plan (
        task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE, position INTEGER NOT NULL,
        kind TEXT NOT NULL, label TEXT NOT NULL, material_id TEXT REFERENCES materials(id),
        unit TEXT NOT NULL, quantity INTEGER NOT NULL, unit_price INTEGER NOT NULL,
        discount_rate INTEGER NOT NULL, vat_rate INTEGER NOT NULL,
        PRIMARY KEY(task_id,position)
    );
    CREATE TABLE receivables (
        id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
        task_id TEXT UNIQUE REFERENCES tasks(id) ON DELETE SET NULL, job_no INTEGER,
        quote_id TEXT UNIQUE REFERENCES quotes(id),
        label TEXT NOT NULL, amount INTEGER NOT NULL CHECK(amount > 0),
        due TEXT NOT NULL, created_at TEXT NOT NULL, reminded_on TEXT
    );
    CREATE INDEX receivables_customer ON receivables(project_id);
    CREATE INDEX receivables_due ON receivables(due);
    CREATE TABLE payments (
        id TEXT PRIMARY KEY, receivable_id TEXT NOT NULL REFERENCES receivables(id),
        paid_on TEXT NOT NULL, amount INTEGER NOT NULL CHECK(amount > 0),
        method TEXT NOT NULL CHECK(method IN ('cash','transfer','card','other')),
        note TEXT NOT NULL, actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
    );
    CREATE INDEX payments_receivable ON payments(receivable_id);
    CREATE TABLE notices_new (
        id TEXT PRIMARY KEY, sender TEXT REFERENCES users(id),
        title TEXT NOT NULL, message TEXT NOT NULL, due INTEGER NOT NULL,
        require_ack INTEGER NOT NULL, created_at TEXT NOT NULL,
        rating_id TEXT UNIQUE REFERENCES satisfaction(share_id) ON DELETE CASCADE,
        hold_task_id TEXT REFERENCES tasks(id) ON DELETE CASCADE,
        hold_day TEXT,
        commercial_kind TEXT CHECK(commercial_kind IN ('stock','receivable')),
        UNIQUE (hold_task_id,hold_day),
        CHECK ((sender IS NOT NULL) + (rating_id IS NOT NULL) + (hold_task_id IS NOT NULL) +
               (commercial_kind IS NOT NULL) = 1),
        CHECK ((hold_task_id IS NULL) = (hold_day IS NULL))
    );
    INSERT INTO notices_new(id,sender,title,message,due,require_ack,created_at,rating_id,hold_task_id,hold_day)
        SELECT id,sender,title,message,due,require_ack,created_at,rating_id,hold_task_id,hold_day FROM notices;
    DROP TABLE notices;
    ALTER TABLE notices_new RENAME TO notices
    """,
}
# Tablo yeniden kurulan göçler: yabancı anahtar denetimi göç süresince kapatılır, sonra doğrulanır.
REBUILD_MIGRATIONS = {4, 10, 12, 13}

# SQLite aynı anda tek yazıcıya izin verir; yazmaları süreç içinde sıraya sokuyoruz.
WRITE_LOCK = threading.RLock()


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id() -> str:
    return uuid.uuid4().hex


def connect(path: str) -> sqlite3.Connection:
    con = sqlite3.connect(path, timeout=15, isolation_level=None, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA busy_timeout = 15000")
    return con


def init(path: str) -> None:
    con = connect(path)
    try:
        con.execute("PRAGMA journal_mode = WAL")
        version = con.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise RuntimeError(
                f"Veritabanı sürümü ({version}) bu uygulamadan ({SCHEMA_VERSION}) yeni. Uygulamayı güncelle."
            )
        if version == 0:
            con.executescript(SCHEMA)
            con.execute("PRAGMA user_version = 1")
            version = 1
        for target in range(version + 1, SCHEMA_VERSION + 1):
            rebuild = target in REBUILD_MIGRATIONS
            if rebuild:  # DROP TABLE, bağlı satırları silmesin (oturumlar, işler)
                con.execute("PRAGMA foreign_keys = OFF")
            con.execute("BEGIN IMMEDIATE")
            try:
                for stmt in [x.strip() for x in MIGRATIONS[target].split(";") if x.strip()]:
                    con.execute(stmt)
                if rebuild:
                    bad = con.execute("PRAGMA foreign_key_check").fetchall()
                    if bad:
                        raise RuntimeError(f"Göç {target}: yabancı anahtar hatası {[tuple(r) for r in bad[:3]]}")
                con.execute(f"PRAGMA user_version = {target}")
                con.execute("COMMIT")
            except BaseException:
                con.execute("ROLLBACK")
                raise
            finally:
                if rebuild:
                    con.execute("PRAGMA foreign_keys = ON")
    finally:
        con.close()


@contextlib.contextmanager
def tx(con: sqlite3.Connection):
    """Yazma işlemi: süreç içi kilit + BEGIN IMMEDIATE."""
    with WRITE_LOCK:
        con.execute("BEGIN IMMEDIATE")
        try:
            yield con
        except BaseException:
            con.execute("ROLLBACK")
            raise
        else:
            con.execute("COMMIT")


def setting(con: sqlite3.Connection, key: str, default: str = "") -> str:
    row = con.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(con: sqlite3.Connection, key: str, value: str) -> None:
    con.execute(
        "INSERT INTO settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )


def next_task_no(con: sqlite3.Connection) -> int:
    n = int(setting(con, "next_no", "1"))
    set_setting(con, "next_no", str(n + 1))
    return n


def scrub_backup(dst: sqlite3.Connection) -> None:
    """Yedek kopyasından açık oturumları ve kurulum kodunu çıkarır.

    Oturum anahtarları yedekte kalırsa, zip'i eline geçiren biri parola bilmeden giriş yapabilir.
    VACUUM, silinen satırların dosyanın boş sayfalarında kalmasını da önler.
    """
    dst.execute("DELETE FROM sessions")
    dst.execute("DELETE FROM settings WHERE key IN ('setup_code', 'setup_fails')")
    dst.commit()
    dst.execute("VACUUM")


def is_empty(path: str) -> bool:
    con = connect(path)
    try:
        return con.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
    finally:
        con.close()
