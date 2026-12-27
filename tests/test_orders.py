"""Order API tests (TC-016 .. TC-026)."""
import threading
from datetime import datetime

import pytest
from freezegun import freeze_time

from app import models
from tests.conftest import make_seller, make_product


def _stock(client, product_id):
    return client.get(f"/products/{product_id}").json()["stock"]


def test_tc016_place_order_returns_placed_status(client):
    s = make_seller(client)
    p = make_product(client, s["id"], stock=5)
    r = client.post("/orders", json={"product_id": p["id"], "quantity": 2})
    assert r.status_code == 200
    assert r.json()["status"] == "PLACED" and r.json()["quantity"] == 2


def test_tc017_order_decrements_stock(client):
    s = make_seller(client)
    p = make_product(client, s["id"], stock=5)
    client.post("/orders", json={"product_id": p["id"], "quantity": 2})
    assert _stock(client, p["id"]) == 3


def test_tc018_order_for_unknown_product_returns_404(client):
    r = client.post("/orders", json={"product_id": 9999, "quantity": 1})
    assert r.status_code == 404


def test_tc019_get_order_by_id(client):
    s = make_seller(client)
    p = make_product(client, s["id"])
    oid = client.post("/orders", json={"product_id": p["id"], "quantity": 1}).json()["id"]
    r = client.get(f"/orders/{oid}")
    assert r.status_code == 200 and r.json()["id"] == oid


def test_tc020_get_unknown_order_returns_404(client):
    assert client.get("/orders/9999").status_code == 404


def test_tc021_same_idempotency_key_sequential_returns_same_order(client):
    s = make_seller(client)
    p = make_product(client, s["id"], stock=5)
    body = {"product_id": p["id"], "quantity": 1, "idempotency_key": "abc-1"}
    a = client.post("/orders", json=body).json()
    b = client.post("/orders", json=body).json()
    assert a["id"] == b["id"]
    assert _stock(client, p["id"]) == 4  # charged once only


# --------------------------------------------------------------------------
# Expected-failure tests for seeded bugs (see SEEDED_BUGS.md / BUGS.md)
# --------------------------------------------------------------------------
@pytest.mark.bug
@pytest.mark.xfail(strict=True, reason="BUG-004: zero/negative quantity accepted")
@pytest.mark.parametrize("qty", [0, -3], ids=["zero", "negative"])
def test_tc022_quantity_must_be_positive(client, qty):
    s = make_seller(client)
    p = make_product(client, s["id"], stock=5)
    r = client.post("/orders", json={"product_id": p["id"], "quantity": qty})
    assert r.status_code in (400, 422)


@pytest.mark.bug
@pytest.mark.xfail(strict=True, reason="BUG-004: overselling beyond available stock allowed")
def test_tc023_cannot_order_more_than_stock(client):
    s = make_seller(client)
    p = make_product(client, s["id"], stock=2)
    r = client.post("/orders", json={"product_id": p["id"], "quantity": 5})
    assert r.status_code in (400, 409, 422)
    assert _stock(client, p["id"]) >= 0


@pytest.mark.bug
@pytest.mark.concurrency
@pytest.mark.xfail(strict=True, reason="BUG-005: stock race condition under concurrent orders")
def test_tc024_concurrent_orders_do_not_oversell(client):
    """10 buyers race for 3 units. At most 3 orders may succeed and stock
    must never go negative."""
    s = make_seller(client)
    p = make_product(client, s["id"], stock=3)
    results = []

    def buy():
        results.append(client.post("/orders", json={"product_id": p["id"], "quantity": 1}).status_code)

    threads = [threading.Thread(target=buy) for _ in range(10)]
    [t.start() for t in threads]
    [t.join() for t in threads]

    successes = results.count(200)
    assert successes <= 3
    assert _stock(client, p["id"]) >= 0


@pytest.mark.bug
@pytest.mark.xfail(strict=True, reason="BUG-006: /orders/today uses UTC cutoff against local-time rows")
def test_tc025_orders_today_excludes_yesterdays_orders_in_ist_early_morning(client):
    s = make_seller(client)
    p = make_product(client, s["id"])
    db = client.session_factory()
    # Order placed yesterday 10:00 server-local (IST), stored as a naive datetime.
    db.add(models.Order(product_id=p["id"], quantity=1, status="PLACED",
                        created_at=datetime(2026, 12, 25, 10, 0, 0)))
    db.commit()
    db.close()
    # Clock frozen at 02:00 IST on 26 Dec  ==  20:30 UTC on 25 Dec  (tz_offset=+5.5)
    with freeze_time("2026-12-25 20:30:00", tz_offset=5.5):
        r = client.get("/orders/today")
    assert r.status_code == 200
    assert r.json() == []  # yesterday's order must not be "today"


@pytest.mark.bug
@pytest.mark.xfail(strict=True, reason="BUG-007: idempotency key not safe under concurrency")
def test_tc026_concurrent_retries_with_same_key_create_one_order(client):
    s = make_seller(client)
    p = make_product(client, s["id"], stock=10)
    body = {"product_id": p["id"], "quantity": 1, "idempotency_key": "retry-1"}
    ids = []

    def send():
        ids.append(client.post("/orders", json=body).json()["id"])

    threads = [threading.Thread(target=send) for _ in range(5)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(set(ids)) == 1


@pytest.mark.bug
@pytest.mark.xfail(strict=True, reason="BUG-007: idempotency cache is in-memory, lost on restart")
def test_tc027_idempotency_survives_restart(client):
    from app.main import _seen_idempotency_keys
    s = make_seller(client)
    p = make_product(client, s["id"], stock=5)
    body = {"product_id": p["id"], "quantity": 1, "idempotency_key": "restart-1"}
    first = client.post("/orders", json=body).json()["id"]
    _seen_idempotency_keys.clear()  # simulates a process restart
    second = client.post("/orders", json=body).json()["id"]
    assert first == second


@pytest.mark.bug
@pytest.mark.xfail(strict=True, reason="BUG-008: wrong JOIN in /orders?seller_id=")
def test_tc028_filter_orders_by_seller_returns_that_sellers_orders(client):
    s1 = make_seller(client, name="First")
    s2 = make_seller(client, name="Second")
    p = make_product(client, s2["id"], name="BelongsToSeller2")  # product id 1, seller id 2
    client.post("/orders", json={"product_id": p["id"], "quantity": 1})
    r = client.get("/orders", params={"seller_id": s2["id"]})
    assert r.status_code == 200 and len(r.json()) == 1


def test_tc029_list_orders_without_filter_returns_all(client):
    s = make_seller(client)
    p = make_product(client, s["id"], stock=9)
    for _ in range(3):
        client.post("/orders", json={"product_id": p["id"], "quantity": 1})
    assert len(client.get("/orders").json()) == 3
