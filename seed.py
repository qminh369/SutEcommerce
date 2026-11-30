"""Reset shop.db to the initial sample data. Safe to run any number of times,
also while the server is running."""
from app.db import DB_PATH, SEED_COUPONS, SEED_PRODUCTS, SEED_USERS, connect, reset_and_seed


def main() -> None:
    conn = connect()
    try:
        reset_and_seed(conn)
    finally:
        conn.close()
    print(f"Database reset: {DB_PATH}")
    print(f"  users={len(SEED_USERS)} products={len(SEED_PRODUCTS)} coupons={len(SEED_COUPONS)} orders=0")


if __name__ == "__main__":
    main()
