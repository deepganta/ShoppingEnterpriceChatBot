# A to Z Shopping Services Support Chatbot — Project Overview

> This document is the living reference for the current tracked codebase. It explains what the project does, how the pipeline is wired, what data exists locally, which files matter, and what work is complete versus still ahead.

---

> **Built with AI-assisted development.**
> This entire project — architecture, backend, pipeline, safety guardrails, deployment, and documentation — was built using vibe coding: directing AI agents to plan, write, review, and deploy every component.
> **Claude** (Anthropic) served as the AI Manager and primary Developer throughout the project.
> **Codex** (OpenAI) contributed as a supporting developer on selected tasks.

---

**Company:** A to Z Shopping Services  
**Product:** Customer support chatbot for orders, returns, refunds, product questions, and policy guidance  
**Primary local entrypoint:** `uvicorn chatbot.api:app --reload --port 8000`

---

## 1. What We Are Building

**A to Z Shopping Services** is an e-commerce marketplace with a customer-facing chatbot that combines:

- live customer/order/product data from SQLite or Azure SQL
- policy retrieval from markdown documents via RAG
- LLM routing and response generation
- multi-turn conversation memory for pronoun and reference resolution

The chatbot currently supports the following customer actions:

| Customer Action | What the Chatbot Does |
|---|---|
| Log in | Authenticates the customer and loads their account context |
| "Show me my orders" | Queries customer-scoped order history from the database |
| "Tell me more about order ord-001" | Returns order-level detail for a specific order |
| "What products do you sell?" | Returns the active product catalog from the database |
| "Add this to my cart" / "I want to buy X" | Adds the matching product to `cart_items` |
| "Remove X from my cart" | Removes the matching product from `cart_items` |
| "What's in my cart?" | Returns cart contents and cart total |
| "Can I return my laptop?" | Combines order data and return-policy context to check eligibility |
| "I want to return my NovaStar" -> "It stopped working" | Uses multi-turn history to collect the return reason, create a `return_requests` row, and update related order/item statuses |
| "Cancel my return for the shoes" | Cancels a pending return request and reverts order/item statuses |
| "Do I have any refunds?" | Checks `refund_transactions` for the authenticated customer |
| "Tell me about the SoundWave headphones" | Retrieves product-policy/spec content via RAG |
| "What is your return policy?" | Retrieves platform or product policy guidance via RAG |
| "How do I buy something?" | Gives a purchase-process support answer instead of directly placing an order |

The chatbot is multi-turn. The frontend keeps `conversationHistory[]` in memory, the API forwards it as `history`, and the LangGraph state stores it as `conversation_history`. That allows the judge and responder to resolve references such as `it`, `this`, `that`, and phrases like `the delivered one`.

---

## 2. System Architecture

```text
Customer (browser)
  |
  v
frontend/index.html + frontend/chat.js + frontend/style.css
  |
  v
FastAPI
  - POST /auth/login
  - POST /chat
  |
  v
LangGraph pipeline
  sanitizer_node
    -> auth_guard_node
      -> judge_node
        -> sql_tool
        -> rag_tool
        -> both_tools
      -> responder_node
      -> output_safety_node
  |
  v
FastAPI JSON response
  |
  v
Browser chat UI
```

The `/chat` flow mirrors the actual implementation in `chatbot/api.py`:

1. The browser sends `{message, history}` with a JWT bearer token.
2. FastAPI injects `customer_id` from the token and calls the compiled LangGraph pipeline.
3. The graph runs safety checks, auth loading, routing, tool execution, response generation, and output safety.
4. FastAPI returns `response`, `route`, `intent`, `sources`, and updated `history`.
5. The browser renders the message and keeps the last 10 conversation turns in memory.

The pipeline can route in three directions:

- `sql`: live customer-specific data or write actions
- `rag`: policy, product, or company information
- `both`: live data plus policy context in the same answer

---

## 3. Technology Stack & Decisions

### Runtime Stack

| Component | Technology | What it is used for |
|---|---|---|
| API layer | FastAPI | Login endpoint, chat endpoint, static frontend hosting |
| Graph orchestration | LangGraph | End-to-end state machine for safety, auth, routing, tools, response generation, and output safety |
| LLM integration | LangChain + `langchain-openai` | AzureChatOpenAI and embedding client wrappers |
| Judge model | Azure OpenAI GPT-4.1 deployment via `AZURE_OPENAI_CHAT_DEPLOYMENT` | Route and intent classification |
| Responder model | Azure OpenAI GPT-4.1 deployment via `AZURE_OPENAI_CHAT_DEPLOYMENT` by default, optionally overridden by `AZURE_OPENAI_RESPONDER_DEPLOYMENT` | Grounded response generation |
| Embeddings | Azure OpenAI embeddings | Query embedding for Azure AI Search |
| Vector retrieval | Azure AI Search | Hybrid BM25 + vector search over policy chunks |
| Reranking | Cohere Rerank v4 | Cross-encoder reranking of top Azure search candidates |
| Local data store | SQLite | Local development database at `database/ecommerce.db` |
| Production data store | Azure SQL | Production database path supported through `auth.py` |
| Safety | Azure AI Content Safety + custom regex rules | Prompt Shield, text analysis, output safety, and platform-specific blocking |
| Frontend | Plain HTML, CSS, and JavaScript | Login screen, chat interface, session handling, local history |
| Auth | JWT (`pyjwt`) | Stateless session token for `/chat` |

### LangGraph Node Map

| Node | File(s) | What it does |
|---|---|---|
| `sanitizer_node` | `chatbot/graph.py`, `chatbot/safety.py`, `chatbot/sanitizer.py` | Runs Prompt Shield, content safety, and custom regex checks before anything else |
| `auth_guard_node` | `chatbot/graph.py`, `chatbot/auth.py` | Verifies `customer_id`, loads customer profile, sets `auth_status` and `customer_context` |
| `judge_node` | `chatbot/graph.py`, `chatbot/judge.py` | Uses the LLM router when configured, otherwise falls back to keyword heuristics and entity extraction |
| `sql_tool` | `chatbot/tools/sql_tool.py` | Executes customer-scoped SQL for 11 intents, including cart and return write actions |
| `rag_tool` | `chatbot/tools/rag_tool.py` | Retrieves policy chunks through Azure hybrid search + Cohere rerank, or local keyword fallback |
| `both_tools` | `chatbot/graph.py`, `chatbot/tools/sql_tool.py`, `chatbot/tools/rag_tool.py` | Runs SQL and RAG in parallel with `asyncio.gather` |
| `responder_node` | `chatbot/responder.py` | Generates the final answer from SQL context, RAG chunks, and conversation history, with local fallbacks when Azure is unavailable |
| `output_safety_node` | `chatbot/safety.py` | Screens the generated response before it leaves the pipeline |

### Why the Current Design Exists

- **Stateful conversation support:** `conversation_history` is part of `ChatState`, so vague follow-up messages can be resolved without re-asking for the product.
- **Dual tool path:** order/account/cart/return actions need live data, while policies and product guidance need RAG.
- **Fail-open local development:** judge, responder, RAG, and Azure safety all have local fallbacks so the app still runs without cloud credentials.
- **Customer scoping:** every SQL path is bound to `customer_id`, preventing cross-user data access.
- **Output hygiene:** responses are constrained to plain text and checked again after generation.

---

## 4. Team Structure

| Role | Branch | Actual responsibilities |
|---|---|---|
| Manager | `main` | Planning, task specs, review, merge approval, documentation oversight |
| Developer 1 (Dev-1) | `dev-1` | Python backend, LangGraph graph, judge, SQL tool, responder, FastAPI API, frontend, pipeline tests, evaluator agent |
| Developer 2 (Dev-2) | `dev-2` | Policy documents and the `llm_test_cases.py` dataset |

The current repo workflow is branch-based:

- `main` is manager-controlled
- `dev-1` is for backend and application work
- `dev-2` is for policy/data content work
- `communication.md` is the project control plane for assignments, reports, and manager reviews

---

## 5. File Inventory

### Project Root

| File | Purpose |
|---|---|
| `communication.md` | Single source of truth for task assignments, developer reports, and manager reviews |
| `PROJECT_OVERVIEW.md` | This project reference document |
| `requirements.txt` | Python dependencies for FastAPI, LangGraph, Azure SDKs, Cohere, testing, and frontend serving |
| `.env.example` | Environment variable template for Azure OpenAI, Azure AI Search, Azure SQL, safety, JWT, and local options |

### `database/`

| File | Purpose |
|---|---|
| `database/schema.sql` | SQLite schema with 22 tables, constraints, and indexes |
| `database/seed_data.sql` | Seed sellers, categories, products, customers, carts, orders, returns, refunds, reviews, and notifications |
| `database/setup_db.py` | Rebuilds `database/ecommerce.db` from `schema.sql` and `seed_data.sql` |
| `database/migrate_to_azure.py` | One-time SQLite -> Azure SQL migration script with translated T-SQL schema |
| `database/ecommerce.db` | Generated local database file, not committed |

### `chatbot/`

| File | Purpose |
|---|---|
| `chatbot/state.py` | `ChatState` TypedDict describing every field that flows through the LangGraph pipeline |
| `chatbot/graph.py` | `build_graph()` and the compiled state machine wiring for sanitizer, auth, judge, tools, responder, and output safety |
| `chatbot/sanitizer.py` | Custom regex safety rules for prompt injection, cross-user probes, and out-of-scope requests |
| `chatbot/auth.py` | Customer authentication, dual SQLite/Azure SQL connection helpers, and customer-context loading |
| `chatbot/judge.py` | LLM router plus heuristic fallback, product keyword resolution, history-aware entity extraction, and cart/return routing |
| `chatbot/responder.py` | Response generator, SQL/RAG context formatting, and deterministic fallback responses |
| `chatbot/safety.py` | Azure Content Safety wrapper plus `output_safety_node` |
| `chatbot/api.py` | FastAPI app, JWT login flow, `/chat` endpoint, and static frontend serving |
| `chatbot/indexer.py` | Azure AI Search indexing script for policy chunks |

### `chatbot/tools/`

| File | Purpose |
|---|---|
| `chatbot/tools/sql_tool.py` | `query_database()` for `get_orders`, `get_order_detail`, `get_catalog`, `get_account_info`, `check_return_eligibility`, `check_refund_status`, `add_to_cart`, `remove_from_cart`, `view_cart`, `initiate_return`, and `cancel_return` |
| `chatbot/tools/rag_tool.py` | `retrieve_policy()` with Azure hybrid search, Cohere rerank, and local keyword fallback |

### `chatbot/tests/`

| File | Purpose |
|---|---|
| `chatbot/tests/test_pipeline.py` | 10 pytest tests covering safety, auth, routing, SQL, RAG, and return eligibility |
| `chatbot/tests/llm_test_cases.py` | Pure data file containing 30 multi-turn and single-turn evaluation cases |
| `chatbot/tests/evaluate.py` | Runnable evaluator that executes the real pipeline, applies deterministic checks, optionally uses an LLM judge, and prints a scored report |

### `frontend/`

| File | Purpose |
|---|---|
| `frontend/index.html` | Single-page login and chat UI |
| `frontend/chat.js` | Session persistence, login, logout, chat requests, local `conversationHistory[]`, and UI message rendering |
| `frontend/style.css` | Visual styling for the login screen and chat interface |

### `policies/`

Tracked policy content currently consists of **12 markdown files**:

| File | Purpose |
|---|---|
| `policies/platform_policy.md` | Platform-wide return and refund guidance |
| `policies/policy_index.md` | Master policy index and routing aid for RAG |
| `policies/products/product_01_novastar_x20.md` to `product_10_steeldge_knife_set.md` | Product-specific policy/spec documents used by retrieval |

At the time of this update, company-level policy markdown files are referenced in planning documents but are **not present in the tracked `policies/` tree** of this branch snapshot.

---

## 6. Database Schema — Table Reference

The tracked schema defines **22 tables** across six data domains:

### Customer Domain

| Table | What it stores |
|---|---|
| `customers` | Customer profile, credentials, loyalty tier, account status, and totals |
| `customer_addresses` | Shipping and billing addresses |
| `payment_methods` | Stored payment methods including cards, UPI, wallet, and COD |

### Catalog Domain

| Table | What it stores |
|---|---|
| `sellers` | Marketplace seller profiles |
| `categories` | Parent/child product categories |
| `products` | Product catalog records, pricing, inventory, warranty, and flags |
| `product_images` | Product image URLs and display ordering |
| `product_features` | Structured spec/features for products |
| `return_policies` | Per-product return rules, reason codes, refund types, and special conditions |

### Shopping Domain

| Table | What it stores |
|---|---|
| `cart_items` | Active cart rows and saved-for-later rows |
| `wishlists` | Customer wishlists |
| `wishlist_items` | Products inside wishlists |
| `coupons` | Coupon definitions and limits |
| `customer_coupon_usage` | Coupon usage audit rows |

### Order Domain

| Table | What it stores |
|---|---|
| `orders` | Order header, financial totals, shipping details, and status |
| `order_items` | Item-level product, seller, tax, quantity, and item status |
| `order_status_history` | Status change audit trail |
| `shipment_tracking` | Carrier events and delivery tracking |

### Returns and Refunds Domain

| Table | What it stores |
|---|---|
| `return_requests` | Return lifecycle, reason, condition, preferred resolution, and status |
| `refund_transactions` | Refund method, amount, status, and completion details |

### Reviews and Engagement Domain

| Table | What it stores |
|---|---|
| `product_reviews` | Verified customer product reviews |
| `customer_notifications` | In-app customer notifications |

---

## 7. The 10 Products — Quick Reference

| # | Product | SKU | Price | Seller | Return Window | Refund Type | Restocking |
|---|---|---|---:|---|---|---|---|
| 1 | NovaStar X20 Smartphone | `NS-X20-BLK` | $799.99 | TechVault | 15 days | Full refund | 15% for opened changed-mind returns |
| 2 | TechBook Pro 15 Laptop | `TB-PRO15-SLV` | $1199.99 | TechVault | 30 days | Full refund | 0% |
| 3 | SoundWave Pro ANC Headphones | `SW-ANC-PRO` | $299.99 | TechVault | 30 days | Full refund | 0% |
| 4 | SwiftStride Runner Pro Shoes | `SS-RUN-PRO-10` | $129.99 | FashionForward | 30 days | Full refund | 0% |
| 5 | BrewMaster Elite Coffee Maker | `BM-ELITE-BLK` | $189.99 | HomeEssentials | 30 days | Full refund | 0% |
| 6 | The Art of Clean Code | `BOOK-TACC-2025` | $24.99 | HomeEssentials | 7 days | Store credit | 0% |
| 7 | ErgoPlus Mesh Office Chair | `EP-MESH-CHR-BLK` | $349.99 | HomeEssentials | 30 days | Full refund | 0% |
| 8 | GlowLab Advanced Skincare Set | `GL-ADV-SET-30ML` | $79.99 | FashionForward | 15 days | Store credit | 0% |
| 9 | Cyber Quest 2025 | `CQ-2025-PS5` | $59.99 | TechVault | 15 days | Store credit | 0% |
| 10 | SteelEdge Pro 8-Piece Knife Set | `SE-PRO-8PC` | $149.99 | HomeEssentials | 30 days | Full refund | 0% |

Return deadlines are computed from `orders.actual_delivery_date` plus `return_policies.return_window_days`.

---

## 8. Seed Data — What’s in the Database

### Seed Customers

| Customer ID | Name | Loyalty Tier | Orders | Total Spent |
|---|---|---|---:|---:|
| `cust-001` | Alice Johnson | gold | 3 | $1006.70 |
| `cust-002` | Bob Martinez | prime | 2 | $1638.72 |
| `cust-003` | Carol Smith | standard | 2 | $595.23 |
| `cust-004` | David Lee | silver | 2 | $463.79 |
| `cust-005` | Emma Wilson | gold | 1 | $952.58 |

### Seed Orders

| Order ID | Customer | Main Item(s) | Status |
|---|---|---|---|
| `ord-001` | Alice Johnson | NovaStar X20 Smartphone | delivered |
| `ord-002` | Bob Martinez | TechBook Pro 15 Laptop, SoundWave Pro ANC Headphones | delivered |
| `ord-003` | Carol Smith | BrewMaster Elite Coffee Maker, The Art of Clean Code | delivered |
| `ord-004` | Carol Smith | SteelEdge Pro 8-Piece Knife Set, BrewMaster Elite Coffee Maker | delivered |
| `ord-005` | David Lee | ErgoPlus Mesh Office Chair | delivered |
| `ord-006` | Emma Wilson | NovaStar X20 Smartphone, GlowLab Advanced Skincare Set | delivered |
| `ord-007` | David Lee | Cyber Quest 2025 | out_for_delivery |
| `ord-008` | Alice Johnson | SwiftStride Runner Pro Shoes | return_initiated |
| `ord-009` | Bob Martinez | SoundWave Pro ANC Headphones | refunded |
| `ord-010` | Alice Johnson | SoundWave Pro ANC Headphones | cancelled |

### Other Seed Highlights

| Entity | Count | Notes |
|---|---:|---|
| Sellers | 3 | TechVault, FashionForward, HomeEssentials |
| Categories | 8 | 5 parent categories plus 3 child categories |
| Products | 10 | All active in seed data |
| Addresses | 8 | Home and work addresses across customers |
| Payment Methods | 7 | Cards, COD, and UPI |
| Cart Items | 2 | Alice has TechBook in cart; Emma has 2x Cyber Quest |
| Return Requests | 3 | `ret-001` pending, `ret-002` completed, `ret-003` rejected |
| Refund Transactions | 2 | Both linked to Bob's refunded headphone return |
| Product Reviews | 5 | Verified purchase reviews across multiple products |
| Notifications | 5 | Covers order updates, return update, promo, refund processed, and review request |

---

## 9. Build Progress

| Component | Status | Notes |
|---|---|---|
| `communication.md` | ✅ Live | Project control plane for tasks and reviews |
| `requirements.txt` | ✅ Complete | Runtime, Azure, LangGraph, Cohere, and test dependencies |
| `.env.example` | ✅ Complete | Local + Azure configuration template |
| `PROJECT_OVERVIEW.md` | ✅ Updated | Refreshed on 2026-06-06 |
| `database/schema.sql` | ✅ Merged | 22-table schema with constraints and indexes |
| `database/seed_data.sql` | ✅ Merged | 5 customers, 10 products, 10 orders, returns, refunds |
| `database/setup_db.py` | ✅ Merged | Rebuilds local SQLite from schema + seed |
| `database/migrate_to_azure.py` | ✅ On main | SQLite to Azure SQL migration utility |
| `policies/` tracked markdown set | ✅ Merged | 12 tracked markdown files: platform policy, policy index, and 10 product files |
| `chatbot/state.py` | ✅ Merged | `ChatState` includes `conversation_history` |
| `chatbot/safety.py` | ✅ Merged | Prompt Shield, text analysis, output safety |
| `chatbot/sanitizer.py` | ✅ Merged | Regex-based platform safety layer |
| `chatbot/auth.py` | ✅ Merged | Auth helpers and dual SQLite/Azure SQL path |
| `chatbot/judge.py` | ✅ Merged | SQL/RAG/Both routing, heuristic fallback, product resolution, return-reason extraction |
| `chatbot/tools/sql_tool.py` | ✅ Merged | 11 customer-scoped SQL intents including cart and return writes |
| `chatbot/tools/rag_tool.py` | ✅ Merged | Hybrid search, Cohere rerank, local keyword fallback |
| `chatbot/responder.py` | ✅ Merged | GPT-4.1 response generation plus deterministic fallbacks |
| `chatbot/graph.py` | ✅ Merged | Full LangGraph pipeline |
| `chatbot/indexer.py` | ✅ On main | Azure AI Search indexing script |
| `chatbot/api.py` | ✅ Merged | FastAPI login/chat endpoints and static UI hosting |
| `frontend/` | ✅ Merged | Login screen, chat UI, local session handling, history threading |
| `chatbot/tests/test_pipeline.py` | ✅ Passing | 10/10 pytest cases pass |
| `chatbot/tests/llm_test_cases.py` | ✅ Merged | 30-case evaluator dataset |
| `chatbot/tests/evaluate.py` | ✅ Merged | Runnable evaluator from TASK-012; surfaced a known TC-24 routing issue |
| Multi-turn conversation memory (TASK-009) | ✅ Merged | History flows through judge, responder, API, and frontend |
| Cart management + return actions (TASK-010) | ✅ Merged | Add/remove/view cart, initiate return, cancel return |
| LLM test case dataset (TASK-011) | ✅ Merged | Test cases include `estimated_response` ground truth |
| LLM evaluator agent (TASK-012) | ✅ Verified and merged | Deterministic + optional LLM scoring |
| Azure SQL deployment | 🔲 Future | Production database cutover path exists but app still defaults to SQLite locally |
| Azure Container Apps deployment | 🔲 Future | Hosting target for production |

---

## 10. Key Design Rules

1. Every SQL query or write action must stay scoped to the authenticated `customer_id`.
2. Return eligibility is based on `actual_delivery_date`, not order creation date.
3. Return creation is multi-step: detect intent, ask for reason if missing, then create `return_requests` and update order/item status.
4. Conversation history is capped to the last 10 message objects at both the API and frontend layers.
5. The chatbot should not emit markdown formatting or raw internal database details in customer-facing answers.
6. Safety runs twice: before tool use and again after response generation.
7. Local development must still work when Azure OpenAI, Azure AI Search, Cohere, or Azure Content Safety are unavailable.

---

## 11. Next Steps

| Task | Assigned To | Status |
|---|---|---|
| TASK-013 — Update `PROJECT_OVERVIEW.md` to reflect the current codebase | Dev-1 | In progress on `dev-1` / pending manager review |
| Known issue: TC-24 cart follow-up routing gap | Dev-1 | Unassigned follow-up |
| Azure SQL migration rollout | Dev-1 | Future |
| Azure Container Apps deployment | Manager | Future |

---

## 12. Getting Started (Local Development)

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set up environment
cp .env.example .env
# Edit .env
# For local development, leave Azure SQL variables unset to use SQLite.

# 3. Build the local SQLite database
python3 database/setup_db.py

# 4. Run the chatbot server
uvicorn chatbot.api:app --reload --port 8000

# 5. Open the chat UI
# Visit http://127.0.0.1:8000
# Example seeded login:
#   alice.johnson@email.com / alice
#   bob.martinez@email.com / bob

# 6. Run the pipeline tests
pytest chatbot/tests/test_pipeline.py -v

# 7. Run the evaluator
python -m chatbot.tests.evaluate --no-llm
# When Azure OpenAI is configured:
python -m chatbot.tests.evaluate
```

---

*Last updated: 2026-06-06 by Dev-1*
