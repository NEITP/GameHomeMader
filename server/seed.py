"""CLI entrypoint to initialize schema and seed demo data idempotently."""

from __future__ import annotations

from server.config import load_config
from server.db import Database


def main() -> None:
    config = load_config()
    db = Database(config.DATABASE_URL)
    try:
        db.init_schema()
        inserted = db.seed_demo_data()
        print(
            f"Database ({db.db_type}) ready. Inserted: "
            f"users={inserted['users']}, games={inserted['games']}, "
            f"transactions={inserted['transactions']}, payments={inserted['payments']}."
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
