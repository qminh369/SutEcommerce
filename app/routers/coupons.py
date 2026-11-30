import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from ..db import fetch_one, get_db
from ..schemas import CouponOut, CouponValidateRequest, Message

router = APIRouter(prefix="/coupons", tags=["Coupons"])


@router.post(
    "/validate",
    response_model=CouponOut,
    summary="Check whether a coupon code is usable",
    description=(
        "- Existing **and active** coupon -> **200** with `{code, percent}`.\n"
        "- Unknown or inactive coupon -> **404**.\n"
        "- `percent` is always within 0..100."
    ),
    responses={404: {"model": Message, "description": "Coupon not found or inactive."}},
)
def validate_coupon(body: CouponValidateRequest, db: sqlite3.Connection = Depends(get_db)):
    coupon = fetch_one(
        db, "SELECT code, percent FROM coupons WHERE code = ? AND active = 1", (body.code,)
    )
    if coupon is None:
        raise HTTPException(status_code=404, detail="Coupon not found or inactive")
    return coupon
