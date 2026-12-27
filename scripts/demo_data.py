"""Create a demo DB by driving the real API, so the SQL checks have
realistic bad data to find. Uses the buggy app exactly as a user would."""
import os
import threading
import sys

db = sys.argv[1] if len(sys.argv) > 1 else "demo.db"
if os.path.exists(db):
    os.remove(db)

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient
from app.db import Base, get_db
from app.main import app

engine = create_engine(f"sqlite:///{db}", connect_args={"check_same_thread": False})
Session = sessionmaker(bind=engine)
Base.metadata.create_all(engine)


def _db():
    s = Session()
    try:
        yield s
    finally:
        s.close()


app.dependency_overrides[get_db] = _db
c = TestClient(app)

seller = c.post("/sellers", json={"name": "Demo", "email": "demo@example.com"}).json()
p1 = c.post("/products", json={"name": "Scarce", "price": 10, "stock": 3, "seller_id": seller["id"]}).json()
c.post("/products", json={"name": "Negative price", "price": -5, "stock": 1, "seller_id": seller["id"]})
p3 = c.post("/products", json={"name": "Normal", "price": 4, "stock": 9, "seller_id": seller["id"]}).json()

c.post("/orders", json={"product_id": p3["id"], "quantity": 0})
c.post("/orders", json={"product_id": p3["id"], "quantity": -2})

ts = [threading.Thread(target=lambda: c.post("/orders", json={"product_id": p1["id"], "quantity": 1})) for _ in range(10)]
[t.start() for t in ts]; [t.join() for t in ts]

body = {"product_id": p3["id"], "quantity": 1, "idempotency_key": "dup-1"}
ts = [threading.Thread(target=lambda: c.post("/orders", json=body)) for _ in range(4)]
[t.start() for t in ts]; [t.join() for t in ts]
print(f"demo database written to {db}")
