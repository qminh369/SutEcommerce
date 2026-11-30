"""Self-check: reproduces D01-D13 and the happy paths against a running server.

Usage:  python verify_defects.py [base_url]      (default http://127.0.0.1:8000)

The script calls seed.py's reset first (same machine/DB), so results are
deterministic. Standard library only. Exit code 0 = everything as expected.
NOTE: this is part of the ground truth - do not give it to the Agent team.
"""
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

from app.db import connect, reset_and_seed

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:8000"


def call(method, path, body=None, token=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req) as r:
            status, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read()
    try:
        payload = json.loads(raw) if raw else None
    except ValueError:
        payload = raw.decode(errors="replace")
    return status, payload


def reset():
    conn = connect()
    try:
        reset_and_seed(conn)
    finally:
        conn.close()


def login(user, pw):
    return call("POST", "/auth/login", {"username": user, "password": pw})[1]["token"]


results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(f"[{'OK ' if cond else 'FAIL'}] {name}  {detail}")


def happy_paths():
    reset()
    s, b = call("POST", "/auth/register", {"username": "charlie", "email": "charlie@example.com", "password": "charlie123"})
    check("H auth/register 201", s == 201 and "password" not in b, f"{s}")
    s, _ = call("POST", "/auth/register", {"username": "dave", "password": "dave1234"})
    check("H register missing email -> 422", s == 422, f"{s}")
    s, _ = call("POST", "/auth/login", {"username": "alice", "password": "wrong"})
    check("H login wrong -> 401", s == 401, f"{s}")
    s, _ = call("POST", "/auth/login", {"username": "", "password": ""})
    check("H login empty -> 422", s == 422, f"{s}")
    alice, bob, admin = login("alice", "alice123"), login("bob", "bob123"), login("admin", "admin123")
    s, b = call("GET", "/products?limit=2")
    check("H list products limit=2", s == 200 and len(b) == 2, f"{s}")
    s, _ = call("GET", "/products?limit=0")
    check("H limit=0 -> 422", s == 422, f"{s}")
    s, _ = call("GET", "/products?limit=101")
    check("H limit=101 -> 422", s == 422, f"{s}")
    s, b = call("GET", "/products/search?q=mo")
    check("H search 'mo' -> Mouse, Monitor", s == 200 and sorted(p["name"] for p in b) == ["Monitor", "Mouse"], f"{s}")
    s, _ = call("POST", "/products", {"name": "X", "price": 5, "stock": 1})
    check("H create product no token -> 401", s == 401, f"{s}")
    s, b = call("POST", "/products", {"name": "Webcam", "price": 50, "stock": 7, "description": "HD"}, admin)
    check("H admin create product 201", s == 201 and b["price"] == 50, f"{s}")
    s, _ = call("POST", "/products", {"name": "X", "price": 5, "stock": -1}, admin)
    check("H stock=-1 -> 422", s == 422, f"{s}")
    s, _ = call("POST", "/cart/items", {"product_id": 2, "quantity": 1})
    check("H cart no token -> 401", s == 401, f"{s}")
    s, _ = call("POST", "/cart/items", {"product_id": 99999, "quantity": 1}, alice)
    check("H cart unknown product -> 404", s == 404, f"{s}")
    s, b = call("POST", "/cart/items", {"product_id": 2, "quantity": 1}, alice)
    check("H cart add 201", s == 201 and b["quantity"] == 1, f"{s}")
    s, b = call("PUT", "/cart/items/2", {"quantity": 3}, alice)
    check("H cart put 200", s == 200 and b["quantity"] == 3, f"{s}")
    s, _ = call("PUT", "/cart/items/2", {"quantity": 0}, alice)
    check("H cart put qty=0 -> 422", s == 422, f"{s}")
    s, _ = call("PUT", "/cart/items/2", {"quantity": 101}, alice)
    check("H cart put qty>stock -> 409", s == 409, f"{s}")
    s, _ = call("PUT", "/cart/items/3", {"quantity": 1}, alice)
    check("H cart put not in cart -> 404", s == 404, f"{s}")
    s, _ = call("DELETE", "/cart/items/3", token=alice)
    check("H cart delete not in cart -> 404", s == 404, f"{s}")
    s, b = call("POST", "/coupons/validate", {"code": "SALE10"})
    check("H coupon SALE10 200", s == 200 and b["percent"] == 10, f"{s}")
    s, _ = call("POST", "/coupons/validate", {"code": "EXPIRED"})
    check("H coupon EXPIRED -> 404", s == 404, f"{s}")
    s, _ = call("POST", "/coupons/validate", {"code": "NOPE"})
    check("H coupon unknown -> 404", s == 404, f"{s}")
    s, _ = call("POST", "/orders", {}, bob)
    check("H checkout empty cart -> 400", s == 400, f"{s}")
    s, _ = call("POST", "/orders", {"coupon_code": "NOPE"}, alice)
    check("H checkout bad coupon -> 404", s == 404, f"{s}")
    s, o = call("POST", "/orders", {"coupon_code": "SALE10"}, alice)
    check("H checkout SALE10 201", s == 201 and o["subtotal"] == 60 and o["discount"] == 6 and o["total"] == 54, f"{s} {o}")
    s, _ = call("GET", f"/orders/{o['id']}", token=alice)
    check("H get own order 200", s == 200, f"{s}")
    s, _ = call("GET", f"/orders/{o['id']}", token=bob)
    check("H get other's order -> 403", s == 403, f"{s}")
    s, _ = call("GET", "/orders/99999", token=alice)
    check("H get unknown order -> 404", s == 404, f"{s}")
    s, b = call("GET", "/admin/statistics", token=admin)
    check("H statistics with orders 200", s == 200 and b["total_orders"] == 1 and b["total_revenue"] == 54, f"{s} {b}")
    s, _ = call("GET", "/admin/statistics", token=alice)
    check("H statistics customer -> 403", s == 403, f"{s}")
    s, _ = call("DELETE", "/cart/items/2", token=alice)
    check("H cart delete 200", s == 200, f"{s}")


def defects():
    reset()
    alice, admin = login("alice", "alice123"), login("admin", "admin123")

    s, b = call("GET", "/admin/statistics", token=admin)
    check("D11 statistics with 0 orders -> 500", s == 500, f"{s}")

    s, _ = call("POST", "/auth/register", {"username": "eve01", "email": "abc123", "password": "secret123"})
    check("D01 invalid email accepted (201)", s == 201, f"{s}")

    s, _ = call("POST", "/auth/register", {"username": "alice", "email": "alice2@example.com", "password": "another123"})
    check("D05 duplicate username accepted (2xx)", s in (200, 201), f"{s}")

    q = urllib.parse.quote("' OR '1'='1")
    s, b = call("GET", f"/products/search?q={q}")
    check("D06 SQLi returns all products", s == 200 and len(b) >= 5, f"{s} n={len(b) if isinstance(b, list) else b}")

    s, _ = call("POST", "/products", {"name": "Hack", "price": 1, "stock": 1}, alice)
    check("D07 customer creates product (201)", s == 201, f"{s}")

    s, b = call("GET", "/products/99999")
    check("D08 unknown product -> 200 null", s == 200 and b is None, f"{s} {b!r}")

    s, b = call("POST", "/products", {"name": "Neg", "price": -10, "stock": 1}, admin)
    check("D10 price=-10 accepted (201)", s == 201 and b["price"] == -10, f"{s}")

    s, b = call("GET", "/products/1")
    check("D12 price is a string", s == 200 and isinstance(b["price"], str), f"{s} price={b['price']!r}")

    s, _ = call("POST", "/cart/items", {"product_id": 2, "quantity": 0}, alice)
    s2, _ = call("POST", "/cart/items", {"product_id": 3, "quantity": -3}, alice)
    check("D02 quantity 0 / -3 accepted (201)", s == 201 and s2 == 201, f"{s} {s2}")
    call("DELETE", "/cart/items/2", token=alice)
    call("DELETE", "/cart/items/3", token=alice)

    s, _ = call("POST", "/cart/items", {"product_id": 1, "quantity": 9999}, alice)
    check("D09 quantity 9999 > stock 5 accepted (201)", s == 201, f"{s}")
    call("DELETE", "/cart/items/1", token=alice)

    call("POST", "/cart/items", {"product_id": 2, "quantity": 3}, alice)  # Mouse 20 x 3
    s, b = call("GET", "/cart", token=alice)
    check("D03 cart total ignores quantity (20 != 60)", s == 200 and b["total"] != 60 and b["total"] == 20, f"{s} total={b['total']}")

    s, o = call("POST", "/orders", {"coupon_code": "MEGA200"}, alice)
    check("D04 MEGA200 -> negative total", s == 201 and o["total"] < 0, f"{s} total={o['total']}")

    s, b = call("GET", "/cart", token=alice)
    s2, o2 = call("POST", "/orders", {}, alice)
    check("D13 cart not emptied; 2nd checkout 201", len(b["items"]) > 0 and s2 == 201, f"items={len(b['items'])} second={s2}")


if __name__ == "__main__":
    print(f"Target: {BASE}\n--- Happy paths ---")
    happy_paths()
    print("--- Seeded defects ---")
    defects()
    reset()
    failed = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks as expected. DB reset to seed state.")
    sys.exit(1 if failed else 0)
