"""Read-only reports built on the SQL files in backend/sql."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from . import money, services

SQL_DIR = Path(__file__).resolve().parents[1] / "sql"
_SALES_SQL = (SQL_DIR / "sales_report.sql").read_text(encoding="utf-8")
_STOCK_SQL = (SQL_DIR / "stock_report.sql").read_text(encoding="utf-8")

_METRIC_FIELDS = (
    "sales_count", "qty", "revenue_kop", "cogs_kop", "commission_kop",
    "logistics_kop", "ads_kop", "expenses_kop", "profit_kop",
)


def _metrics(row: sqlite3.Row | dict) -> dict:
    m = {k: int(row[k] or 0) for k in _METRIC_FIELDS}
    m["margin_pct"] = money.margin_percent(m["profit_kop"], m["revenue_kop"])
    return m


def sales_report(conn: sqlite3.Connection, date_from: str, date_to: str) -> dict:
    rows = conn.execute(_SALES_SQL, {"date_from": date_from, "date_to": date_to}).fetchall()
    totals: dict | None = None
    by_product: list[dict] = []
    by_marketplace: list[dict] = []
    for r in rows:
        item = _metrics(r)
        if r["level"] == "total":
            totals = item
            continue
        item = {"id": r["key_id"], "name": r["key_name"], **item}
        (by_product if r["level"] == "product" else by_marketplace).append(item)
    if totals is None:  # pragma: no cover - the SQL always yields a total row
        totals = _metrics({k: 0 for k in _METRIC_FIELDS})
    return {"totals": totals, "by_product": by_product, "by_marketplace": by_marketplace}


def stock_report(conn: sqlite3.Connection, as_of: str) -> dict:
    rows = conn.execute(_STOCK_SQL, {"as_of": as_of}).fetchall()
    batches = [
        {
            "receipt_id": r["receipt_id"],
            "product_id": r["product_id"],
            "product_name": r["product_name"],
            "receipt_date": r["receipt_date"],
            "received_qty": r["received_qty"],
            "unit_cost_kop": r["unit_cost_kop"],
            "remaining_qty": r["remaining_qty"],
            "value_kop": r["value_kop"],
        }
        for r in rows
    ]
    products: dict[int, dict] = {}
    for b in batches:  # rows already ordered by product name
        p = products.setdefault(
            b["product_id"],
            {"product_id": b["product_id"], "product_name": b["product_name"], "qty": 0, "value_kop": 0},
        )
        p["qty"] += b["remaining_qty"]
        p["value_kop"] += b["value_kop"]
    return {
        "as_of": as_of,
        "total_qty": sum(b["remaining_qty"] for b in batches),
        "total_value_kop": sum(b["value_kop"] for b in batches),
        "by_product": list(products.values()),
        "batches": batches,
    }


def full_report(conn: sqlite3.Connection, date_from: str, date_to: str) -> dict:
    """Sales report and stock at period end from ONE consistent read snapshot."""
    with services.read_tx(conn):
        sales = sales_report(conn, date_from, date_to)
        stock = stock_report(conn, date_to)
    return {"period": {"date_from": date_from, "date_to": date_to}, **sales, "stock": stock}


def list_sales(
    conn: sqlite3.Connection,
    date_from: str,
    date_to: str,
    product_id: int | None = None,
    marketplace_id: int | None = None,
) -> dict:
    where = ["s.sale_date BETWEEN :date_from AND :date_to"]
    params: dict = {"date_from": date_from, "date_to": date_to}
    if product_id is not None:
        where.append("s.product_id = :product_id")
        params["product_id"] = product_id
    if marketplace_id is not None:
        where.append("s.marketplace_id = :marketplace_id")
        params["marketplace_id"] = marketplace_id
    with services.read_tx(conn):
        rows = conn.execute(
            "SELECT s.id, s.sale_date, s.product_id, p.name AS product_name, s.marketplace_id, "
            "m.code AS marketplace_code, m.name AS marketplace_name, s.qty, s.unit_price_kop, "
            "s.commission_kop, s.logistics_kop, s.ads_kop "
            "FROM sales s JOIN products p ON p.id = s.product_id "
            "JOIN marketplaces m ON m.id = s.marketplace_id "
            f"WHERE {' AND '.join(where)} ORDER BY s.sale_date, s.id",
            params,
        ).fetchall()
        allocs: dict[int, list[dict]] = {}
        if rows:
            alloc_rows = conn.execute(
                "SELECT fa.sale_id, fa.receipt_id, r.receipt_date, fa.qty, r.unit_cost_kop, fa.cost_kop "
                "FROM fifo_allocations fa JOIN receipts r ON r.id = fa.receipt_id "
                "JOIN sales s ON s.id = fa.sale_id "
                f"WHERE {' AND '.join(where)} ORDER BY r.receipt_date, fa.receipt_id",
                params,
            ).fetchall()
            for a in alloc_rows:
                allocs.setdefault(a["sale_id"], []).append({
                    "receipt_id": a["receipt_id"],
                    "receipt_date": a["receipt_date"],
                    "qty": a["qty"],
                    "unit_cost_kop": a["unit_cost_kop"],
                    "cost_kop": a["cost_kop"],
                })
    items = []
    for r in rows:
        al = allocs.get(r["id"], [])
        revenue = r["qty"] * r["unit_price_kop"]
        cogs = sum(a["cost_kop"] for a in al)
        expenses = r["commission_kop"] + r["logistics_kop"] + r["ads_kop"]
        profit = revenue - cogs - expenses
        items.append({
            "id": r["id"],
            "sale_date": r["sale_date"],
            "product_id": r["product_id"],
            "product_name": r["product_name"],
            "marketplace_id": r["marketplace_id"],
            "marketplace_code": r["marketplace_code"],
            "marketplace_name": r["marketplace_name"],
            "qty": r["qty"],
            "unit_price_kop": r["unit_price_kop"],
            "revenue_kop": revenue,
            "cogs_kop": cogs,
            "commission_kop": r["commission_kop"],
            "logistics_kop": r["logistics_kop"],
            "ads_kop": r["ads_kop"],
            "expenses_kop": expenses,
            "profit_kop": profit,
            "margin_pct": money.margin_percent(profit, revenue),
            "allocations": al,
        })
    return {"period": {"date_from": date_from, "date_to": date_to}, "items": items}


def list_receipts(conn: sqlite3.Connection, date_from: str | None = None, date_to: str | None = None) -> dict:
    where = []
    params: dict = {}
    if date_from is not None:
        where.append("r.receipt_date >= :date_from")
        params["date_from"] = date_from
    if date_to is not None:
        where.append("r.receipt_date <= :date_to")
        params["date_to"] = date_to
    clause = f"WHERE {' AND '.join(where)}" if where else ""
    rows = conn.execute(
        "SELECT r.id, r.receipt_date, r.product_id, p.name AS product_name, r.qty, r.unit_cost_kop, "
        "r.qty - COALESCE((SELECT SUM(fa.qty) FROM fifo_allocations fa WHERE fa.receipt_id = r.id), 0) "
        "AS remaining "
        f"FROM receipts r JOIN products p ON p.id = r.product_id {clause} "
        "ORDER BY r.receipt_date, r.id",
        params,
    ).fetchall()
    return {
        "items": [
            {
                "id": r["id"],
                "receipt_date": r["receipt_date"],
                "product_id": r["product_id"],
                "product_name": r["product_name"],
                "qty": r["qty"],
                "unit_cost_kop": r["unit_cost_kop"],
                "total_cost_kop": r["qty"] * r["unit_cost_kop"],
                "current_remaining_qty": r["remaining"],
                "current_remaining_value_kop": r["remaining"] * r["unit_cost_kop"],
            }
            for r in rows
        ]
    }


def bounds(conn: sqlite3.Connection) -> dict:
    row = conn.execute(
        "SELECT MIN(d) AS mn, MAX(d) AS mx FROM ("
        "SELECT receipt_date AS d FROM receipts UNION ALL SELECT sale_date FROM sales)"
    ).fetchone()
    return {"min_date": row["mn"], "max_date": row["mx"]}
