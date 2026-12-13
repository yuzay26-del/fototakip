"""APK özel alanında günlük yedek. Yerel ve dışa aktarılan FotoTakip ZIP dosyaları."""
from contextlib import closing
from datetime import date
from pathlib import Path
import os
import re
import stat
import uuid
import shutil
import sqlite3
import tempfile
import threading
import time
import zipfile

from fototakip import api, backups, db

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
        for name in backups.required(con):
            if not (stage/name).is_file() or not (stage/name).stat().st_size:
                raise ValueError("Eksik veya boş medya.")
        db.scrub_backup(con)
        db.set_setting(con, "tunnel_autostart", "0")
        db.set_setting(con, "ai_enabled", "0")


def prepare(archive):
    stage = Path(tempfile.mkdtemp(dir=ROOT, prefix="restored-"))
    try:
        with zipfile.ZipFile(archive) as z:
            names = set()
            budget = min(backups.LIMIT, shutil.disk_usage(ROOT).free - 32*1024**2)
            for info in z.infolist():
                name = info.filename
                budget -= info.file_size
                if (name in names or budget < 0 or len(names) >= 100000 or
                        stat.S_ISLNK(info.external_attr >> 16) or
                        (name != "fototakip.db" and not backups.MEDIA.fullmatch(name))):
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
    for orphan in ROOT.iterdir():
        if re.fullmatch(r"vault-[0-9a-f]{32}|backup-[a-zA-Z0-9_-]{8}", orphan.name) and not orphan.is_symlink():
            shutil.rmtree(orphan, ignore_errors=True)
        elif re.fullmatch(r"vault-[0-9a-f]{32}\.job", orphan.name):
            orphan.unlink(missing_ok=True)
    if not PENDING.exists():
        return
    stage = None
    try:
        requested = PENDING.read_text()
        stage = managed(requested) if requested else local_stage(ARCHIVE)
        if requested:
            verify(stage)
        old = active()
        if old != stage:
            previous = ROOT / "previous"
            keep = False
            database = old / "fototakip.db"
            if database.exists() and not db.is_empty(str(database)):
                try:
                    write_copy(old, ROOT/"recovery.zip")
                except backups.IncompleteMedia:
                    # Eksik medya yüzünden kurtarmayı engelleme. Eski veriyi silme.
                    keep = True
                    ERROR = "Kurtarma kopyası doğrulanamadı. Önceki veri klasörü korundu."
            if keep:
                previous.unlink(missing_ok=True)
            else:
                previous.write_text(old.name if old != ROOT else "original")
            tmp = ROOT / "current.tmp"
            tmp.write_text(stage.name)
            tmp.replace(ROOT / "current")
    except Exception:
        if stage and stage != active():
            shutil.rmtree(stage, ignore_errors=True)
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
            if req.user:  # ilk kurulumdan önceki aktarımda kayıt yeni veriyle birlikte gelir
                with api.db.tx(req.con):
                    api.audit.record(req.con, req.user["id"], "restore_planned", "backup", "Dışarıdan alınan yedek")
        except api.ApiError:
            raise
        except Exception:
            raise api.ApiError(400, "bad_backup", "Yedek geçersiz, eksik veya boş alan yetersiz.")
        finally:
            source.unlink(missing_ok=True)
    return {"ok": True}


def vault(source, target, seal):
    """Android Keystore işini tek kullanımlık uygulama içi dizinde yürüt."""
    job = ROOT / ("vault-" + uuid.uuid4().hex)
    job.mkdir(mode=0o700)
    try:
        os.link(source, job/"input")
        if seal:
            (job/"seal").touch()
        (job/"start").touch()
        (job/"start").replace(job.with_suffix(".job"))
        started = time.monotonic()
        deadline = started + 1800
        while not (job/"ok").exists():
            if not (job/"output").exists() and time.monotonic() - started > 15:
                raise ValueError("Android şifreleme servisi yanıt vermedi.")
            if (job/"failed").exists() or time.monotonic() > deadline:
                raise ValueError("Cihaz anahtarıyla doğrulama başarısız.")
            time.sleep(0.1)
        (job/"output").replace(target)
    finally:
        job.with_suffix(".job").unlink(missing_ok=True)
        shutil.rmtree(job, ignore_errors=True)


def local_stage(path):
    with path.open("rb") as f:
        encrypted = f.read(4) == b"FTL1"
    if not encrypted:
        return prepare(path)  # 1.2 ve önceki ZIP kopyaları
    with tempfile.TemporaryDirectory(dir=ROOT, prefix="backup-") as folder:
        plain = Path(folder)/"plain.zip"
        vault(path, plain, False)
        return prepare(plain)


def history():
    return sorted((p for p in ROOT.glob("daily-????-??-??.zip")
                   if re.fullmatch(r"daily-\d{4}-\d{2}-\d{2}\.zip", p.name) and p.is_file()
                   and not p.is_symlink()), reverse=True)


def write_copy(data, destination):
    with tempfile.TemporaryDirectory(dir=ROOT, prefix="backup-") as folder:
        target = Path(folder)/"plain.zip"
        with closing(db.connect(str(data/"fototakip.db"))) as con:
            backups.create(con, data, target)
        if os.environ.get("FT_VAULT") == "1":
            sealed = Path(folder)/"sealed"
            vault(target, sealed, True)
            target = sealed
        if destination == ARCHIVE and ARCHIVE.exists():
            stamp = date.fromtimestamp(ARCHIVE.stat().st_mtime)
            if stamp != date.today():
                previous = ROOT / f"daily-{stamp}.zip"
                link = Path(folder)/"old"
                with ARCHIVE.open("rb") as f:
                    legacy = f.read(4) != b"FTL1"
                if legacy and os.environ.get("FT_VAULT") == "1":
                    vault(ARCHIVE, link, True)
                else:
                    os.link(ARCHIVE, link)
                os.utime(link, ns=(ARCHIVE.stat().st_atime_ns, ARCHIVE.stat().st_mtime_ns))
                link.replace(previous)
        target.replace(destination)
    if destination == ARCHIVE:
        for old in history()[6:]:
            old.unlink(missing_ok=True)


def snapshot(cfg):
    global ERROR
    with LOCK:
        if PENDING.exists():
            raise ValueError("Geri yükleme bekliyor.")
        try:
            write_copy(Path(cfg.data_dir), ARCHIVE)
        except Exception:
            ERROR = "Yedek doğrulanamadı. Medyayı, boş alanı ve cihaz anahtarını kontrol edin."
            raise
        ERROR = ""


def scheduled(cfg):
    try:
        snapshot(cfg)
    except Exception:
        # snapshot hatayı durum ekranına kaydeder.
        return


def daily(cfg):
    while True:
        if (ROOT / "auto").exists() and (not ARCHIVE.exists() or
                date.fromtimestamp(ARCHIVE.stat().st_mtime) < date.today()):
            scheduled(cfg)
        time.sleep(900)


def choices():
    return {p.name: p for p in [ARCHIVE, ROOT/"recovery.zip", *history()] if p.is_file() and not p.is_symlink()}


def state():
    copies = []
    for name, path in choices().items():
        try:
            with path.open("rb") as f:
                encrypted = f.read(4) == b"FTL1"
            copies.append({"id": name, "stamp": int(path.stat().st_mtime), "encrypted": encrypted})
        except FileNotFoundError:
            continue
    return {"enabled": (ROOT/"auto").exists(), "pending": PENDING.exists(), "error": ERROR,
            "copies": copies, "stamp": int(ARCHIVE.stat().st_mtime) if ARCHIVE.exists() else None}


@api.route("POST", "/api/admin/device-backup")
def manage(req):
    api.need_owner(req)
    if not getattr(req.h, "device", False):
        raise api.ApiError(403, "device", "Yalnızca sunucu telefonundan yönetilebilir.")
    body = req.json()
    action = body.get("action")
    if action == "save":
        try:
            snapshot(req.cfg)
        except (OSError, sqlite3.Error, ValueError, zipfile.BadZipFile):
            raise api.ApiError(409, "storage", ERROR or "Yedek alınamadı. Bekleyen işlemleri kontrol edin.")
    else:
        with LOCK:
            flag = ROOT / "auto"
            if action == "enable":
                flag.touch()
                threading.Thread(target=scheduled, args=(req.cfg,), daemon=True).start()
            elif action == "disable":
                flag.unlink(missing_ok=True)
            elif action == "restore" and not PENDING.exists():
                name = body.get("copy", ARCHIVE.name)
                source = choices().get(name) if isinstance(name, str) else None
                if not source:
                    raise api.ApiError(404, "missing", "Yedek bulunamadı.")
                try:
                    stage = local_stage(source)
                    tmp = ROOT/"restore.tmp"
                    tmp.write_text(stage.name)
                    tmp.replace(PENDING)
                except (OSError, sqlite3.Error, ValueError, zipfile.BadZipFile):
                    raise api.ApiError(409, "invalid", "Yedek açılamadı. Başka bir tarih seçin veya boş alanı kontrol edin.")
            elif action == "cancel":
                if PENDING.exists() and PENDING.read_text():
                    stage = managed(PENDING.read_text())
                    if stage != active():
                        shutil.rmtree(stage)
                PENDING.unlink(missing_ok=True)
            else:
                raise api.ApiError(400, "invalid", "Geçersiz yedek işlemi.")
    with api.db.tx(req.con):
        if action == "restore":
            api.audit.record(req.con, req.user["id"], "restore_planned", "backup", "Telefondaki yedek",
                             [("Kopya", None, body.get("copy", ARCHIVE.name))])
        else:
            api.audit.record(req.con, req.user["id"], "device_backup", "backup", "Telefonda günlük yedek",
                             [("İşlem", None, BACKUP_ACTIONS[action])])
    return state()


BACKUP_ACTIONS = {"save": "Şimdi yedekle", "enable": "Günlük yedek açıldı", "disable": "Günlük yedek kapatıldı",
                  "cancel": "Geri yükleme iptal edildi"}
