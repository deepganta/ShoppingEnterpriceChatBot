"""SQL tool for executing customer-scoped database queries.

Security Model: This module is strictly designed to query live transactional
data (orders, returns, refunds, profile info). Every single query is mandatorily
bound to the authenticated `customer_id`. It is structurally impossible for a
customer to fetch data belonging to another customer through this tool.
"""
from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from typing import Any

from dotenv import load_dotenv

from chatbot.auth import close_database, connect_database, fetch_all_dicts, fetch_one_dict
from chatbot.state import ChatState


load_dotenv()

# Configurable reference date to enable deterministic tests without mocking time.
# Uses 2026-06-01 as defined by the application's seed data logic.
REFERENCE_DATE = date.fromisoformat(os.getenv("CHATBOT_REFERENCE_DATE", "2026-06-01"))


def _empty_result(intent: str, summary: str) -> dict[str, Any]:
    """Ensures consistent dictionary return shapes even when queries fail or find no data."""
    return {"intent": intent, "rows": [], "count": 0, "query_summary": summary}


def _mask_last4(last4: str | None) -> str | None:
    """Masks credit card numbers to adhere to PCI-DSS compliance standards."""
    if not last4:
        return None
    return f"****{last4}"


def _build_delivery_summary(row: dict[str, Any]) -> dict[str, Any]:
    """Calculates return eligibility math based on the actual delivery date.
    
    Computes the exact `return_deadline` by adding the product's `return_window_days`
    to the order's `actual_delivery_date`.
    
    Determines `within_return_window` actively against the configured REFERENCE_DATE.
    Calculates `days_remaining`, strictly flooring it at 0 to avoid negative days.
    """
    delivery_date = date.fromisoformat(row["actual_delivery_date"])
    deadline = delivery_date + timedelta(days=int(row["return_window_days"]))
    within_window = REFERENCE_DATE <= deadline
    days_remaining = (deadline - REFERENCE_DATE).days

    return {
        **row,
        "return_deadline": deadline.isoformat(),
        "within_return_window": within_window,
        "days_remaining": max(days_remaining, 0),
    }


def query_database(state: ChatState, db_path: str) -> dict[str, Any]:
    """Executes the appropriate SQL query mapping based on the LLM's classified intent.
    
    Supported intents:
        get_orders: All orders tied to the user.
        get_order_detail: Granular line-item breakdown for a specific order.
        check_return_eligibility: Verifies return windows for a specific order or product.
        check_refund_status: Historical log of refunds.
        get_account_info: Profile, masked payment methods, and addresses.
        
    Args:
        state: The LangGraph ChatState containing the customer_id, intent, and entities.
        db_path: Connection string or DB path.
        
    Returns:
        A dictionary containing intent, a list of rows, count, and a summary.
    """
    customer_id = state.get("customer_id")
    intent = state.get("intent", "unknown")
    entities = state.get("entities", {})
    if not customer_id:
        return {"intent": intent, "rows": [], "count": 0, "query_summary": "Missing customer_id", "error": "missing_customer_id"}

    connection = connect_database(db_path)
    try:
        if intent == "get_orders":
            # Intent: get_orders — Retrieves order history including line item breakdown
            rows = fetch_all_dicts(
                connection,
                """
                SELECT
                    o.order_id,
                    o.order_status,
                    o.payment_status,
                    o.created_at,
                    o.actual_delivery_date,
                    p.product_name,
                    oi.quantity,
                    oi.item_status,
                    oi.total_price
                FROM orders o
                JOIN order_items oi ON oi.order_id = o.order_id
                JOIN products p ON p.product_id = oi.product_id
                WHERE o.customer_id = ?
                ORDER BY o.created_at DESC, oi.item_id ASC
                """,
                (customer_id,),
            )
            order_count = len({row["order_id"] for row in rows})
            return {
                "intent": intent,
                "rows": rows,
                "count": order_count,
                "query_summary": f"Found {order_count} orders for customer {customer_id}.",
            }

        if intent == "get_order_detail":
            # Intent: get_order_detail — Retrieves granular status and tracking for a specific order
            order_id = entities.get("order_id")
            if not order_id:
                return _empty_result(intent, "No order_id was provided.")
            rows = fetch_all_dicts(
                connection,
                """
                SELECT
                    o.order_id,
                    o.order_status,
                    o.payment_status,
                    o.shipping_method,
                    o.estimated_delivery_date,
                    o.actual_delivery_date,
                    o.tracking_number,
                    o.shipping_carrier,
                    p.product_name,
                    oi.quantity,
                    oi.unit_price,
                    oi.total_price,
                    oi.item_status
                FROM orders o
                JOIN order_items oi ON oi.order_id = o.order_id
                JOIN products p ON p.product_id = oi.product_id
                WHERE o.customer_id = ? AND o.order_id = ?
                ORDER BY oi.item_id ASC
                """,
                (customer_id, order_id),
            )
            if not rows:
                return _empty_result(intent, f"No order detail found for {order_id}.")
            return {
                "intent": intent,
                "rows": rows,
                "count": len(rows),
                "query_summary": f"Found {len(rows)} line items for order {order_id}.",
            }

        if intent == "check_return_eligibility":
            # Intent: check_return_eligibility — Combines order dates with return policy constraints
            base_query = """
                SELECT
                    o.order_id,
                    oi.item_id,
                    p.product_id,
                    p.product_name,
                    o.actual_delivery_date,
                    rp.return_window_days,
                    rp.refund_type,
                    rp.condition_required,
                    rp.eligible_return_reasons,
                    rp.non_returnable_if,
                    o.order_status,
                    oi.item_status
                FROM orders o
                JOIN order_items oi ON oi.order_id = o.order_id
                JOIN products p ON p.product_id = oi.product_id
                JOIN return_policies rp ON rp.product_id = p.product_id
                WHERE o.customer_id = ?
                  AND o.actual_delivery_date IS NOT NULL
            """
            params: list[Any] = [customer_id]
            if entities.get("order_id"):
                base_query += " AND o.order_id = ?"
                params.append(entities["order_id"])
            if entities.get("product_name"):
                base_query += " AND lower(p.product_name) LIKE ?"
                params.append(f"%{entities['product_name'].lower()}%")
            base_query += " ORDER BY o.actual_delivery_date DESC, oi.item_id ASC LIMIT 1"

            row = fetch_one_dict(connection, base_query, tuple(params))
            if row is None:
                return _empty_result(intent, "No eligible delivered order item matched this return check.")

            eligibility = _build_delivery_summary(row)
            return {
                "intent": intent,
                "rows": [eligibility],
                "count": 1,
                "query_summary": (
                    f"Return window for {eligibility['product_name']} on order {eligibility['order_id']} "
                    f"{'is open' if eligibility['within_return_window'] else 'has expired'}."
                ),
            }

        if intent == "check_refund_status":
            # Intent: check_refund_status — Retrieves refund transaction history
            query = """
                SELECT
                    rt.refund_id,
                    rt.order_id,
                    rt.amount,
                    rt.refund_method,
                    rt.refund_status,
                    rt.payment_reference,
                    rt.initiated_at,
                    rt.completed_at
                FROM refund_transactions rt
                WHERE rt.customer_id = ?
            """
            params: list[Any] = [customer_id]
            if entities.get("order_id"):
                query += " AND rt.order_id = ?"
                params.append(entities["order_id"])
            query += " ORDER BY rt.initiated_at DESC"

            rows = fetch_all_dicts(connection, query, tuple(params))
            return {
                "intent": intent,
                "rows": rows,
                "count": len(rows),
                "query_summary": f"Found {len(rows)} refund transactions for customer {customer_id}.",
            }

        if intent == "get_account_info":
            # Intent: get_account_info — Returns user profile, addresses, and masked payments
            profile = fetch_one_dict(
                connection,
                """
                SELECT customer_id, first_name, last_name, email, phone, loyalty_tier, total_orders, total_spent
                FROM customers
                WHERE customer_id = ?
                """,
                (customer_id,),
            )
            if profile is None:
                return _empty_result(intent, "Customer account was not found.")

            addresses = fetch_all_dicts(
                connection,
                """
                SELECT address_id, address_label, recipient_name, address_line_1, address_line_2, city, state,
                       zip_code, country, is_default_shipping, is_default_billing
                FROM customer_addresses
                WHERE customer_id = ?
                ORDER BY is_default_shipping DESC, created_at ASC
                """,
                (customer_id,),
            )
            payment_methods = fetch_all_dicts(
                connection,
                """
                SELECT payment_method_id, method_type, card_brand, card_last4, is_default, is_active
                FROM payment_methods
                WHERE customer_id = ?
                ORDER BY is_default DESC, created_at ASC
                """,
                (customer_id,),
            )
            for method in payment_methods:
                method["card_last4"] = _mask_last4(method.get("card_last4"))

            return {
                "intent": intent,
                "rows": [{"profile": profile, "addresses": addresses, "payment_methods": payment_methods}],
                "count": 1,
                "query_summary": f"Loaded account profile, {len(addresses)} addresses, and {len(payment_methods)} payment methods.",
            }

        if intent == "get_catalog":
            # Intent: get_catalog — Returns all active products with name, brand, price, stock, category
            rows = fetch_all_dicts(
                connection,
                """
                SELECT
                    p.product_name,
                    p.brand,
                    p.price,
                    p.stock_status,
                    p.discount_percent,
                    c.name AS category
                FROM products p
                JOIN categories c ON c.category_id = p.category_id
                WHERE p.is_active = 1
                ORDER BY c.name, p.product_name
                """,
                (),
            )
            return {
                "intent": intent,
                "rows": rows,
                "count": len(rows),
                "query_summary": f"Found {len(rows)} active products across all categories.",
            }

        return _empty_result(intent, f"No SQL handler is defined for intent {intent}.")
    finally:
        # Ensures the database connection is closed safely even if a runtime exception or malformed SQL query occurs.
        close_database(connection)
