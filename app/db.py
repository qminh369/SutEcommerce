"""SQLite access layer (standard-library sqlite3, no ORM)."""
import sqlite3
from pathlib import Path
from typing import Iterator

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "shop.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    email    TEXT NOT NULL,
    password TEXT NOT NULL,
    role     TEXT NOT NULL DEFAULT 'customer' CHECK (role IN ('customer', 'admin'))
);
CREATE TABLE IF NOT EXISTS products (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    price       REAL NOT NULL,
    stock       INTEGER NOT NULL,
    description TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS cart_items (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity   INTEGER NOT NULL,
    UNIQUE (user_id, product_id)
);
CREATE TABLE IF NOT EXISTS orders (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    total       REAL NOT NULL,
    discount    REAL NOT NULL DEFAULT 0,
    coupon_code TEXT,
    status      TEXT NOT NULL DEFAULT 'created',
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS order_items (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id   INTEGER NOT NULL REFERENCES orders(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity   INTEGER NOT NULL,
    unit_price REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS coupons (
    code    TEXT PRIMARY KEY,
    percent REAL NOT NULL,
    active  INTEGER NOT NULL DEFAULT 1
);
"""

DROP_ALL = """
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS cart_items;
DROP TABLE IF EXISTS coupons;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS users;
"""


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: one connection per request."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


SEED_USERS = [
    ("admin", "admin@shop.local", "admin123", "admin"),
    ("alice", "alice@example.com", "alice123", "customer"),
    ("bob", "bob@example.com", "bob123", "customer"),
]
SEED_PRODUCTS = [
    ("Laptop", 1000, 5, "14-inch business laptop"),
    ("Mouse", 20, 100, "Wireless optical mouse"),
    ("Keyboard", 45, 50, "Mechanical keyboard"),
    ("Monitor", 300, 10, "27-inch IPS monitor"),
    ("USB Cable", 8, 0, "USB-C cable 1m (out of stock)"),
]
SEED_COUPONS = [
    ("SALE10", 10, 1),
    ("SALE50", 50, 1),
    ("EXPIRED", 20, 0),
    ("MEGA200", 200, 1),  # intentionally > 100: used to trigger defect D04
]


def reset_and_seed(conn: sqlite3.Connection) -> None:
    """Drop everything, recreate schema and insert sample data (idempotent)."""
    conn.executescript(DROP_ALL)
    conn.executescript(SCHEMA)
    # Reset AUTOINCREMENT counters so ids are identical after every reset.
    conn.execute("DELETE FROM sqlite_sequence")
    conn.executemany(
        "INSERT INTO users (username, email, password, role) VALUES (?, ?, ?, ?)", SEED_USERS
    )
    conn.executemany(
        "INSERT INTO products (name, price, stock, description) VALUES (?, ?, ?, ?)", SEED_PRODUCTS
    )
    conn.executemany("INSERT INTO coupons (code, percent, active) VALUES (?, ?, ?)", SEED_COUPONS)
    conn.commit()


def ensure_database() -> None:
    """Create and seed the DB on first start if it does not exist yet."""
    conn = connect()
    try:
        init_schema(conn)
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            reset_and_seed(conn)
    finally:
        conn.close()


def fetch_one(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> dict | None:
    row = conn.execute(sql, params).fetchone()
    return dict(row) if row else None


def fetch_all(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> list[dict]:
    return [dict(r) for r in conn.execute(sql, params).fetchall()]
