# Defect Reports — Orders Service v0.1.0

Found by executing the test suite in this repo (pytest, Postman/Newman, SQL checks).
Raw evidence: [`docs/evidence/`](docs/evidence/). Environment: Python 3.13, SQLite, FastAPI, local run.

**Severity** = impact on the system/data. **Priority** = how soon it should be fixed.
All defects below are status **Open** (build under test: `0.1.0`).

| ID | Title | Severity | Priority | Test cases |
|---|---|---|---|---|
| BUG-001 | Negative price and stock accepted when creating a product | Major | P2 | TC-012 |
| BUG-002 | Pagination off-by-one skips first product and leaks rows across pages | Major | P2 | TC-013, TC-014 |
| BUG-003 | SQL injection in `GET /products/search` | **Critical** | **P1** | TC-015 |
| BUG-004 | Orders accept zero/negative quantity and quantity above stock | **Critical** | **P1** | TC-022, TC-023, TC-030 |
| BUG-005 | Race condition: concurrent orders oversell and lose stock updates | **Critical** | **P1** | TC-024, TC-030 |
| BUG-006 | `/orders/today` returns yesterday's orders during 00:00–05:30 IST | Minor | P3 | TC-025 |
| BUG-007 | Idempotency key not safe under concurrency or restart | Major | P1 | TC-026, TC-027 |
| BUG-008 | `GET /orders?seller_id=` returns wrong rows (bad JOIN) | Major | P2 | TC-028 |

---

## BUG-001 — Negative price and stock accepted when creating a product
**Severity:** Major  **Priority:** P2  **Component:** `POST /products`

**Steps**
1. `POST /sellers` to create a seller (id 1).
2. `POST /products` with `{"name":"Bad","price":-1,"stock":5,"seller_id":1}`.
3. Repeat with `"price":10,"stock":-5`.

**Expected:** `400` or `422` with a validation error.
**Actual:** `200 OK`; the product is stored with the negative value.
**Evidence:** `pytest` TC-012 (3 parametrised cases) and Newman TC-012a/b; SQL `CHK-02` returns the row (`id 2, price -5.0`).
**Impact:** Negative prices corrupt revenue totals; negative stock breaks availability logic.

## BUG-002 — Pagination off-by-one
**Severity:** Major  **Priority:** P2  **Component:** `GET /products`

**Steps**
1. Create 15 products (ids 1–15).
2. `GET /products?page=1&page_size=10`, then `page=2`.

**Expected:** page 1 = ids 1–10, page 2 = ids 11–15.
**Actual:** page 1 = ids **2–11** (first row skipped); page 2 begins at 12 and id 1 is never returned.
**Evidence:** TC-013 failure: `assert [2, 3, 4, 5, 6, 7, ...] == [1, 2, 3, 4, 5, 6, ...]`; TC-014 shows the same drift.
**Impact:** Clients silently miss records and see rows out of order across pages.

## BUG-003 — SQL injection in product search
**Severity:** Critical  **Priority:** P1  **Component:** `GET /products/search`

**Steps**
1. Create products "Laptop" and "Phone".
2. `GET /products/search?name=' OR '1'='1`

**Expected:** `200` with `[]` (input treated as a literal name).
**Actual:** `200` with **every product** in the table.
**Evidence:** TC-015 and Newman TC-015: `expected [ {id: 1 …}, …(2 more) ] to deeply equal []`.
**Impact:** The query is built with string formatting, so an attacker can read or alter arbitrary data. Fix: use bound parameters.

## BUG-004 — Order quantity not validated
**Severity:** Critical  **Priority:** P1  **Component:** `POST /orders`

**Steps**
1. Create a product with stock 5.
2. `POST /orders` with `quantity: 0`, then `-3`, then `999`.

**Expected:** `400`/`422` for 0 and -3; `400`/`409` for 999 (more than stock).
**Actual:** `200 OK` for all three. A negative quantity **increases** stock; 999 drives stock to -994.
**Evidence:** TC-022 (zero, negative), TC-023; SQL `CHK-03` (2 rows with quantity 0 and -2) and `CHK-06` (product 3: current stock 10, expected 7 after orders of 0 and -2 plus four duplicates).
**Impact:** Inventory can be inflated or oversold by any caller.

## BUG-005 — Race condition on stock
**Severity:** Critical  **Priority:** P1  **Component:** `POST /orders`

**Steps**
1. Create a product with stock 3.
2. Send 10 concurrent `POST /orders` requests of quantity 1.

**Expected:** at most 3 succeed; final stock 0.
**Actual:** **all 10 succeed**; final stock is 2 (updates lost because each request read stock 3 before any wrote).
**Evidence:** TC-024 (`assert 10 <= 3`); SQL `CHK-06` on the demo DB: `initial 3, ordered 10, current 2, expected -7`.
**Impact:** Overselling with no error and silent stock drift. Fix: atomic `UPDATE … SET stock = stock - :q WHERE stock >= :q` or a row lock.

## BUG-006 — `/orders/today` timezone mismatch
**Severity:** Minor  **Priority:** P3  **Component:** `GET /orders/today`

**Steps** (clock frozen in the test so it is repeatable)
1. Store an order at 25 Dec 10:00 server-local time (IST).
2. Set the time to 26 Dec 02:00 IST (= 25 Dec 20:30 UTC).
3. `GET /orders/today`

**Expected:** `[]` (the order is from yesterday).
**Actual:** the order is returned as "today".
**Evidence:** TC-025 failure: `assert [{'id': 1, …}] == []`.
**Impact:** Daily reports are wrong for five and a half hours each night on an IST server. Cause: timestamps stored with local `now()` but compared with `utcnow()`.

## BUG-007 — Idempotency not reliable
**Severity:** Major  **Priority:** P1  **Component:** `POST /orders`

**Steps**
- A: send 5 concurrent requests with the same `idempotency_key`.
- B: send a request with a key, restart the service (cache cleared), send it again.

**Expected:** one order in both cases.
**Actual:** A created **5 orders** (`len({1,2,3,4,5}) == 5`); B created a second order.
**Evidence:** TC-026, TC-027; SQL `CHK-05`: key `dup-1` has 4 orders.
**Impact:** A customer who retries after a timeout is charged twice. Cause: the key is held in a process-local dict instead of a unique DB constraint.

## BUG-008 — Wrong JOIN when filtering orders by seller
**Severity:** Major  **Priority:** P2  **Component:** `GET /orders?seller_id=`

**Steps**
1. Create seller 1, seller 2; give seller 1 two products so that seller 2's product has id 3.
2. Order that product.
3. `GET /orders?seller_id=2`

**Expected:** 1 order.
**Actual:** `[]` — no error, just a wrong answer. Works by coincidence only when product id equals seller id.
**Evidence:** TC-028 and Newman TC-028: `expected +0 to deeply equal 1`.
**Impact:** Sellers cannot see their own orders; hard to notice because there is no error.
