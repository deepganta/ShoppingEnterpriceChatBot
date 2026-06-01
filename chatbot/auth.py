from __future__ import annotations

import hashlib
import hmac
import os
import sqlite3
from typing import Any

from dotenv import load_dotenv

try:  # pragma: no cover - Azure SQL path is not exercised in local tests
    import pyodbc
except ImportError:  # pragma: no cover - optional dependency for production
    pyodbc = None  # type: ignore[assignment]


load_dotenv()


def _use_azure_sql() -> bool:
    return bool(
        os.getenv("AZURE_SQL_CONNECTION_STRING")
        or (
            os.getenv("AZURE_SQL_SERVER")
            and os.getenv("AZURE_SQL_DATABASE")
            and os.getenv("AZURE_SQL_USERNAME")
            and os.getenv("AZURE_SQL_PASSWORD")
        )
    )


def connect_database(db_path: str) -> sqlite3.Connection | Any:
    if _use_azure_sql():  # pragma: no cover - Azure SQL path not exercised in local tests
        if pyodbc is None:
            raise RuntimeError("pyodbc is required for Azure SQL connections but is not installed.")

        connection_string = os.getenv("AZURE_SQL_CONNECTION_STRING")
        if not connection_string:
            driver = os.getenv("AZURE_SQL_DRIVER", "ODBC Driver 18 for SQL Server")
            server = os.environ["AZURE_SQL_SERVER"]
            database = os.environ["AZURE_SQL_DATABASE"]
            username = os.environ["AZURE_SQL_USERNAME"]
            password = os.environ["AZURE_SQL_PASSWORD"]
            connection_string = (
                f"DRIVER={{{driver}}};SERVER={server};DATABASE={database};UID={username};PWD={password};"
                "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;"
            )
        return pyodbc.connect(connection_string)

    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    return connection


def fetch_all_dicts(connection: sqlite3.Connection | Any, query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    cursor = connection.cursor()
    cursor.execute(query, params)
    rows = cursor.fetchall()
    if isinstance(connection, sqlite3.Connection):
        return [dict(row) for row in rows]

    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row, strict=False)) for row in rows]


def fetch_one_dict(connection: sqlite3.Connection | Any, query: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    rows = fetch_all_dicts(connection, query, params)
    return rows[0] if rows else None


def close_database(connection: sqlite3.Connection | Any) -> None:
    connection.close()


def verify_password(password: str, stored_hash: str) -> bool:
    if not stored_hash:
        return False

    if stored_hash.startswith("pbkdf2$sha256$"):
        try:
            _, algorithm, iterations_raw, salt, digest = stored_hash.split("$", 4)
        except ValueError:
            return False
        if algorithm != "sha256":
            return False
        computed = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), int(iterations_raw)).hex()
        return hmac.compare_digest(computed[: len(digest)], digest)

    return hmac.compare_digest(password, stored_hash)


def load_customer_context(customer_id: str, db_path: str) -> dict[str, Any]:
    connection = connect_database(db_path)
    try:
        customer = fetch_one_dict(
            connection,
            """
            SELECT customer_id, first_name, last_name, email, loyalty_tier, total_orders, total_spent, account_status
            FROM customers
            WHERE customer_id = ?
            """,
            (customer_id,),
        )
    finally:
        close_database(connection)

    if customer is None:
        return {"error": "not_found"}
    if customer["account_status"] != "active":
        return {"error": "account_suspended"}
    return customer


def authenticate_customer(email: str, password: str, db_path: str) -> dict[str, Any]:
    connection = connect_database(db_path)
    try:
        customer = fetch_one_dict(
            connection,
            """
            SELECT customer_id, password_hash, account_status
            FROM customers
            WHERE lower(email) = lower(?)
            """,
            (email,),
        )
    finally:
        close_database(connection)

    if customer is None:
        return {"status": "failed", "reason": "not_found"}
    if customer["account_status"] != "active":
        return {"status": "failed", "reason": "account_suspended"}
    if not verify_password(password, customer["password_hash"]):
        return {"status": "failed", "reason": "invalid_credentials"}
    return {"customer_id": customer["customer_id"], "status": "ok"}
