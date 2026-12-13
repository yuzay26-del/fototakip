"""Stok defteri, teklif hesapları ve tahsilat kayıtları."""

import time
from datetime import date, timedelta

from . import db, perms

SETTING = "commercial_enabled"
CENTRAL = "central"
UNIT_SCALE = 1000
RATE_SCALE = 10000
MAX_QUANTITY = 10_000_000  # 10.000 birim, binde bir hassasiyet
MAX_PRICE = 1_000_000_000  # kuruş
MAX_TOTAL = 1_500_000_000_000_000
LINE_KINDS = ("labor", "material", "custom")
PAYMENT_METHODS = ("cash", "transfer", "card", "other")
RECEIVABLE_STATUSES = ("pending", "partial", "paid", "overdue")
LINE_COLUMNS = "kind,label,material_id,unit,quantity,unit_price,discount_rate,vat_rate"


def enabled(con):
    return db.setting(con, SETTING, "0") == "1"


def half_up(numerator, divisor):
    """Negatif olmayan tamsayı oranını en yakın tamsayıya yuvarlar."""
    return (numerator + divisor // 2) // divisor


def line_amounts(line):
    subtotal = half_up(line["quantity"] * line["unit_price"], UNIT_SCALE)
    discount = half_up(subtotal * line["discount_rate"], RATE_SCALE)
    vat = half_up((subtotal - discount) * line["vat_rate"], 100)
    return dict(subtotal=subtotal, discount=discount, vat=vat, total=subtotal - discount + vat)


def totals(lines):
    return {key: sum(line[key] for line in lines) for key in ("subtotal", "discount", "vat", "total")}


def lines_with_amounts(rows):
    return [dict(row, **line_amounts(row)) for row in rows]


def quote_lines(con, qid):
    return lines_with_amounts(con.execute("SELECT " + LINE_COLUMNS +
        " FROM quote_lines WHERE quote_id=? ORDER BY position", (qid,)))


def quote_terms(con, quote):
    """Sadece belgede ve müşteri bağlantısında yayınlanacak alanlar."""
    lines = quote_lines(con, quote["id"])
    return {"title": quote["title"], "customer": quote["customer"], "valid_until": quote["valid_until"],
            "currency": "TRY",
            "lines": [{k: v for k, v in line.items() if k != "material_id"} for line in lines],
            "totals": totals(lines)}


def quote_row(con, qid):
    return con.execute("SELECT q.*, customer_name AS customer FROM quotes q WHERE id=?", (qid,)).fetchone()


def quote_status(quote, today):
    if quote["status"] in ("draft", "sent") and quote["valid_until"] < today:
        return "expired"
    return quote["status"]


def own_warehouse(con, user_id):
    return con.execute("SELECT * FROM warehouses WHERE user_id=?", (user_id,)).fetchone()


def store_label(row):
    return row["person"] if row["user_id"] else "Merkez depo"


def balance(con, mid, warehouse=None):
    if warehouse is None:
        return con.execute("""SELECT COALESCE(SUM(
            (CASE WHEN destination_id IS NULL THEN 0 ELSE quantity END) -
            (CASE WHEN source_id IS NULL THEN 0 ELSE quantity END)
            ),0) FROM stock_moves WHERE material_id=?""", (mid,)).fetchone()[0]
    return con.execute("""SELECT COALESCE(SUM(delta),0) FROM (
        SELECT quantity AS delta FROM stock_moves WHERE material_id=? AND destination_id=?
        UNION ALL SELECT -quantity FROM stock_moves WHERE material_id=? AND source_id=?
    )""", (mid, warehouse, mid, warehouse)).fetchone()[0]


def stock_rows(con, warehouse=None):
    return con.execute("""SELECT material_id, warehouse_id, SUM(delta) AS quantity FROM (
        SELECT material_id,destination_id AS warehouse_id,quantity AS delta
        FROM stock_moves WHERE destination_id IS NOT NULL AND (? IS NULL OR destination_id=?)
        UNION ALL
        SELECT material_id,source_id,-quantity FROM stock_moves
        WHERE source_id IS NOT NULL AND (? IS NULL OR source_id=?)
    ) GROUP BY material_id,warehouse_id HAVING SUM(delta)>0""", (warehouse, warehouse, warehouse, warehouse))


def manager_notice(con, kind, title, message):
    people = [r["id"] for r in con.execute("SELECT id,role FROM users WHERE active=1") if perms.is_admin(r)]
    if not people:
        return False
    nid = db.new_id()
    con.execute("""INSERT INTO notices(id,title,message,due,require_ack,created_at,commercial_kind)
        VALUES (?,?,?,?,0,?,?)""", (nid, title, message, int(time.time()), db.now(), kind))
    con.executemany("INSERT INTO recipients(notice_id,user_id) VALUES (?,?)", ((nid, uid) for uid in people))
    return True


RECEIVABLE_ROWS = """SELECT r.*, COALESCE(NULLIF(p.client,''),p.name) AS customer, COALESCE(paid.total,0) AS paid,
    t.id AS live_task_id
    FROM receivables r JOIN projects p ON p.id=r.project_id
    LEFT JOIN tasks t ON t.id=r.task_id AND t.deleted_at IS NULL
    LEFT JOIN (SELECT receivable_id,SUM(amount) AS total FROM payments GROUP BY receivable_id) paid
    ON paid.receivable_id=r.id"""


def receivable_data(row, today):
    remaining = row["amount"] - row["paid"]
    if not remaining:
        status = "paid"
    elif row["due"] < today:
        status = "overdue"
    else:
        status = "partial" if row["paid"] else "pending"
    item = dict(row, remaining=remaining, status=status, currency="TRY", task_id=row["live_task_id"])
    item.pop("reminded_on")
    item.pop("live_task_id")
    return item


def customer_balance(con, pid):
    return con.execute("SELECT COALESCE(SUM(amount-paid),0) FROM (" + RECEIVABLE_ROWS +
                       " WHERE r.project_id=?)", (pid,)).fetchone()[0]


def scheduled_reminders(con, today):
    if not enabled(con):
        return False
    cutoff = (date.fromisoformat(today) + timedelta(days=3)).isoformat()
    due = RECEIVABLE_ROWS + """ WHERE r.due<=? AND COALESCE(paid.total,0)<r.amount
        AND (r.reminded_on IS NULL OR r.reminded_on<?)"""
    if not con.execute(due + " LIMIT 1", (cutoff, today)).fetchone():
        return False
    changed = False
    with db.tx(con):
        if not enabled(con):
            return False
        for row in con.execute(due, (cutoff, today)).fetchall():
            title = "Vadesi geçen alacak" if row["due"] < today else "Vadesi yaklaşan alacak"
            if manager_notice(con, "receivable", title, f"{row['customer']} · {row['label']} · {row['due']}"):
                con.execute("UPDATE receivables SET reminded_on=? WHERE id=?", (today, row["id"]))
                changed = True
    return changed
