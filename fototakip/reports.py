"""Yetki kapsamındaki işlerden rapor ve zamanlanmış gelen kutusu özeti üretir."""

import json
from collections import Counter
from datetime import datetime, timedelta

from . import audit, db, documents, perms

TITLES = {
    "daily": "Günlük personel raporu",
    "weekly": "Haftalık yönetim raporu",
    "monthly": "Aylık işletme raporu",
    "late": "Gecikme raporu",
    "customer": "Müşteri raporu",
    "warranty": "Garanti raporu",
    "automatic": "Otomatik iş raporu",
}
COUNTS = {
    "opened": "Açılan", "completed": "Tamamlanan", "late": "Geciken",
    "waiting": "Bekleyen", "tomorrow": "Ertesi güne planlanan",
}
COLUMNS = [
    ("no", "İş no"), ("title", "Başlık"), ("customer", "Müşteri"), ("status", "Durum"),
    ("assignee", "Sorumlu"), ("team", "Ekip"), ("opened", "Açılış tarihi"),
    ("completed", "Kapanış tarihi"), ("due", "Planlanan teslim"),
]
STATES = {"open": "Açık", "progress": "Devam ediyor", "hold": "Beklemede",
          "review": "Onay bekliyor", "done": "Tamamlandı"}
DEFAULT_SCHEDULE = {"frequency": "off", "send_at": "17:00", "weekday": 0}
FREQUENCIES = {"off": "Kapalı", "daily": "Günlük", "weekly": "Haftalık"}
WEEKDAYS = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")


def schedule(con, uid):
    row = con.execute("SELECT frequency,send_at,weekday FROM report_schedules WHERE user_id=?", (uid,)).fetchone()
    return dict(row) if row else dict(DEFAULT_SCHEDULE)


def schedule_changes(before, after):
    fields = (("frequency", "Sıklık", FREQUENCIES), ("weekday", "Haftanın günü", WEEKDAYS))
    changes = [(label, names[before[key]], names[after[key]])
               for key, label, names in fields if before[key] != after[key]]
    if before["send_at"] != after["send_at"]:
        changes.append(("Saat", before["send_at"], after["send_at"]))
    return changes


def window(kind, day):
    if kind == "weekly":
        start = day - timedelta(days=day.weekday())
        return start, start + timedelta(days=6)
    if kind == "monthly":
        start = day.replace(day=1)
        following = (start + timedelta(days=31)).replace(day=1)
        return start, following - timedelta(days=1)
    return day, day


def local_date(value):
    if value:
        return datetime.fromisoformat(value).astimezone().date().isoformat()
    return ""


def jobs(con, user, pid=None):
    where, args = perms.task_filter(con, user)
    if pid is not None:
        where += " AND t.project_id=?"
        args.append(pid)
    return con.execute(f"""SELECT t.id,t.no,t.title,t.status,t.created_at,t.due,t.warranty,t.hold_reason,
            COALESCE(NULLIF(p.client,''),p.name) AS customer, u.id AS assignee_id, u.name AS assignee,
            l.id AS team_id, l.name AS lead_name,
            (SELECT a.created_at FROM activity a WHERE a.task_id=t.id AND t.status='done'
             AND (a.text='Onayladı' OR a.text LIKE 'Onayladı: %' OR a.text LIKE 'Durumu “Tamamlandı” yaptı%')
             ORDER BY a.id DESC LIMIT 1) AS closed_at
        FROM tasks t JOIN projects p ON p.id=t.project_id
        LEFT JOIN users u ON u.id=t.assignee_id
        LEFT JOIN users l ON l.id=CASE WHEN u.role='lead' THEN u.id ELSE u.lead_id END
        WHERE {where} ORDER BY t.no""", args)


def generate(con, user, kind, day, pid=None, frequency=None):
    start, end = (day - timedelta(days=6), day) if frequency == "weekly" else window(kind, day)
    start, end = start.isoformat(), end.isoformat()
    today, tomorrow = day.isoformat(), (day + timedelta(days=1)).isoformat()
    counts = dict.fromkeys(COUNTS, 0)
    groups = {}
    rows, included = [], []
    for task in jobs(con, user, pid):
        opened, completed = local_date(task["created_at"]), local_date(task["closed_at"])
        active = task["status"] != "done"
        flags = {"opened": start <= opened <= end, "completed": start <= completed <= end,
                 "late": active and task["due"] < today,
                 "waiting": active and (bool(task["hold_reason"]) or task["status"] in ("hold", "review")),
                 "tomorrow": active and task["due"] == tomorrow}
        in_period = flags["opened"] or flags["completed"] or start <= task["due"] <= end
        if kind in ("daily", "weekly", "monthly") and not in_period:
            continue
        if kind == "late" and not flags["late"]:
            continue
        if kind == "warranty" and not task["warranty"]:
            continue
        if kind == "automatic" and not active and not any(flags.values()):
            continue

        assignee = task["assignee"] or "Atanmamış"
        team = (f"{task['lead_name']} ekibi" if task["lead_name"] else
                "Ekipsiz" if task["assignee_id"] else "Atanmamış")
        for key, value in flags.items():
            counts[key] += value
        if kind in ("daily", "weekly", "monthly", "automatic"):
            group = (task["assignee_id"], assignee) if kind == "daily" else (task["team_id"], team)
            load = groups.setdefault(group, Counter())
            # Boş Counter.update değerleri olduğu gibi kopyalar: bool değil sayı ver.
            load.update({"active": int(active), "tomorrow": int(flags["tomorrow"]), "completed": int(flags["completed"])})
        included.append(task["id"])
        if kind == "automatic" and not any(flags.values()):
            continue

        status = "Beklemede" if active and task["hold_reason"] else STATES[task["status"]]
        row = dict(task, no=f"İE-{task['no']:04d}", assignee=assignee, team=team,
                   opened=opened, completed=completed, status=status)
        if kind == "late":
            row["days_late"] = (day - datetime.fromisoformat(task["due"]).date()).days
        elif kind == "warranty":
            row["coverage"] = "Sürüyor" if task["warranty"] >= today else "Bitti"
        elif kind == "automatic":
            row["events"] = ", ".join(label for key, label in COUNTS.items() if flags[key])
        rows.append(row)

    extras = {
        "late": [("days_late", "Gecikme (gün)")],
        "warranty": [("warranty", "Garanti sonu"), ("coverage", "Garanti durumu")],
        "automatic": [("events", "Rapora girme nedeni")],
    }
    columns = COLUMNS + extras.get(kind, [])
    groups = [{"name": name, **load} for (_, name), load in sorted(groups.items(), key=lambda item: item[0][1].casefold())]
    return {"title": TITLES[kind], "start": start, "end": end, "day": today, "summary": [
        {"name": label, "count": counts[key]} for key, label in COUNTS.items()],
        "group_label": "Personel" if kind == "daily" else "Ekip",
        "groups": groups, "columns": [label for _, label in columns], "column_keys": [key for key, _ in columns],
        "rows": [[row[key] for key, _ in columns] for row in rows]}, included


def scheduled_reports(con, now=None):
    """Sunucu yerel saatinde, seçilen saat geçince aynı gün içinde bir kez gönder."""
    now = now or datetime.now().astimezone()
    day, clock = now.date().isoformat(), now.strftime("%H:%M")
    sent = 0
    with db.tx(con):
        schedules = con.execute("""SELECT u.id,u.role,s.frequency,s.weekday FROM report_schedules s
            JOIN users u ON u.id=s.user_id WHERE u.active=1 AND s.frequency!='off' AND s.send_at<=?
            AND NOT EXISTS(SELECT 1 FROM report_runs r WHERE r.user_id=u.id AND r.run_date=?)""",
            (clock, day)).fetchall()
        for user in schedules:
            frequency = user["frequency"]
            if not perms.is_admin(user) or (frequency == "weekly" and user["weekday"] != now.weekday()):
                continue
            # Haftalık gönderim günü seçilebilir, özet o gün biten yedi günü kapsar.
            report, ids = generate(con, user, "automatic", now.date(), frequency=frequency)
            report["title"] = "Haftalık otomatik rapor" if frequency == "weekly" else "Günlük otomatik rapor"
            scope = {"kind": "automatic", "day": day, "start": report["start"], "tasks": ids}
            doc = documents.issue(con, scope, report["title"], actor=user["id"])
            nid = db.new_id()
            summary = " · ".join(f"{r['name']} {r['count']}" for r in report["summary"])
            load = "\n".join(f"{r['name']}: {r['active']} açık iş, yarın {r['tomorrow']}"
                             for r in report["groups"] if r["active"])
            message = summary + ("\n" + load if load else "\nAçık ekip işi yok.")
            # Eski duyurularda gönderen dolu olmalı. Gelen kutusu raporu sistem iletisi olarak gösterir.
            con.execute("""INSERT INTO notices(id,sender,title,message,due,require_ack,created_at)
                VALUES(?,?,?,?,?,0,?)""", (nid, user["id"], report["title"], message, int(now.timestamp()), db.now()))
            con.execute("INSERT INTO recipients(notice_id,user_id) VALUES(?,?)", (nid, user["id"]))
            con.execute("INSERT INTO report_runs(user_id,run_date,notice_id,document_no,report) VALUES(?,?,?,?,?)",
                        (user["id"], day, nid, doc["number"], json.dumps(report, ensure_ascii=False)))
            audit.record(con, user["id"], "automatic_report", doc["number"], report["title"])
            sent += 1
    return sent
