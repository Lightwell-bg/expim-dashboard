"""Demo data (December 2026), loaded only into an empty database."""
from __future__ import annotations

import logging
import sqlite3

from . import services

logger = logging.getLogger(__name__)

PRODUCTS = ["Товар А", "Товар Б"]
MARKETPLACES = [("ozon", "Ozon"), ("wb", "WB")]

# (date, product, qty, unit cost in rubles)
RECEIPTS = [
    ("2026-12-01", "Товар А", 1, 800),
    ("2026-12-03", "Товар А", 3, 1000),
    ("2026-12-04", "Товар Б", 5, 600),
]

# (date, marketplace code, product, qty, unit price, commission, logistics, ads) in rubles
SALES = [
    ("2026-12-05", "ozon", "Товар А", 2, 1500, 300, 100, 150),
    ("2026-12-06", "wb", "Товар А", 1, 1500, 150, 50, 100),
    ("2026-12-07", "ozon", "Товар Б", 2, 1200, 240, 120, 80),
]


def seed_if_empty(conn: sqlite3.Connection) -> bool:
    """Seed once, atomically. Returns True when demo data was inserted."""
    with services.write_tx(conn):
        if conn.execute("SELECT 1 FROM app_meta WHERE key = 'seeded'").fetchone():
            return False
        has_ops = conn.execute(
            "SELECT EXISTS(SELECT 1 FROM receipts) OR EXISTS(SELECT 1 FROM sales)"
        ).fetchone()[0]
        if has_ops:
            # Existing operations: never seed, but remember it so we never retry.
            conn.execute("INSERT INTO app_meta (key, value) VALUES ('seeded', '1')")
            return False

        for name in PRODUCTS:
            conn.execute("INSERT OR IGNORE INTO products (name) VALUES (?)", (name,))
        for code, name in MARKETPLACES:
            conn.execute("INSERT OR IGNORE INTO marketplaces (code, name) VALUES (?, ?)", (code, name))
        pid = {r["name"]: r["id"] for r in conn.execute("SELECT id, name FROM products")}
        mid = {r["code"]: r["id"] for r in conn.execute("SELECT id, code FROM marketplaces")}

        for date, prod, qty, cost in RECEIPTS:
            conn.execute(
                "INSERT INTO receipts (product_id, receipt_date, qty, unit_cost_kop) VALUES (?, ?, ?, ?)",
                (pid[prod], date, qty, cost * 100),
            )
        for date, code, prod, qty, price, com, log, ads in SALES:
            conn.execute(
                "INSERT INTO sales (sale_date, marketplace_id, product_id, qty, unit_price_kop, "
                "commission_kop, logistics_kop, ads_kop) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (date, mid[code], pid[prod], qty, price * 100, com * 100, log * 100, ads * 100),
            )
        services.recalc_all(conn)
        conn.execute("INSERT INTO app_meta (key, value) VALUES ('seeded', '1')")
    logger.info("Demo data loaded")
    return True
