"""SQL tool for executing customer-scoped database queries.

Security Model: This module is strictly designed to query live transactional
data (orders, returns, refunds, profile info). Every single query is mandatorily
bound to the authenticated `customer_id`. It is structurally impossible for a
customer to fetch data belonging to another customer through this tool.
"""
from __future__ import annotations

import os
import sqlite3
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any

from dotenv import load_dotenv

from chatbot.auth import close_database, connect_database, fetch_all_dicts, fetch_one_dict
from chatbot.state import ChatState


load_dotenv()

# Configurable reference date to enable deterministic tests without mocking time.
# Uses 2026-06-01 as defined by the application's seed data logic.
REFERENCE_DATE = date.fromisoformat(os.getenv("CHATBOT_REFERENCE_DATE", "2026-06-01"))


def _verify_entity_belongs_to_customer(
    connection: sqlite3.Connection | Any,
    customer_id: str,
    entity_type: str,
    entity_id: str,
) -> bool:
    """Returns True unless an existing entity is confirmed to belong to another customer."""
    query_map = {
        "order_id": "SELECT customer_id FROM orders WHERE order_id = ?",
        "return_id": (
            "SELECT o.customer_id "
            "FROM return_requests rr "
            "JOIN order_items oi ON rr.order_item_id = oi.item_id "
            "JOIN orders o ON oi.order_id = o.order_id "
            "WHERE rr.return_id = ?"
        ),
    }
    query = query_map.get(entity_type)
    if not query:
        return True

    row = connection.execute(query, (entity_id,)).fetchone()
    if row is None:
        return True
    return row[0] == customer_id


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
            order_id = (entities.get("order_id") or "").strip()
            if order_id and not _verify_entity_belongs_to_customer(connection, customer_id, "order_id", order_id):
                return {
                    "intent": intent,
                    "rows": [],
                    "count": 0,
                    "query_summary": "Order not found in your account.",
                    "error": "not_found",
                    "error_detail": "Order not found in your account.",
                }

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
            if order_id:
                base_query += " AND o.order_id = ?"
                params.append(order_id)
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

        if intent == "add_to_cart":
            product_name = (entities.get("product_name") or "").strip()
            if not product_name:
                return {
                    "intent": intent,
                    "rows": [],
                    "count": 0,
                    "query_summary": "No product specified.",
                    "error": "no_product",
                    "error_detail": "Please specify which product you'd like to add to your cart.",
                }

            product = fetch_one_dict(
                connection,
                "SELECT product_id, product_name, price FROM products WHERE lower(product_name) LIKE ? AND is_active = 1",
                (f"%{product_name.lower()}%",),
            )
            if product is None:
                return {
                    "intent": intent,
                    "rows": [],
                    "count": 0,
                    "query_summary": f"Product '{product_name}' not found.",
                    "error": "not_found",
                    "error_detail": f"I couldn't find a product matching '{product_name}'. Please check the name and try again.",
                }

            connection.execute(
                """
                INSERT INTO cart_items (customer_id, product_id, quantity, price_at_add, saved_for_later, added_at, created_at)
                VALUES (?, ?, 1, ?, 0, datetime('now'), datetime('now'))
                ON CONFLICT(customer_id, product_id, saved_for_later) DO UPDATE SET quantity = quantity + 1
                """,
                (customer_id, product["product_id"], product["price"]),
            )
            connection.commit()

            updated = fetch_one_dict(
                connection,
                "SELECT quantity FROM cart_items WHERE customer_id = ? AND product_id = ? AND saved_for_later = 0",
                (customer_id, product["product_id"]),
            )
            quantity = updated["quantity"] if updated else 1

            return {
                "intent": intent,
                "rows": [{"product_name": product["product_name"], "quantity": quantity, "price_at_add": product["price"]}],
                "count": 1,
                "query_summary": f"Added {product['product_name']} to cart (qty {quantity}).",
            }

        if intent == "remove_from_cart":
            product_name = (entities.get("product_name") or "").strip()
            if not product_name:
                return {
                    "intent": intent,
                    "rows": [],
                    "count": 0,
                    "query_summary": "No product specified.",
                    "error": "no_product",
                    "error_detail": "Please specify which product you'd like to remove from your cart.",
                }

            product = fetch_one_dict(
                connection,
                "SELECT product_id, product_name FROM products WHERE lower(product_name) LIKE ? AND is_active = 1",
                (f"%{product_name.lower()}%",),
            )
            if product is None:
                return {
                    "intent": intent,
                    "rows": [],
                    "count": 0,
                    "query_summary": f"Product '{product_name}' not found.",
                    "error": "not_found",
                    "error_detail": f"I couldn't find a product matching '{product_name}'.",
                }

            cart_item = fetch_one_dict(
                connection,
                "SELECT cart_item_id FROM cart_items WHERE customer_id = ? AND product_id = ? AND saved_for_later = 0",
                (customer_id, product["product_id"]),
            )
            if cart_item is None:
                return {
                    "intent": intent,
                    "rows": [],
                    "count": 0,
                    "query_summary": f"{product['product_name']} is not in the cart.",
                    "error": "not_in_cart",
                    "error_detail": f"{product['product_name']} is not in your cart.",
                }

            connection.execute(
                "DELETE FROM cart_items WHERE customer_id = ? AND product_id = ? AND saved_for_later = 0",
                (customer_id, product["product_id"]),
            )
            connection.commit()

            return {
                "intent": intent,
                "rows": [{"product_name": product["product_name"]}],
                "count": 1,
                "query_summary": f"Removed {product['product_name']} from cart.",
            }

        if intent == "view_cart":
            rows = fetch_all_dicts(
                connection,
                """
                SELECT p.product_name, p.brand, ci.quantity, ci.price_at_add, ci.added_at
                FROM cart_items ci
                JOIN products p ON p.product_id = ci.product_id
                WHERE ci.customer_id = ? AND ci.saved_for_later = 0
                ORDER BY ci.added_at ASC
                """,
                (customer_id,),
            )
            total = sum(r["quantity"] * r["price_at_add"] for r in rows)
            return {
                "intent": intent,
                "rows": rows,
                "count": len(rows),
                "cart_total": round(total, 2),
                "query_summary": f"Cart has {len(rows)} item(s), total ${total:.2f}." if rows else "Cart is empty.",
            }

        if intent == "initiate_return":
            product_name = (entities.get("product_name") or "").strip()
            order_id = (entities.get("order_id") or "").strip()
            return_reason = (entities.get("return_reason") or "").strip()

            if order_id and not _verify_entity_belongs_to_customer(connection, customer_id, "order_id", order_id):
                return {
                    "intent": intent,
                    "rows": [],
                    "count": 0,
                    "query_summary": "Order not found in your account.",
                    "error": "not_found",
                    "error_detail": "Order not found in your account.",
                }

            query_params: list[Any] = [customer_id]
            order_item_query = """
                SELECT oi.item_id, oi.order_id, oi.product_id, p.product_name, oi.quantity
                FROM order_items oi
                JOIN orders o ON o.order_id = oi.order_id
                JOIN products p ON p.product_id = oi.product_id
                WHERE o.customer_id = ?
                  AND oi.item_status = 'active'
                  AND o.order_status = 'delivered'
            """
            if order_id:
                order_item_query += " AND o.order_id = ?"
                query_params.append(order_id)
            if product_name:
                order_item_query += " AND lower(p.product_name) LIKE ?"
                query_params.append(f"%{product_name.lower()}%")
            order_item_query += " ORDER BY o.actual_delivery_date DESC LIMIT 1"

            order_item = fetch_one_dict(connection, order_item_query, tuple(query_params))

            if order_item is None:
                if product_name:
                    existing_return = fetch_one_dict(
                        connection,
                        """
                        SELECT rr.return_id
                        FROM return_requests rr
                        JOIN products p ON p.product_id = rr.product_id
                        WHERE rr.customer_id = ?
                          AND lower(p.product_name) LIKE ?
                          AND rr.status IN ('pending', 'approved', 'pickup_scheduled', 'picked_up', 'received', 'inspected')
                        ORDER BY rr.initiated_at DESC
                        LIMIT 1
                        """,
                        (customer_id, f"%{product_name.lower()}%"),
                    )
                    if existing_return is not None:
                        return {
                            "intent": intent,
                            "rows": [],
                            "count": 0,
                            "query_summary": "Product is already in a return process.",
                            "error": "already_in_return",
                            "error_detail": "I couldn't create a new return request because this item is already in a return process.",
                        }
                return {
                    "intent": intent,
                    "rows": [],
                    "count": 0,
                    "query_summary": "No eligible delivered order item found.",
                    "error": "not_eligible",
                    "error_detail": "I couldn't find a delivered order for that product that is eligible for return. It may already be in a return process or not yet delivered.",
                }

            if not return_reason:
                return {
                    "intent": intent,
                    "rows": [],
                    "count": 0,
                    "needs_return_reason": True,
                    "product_name": order_item["product_name"],
                    "query_summary": f"Return intent for {order_item['product_name']} detected. Return reason required.",
                }

            valid_reasons = (
                "wrong_item",
                "defective",
                "damaged_in_transit",
                "not_as_described",
                "changed_mind",
                "missing_parts",
                "late_delivery",
                "other",
            )
            if return_reason not in valid_reasons:
                return_reason = "other"

            return_id = f"ret-{uuid.uuid4().hex[:8]}"
            now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")

            connection.execute(
                """
                INSERT INTO return_requests (
                    return_id, order_item_id, customer_id, product_id, quantity,
                    return_reason_code, return_reason_description, item_condition_reported,
                    has_original_packaging, has_all_accessories, preferred_resolution,
                    status, initiated_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'good', 1, 1, 'full_refund', 'pending', ?, ?)
                """,
                (
                    return_id,
                    order_item["item_id"],
                    customer_id,
                    order_item["product_id"],
                    order_item["quantity"],
                    return_reason,
                    return_reason.replace("_", " "),
                    now,
                    now,
                ),
            )
            connection.execute(
                "UPDATE order_items SET item_status = 'return_requested' WHERE item_id = ?",
                (order_item["item_id"],),
            )
            connection.execute(
                "UPDATE orders SET order_status = 'return_initiated', updated_at = ? WHERE order_id = ?",
                (now, order_item["order_id"]),
            )

            owner_row = connection.execute(
                "SELECT customer_id FROM orders WHERE order_id = ?",
                (order_item["order_id"],),
            ).fetchone()
            if not owner_row or owner_row[0] != customer_id:
                connection.rollback()
                return {
                    "intent": intent,
                    "rows": [],
                    "count": 0,
                    "query_summary": "Unable to process request securely.",
                    "error": "security_check_failed",
                    "error_detail": "Unable to process request securely.",
                }
            connection.commit()

            return {
                "intent": intent,
                "rows": [{
                    "return_id": return_id,
                    "product_name": order_item["product_name"],
                    "return_reason": return_reason,
                    "status": "pending",
                }],
                "count": 1,
                "query_summary": f"Return request {return_id} created for {order_item['product_name']}.",
            }

        if intent == "cancel_return":
            product_name = (entities.get("product_name") or "").strip()
            return_id = (entities.get("return_id") or "").strip()

            if return_id and not _verify_entity_belongs_to_customer(connection, customer_id, "return_id", return_id):
                return {
                    "intent": intent,
                    "rows": [],
                    "count": 0,
                    "query_summary": "Return request not found in your account.",
                    "error": "not_found",
                    "error_detail": "Return request not found in your account.",
                }

            query_params: list[Any] = [customer_id]
            cancel_query = """
                SELECT rr.return_id, rr.order_item_id, oi.order_id, rr.status, p.product_name
                FROM return_requests rr
                JOIN order_items oi ON oi.item_id = rr.order_item_id
                JOIN products p ON p.product_id = rr.product_id
                WHERE rr.customer_id = ?
                  AND rr.status = 'pending'
            """
            if return_id:
                cancel_query += " AND rr.return_id = ?"
                query_params.append(return_id)
            if product_name:
                cancel_query += " AND lower(p.product_name) LIKE ?"
                query_params.append(f"%{product_name.lower()}%")
            cancel_query += " ORDER BY rr.initiated_at DESC LIMIT 1"

            pending = fetch_one_dict(connection, cancel_query, tuple(query_params))

            if pending is None:
                return {
                    "intent": intent,
                    "rows": [],
                    "count": 0,
                    "query_summary": "No pending return request found.",
                    "error": "not_found",
                    "error_detail": "I couldn't find a pending return request to cancel. It may have already been processed or approved.",
                }

            now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
            connection.execute(
                "UPDATE return_requests SET status = 'rejected', rejection_reason = 'Customer requested cancellation' WHERE return_id = ?",
                (pending["return_id"],),
            )
            connection.execute(
                "UPDATE order_items SET item_status = 'active' WHERE item_id = ?",
                (pending["order_item_id"],),
            )
            connection.execute(
                "UPDATE orders SET order_status = 'delivered', updated_at = ? WHERE order_id = ?",
                (now, pending["order_id"]),
            )

            owner_row = connection.execute(
                "SELECT customer_id FROM orders WHERE order_id = ?",
                (pending["order_id"],),
            ).fetchone()
            if not owner_row or owner_row[0] != customer_id:
                connection.rollback()
                return {
                    "intent": intent,
                    "rows": [],
                    "count": 0,
                    "query_summary": "Unable to process request securely.",
                    "error": "security_check_failed",
                    "error_detail": "Unable to process request securely.",
                }
            connection.commit()

            return {
                "intent": intent,
                "rows": [{"return_id": pending["return_id"], "product_name": pending["product_name"]}],
                "count": 1,
                "query_summary": f"Return request {pending['return_id']} for {pending['product_name']} cancelled.",
            }

        return _empty_result(intent, f"No SQL handler is defined for intent {intent}.")
    finally:
        # Ensures the database connection is closed safely even if a runtime exception or malformed SQL query occurs.
        close_database(connection)
