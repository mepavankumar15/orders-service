# Answer key — seeded defects

This service was written by me with 8 deliberate defects as a target for test practice
(the application and the tests were produced with AI assistance; the exercise is the QA work
around it — test design, execution, evidence, defect reports). Locations are in `app/main.py`.

| ID | Where | Root cause | One-line fix |
|---|---|---|---|
| BUG-001 | `create_product` | No range validation | `Field(ge=0)` on price and stock |
| BUG-002 | `list_products` | `offset = page*size - (size-1)` | `offset = (page-1) * page_size` |
| BUG-003 | `search_products` | f-string SQL | Bound parameter `:name` |
| BUG-004 | `create_order` | No quantity checks | `Field(gt=0)` and reject if quantity > stock |
| BUG-005 | `create_order` | Read-modify-write on stock | Atomic conditional `UPDATE` |
| BUG-006 | `orders_today` | `now()` stored, `utcnow()` compared | Store UTC; compare UTC |
| BUG-007 | `_seen_idempotency_keys` | In-process dict | Unique index on `idempotency_key` |
| BUG-008 | `list_orders` | Joins `product_id` to `seller_id` | Join on `Product.id` |

Note: `create_order` includes a 50 ms sleep that models payment/fraud-check latency; it widens the race
window so BUG-005 and BUG-007 reproduce reliably in tests.
