import sqlite3

from fastapi import APIRouter, Depends

from ..db import fetch_one, get_db
from ..schemas import Message, Statistics
from ..security import require_admin

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get(
    "/statistics",
    response_model=Statistics,
    summary="Sales statistics (admin only)",
    description=(
        "Returns `{total_orders, total_revenue, average_order_value}`.\n\n"
        "- Only role 'admin' (no/invalid token -> **401**, non-admin -> **403**).\n"
        "- When there are no orders yet, all three values are **0** and the call "
        "still succeeds with **200** (it must never error)."
    ),
    responses={
        401: {"model": Message, "description": "Not authenticated."},
        403: {"model": Message, "description": "Not an admin."},
    },
)
def statistics(admin: dict = Depends(require_admin), db: sqlite3.Connection = Depends(get_db)):
    row = fetch_one(db, "SELECT COUNT(*) AS n, COALESCE(SUM(total), 0) AS revenue FROM orders")
    total_orders = row["n"]
    total_revenue = float(row["revenue"])
    # SEEDED DEFECT D11: no guard for total_orders == 0 -> ZeroDivisionError -> 500.
    average = total_revenue / total_orders
    return {
        "total_orders": total_orders,
        "total_revenue": round(total_revenue, 2),
        "average_order_value": round(average, 2),
    }
