"""Initialize and verify the Agent Wars schema on a Neon/PostgreSQL database.

Usage:
    python backend/scripts/init_neon_db.py
    python backend/scripts/init_neon_db.py --url "postgresql://..."
    python backend/scripts/init_neon_db.py --migrate-sqlite
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import DB_PATH  # noqa: E402
from app.storage.postgres_repo import PostgresRepository  # noqa: E402

EXPECTED_TABLES = [
    "workspaces",
    "submissions",
    "matches",
    "users",
    "sessions",
    "pvp_rooms",
    "event_config",
    "admin_audit_logs",
    "match_records",
    "tournaments",
    "tournament_fixtures",
    "notifications",
]


def _migrate_from_sqlite(pg_repo: PostgresRepository, sqlite_path: Path) -> None:
    if not sqlite_path.exists():
        print(f"No local SQLite file found at {sqlite_path}; skipping data migration.")
        return

    src = sqlite3.connect(str(sqlite_path))
    src.row_factory = sqlite3.Row
    with pg_repo._connect() as pg:
        for table in EXPECTED_TABLES:
            exists = src.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                (table,),
            ).fetchone()
            if not exists:
                continue
            rows = src.execute(f"SELECT * FROM {table}").fetchall()
            if not rows:
                continue
            cols = [k for k in rows[0].keys()]
            col_list = ", ".join(cols)
            placeholders = ", ".join(["%s"] * len(cols))
            sql: Any = f"INSERT INTO {table} ({col_list}) VALUES ({placeholders}) ON CONFLICT DO NOTHING"
            copied = 0
            for row in rows:
                pg.execute(sql, tuple(row[c] for c in cols))
                copied += 1
            print(f"Migrated {copied} row(s) into {table} (existing primary keys preserved).")
    src.close()


def main() -> int:
    load_dotenv(REPO_ROOT / ".env")
    load_dotenv(BACKEND_DIR / ".env")
    load_dotenv()

    parser = argparse.ArgumentParser(description="Initialize Agent Wars Neon/PostgreSQL schema")
    parser.add_argument("--url", help="PostgreSQL connection string (overrides DATABASE_URL)")
    parser.add_argument(
        "--migrate-sqlite",
        action="store_true",
        help="Copy existing rows from local SQLite DB into PostgreSQL (non-destructive)",
    )
    args = parser.parse_args()

    db_url = (args.url or os.getenv("DATABASE_URL") or "").strip()
    if not db_url:
        print(
            "ERROR: DATABASE_URL is not set. Add DATABASE_URL to .env or pass --url.",
            file=sys.stderr,
        )
        return 1

    print("Connecting to PostgreSQL / Neon and ensuring schema...")
    repo = PostgresRepository(db_url)

    if args.migrate_sqlite:
        _migrate_from_sqlite(repo, DB_PATH)

    with repo._connect() as conn:
        found_rows = conn.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
            ORDER BY table_name
            """
        ).fetchall()
        found = {r["table_name"] for r in found_rows}

        print("\nSchema verification:")
        missing = []
        for table in EXPECTED_TABLES:
            if table not in found:
                missing.append(table)
                print(f"  [MISSING] {table}")
            else:
                count_sql: Any = f"SELECT COUNT(*) AS c FROM {table}"
                row = conn.execute(count_sql).fetchone()
                count = row["c"] if row else 0
                print(f"  [OK]      {table:<22} ({count} row(s))")

    if missing:
        print(f"\nERROR: Missing tables: {', '.join(missing)}", file=sys.stderr)
        return 2

    print("\nAll 12 Agent Wars tables are live and initialized.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
