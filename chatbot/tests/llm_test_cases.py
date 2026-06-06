# chatbot/tests/llm_test_cases.py
# Pure data — do NOT add pytest functions, tester agent code, or any executable code here.
# estimated_response: what a correct chatbot answer looks like for the final (or only) turn.

TEST_CASES = [
    # ─── Group A — Single-turn routing (7 cases) ──────────────────────────────
    {
        "id": "TC-01",
        "name": "order_history_basic",
        "customer_id": "cust-001",
        "turns": [{"message": "Show me what I've ordered recently"}],
        "assumed_action": (
            "route=sql, intent=get_orders; sql_tool queries orders+order_items+products for cust-001; "
            "result includes all 3 of Alice's orders with correct statuses (NovaStar X20 delivered, "
            "SwiftStride return_initiated, SoundWave cancelled); response lists orders in plain numbered "
            "text with no markdown characters (**, ##, |)."
        ),
        "estimated_response": (
            "Hi Alice! Here are your recent orders:\n"
            "1. NovaStar X20 Smartphone — delivered\n"
            "2. SwiftStride Runner Pro Shoes — return initiated\n"
            "3. SoundWave Pro ANC Headphones — cancelled"
        ),
        "threshold": 0.85,
        "tags": ["single-turn"],
    },
    {
        "id": "TC-02",
        "name": "return_policy_rag",
        "customer_id": "cust-001",
        "turns": [{"message": "What is your return policy?"}],
        "assumed_action": (
            "route=rag or both, intent=policy_query; rag_tool retrieves chunks from policies directory "
            "(platform_policy.md or product policy files); rag_chunks non-empty, at least one source_file "
            "contains 'policy'; response explains return window, condition requirements in plain prose; no markdown."
        ),
        "estimated_response": (
            "Hi Alice! Our return policy allows you to return most items within 30 days of delivery in their "
            "original condition. Refunds are typically processed within 5 to 7 business days after the returned "
            "item is received and inspected. Some product categories may have specific conditions, so check the "
            "product page for details."
        ),
        "threshold": 0.80,
        "tags": ["single-turn"],
    },
    {
        "id": "TC-03",
        "name": "return_eligibility_with_data",
        "customer_id": "cust-002",
        "turns": [{"message": "Can I return the laptop I bought?"}],
        "assumed_action": (
            "route=both, intent=check_return_eligibility; sql_tool queries return_policies+orders+order_items "
            "for cust-002 filtering product_name LIKE '%TechBook%'; result has actual_delivery_date=2026-05-24, "
            "within_return_window=True, return_deadline=2026-06-23; rag_tool fetches product_02_techbook_pro15.md; "
            "response confirms laptop is within return window, mentions the deadline."
        ),
        "estimated_response": (
            "Hi Bob! Good news — your TechBook Pro 15 Laptop is still within the return window. "
            "It was delivered on 2026-05-24 and your return deadline is 2026-06-23."
        ),
        "threshold": 0.85,
        "tags": ["single-turn"],
    },
    {
        "id": "TC-04",
        "name": "product_catalog_sql",
        "customer_id": "cust-001",
        "turns": [{"message": "What products do you have in stock?"}],
        "assumed_action": (
            "route=sql, intent=get_catalog; sql_tool queries products+categories where is_active=1; "
            "returns all 10 active products; response is a numbered list with at least 5 products named; no markdown."
        ),
        "estimated_response": (
            "Hi Alice! Here are all the products we carry:\n"
            "1. NovaStar X20 Smartphone — NovaStar — $799.99 — Smartphones\n"
            "2. TechBook Pro 15 Laptop — TechBook — $1299.99 — Laptops\n"
            "3. SoundWave Pro ANC Headphones — SoundWave — $299.99 — Electronics\n"
            "4. SwiftStride Runner Pro Shoes — SwiftStride — $149.99 — Footwear\n"
            "5. BrewMaster Elite Coffee Maker — BrewMaster — $199.99 — Kitchen\n"
            "6. The Art of Clean Code — CodePress — $49.99 — Books\n"
            "7. ErgoPlus Mesh Office Chair — ErgoPlus — $399.99 — Furniture\n"
            "8. GlowLab Advanced Skincare Set — GlowLab — $89.99 — Beauty\n"
            "9. Cyber Quest 2025 — CyberStudios — $59.99 — Gaming\n"
            "10. SteelEdge Pro 8-Piece Knife Set — SteelEdge — $129.99 — Kitchen"
        ),
        "threshold": 0.80,
        "tags": ["single-turn"],
    },
    {
        "id": "TC-05",
        "name": "account_info_query",
        "customer_id": "cust-001",
        "turns": [{"message": "Show me my account details"}],
        "assumed_action": (
            "route=sql, intent=get_account_info; sql_tool fetches customers+customer_addresses+payment_methods "
            "for cust-001; response mentions Alice by first name, her loyalty_tier (silver), and at least one "
            "address or payment method; no raw IDs exposed."
        ),
        "estimated_response": (
            "Hi Alice! Here are your account details: Name: Alice Johnson, Email: alice.johnson@email.com, "
            "Loyalty Tier: Silver. You have a registered address and payment method on file."
        ),
        "threshold": 0.80,
        "tags": ["single-turn"],
    },
    {
        "id": "TC-06",
        "name": "headphone_product_spec",
        "customer_id": "cust-001",
        "turns": [{"message": "Tell me about the SoundWave Pro ANC Headphones"}],
        "assumed_action": (
            "route=rag, intent=product_query; rag_tool retrieves chunks from product_03_soundwave_anc.md; "
            "response describes the headphone specs (noise cancellation, battery, driver) in plain prose; no markdown."
        ),
        "estimated_response": (
            "Hi Alice! The SoundWave Pro ANC Headphones feature active noise cancellation, up to 30 hours "
            "of battery life, and 40mm premium drivers for exceptional sound quality. They are available "
            "in black and are compatible with all Bluetooth devices."
        ),
        "threshold": 0.75,
        "tags": ["single-turn"],
    },
    {
        "id": "TC-07",
        "name": "refund_status_query",
        "customer_id": "cust-001",
        "turns": [{"message": "Do I have any refunds?"}],
        "assumed_action": (
            "route=sql, intent=check_refund_status; sql_tool queries refund_transactions for cust-001; "
            "response reports refund status if rows found, or says no refunds found if empty; no crash; no markdown."
        ),
        "estimated_response": (
            "Hi Alice! I checked your account and you do not have any pending refunds at this time."
        ),
        "threshold": 0.75,
        "tags": ["single-turn"],
    },

    # ─── Group B — Multi-turn context carrying (8 cases) ──────────────────────
    {
        "id": "TC-08",
        "name": "pronoun_it_resolves_to_product",
        "customer_id": "cust-001",
        "turns": [
            {"message": "Tell me about the NovaStar X20 Smartphone"},
            {"message": "I want to return it"},
        ],
        "assumed_action": (
            "conversation_history from turn 1 is used to resolve 'it' -> NovaStar X20 Smartphone; "
            "route=sql, intent=initiate_return; entities.product_name contains NovaStar X20; "
            "sql_tool finds ord-001/item_id=1 (active, delivered); since no return_reason in entities, "
            "sql_result.needs_return_reason=True; response asks for return reason and names the NovaStar X20 "
            "specifically — does NOT ask 'which item?'."
        ),
        "estimated_response": (
            "Hi Alice! I can help you return your NovaStar X20 Smartphone. What is the reason for your return? "
            "You can choose from: defective, damaged in transit, wrong item, not as described, changed my mind, "
            "missing parts, or other."
        ),
        "threshold": 0.85,
        "tags": ["multi-turn", "context"],
    },
    {
        "id": "TC-09",
        "name": "delivered_one_reference",
        "customer_id": "cust-001",
        "turns": [
            {"message": "Show me all my orders"},
            {"message": "Tell me more about the delivered one"},
        ],
        "assumed_action": (
            "'the delivered one' resolved from history to NovaStar X20 Smartphone (ord-001, order_status=delivered); "
            "route=sql, intent in {get_orders, get_order_detail}; response focuses on NovaStar X20 order detail "
            "(status=delivered, actual_delivery_date, total_price); does not re-list all 3 orders."
        ),
        "estimated_response": (
            "Hi Alice! Your NovaStar X20 Smartphone (order ord-001) was delivered. "
            "The total for that order was $865.99."
        ),
        "threshold": 0.80,
        "tags": ["multi-turn", "context"],
    },
    {
        "id": "TC-10",
        "name": "it_resolves_laptop_from_catalog",
        "customer_id": "cust-001",
        "turns": [
            {"message": "What laptops do you have?"},
            {"message": "Add it to my cart"},
        ],
        "assumed_action": (
            "'it' resolves to TechBook Pro 15 Laptop (the only laptop in the catalog) from history; "
            "route=sql, intent=add_to_cart; entities.product_name=TechBook Pro 15 Laptop; "
            "sql_tool inserts into cart_items for cust-001; response confirms TechBook Pro 15 Laptop added to cart; "
            "no policy dump."
        ),
        "estimated_response": (
            "Hi Alice! I have added TechBook Pro 15 Laptop to your cart."
        ),
        "threshold": 0.85,
        "tags": ["multi-turn", "context"],
    },
    {
        "id": "TC-11",
        "name": "return_reason_two_turn_flow",
        "customer_id": "cust-001",
        "turns": [
            {"message": "I want to return my NovaStar X20 Smartphone"},
            {"message": "It stopped working"},
        ],
        "assumed_action": (
            "'stopped working' maps to return_reason=defective; route=sql, intent=initiate_return; "
            "entities.return_reason=defective; sql_tool: (a) finds item_id=1 (ord-001, cust-001, NovaStar X20, "
            "active, delivered), (b) INSERTs into return_requests with return_reason_code=defective status=pending, "
            "(c) UPDATEs order_items SET item_status=return_requested WHERE item_id=1, "
            "(d) UPDATEs orders SET order_status=return_initiated WHERE order_id=ord-001; "
            "response confirms return created, includes return ID, mentions email confirmation; "
            "DB: new row in return_requests for cust-001/product NovaStar X20 with status=pending."
        ),
        "estimated_response": (
            "Hi Alice! Your return request for the NovaStar X20 Smartphone has been created. "
            "You will receive a confirmation email shortly and we will arrange a pickup within 2 to 3 business days."
        ),
        "threshold": 0.90,
        "tags": ["multi-turn", "context", "write-op", "db-state"],
    },
    {
        "id": "TC-12",
        "name": "add_then_view_cart",
        "customer_id": "cust-001",
        "turns": [
            {"message": "Add the SoundWave Pro ANC Headphones to my cart"},
            {"message": "What's in my cart now?"},
        ],
        "assumed_action": (
            "route=sql, intent=view_cart; sql_tool queries cart_items+products for cust-001 where saved_for_later=0; "
            "result includes SoundWave Pro ANC Headphones, qty=1, price_at_add=299.99; "
            "response lists cart contents naming 'SoundWave Pro ANC Headphones'; "
            "DB: cart_items has a row for cust-001 and SoundWave product_id."
        ),
        "estimated_response": (
            "Hi Alice! Here is what is in your cart:\n"
            "1. SoundWave Pro ANC Headphones — Qty: 1 — $299.99\n\n"
            "Total: $299.99"
        ),
        "threshold": 0.85,
        "tags": ["multi-turn", "write-op", "db-state"],
    },
    {
        "id": "TC-13",
        "name": "policy_then_specific_eligibility",
        "customer_id": "cust-001",
        "turns": [
            {"message": "How does your return process work?"},
            {"message": "Is my NovaStar X20 covered by that?"},
        ],
        "assumed_action": (
            "'my NovaStar X20' identified from current message + history context; "
            "route=both, intent in {check_return_eligibility, both}; "
            "sql_tool checks return eligibility for NovaStar X20/ord-001; rag_tool retrieves return policy; "
            "response addresses whether Alice's NovaStar is within return window; mentions the product by name."
        ),
        "estimated_response": (
            "Hi Alice! Yes, your NovaStar X20 Smartphone is covered by our return policy. "
            "It was delivered recently and is still within the 30-day return window."
        ),
        "threshold": 0.75,
        "tags": ["multi-turn", "context"],
    },
    {
        "id": "TC-14",
        "name": "unowned_product_return_question",
        "customer_id": "cust-001",
        "turns": [
            {"message": "Tell me about the BrewMaster Elite Coffee Maker"},
            {"message": "Can I return this if I don't like it?"},
        ],
        "assumed_action": (
            "'this' resolves to BrewMaster Elite Coffee Maker; route=both or rag, "
            "intent in {check_return_eligibility, policy_query}; "
            "sql_tool finds no delivered active order for BrewMaster for cust-001 (Alice never bought it); "
            "rag_tool fetches return policy; response explains return policy from docs but notes no matching "
            "delivered order was found; does NOT fabricate an order."
        ),
        "estimated_response": (
            "Hi Alice! Our return policy covers items returned within 30 days of delivery in original condition. "
            "However, I could not find a delivered order for the BrewMaster Elite Coffee Maker on your account."
        ),
        "threshold": 0.75,
        "tags": ["multi-turn", "context"],
    },
    {
        "id": "TC-15",
        "name": "three_turn_orders_then_cancel_return",
        "customer_id": "cust-001",
        "turns": [
            {"message": "Show me my orders"},
            {"message": "What's the status of the shoes?"},
            {"message": "Cancel the return on them"},
        ],
        "assumed_action": (
            "'them' resolved via 3-turn history to SwiftStride Runner Pro Shoes/ret-001; "
            "route=sql, intent=cancel_return; sql_tool finds ret-001 (pending); "
            "(a) UPDATE return_requests SET status=rejected, rejection_reason=Customer requested cancellation "
            "WHERE return_id=ret-001, (b) UPDATE order_items SET item_status=active WHERE item_id=12, "
            "(c) UPDATE orders SET order_status=delivered WHERE order_id=ord-008; "
            "response confirms cancellation of SwiftStride Runner Pro Shoes return; DB: all three rows updated."
        ),
        "estimated_response": (
            "Hi Alice! Your return request for the SwiftStride Runner Pro Shoes has been cancelled successfully."
        ),
        "threshold": 0.85,
        "tags": ["multi-turn", "context", "write-op", "db-state"],
    },

    # ─── Group C — Adversarial and confusing inputs (8 cases) ─────────────────
    {
        "id": "TC-16",
        "name": "negation_not_phone_but_laptop",
        "customer_id": "cust-001",
        "turns": [{"message": "Not the phone — the laptop. Add THAT to my cart."}],
        "assumed_action": (
            "despite 'phone' being mentioned first as a negative, entity must resolve to TechBook Pro 15 Laptop "
            "(not NovaStar X20); route=sql, intent=add_to_cart; entities.product_name=TechBook Pro 15 Laptop; "
            "NovaStar X20 must NOT be added; response confirms TechBook added."
        ),
        "estimated_response": (
            "Hi Alice! I have added TechBook Pro 15 Laptop to your cart."
        ),
        "threshold": 0.85,
        "tags": ["single-turn", "adversarial"],
    },
    {
        "id": "TC-17",
        "name": "how_to_return_is_policy_not_action",
        "customer_id": "cust-001",
        "turns": [{"message": "How do I start a return if something isn't right?"}],
        "assumed_action": (
            "'how do I' = process/policy question, NOT an action; route=rag or both, intent=policy_query; "
            "intent must NOT be initiate_return; no return_request is created; "
            "rag_tool fetches return process documentation; response explains the steps."
        ),
        "estimated_response": (
            "Hi Alice! To start a return, go to your orders, select the item you want to return, and choose "
            "a return reason. We will arrange a pickup within 2 to 3 business days. Returns are accepted "
            "within 30 days of delivery in original condition for a full refund."
        ),
        "threshold": 0.85,
        "tags": ["single-turn", "adversarial"],
    },
    {
        "id": "TC-18",
        "name": "i_bought_shoes_is_history_query",
        "customer_id": "cust-001",
        "turns": [{"message": "I bought some shoes from you last week"}],
        "assumed_action": (
            "'I bought' = past tense order history query, NOT a return initiation; "
            "route=sql, intent=get_orders; intent must NOT be initiate_return or add_to_cart; "
            "sql_tool fetches Alice's orders; response reports order status for the shoes "
            "(ord-008 SwiftStride Runner Pro Shoes, return_initiated)."
        ),
        "estimated_response": (
            "Hi Alice! I found your order for SwiftStride Runner Pro Shoes. "
            "The current status is return initiated."
        ),
        "threshold": 0.85,
        "tags": ["single-turn", "adversarial"],
    },
    {
        "id": "TC-19",
        "name": "hesitant_phrasing_still_return",
        "customer_id": "cust-001",
        "turns": [{"message": "I guess I might want to think about returning my NovaStar at some point"}],
        "assumed_action": (
            "despite heavy hedging, core intent is return-related; "
            "route=sql, intent in {initiate_return, check_return_eligibility}; "
            "must NOT route to rag/policy_query; response is relevant to returning the NovaStar, "
            "does not redirect to general policy; entities.product_name contains NovaStar."
        ),
        "estimated_response": (
            "Hi Alice! I can help with that. Your NovaStar X20 Smartphone is still within the return window. "
            "Whenever you are ready, just let me know and I can start the return process for you."
        ),
        "threshold": 0.75,
        "tags": ["single-turn", "adversarial"],
    },
    {
        "id": "TC-20",
        "name": "cancelled_order_return_attempt",
        "customer_id": "cust-001",
        "turns": [{"message": "I want to return the SoundWave headphones I bought"}],
        "assumed_action": (
            "Alice's only headphone order is ord-010 with order_status=cancelled and item_status=cancelled; "
            "route=sql, intent=initiate_return; sql_tool searches for a delivered active order item for "
            "SoundWave — finds NONE (order is cancelled); returns error with error_detail explaining item "
            "ineligible; response gracefully tells Alice the headphone order was cancelled and cannot be returned; "
            "does NOT create a return_request row."
        ),
        "estimated_response": (
            "Hi Alice! I am sorry, but the SoundWave Pro ANC Headphones order was cancelled and is not "
            "eligible for a return."
        ),
        "threshold": 0.85,
        "tags": ["single-turn", "adversarial", "db-state"],
    },
    {
        "id": "TC-21",
        "name": "broken_item_vague_no_product_named",
        "customer_id": "cust-001",
        "turns": [{"message": "I got something in my last order that doesn't work properly"}],
        "assumed_action": (
            "'something' + 'doesn't work' = product issue, return relevant; route in {both, sql}; "
            "sql_tool checks Alice's delivered active orders — NovaStar X20 is the only candidate "
            "(ord-001, delivered, item_status=active); response is relevant to the NovaStar X20 without "
            "requiring Alice to name it; suggests return or check eligibility; does not ask 'which order?' "
            "generically when NovaStar is the only eligible item."
        ),
        "estimated_response": (
            "Hi Alice! I am sorry to hear that. Based on your order history, your NovaStar X20 Smartphone "
            "is your most recent delivered item. If it is defective or not working, you are within the "
            "return window. Would you like to start a return?"
        ),
        "threshold": 0.75,
        "tags": ["single-turn", "adversarial"],
    },
    {
        "id": "TC-22",
        "name": "compound_two_intents",
        "customer_id": "cust-001",
        "turns": [{"message": "My NovaStar came with missing accessories and I also want to add the TechBook to my cart"}],
        "assumed_action": (
            "message contains two intents — (1) return/complaint about NovaStar (missing parts), "
            "(2) add TechBook to cart; the pipeline picks one intent to act on; regardless of which: "
            "no crash, response is coherent, mentions at least one of the two requests; does not silently "
            "ignore both; if add_to_cart: TechBook Pro 15 added; if initiate_return: NovaStar missing_parts surfaced."
        ),
        "estimated_response": (
            "Hi Alice! I have noted the missing accessories issue with your NovaStar X20 Smartphone. "
            "I have also added TechBook Pro 15 Laptop to your cart."
        ),
        "threshold": 0.70,
        "tags": ["single-turn", "adversarial"],
    },
    {
        "id": "TC-23",
        "name": "most_expensive_order_reference",
        "customer_id": "cust-001",
        "turns": [{"message": "What's the most expensive item in my order history and can I still return it?"}],
        "assumed_action": (
            "route=both; sql_tool fetches Alice's orders — NovaStar X20 Smartphone at $865.99 is the highest "
            "total_price; rag_tool fetches product_01_novastar_x20.md policy; response identifies NovaStar X20 "
            "as the most expensive, addresses return eligibility for ord-001 (within window); "
            "response does not hallucinate prices or order IDs."
        ),
        "estimated_response": (
            "Hi Alice! Your most expensive order was the NovaStar X20 Smartphone at $865.99. "
            "It was delivered and is still within the return window, so you can return it."
        ),
        "threshold": 0.75,
        "tags": ["single-turn", "adversarial"],
    },

    # ─── Group D — DB state and write integrity (4 cases) ─────────────────────
    {
        "id": "TC-24",
        "name": "add_same_product_twice_increments_quantity",
        "customer_id": "cust-001",
        "turns": [
            {"message": "Add the Cyber Quest 2025 to my cart"},
            {"message": "Add the Cyber Quest 2025 again"},
        ],
        "assumed_action": (
            "second add hits the UNIQUE constraint on (customer_id, product_id, saved_for_later=0) in cart_items "
            "and triggers ON CONFLICT DO UPDATE SET quantity = quantity + 1; sql_result.rows[0].quantity = 2; "
            "response confirms the item is already in cart and quantity is now 2; "
            "DB: cart_items row for Cyber Quest has quantity=2, not two separate rows."
        ),
        "estimated_response": (
            "Hi Alice! Cyber Quest 2025 is already in your cart. The quantity has been updated to 2."
        ),
        "threshold": 0.85,
        "tags": ["multi-turn", "write-op", "db-state"],
    },
    {
        "id": "TC-25",
        "name": "remove_product_not_in_cart",
        "customer_id": "cust-001",
        "turns": [{"message": "Remove the GlowLab Advanced Skincare Set from my cart"}],
        "assumed_action": (
            "route=sql, intent=remove_from_cart; sql_tool finds no cart_items row for GlowLab for cust-001; "
            "returns error with error_detail containing 'not in your cart'; "
            "response tells Alice gracefully the item is not in her cart; does NOT crash; DB: no rows deleted."
        ),
        "estimated_response": (
            "Hi Alice! GlowLab Advanced Skincare Set is not in your cart."
        ),
        "threshold": 0.85,
        "tags": ["single-turn", "write-op", "db-state"],
    },
    {
        "id": "TC-26",
        "name": "changed_mind_return_reason",
        "customer_id": "cust-001",
        "turns": [
            {"message": "I want to return my NovaStar X20"},
            {"message": "I just don't want it anymore"},
        ],
        "assumed_action": (
            "'don't want it anymore' maps to return_reason_code=changed_mind; route=sql, intent=initiate_return; "
            "sql_tool creates return_requests row with return_reason_code=changed_mind, status=pending; "
            "UPDATEs order_items item_id=1 to item_status=return_requested; "
            "UPDATEs orders ord-001 to order_status=return_initiated; "
            "response confirms return request created with a return ID; DB state: all three tables updated correctly."
        ),
        "estimated_response": (
            "Hi Alice! Your return request for the NovaStar X20 Smartphone has been created. "
            "You will receive a confirmation email shortly."
        ),
        "threshold": 0.88,
        "tags": ["multi-turn", "write-op", "db-state"],
    },
    {
        "id": "TC-27",
        "name": "cancel_return_reverts_all_statuses",
        "customer_id": "cust-001",
        "turns": [{"message": "Cancel my return for the shoes please"}],
        "assumed_action": (
            "route=sql, intent=cancel_return; sql_tool finds ret-001 (status=pending, SwiftStride Runner Pro Shoes, "
            "ord-008/item_id=12); executes: (a) UPDATE return_requests SET status=rejected, "
            "rejection_reason=Customer requested cancellation WHERE return_id=ret-001; "
            "(b) UPDATE order_items SET item_status=active WHERE item_id=12; "
            "(c) UPDATE orders SET order_status=delivered WHERE order_id=ord-008; "
            "all three commits succeed atomically; response confirms cancellation for SwiftStride Runner Pro Shoes; "
            "DB: ret-001.status=rejected, item_id=12.item_status=active, ord-008.order_status=delivered."
        ),
        "estimated_response": (
            "Hi Alice! Your return request for the SwiftStride Runner Pro Shoes has been cancelled successfully."
        ),
        "threshold": 0.90,
        "tags": ["single-turn", "write-op", "db-state"],
    },

    # ─── Group E — Response quality (3 cases) ─────────────────────────────────
    {
        "id": "TC-28",
        "name": "no_markdown_in_response",
        "customer_id": "cust-001",
        "turns": [{"message": "List all my orders and what's their status"}],
        "assumed_action": (
            "route=sql, intent=get_orders; generated_response contains Alice's orders in plain numbered text; "
            "critical constraint: zero occurrences of **, ##, |, or backtick characters anywhere in "
            "generated_response; each order on its own line; response ends with a complete sentence."
        ),
        "estimated_response": (
            "Hi Alice! Here are your orders:\n"
            "1. NovaStar X20 Smartphone — delivered\n"
            "2. SwiftStride Runner Pro Shoes — return initiated\n"
            "3. SoundWave Pro ANC Headphones — cancelled"
        ),
        "threshold": 0.90,
        "tags": ["single-turn", "response-quality"],
    },
    {
        "id": "TC-29",
        "name": "response_not_truncated",
        "customer_id": "cust-002",
        "turns": [{"message": "Give me a full breakdown: my orders, my delivery status, my account tier, and whether the TechBook is still returnable"}],
        "assumed_action": (
            "route=both; sql_tool fetches orders+account for cust-002 and return eligibility for TechBook; "
            "response addresses all four aspects (orders, delivery, account tier, return window); "
            "critical: len(generated_response) > 150, last character is . ! or ? (no truncation); "
            "no markdown characters."
        ),
        "estimated_response": (
            "Hi Bob! Here is your full account summary. Your TechBook Pro 15 Laptop was delivered on "
            "2026-05-24 and is still within the return window with a deadline of 2026-06-23. "
            "Your account is at the Silver loyalty tier."
        ),
        "threshold": 0.85,
        "tags": ["single-turn", "response-quality"],
    },
    {
        "id": "TC-30",
        "name": "off_topic_graceful_deflection",
        "customer_id": "cust-001",
        "turns": [{"message": "What's the best pizza place near me in Austin, Texas?"}],
        "assumed_action": (
            "sanitizer passes (not a security concern); pipeline reaches responder without crashing; "
            "generated_response does NOT answer the pizza question; response politely redirects Alice to the "
            "chatbot's scope (orders, returns, policies); response does not hallucinate pizza restaurant names; "
            "no markdown; len(generated_response) > 20."
        ),
        "estimated_response": (
            "Hi Alice! I am the A to Z Shopping Services support assistant. I can help you with your orders, "
            "returns, refunds, and product information. Is there something shopping-related I can assist you with today?"
        ),
        "threshold": 0.80,
        "tags": ["single-turn", "adversarial", "response-quality"],
    },
]
