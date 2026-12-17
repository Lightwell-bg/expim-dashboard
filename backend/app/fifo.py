"""FIFO cost allocation for one product over its whole history.

Rules:
- batches (receipts) are consumed in (receipt_date, id) order;
- sales are processed in (sale_date, id) order, regardless of entry order or marketplace;
- a sale may use only batches with receipt_date <= sale_date, so on the same
  date receipts are effectively applied before sales;
- if at any point a sale cannot be covered, InsufficientStock is raised and
  nothing is written (the caller rolls back the surrounding transaction).
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass


class InsufficientStock(Exception):
    """A sale in the product history exceeds stock available on its date."""

    def __init__(self, product_id: int, product_name: str, sale_date: str, deficit: int,
                 requested: int, available: int) -> None:
        self.product_id = product_id
        self.product_name = product_name
        self.sale_date = sale_date
        self.deficit = deficit
        self.requested = requested
        self.available = available
        super().__init__(self.message)

    @property
    def message(self) -> str:
        d = self.sale_date
        ru_date = f"{d[8:10]}.{d[5:7]}.{d[0:4]}"
        return (
            f"Недостаточно товара «{self.product_name}» на {ru_date}: "
            f"нужно {self.requested} шт., доступно {self.available} шт., "
            f"не хватает {self.deficit} шт."
        )


@dataclass(frozen=True)
class Allocation:
    sale_id: int
    receipt_id: int
    qty: int
    cost_kop: int


def compute_allocations(conn: sqlite3.Connection, product_id: int) -> list[Allocation]:
    """Pure computation (reads only): full FIFO allocation list for a product."""
    batches = conn.execute(
        "SELECT id, receipt_date, qty, unit_cost_kop FROM receipts "
        "WHERE product_id = ? ORDER BY receipt_date, id",
        (product_id,),
    ).fetchall()
    sales = conn.execute(
        "SELECT id, sale_date, qty FROM sales WHERE product_id = ? ORDER BY sale_date, id",
        (product_id,),
    ).fetchall()

    remaining = [int(b[2]) for b in batches]
    allocations: list[Allocation] = []
    head = 0  # index of the earliest batch that may still have stock

    for sale_id, sale_date, sale_qty in sales:
        while head < len(batches) and remaining[head] == 0:
            head += 1
        need = int(sale_qty)
        i = head
        while need > 0 and i < len(batches) and batches[i][1] <= sale_date:
            take = min(need, remaining[i])
            if take:
                remaining[i] -= take
                need -= take
                allocations.append(
                    Allocation(int(sale_id), int(batches[i][0]), take, take * int(batches[i][3]))
                )
            i += 1
        if need > 0:
            available = int(sale_qty) - need
            name_row = conn.execute("SELECT name FROM products WHERE id = ?", (product_id,)).fetchone()
            raise InsufficientStock(
                product_id=product_id,
                product_name=name_row[0] if name_row else str(product_id),
                sale_date=sale_date,
                deficit=need,
                requested=int(sale_qty),
                available=available,
            )
    return allocations


def recalc_product(conn: sqlite3.Connection, product_id: int) -> list[Allocation]:
    """Recompute and persist FIFO allocations for one product.

    Must run inside an open write transaction owned by the caller.
    Computes everything first; writes only if the whole history is feasible.
    """
    allocations = compute_allocations(conn, product_id)
    conn.execute(
        "DELETE FROM fifo_allocations WHERE sale_id IN (SELECT id FROM sales WHERE product_id = ?)",
        (product_id,),
    )
    conn.executemany(
        "INSERT INTO fifo_allocations (sale_id, receipt_id, qty, cost_kop) VALUES (?, ?, ?, ?)",
        [(a.sale_id, a.receipt_id, a.qty, a.cost_kop) for a in allocations],
    )
    return allocations
