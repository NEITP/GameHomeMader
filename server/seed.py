"""CLI entrypoint to initialize schema and seed demo data idempotently."""

from __future__ import annotations

import argparse

from server.config import load_config
from server.db import Database


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize and seed the Games Traders database.")
    parser.add_argument(
        "--extended",
        action="store_true",
        help="Also insert 10 additional curated demo games idempotently.",
    )
    args = parser.parse_args()

    config = load_config()
    db = Database(config.DATABASE_URL)
    try:
        db.init_schema()
        inserted = db.seed_demo_data()
        extra = db.seed_extended_games() if args.extended else 0
        print(
            f"Database ({db.db_type}) ready. Inserted: "
            f"users={inserted['users']}, games={inserted['games']}, "
            f"transactions={inserted['transactions']}, payments={inserted['payments']}"
            + (f", extended_games={extra}." if args.extended else ".")
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
