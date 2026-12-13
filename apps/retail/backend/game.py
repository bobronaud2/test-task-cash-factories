import json

from .economy import (
    CAPITAL,
    CATALOG,
    OPEN_COST,
    PRODUCTS,
    SEED_CASH,
    STAGES,
    TYPES,
    UPGRADE_COST,
    add_inventory,
    advance_days,
    capacity,
    demand,
    fail,
    identifier,
    item,
    now,
    post,
    purchase,
    record_demand,
    rent,
    sell,
    store,
    totals,
)


def new_game(db, pid: str, seed: int):
    db.execute(
        "INSERT INTO profiles(id,seed,created_at) VALUES(?,?,?)", (pid, seed, now())
    )
    sid = identifier()
    db.execute(
        "INSERT INTO stores(id,profile_id,name,opened_day) VALUES(?,?,?,0)",
        (sid, pid, "Уголок у парка"),
    )
    add_inventory(db, sid, 1)
    post(
        db, pid, sid, identifier(), "capital", CAPITAL, note="Стартовый игровой капитал"
    )


def reconciliation(db, pid: str):
    shops = []
    for s in db.execute("SELECT * FROM stores WHERE profile_id=?", (pid,)):
        t = totals(db, pid, s["id"])
        stock = []
        for i in db.execute("SELECT * FROM inventory WHERE store_id=?", (s["id"],)):
            expected = db.execute(
                (
                    "SELECT coalesce(sum(quantity_delta),0) FROM operations WHERE"
                    " store_id=? AND product_id=?"
                ),
                (s["id"], i["product_id"]),
            ).fetchone()[0]
            stock.append(
                {
                    "product_id": i["product_id"],
                    "name": PRODUCTS[i["product_id"]]["name"],
                    "actual": i["quantity"],
                    "expected": expected,
                    "matches": i["quantity"] == expected,
                }
            )
        shops.append(
            {
                "id": s["id"],
                "name": s["name"],
                "cash": s["cash"],
                "ledger_cash": t["cash_delta"],
                "cash_matches": s["cash"] == t["cash_delta"],
                "stock": stock,
            }
        )
    profile = db.execute("SELECT wallet FROM profiles WHERE id=?", (pid,)).fetchone()
    total = totals(db, pid)
    assets = sum(s["cash"] for s in shops) + sum(
        r["quantity"] * PRODUCTS[r["product_id"]]["cost"]
        for r in db.execute(
            "SELECT i.product_id,i.quantity FROM inventory i "
            "JOIN stores s ON s.id=i.store_id WHERE s.profile_id=?",
            (pid,),
        )
    )
    equity_matches = assets + profile["wallet"] == total["capital"] + total["profit"]
    return {
        "assets": assets,
        "capital_plus_profit": total["capital"] + total["profit"],
        "equity_matches": equity_matches,
        "transfers_match": total["transfers"] == 0,
        "stores": shops,
        "wallet": profile["wallet"],
        "ledger_withdrawn": total["withdrawn"],
        "wallet_matches": profile["wallet"] == total["withdrawn"],
        "matches": all(
            s["cash_matches"] and all(i["matches"] for i in s["stock"]) for s in shops
        )
        and profile["wallet"] == total["withdrawn"]
        and equity_matches
        and total["transfers"] == 0,
    }


def workspace(db, pid: str):
    p = db.execute("SELECT * FROM profiles WHERE id=?", (pid,)).fetchone()
    if not p:
        fail("Партия не найдена. Обновите страницу.")
    total = totals(db, pid)
    shops = []
    for s in db.execute(
        "SELECT * FROM stores WHERE profile_id=? ORDER BY opened_day,id", (pid,)
    ):
        rows = [
            {**dict(i), **PRODUCTS[i["product_id"]]}
            for i in db.execute(
                "SELECT * FROM inventory WHERE store_id=? ORDER BY product_id",
                (s["id"],),
            )
        ]
        local = totals(db, pid, s["id"])
        available = max(
            0,
            min(
                s["cash"],
                local["profit"] - local["withdrawn"],
                total["profit"] - p["wallet"],
            ),
        )
        shops.append(
            {
                **dict(s),
                "products": rows,
                "totals": local,
                "capacity": capacity(s["level"]),
                "rent": rent(s["level"]),
                "used": sum(i["quantity"] for i in rows),
                "inventory_value": sum(i["quantity"] * i["cost"] for i in rows),
                "withdraw_available": available,
                "demand": demand(db, s["id"], p["epoch"]),
            }
        )
    return {
        "day": p["day"],
        "stage": p["stage"],
        "stage_name": STAGES[p["stage"]],
        "wallet": p["wallet"],
        "epoch": p["epoch"],
        "cash": sum(s["cash"] for s in shops),
        "inventory_value": sum(s["inventory_value"] for s in shops),
        "stores": shops,
        "totals": total,
        "catalog": CATALOG,
        "types": TYPES,
        "progress": {
            "upgrade": {
                "day_required": 3,
                "revenue_required": 500000,
                "cost": UPGRADE_COST,
                "eligible": p["stage"] == 1
                and p["day"] >= 3
                and total["revenue"] >= 500000,
            },
            "network": {
                "day_required": 7,
                "revenue_required": 1500000,
                "cost": OPEN_COST,
                "seed_cash": SEED_CASH,
                "eligible": p["stage"] >= 2
                and p["day"] >= 7
                and total["revenue"] >= 1500000
                and len(shops) < 3,
            },
            "max_stores": 3,
        },
        "last_report": json.loads(p["last_report"]) if p["last_report"] else None,
        "demand_rule": (
            "Начало — 100%. После 12 единиц спроса за период и 3 по "
            "товару: (спрос товара + 4) × число товаров / (общий спрос + "
            "4 × число товаров), в пределах 75–135%. Спрос включает "
            "проданное и неудовлетворённые запросы. Поправки применяются "
            "на следующий игровой день."
        ),
        "reconciliation": reconciliation(db, pid),
    }


def execute(db, pid: str, data, batch: str):
    p = db.execute("SELECT * FROM profiles WHERE id=?", (pid,)).fetchone()
    kind = data.kind
    s = store(db, data.store_id, pid) if data.store_id else None
    if kind == "simulate":
        return {
            "kind": kind,
            "report": advance_days(db, pid, batch, data.days),
            "message": f"Смоделировано дней: {data.days}",
        }
    if kind == "reset_adaptation":
        db.execute("UPDATE profiles SET epoch=epoch+1 WHERE id=?", (pid,))
        return {
            "kind": kind,
            "message": (
                "Адаптация спроса сброшена. Прошлые операции и прогресс сохранены."
            ),
        }
    sid = s["id"]
    if kind == "purchase":
        purchase(db, pid, sid, batch, data.product_id, data.quantity)
    elif kind == "sale":
        sell(
            db,
            pid,
            sid,
            batch,
            data.product_id,
            data.quantity,
            {"customer": "Покупатель у стойки", "epoch": p["epoch"], "manual": True},
        )
        record_demand(
            db, sid, data.product_id, p["epoch"], data.quantity, data.quantity
        )
    elif kind == "price":
        stock = item(db, sid, data.product_id)
        product = PRODUCTS[data.product_id]
        if not product["cost"] <= data.price <= product["base_price"] * 3:
            fail("Цена должна быть не ниже закупочной и не выше трёх базовых цен.")
        db.execute(
            "UPDATE inventory SET price=? WHERE store_id=? AND product_id=?",
            (data.price, sid, data.product_id),
        )
        post(
            db,
            pid,
            sid,
            batch,
            "price",
            product_id=data.product_id,
            unit_price=data.price,
            note="Изменена цена продажи",
            metadata={"before": stock["price"], "after": data.price},
        )
    elif kind == "rule":
        before = item(db, sid, data.product_id)
        if not 0 <= data.threshold < data.target <= capacity(s["level"]):
            fail(
                "Целевой запас должен быть больше порога и не превышать "
                "вместимость точки."
            )
        db.execute(
            (
                "UPDATE inventory SET enabled=?,threshold=?,target=? WHERE "
                "store_id=? AND product_id=?"
            ),
            (data.enabled, data.threshold, data.target, sid, data.product_id),
        )
        post(
            db,
            pid,
            sid,
            batch,
            "rule",
            product_id=data.product_id,
            note="Изменено правило автозаказа",
            metadata={
                "before": {
                    "enabled": bool(before["enabled"]),
                    "threshold": before["threshold"],
                    "target": before["target"],
                },
                "after": {
                    "enabled": data.enabled,
                    "threshold": data.threshold,
                    "target": data.target,
                },
            },
        )
    elif kind == "withdraw":
        all_totals = totals(db, pid)
        local = totals(db, pid, sid)
        limit = max(
            0,
            min(
                s["cash"],
                local["profit"] - local["withdrawn"],
                all_totals["profit"] - p["wallet"],
            ),
        )
        if data.amount > limit:
            fail(
                "Можно забрать только заработанную прибыль в пределах кассы. "
                "Стартовый капитал и уже изъятые деньги недоступны."
            )
        post(
            db,
            pid,
            sid,
            batch,
            "withdraw",
            -data.amount,
            note="Деньги переведены в личный кошелёк",
        )
        db.execute("UPDATE profiles SET wallet=wallet+? WHERE id=?", (data.amount, pid))
    elif kind == "transfer":
        target = store(db, data.destination_id, pid)
        if target["id"] == sid:
            fail("Выберите другую точку для перевода.")
        post(
            db,
            pid,
            sid,
            batch,
            "transfer_out",
            -data.amount,
            note="Перевод в " + target["name"],
            metadata={"destination_id": target["id"]},
        )
        post(
            db,
            pid,
            target["id"],
            batch,
            "transfer_in",
            data.amount,
            note="Перевод из " + s["name"],
            metadata={"source_id": sid},
        )
    elif kind == "upgrade":
        total = totals(db, pid)
        if (
            p["stage"] != 1
            or s["level"] != 1
            or p["day"] < 3
            or total["revenue"] < 500000
        ):
            fail("Для магазина нужны 3 игровых дня и 5 000 ₽ выручки.")
        post(
            db,
            pid,
            sid,
            batch,
            "upgrade",
            -UPGRADE_COST,
            profit=-UPGRADE_COST,
            note="Ларёк расширен до магазина",
        )
        db.execute("UPDATE stores SET level=2 WHERE id=?", (sid,))
        db.execute("UPDATE profiles SET stage=2 WHERE id=?", (pid,))
        add_inventory(db, sid, 2)
    elif kind == "open_store":
        total = totals(db, pid)
        count = db.execute(
            "SELECT count(*) FROM stores WHERE profile_id=?", (pid,)
        ).fetchone()[0]
        if p["stage"] < 2 or p["day"] < 7 or total["revenue"] < 1500000 or count >= 3:
            fail(
                "Для новой точки нужны магазин, 7 дней, 15 000 ₽ выручки и "
                "менее трёх точек."
            )
        if s["cash"] < OPEN_COST + SEED_CASH:
            fail(
                "Нужно 9 000 ₽: 6 000 ₽ на открытие и 3 000 ₽ переводом в новую кассу."
            )
        name = (data.name or "Новая точка").strip()
        if not name:
            fail("Введите название новой точки.")
        target = identifier()
        post(
            db,
            pid,
            sid,
            batch,
            "opening",
            -OPEN_COST,
            profit=-OPEN_COST,
            note="Открытие точки: " + name,
        )
        db.execute(
            "INSERT INTO stores(id,profile_id,name,level,opened_day) VALUES(?,?,?,2,?)",
            (target, pid, name, p["day"]),
        )
        add_inventory(db, target, 2)
        post(
            db,
            pid,
            sid,
            batch,
            "transfer_out",
            -SEED_CASH,
            note="Стартовая касса новой точки",
            metadata={"destination_id": target},
        )
        post(
            db,
            pid,
            target,
            batch,
            "transfer_in",
            SEED_CASH,
            note="Перевод стартовой кассы",
            metadata={"source_id": sid},
        )
        db.execute("UPDATE profiles SET stage=3 WHERE id=?", (pid,))
    return {"kind": kind, "message": "Действие выполнено и записано в журнал."}
