"""Product API tests (TC-005 .. TC-014)."""
import pytest
from jsonschema import validate

from tests.conftest import make_seller, make_product

PRODUCT_SCHEMA = {
    "type": "object",
    "required": ["id", "name", "price", "stock", "seller_id"],
    "properties": {
        "id": {"type": "integer"},
        "name": {"type": "string"},
        "price": {"type": "number"},
        "stock": {"type": "integer"},
        "seller_id": {"type": "integer"},
    },
}


def test_tc005_create_product_matches_schema(client):
    s = make_seller(client)
    p = make_product(client, s["id"])
    validate(instance=p, schema=PRODUCT_SCHEMA)


def test_tc006_get_unknown_product_returns_404(client):
    assert client.get("/products/9999").status_code == 404


def test_tc007_create_product_wrong_type_returns_422(client):
    s = make_seller(client)
    r = client.post(
        "/products",
        json={"name": "X", "price": "free", "stock": 1, "seller_id": s["id"]},
    )
    assert r.status_code == 422


def test_tc008_search_exact_name_finds_product(client):
    s = make_seller(client)
    make_product(client, s["id"], name="Laptop")
    make_product(client, s["id"], name="Phone")
    r = client.get("/products/search", params={"name": "Laptop"})
    assert r.status_code == 200
    assert [p["name"] for p in r.json()] == ["Laptop"]


def test_tc009_search_no_match_returns_empty_list(client):
    s = make_seller(client)
    make_product(client, s["id"], name="Laptop")
    r = client.get("/products/search", params={"name": "Nothing"})
    assert r.status_code == 200 and r.json() == []


def test_tc010_page_size_over_limit_rejected(client):
    assert client.get("/products", params={"page_size": 101}).status_code == 422


def test_tc011_page_zero_rejected(client):
    assert client.get("/products", params={"page": 0}).status_code == 422


# --------------------------------------------------------------------------
# Tests below assert the CORRECT behaviour and are expected to FAIL today
# because of seeded bugs. xfail(strict=True) keeps the suite green while
# documenting the defect, and fails loudly (XPASS) once the bug is fixed.
# --------------------------------------------------------------------------
@pytest.mark.bug
@pytest.mark.xfail(strict=True, reason="BUG-001: negative price/stock accepted")
@pytest.mark.parametrize(
    "price,stock", [(-1.0, 5), (10.0, -5), (-0.01, 0)], ids=["neg-price", "neg-stock", "boundary-neg-price"]
)
def test_tc012_negative_price_or_stock_rejected(client, price, stock):
    s = make_seller(client)
    r = client.post(
        "/products",
        json={"name": "Bad", "price": price, "stock": stock, "seller_id": s["id"]},
    )
    assert r.status_code in (400, 422)


@pytest.mark.bug
@pytest.mark.xfail(strict=True, reason="BUG-002: pagination off-by-one skips first row")
def test_tc013_first_page_starts_at_first_product(client):
    s = make_seller(client)
    for i in range(15):
        make_product(client, s["id"], name=f"P{i}")
    r = client.get("/products", params={"page": 1, "page_size": 10})
    ids = [p["id"] for p in r.json()]
    assert ids == list(range(1, 11))


@pytest.mark.bug
@pytest.mark.xfail(strict=True, reason="BUG-002: pagination off-by-one leaks items across pages")
def test_tc014_pages_do_not_overlap_and_cover_everything(client):
    s = make_seller(client)
    for i in range(15):
        make_product(client, s["id"], name=f"P{i}")
    p1 = [p["id"] for p in client.get("/products", params={"page": 1, "page_size": 10}).json()]
    p2 = [p["id"] for p in client.get("/products", params={"page": 2, "page_size": 10}).json()]
    assert not set(p1) & set(p2)
    assert sorted(p1 + p2) == list(range(1, 16))


@pytest.mark.bug
@pytest.mark.security
@pytest.mark.xfail(strict=True, reason="BUG-003: SQL injection in /products/search")
def test_tc015_search_is_not_sql_injectable(client):
    s = make_seller(client)
    make_product(client, s["id"], name="Laptop")
    make_product(client, s["id"], name="Phone")
    r = client.get("/products/search", params={"name": "' OR '1'='1"})
    # Correct behaviour: treated as a literal name, so nothing matches.
    assert r.status_code == 200 and r.json() == []
