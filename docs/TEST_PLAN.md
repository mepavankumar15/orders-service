# Test Plan — Orders Service v0.1.0

## 1. Objective
Verify that the Orders Service correctly manages sellers, products and orders, and find defects in
validation, data integrity, concurrency and security before release.

## 2. Scope
**In scope:** REST endpoints (`/sellers`, `/products`, `/products/search`, `/orders`, `/orders/today`,
`/health`), request validation, stock and idempotency behaviour, SQL data integrity.
**Out of scope:** authentication (the service has none), UI, deployment, load beyond 10 concurrent requests.

## 3. Test approach
| Level | Technique | Tool |
|---|---|---|
| API functional | Equivalence partitioning, boundary value analysis, negative testing | Postman / Newman |
| Automation / regression | Same cases as code, schema validation | pytest, requests/TestClient, jsonschema |
| Concurrency | Threaded requests against shared state | pytest + threading |
| Time-dependent | Frozen clock to remove flakiness | freezegun |
| Data integrity | Reconciliation and orphan queries | SQL (`sql/integrity_checks.sql`) |
| Security | Injection probe on search input | pytest, Postman |

**Known-defect handling:** tests that assert correct behaviour for a defect are marked
`xfail(strict=True)` with the bug ID. The suite stays green, and an unexpected pass fails the build,
which forces the marker to be removed when the bug is fixed.

## 4. Test environment
Python 3.13, FastAPI, SQLite, run locally on a fresh database per test (pytest) or per Newman run.

## 5. Entry / exit criteria
- **Entry:** service starts, `/health` returns ok.
- **Exit:** all P1 test cases executed; every failure either fixed or logged as a defect with severity, priority and steps.

## 6. Test cases and results
30 test cases, listed in [`test_cases.csv`](test_cases.csv).

| Measure | Count |
|---|---|
| Designed | 30 |
| Automated in pytest | 29 |
| Executed in Postman/Newman | 22 |
| Passed | 18 |
| Failed (defects) | 12 |
| Distinct defects | 8 |

## 7. Defect management
Each defect has ID, title, steps, expected vs actual, severity, priority and evidence — see [`../BUGS.md`](../BUGS.md).
Severity: Critical (data loss, security, wrong money/stock), Major (wrong results), Minor (limited impact).

## 8. Risks
- Concurrency cases depend on timing, so a small delay is built into the order path to make them repeatable.
- SQLite hides some behaviour a networked database would show (row locking), so results on PostgreSQL may differ.

## 9. Evidence
`docs/evidence/pytest_run.txt`, `newman_run.txt`, `sql_checks_run.txt` — captured from real runs.
