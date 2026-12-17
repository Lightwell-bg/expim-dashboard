-- Stock by batch at the end of :as_of (inclusive).
-- Batch remainder = received qty - FIFO write-offs of sales dated <= :as_of.
-- FIFO processes history in date order, so later sales never affect this remainder.
WITH used AS (
    SELECT fa.receipt_id, SUM(fa.qty) AS used_qty
    FROM fifo_allocations fa
    JOIN sales s ON s.id = fa.sale_id
    WHERE s.sale_date <= :as_of
    GROUP BY fa.receipt_id
)
SELECT
    r.id                                       AS receipt_id,
    r.product_id                               AS product_id,
    p.name                                     AS product_name,
    r.receipt_date                             AS receipt_date,
    r.qty                                      AS received_qty,
    r.unit_cost_kop                            AS unit_cost_kop,
    r.qty - COALESCE(u.used_qty, 0)            AS remaining_qty,
    (r.qty - COALESCE(u.used_qty, 0)) * r.unit_cost_kop AS value_kop
FROM receipts r
JOIN products p ON p.id = r.product_id
LEFT JOIN used u ON u.receipt_id = r.id
WHERE r.receipt_date <= :as_of
  AND r.qty - COALESCE(u.used_qty, 0) > 0
ORDER BY p.name, r.receipt_date, r.id;
