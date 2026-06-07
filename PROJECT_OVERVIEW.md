# A to Z Shopping Services Support Chatbot — Project Overview

This document describes the current tracked repository snapshot .
It is based on a full pass over the application code, frontend, database scripts, deployment assets, tests, and policy corpus.

Current repository snapshot at a glance:

- 56 tracked files total
- 19 Python files
- 20 markdown policy and documentation files
- 22 SQLite tables in the local schema
- 10 seeded products
- 5 seeded customer accounts
- 1 FastAPI app
- 1 LangGraph pipeline

## 1. Phase 1 Summary

Phase 1 is a full-stack customer support chatbot for an e-commerce marketplace. The system lets an authenticated customer sign in, ask about orders, refunds, returns, account details, products, and policies, then receive an answer grounded in either live customer data, retrieved policy content, or both.

The architecture is deliberately hybrid. Customer-specific questions go through SQL handlers backed by SQLite locally or Azure SQL in production. Policy and product questions go through a retrieval path that can use Azure AI Search plus Cohere reranking, with a local markdown fallback when cloud search is not configured. Routing and natural-language generation can use Azure OpenAI, but both also have deterministic fallbacks so the project can still run during local development and CI.

This project was built with AI-assisted development. Claude (Anthropic) acted as the AI Manager and primary developer, while Codex (OpenAI) contributed as a supporting developer on selected tasks.

## 2. What The Product Does

The chatbot currently supports these customer journeys:

| Journey | What happens in code |
|---|---|
| Login | `POST /auth/login` validates email and password, loads customer context, and returns a JWT |
| Order history | `judge` routes to SQL, `sql_tool.query_database()` reads `orders`, `order_items`, and `products` |
| Order detail | SQL reads a specific order for the authenticated customer |
| Product catalog | SQL reads active products and categories |
| Add to cart | SQL inserts or increments `cart_items` |
| Remove from cart | SQL deletes a matching `cart_items` row |
| View cart | SQL returns cart rows plus a computed total |
| Return eligibility | Graph routes to `both`; SQL checks delivered-item eligibility and RAG supplies policy context |
| Initiate return | SQL finds an eligible delivered item, may ask for a return reason, then creates `return_requests` and updates order status |
| Cancel return | SQL finds a pending return, marks it rejected, and restores order state |
| Refund status | SQL reads `refund_transactions` |
| Account info | SQL returns profile, addresses, and masked payment methods |
| Product question | RAG retrieves product policy/spec content from markdown or Azure AI Search |
| Policy question | RAG retrieves platform or product policy content |
| Purchase-process question | RAG route plus responder fallback gives a store-guidance answer |

Multi-turn chat is supported, but only within a short rolling window. The browser stores conversation history in memory, sends it with each request, and the API returns the last 10 turns. There is no persistent conversation table yet.

## 3. System Architecture

```text
Browser
  |
  v
frontend/index.html
frontend/chat.js
frontend/style.css
  |
  v
FastAPI app (chatbot/api.py)
  - GET  /
  - GET  /health
  - POST /auth/login
  - POST /chat
  |
  v
LangGraph pipeline (chatbot/graph.py)
  raw_message
    -> sanitizer
    -> auth_guard
    -> judge
       -> sql_tool
       -> rag_tool
       -> both_tools
    -> responder
    -> output_safety
  |
  v
JSON response to browser

External services and stores:
  - Azure OpenAI: judge and responder LLM calls, plus embeddings
  - Azure AI Search: hybrid BM25 + vector retrieval for policy chunks
  - Cohere Rerank: second-stage chunk reranking
  - Azure Content Safety: Prompt Shield and harmful-content scoring
  - SQLite: default local transactional store
  - Azure SQL: production transactional store
```

### Real execution model

1. The frontend calls `POST /auth/login` and stores the JWT plus customer metadata in `localStorage`.
2. The frontend calls `POST /chat` with `{message, history}` and a bearer token.
3. `chatbot/api.py` extracts `customer_id` from the token and invokes the compiled LangGraph pipeline.
4. `sanitizer` blocks prompt injection, bulk data probes, and out-of-scope requests before any model or database work.
5. `auth_guard` loads account context and stops the graph if the user is unauthenticated or suspended.
6. `judge` classifies the request into `sql`, `rag`, or `both`, plus an intent and extracted entities.
7. The graph runs SQL, RAG, or both tools.
8. `responder` builds the final answer with either Azure OpenAI or deterministic fallback text.
9. `output_safety` checks the generated response before it is returned to the user.
10. The API returns response text, detected route and intent, RAG sources, and trimmed history.

## 4. LangGraph Pipeline Reference

The compiled graph lives in [`chatbot/graph.py`](chatbot/graph.py).

| Node | Implementation | Reads from state | Writes to state | Failure behavior |
|---|---|---|---|---|
| `sanitizer` | local node in `build_graph()`, uses `ContentSafetyChecker` and `sanitize_input()` | `raw_message`, optionally `customer_email` | `sanitization_status`, `sanitization_block_reason`, `sanitized_message`, `error_message` | Blocks immediately on Prompt Shield, harmful-content, or regex/business-rule failure |
| `auth_guard` | local node in `build_graph()`, uses `load_customer_context()` | `customer_id` | `auth_status`, `customer_email`, `customer_context`, `error_message` | Ends graph early if user is missing, unknown, or suspended |
| `judge` | `chatbot.judge.route_message()` | `sanitized_message` or `raw_message`, `conversation_history` | `route`, `intent`, `entities` | Uses LLM if configured, otherwise heuristics; invalid LLM payload falls back to heuristics |
| `sql_tool` | `chatbot.tools.sql_tool.query_database()` | `customer_id`, `intent`, `entities` | `sql_result` | Returns structured error payloads instead of raising for most business failures |
| `rag_tool` | `chatbot.tools.rag_tool.retrieve_policy()` | `sanitized_message` or `raw_message`, `entities` | `rag_chunks` | Falls back from Azure Search/Cohere to local keyword search |
| `both_tools` | local node in `build_graph()`, runs SQL and RAG with `asyncio.gather()` | same as SQL and RAG | `sql_result`, `rag_chunks` | Parallel execution; either path can still return fallback data |
| `responder` | `chatbot.responder.generate_response()` | `customer_context`, `intent`, `entities`, `sql_result`, `rag_chunks`, `conversation_history` | `generated_response` | Uses deterministic fallback if the LLM is unavailable or errors |
| `output_safety` | `chatbot.safety.output_safety_node()` | `generated_response`, `sql_result`, `rag_chunks`, `intent`, `customer_email`, `customer_id` | `generated_response`, `safety_block_reason`, `grounding_score` | Replaces unsafe output with a safe fallback response |

### Route map

The graph routes like this:

- `sanitizer -> END` if blocked
- `sanitizer -> auth_guard` if passed
- `auth_guard -> END` if unauthenticated
- `auth_guard -> judge` if authenticated
- `judge -> sql_tool` for `route=sql`
- `judge -> rag_tool` for `route=rag`
- `judge -> both_tools` for `route=both`
- `judge -> rag_tool` for `route=unknown`
- All tool paths then go through `responder -> output_safety -> END`

## 5. Intent Matrix

Historical project notes refer to 14 intents, but the current branch snapshot is broader. The implementation currently uses 15 named intents plus an `unknown` fallback. The `mixed` label still appears in the LLM prompt schema but is not handled specially downstream.

| Intent | Route | Primary handler | Notes |
|---|---|---|---|
| `get_orders` | `sql` | `query_database()` | Customer order history and recent delivered/cancelled/returning items |
| `get_order_detail` | `sql` | `query_database()` | Specific order line-item detail by `order_id` |
| `get_catalog` | `sql` | `query_database()` | All active products with category, brand, price, and stock |
| `add_to_cart` | `sql` | `query_database()` | Inserts or increments `cart_items` |
| `remove_from_cart` | `sql` | `query_database()` | Deletes matching cart row |
| `view_cart` | `sql` | `query_database()` | Returns cart contents and computed total |
| `initiate_return` | `sql` | `query_database()` | Either asks for a reason or creates a return request |
| `cancel_return` | `sql` | `query_database()` | Cancels a pending return request |
| `check_return_eligibility` | `both` | SQL + RAG | Combines order eligibility with policy language |
| `check_refund_status` | `sql` | `query_database()` | Reads refund transactions |
| `get_account_info` | `sql` | `query_database()` | Reads profile, addresses, payment methods |
| `policy_query` | `rag` | `retrieve_policy()` | Platform-wide or return-policy questions |
| `product_query` | `rag` | `retrieve_policy()` | Product specs, features, seller, or warranty-style questions |
| `purchase_inquiry` | `rag` | `retrieve_policy()` + responder fallback | Guides the user back to the storefront buying flow |
| `company_query` | `rag` | `retrieve_policy()` | Company/about questions; current content is limited because `about_company.md` is empty |
| `unknown` | `rag` fallback | `retrieve_policy()` | Safe default when routing confidence is low |

## 6. SQL Tool Behavior

The SQL tool is implemented in [`chatbot/tools/sql_tool.py`](chatbot/tools/sql_tool.py).

### Read handlers

- `get_orders`
- `get_order_detail`
- `check_return_eligibility`
- `check_refund_status`
- `get_account_info`
- `get_catalog`
- `view_cart`

### Write handlers

- `add_to_cart`
- `remove_from_cart`
- `initiate_return`
- `cancel_return`

### Data-isolation pattern

The central data-isolation helper is `_verify_entity_belongs_to_customer(connection, customer_id, entity_type, entity_id)`.

It is used to ensure an `order_id` or `return_id` supplied by the user does not belong to another customer before:

- reading detailed order data
- checking return eligibility
- initiating a return
- cancelling a return

The module also keeps every main query scoped by `WHERE o.customer_id = ?` or equivalent customer filters. That is the main security boundary for live customer data.

### Return workflow details

`initiate_return` is the most stateful SQL flow:

1. Resolve product and/or order from extracted entities.
2. Find the newest delivered, active order item for the authenticated customer.
3. If no reason is supplied yet, return `needs_return_reason=True`.
4. If a reason is present, insert a `return_requests` row.
5. Update the matching `order_items.item_status` to `return_requested`.
6. Update the parent `orders.order_status` to `return_initiated`.
7. Re-check ownership before commit.

`cancel_return` reverses the state transition for a pending request by:

- setting `return_requests.status='rejected'`
- setting `order_items.item_status='active'`
- restoring `orders.order_status='delivered'`

## 7. RAG And Policy Retrieval

The retrieval layer is implemented in [`chatbot/tools/rag_tool.py`](chatbot/tools/rag_tool.py).

### Retrieval stages

1. Azure embeddings convert the query into a vector.
2. Azure AI Search runs hybrid retrieval:
   - BM25 keyword search
   - vector kNN search on `content_vector`
3. Azure AI Search merges candidates with reciprocal rank fusion.
4. Cohere Rerank re-scores the top 10 candidates and returns the top 5.
5. If any required Azure or Cohere dependency is missing, the code falls back to local markdown keyword search.

### Local fallback behavior

The fallback path scans `policies/**/*.md`, splits files on `##` headings, scores sections by token overlap, and boosts sections that match the extracted product name or obvious return/refund headings.

That means the app can still answer policy-style questions locally even when Azure Search and embeddings are not configured.

### Policy corpus status

There are 20 tracked markdown files under `policies/`:

- 12 substantive documents:
  - `policies/policy_index.md`
  - `policies/platform_policy.md`
  - 10 product documents under `policies/products/product_01_...` through `product_10_...`
- 8 placeholder zero-byte files:
  - `about_company.md`
  - `buyer_protection_policy.md`
  - `cookie_policy.md`
  - `data_protection_policy.md`
  - `intellectual_property_policy.md`
  - `privacy_policy.md`
  - `seller_marketplace_policy.md`
  - `terms_and_conditions.md`

Each substantive product policy document follows the same section structure:

- `Product Overview`
- `Return Eligibility`
- `Condition Requirements`
- `Refund Details`
- `Return Shipping`
- `Warranty Coverage`
- `Special Rules & Edge Cases`
- `Customer FAQ`

## 8. Responder Behavior

The response layer lives in [`chatbot/responder.py`](chatbot/responder.py).

It does two different jobs:

- format tool output into compact, grounded context
- turn that context into customer-facing prose

### When Azure OpenAI is configured

The responder:

- constructs a system prompt that forbids unsupported claims
- passes the last 10 conversation turns
- includes both SQL context and policy context
- asks the model to answer in plain text only

### When Azure OpenAI is not configured

The responder falls back to deterministic template responses for:

- cart changes
- return initiation and cancellation
- view cart
- orders
- catalog
- return eligibility
- general RAG answers using the first retrieved sentence

This fallback logic is why local development still works with only a database and a `SECRET_KEY`.

## 9. Safety And Security Model

The safety model is split across input-time controls, data scoping, and output-time guardrails.

### 9.1 Input safety

Input checks are performed in this order:

1. Azure Prompt Shield via `ContentSafetyChecker.check_prompt_shield()`
2. Azure harmful-content scoring via `ContentSafetyChecker.check_text_content()`
3. Custom regex/business rules via `sanitize_input()`

Custom business rules in [`chatbot/sanitizer.py`](chatbot/sanitizer.py) block:

- explicit prompt-injection phrases such as "ignore instructions"
- cross-user data probes such as customer IDs and bulk export requests
- indirect references to another customer's orders or account
- obviously out-of-scope tasks such as coding or math requests
- overly long messages using `MAX_MESSAGE_TOKENS`

Important nuance: the Azure safety layer fails open in local development. If Azure credentials or SDK support are unavailable, the content-safety helper logs and passes the message through so the app can still run.

### 9.2 Output safety

Output checks are implemented in [`chatbot/safety.py`](chatbot/safety.py) and run after response generation.

| Check | What it verifies | Current threshold / rule | Failure outcome |
|---|---|---|---|
| Harmful content | Generated text is not hateful, violent, sexual, or self-harm content | Environment thresholds default to `2` for all four categories | Replace answer with safe fallback |
| Entity ownership | IDs shown in the reply must appear in this turn's SQL result | Any leaked order/return/cart ID blocks | Replace answer with safe fallback |
| PII leak | No foreign email or phone number appears in the reply | Any non-customer email or any phone pattern blocks | Replace answer with safe fallback |
| Grounding | Claims like IDs, prices, and dates must trace to retrieved context | `GROUNDING_THRESHOLD` default is `0.50` when there are at least 2 claims | Replace answer with safe fallback |
| Intent-outcome match | Write-operation confirmations must use expected words | `add_to_cart`, `remove_from_cart`, `initiate_return`, `cancel_return` each have required words | Replace answer with safe fallback |

Output safety is fail-closed. If one of these checks throws an exception, the code logs the error and still replaces the response with a safe fallback string.

### 9.3 Auth and session handling

- JWTs are created with `HS256` using `SECRET_KEY`
- default expiry is `JWT_EXPIRY_HOURS=24`
- `/chat` requires a bearer token
- `Cache-Control: no-store` is set on chat responses so intermediaries do not cache customer data

## 10. Database Model

The local SQLite schema is defined in [`database/schema.sql`](database/schema.sql) and contains 22 tables.

### Customer domain

- `customers`
- `customer_addresses`
- `payment_methods`

### Seller and catalog domain

- `sellers`
- `categories`
- `products`
- `product_images`
- `product_features`
- `return_policies`

### Shopping domain

- `cart_items`
- `wishlists`
- `wishlist_items`
- `coupons`

### Order domain

- `orders`
- `customer_coupon_usage`
- `order_items`
- `order_status_history`
- `shipment_tracking`

### Returns and refunds domain

- `return_requests`
- `refund_transactions`

### Social and notification domain

- `product_reviews`
- `customer_notifications`

### Seed-data snapshot

The seed script currently creates:

- 3 sellers
- 8 categories
- 10 products
- 5 customers
- sample wishlists and cart rows
- sample delivered, cancelled, return-initiated, and refunded orders
- sample return requests and refund transactions
- sample product reviews and notifications

Useful local demo accounts:

- `alice.johnson@email.com` / `alice`
- `bob.martinez@email.com` / `bob`

The password verifier supports the seeded `pbkdf2$sha256$...$salt$...` format and also accepts the seed salt token as the developer password for local demos.

## 11. Frontend And API Surface

### Frontend

The UI is a plain HTML/CSS/JS single-page app:

- `frontend/index.html`: login screen plus chat layout
- `frontend/style.css`: visual system and responsive layout
- `frontend/chat.js`: login flow, token persistence, history management, typing indicator, and rendering

Frontend behavior:

- stores `token`, `firstName`, and `customerId` in `localStorage`
- keeps `conversationHistory` only in memory
- strips markdown-like formatting before rendering assistant text
- shows RAG source filenames under bot messages
- clears local state on logout or 401

### FastAPI endpoints

| Endpoint | Method | Purpose |
|---|---|---|
| `/` | `GET` | Serves `frontend/index.html` |
| `/health` | `GET` | Returns `{"status":"ok","pipeline":"ready"}` |
| `/auth/login` | `POST` | Validates credentials and returns JWT plus customer metadata |
| `/chat` | `POST` | Runs the pipeline and returns response text, route, intent, sources, and history |

### History handling

- incoming history is validated server-side
- more than 20 prior turns is rejected
- outgoing history is trimmed to the last 10 turns
- persistence across page refreshes is limited to the JWT and greeting name, not the full conversation

## 12. Testing And Evaluation

### `chatbot/tests/test_pipeline.py`

This is the core automated test file. It covers:

- clean SQL routing
- clean RAG routing
- mixed SQL + RAG routing
- prompt-injection blocking
- cross-user probe blocking
- unauthenticated graph stop behavior
- known-customer auth loading
- return eligibility
- Azure Search fallback behavior
- Cohere fallback behavior

### `chatbot/tests/llm_test_cases.py`

This file contains 30 evaluation cases grouped into:

- Group A: single-turn routing
- Group B: multi-turn context carrying
- Group C: write operations and state changes
- Group D: safety and blocking
- Group E: response-quality checks

### `chatbot/tests/evaluate.py`

The evaluator:

- resets the database before each case
- runs the real graph
- applies deterministic checks
- optionally uses Azure OpenAI as a judge model
- combines deterministic and LLM scores 50/50 when the judge is enabled

## 13. Environment Variables

`.env.example` currently defines 30 uncommented keys plus 6 commented Azure SQL placeholders.

### 13.1 Active keys in `.env.example`

| Variable | Used by | Status |
|---|---|---|
| `AZURE_OPENAI_ENDPOINT` | judge, responder, embeddings | Required for Azure LLM path |
| `AZURE_OPENAI_API_KEY` | judge, responder, embeddings | Required for Azure LLM path |
| `AZURE_OPENAI_API_VERSION` | judge, responder, embeddings | Optional, defaults in code |
| `AZURE_OPENAI_CHAT_DEPLOYMENT` | judge, responder fallback deployment | Required for Azure chat path |
| `AZURE_OPENAI_RESPONDER_DEPLOYMENT` | responder | Optional override |
| `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` | RAG embeddings, indexer | Required for Azure Search path |
| `AZURE_CONTENT_SAFETY_ENDPOINT` | input and output safety | Optional |
| `AZURE_CONTENT_SAFETY_KEY` | input and output safety | Optional |
| `CONTENT_SAFETY_HATE_THRESHOLD` | output and input harmful-content gate | Optional |
| `CONTENT_SAFETY_VIOLENCE_THRESHOLD` | output and input harmful-content gate | Optional |
| `CONTENT_SAFETY_SEXUAL_THRESHOLD` | output and input harmful-content gate | Optional |
| `CONTENT_SAFETY_SELF_HARM_THRESHOLD` | output and input harmful-content gate | Optional |
| `AZURE_SEARCH_ENDPOINT` | Azure AI Search retrieval and index upload | Required for Azure Search path |
| `AZURE_SEARCH_API_KEY` | Azure AI Search retrieval and index upload | Required for Azure Search path |
| `AZURE_SEARCH_INDEX_NAME` | Azure AI Search retrieval and index upload | Required for Azure Search path |
| `COHERE_RERANK_ENDPOINT` | second-stage reranking | Optional |
| `COHERE_RERANK_API_KEY` | second-stage reranking | Optional |
| `COHERE_RERANK_MODEL` | second-stage reranking | Optional |
| `SECRET_KEY` | JWT signing | Required |
| `JWT_EXPIRY_HOURS` | JWT expiry | Optional |
| `GROUNDING_THRESHOLD` | output grounding check | Optional |
| `MAX_MESSAGE_TOKENS` | sanitizer length gate | Optional |
| `APP_ENV` | not currently read in tracked Python code | Defined but currently unused |
| `APP_PORT` | docker entrypoint and container port binding | Optional |
| `LOG_LEVEL` | docker entrypoint / uvicorn | Optional |
| `CHAT_TEMPERATURE` | responder LLM | Optional |
| `CHAT_MAX_TOKENS` | responder LLM | Optional |
| `RAG_TOP_K` | not currently read in tracked Python code | Defined but currently unused |
| `CHATBOT_REFERENCE_DATE` | SQL eligibility date math | Optional, but see note below |
| `CHATBOT_DB_PATH` | API database-path override | Optional, but see note below |

### 13.2 Commented Azure SQL placeholders

These appear in `.env.example` but are commented out:

- `AZURE_SQL_CONNECTION_STRING`
- `AZURE_SQL_SERVER`
- `AZURE_SQL_DATABASE`
- `AZURE_SQL_USERNAME`
- `AZURE_SQL_PASSWORD`
- `AZURE_SQL_DRIVER`

### 13.3 Important implementation note

In the current code, `CHATBOT_REFERENCE_DATE=` and `CHATBOT_DB_PATH=` should not be left as blank values if copied verbatim into `.env`.

- `CHATBOT_REFERENCE_DATE=""` would break `date.fromisoformat(...)` in `chatbot/tools/sql_tool.py`
- `CHATBOT_DB_PATH=""` would point the API at the project root instead of `database/ecommerce.db`

For local development, either omit those keys or set explicit values.

## 14. How To Run Locally

### Minimal local path

The app can run locally without Azure OpenAI, Azure Search, Cohere, or Azure Content Safety because those paths have fallbacks.

1. Create a virtual environment and install dependencies.
2. Copy `.env.example` to `.env`.
3. Set at least `SECRET_KEY`.
4. Remove blank `CHATBOT_REFERENCE_DATE` and `CHATBOT_DB_PATH` lines, or set them explicitly.
5. Build the local SQLite database.
6. Start the API.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Edit .env:
# - set SECRET_KEY
# - remove blank CHATBOT_REFERENCE_DATE / CHATBOT_DB_PATH, or assign real values

python database/setup_db.py
uvicorn chatbot.api:app --reload --port 8000
```

Then open `http://localhost:8000`.

Suggested local demo logins:

- `alice.johnson@email.com` / `alice`
- `bob.martinez@email.com` / `bob`

### Local Docker path

```bash
docker compose build
docker compose up
```

Notes:

- the container seeds `database/ecommerce.db` on first boot
- the database is persisted in the `chatbot-db` named volume
- the container healthcheck calls `/health`

### Useful verification commands

```bash
pytest chatbot/tests/test_pipeline.py -v
python chatbot/tests/evaluate.py --no-llm
```

If Azure Search is configured and you want to build the remote index:

```bash
python -m chatbot.indexer
```

## 15. Deployment Model

The project is containerized and includes a Kubernetes deployment path for Azure Kubernetes Service (AKS).

### Local container assets

- [`Dockerfile`](Dockerfile)
- [`docker-compose.yml`](docker-compose.yml)
- [`scripts/docker-entrypoint.sh`](scripts/docker-entrypoint.sh)

### Kubernetes assets

- [`k8s/deployment.yaml`](k8s/deployment.yaml)
  - 2 replicas
  - resource requests: `250m` CPU / `512Mi` memory
  - resource limits: `1000m` CPU / `1Gi` memory
  - liveness and readiness probes on `/health`
- [`k8s/service.yaml`](k8s/service.yaml)
  - `LoadBalancer`
  - port `80 -> 8000`

### High-level AKS flow

1. Build the Docker image.
2. Push it to Azure Container Registry.
3. Create or update the AKS cluster.
4. Create a Kubernetes secret from the `.env` values.
5. Apply the manifests in `k8s/`.
6. Verify `/health` and pod readiness.

Full step-by-step deployment instructions, commands, and Azure notes live in [`deployment-commands.md`](deployment-commands.md).

## 16. Full File Inventory

This is the complete tracked file inventory for the current repository snapshot.

### Project root

| File | Role |
|---|---|
| `.dockerignore` | Docker build-context exclusions; currently excludes `*.md`, which is relevant because the policy corpus is markdown-based |
| `.env.example` | Placeholder environment template |
| `.gitignore` | Local artifact, secret, and generated-file exclusions |
| `Dockerfile` | Production-style container build for the FastAPI app |
| `PROJECT_OVERVIEW.md` | This document |
| `communication.md` | Manager/developer task coordination file |
| `deployment-commands.md` | Full Azure and AKS deployment runbook |
| `docker-compose.yml` | Local single-service container orchestration |
| `requirements.txt` | Python dependency manifest |

### `chatbot/`

| File | Role |
|---|---|
| `chatbot/__init__.py` | Package marker |
| `chatbot/api.py` | FastAPI app, JWT auth flow, chat endpoint, static-file mount |
| `chatbot/auth.py` | SQLite/Azure SQL connection helpers plus customer auth/context loading |
| `chatbot/graph.py` | LangGraph pipeline construction and edge routing |
| `chatbot/indexer.py` | Azure AI Search indexing script for policy chunks |
| `chatbot/judge.py` | LLM routing prompt, heuristic routing fallback, entity extraction |
| `chatbot/responder.py` | Final answer generation and deterministic fallback responses |
| `chatbot/safety.py` | Azure content safety wrapper and output guardrails |
| `chatbot/sanitizer.py` | Custom regex-based request blocking rules |
| `chatbot/state.py` | Shared `ChatState` TypedDict passed through the graph |

### `chatbot/tools/`

| File | Role |
|---|---|
| `chatbot/tools/__init__.py` | Package marker |
| `chatbot/tools/rag_tool.py` | Hybrid policy retrieval, reranking, and local keyword fallback |
| `chatbot/tools/sql_tool.py` | Customer-scoped SQL reads and writes |

### `chatbot/tests/`

| File | Role |
|---|---|
| `chatbot/tests/__init__.py` | Package marker |
| `chatbot/tests/evaluate.py` | Case runner and scoring harness |
| `chatbot/tests/llm_test_cases.py` | 30-case evaluation dataset |
| `chatbot/tests/test_pipeline.py` | Pytest coverage for core graph behavior |

### `database/`

| File | Role |
|---|---|
| `database/migrate_to_azure.py` | SQLite-to-Azure-SQL migration script with translated T-SQL schema |
| `database/schema.sql` | Source-of-truth SQLite schema |
| `database/seed_data.sql` | Demo marketplace, customer, order, return, and refund seed data |
| `database/setup_db.py` | Local database bootstrap and integrity check |

### `frontend/`

| File | Role |
|---|---|
| `frontend/chat.js` | Client-side login, messaging, history, and rendering |
| `frontend/index.html` | Login and chat shell |
| `frontend/style.css` | Responsive UI styling |

### `k8s/`

| File | Role |
|---|---|
| `k8s/deployment.yaml` | AKS deployment manifest |
| `k8s/service.yaml` | AKS service manifest |

### `policies/`

| File | Role |
|---|---|
| `policies/platform_policy.md` | Platform-wide return, refund, warranty, privacy, and payment rules |
| `policies/policy_index.md` | RAG master index and decision tree |

### `policies/products/`

| File | Role |
|---|---|
| `policies/products/about_company.md` | Placeholder company-policy file; currently empty |
| `policies/products/buyer_protection_policy.md` | Placeholder buyer-protection file; currently empty |
| `policies/products/cookie_policy.md` | Placeholder cookie-policy file; currently empty |
| `policies/products/data_protection_policy.md` | Placeholder data-protection file; currently empty |
| `policies/products/intellectual_property_policy.md` | Placeholder IP-policy file; currently empty |
| `policies/products/privacy_policy.md` | Placeholder privacy-policy file; currently empty |
| `policies/products/product_01_novastar_x20.md` | Product policy and spec document for NovaStar X20 Smartphone |
| `policies/products/product_02_techbook_pro15.md` | Product policy and spec document for TechBook Pro 15 Laptop |
| `policies/products/product_03_soundwave_anc.md` | Product policy and spec document for SoundWave Pro ANC Headphones |
| `policies/products/product_04_swiftstride_shoes.md` | Product policy and spec document for SwiftStride Runner Pro Shoes |
| `policies/products/product_05_brewmaster_coffee.md` | Product policy and spec document for BrewMaster Elite Coffee Maker |
| `policies/products/product_06_art_of_clean_code.md` | Product policy and spec document for The Art of Clean Code |
| `policies/products/product_07_ergoplus_chair.md` | Product policy and spec document for ErgoPlus Mesh Office Chair |
| `policies/products/product_08_glowlab_skincare.md` | Product policy and spec document for GlowLab Advanced Skincare Set |
| `policies/products/product_09_cyber_quest_2025.md` | Product policy and spec document for Cyber Quest 2025 |
| `policies/products/product_10_steeldge_knife_set.md` | Product policy and spec document for SteelEdge Pro 8-Piece Knife Set |
| `policies/products/seller_marketplace_policy.md` | Placeholder seller marketplace-policy file; currently empty |
| `policies/products/terms_and_conditions.md` | Placeholder terms-and-conditions file; currently empty |

### `scripts/`

| File | Role |
|---|---|
| `scripts/docker-entrypoint.sh` | Seeds the DB if needed, normalizes log level, and starts Uvicorn |

## 17. Current Limitations And Notable Quirks

These are not guesses. They are direct observations from the tracked code.

- The codebase is designed for Azure services, but many production-focused dependencies in `requirements.txt` are not exercised by the tracked Python modules yet. Examples include `sqlalchemy`, `aioodbc`, `azure-identity`, `azure-keyvault-secrets`, OpenTelemetry packages, `rich`, and `pydantic-settings`.
- `.env.example` includes `APP_ENV` and `RAG_TOP_K`, but the current Python code does not read them.
- Several policy files referenced by naming convention are still empty placeholders, so company/legal-policy answers are thinner than product and return-policy answers.
- The LLM routing prompt still lists `mixed`, but the graph does not have a dedicated `mixed` path.
- `.dockerignore` excludes `*.md`, which means documentation and markdown policy files are not part of the default Docker build context unless handled another way. That matters for the local markdown RAG fallback.
- Conversation history is short-lived and request-bound. There is no conversation table, no session replay, and no resume feature.
- The evaluation runner lives at `chatbot/tests/evaluate.py`, not at the repository root.

## 18. Phase 2 Direction

The current repository is a solid Phase 1 support bot, and the likely next steps are clear from the code structure:

- migrate direct Python tools toward reusable MCP-style tool boundaries
- add persistent conversation storage and session replay
- add a usage-credit or quota model
- harden production configuration so cloud-only and local-only paths are cleaner and less coupled
- expand the currently empty policy placeholders into real company, privacy, and marketplace content

For now, the core of the system is already present: authentication, routing, live customer data access, policy retrieval, grounded response generation, containerization, Kubernetes manifests, and a real test harness.
