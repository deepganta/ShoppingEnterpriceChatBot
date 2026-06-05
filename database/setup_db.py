"""Database configuration utility.

Developer utility script to bootstrap the local SQLite `ecommerce.db`.
This executes the schema initialization, loads seed data, and validates foreign key integrity.
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "ecommerce.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"
SEED_PATH = BASE_DIR / "seed_data.sql"


def run_sql_script(connection: sqlite3.Connection, path: Path) -> None:
    """Executes a multi-statement SQL script file atomically using the provided connection."""
    connection.executescript(path.read_text(encoding="utf-8"))


def fetch_table_counts(connection: sqlite3.Connection) -> list[tuple[str, int]]:
    """Retrieves all table names and their respective row counts.
    
    Ignores internal metadata tables prefixed with 'sqlite_'.
    
    Returns:
        A list of tuples structured as (table_name, row_count).
    """
    tables = connection.execute(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
        ORDER BY name
        """
    ).fetchall()

    counts: list[tuple[str, int]] = []
    for (table_name,) in tables:
        row_count = connection.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
        counts.append((table_name, row_count))
    return counts


def print_table_counts(counts: list[tuple[str, int]]) -> None:
    """Formats and prints the retrieved table counts using dynamic column alignment."""
    table_width = max(len("table_name"), max(len(name) for name, _ in counts))
    count_width = max(len("row_count"), max(len(str(count)) for _, count in counts))

    header = f"{'table_name':<{table_width}}  {'row_count':>{count_width}}"
    divider = f"{'-' * table_width}  {'-' * count_width}"

    print(header)
    print(divider)
    for name, count in counts:
        print(f"{name:<{table_width}}  {count:>{count_width}}")


def main() -> int:
    """Primary execution sequence for the database setup.
    
    1. Removes any existing database file.
    2. Creates a fresh file and enables foreign keys.
    3. Applies the schema and seed data sequentially.
    4. Validates structural data integrity.
    5. Returns an exit code (1 on validation failure, 0 on success).
    """
    if DB_PATH.exists():
        DB_PATH.unlink()

    connection = sqlite3.connect(DB_PATH)
    connection.execute("PRAGMA foreign_keys = ON;")

    try:
        run_sql_script(connection, SCHEMA_PATH)
        run_sql_script(connection, SEED_PATH)

        counts = fetch_table_counts(connection)
        print_table_counts(counts)

        # Executes SQLite's native validation to ensure no orphaned foreign keys exist.
        # Any results indicate rows referencing non-existent parent identifiers.
        violations = connection.execute("PRAGMA foreign_key_check;").fetchall()
        if violations:
            print("\nForeign key violations detected:")
            for violation in violations:
                print(violation)
            return 1

        print("\nForeign key check: clean")
        return 0
    finally:
        connection.close()


if __name__ == "__main__":
    sys.exit(main())
