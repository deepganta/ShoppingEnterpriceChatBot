from __future__ import annotations

import sqlite3
import sys
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "ecommerce.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"
SEED_PATH = BASE_DIR / "seed_data.sql"


def run_sql_script(connection: sqlite3.Connection, path: Path) -> None:
    connection.executescript(path.read_text(encoding="utf-8"))


def fetch_table_counts(connection: sqlite3.Connection) -> list[tuple[str, int]]:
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
    table_width = max(len("table_name"), max(len(name) for name, _ in counts))
    count_width = max(len("row_count"), max(len(str(count)) for _, count in counts))

    header = f"{'table_name':<{table_width}}  {'row_count':>{count_width}}"
    divider = f"{'-' * table_width}  {'-' * count_width}"

    print(header)
    print(divider)
    for name, count in counts:
        print(f"{name:<{table_width}}  {count:>{count_width}}")


def main() -> int:
    if DB_PATH.exists():
        DB_PATH.unlink()

    connection = sqlite3.connect(DB_PATH)
    connection.execute("PRAGMA foreign_keys = ON;")

    try:
        run_sql_script(connection, SCHEMA_PATH)
        run_sql_script(connection, SEED_PATH)

        counts = fetch_table_counts(connection)
        print_table_counts(counts)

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
