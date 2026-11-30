import sqlite3

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse

from ..db import fetch_all, fetch_one, get_db
from ..schemas import Message, Product, ProductCreate
from ..security import get_current_user

router = APIRouter(prefix="/products", tags=["Products"])


@router.get(
    "",
    response_model=list[Product],
    summary="List products",
    description=(
        "Returns products ordered by id.\n\n"
        "- `limit` must be within 1..100 (outside -> **422**).\n"
        "- `offset` must be >= 0."
    ),
)
def list_products(
    limit: int = Query(20, ge=1, le=100, description="Page size, 1..100."),
    offset: int = Query(0, ge=0, description="Number of products to skip, >= 0."),
    db: sqlite3.Connection = Depends(get_db),
):
    return fetch_all(db, "SELECT * FROM products ORDER BY id LIMIT ? OFFSET ?", (limit, offset))


# NOTE: declared before "/{product_id}" so that "search" is not parsed as an id.
@router.get(
    "/search",
    response_model=list[Product],
    summary="Search products by name",
    description=(
        "Case-insensitive substring search on the product name (SQL LIKE '%q%').\n\n"
        "- Returns only products whose name contains `q`.\n"
        "- The search MUST be safe against SQL injection: `q` is treated purely "
        "as literal text, never as SQL."
    ),
)
def search_products(
    q: str = Query(..., max_length=100, description="Text to look for in product names."),
    db: sqlite3.Connection = Depends(get_db),
):
    # SEEDED DEFECT D06: SQL built by string interpolation -> SQL injection.
    rows = db.execute(f"SELECT * FROM products WHERE name LIKE '%{q}%' ORDER BY id").fetchall()
    return [dict(r) for r in rows]


@router.get(
    "/{product_id}",
    response_model=Product,
    summary="Get a product by id",
    description=(
        "- Existing product -> **200** with the product (`price` is a JSON number).\n"
        "- Unknown id -> **404 Not Found**."
    ),
    responses={404: {"model": Message, "description": "Product not found."}},
)
def get_product(product_id: int, db: sqlite3.Connection = Depends(get_db)):
    product = fetch_one(db, "SELECT * FROM products WHERE id = ?", (product_id,))
    if product is None:
        # SEEDED DEFECT D08: should be 404, returns 200 with body null.
        return JSONResponse(status_code=200, content=None)
    # SEEDED DEFECT D12: price serialised as a string instead of a number.
    # Returning a JSONResponse directly bypasses response_model validation.
    product["price"] = f"{product['price']:g}"
    return JSONResponse(status_code=200, content=product)


@router.post(
    "",
    response_model=Product,
    status_code=status.HTTP_201_CREATED,
    summary="Create a product (admin only)",
    description=(
        "Creates a product. **Only users with role 'admin' may call this.**\n\n"
        "- No/invalid token -> **401**; authenticated but not admin -> **403 Forbidden**.\n"
        "- `price` must be > 0 (otherwise **422**).\n"
        "- `stock` must be >= 0 (otherwise **422**).\n"
        "- On success -> **201 Created** with the product."
    ),
    responses={
        401: {"model": Message, "description": "Not authenticated."},
        403: {"model": Message, "description": "Not an admin."},
    },
)
def create_product(
    body: ProductCreate,
    # SEEDED DEFECT D07: uses get_current_user instead of require_admin,
    #   so any logged-in customer can create products.
    user: dict = Depends(get_current_user),
    db: sqlite3.Connection = Depends(get_db),
):
    # SEEDED DEFECT D10: price > 0 is NOT enforced.
    cur = db.execute(
        "INSERT INTO products (name, price, stock, description) VALUES (?, ?, ?, ?)",
        (body.name, body.price, body.stock, body.description),
    )
    db.commit()
    return fetch_one(db, "SELECT * FROM products WHERE id = ?", (cur.lastrowid,))
