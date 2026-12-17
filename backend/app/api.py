"""JSON API routes. Handlers are sync; each request gets its own connection."""
from __future__ import annotations

import sqlite3
from collections.abc import Iterator

from fastapi import APIRouter, Depends, Query, Request

from . import db, reports, schemas, services
from .schemas import ApiValidationError

router = APIRouter(prefix="/api")


def get_conn(request: Request) -> Iterator[sqlite3.Connection]:
    conn = db.connect(request.app.state.db_path)
    try:
        yield conn
    finally:
        conn.close()


Conn = Depends(get_conn)


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/products")
def products(conn: sqlite3.Connection = Conn) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT id, name FROM products ORDER BY name, id")]


@router.get("/marketplaces")
def marketplaces(conn: sqlite3.Connection = Conn) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT id, code, name FROM marketplaces ORDER BY id")]


@router.get("/bounds")
def bounds(conn: sqlite3.Connection = Conn) -> dict:
    return reports.bounds(conn)


@router.get("/report")
def report(date_from: str, date_to: str, conn: sqlite3.Connection = Conn) -> dict:
    schemas.check_period(date_from, date_to)
    return reports.full_report(conn, date_from, date_to)


@router.get("/sales")
def sales(
    date_from: str,
    date_to: str,
    product_id: int | None = Query(None, ge=1, le=9223372036854775807),
    marketplace_id: int | None = Query(None, ge=1, le=9223372036854775807),
    conn: sqlite3.Connection = Conn,
) -> dict:
    schemas.check_period(date_from, date_to)
    return reports.list_sales(conn, date_from, date_to, product_id, marketplace_id)


@router.get("/receipts")
def receipts(
    date_from: str | None = None,
    date_to: str | None = None,
    conn: sqlite3.Connection = Conn,
) -> dict:
    errors: dict[str, str] = {}
    for name, val in (("date_from", date_from), ("date_to", date_to)):
        if val is not None:
            try:
                schemas.check_date(val)
            except ValueError as exc:
                errors[name] = str(exc)
    if not errors and date_from and date_to and date_from > date_to:
        errors["date_to"] = "Дата окончания не может быть раньше даты начала"
    if errors:
        raise ApiValidationError(errors)
    return reports.list_receipts(conn, date_from, date_to)


@router.get("/stock")
def stock(as_of: str, conn: sqlite3.Connection = Conn) -> dict:
    schemas.check_single_date("as_of", as_of)
    with services.read_tx(conn):
        return reports.stock_report(conn, as_of)


@router.post("/receipts", status_code=201)
def create_receipt(body: schemas.ReceiptBody, conn: sqlite3.Connection = Conn) -> dict:
    data = services.ReceiptIn(
        product_id=body.product_id,
        receipt_date=body.receipt_date,
        qty=body.qty,
        unit_cost_kop=body.unit_cost,  # already converted to kopecks by the validator
    )
    new_id = services.add_receipt(conn, data)
    return {
        "id": new_id,
        "receipt_date": data.receipt_date,
        "product_id": data.product_id,
        "qty": data.qty,
        "unit_cost_kop": data.unit_cost_kop,
    }


@router.post("/sales", status_code=201)
def create_sale(body: schemas.SaleBody, conn: sqlite3.Connection = Conn) -> dict:
    data = services.SaleIn(
        sale_date=body.sale_date,
        marketplace_id=body.marketplace_id,
        product_id=body.product_id,
        qty=body.qty,
        unit_price_kop=body.unit_price,
        commission_kop=body.commission,
        logistics_kop=body.logistics,
        ads_kop=body.ads,
    )
    new_id = services.add_sale(conn, data)
    return {
        "id": new_id,
        "sale_date": data.sale_date,
        "product_id": data.product_id,
        "marketplace_id": data.marketplace_id,
        "qty": data.qty,
        "unit_price_kop": data.unit_price_kop,
        "commission_kop": data.commission_kop,
        "logistics_kop": data.logistics_kop,
        "ads_kop": data.ads_kop,
    }
