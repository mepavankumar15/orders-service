import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app, _seen_idempotency_keys
from app.db import Base, get_db


@pytest.fixture()
def client(tmp_path):
    """Fresh SQLite database (and fresh idempotency cache) for every test."""
    db_file = tmp_path / "test.db"
    engine = create_engine(
        f"sqlite:///{db_file}", connect_args={"check_same_thread": False}
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    _seen_idempotency_keys.clear()
    c = TestClient(app)
    c.session_factory = TestingSession  # lets tests insert rows directly
    yield c
    app.dependency_overrides.clear()


# ---- small helpers used across test files --------------------------------
def make_seller(client, name="Acme Traders", email=None):
    email = email or f"{name.lower().replace(' ', '')}@example.com"
    r = client.post("/sellers", json={"name": name, "email": email})
    assert r.status_code == 200, r.text
    return r.json()


def make_product(client, seller_id, name="Widget", price=10.0, stock=5):
    r = client.post(
        "/products",
        json={"name": name, "price": price, "stock": stock, "seller_id": seller_id},
    )
    assert r.status_code == 200, r.text
    return r.json()
