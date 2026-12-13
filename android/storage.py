"""APK özel alanında günlük yedek. Yerel ve dışa aktarılan FotoTakip ZIP dosyaları."""
from contextlib import closing
from datetime import date
from pathlib import Path
import os
import re
import stat
import shutil
import sqlite3
import tempfile
import threading
import time
import zipfile

from fototakip import api, db

ROOT = Path(os.environ["FT_DATA"])
ARCHIVE = ROOT / "daily.zip"
PENDING = ROOT / "restore"
LOCK = threading.Lock()
ERROR = ""


def active():
    marker = ROOT / "current"
    if not marker.exists():
        return ROOT
    return managed(marker.read_text())


def managed(name):
    if not re.fullmatch(r"restored-[a-zA-Z0-9_-]+", name):
        raise ValueError("Veri klasörü geçersiz.")
    path = ROOT / name
    if path.is_symlink() or not (path / "fototakip.db").is_file():
        raise ValueError("Veri klasörü bulunamadı.")
    return path


def verify(stage):
    path = str(stage / "fototakip.db")
    with closing(sqlite3.connect(path)) as con:
        con.execute("PRAGMA trusted_schema=OFF")
        if not 1 <= con.execute("PRAGMA user_version").fetchone()[0] <= db.SCHEMA_VERSION:
            raise ValueError("Yedek sürümü desteklenmiyor.")
        if con.execute("SELECT 1 FROM sqlite_master WHERE type IN ('trigger','view') OR upper(sql) LIKE 'CREATE VIRTUAL%'").fetchone():
            raise ValueError("Beklenmeyen veritabanı nesnesi.")
        if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("Yedek doğrulanamadı.")
    db.init(path)
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        reference = str(Path(folder) / "schema.db")
        db.init(reference)
        with closing(db.connect(reference)) as clean, closing(db.connect(path)) as restored:
            for (table,) in clean.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
                def columns(conn):
                    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
                if columns(clean) != columns(restored):
                    raise ValueError("Yedek şeması eksik veya geçersiz.")
    with closing(db.connect(path)) as con:
        if con.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Bağlantılı kayıtlar bozuk.")
        if not con.execute("SELECT 1 FROM users WHERE active=1 AND role='owner'").fetchone():
            raise ValueError("Etkin sahip hesabı yok.")
        for table in ("users", "projects", "tasks", "photos", "skills"):
            for row in con.execute(f"SELECT id FROM {table}"):
                if not re.fullmatch(r"[a-zA-Z0-9_-]+", row[0]):
                    raise ValueError("Kayıt kimliği geçersiz.")
        for folder, sql in (("photos","SELECT path,thumb_path FROM photos"),
                            ("signatures","SELECT path FROM signatures")):
            for row in con.execute(sql):
                for name in row:
                    if not re.fullmatch(r"[a-zA-Z0-9_-]+\.[a-zA-Z0-9]+", name) or not (stage/folder/name).is_file():
                        raise ValueError("Eksik veya geçersiz medya.")
        db.scrub_backup(con)
        db.set_setting(con, "tunnel_autostart", "0")
        db.set_setting(con, "ai_enabled", "0")


def prepare(archive):
    stage = Path(tempfile.mkdtemp(dir=ROOT, prefix="restored-"))
    try:
        with zipfile.ZipFile(archive) as z:
            names = set()
            budget = min(8*1024**3, shutil.disk_usage(ROOT).free - 32*1024**2)
            for info in z.infolist():
                name = info.filename
                budget -= info.file_size
                if (name in names or budget < 0 or len(names) >= 100000 or
                        stat.S_ISLNK(info.external_attr >> 16) or
                        (name != "fototakip.db" and not re.fullmatch(
                            r"(photos|signatures|backgrounds)/[a-zA-Z0-9_-]+\.[a-zA-Z0-9]+", name))):
                    raise ValueError("Yedek içeriği veya boyutu geçersiz.")
                names.add(name)
                target = stage / name
                target.parent.mkdir(exist_ok=True)
                with z.open(info) as src, target.open("xb") as dst:
                    shutil.copyfileobj(src, dst, 256*1024)
            if "fototakip.db" not in names:
                raise ValueError("Veritabanı bulunamadı.")
        verify(stage)
        return stage
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def restore():
    global ERROR
    if not PENDING.exists():
        return
    try:
        requested = PENDING.read_text()
        stage = managed(requested) if requested else prepare(ARCHIVE)
        if requested:
            verify(stage)
        old = active()
        if old != stage:
            (ROOT / "previous").write_text(old.name if old != ROOT else "original")
            tmp = ROOT / "current.tmp"
            tmp.write_text(stage.name)
            tmp.replace(ROOT / "current")
    except Exception:
        ERROR = "Geri yükleme başarısız. Önceki veriler korunuyor."
    finally:
        PENDING.unlink(missing_ok=True)


def cleanup_previous():
    # Yalnızca yeni sunucu açıldıktan sonra, uygulamanın yönettiği verileri kaldır.
    previous = ROOT / "previous"
    if not previous.exists():
        return
    old = previous.read_text()
    if old == "original" and active() != ROOT:
        for folder in ("photos", "signatures", "backgrounds"):
            if (ROOT / folder).is_dir():
                shutil.rmtree(ROOT / folder)
        for f in ("fototakip.db", "fototakip.db-wal", "fototakip.db-shm", "secrets.json"):
            (ROOT / f).unlink(missing_ok=True)
    elif old != "original" and old != active().name:
        shutil.rmtree(managed(old))
    previous.unlink(missing_ok=True)


@api.route("POST", "/api/admin/import", auth_required=False)
def import_zip(req):
    if not getattr(req.h, "device", False):
        raise api.ApiError(403, "device", "Sunucu telefonu gerekli.")
    if not api.needs_setup(req.con):
        if not req.user:
            raise api.ApiError(401, "login", "Oturum açın.")
        api.need_owner(req)
    source = ROOT / "incoming.zip"
    with LOCK:
        try:
            if PENDING.exists():
                raise api.ApiError(409, "pending", "Bekleyen geri yükleme var.")
            stage = prepare(source)
            tmp = ROOT / "restore.tmp"
            tmp.write_text(stage.name)
            tmp.replace(PENDING)
        except api.ApiError:
            raise
        except Exception:
            raise api.ApiError(400, "bad_backup", "Yedek geçersiz, eksik veya boş alan yetersiz.")
        finally:
            source.unlink(missing_ok=True)
    return {"ok": True}


def snapshot(cfg):
    global ERROR
    with LOCK, closing(db.connect(cfg.db_path)) as con:
        if PENDING.exists():
            return
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            target = Path(folder) / "daily.zip"
            with db.WRITE_LOCK:
                with closing(sqlite3.connect(str(Path(folder) / "fototakip.db"))) as dst:
                    con.backup(dst)
                    db.scrub_backup(dst)
                with zipfile.ZipFile(target, "w") as out:
                    out.write(Path(folder) / "fototakip.db", "fototakip.db")
                    for sub in ("photos", "signatures", "backgrounds"):
                        for f in (Path(cfg.data_dir) / sub).glob("*"):
                            if f.is_file() and not f.is_symlink():
                                out.write(f, sub + "/" + f.name)
            with zipfile.ZipFile(target) as z:
                if z.testzip():
                    raise ValueError("Yedek doğrulanamadı")
            target.replace(ARCHIVE)
            ERROR = ""


def daily(cfg):
    global ERROR
    while True:
        try:
            if (ROOT / "auto").exists() and (not ARCHIVE.exists() or
                    date.fromtimestamp(ARCHIVE.stat().st_mtime) < date.today()):
                snapshot(cfg)
        except Exception:
            ERROR = "Yedek alınamadı. Boş alanı kontrol edin."
        time.sleep(900)


def state():
    return {"enabled": (ROOT / "auto").exists(), "pending": PENDING.exists(), "error": ERROR,
            "stamp": int(ARCHIVE.stat().st_mtime) if ARCHIVE.exists() else None}


@api.route("POST", "/api/admin/device-backup")
def manage(req):
    api.need_owner(req)
    if not getattr(req.h, "device", False):
        raise api.ApiError(403, "device", "Yalnızca sunucu telefonundan yönetilebilir.")
    action = req.json().get("action")
    if action == "save":
        try:
            snapshot(req.cfg)
        except (OSError, sqlite3.Error, ValueError):
            raise api.ApiError(409, "storage", "Yedek alınamadı. Boş alanı kontrol edin.")
    else:
        with LOCK:
            flag = ROOT / "auto"
            if action == "enable":
                flag.touch()
                threading.Thread(target=snapshot, args=(req.cfg,), daemon=True).start()
            elif action == "disable":
                flag.unlink(missing_ok=True)
            elif action == "restore" and ARCHIVE.exists():
                if not PENDING.exists():
                    PENDING.touch()
            elif action == "cancel":
                if PENDING.exists() and PENDING.read_text():
                    stage = managed(PENDING.read_text())
                    if stage != active():
                        shutil.rmtree(stage)
                PENDING.unlink(missing_ok=True)
            else:
                raise api.ApiError(400, "invalid", "Geçersiz yedek işlemi.")
    return state()
