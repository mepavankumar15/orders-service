-- Data-integrity checks for the Orders Service (SQLite).
-- Each query should return ZERO rows on a healthy database.
-- Run:  python scripts/run_sql_checks.py  [path-to-db]

-- CHK-01  Products with negative stock (oversell / race condition / BUG-001, BUG-004, BUG-005)
SELECT 'CHK-01 negative stock' AS check_name, id, name, stock FROM products WHERE stock < 0;

-- CHK-02  Products with negative price (BUG-001)
SELECT 'CHK-02 negative price' AS check_name, id, name, price FROM products WHERE price < 0;

-- CHK-03  Orders with zero or negative quantity (BUG-004)
SELECT 'CHK-03 non-positive quantity' AS check_name, id, product_id, quantity FROM orders WHERE quantity <= 0;

-- CHK-04  Orders pointing at a product that does not exist (orphans)
SELECT 'CHK-04 orphan order' AS check_name, o.id, o.product_id
FROM orders o LEFT JOIN products p ON p.id = o.product_id
WHERE p.id IS NULL;

-- CHK-05  Duplicate orders for one idempotency key (BUG-007)
SELECT 'CHK-05 duplicate idempotency key' AS check_name, idempotency_key, COUNT(*) AS orders
FROM orders WHERE idempotency_key IS NOT NULL
GROUP BY idempotency_key HAVING COUNT(*) > 1;

-- CHK-06  Stock reconciliation: initial_stock - SUM(ordered quantity) must equal current stock.
--         A mismatch means stock updates were lost (race condition, BUG-005) or
--         bad quantities were applied (BUG-004).
SELECT 'CHK-06 stock does not reconcile' AS check_name, p.id, p.initial_stock,
       COALESCE(SUM(o.quantity), 0) AS ordered, p.stock AS current_stock,
       (p.initial_stock - COALESCE(SUM(o.quantity), 0)) AS expected_stock
FROM products p LEFT JOIN orders o ON o.product_id = p.id
GROUP BY p.id
HAVING p.stock <> (p.initial_stock - COALESCE(SUM(o.quantity), 0));
