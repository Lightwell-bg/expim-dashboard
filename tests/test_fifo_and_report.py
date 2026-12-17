import pytest

from backend.app import reports, services
from backend.app.fifo import InsufficientStock


def _ids(conn):
    pid = {r["name"]: r["id"] for r in conn.execute("SELECT id, name FROM products")}
    mid = {r["code"]: r["id"] for r in conn.execute("SELECT id, code FROM marketplaces")}
    return pid, mid


def _sale_allocs(conn, sale_date, mp_code, product):
    return [
        (r["receipt_date"], r["qty"], r["cost_kop"])
        for r in conn.execute(
            "SELECT r.receipt_date, fa.qty, fa.cost_kop FROM fifo_allocations fa "
            "JOIN sales s ON s.id = fa.sale_id JOIN receipts r ON r.id = fa.receipt_id "
            "JOIN marketplaces m ON m.id = s.marketplace_id JOIN products p ON p.id = s.product_id "
            "WHERE s.sale_date = ? AND m.code = ? AND p.name = ? ORDER BY r.receipt_date",
            (sale_date, mp_code, product),
        )
    ]


def _alloc_snapshot(conn):
    return [tuple(r) for r in conn.execute(
        "SELECT sale_id, receipt_id, qty, cost_kop FROM fifo_allocations ORDER BY id")]


def test_fifo_seed_and_totals(conn):
    assert _sale_allocs(conn, "2026-12-05", "ozon", "Товар А") == [
        ("2026-12-01", 1, 80000), ("2026-12-03", 1, 100000)]
    assert _sale_allocs(conn, "2026-12-06", "wb", "Товар А") == [("2026-12-03", 1, 100000)]

    rep = reports.sales_report(conn, "2026-12-01", "2026-12-31")
    t = rep["totals"]
    assert t["revenue_kop"] == 690000
    assert t["cogs_kop"] == 400000
    assert t["expenses_kop"] == 129000
    assert t["profit_kop"] == 161000
    assert t["margin_pct"] == "23.33"
    assert t["commission_kop"] == 69000
    assert t["logistics_kop"] == 27000
    assert t["ads_kop"] == 33000
    assert t["sales_count"] == 3

    mp = {i["name"]: i for i in rep["by_marketplace"]}
    assert mp["Ozon"]["profit_kop"] == 141000
    assert mp["WB"]["profit_kop"] == 20000
    pr = {i["name"]: i for i in rep["by_product"]}
    assert pr["Товар А"]["profit_kop"] == 85000
    assert pr["Товар Б"]["profit_kop"] == 76000
    # Ozon А sale: expenses 300+100+150 = 550 rub counted once despite two allocation rows
    sales = reports.list_sales(conn, "2026-12-05", "2026-12-05")["items"]
    assert sales[0]["expenses_kop"] == 55000
    assert len(sales[0]["allocations"]) == 2

    st = reports.stock_report(conn, "2026-12-07")
    by = {p["product_name"]: p for p in st["by_product"]}
    assert (by["Товар А"]["qty"], by["Товар А"]["value_kop"]) == (1, 100000)
    assert (by["Товар Б"]["qty"], by["Товар Б"]["value_kop"]) == (3, 180000)
    assert st["total_value_kop"] == 280000


def test_period_filter(conn, client):
    rep = reports.sales_report(conn, "2026-12-06", "2026-12-06")
    t = rep["totals"]
    assert (t["sales_count"], t["revenue_kop"], t["cogs_kop"], t["expenses_kop"], t["profit_kop"]) == (
        1, 150000, 100000, 30000, 20000)
    st = reports.stock_report(conn, "2026-12-06")
    by = {p["product_name"]: p for p in st["by_product"]}
    assert by["Товар А"]["qty"] == 1 and by["Товар Б"]["qty"] == 5
    assert st["total_value_kop"] == 400000

    r = client.get("/api/report", params={"date_from": "2026-12-06", "date_to": "2026-12-06"})
    assert r.status_code == 200
    body = r.json()
    assert body["period"] == {"date_from": "2026-12-06", "date_to": "2026-12-06"}
    assert body["totals"]["sales_count"] == 1
    assert body["totals"]["profit_kop"] == 20000
    assert body["stock"]["as_of"] == "2026-12-06"
    assert body["stock"]["total_value_kop"] == 400000


def test_backdated_receipt_and_atomic_rejection(conn, client):
    pid, mid = _ids(conn)
    services.add_receipt(conn, services.ReceiptIn(pid["Товар А"], "2026-12-02", 2, 90000))

    rep = reports.sales_report(conn, "2026-12-01", "2026-12-31")
    mp = {i["name"]: i for i in rep["by_marketplace"]}
    assert mp["Ozon"]["cogs_kop"] == 170000 + 120000  # Ozon А 170000 + Ozon Б 120000
    pr = {i["name"]: i for i in rep["by_product"]}
    assert pr["Товар А"]["cogs_kop"] == 170000 + 90000
    wb_sales = reports.list_sales(conn, "2026-12-06", "2026-12-06")["items"]
    assert wb_sales[0]["cogs_kop"] == 90000
    assert rep["totals"]["cogs_kop"] == 380000
    assert rep["totals"]["profit_kop"] == 181000
    assert reports.stock_report(conn, "2026-12-07")["total_value_kop"] == 480000

    count_before = conn.execute("SELECT COUNT(*) FROM sales").fetchone()[0]
    allocs_before = _alloc_snapshot(conn)
    totals_before = reports.sales_report(conn, "2026-12-01", "2026-12-31")["totals"]

    bad = services.SaleIn("2026-12-01", mid["ozon"], pid["Товар А"], 2, 150000, 0, 0, 0)
    with pytest.raises(InsufficientStock) as ei:
        services.add_sale(conn, bad)
    assert ei.value.deficit == 1
    assert ei.value.available == 1

    assert conn.execute("SELECT COUNT(*) FROM sales").fetchone()[0] == count_before
    assert conn.execute("SELECT COUNT(*) FROM sales WHERE sale_date = '2026-12-01'").fetchone()[0] == 0
    assert _alloc_snapshot(conn) == allocs_before
    assert reports.sales_report(conn, "2026-12-01", "2026-12-31")["totals"] == totals_before
    assert not conn.in_transaction

    # Same sale through the HTTP API (client uses its own fresh DB with the same seed)
    products = {p["name"]: p["id"] for p in client.get("/api/products").json()}
    mps = {m["code"]: m["id"] for m in client.get("/api/marketplaces").json()}
    r = client.post("/api/sales", json={
        "sale_date": "2026-12-01", "product_id": products["Товар А"], "marketplace_id": mps["ozon"],
        "qty": 2, "unit_price": "1500", "commission": "0", "logistics": "0", "ads": "0"})
    assert r.status_code == 409
    err = r.json()["error"]
    assert err["code"] == "insufficient_stock"
    assert err["deficit"] == 1
    assert err["available"] == 1
