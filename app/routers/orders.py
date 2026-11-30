import sqlite3
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Path, status

from ..db import fetch_all, fetch_one, get_db
from ..schemas import Message, Order, OrderCreate
from ..security import get_current_user

router = APIRouter(
    prefix="/orders",
    tags=["Orders"],
    responses={401: {"model": Message, "description": "Not authenticated."}},
)


def _load_order(db: sqlite3.Connection, order_id: int) -> dict | None:
    order = fetch_one(db, "SELECT * FROM orders WHERE id = ?", (order_id,))
    if order is None:
        return None
    order["items"] = fetch_all(
        db,
        "SELECT product_id, quantity, unit_price FROM order_items WHERE order_id = ? ORDER BY id",
        (order_id,),
    )
    order["subtotal"] = round(order["total"] + order["discount"], 2)
    return order


@router.post(
    "",
    response_model=Order,
    status_code=status.HTTP_201_CREATED,
    summary="Checkout: create an order from the cart",
    description=(
        "Creates an order from all lines currently in the user's cart.\n\n"
        "- Empty cart -> **400 Bad Request**.\n"
        "- Optional `coupon_code`: must exist and be active (otherwise **404**). "
        "discount = subtotal × percent / 100, and the discount can never exceed "
        "the subtotal, so **`total` is always >= 0**.\n"
        "- After a successful checkout the **cart is emptied**, so checking out "
        "again immediately returns 400.\n"
        "- On success -> **201 Created** with the order."
    ),
    responses={
        400: {"model": Message, "description": "Cart is empty."},
        404: {"model": Message, "description": "Coupon not found or inactive."},
    },
)
def create_order(
    body: OrderCreate | None = None,
    user: dict = Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
):
    items = fetch_all(
        db,
        """SELECT ci.product_id, ci.quantity, p.price AS unit_price
           FROM cart_items ci JOIN products p ON p.id = ci.product_id
           WHERE ci.user_id = ? ORDER BY ci.id""",
        (user["id"],),
    )
    if not items:
        raise HTTPException(status_code=400, detail="Cart is empty")

    subtotal = sum(i["unit_price"] * i["quantity"] for i in items)

    coupon_code = body.coupon_code if body else None
    percent = 0.0
    if coupon_code:
        coupon = fetch_one(
            db, "SELECT percent FROM coupons WHERE code = ? AND active = 1", (coupon_code,)
        )
        if coupon is None:
            raise HTTPException(status_code=404, detail="Coupon not found or inactive")
        percent = coupon["percent"]

    # SEEDED DEFECT D04: percent is applied as-is, not capped to 0..100,
    #   so a 200% coupon yields a negative total.
    discount = round(subtotal * percent / 100, 2)
    total = round(subtotal - discount, 2)

    cur = db.execute(
        "INSERT INTO orders (user_id, total, discount, coupon_code, status, created_at) "
        "VALUES (?, ?, ?, ?, 'created', ?)",
        (
            user["id"],
            total,
            discount,
            coupon_code,
            datetime.now(timezone.utc).isoformat(timespec="seconds"),
        ),
    )
    order_id = cur.lastrowid
    db.executemany(
        "INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
        [(order_id, i["product_id"], i["quantity"], i["unit_price"]) for i in items],
    )
    # SEEDED DEFECT D13: cart_items are NOT deleted after checkout.
    db.commit()
    return _load_order(db, order_id)


@router.get(
    "/{order_id}",
    response_model=Order,
    summary="Get one of your orders",
    description=(
        "- Unknown order id -> **404**.\n"
        "- Order belongs to another user -> **403 Forbidden**.\n"
        "- Own order -> **200** with the order."
    ),
    responses={
        403: {"model": Message, "description": "Order belongs to another user."},
        404: {"model": Message, "description": "Order not found."},
    },
)
def get_order(
    order_id: int = Path(..., description="Order id."),
    user: dict = Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
):
    order = _load_order(db, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Not your order")
    return order
