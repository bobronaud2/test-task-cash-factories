import hashlib
import json
import secrets
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    model_validator,
)

from .economy import PRODUCTS, TYPES, identifier, store
from .game import execute, new_game, workspace
from .storage import database

COOKIE = "retail_session"


def policy(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    try:
        origin = request.headers.get("origin")
        parsed = urlsplit(origin) if origin else None
        mismatched = parsed is not None and (
            parsed.netloc != request.headers.get("host")
            or parsed.scheme != request.url.scheme
        )
    except ValueError:
        mismatched = True
    if mismatched or request.headers.get("sec-fetch-site") not in (
        None,
        "same-origin",
        "none",
    ):
        raise HTTPException(403, "Откройте приложение с того же сайта")


router = APIRouter(dependencies=[Depends(policy)])


def profile(request: Request, response: Response):
    token = request.cookies.get(COOKIE, "")
    with database() as db:
        pid = hashlib.sha256(token.encode()).hexdigest()
        if db.execute("SELECT id FROM profiles WHERE id=?", (pid,)).fetchone():
            return pid
        token = secrets.token_urlsafe(32)
        pid = hashlib.sha256(token.encode()).hexdigest()
        new_game(db, pid, secrets.randbelow(2**30))
    response.set_cookie(
        COOKIE,
        token,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
        path="/api/retail",
        max_age=31536000,
    )
    return pid


Profile = Annotated[str, Depends(profile)]


@router.get("/health")
def health():
    return {"status": "ok", "app": "retail", "stage": "ready"}


@router.get("/workspace")
def read_workspace(pid: Profile):
    with database() as db:
        db.execute("BEGIN")
        return workspace(db, pid)


class ActionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_key: str = Field(min_length=8, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")
    kind: Literal[
        "purchase",
        "sale",
        "price",
        "rule",
        "withdraw",
        "upgrade",
        "open_store",
        "transfer",
        "simulate",
        "reset_adaptation",
    ]
    store_id: str | None = Field(default=None, min_length=1, max_length=80)
    product_id: str | None = Field(default=None, min_length=1, max_length=40)
    quantity: StrictInt | None = Field(default=None, ge=1, le=1000)
    amount: StrictInt | None = Field(default=None, ge=1, le=1_000_000_000)
    price: StrictInt | None = Field(default=None, ge=1, le=1_000_000)
    enabled: StrictBool | None = None
    threshold: StrictInt | None = Field(default=None, ge=0, le=319)
    target: StrictInt | None = Field(default=None, ge=1, le=320)
    days: StrictInt | None = Field(default=None, ge=1, le=30)
    destination_id: str | None = Field(default=None, min_length=1, max_length=80)
    name: str | None = Field(default=None, min_length=1, max_length=40)

    @model_validator(mode="after")
    def required_values(self):
        required = {
            "purchase": ["store_id", "product_id", "quantity"],
            "sale": ["store_id", "product_id", "quantity"],
            "price": ["store_id", "product_id", "price"],
            "rule": ["store_id", "product_id", "enabled", "threshold", "target"],
            "withdraw": ["store_id", "amount"],
            "upgrade": ["store_id"],
            "open_store": ["store_id", "name"],
            "transfer": ["store_id", "destination_id", "amount"],
            "simulate": ["days"],
            "reset_adaptation": [],
        }
        if any(getattr(self, key) is None for key in required[self.kind]):
            raise ValueError("Заполните обязательные поля действия")
        if self.product_id is not None and self.product_id not in PRODUCTS:
            raise ValueError("Неизвестный товар")
        return self


@router.post("/actions")
def action(data: ActionInput, pid: Profile):
    payload = data.model_dump(exclude={"client_key"}, exclude_none=True)
    signature = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        existing = db.execute(
            "SELECT * FROM commands WHERE profile_id=? AND client_key=?",
            (pid, data.client_key),
        ).fetchone()
        if existing:
            if existing["signature"] != signature:
                raise HTTPException(
                    409, "Ключ действия уже использован для других данных"
                )
            return {
                "state": workspace(db, pid),
                "receipt": json.loads(existing["receipt"]),
            }
        batch = identifier()
        receipt = {**execute(db, pid, data, batch), "batch_id": batch}
        db.execute(
            "INSERT INTO commands VALUES(?,?,?,?)",
            (pid, data.client_key, signature, json.dumps(receipt, ensure_ascii=False)),
        )
        return {"state": workspace(db, pid), "receipt": receipt}


@router.get("/operations")
def operations(
    pid: Profile,
    store_id: str | None = None,
    kind: str | None = None,
    product_id: str | None = None,
    start: int = 0,
    end: int = 1000000,
    q: str = "",
    page: int = 1,
    limit: int = 25,
):
    if (
        start < 0
        or end < start
        or end > 1000000
        or page > 1000000
        or page < 1
        or limit not in (10, 25, 50, 100)
        or len(q) > 100
    ):
        raise HTTPException(422, "Проверьте период, поиск и размер страницы")
    if kind and kind not in TYPES:
        raise HTTPException(422, "Неизвестный тип операции")
    if product_id and product_id not in PRODUCTS:
        raise HTTPException(422, "Неизвестный товар")
    with database() as db:
        db.execute("BEGIN")
        if store_id:
            store(db, store_id, pid)
        clause = "o.profile_id=? AND day>=? AND day<=?"
        params = [pid, start, end]
        if store_id:
            clause += " AND store_id=?"
            params.append(store_id)
        if kind:
            clause += " AND type=?"
            params.append(kind)
        if product_id:
            clause += " AND product_id=?"
            params.append(product_id)
        if q.strip():
            escaped = (
                q.strip()
                .casefold()
                .replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            clause += " AND o.search_text LIKE ? ESCAPE '\\'"
            params.append("%" + escaped + "%")
        base = " FROM operations o JOIN stores s ON s.id=o.store_id WHERE " + clause
        summary = dict(
            db.execute(
                (
                    "SELECT count(*) AS count,coalesce(sum(amount),0) AS "
                    "cash_delta,coalesce(sum(profit_delta),0) AS profit"
                )
                + base,
                params,
            ).fetchone()
        )
        rows = db.execute(
            "SELECT o.*,s.name AS store_name"
            + base
            + " ORDER BY o.id DESC LIMIT ? OFFSET ?",
            [*params, limit, (page - 1) * limit],
        ).fetchall()
        return {
            "rows": [
                {
                    **dict(r),
                    "metadata": json.loads(r["metadata"]),
                    "product_name": PRODUCTS[r["product_id"]]["name"]
                    if r["product_id"]
                    else None,
                }
                for r in rows
            ],
            "summary": summary,
            "page": page,
            "limit": limit,
        }


@router.delete("/workspace")
def delete_workspace(pid: Profile):
    with database() as db:
        db.execute("DELETE FROM profiles WHERE id=?", (pid,))
    return {"ok": True}
