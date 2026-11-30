from contextlib import asynccontextmanager

from fastapi import FastAPI

from .db import ensure_database
from .routers import admin, auth, cart, coupons, orders, products

DESCRIPTION = """
A small online-shop REST API (users, products, cart, coupons, orders, statistics).

**Authentication:** call `POST /auth/login` to get a token, then send
`Authorization: Bearer <token>` on protected endpoints. Missing/invalid token -> 401;
endpoints reserved for admins return 403 to non-admin users.

**Sample accounts:** `admin/admin123` (admin), `alice/alice123`, `bob/bob123` (customers).

All business rules are documented in each endpoint's description and in the
field descriptions of the request/response schemas.
"""

TAGS = [
    {"name": "Auth", "description": "Registration and login."},
    {"name": "Products", "description": "Product catalogue."},
    {"name": "Cart", "description": "Shopping cart of the logged-in user."},
    {"name": "Coupons", "description": "Discount coupons (percent 0..100)."},
    {"name": "Orders", "description": "Checkout and order lookup."},
    {"name": "Admin", "description": "Administrative statistics."},
]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_database()
    yield


app = FastAPI(
    title="Online Shop API (SUT)",
    version="1.0.0",
    description=DESCRIPTION,
    openapi_tags=TAGS,
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(products.router)
app.include_router(cart.router)
app.include_router(coupons.router)
app.include_router(orders.router)
app.include_router(admin.router)
