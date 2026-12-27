"""
Orders Service — a small FastAPI app built as a QA practice target.

This app is DELIBERATELY SEEDED with 8 bugs for a tester to find.
The full list with line references is in SEEDED_BUGS.md at the repo root.
Do not read that file until you've written your own test cases and run
your own exploratory pass — that's the point of the project.
"""
import time

from fastapi import FastAPI, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import List, Optional

from app.db import Base, engine, get_db
from app import models, schemas

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Orders Service", version="0.1.0")

# In-memory store of idempotency keys already seen.
# BUG #7 (seeded): this is a Python dict, not a DB-backed/unique constraint,
# so it resets on every restart and isn't safe under concurrent requests.
_seen_idempotency_keys = {}


@app.post("/sellers", response_model=schemas.SellerOut)
def create_seller(seller: schemas.SellerCreate, db: Session = Depends(get_db)):
    db_seller = models.Seller(name=seller.name, email=seller.email)
    db.add(db_seller)
    db.commit()
    db.refresh(db_seller)
    return db_seller


@app.get("/sellers/{seller_id}", response_model=schemas.SellerOut)
def get_seller(seller_id: int, db: Session = Depends(get_db)):
    seller = db.query(models.Seller).filter(models.Seller.id == seller_id).first()
    if not seller:
        raise HTTPException(status_code=404, detail="Seller not found")
    return seller


@app.post("/products", response_model=schemas.ProductOut)
def create_product(product: schemas.ProductCreate, db: Session = Depends(get_db)):
    # BUG #1 (seeded): no validation that price/stock are non-negative.
    # A negative price or negative stock is accepted silently.
    db_product = models.Product(
        name=product.name,
        price=product.price,
        stock=product.stock,
        initial_stock=product.stock,
        seller_id=product.seller_id,
    )
    db.add(db_product)
    db.commit()
    db.refresh(db_product)
    return db_product


@app.get("/products/search", response_model=List[schemas.ProductOut])
def search_products(name: str, db: Session = Depends(get_db)):
    # BUG #3 (seeded): raw string formatting into SQL — classic SQL
    # injection. A name like `' OR '1'='1` returns every product.
    query = text(f"SELECT * FROM products WHERE name = '{name}'")
    result = db.execute(query)
    rows = result.fetchall()
    return [
        schemas.ProductOut(
            id=r.id, name=r.name, price=r.price, stock=r.stock, seller_id=r.seller_id
        )
        for r in rows
    ]


@app.get("/products/{product_id}", response_model=schemas.ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.query(models.Product).filter(models.Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@app.get("/products", response_model=List[schemas.ProductOut])
def list_products(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    # BUG #2 (seeded): off-by-one in pagination.
    # Page 1 should return rows [0:page_size], but this returns [1:page_size+1],
    # so the first row is always skipped and the first item of the next page
    # leaks into the current page.
    offset = page * page_size - (page_size - 1)
    return (
        db.query(models.Product)
        .order_by(models.Product.id)
        .offset(offset)
        .limit(page_size)
        .all()
    )


@app.post("/orders", response_model=schemas.OrderOut)
def create_order(order: schemas.OrderCreate, db: Session = Depends(get_db)):
    product = db.query(models.Product).filter(models.Product.id == order.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    # BUG #7 (seeded, continued): idempotency check uses the in-memory dict
    # above instead of a DB-unique constraint — a retry with the same key
    # sent concurrently can still create two orders (see test_concurrency.py).
    if order.idempotency_key and order.idempotency_key in _seen_idempotency_keys:
        existing_id = _seen_idempotency_keys[order.idempotency_key]
        existing = db.query(models.Order).filter(models.Order.id == existing_id).first()
        if existing:
            return existing

    # BUG #4 (seeded): missing order validation. quantity is not checked to be
    # > 0 (zero/negative accepted; negative quantity INCREASES stock), and
    # quantity is not checked against available stock (overselling allowed).
    #
    # BUG #5 (seeded — race condition): stock is read, then written, in two
    # separate steps with no row lock and no atomic update. Two concurrent
    # requests can both read the same stock value and both succeed, driving
    # stock negative. See tests/test_concurrency.py, which reproduces this.
    current_stock = product.stock
    # Simulates real-world processing latency (e.g. a fraud/payment check)
    # that sits between "read stock" and "write stock". It widens the race
    # window so the bug reproduces reliably in tests.
    time.sleep(0.05)
    new_stock = current_stock - order.quantity
    product.stock = new_stock

    db_order = models.Order(
        product_id=order.product_id,
        quantity=order.quantity,
        status="PLACED",
        idempotency_key=order.idempotency_key,
    )
    db.add(db_order)
    db.commit()
    db.refresh(db_order)

    if order.idempotency_key:
        _seen_idempotency_keys[order.idempotency_key] = db_order.id

    return db_order


@app.get("/orders/today", response_model=List[schemas.OrderOut])
def orders_today(db: Session = Depends(get_db)):
    """Return orders placed 'today'.

    BUG #6 (seeded — timezone bug): orders are stored with
    datetime.now() (naive, server-local time), but this endpoint compares
    against datetime.utcnow(). On a server running in IST (UTC+5:30),
    between 00:00 and 05:30 IST the UTC date is still "yesterday", so the
    start-of-day cutoff is a day too early and yesterday's orders are
    wrongly returned as "today". The test freezes the clock so it does not
    depend on when it runs (tests/test_orders.py).
    """
    from datetime import datetime

    start_of_day_utc = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    return (
        db.query(models.Order)
        .filter(models.Order.created_at >= start_of_day_utc)
        .all()
    )


@app.get("/orders/{order_id}", response_model=schemas.OrderOut)
def get_order(order_id: int, db: Session = Depends(get_db)):
    order = db.query(models.Order).filter(models.Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@app.get("/orders", response_model=List[schemas.OrderOut])
def list_orders(seller_id: Optional[int] = None, db: Session = Depends(get_db)):
    # BUG #8 (seeded): wrong JOIN condition. This joins Order.product_id to
    # Product.seller_id instead of Product.id, so filtering by seller_id
    # silently returns the wrong rows (often empty) instead of erroring.
    if seller_id is not None:
        rows = (
            db.query(models.Order)
            .join(models.Product, models.Order.product_id == models.Product.seller_id)
            .filter(models.Product.seller_id == seller_id)
            .all()
        )
        return rows
    return db.query(models.Order).all()


@app.get("/health")
def health():
    return {"status": "ok"}
