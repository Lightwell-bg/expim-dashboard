"""Write operations: save an operation and recompute FIFO atomically.

Connections must be opened with isolation_level=None (autocommit mode) so that
the explicit BEGIN IMMEDIATE / COMMIT / ROLLBACK here control the transaction.
"""
from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from .fifo import recalc_product


class NotFound(LookupError):
    """Referenced product or marketplace does not exist."""


@dataclass(frozen=True)
class ReceiptIn:
    product_id: int
    receipt_date: str  # validated ISO date
    qty: int
    unit_cost_kop: int


@dataclass(frozen=True)
class SaleIn:
    sale_date: str  # validated ISO date
    marketplace_id: int
    product_id: int
    qty: int
    unit_price_kop: int
    commission_kop: int
    logistics_kop: int
    ads_kop: int


@contextmanager
def write_tx(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """BEGIN IMMEDIATE ... COMMIT, ROLLBACK on any exception."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


@contextmanager
def read_tx(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """One consistent read snapshot for several SELECTs."""
    conn.execute("BEGIN")
    try:
        yield conn
    finally:
        conn.execute("COMMIT")


def _require(conn: sqlite3.Connection, table: str, row_id: int, label: str) -> None:
    if conn.execute(f"SELECT 1 FROM {table} WHERE id = ?", (row_id,)).fetchone() is None:
        raise NotFound(f"{label} с id={row_id} не найден(а)")


def add_receipt(conn: sqlite3.Connection, data: ReceiptIn) -> int:
    """Insert a purchase batch and recompute FIFO for its product. Returns new id."""
    with write_tx(conn):
        _require(conn, "products", data.product_id, "Товар")
        cur = conn.execute(
            "INSERT INTO receipts (product_id, receipt_date, qty, unit_cost_kop) VALUES (?, ?, ?, ?)",
            (data.product_id, data.receipt_date, data.qty, data.unit_cost_kop),
        )
        new_id = int(cur.lastrowid)
        recalc_product(conn, data.product_id)
    return new_id


def add_sale(conn: sqlite3.Connection, data: SaleIn) -> int:
    """Insert a sale and recompute FIFO; InsufficientStock rolls everything back."""
    with write_tx(conn):
        _require(conn, "products", data.product_id, "Товар")
        _require(conn, "marketplaces", data.marketplace_id, "Площадка")
        cur = conn.execute(
            "INSERT INTO sales (sale_date, marketplace_id, product_id, qty, unit_price_kop, "
            "commission_kop, logistics_kop, ads_kop) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (data.sale_date, data.marketplace_id, data.product_id, data.qty, data.unit_price_kop,
             data.commission_kop, data.logistics_kop, data.ads_kop),
        )
        new_id = int(cur.lastrowid)
        recalc_product(conn, data.product_id)
    return new_id


def recalc_all(conn: sqlite3.Connection) -> None:
    """Recompute FIFO for every product inside the caller's transaction."""
    for (pid,) in conn.execute("SELECT id FROM products ORDER BY id").fetchall():
        recalc_product(conn, pid)
