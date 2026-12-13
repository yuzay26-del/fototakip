"""APK özel alanında günlük yedek. Yalnızca uygulamanın ürettiği arşiv geri alınır."""
from contextlib import closing
from datetime import date
from pathlib import Path
import os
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
    return ROOT / marker.read_text() if marker.exists() else ROOT


def restore():
    if not PENDING.exists():
        return
    stage = Path(tempfile.mkdtemp(dir=ROOT, prefix="restored-"))
    try:
        with zipfile.ZipFile(ARCHIVE) as z:
            for name in z.namelist():
                parts = Path(name).parts
                if name != "fototakip.db" and not (len(parts) == 2 and parts[0] in
                        {"signatures", "photos", "backgrounds"} and parts[1] != ".."):
                    raise ValueError("Geçersiz yedek")
            z.extractall(stage)
        with closing(db.connect(str(stage / "fototakip.db"))) as con:
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Yedek doğrulanamadı")
            db.set_setting(con, "tunnel_autostart", "0")
        tmp = ROOT / "current.tmp"
        tmp.write_text(stage.name)
        tmp.replace(ROOT / "current")
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    finally:
        PENDING.unlink(missing_ok=True)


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
                PENDING.touch()
            elif action == "cancel":
                PENDING.unlink(missing_ok=True)
            else:
                raise api.ApiError(400, "invalid", "Geçersiz yedek işlemi.")
    return state()
