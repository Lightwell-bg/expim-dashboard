import pytest

from backend.app import db, money, reports, services
from backend.app.fifo import recalc_product

SALE = {"sale_date": "2026-12-08", "product_id": 1, "marketplace_id": 1, "qty": 1,
        "unit_price": "1500", "commission": "0", "logistics": "0", "ads": "0"}
RECEIPT = {"receipt_date": "2026-12-08", "product_id": 1, "qty": 1, "unit_cost": "100"}


def _empty_db(path):
    """Schema only, no seed."""
    c = db.connect(path)
    c.executescript(db.SCHEMA_PATH.read_text(encoding="utf-8"))
    return c


def test_recalc_twice_is_identical(conn):
    def snap():
        return [tuple(r) for r in conn.execute(
            "SELECT sale_id, receipt_id, qty, cost_kop FROM fifo_allocations ORDER BY sale_id, receipt_id")]
    before = snap()
    with services.write_tx(conn):
        services.recalc_all(conn)
        services.recalc_all(conn)
    assert snap() == before


def test_out_of_order_entry_is_date_ordered(tmp_path):
    c = _empty_db(str(tmp_path / "o.db"))
    c.execute("INSERT INTO products (name) VALUES ('X')")
    c.execute("INSERT INTO marketplaces (code, name) VALUES ('ozon', 'Ozon')")
    # Later receipt is entered first, earlier one later; sale on 12-10.
    services.add_receipt(c, services.ReceiptIn(1, "2026-12-05", 1, 20000))
    services.add_receipt(c, services.ReceiptIn(1, "2026-12-01", 1, 10000))
    sid = services.add_sale(c, services.SaleIn("2026-12-10", 1, 1, 1, 50000, 0, 0, 0))
    row = c.execute("SELECT cost_kop FROM fifo_allocations WHERE sale_id = ?", (sid,)).fetchone()
    assert row[0] == 10000  # oldest batch by date, not by entry order
    c.close()


def test_same_day_receipt_then_sale(tmp_path):
    c = _empty_db(str(tmp_path / "s.db"))
    c.execute("INSERT INTO products (name) VALUES ('X')")
    c.execute("INSERT INTO marketplaces (code, name) VALUES ('wb', 'WB')")
    # Sale is entered before the receipt of the same date; both orders must work.
    services.add_receipt(c, services.ReceiptIn(1, "2026-12-01", 1, 10000))
    services.add_sale(c, services.SaleIn("2026-12-02", 1, 1, 1, 50000, 0, 0, 0))
    services.add_receipt(c, services.ReceiptIn(1, "2026-12-02", 1, 30000))
    services.add_sale(c, services.SaleIn("2026-12-02", 1, 1, 1, 50000, 0, 0, 0))
    assert reports.sales_report(c, "2026-12-02", "2026-12-02")["totals"]["cogs_kop"] == 40000
    c.close()


@pytest.mark.parametrize("raw,kop", [("1 500,50", 150050), ("1500", 150000), (7, 700), ("0", 0), ("0.5", 50)])
def test_money_parse_ok(raw, kop):
    assert money.parse_rub_to_kop(raw) == kop


@pytest.mark.parametrize("raw", ["1.234", "-1", 1.5, "abc", "", True, "1e3"])
def test_money_parse_rejected(raw):
    with pytest.raises(money.MoneyError):
        money.parse_rub_to_kop(raw)


def test_bad_date_422(client):
    r = client.post("/api/sales", json={**SALE, "sale_date": "2026-02-30"})
    assert r.status_code == 422
    e = r.json()["error"]
    assert e["code"] == "validation_error"
    assert "sale_date" in e["fields"]


def test_period_order_422(client):
    r = client.get("/api/report", params={"date_from": "2026-12-10", "date_to": "2026-12-01"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"
    assert "date_to" in r.json()["error"]["fields"]


def test_missing_param_422(client):
    r = client.get("/api/report", params={"date_from": "2026-12-10"})
    assert r.status_code == 422
    assert "date_to" in r.json()["error"]["fields"]


@pytest.mark.parametrize("qty", [0, 2.5, "2", True, 1_000_001])
def test_bad_qty_422(client, qty):
    r = client.post("/api/receipts", json={**RECEIPT, "qty": qty})
    assert r.status_code == 422
    assert "qty" in r.json()["error"]["fields"]


def test_money_fields_422(client):
    r = client.post("/api/sales", json={**SALE, "unit_price": "0"})
    assert "unit_price" in r.json()["error"]["fields"]
    r = client.post("/api/sales", json={**SALE, "commission": "-5"})
    assert "commission" in r.json()["error"]["fields"]
    r = client.post("/api/sales", json={**SALE, "ads": 1.5})
    assert "ads" in r.json()["error"]["fields"]
    r = client.post("/api/receipts", json={**RECEIPT, "unit_cost": "1.234"})
    assert "unit_cost" in r.json()["error"]["fields"]


def test_zero_costs_and_valid_post(client):
    r = client.post("/api/receipts", json={**RECEIPT, "unit_cost": "0"})
    assert r.status_code == 201
    assert r.json()["unit_cost_kop"] == 0
    r = client.post("/api/sales", json={**SALE, "unit_price": "1 500,50"})
    assert r.status_code == 201
    assert r.json()["unit_price_kop"] == 150050


def test_unknown_ids_422(client):
    r = client.post("/api/sales", json={**SALE, "product_id": 999})
    assert r.status_code == 422
    assert "product_id" in r.json()["error"]["fields"]
    r = client.post("/api/sales", json={**SALE, "marketplace_id": 999})
    assert "marketplace_id" in r.json()["error"]["fields"]
    r = client.post("/api/receipts", json={**RECEIPT, "product_id": 999})
    assert "product_id" in r.json()["error"]["fields"]


def test_empty_period(client):
    r = client.get("/api/report", params={"date_from": "2027-01-01", "date_to": "2027-01-31"})
    assert r.status_code == 200
    b = r.json()
    t = b["totals"]
    assert all(t[k] == 0 for k in t if k != "margin_pct")
    assert t["margin_pct"] is None
    assert b["by_product"] == [] and b["by_marketplace"] == []
    assert b["stock"]["total_qty"] == 4  # stock at end of an empty later period still counts


def test_basic_endpoints(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/bounds").json() == {"min_date": "2026-12-01", "max_date": "2026-12-07"}
    items = client.get("/api/receipts").json()["items"]
    assert len(items) == 3
    first = items[0]
    assert first["current_remaining_qty"] == 0
    third = items[2]
    assert third["current_remaining_qty"] == 3 and third["current_remaining_value_kop"] == 180000
    ranged = client.get("/api/receipts", params={"date_from": "2026-12-03", "date_to": "2026-12-03"})
    assert len(ranged.json()["items"]) == 1
    sales = client.get("/api/sales", params={"date_from": "2026-12-01", "date_to": "2026-12-31",
                                             "marketplace_id": 2}).json()["items"]
    assert len(sales) == 1 and sales[0]["marketplace_code"] == "wb"
    assert client.get("/api/stock", params={"as_of": "2026-12-07"}).json()["total_value_kop"] == 280000
    r = client.get("/api/nope")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_init_db_twice_does_not_duplicate(db_file):
    db.init_db(db_file)
    db.init_db(db_file)
    c = db.connect(db_file)
    assert c.execute("SELECT COUNT(*) FROM receipts").fetchone()[0] == 3
    assert c.execute("SELECT COUNT(*) FROM sales").fetchone()[0] == 3
    assert c.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 2
    c.close()


def test_init_db_skips_seed_when_operations_exist(db_file):
    c = _empty_db(db_file)
    c.execute("INSERT INTO products (name) VALUES ('Свой товар')")
    c.execute("INSERT INTO receipts (product_id, receipt_date, qty, unit_cost_kop) "
              "VALUES (1, '2026-11-01', 1, 100)")
    c.close()
    db.init_db(db_file)
    c = db.connect(db_file)
    assert c.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 1
    assert c.execute("SELECT COUNT(*) FROM sales").fetchone()[0] == 0
    assert c.execute("SELECT value FROM app_meta WHERE key='seeded'").fetchone()[0] == "1"
    c.close()


def test_qty_over_limit_422(client):
    r = client.post("/api/sales", json={**SALE, "qty": 100001})
    assert r.status_code == 422
    assert "qty" in r.json()["error"]["fields"]


def test_money_limit():
    assert money.parse_rub_to_kop("10000000") == 1_000_000_000
    with pytest.raises(money.MoneyError):
        money.parse_rub_to_kop("10000000.01")


def test_unit_price_over_limit_422(client):
    r = client.post("/api/sales", json={**SALE, "unit_price": "10000000.01"})
    assert r.status_code == 422
    assert "unit_price" in r.json()["error"]["fields"]


def test_huge_ids_422(client):
    r = client.post("/api/sales", json={**SALE, "product_id": 9223372036854775808})
    assert r.status_code == 422
    assert "product_id" in r.json()["error"]["fields"]
    r = client.post("/api/receipts", json={**RECEIPT, "product_id": 9223372036854775808})
    assert r.status_code == 422
    r = client.get("/api/sales", params={"date_from": "2026-12-01", "date_to": "2026-12-31",
                                          "product_id": 9223372036854775808})
    assert r.status_code == 422
