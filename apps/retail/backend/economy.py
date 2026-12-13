import json
import random
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException

CATALOG = [
    {
        "id": "water",
        "name": "Вода",
        "unit": "бут.",
        "cost": 2500,
        "base_price": 4500,
        "demand": 6,
        "level": 1,
        "color": "blue",
    },
    {
        "id": "juice",
        "name": "Сок",
        "unit": "пак.",
        "cost": 4500,
        "base_price": 7500,
        "demand": 4,
        "level": 1,
        "color": "orange",
    },
    {
        "id": "bar",
        "name": "Батончик",
        "unit": "шт.",
        "cost": 3500,
        "base_price": 6500,
        "demand": 5,
        "level": 1,
        "color": "pink",
    },
    {
        "id": "coffee",
        "name": "Кофе в банке",
        "unit": "бан.",
        "cost": 7000,
        "base_price": 12000,
        "demand": 3,
        "level": 2,
        "color": "brown",
    },
    {
        "id": "cookies",
        "name": "Печенье",
        "unit": "пак.",
        "cost": 6000,
        "base_price": 10000,
        "demand": 4,
        "level": 2,
        "color": "yellow",
    },
    {
        "id": "nuts",
        "name": "Орехи",
        "unit": "пак.",
        "cost": 8000,
        "base_price": 14000,
        "demand": 2,
        "level": 2,
        "color": "green",
    },
]
PRODUCTS = {p["id"]: p for p in CATALOG}
CAPITAL = 1_500_000
UPGRADE_COST = 350_000
OPEN_COST = 600_000
SEED_CASH = 300_000
STAGES = {1: "Ларёк", 2: "Магазин", 3: "Торговая сеть"}
TYPES = {
    "capital": "Стартовый капитал",
    "purchase": "Поставка",
    "sale": "Продажа",
    "rent": "Аренда",
    "upgrade": "Расширение",
    "opening": "Открытие точки",
    "transfer_out": "Перевод из кассы",
    "transfer_in": "Перевод в кассу",
    "withdraw": "Личное изъятие",
    "auto_skip": "Автозаказ пропущен",
    "lost_sale": "Спрос не закрыт",
    "closed": "Точка не открылась",
    "price": "Изменение цены",
    "rule": "Изменение автозаказа",
}


def now():
    return datetime.now(UTC).isoformat()


def identifier():
    return uuid.uuid4().hex


def fail(message: str):
    raise HTTPException(409, message)


def capacity(level: int):
    return 120 if level == 1 else 320


def rent(level: int):
    return 15000 if level == 1 else 25000


def store(db, sid: str, pid: str):
    row = db.execute(
        "SELECT * FROM stores WHERE id=? AND profile_id=?", (sid, pid)
    ).fetchone()
    if not row:
        raise HTTPException(404, "Магазин не найден")
    return row


def item(db, sid: str, product_id: str):
    row = db.execute(
        "SELECT * FROM inventory WHERE store_id=? AND product_id=?", (sid, product_id)
    ).fetchone()
    if not row:
        raise HTTPException(422, "Этот товар пока недоступен в магазине")
    return row


def add_inventory(db, sid: str, level: int):
    for product in CATALOG:
        if product["level"] <= level:
            db.execute(
                (
                    "INSERT OR IGNORE INTO inventory(store_id,product_id,price) "
                    "VALUES(?,?,?)"
                ),
                (sid, product["id"], product["base_price"]),
            )


def post(
    db,
    pid: str,
    sid: str,
    batch: str,
    kind: str,
    amount: int = 0,
    product_id: str | None = None,
    quantity: int = 0,
    delta: int = 0,
    unit_price: int = 0,
    profit: int = 0,
    note: str = "",
    metadata=None,
):
    current = store(db, sid, pid)
    balance = current["cash"] + amount
    if balance < 0:
        fail("В кассе недостаточно денег. Операция не проведена.")
    stock_after = None
    if product_id is not None:
        stock = item(db, sid, product_id)
        stock_after = stock["quantity"] + delta
        if stock_after < 0:
            fail("Недостаточно товара. Продажа не проведена.")
        db.execute(
            "UPDATE inventory SET quantity=? WHERE store_id=? AND product_id=?",
            (stock_after, sid, product_id),
        )
    db.execute("UPDATE stores SET cash=? WHERE id=?", (balance, sid))
    day = db.execute("SELECT day FROM profiles WHERE id=?", (pid,)).fetchone()[0]
    db.execute(
        """INSERT INTO operations
        (profile_id,store_id,batch_id,day,type,product_id,quantity,quantity_delta,
        amount,unit_price,profit_delta,cash_after,stock_after,note,metadata,search_text,created_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            pid,
            sid,
            batch,
            day,
            kind,
            product_id,
            quantity,
            delta,
            amount,
            unit_price,
            profit,
            balance,
            stock_after,
            note,
            json.dumps(metadata or {}, ensure_ascii=False),
            " ".join(
                [
                    note,
                    current["name"],
                    TYPES[kind],
                    PRODUCTS[product_id]["name"] if product_id else "",
                ]
            ).casefold(),
            now(),
        ),
    )


def purchase(
    db, pid: str, sid: str, batch: str, product_id: str, quantity: int, automatic=False
):
    current = store(db, sid, pid)
    item(db, sid, product_id)
    total_stock = db.execute(
        "SELECT sum(quantity) FROM inventory WHERE store_id=?", (sid,)
    ).fetchone()[0]
    if total_stock + quantity > capacity(current["level"]):
        fail("На полках не хватает места для всей партии. Уменьшите заказ.")
    cost = PRODUCTS[product_id]["cost"]
    post(
        db,
        pid,
        sid,
        batch,
        "purchase",
        -cost * quantity,
        product_id,
        quantity,
        quantity,
        cost,
        note="Автозаказ: принята партия" if automatic else "Поставщик привёз партию",
        metadata={"automatic": automatic},
    )


def record_demand(db, sid: str, product_id: str, epoch: int, requested: int, sold: int):
    db.execute(
        """INSERT INTO demand_stats VALUES(?,?,?,?,?,?)
        ON CONFLICT(store_id,product_id,epoch) DO UPDATE SET
        requested=requested+excluded.requested,sold=sold+excluded.sold,
        lost=lost+excluded.lost""",
        (sid, product_id, epoch, requested, sold, requested - sold),
    )


def sell(db, pid: str, sid: str, batch: str, product_id: str, quantity: int, meta=None):
    stock = item(db, sid, product_id)
    if stock["quantity"] < quantity:
        fail("Недостаточно товара. Продажа не проведена.")
    price = stock["price"]
    cost = PRODUCTS[product_id]["cost"] * quantity
    post(
        db,
        pid,
        sid,
        batch,
        "sale",
        price * quantity,
        product_id,
        quantity,
        -quantity,
        price,
        price * quantity - cost,
        "Покупатель оплатил товар",
        {**(meta or {}), "cost_of_goods": cost},
    )


def demand(db, sid: str, epoch: int):
    rows = db.execute(
        """SELECT i.product_id,coalesce(d.requested,0) AS requested,
        coalesce(d.sold,0) AS sold,coalesce(d.lost,0) AS lost
        FROM inventory i LEFT JOIN demand_stats d ON d.store_id=i.store_id
        AND d.product_id=i.product_id AND d.epoch=? WHERE i.store_id=?""",
        (epoch, sid),
    ).fetchall()
    total = sum(r["requested"] for r in rows)
    size = len(rows)
    result = []
    for r in rows:
        factor = 100
        if total >= 12 and r["requested"] >= 3:
            factor = max(
                75, min(135, (r["requested"] + 4) * size * 100 // (total + 4 * size))
            )
        result.append(
            {
                **dict(r),
                "name": PRODUCTS[r["product_id"]]["name"],
                "factor": factor,
                "total_requested": total,
                "sku_count": size,
            }
        )
    return result


def totals(
    db,
    pid: str,
    sid: str | None = None,
    start: int | None = None,
    end: int | None = None,
):
    clause = "profile_id=?"
    params = [pid]
    if sid:
        clause += " AND store_id=?"
        params.append(sid)
    if start is not None:
        clause += " AND day>=?"
        params.append(start)
    if end is not None:
        clause += " AND day<=?"
        params.append(end)
    row = db.execute(
        f"""SELECT count(*) AS operation_count,
        coalesce(sum(amount),0) AS cash_delta,coalesce(sum(profit_delta),0) AS profit,
        coalesce(sum(CASE WHEN type='sale' THEN amount ELSE 0 END),0) AS revenue,
        coalesce(sum(CASE WHEN type='purchase' THEN -amount ELSE 0 END),0) AS purchases,
        coalesce(sum(CASE WHEN type='rent' THEN -amount ELSE 0 END),0) AS rent,
        coalesce(sum(CASE WHEN type IN ('upgrade','opening')
            THEN -amount ELSE 0 END),0) AS development,
        coalesce(sum(CASE WHEN type='withdraw' THEN -amount ELSE 0 END),0) AS withdrawn,
        coalesce(sum(CASE WHEN type='capital' THEN amount ELSE 0 END),0) AS capital,
        coalesce(sum(CASE WHEN type IN ('transfer_in','transfer_out')
            THEN amount ELSE 0 END),0) AS transfers,
        coalesce(sum(CASE WHEN type='sale' THEN amount-profit_delta
            ELSE 0 END),0) AS cost_of_goods
        FROM operations WHERE {clause}""",
        params,
    ).fetchone()
    return dict(row)


def advance_days(db, pid: str, batch: str, days: int):
    profile = db.execute("SELECT * FROM profiles WHERE id=?", (pid,)).fetchone()
    reports = []
    for _ in range(days):
        db.execute("UPDATE profiles SET day=day+1 WHERE id=?", (pid,))
        day = db.execute("SELECT day FROM profiles WHERE id=?", (pid,)).fetchone()[0]
        for shop in db.execute(
            "SELECT * FROM stores WHERE profile_id=? ORDER BY id", (pid,)
        ).fetchall():
            sid = shop["id"]
            row = {
                "day": day,
                "store_id": sid,
                "store_name": shop["name"],
                "visitors": 0,
                "sold_units": 0,
                "lost_units": 0,
                "auto_orders": 0,
                "auto_skips": 0,
                "closed": False,
                "customers": [],
            }
            if shop["cash"] < rent(shop["level"]):
                post(
                    db,
                    pid,
                    sid,
                    batch,
                    "closed",
                    note=(
                        "Не хватило денег на аренду: точка не открылась, аренда не "
                        "начислена"
                    ),
                )
                row["closed"] = True
                reports.append(row)
                continue
            post(
                db,
                pid,
                sid,
                batch,
                "rent",
                -rent(shop["level"]),
                profit=-rent(shop["level"]),
                note="Аренда за игровой день",
            )
            for stock in db.execute(
                (
                    "SELECT * FROM inventory WHERE store_id=? AND enabled=1 ORDER"
                    " BY product_id"
                ),
                (sid,),
            ).fetchall():
                if stock["quantity"] <= stock["threshold"]:
                    quantity = stock["target"] - stock["quantity"]
                    cost = quantity * PRODUCTS[stock["product_id"]]["cost"]
                    cash = store(db, sid, pid)["cash"]
                    used = db.execute(
                        "SELECT sum(quantity) FROM inventory WHERE store_id=?", (sid,)
                    ).fetchone()[0]
                    if cost > cash or used + quantity > capacity(shop["level"]):
                        reason = (
                            "не хватает денег" if cost > cash else "не хватает места"
                        )
                        post(
                            db,
                            pid,
                            sid,
                            batch,
                            "auto_skip",
                            product_id=stock["product_id"],
                            note="Автозаказ пропущен: " + reason,
                            metadata={
                                "requested_quantity": quantity,
                                "requested_cost": cost,
                            },
                        )
                        row["auto_skips"] += 1
                    else:
                        purchase(
                            db,
                            pid,
                            sid,
                            batch,
                            stock["product_id"],
                            quantity,
                            automatic=True,
                        )
                        row["auto_orders"] += 1
            factors = {
                r["product_id"]: r["factor"] for r in demand(db, sid, profile["epoch"])
            }
            products = db.execute(
                "SELECT * FROM inventory WHERE store_id=? ORDER BY product_id", (sid,)
            ).fetchall()
            rng = random.Random(f"{profile['seed']}:{day}:{sid}")
            visitors = (12 if shop["level"] == 1 else 24) + rng.randrange(5)
            row["visitors"] = visitors
            for number in range(visitors):
                chosen = rng.choices(
                    products,
                    weights=[
                        PRODUCTS[p["product_id"]]["demand"] * factors[p["product_id"]]
                        for p in products
                    ],
                )[0]
                product_id = chosen["product_id"]
                requested = rng.randint(1, 3)
                stock = item(db, sid, product_id)
                conversion = max(
                    10,
                    min(95, 85 * PRODUCTS[product_id]["base_price"] // stock["price"]),
                )
                accepted = rng.randrange(100) < conversion
                sold = min(requested, stock["quantity"]) if accepted else 0
                name = ("Аня", "Максим", "Саша", "Оля", "Илья", "Нина")[number % 6]
                meta = {
                    "customer": name,
                    "requested": requested,
                    "demand_factor": factors[product_id],
                    "epoch": profile["epoch"],
                    "conversion": conversion,
                }
                if sold:
                    sell(db, pid, sid, batch, product_id, sold, meta)
                lost = requested - sold
                if lost:
                    post(
                        db,
                        pid,
                        sid,
                        batch,
                        "lost_sale",
                        product_id=product_id,
                        note=f"{name}: "
                        + ("не хватило товара" if accepted else "отказ по цене"),
                        metadata={**meta, "unserved": lost},
                    )
                record_demand(db, sid, product_id, profile["epoch"], requested, sold)
                row["sold_units"] += sold
                row["lost_units"] += lost
                if number < 8:
                    row["customers"].append(
                        {
                            "name": name,
                            "product": PRODUCTS[product_id]["name"],
                            "requested": requested,
                            "sold": sold,
                        }
                    )
            row["factors_used"] = factors
            reports.append(row)
    report = {
        "days": days,
        "epoch": profile["epoch"],
        "stores": reports[-9:],
        "visitors": sum(r["visitors"] for r in reports),
        "sold_units": sum(r["sold_units"] for r in reports),
        "lost_units": sum(r["lost_units"] for r in reports),
        "auto_orders": sum(r["auto_orders"] for r in reports),
        "auto_skips": sum(r["auto_skips"] for r in reports),
        "closed_days": sum(r["closed"] for r in reports),
    }
    db.execute(
        "UPDATE profiles SET last_report=? WHERE id=?",
        (json.dumps(report, ensure_ascii=False), pid),
    )
    return report
