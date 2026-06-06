"""Migrates the local SQLite database to Azure SQL.

Reads all data from ecommerce.db (SQLite) and pushes it to Azure SQL.
Run once after Azure SQL server and database are created.

Usage:
    python database/migrate_to_azure.py

Requires: AZURE_SQL_SERVER, AZURE_SQL_DATABASE,
          AZURE_SQL_USERNAME, AZURE_SQL_PASSWORD in .env
"""
from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pymssql
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
SQLITE_DB = BASE_DIR / "ecommerce.db"
SETUP_SCRIPT = BASE_DIR / "setup_db.py"


# ---------------------------------------------------------------------------
# T-SQL schema — translated from schema.sql for Azure SQL (SQL Server syntax)
# Key differences from SQLite:
#   TEXT  → NVARCHAR(500) / NVARCHAR(MAX)
#   REAL  → FLOAT
#   INTEGER AUTOINCREMENT → INT IDENTITY(1,1)
#   ON DELETE RESTRICT → ON DELETE NO ACTION
#   PRAGMA → removed (not needed in SQL Server)
# ---------------------------------------------------------------------------
TSQL_SCHEMA = """
IF OBJECT_ID('customer_notifications','U') IS NOT NULL DROP TABLE customer_notifications;
IF OBJECT_ID('product_reviews','U') IS NOT NULL DROP TABLE product_reviews;
IF OBJECT_ID('refund_transactions','U') IS NOT NULL DROP TABLE refund_transactions;
IF OBJECT_ID('return_requests','U') IS NOT NULL DROP TABLE return_requests;
IF OBJECT_ID('shipment_tracking','U') IS NOT NULL DROP TABLE shipment_tracking;
IF OBJECT_ID('order_status_history','U') IS NOT NULL DROP TABLE order_status_history;
IF OBJECT_ID('customer_coupon_usage','U') IS NOT NULL DROP TABLE customer_coupon_usage;
IF OBJECT_ID('order_items','U') IS NOT NULL DROP TABLE order_items;
IF OBJECT_ID('orders','U') IS NOT NULL DROP TABLE orders;
IF OBJECT_ID('cart_items','U') IS NOT NULL DROP TABLE cart_items;
IF OBJECT_ID('wishlist_items','U') IS NOT NULL DROP TABLE wishlist_items;
IF OBJECT_ID('wishlists','U') IS NOT NULL DROP TABLE wishlists;
IF OBJECT_ID('coupons','U') IS NOT NULL DROP TABLE coupons;
IF OBJECT_ID('return_policies','U') IS NOT NULL DROP TABLE return_policies;
IF OBJECT_ID('product_features','U') IS NOT NULL DROP TABLE product_features;
IF OBJECT_ID('product_images','U') IS NOT NULL DROP TABLE product_images;
IF OBJECT_ID('products','U') IS NOT NULL DROP TABLE products;
IF OBJECT_ID('categories','U') IS NOT NULL DROP TABLE categories;
IF OBJECT_ID('sellers','U') IS NOT NULL DROP TABLE sellers;
IF OBJECT_ID('payment_methods','U') IS NOT NULL DROP TABLE payment_methods;
IF OBJECT_ID('customer_addresses','U') IS NOT NULL DROP TABLE customer_addresses;
IF OBJECT_ID('customers','U') IS NOT NULL DROP TABLE customers;

CREATE TABLE customers (
    customer_id NVARCHAR(50) PRIMARY KEY,
    first_name NVARCHAR(100) NOT NULL,
    last_name NVARCHAR(100) NOT NULL,
    email NVARCHAR(255) NOT NULL UNIQUE,
    phone NVARCHAR(30),
    password_hash NVARCHAR(500) NOT NULL,
    date_of_birth NVARCHAR(20),
    gender NVARCHAR(30) CHECK (gender IN ('female','male','non_binary','prefer_not_to_say')),
    account_status NVARCHAR(20) NOT NULL CHECK (account_status IN ('active','suspended','closed')),
    email_verified BIT NOT NULL DEFAULT 0,
    loyalty_tier NVARCHAR(20) NOT NULL DEFAULT 'standard' CHECK (loyalty_tier IN ('standard','silver','gold','prime')),
    total_orders INT NOT NULL DEFAULT 0,
    total_spent FLOAT NOT NULL DEFAULT 0,
    preferred_language NVARCHAR(10) NOT NULL DEFAULT 'en',
    created_at NVARCHAR(30) NOT NULL,
    last_login_at NVARCHAR(30)
);

CREATE TABLE customer_addresses (
    address_id NVARCHAR(50) PRIMARY KEY,
    customer_id NVARCHAR(50) NOT NULL,
    address_label NVARCHAR(20) NOT NULL CHECK (address_label IN ('home','work','other')),
    recipient_name NVARCHAR(100) NOT NULL,
    recipient_phone NVARCHAR(30),
    address_line_1 NVARCHAR(200) NOT NULL,
    address_line_2 NVARCHAR(200),
    city NVARCHAR(100) NOT NULL,
    state NVARCHAR(100) NOT NULL,
    zip_code NVARCHAR(20) NOT NULL,
    country NVARCHAR(10) NOT NULL DEFAULT 'US',
    is_default_shipping BIT NOT NULL DEFAULT 0,
    is_default_billing BIT NOT NULL DEFAULT 0,
    created_at NVARCHAR(30) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
);

CREATE TABLE payment_methods (
    payment_method_id NVARCHAR(50) PRIMARY KEY,
    customer_id NVARCHAR(50) NOT NULL,
    method_type NVARCHAR(20) NOT NULL CHECK (method_type IN ('credit_card','debit_card','upi','wallet','cod')),
    card_last4 NVARCHAR(10),
    card_brand NVARCHAR(20) CHECK (card_brand IN ('visa','mastercard','amex','rupay') OR card_brand IS NULL),
    card_expiry_month INT,
    card_expiry_year INT,
    cardholder_name NVARCHAR(100),
    billing_address_id NVARCHAR(50),
    is_default BIT NOT NULL DEFAULT 0,
    is_active BIT NOT NULL DEFAULT 1,
    created_at NVARCHAR(30) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
    FOREIGN KEY (billing_address_id) REFERENCES customer_addresses(address_id)
);

CREATE TABLE sellers (
    seller_id NVARCHAR(50) PRIMARY KEY,
    business_name NVARCHAR(200) NOT NULL,
    display_name NVARCHAR(200) NOT NULL,
    seller_rating FLOAT NOT NULL,
    total_reviews INT NOT NULL DEFAULT 0,
    is_verified BIT NOT NULL,
    fulfillment_type NVARCHAR(30) NOT NULL CHECK (fulfillment_type IN ('platform_fulfilled','seller_fulfilled')),
    location NVARCHAR(200),
    contact_email NVARCHAR(200),
    return_policy_days_default INT NOT NULL,
    seller_since NVARCHAR(20) NOT NULL,
    total_products INT NOT NULL DEFAULT 0,
    is_active BIT NOT NULL DEFAULT 1,
    created_at NVARCHAR(30) NOT NULL
);

CREATE TABLE categories (
    category_id INT IDENTITY(1,1) PRIMARY KEY,
    name NVARCHAR(100) NOT NULL,
    parent_category_id INT,
    slug NVARCHAR(100) NOT NULL UNIQUE,
    description NVARCHAR(MAX),
    display_order INT NOT NULL DEFAULT 0,
    is_active BIT NOT NULL DEFAULT 1,
    created_at NVARCHAR(30) NOT NULL,
    FOREIGN KEY (parent_category_id) REFERENCES categories(category_id)
);

CREATE TABLE products (
    product_id NVARCHAR(50) PRIMARY KEY,
    seller_id NVARCHAR(50) NOT NULL,
    category_id INT NOT NULL,
    product_name NVARCHAR(200) NOT NULL,
    brand NVARCHAR(100) NOT NULL,
    model_number NVARCHAR(100),
    sku NVARCHAR(100) NOT NULL UNIQUE,
    short_description NVARCHAR(500) NOT NULL,
    long_description NVARCHAR(MAX) NOT NULL,
    price FLOAT NOT NULL,
    original_price FLOAT NOT NULL,
    discount_percent FLOAT NOT NULL DEFAULT 0,
    currency NVARCHAR(10) NOT NULL DEFAULT 'USD',
    stock_quantity INT NOT NULL,
    stock_status NVARCHAR(20) NOT NULL CHECK (stock_status IN ('in_stock','out_of_stock','limited','pre_order')),
    weight_kg FLOAT,
    length_cm FLOAT,
    width_cm FLOAT,
    height_cm FLOAT,
    warranty_months INT NOT NULL DEFAULT 0,
    is_returnable BIT NOT NULL DEFAULT 1,
    is_cod_available BIT NOT NULL DEFAULT 1,
    avg_rating FLOAT NOT NULL DEFAULT 0,
    review_count INT NOT NULL DEFAULT 0,
    total_sold INT NOT NULL DEFAULT 0,
    is_active BIT NOT NULL DEFAULT 1,
    created_at NVARCHAR(30) NOT NULL,
    updated_at NVARCHAR(30) NOT NULL,
    FOREIGN KEY (seller_id) REFERENCES sellers(seller_id),
    FOREIGN KEY (category_id) REFERENCES categories(category_id)
);

CREATE TABLE product_images (
    image_id INT IDENTITY(1,1) PRIMARY KEY,
    product_id NVARCHAR(50) NOT NULL,
    image_url NVARCHAR(500) NOT NULL,
    alt_text NVARCHAR(200),
    is_primary BIT NOT NULL DEFAULT 0,
    display_order INT NOT NULL DEFAULT 0,
    created_at NVARCHAR(30) NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
);

CREATE TABLE product_features (
    feature_id INT IDENTITY(1,1) PRIMARY KEY,
    product_id NVARCHAR(50) NOT NULL,
    feature_group NVARCHAR(100) NOT NULL,
    feature_name NVARCHAR(100) NOT NULL,
    feature_value NVARCHAR(500) NOT NULL,
    display_order INT NOT NULL DEFAULT 0,
    created_at NVARCHAR(30) NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
);

CREATE TABLE return_policies (
    policy_id INT IDENTITY(1,1) PRIMARY KEY,
    product_id NVARCHAR(50) NOT NULL UNIQUE,
    return_window_days INT NOT NULL,
    condition_required NVARCHAR(200) NOT NULL,
    eligible_return_reasons NVARCHAR(500) NOT NULL,
    refund_type NVARCHAR(30) NOT NULL CHECK (refund_type IN ('full_refund','store_credit','partial_refund')),
    restocking_fee_percent FLOAT NOT NULL DEFAULT 0,
    return_shipping_paid_by NVARCHAR(20) NOT NULL CHECK (return_shipping_paid_by IN ('customer','platform','seller')),
    replacement_eligible BIT NOT NULL DEFAULT 0,
    non_returnable_if NVARCHAR(MAX),
    special_conditions NVARCHAR(MAX),
    created_at NVARCHAR(30) NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
);

CREATE TABLE coupons (
    coupon_id NVARCHAR(50) PRIMARY KEY,
    code NVARCHAR(50) NOT NULL UNIQUE,
    coupon_type NVARCHAR(20) NOT NULL CHECK (coupon_type IN ('percent','fixed','free_shipping')),
    discount_value FLOAT NOT NULL,
    min_order_amount FLOAT NOT NULL DEFAULT 0,
    max_discount_amount FLOAT,
    valid_from NVARCHAR(30) NOT NULL,
    valid_until NVARCHAR(30) NOT NULL,
    usage_limit_total INT NOT NULL,
    usage_limit_per_customer INT NOT NULL DEFAULT 1,
    used_count INT NOT NULL DEFAULT 0,
    is_active BIT NOT NULL DEFAULT 1,
    created_at NVARCHAR(30) NOT NULL
);

CREATE TABLE wishlists (
    wishlist_id NVARCHAR(50) PRIMARY KEY,
    customer_id NVARCHAR(50) NOT NULL,
    name NVARCHAR(100) NOT NULL,
    is_public BIT NOT NULL DEFAULT 0,
    created_at NVARCHAR(30) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
);

CREATE TABLE wishlist_items (
    item_id INT IDENTITY(1,1) PRIMARY KEY,
    wishlist_id NVARCHAR(50) NOT NULL,
    product_id NVARCHAR(50) NOT NULL,
    added_at NVARCHAR(30) NOT NULL,
    note NVARCHAR(500),
    created_at NVARCHAR(30) NOT NULL,
    FOREIGN KEY (wishlist_id) REFERENCES wishlists(wishlist_id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);

CREATE TABLE cart_items (
    cart_item_id INT IDENTITY(1,1) PRIMARY KEY,
    customer_id NVARCHAR(50) NOT NULL,
    product_id NVARCHAR(50) NOT NULL,
    quantity INT NOT NULL DEFAULT 1,
    price_at_add FLOAT NOT NULL,
    saved_for_later BIT NOT NULL DEFAULT 0,
    added_at NVARCHAR(30) NOT NULL,
    created_at NVARCHAR(30) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);

CREATE TABLE orders (
    order_id NVARCHAR(50) PRIMARY KEY,
    customer_id NVARCHAR(50) NOT NULL,
    order_status NVARCHAR(30) NOT NULL,
    payment_status NVARCHAR(30) NOT NULL,
    subtotal FLOAT NOT NULL,
    tax_amount FLOAT NOT NULL,
    shipping_cost FLOAT NOT NULL,
    discount_amount FLOAT NOT NULL DEFAULT 0,
    coupon_code NVARCHAR(50),
    coupon_discount FLOAT NOT NULL DEFAULT 0,
    total_amount FLOAT NOT NULL,
    shipping_address_id NVARCHAR(50) NOT NULL,
    billing_address_id NVARCHAR(50) NOT NULL,
    payment_method_id NVARCHAR(50),
    shipping_method NVARCHAR(20) NOT NULL CHECK (shipping_method IN ('standard','express','same_day')),
    estimated_delivery_date NVARCHAR(20),
    actual_delivery_date NVARCHAR(20),
    tracking_number NVARCHAR(100),
    shipping_carrier NVARCHAR(100),
    cancellation_reason NVARCHAR(MAX),
    special_instructions NVARCHAR(MAX),
    created_at NVARCHAR(30) NOT NULL,
    updated_at NVARCHAR(30) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    FOREIGN KEY (shipping_address_id) REFERENCES customer_addresses(address_id),
    FOREIGN KEY (billing_address_id) REFERENCES customer_addresses(address_id),
    FOREIGN KEY (payment_method_id) REFERENCES payment_methods(payment_method_id)
);

CREATE TABLE customer_coupon_usage (
    usage_id INT IDENTITY(1,1) PRIMARY KEY,
    coupon_id NVARCHAR(50) NOT NULL,
    customer_id NVARCHAR(50) NOT NULL,
    order_id NVARCHAR(50) NOT NULL,
    used_at NVARCHAR(30) NOT NULL,
    created_at NVARCHAR(30) NOT NULL,
    FOREIGN KEY (coupon_id) REFERENCES coupons(coupon_id) ON DELETE CASCADE,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE
);

CREATE TABLE order_items (
    item_id INT IDENTITY(1,1) PRIMARY KEY,
    order_id NVARCHAR(50) NOT NULL,
    product_id NVARCHAR(50) NOT NULL,
    seller_id NVARCHAR(50) NOT NULL,
    quantity INT NOT NULL,
    unit_price FLOAT NOT NULL,
    original_unit_price FLOAT NOT NULL,
    discount_applied FLOAT NOT NULL DEFAULT 0,
    tax_rate FLOAT NOT NULL,
    tax_amount FLOAT NOT NULL,
    total_price FLOAT NOT NULL,
    item_status NVARCHAR(30) NOT NULL CHECK (item_status IN ('active','cancelled','return_requested','returned','refunded')),
    is_gift BIT NOT NULL DEFAULT 0,
    gift_message NVARCHAR(500),
    created_at NVARCHAR(30) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(product_id),
    FOREIGN KEY (seller_id) REFERENCES sellers(seller_id)
);

CREATE TABLE order_status_history (
    history_id INT IDENTITY(1,1) PRIMARY KEY,
    order_id NVARCHAR(50) NOT NULL,
    previous_status NVARCHAR(30),
    new_status NVARCHAR(30) NOT NULL,
    notes NVARCHAR(MAX),
    location NVARCHAR(200),
    changed_at NVARCHAR(30) NOT NULL,
    created_at NVARCHAR(30) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE
);

CREATE TABLE shipment_tracking (
    event_id INT IDENTITY(1,1) PRIMARY KEY,
    order_id NVARCHAR(50) NOT NULL,
    event_type NVARCHAR(30) NOT NULL,
    location NVARCHAR(200),
    description NVARCHAR(MAX) NOT NULL,
    event_timestamp NVARCHAR(30) NOT NULL,
    created_at NVARCHAR(30) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE
);

CREATE TABLE return_requests (
    return_id NVARCHAR(50) PRIMARY KEY,
    order_item_id INT NOT NULL UNIQUE,
    customer_id NVARCHAR(50) NOT NULL,
    product_id NVARCHAR(50) NOT NULL,
    quantity INT NOT NULL DEFAULT 1,
    return_reason_code NVARCHAR(30) NOT NULL,
    return_reason_description NVARCHAR(MAX),
    item_condition_reported NVARCHAR(30) NOT NULL,
    has_original_packaging BIT NOT NULL,
    has_all_accessories BIT NOT NULL,
    preferred_resolution NVARCHAR(20) NOT NULL,
    status NVARCHAR(20) NOT NULL,
    initiated_at NVARCHAR(30) NOT NULL,
    approved_at NVARCHAR(30),
    pickup_scheduled_date NVARCHAR(20),
    received_at NVARCHAR(30),
    completed_at NVARCHAR(30),
    rejection_reason NVARCHAR(MAX),
    inspector_notes NVARCHAR(MAX),
    created_at NVARCHAR(30) NOT NULL,
    FOREIGN KEY (order_item_id) REFERENCES order_items(item_id),
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);

CREATE TABLE refund_transactions (
    refund_id NVARCHAR(50) PRIMARY KEY,
    return_id NVARCHAR(50) NOT NULL,
    order_id NVARCHAR(50) NOT NULL,
    customer_id NVARCHAR(50) NOT NULL,
    amount FLOAT NOT NULL,
    refund_method NVARCHAR(30) NOT NULL,
    refund_status NVARCHAR(20) NOT NULL,
    payment_reference NVARCHAR(100),
    initiated_at NVARCHAR(30) NOT NULL,
    completed_at NVARCHAR(30),
    failure_reason NVARCHAR(MAX),
    created_at NVARCHAR(30) NOT NULL,
    FOREIGN KEY (return_id) REFERENCES return_requests(return_id),
    FOREIGN KEY (order_id) REFERENCES orders(order_id),
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

CREATE TABLE product_reviews (
    review_id NVARCHAR(50) PRIMARY KEY,
    product_id NVARCHAR(50) NOT NULL,
    customer_id NVARCHAR(50) NOT NULL,
    order_item_id INT NOT NULL UNIQUE,
    rating INT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    title NVARCHAR(200) NOT NULL,
    body NVARCHAR(MAX) NOT NULL,
    pros NVARCHAR(MAX),
    cons NVARCHAR(MAX),
    is_verified_purchase BIT NOT NULL DEFAULT 1,
    is_approved BIT NOT NULL DEFAULT 1,
    helpful_count INT NOT NULL DEFAULT 0,
    not_helpful_count INT NOT NULL DEFAULT 0,
    created_at NVARCHAR(30) NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
    FOREIGN KEY (order_item_id) REFERENCES order_items(item_id)
);

CREATE TABLE customer_notifications (
    notification_id INT IDENTITY(1,1) PRIMARY KEY,
    customer_id NVARCHAR(50) NOT NULL,
    notification_type NVARCHAR(30) NOT NULL,
    title NVARCHAR(200) NOT NULL,
    body NVARCHAR(MAX) NOT NULL,
    reference_id NVARCHAR(50),
    reference_type NVARCHAR(20) NOT NULL,
    is_read BIT NOT NULL DEFAULT 0,
    created_at NVARCHAR(30) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
);
"""

# Tables in dependency order for data copy (parents before children)
TABLE_ORDER = [
    "customers",
    "customer_addresses",
    "payment_methods",
    "sellers",
    "categories",
    "products",
    "product_images",
    "product_features",
    "return_policies",
    "coupons",
    "wishlists",
    "wishlist_items",
    "cart_items",
    "orders",
    "customer_coupon_usage",
    "order_items",
    "order_status_history",
    "shipment_tracking",
    "return_requests",
    "refund_transactions",
    "product_reviews",
    "customer_notifications",
]

# Tables that use IDENTITY(1,1) — need SET IDENTITY_INSERT ON/OFF for data copy
IDENTITY_TABLES = {
    "categories",
    "product_images",
    "product_features",
    "return_policies",
    "wishlist_items",
    "cart_items",
    "customer_coupon_usage",
    "order_items",
    "order_status_history",
    "shipment_tracking",
    "customer_notifications",
}


def validate_env() -> None:
    required = ["AZURE_SQL_SERVER", "AZURE_SQL_DATABASE", "AZURE_SQL_USERNAME", "AZURE_SQL_PASSWORD"]
    missing = [v for v in required if not os.getenv(v)]
    if missing:
        print(f"Missing env vars: {', '.join(missing)}", file=sys.stderr)
        sys.exit(1)


def connect_azure() -> pymssql.Connection:
    return pymssql.connect(
        server=os.environ["AZURE_SQL_SERVER"],
        user=os.environ["AZURE_SQL_USERNAME"],
        password=os.environ["AZURE_SQL_PASSWORD"],
        database=os.environ["AZURE_SQL_DATABASE"],
        tds_version="7.4",
    )


def connect_sqlite() -> sqlite3.Connection:
    if not SQLITE_DB.exists():
        print("ecommerce.db not found — rebuilding from setup_db.py...")
        subprocess.run([sys.executable, str(SETUP_SCRIPT)], cwd=BASE_DIR.parent, check=True)
    conn = sqlite3.connect(SQLITE_DB)
    conn.row_factory = sqlite3.Row
    return conn


def create_schema(az: pymssql.Connection) -> None:
    cursor = az.cursor()
    for statement in TSQL_SCHEMA.strip().split(";"):
        stmt = statement.strip()
        if stmt:
            cursor.execute(stmt)
    az.commit()
    print("✓ Azure SQL schema created (22 tables)")


def copy_table(sqlite_conn: sqlite3.Connection, az: pymssql.Connection, table: str) -> int:
    src = sqlite_conn.execute(f"SELECT * FROM {table}").fetchall()
    if not src:
        return 0

    columns = list(src[0].keys())
    placeholders = ", ".join(["%s"] * len(columns))
    col_list = ", ".join(columns)

    cursor = az.cursor()

    use_identity = table in IDENTITY_TABLES
    if use_identity:
        cursor.execute(f"SET IDENTITY_INSERT {table} ON")

    rows = [tuple(row[c] for c in columns) for row in src]
    cursor.executemany(f"INSERT INTO {table} ({col_list}) VALUES ({placeholders})", rows)

    if use_identity:
        cursor.execute(f"SET IDENTITY_INSERT {table} OFF")

    az.commit()
    return len(rows)


def main() -> int:
    validate_env()

    print(f"Connecting to Azure SQL: {os.environ['AZURE_SQL_SERVER']} / {os.environ['AZURE_SQL_DATABASE']}")
    try:
        az = connect_azure()
        print("✓ Azure SQL connected")
    except Exception as e:
        print(f"Connection failed: {e}", file=sys.stderr)
        print("\nCheck: firewall rule for your IP is set in Azure SQL Server > Networking", file=sys.stderr)
        sys.exit(1)

    sqlite_conn = connect_sqlite()
    print("✓ SQLite connected")

    print("\nCreating schema...")
    create_schema(az)

    print("\nCopying data...")
    total_rows = 0
    for table in TABLE_ORDER:
        count = copy_table(sqlite_conn, az, table)
        print(f"  {table:<35} {count:>4} rows")
        total_rows += count

    sqlite_conn.close()
    az.close()

    print(f"\n✓ Migration complete — {total_rows} total rows pushed to Azure SQL")
    return 0


if __name__ == "__main__":
    sys.exit(main())
