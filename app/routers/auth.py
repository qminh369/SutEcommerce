import sqlite3

from fastapi import APIRouter, Depends, HTTPException, status

from ..db import fetch_one, get_db
from ..schemas import LoginRequest, Message, RegisterRequest, TokenOut, UserOut
from ..security import create_token

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new customer account",
    description=(
        "Creates a new user with role 'customer'.\n\n"
        "Business rules:\n"
        "- `username` must be unique. If it already exists -> **409 Conflict**.\n"
        "- `email` must be a valid e-mail address. Invalid format -> **422**.\n"
        "- Any missing required field -> **422**.\n"
        "- On success -> **201 Created** with the created user. The password is never returned."
    ),
    responses={409: {"model": Message, "description": "Username already exists."}},
)
def register(body: RegisterRequest, db: sqlite3.Connection = Depends(get_db)):
    # SEEDED DEFECT D01: e-mail format is NOT validated (any string accepted).
    # SEEDED DEFECT D05: no duplicate-username check before insert; the
    #   IntegrityError from the UNIQUE constraint is swallowed and 201 returned.
    try:
        cur = db.execute(
            "INSERT INTO users (username, email, password, role) VALUES (?, ?, ?, 'customer')",
            (body.username, body.email, body.password),
        )
        db.commit()
        user_id = cur.lastrowid
    except sqlite3.IntegrityError:
        db.rollback()
        existing = fetch_one(db, "SELECT id FROM users WHERE username = ?", (body.username,))
        user_id = existing["id"]
    return {"id": user_id, "username": body.username, "email": body.email, "role": "customer"}


@router.post(
    "/login",
    response_model=TokenOut,
    summary="Log in and obtain a bearer token",
    description=(
        "Authenticates a user.\n\n"
        "Business rules:\n"
        "- Empty `username` or `password` -> **422**.\n"
        "- Wrong username or password -> **401 Unauthorized**.\n"
        "- On success -> **200** with `{token}`; use it as `Authorization: Bearer <token>`."
    ),
    responses={401: {"model": Message, "description": "Invalid credentials."}},
)
def login(body: LoginRequest, db: sqlite3.Connection = Depends(get_db)):
    user = fetch_one(
        db,
        "SELECT username FROM users WHERE username = ? AND password = ?",
        (body.username, body.password),
    )
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")
    return {"token": create_token(user["username"]), "token_type": "bearer"}
