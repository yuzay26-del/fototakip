"""Ortak ZIP oluşturma ve geri yüklenebilirlik denetimleri."""
from contextlib import closing
from pathlib import Path
import re
import sqlite3
import tempfile
import zipfile

from . import db

LIMIT = 8 * 1024**3
MEDIA = re.compile(r"(photos|signatures|backgrounds)/[a-zA-Z0-9_-]+\.[a-zA-Z0-9]+")


class IncompleteMedia(ValueError):
    """Veritabanı bir dosyaya işaret ediyor ama içeriği yok."""


def required(con):
    if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ValueError("Veritabanı bozuk.")
    if con.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Bağlantılı kayıtlar bozuk.")
    if not con.execute("SELECT 1 FROM users WHERE active=1 AND role='owner'").fetchone():
        raise ValueError("Etkin sahip hesabı yok.")
    for table in ("users", "projects", "tasks", "photos", "skills"):
        for (uid,) in con.execute(f"SELECT id FROM {table}"):
            if not isinstance(uid, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+", uid):
                raise ValueError("Kayıt kimliği geçersiz.")
    files = set()
    for folder, sql in (("photos", "SELECT path,thumb_path FROM photos"),
                        ("signatures", "SELECT path FROM signatures")):
        for row in con.execute(sql):
            for name in row:
                member = f"{folder}/{name}"
                if not MEDIA.fullmatch(member):
                    raise ValueError("Geçersiz medya yolu.")
                files.add(member)
    return files


def create(con, data_dir, target):
    root, target = Path(data_dir), Path(target)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        snap = Path(tmp) / "fototakip.db"
        with db.WRITE_LOCK:
            with closing(sqlite3.connect(snap)) as dst:
                con.backup(dst)
                db.scrub_backup(dst)
                files = required(dst)
            files.update("backgrounds/" + f.name for f in (root/"backgrounds").glob("*")
                         if MEDIA.fullmatch("backgrounds/" + f.name))
            if len(files) >= 100000:
                raise ValueError("Dosya sayısı sınırı aşıldı.")
            with zipfile.ZipFile(target, "x") as archive:
                archive.write(snap, "fototakip.db")
                for name in sorted(files):
                    f = root / name
                    if f.parent.is_symlink() or f.is_symlink() or not f.is_file() or not f.stat().st_size:
                        raise IncompleteMedia("Eksik veya boş medya.")
                    archive.write(f, name)
                    if target.stat().st_size > LIMIT:
                        raise ValueError("Yedek boyutu sınırı aşıldı.")
        with zipfile.ZipFile(target) as archive:
            if (target.stat().st_size > LIMIT or archive.testzip() or
                    set(archive.namelist()) != files | {"fototakip.db"} or
                    any(i.file_size == 0 for i in archive.infolist())):
                raise ValueError("Arşiv doğrulanamadı.")
