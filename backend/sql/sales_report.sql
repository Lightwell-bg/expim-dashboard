-- Sales report for a period [:date_from, :date_to], both bounds inclusive.
-- Step 1: FIFO rows are aggregated to ONE cost per sale (alloc),
--         so a sale split over two batches still counts its costs once.
-- Step 2: per-sale lines with revenue, marketplace costs and profit.
-- Step 3: product / marketplace / total levels via UNION ALL (SQLite has no GROUPING SETS).
-- Amounts are integer kopecks. Margin is computed in Python with Decimal.
WITH alloc AS (
    SELECT sale_id, SUM(cost_kop) AS cogs_kop
    FROM fifo_allocations
    GROUP BY sale_id
),
lines AS (
    SELECT
        s.id                                                AS sale_id,
        s.product_id                                        AS product_id,
        p.name                                              AS product_name,
        s.marketplace_id                                    AS marketplace_id,
        m.name                                              AS marketplace_name,
        s.qty                                               AS qty,
        s.qty * s.unit_price_kop                            AS revenue_kop,
        COALESCE(a.cogs_kop, 0)                             AS cogs_kop,
        s.commission_kop                                    AS commission_kop,
        s.logistics_kop                                     AS logistics_kop,
        s.ads_kop                                           AS ads_kop,
        s.commission_kop + s.logistics_kop + s.ads_kop      AS expenses_kop
    FROM sales s
    JOIN products p     ON p.id = s.product_id
    JOIN marketplaces m ON m.id = s.marketplace_id
    LEFT JOIN alloc a   ON a.sale_id = s.id
    WHERE s.sale_date BETWEEN :date_from AND :date_to
)
SELECT 'product' AS level, product_id AS key_id, product_name AS key_name,
       COUNT(*) AS sales_count, SUM(qty) AS qty,
       SUM(revenue_kop) AS revenue_kop, SUM(cogs_kop) AS cogs_kop,
       SUM(commission_kop) AS commission_kop, SUM(logistics_kop) AS logistics_kop,
       SUM(ads_kop) AS ads_kop, SUM(expenses_kop) AS expenses_kop,
       SUM(revenue_kop) - SUM(cogs_kop) - SUM(expenses_kop) AS profit_kop
FROM lines
GROUP BY product_id, product_name

UNION ALL

SELECT 'marketplace', marketplace_id, marketplace_name,
       COUNT(*), SUM(qty),
       SUM(revenue_kop), SUM(cogs_kop),
       SUM(commission_kop), SUM(logistics_kop),
       SUM(ads_kop), SUM(expenses_kop),
       SUM(revenue_kop) - SUM(cogs_kop) - SUM(expenses_kop)
FROM lines
GROUP BY marketplace_id, marketplace_name

UNION ALL

-- No GROUP BY: always exactly one total row, zeros for an empty period.
SELECT 'total', NULL, 'Итого',
       COUNT(*), COALESCE(SUM(qty), 0),
       COALESCE(SUM(revenue_kop), 0), COALESCE(SUM(cogs_kop), 0),
       COALESCE(SUM(commission_kop), 0), COALESCE(SUM(logistics_kop), 0),
       COALESCE(SUM(ads_kop), 0), COALESCE(SUM(expenses_kop), 0),
       COALESCE(SUM(revenue_kop) - SUM(cogs_kop) - SUM(expenses_kop), 0)
FROM lines

ORDER BY 1, 3;
