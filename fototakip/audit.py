"""İşlem geçmişi (yol haritası 56): yönetim ve güvenlik işlemlerinde kim, ne zaman, ne değişti.

İşin kendi geçmişi (activity) iş ekranında kalır; burada kişi, rol, yetki, ayar, bağlantı, yedek,
müşteri ve silme işlemleri tutulur. Kayıtları yalnızca sahip görür.

Gizli değerler (parola, API anahtarı, tünel token'ı) asla yazılmaz; yalnızca değiştiği yazılır.
KEEP_DAYS günden eski kayıtlar ve MAX_ROWS sınırını aşan en eski kayıtlar bakımda silinir.
"""

from __future__ import annotations

import collections
import json
import threading
import time
from datetime import datetime, timedelta, timezone

from . import db

KEEP_DAYS = 365
MAX_ROWS = 20000
SECRET = "••••"  # gizli değerin yerine yazılır
# Hatalı giriş kayıtları dışarıdan tetiklenebilir; dakikada en fazla bu kadarı yazılır.
NOISE_PER_MINUTE = 60

GROUPS = {"security": "Güvenlik", "users": "Kişiler", "settings": "Ayarlar", "customers": "Müşteriler",
          "tasks": "İşler", "data": "Yedek ve veri", "commercial": "Ticari modüller"}

# eylem → (grup, Türkçe ad)
ACTIONS = {
    "setup": ("security", "İlk kurulumu yaptı"),
    "login_failed": ("security", "Hatalı giriş"),
    "login_locked": ("security", "Giriş kilitlendi"),
    "password_changed": ("security", "Kendi parolasını değiştirdi"),
    "sessions_revoked": ("security", "Oturum kapattı"),
    "password_reset": ("users", "Parola sıfırladı"),
    "user_created": ("users", "Kişi ekledi"),
    "user_updated": ("users", "Kişiyi düzenledi"),
    "settings": ("settings", "Ayar değiştirdi"),
    "integrations": ("settings", "Bağlantı ayarını değiştirdi"),
    "tunnel_started": ("settings", "Tüneli başlattı"),
    "tunnel_stopped": ("settings", "Tüneli durdurdu"),
    "skill_created": ("settings", "Yetenek ekledi"),
    "skill_updated": ("settings", "Yeteneği düzenledi"),
    "skill_deleted": ("settings", "Yeteneği sildi"),
    "customer_created": ("customers", "Müşteri ekledi"),
    "customer_updated": ("customers", "Müşteriyi düzenledi"),
    "customer_deleted": ("customers", "Müşteriyi sildi"),
    "location_created": ("customers", "Lokasyon ekledi"),
    "location_updated": ("customers", "Lokasyonu düzenledi"),
    "location_deleted": ("customers", "Lokasyonu sildi"),
    "task_trashed": ("tasks", "İşi çöp kutusuna taşıdı"),
    "task_restored": ("tasks", "İşi çöpten geri aldı"),
    "task_purged": ("tasks", "İşi kalıcı sildi"),
    "template_created": ("tasks", "İş şablonu ekledi"),
    "template_updated": ("tasks", "İş şablonunu düzenledi"),
    "template_deleted": ("tasks", "İş şablonunu sildi"),
    "share_created": ("tasks", "Takip bağlantısı oluşturdu"),
    "share_revoked": ("tasks", "Takip bağlantısını iptal etti"),
    "material_created": ("commercial", "Malzeme kartı ekledi"),
    "material_updated": ("commercial", "Malzeme kartını düzenledi"),
    "warehouse_created": ("commercial", "Zimmet deposu açtı"),
    "stock_moved": ("commercial", "Stok hareketi kaydetti"),
    "quote_created": ("commercial", "Teklif oluşturdu"),
    "quote_updated": ("commercial", "Teklifi düzenledi"),
    "quote_status": ("commercial", "Teklif durumunu değiştirdi"),
    "quote_link_created": ("commercial", "Teklif bağlantısı oluşturdu"),
    "quote_link_revoked": ("commercial", "Teklif bağlantısını iptal etti"),
    "quote_converted": ("commercial", "Teklifi işe dönüştürdü"),
    "receivable_created": ("commercial", "Alacak kaydetti"),
    "payment_created": ("commercial", "Ödeme kaydetti"),
    "document_issued": ("data", "Belge düzenledi"),
    "report_schedule": ("settings", "Otomatik rapor ayarını değiştirdi"),
    "automatic_report": ("data", "Otomatik rapor oluşturdu"),
    "trash_expired": ("tasks", "Saklama süresi doldu, iş silindi"),
    "bulk": ("tasks", "Toplu işlem yaptı"),
    "backup_downloaded": ("data", "Yedek indirdi"),
    "device_backup": ("data", "Telefon yedeğini yönetti"),
    "restore_planned": ("data", "Geri yükleme planladı"),
}

_noise = collections.deque()
_noise_lock = threading.Lock()


def text(v, limit=200) -> str:
    """Değeri kayıt için kısa metne çevirir."""
    if v is None or v == "":
        return "—"
    if v is True:
        return "Açık"
    if v is False:
        return "Kapalı"
    if isinstance(v, (list, tuple, set)):
        return ", ".join(text(x, limit) for x in v) or "—"
    s = str(v).replace("\n", " ").strip()
    return s if len(s) <= limit else s[: limit - 1] + "…"


def record(con, actor_id: str | None, action: str, target: str = "", label: str = "", changes=(), reason: str = "") -> None:
    """Bir işlem kaydı ekler. Çağıran yazma işleminin (db.tx) içinde çağırır; işlem geri alınırsa kayıt da düşer.

    changes: (alan, önceki, yeni) üçlüleri. Gizli alanlar için önceki/yeni yerine SECRET verilir.
    """
    if action not in ACTIONS:
        raise ValueError(f"Bilinmeyen işlem: {action}")
    detail = [{"f": text(f, 60), "o": text(o), "n": text(n)} for f, o, n in changes]
    con.execute("INSERT INTO audit(at, actor_id, action, target, label, detail, reason) VALUES (?,?,?,?,?,?,?)",
                (db.now(), actor_id, action, target[:80], text(label, 120) if label else "",
                 json.dumps(detail, ensure_ascii=False), (reason or "")[:300]))


def allow_noise(now: float | None = None) -> bool:
    """Dışarıdan tetiklenebilen kayıtlar (hatalı giriş) için dakikalık üst sınır."""
    now = time.monotonic() if now is None else now
    with _noise_lock:
        while _noise and now - _noise[0] >= 60:
            _noise.popleft()
        if len(_noise) >= NOISE_PER_MINUTE:
            return False
        _noise.append(now)
        return True


def purge(con, now: datetime | None = None) -> int:
    """Eski kayıtları siler; bakım iş parçacığından çağrılır."""
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    cutoff = (now - timedelta(days=KEEP_DAYS)).isoformat(timespec="seconds")
    old = con.execute("SELECT COUNT(*) FROM audit WHERE at < ?", (cutoff,)).fetchone()[0]
    extra = max(0, con.execute("SELECT COUNT(*) FROM audit").fetchone()[0] - old - MAX_ROWS)
    if not old and not extra:
        return 0
    with db.tx(con):
        con.execute("DELETE FROM audit WHERE at < ?", (cutoff,))
        if extra:
            con.execute("DELETE FROM audit WHERE id IN (SELECT id FROM audit ORDER BY id LIMIT ?)", (extra,))
    return old + extra


def rows(con, before: int | None = None, group: str | None = None, limit: int = 50) -> tuple[list[dict], bool]:
    where, params = [], []
    if before:
        where.append("a.id < ?")
        params.append(before)
    if group:
        names = [a for a, (g, _) in ACTIONS.items() if g == group]
        where.append(f"a.action IN ({','.join('?' * len(names))})")
        params += names
    sql = ("SELECT a.*, u.name AS actor_name FROM audit a LEFT JOIN users u ON u.id = a.actor_id"
           + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY a.id DESC LIMIT ?")
    found = con.execute(sql, (*params, limit + 1)).fetchall()
    out = []
    for r in found[:limit]:
        g, name = ACTIONS.get(r["action"], ("security", r["action"]))
        out.append({"id": r["id"], "at": r["at"], "actor": r["actor_name"] or (("Bilinmeyen" if r["action"].startswith("login_") else "Sistem")
                                                     if r["actor_id"] is None else "?"),
                    "actor_id": r["actor_id"], "action": r["action"], "name": name, "group": g, "label": r["label"],
                    "changes": json.loads(r["detail"] or "[]"), "reason": r["reason"]})
    return out, len(found) > limit
