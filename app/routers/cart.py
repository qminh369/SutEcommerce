import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Path, status

from ..db import fetch_all, fetch_one, get_db
from ..schemas import Cart, CartItem, CartItemCreate, CartItemUpdate, Message
from ..security import get_current_user

router = APIRouter(
    prefix="/cart",
    tags=["Cart"],
    responses={401: {"model": Message, "description": "Not authenticated."}},
)


def _cart_item(db: sqlite3.Connection, user_id: int, product_id: int) -> dict | None:
    return fetch_one(
        db,
        """SELECT ci.product_id, p.name, p.price AS unit_price, ci.quantity,
                  p.price * ci.quantity AS subtotal
           FROM cart_items ci JOIN products p ON p.id = ci.product_id
           WHERE ci.user_id = ? AND ci.product_id = ?""",
        (user_id, product_id),
    )


@router.post(
    "/items",
    response_model=CartItem,
    status_code=status.HTTP_201_CREATED,
    summary="Add a product to the cart",
    description=(
        "Adds `quantity` units of a product to the current user's cart. If the "
        "product is already in the cart, the quantities are added together.\n\n"
        "- `quantity` must be >= 1 (0 or negative -> **422**).\n"
        "- The resulting cart quantity must not exceed the product's stock -> otherwise **409 Conflict**.\n"
        "- Unknown `product_id` -> **404**.\n"
        "- On success -> **201 Created** with the cart line."
    ),
    responses={
        404: {"model": Message, "description": "Product not found."},
        409: {"model": Message, "description": "Not enough stock."},
    },
)
def add_item(
    body: CartItemCreate,
    user: dict = Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
):
    product = fetch_one(db, "SELECT id, stock FROM products WHERE id = ?", (body.product_id,))
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    # SEEDED DEFECT D02: quantity >= 1 is NOT enforced (0 / negative accepted).
    # SEEDED DEFECT D09: quantity is NOT compared against product stock.
    db.execute(
        """INSERT INTO cart_items (user_id, product_id, quantity) VALUES (?, ?, ?)
           ON CONFLICT(user_id, product_id) DO UPDATE SET quantity = quantity + excluded.quantity""",
        (user["id"], body.product_id, body.quantity),
    )
    db.commit()
    return _cart_item(db, user["id"], body.product_id)


@router.put(
    "/items/{product_id}",
    response_model=CartItem,
    summary="Change the quantity of a cart line",
    description=(
        "Sets the quantity of a product already in the cart.\n\n"
        "- `quantity` must be >= 1 (otherwise **422**).\n"
        "- `quantity` must not exceed the product's stock -> otherwise **409 Conflict**.\n"
        "- Product not in the cart -> **404**.\n"
        "- On success -> **200** with the updated cart line."
    ),
    responses={
        404: {"model": Message, "description": "Product not in cart."},
        409: {"model": Message, "description": "Not enough stock."},
    },
)
def update_item(
    body: CartItemUpdate,
    product_id: int = Path(..., description="Product id of the cart line."),
    user: dict = Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
):
    item = _cart_item(db, user["id"], product_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Product not in cart")
    product = fetch_one(db, "SELECT stock FROM products WHERE id = ?", (product_id,))
    if body.quantity > product["stock"]:
        raise HTTPException(status_code=409, detail="Not enough stock")
    db.execute(
        "UPDATE cart_items SET quantity = ? WHERE user_id = ? AND product_id = ?",
        (body.quantity, user["id"], product_id),
    )
    db.commit()
    return _cart_item(db, user["id"], product_id)


@router.get(
    "",
    response_model=Cart,
    summary="Get the current user's cart",
    description=(
        "Returns all cart lines of the current user and the cart `total`.\n\n"
        "- `total` = Σ (unit_price × quantity) over all lines (0 for an empty cart)."
    ),
)
def get_cart(user: dict = Depends(get_current_user), db: sqlite3.Connection = Depends(get_db)):
    items = fetch_all(
        db,
        """SELECT ci.product_id, p.name, p.price AS unit_price, ci.quantity,
                  p.price * ci.quantity AS subtotal
           FROM cart_items ci JOIN products p ON p.id = ci.product_id
           WHERE ci.user_id = ? ORDER BY ci.id""",
        (user["id"],),
    )
    # SEEDED DEFECT D03: total sums unit prices only, forgetting quantity.
    total = sum(item["unit_price"] for item in items)
    return {"items": items, "total": total}


@router.delete(
    "/items/{product_id}",
    response_model=Message,
    summary="Remove a product from the cart",
    description=(
        "Removes the cart line for `product_id`.\n\n"
        "- Product not in the cart -> **404**.\n"
        "- On success -> **200**."
    ),
    responses={404: {"model": Message, "description": "Product not in cart."}},
)
def delete_item(
    product_id: int = Path(..., description="Product id of the cart line."),
    user: dict = Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
):
    cur = db.execute(
        "DELETE FROM cart_items WHERE user_id = ? AND product_id = ?", (user["id"], product_id)
    )
    db.commit()
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Product not in cart")
    return {"detail": "Item removed"}
