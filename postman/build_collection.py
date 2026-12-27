"""Generates orders-service.postman_collection.json (Postman Collection v2.1).

Keeping the collection generated from code means every test case lives in one
reviewable place. Import the resulting JSON file into Postman, or run it with
Newman:   newman run postman/orders-service.postman_collection.json
"""
import json
from pathlib import Path

BASE = "{{baseUrl}}"


def req(tc, name, method, path, body=None, tests=(), saves=()):
    """One Postman request item. `tests` are JS lines; `saves` = (var, jsExpr)."""
    js = list(tests)
    for var, expr in saves:
        js.append(f'pm.collectionVariables.set("{var}", {expr});')
    url_path = path.lstrip("/")
    item = {
        "name": f"{tc} {name}",
        "event": [{"listen": "test", "script": {"type": "text/javascript", "exec": js}}],
        "request": {
            "method": method,
            "header": [{"key": "Content-Type", "value": "application/json"}],
            "url": {"raw": f"{BASE}/{url_path}", "host": [BASE], "path": url_path.split("?")[0].split("/")},
        },
    }
    if "?" in url_path:
        q = url_path.split("?", 1)[1]
        item["request"]["url"]["query"] = [
            {"key": kv.split("=", 1)[0], "value": kv.split("=", 1)[1]} for kv in q.split("&")
        ]
    if body is not None:
        item["request"]["body"] = {"mode": "raw", "raw": json.dumps(body)}
    return item


def status(code, label=None):
    return f'pm.test("{label or f"status is {code}"}", () => pm.response.to.have.status({code}));'


baseline = [
    req("TC-001", "health returns ok", "GET", "/health", tests=[status(200),
        'pm.test("body status ok", () => pm.expect(pm.response.json().status).to.eql("ok"));']),
    req("TC-002", "create seller", "POST", "/sellers",
        {"name": "Postman Seller", "email": "pm-{{$timestamp}}@example.com"},
        tests=[status(200), 'pm.test("has id", () => pm.expect(pm.response.json().id).to.be.a("number"));'],
        saves=[("sellerId", "pm.response.json().id")]),
    req("TC-003", "get unknown seller -> 404", "GET", "/sellers/999999", tests=[status(404)]),
    req("TC-004", "create seller missing email -> 422", "POST", "/sellers", {"name": "NoEmail"}, tests=[status(422)]),
    req("TC-005", "create product", "POST", "/products",
        {"name": "Postman Widget", "price": 10.5, "stock": 5, "seller_id": "{{sellerId}}"},
        tests=[status(200),
               'pm.test("schema", () => { const j = pm.response.json(); pm.expect(j).to.have.keys("id","name","price","stock","seller_id"); });'],
        saves=[("productId", "pm.response.json().id")]),
    req("TC-006", "get unknown product -> 404", "GET", "/products/999999", tests=[status(404)]),
    req("TC-007", "price of wrong type -> 422", "POST", "/products",
        {"name": "X", "price": "free", "stock": 1, "seller_id": "{{sellerId}}"}, tests=[status(422)]),
    req("TC-008", "search by exact name finds product", "GET", "/products/search?name=Postman Widget",
        tests=[status(200), 'pm.test("one match", () => pm.expect(pm.response.json().length).to.eql(1));']),
    req("TC-009", "search with no match -> empty list", "GET", "/products/search?name=NoSuchThing",
        tests=[status(200), 'pm.test("empty", () => pm.expect(pm.response.json()).to.eql([]));']),
    req("TC-010", "page_size over limit -> 422", "GET", "/products?page_size=101", tests=[status(422)]),
    req("TC-011", "page 0 -> 422", "GET", "/products?page=0", tests=[status(422)]),
    req("TC-016", "place order", "POST", "/orders", {"product_id": "{{productId}}", "quantity": 2},
        tests=[status(200), 'pm.test("PLACED", () => pm.expect(pm.response.json().status).to.eql("PLACED"));'],
        saves=[("orderId", "pm.response.json().id")]),
    req("TC-017", "order decrements stock", "GET", "/products/{{productId}}",
        tests=[status(200), 'pm.test("stock 5 -> 3", () => pm.expect(pm.response.json().stock).to.eql(3));']),
    req("TC-018", "order for unknown product -> 404", "POST", "/orders", {"product_id": 999999, "quantity": 1}, tests=[status(404)]),
    req("TC-019", "get order by id", "GET", "/orders/{{orderId}}", tests=[status(200)]),
    req("TC-020", "get unknown order -> 404", "GET", "/orders/999999", tests=[status(404)]),
]

# Setup needed so product id != seller id for the JOIN defect (BUG-008)
defects = [
    req("TC-012a", "[BUG-001] negative price must be rejected", "POST", "/products",
        {"name": "Bad", "price": -1, "stock": 5, "seller_id": "{{sellerId}}"},
        tests=['pm.test("negative price rejected (400/422)", () => pm.expect(pm.response.code).to.be.oneOf([400, 422]));']),
    req("TC-012b", "[BUG-001] negative stock must be rejected", "POST", "/products",
        {"name": "Bad", "price": 5, "stock": -5, "seller_id": "{{sellerId}}"},
        tests=['pm.test("negative stock rejected (400/422)", () => pm.expect(pm.response.code).to.be.oneOf([400, 422]));']),
    req("TC-013", "[BUG-002] page 1 starts at first product", "GET", "/products?page=1&page_size=1",
        tests=['pm.test("first row of page 1 is the first product", () => { const j = pm.response.json(); pm.expect(j.length).to.eql(1); pm.expect(j[0].id).to.eql(Number(pm.collectionVariables.get("productId"))); });']),
    req("TC-015", "[BUG-003] SQL injection in search", "GET", "/products/search?name=' OR '1'='1",
        tests=['pm.test("injection string matches nothing", () => pm.expect(pm.response.json()).to.eql([]));']),
    req("TC-022a", "[BUG-004] quantity 0 must be rejected", "POST", "/orders", {"product_id": "{{productId}}", "quantity": 0},
        tests=['pm.test("qty 0 rejected", () => pm.expect(pm.response.code).to.be.oneOf([400, 422]));']),
    req("TC-022b", "[BUG-004] negative quantity must be rejected", "POST", "/orders", {"product_id": "{{productId}}", "quantity": -3},
        tests=['pm.test("negative qty rejected", () => pm.expect(pm.response.code).to.be.oneOf([400, 422]));']),
    req("TC-023", "[BUG-004] cannot order more than stock", "POST", "/orders", {"product_id": "{{productId}}", "quantity": 999},
        tests=['pm.test("oversell rejected", () => pm.expect(pm.response.code).to.be.oneOf([400, 409, 422]));']),
    # --- setup for BUG-008 (not counted as a test case) ---
    req("setup", "second product for seller 1 (shifts product ids)", "POST", "/products",
        {"name": "Filler", "price": 1, "stock": 50, "seller_id": "{{sellerId}}"}, tests=[status(200)]),
    req("setup", "second seller", "POST", "/sellers", {"name": "Seller Two", "email": "pm2-{{$timestamp}}@example.com"},
        tests=[status(200)], saves=[("seller2Id", "pm.response.json().id")]),
    req("setup", "product owned by seller 2", "POST", "/products",
        {"name": "Seller2 Item", "price": 3, "stock": 50, "seller_id": "{{seller2Id}}"}, tests=[status(200)],
        saves=[("product2Id", "pm.response.json().id")]),
    req("setup", "order on seller 2's product", "POST", "/orders", {"product_id": "{{product2Id}}", "quantity": 1}, tests=[status(200)]),
    req("TC-028", "[BUG-008] filter orders by seller returns that seller's orders", "GET", "/orders?seller_id={{seller2Id}}",
        tests=['pm.test("exactly 1 order for seller 2", () => pm.expect(pm.response.json().length).to.eql(1));']),
]

collection = {
    "info": {
        "name": "Orders Service",
        "description": "Baseline folder should PASS. 'Seeded defects' folder asserts CORRECT behaviour and is expected to FAIL until the bugs are fixed. Run against a fresh DB.",
        "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
    },
    "variable": [{"key": "baseUrl", "value": "http://127.0.0.1:8000"}],
    "item": [
        {"name": "Baseline (expected to pass)", "item": baseline},
        {"name": "Seeded defects (expected to fail)", "item": defects},
    ],
}
out = Path(__file__).with_name("orders-service.postman_collection.json")
out.write_text(json.dumps(collection, indent=2))
print(f"wrote {out.name}: {len(baseline)} baseline + {len(defects)} defect requests")
