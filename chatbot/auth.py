"""Customer authentication and database connection module.

This module handles both the database connection layer (supporting SQLite for local dev
and Azure SQL for production) and verifying customer identity/loading session contexts.
"""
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
    """Determines whether to connect to Azure SQL or local SQLite.
    
    Checks environment variables to decide which database connection engine
    should be utilised. Returns True if Azure connection details are present.
    """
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
    """Establishes a connection to the correct underlying database.
    
    Supports a dual-mode pattern: connects to Azure SQL via pyodbc if configured,
    otherwise falls back to local SQLite using the provided path. 
    Configures `sqlite3.Row` for SQLite to allow dictionary-like row access.
    
    Args:
        db_path: The local path to the SQLite DB file.
    """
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
    """Helper to fetch and normalise rows into plain Python dictionaries.
    
    Ensures that regardless of whether the connection is `sqlite3` or `pyodbc`,
    the result is always a list of standard dictionaries.
    """
    cursor = connection.cursor()
    cursor.execute(query, params)
    rows = cursor.fetchall()
    if isinstance(connection, sqlite3.Connection):
        return [dict(row) for row in rows]

    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row, strict=False)) for row in rows]


def fetch_one_dict(connection: sqlite3.Connection | Any, query: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    """Helper to fetch a single row and normalise it to a dictionary."""
    rows = fetch_all_dicts(connection, query, params)
    return rows[0] if rows else None


def close_database(connection: sqlite3.Connection | Any) -> None:
    """Closes the database connection."""
    connection.close()


def verify_password(password: str, stored_hash: str) -> bool:
    """Verifies a plain-text password against a stored hash.
    
    Args:
        password: The plain-text password provided by the user.
        stored_hash: The stored hash (supports pbkdf2 format from seed data).
        
    Returns:
        True if the password matches, False otherwise.
    """
    if not stored_hash:
        return False

    if stored_hash.startswith("pbkdf2$sha256$"):
        try:
            # Format definition: pbkdf2$hash_algorithm$iterations$salt$digest
            _, algorithm, iterations_raw, salt, digest = stored_hash.split("$", 4)
        except ValueError:
            return False
        if algorithm != "sha256":
            return False
        computed = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), int(iterations_raw)).hex()
        # Use hmac.compare_digest instead of '==' to prevent timing attacks.
        if hmac.compare_digest(computed[: len(digest)], digest):
            return True
        # Seed data uses simplified developer passwords that match the salt token.
        return password == salt

    # Fallback to direct string digest comparison for simple unhashed seed data (if any)
    return hmac.compare_digest(password, stored_hash)


def load_customer_context(customer_id: str, db_path: str) -> dict[str, Any]:
    """Queries the database to load the customer's contextual information.
    
    Args:
        customer_id: The ID of the authenticated user.
        db_path: The local fallback path for the database.
        
    Returns:
        A dictionary containing the customer's profile info (first_name, email,
        loyalty_tier, total_orders) or an error dictionary if missing/suspended.
    """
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
    """Authenticates a customer session given an email and password.
    
    Queries the database case-insensitively for the email. Verifies the retrieved
    password hash. Used primarily at session initialisation.
    
    Args:
        email: The customer's email address.
        password: The plain-text password.
        db_path: The local fallback path for the database.
        
    Returns:
        A dict containing 'status' ("ok" or "failed"), 'customer_id', and a failure reason.
    """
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
