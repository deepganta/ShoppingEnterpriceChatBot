# A to Z Shopping Services — ShopSmart Chatbot — Project Overview

> This document is the living reference for the entire project. It covers what we are building, why every decision was made, what every file does, the current build state, and what comes next. Update it whenever a major component is added or changed.

**Company:** A to Z Shopping Services | **Platform:** AtoZ (ShopSmart internally) | **HQ:** Austin, Texas

---

## 1. What We Are Building

**A to Z Shopping Services** is an Amazon-like e-commerce marketplace. The immediate deliverable is a **customer-facing AI chatbot** that handles the following interactions in real time:

| Customer Action | What the Chatbot Does |
|---|---|
| Log in | Identifies the customer, loads their profile, orders, and addresses |
| "Show my orders" | Queries order history with product names, dates, status, and delivery info |
| "I want to return [product]" | Checks return window eligibility, collects return reason, guides the customer through the process |
| "What is the return policy for X?" | Retrieves and explains the product-specific policy from the knowledge base |
| "Where is my refund?" | Looks up refund transaction status |
| "What are the specs of X?" | Returns product features, price, stock status, seller info |
| "Is X in stock?" | Queries live stock status from the database |

The chatbot is **not a scripted IVR**. It is a conversational AI that queries a live SQLite database for customer and order data, and uses **RAG (Retrieval Augmented Generation)** to answer policy questions from a curated set of markdown policy documents.

---

## 2. System Architecture

```
┌─────────────────────────────────────────────────────┐
│                    Customer                          │
│           (logs in, types messages)                  │
└───────────────────────┬─────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────┐
│              AI Chatbot (LLM Layer)                  │
│  - Understands intent                                │
│  - Decides: query DB or retrieve policy doc          │
│  - Generates natural language response               │
└──────────┬──────────────────────┬────────────────────┘
           │                      │
           ▼                      ▼
┌──────────────────┐   ┌──────────────────────────────┐
│  SQLite Database │   │  Policy Knowledge Base (RAG) │
│  (ecommerce.db)  │   │  (markdown policy documents) │
│                  │   │                              │
│  - Customer data │   │  - platform_policy.md        │
│  - Orders        │   │  - 10 product policy files   │
│  - Products      │   │  - policy_index.md           │
│  - Returns       │   │                              │
│  - Refunds       │   │  Chatbot retrieves relevant  │
│  - Reviews       │   │  chunks before answering     │
└──────────────────┘   └──────────────────────────────┘
```

**Two separate data systems work together:**
- The **database** answers factual, customer-specific questions ("Is my order returnable?", "What is my delivery date?")
- The **policy knowledge base** answers rule-based questions ("What condition does the item need to be in?", "Who pays return shipping?")

The chatbot decides which to use based on intent. For return eligibility checks it uses **both** — the DB to get the delivery date and the policy to get the return window — and cross-references them.

---

## 3. Technology Stack & Decisions

### Full Azure Stack (Production)

| Component | Azure Service | Purpose |
|-----------|--------------|---------|
| LLM | Azure OpenAI (GPT-4o) | Chat completions — accuracy is the priority |
| Embeddings | Azure OpenAI (text-embedding-3-large) | Converts policy document chunks to vectors for RAG |
| **Input Safety** | **Azure AI Content Safety — Prompt Shield** | Detects prompt injection and jailbreak attempts using Microsoft's trained ML model. Runs before every LLM call. |
| **Content Moderation** | **Azure AI Content Safety — Text Analysis** | Scores input and output for hate/violence/sexual/self-harm (0–6 severity). Blocks above configurable threshold. |
| Vector Database | Azure AI Search — **Free tier F1** | Stores and searches embedded policy chunks. Free tier is sufficient (3 indexes, 50MB, 10K docs). |
| SQL Database | Azure SQL — **Free offer** | Stores all customer/order/product data. Free 32GB/12 months. |
| Deployment | Azure **Container Apps** | Hosts the chatbot API. Serverless, free tier. Replaces AKS. |
| Secrets | Azure Key Vault | API keys and connection strings. ~$0 at dev volume. |
| Monitoring | Azure Monitor + App Insights — **Free tier** | Logs and traces. 5GB/month free. |
| Auth (services) | Azure Managed Identity | Service-to-service auth — no credentials in code. |

> **Note:** $200 Azure OpenAI credit. All other Azure services run on free tiers. Azure Content Safety has a free tier (5,000 text records/month) which covers development volume.

### Full Safety Pipeline (Industrial Standard)

```
Customer Message
       │
       ▼
① Azure Content Safety — Prompt Shield
   Microsoft ML model: is this a prompt injection or jailbreak?
   If UNSAFE → block immediately, log attempt
       │ safe
       ▼
② Azure Content Safety — Text Analysis
   Scores: hate | violence | sexual | self-harm (0–6 each)
   If any score ≥ threshold → block, return safe error
       │ safe
       ▼
③ Custom Regex Sanitizer (free, instant)
   - Cross-user data probing patterns
   - Out-of-scope request patterns
   - Platform-specific business rules
       │ safe
       ▼
④ Auth Guard
   Customer identity confirmed, context loaded
       │
       ▼
⑤ LLM Judge (GPT-4o)
   Routes to: SQL | RAG | Both
       │
       ▼
⑥ SQL Tool / RAG Tool
   Retrieves data and/or policy chunks
       │
       ▼
⑦ GPT-4o Response Generator
   Produces natural language answer
       │
       ▼
⑧ Azure Content Safety — Output Check
   Screen LLM response before it reaches customer
   If unsafe → replace with safe fallback message
       │
       ▼
  Response to Customer
```

### Orchestration Layer

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Agent Graph | **LangGraph** | Core decision engine — routes between SQL path and RAG path, manages conversation state and multi-turn memory |
| LLM Interface | **LangChain (langchain-openai)** | Wraps Azure OpenAI in prompt templates, output parsers, tool definitions |
| Tool Definitions | **LangChain Tools** | `query_database` tool (hits Azure SQL), `retrieve_policy` tool (hits Azure AI Search) |
| API Framework | **FastAPI** | REST endpoint that receives customer messages and returns chatbot responses |

### How LangGraph Drives the Chatbot

```
Customer message
      │
      ▼
┌─────────────────────────────────────────────────────┐
│              LangGraph State Machine                 │
│                                                      │
│  Node 1: Intent Classifier                          │
│    → Is this a customer-data question?  ──► Node 2  │
│    → Is this a policy question?         ──► Node 3  │
│    → Is this both?                      ──► Both     │
│                                                      │
│  Node 2: SQL Query Tool                             │
│    → Build SQL query from intent                    │
│    → Execute against Azure SQL                      │
│    → Return structured result                       │
│                                                      │
│  Node 3: RAG Retrieval Tool                        │
│    → Embed customer query                           │
│    → Search Azure AI Search index                  │
│    → Return top-K policy chunks                     │
│                                                      │
│  Node 4: Response Generator                        │
│    → Combine SQL result + policy chunks             │
│    → Call GPT-4o with context                       │
│    → Return natural language response               │
└─────────────────────────────────────────────────────┘
```

### Local Development

SQLite (via `setup_db.py`) is used locally only — it mirrors the Azure SQL schema exactly. No Azure account is required to run the project in development mode. All Azure services are swapped in via environment variables when deployed.

### Why Markdown for Policies
Policies are prose documents with nuance — conditions, exceptions, edge cases, FAQs. Storing them as structured SQL rows loses the natural language context. Markdown chunks cleanly for embedding, is human-readable, and is version-controlled. Every policy file follows a consistent section structure so RAG retrieval is predictable.

### Git Branching (main / dev-1 / dev-2)
Two developers work in parallel on completely separate file domains. Branch isolation prevents conflicts and ensures `main` is always stable. The Manager reviews each branch before merging.

---

## 4. Team Structure

| Role | Agent | Branch | Domain |
|------|-------|--------|--------|
| Manager | Claude (this instance) | `main` | Planning, task design, code review, merge approval |
| Developer 1 | OpenAI Codex | `dev-1` | Database — schema, seed data, setup scripts |
| Developer 2 | Google Gemini | `dev-2` | Policy docs — platform policy, product policies, RAG index |

**Manager responsibilities:**
- Writes all task specs into `communication.md`
- Does not write code
- Reviews developer output against the spec before approving merge
- Owns `main` — all merges go through the Manager

**Developer responsibilities:**
- Read task from `communication.md`
- Work only on their assigned branch
- Report `[DONE]` with commit hash back into `communication.md`
- Never touch the other developer's file domain

---

## 5. File Inventory

### Project Root

| File | Purpose |
|------|---------|
| `communication.md` | Team hub — all task assignments, developer reports, manager reviews, and merge decisions live here. The single source of truth for project progress. |
| `PROJECT_OVERVIEW.md` | This file. Living reference for the full project. |
| `requirements.txt` | All Python dependencies with version pins. Organized by category with comments explaining why each package is needed. Install with `pip install -r requirements.txt`. |
| `.env.example` | Template for all required environment variables. Copy to `.env` for local dev. In production, all values come from Azure Key Vault. Never commit `.env`. |

---

### `database/` — Owned by Dev-1 (branch: `dev-1`)

| File | Purpose |
|------|---------|
| `database/schema.sql` | Full SQLite schema — 22 `CREATE TABLE` statements covering every domain of the customer journey. Run this first to set up the DB structure. |
| `database/seed_data.sql` | Realistic fake data — 3 sellers, 8 categories, 10 products, 5 customers, 10 orders, return requests, refund transactions, reviews, notifications. Run after `schema.sql`. |
| `database/setup_db.py` | Python script that deletes and recreates `ecommerce.db` by running `schema.sql` then `seed_data.sql`. Prints a row-count table for all 22 tables and runs `PRAGMA foreign_key_check`. Exit code 0 = clean, 1 = FK violations. Run: `python3 database/setup_db.py` |
| `database/ecommerce.db` | Generated file (not committed). Created by `setup_db.py`. This is the live SQLite database the chatbot queries. |

**How to recreate the database at any time:**
```bash
python3 database/setup_db.py
```

---

### `policies/` — Owned by Dev-2 (branch: `dev-2`)

| File | Purpose |
|------|---------|
| `policies/platform_policy.md` | Platform-wide rules for A to Z Shopping Services. Covers: return eligibility, all 7 return reason codes, item condition definitions, refund timelines by payment method, non-returnable categories, step-by-step return process, dispute resolution, restocking fees, warranty vs return distinction, privacy, and payment security. |
| `policies/policy_index.md` | Master RAG entry point. Contains a table of all 10 products (return window, reason codes, refund type) and all 8 company policy documents. Includes platform-wide override rules and a chatbot decision tree for return requests. The chatbot always loads this first. |
| `policies/products/product_01_novastar_x20.md` | NovaStar X20 Smartphone — 15-day return, full refund, 15% restocking if opened + changed_mind. IMEI registered = non-returnable. Conditional shipping: platform pays if defective, customer pays if changed_mind. |
| `policies/products/product_02_techbook_pro15.md` | TechBook Pro 15 Laptop — 30-day return, full refund, any condition, 0% restocking. Platform pays return shipping. Accidental damage not covered. |
| `policies/products/product_03_soundwave_anc.md` | SoundWave Pro ANC Headphones — 30-day return, full refund, any condition. Ear cushions and cables covered under 12-month warranty. |
| `policies/products/product_04_swiftstride_shoes.md` | SwiftStride Runner Pro Shoes — 30-day return, unworn with tags, full refund. Outdoor wear on outsole voids return. |
| `policies/products/product_05_brewmaster_coffee.md` | BrewMaster Elite Coffee Maker — 30-day return, any condition, full refund. Coffee residue inside = rejected on hygiene grounds. |
| `policies/products/product_06_art_of_clean_code.md` | The Art of Clean Code (Book) — 7-day return, unopened only, store credit. Broken shrink wrap = instant rejection. |
| `policies/products/product_07_ergoplus_chair.md` | ErgoPlus Mesh Office Chair — 30-day return, fully unassembled, full refund. One bolt inserted = assembled = non-returnable. |
| `policies/products/product_08_glowlab_skincare.md` | GlowLab Advanced Skincare Set — 15-day return, unopened hygiene seal, store credit. One broken seal in the set voids the entire set. |
| `policies/products/product_09_cyber_quest_2025.md` | Cyber Quest 2025 (Video Game) — 15-day return, unopened, store credit. Download code redeemed = non-returnable regardless of disc condition. |
| `policies/products/product_10_steeldge_knife_set.md` | SteelEdge Pro 8-Piece Knife Set — 30-day return, any condition, full refund. All 8 knives + block must be returned. Partial sets rejected. |
| `policies/company/about_company.md` | *(TASK-003 — pending)* Company overview, mission, business model, A-to-Z Guarantee summary, compliance posture. |
| `policies/company/terms_and_conditions.md` | *(TASK-003 — pending)* Full legal T&C — account rules, prohibited activities, IP ownership, liability limits, governing law. |
| `policies/company/privacy_policy.md` | *(TASK-003 — pending)* Data collection, use, storage, sharing, retention, CCPA/GDPR alignment, customer rights. |
| `policies/company/cookie_policy.md` | *(TASK-003 — pending)* Cookie types, third-party cookies, opt-out instructions. |
| `policies/company/buyer_protection_policy.md` | *(TASK-003 — pending)* A-to-Z Guarantee: coverage, claim process, resolution timelines, escalation. |
| `policies/company/seller_marketplace_policy.md` | *(TASK-003 — pending)* Seller rules, prohibited items, performance standards, how customers report bad sellers. |
| `policies/company/data_protection_policy.md` | *(TASK-003 — pending)* Encryption standards, access controls, breach response, Azure DPA, PCI-DSS compliance. |
| `policies/company/intellectual_property_policy.md` | *(TASK-003 — pending)* Platform ownership, DMCA process, trademark, prohibited scraping/reproduction. |

---

## 6. Database Schema — Table Reference

The database has **22 tables** organized into 5 domains:

### Customer Domain
| Table | What It Stores |
|-------|---------------|
| `customers` | Customer account: name, email, password hash, loyalty tier, total orders/spend, login history |
| `customer_addresses` | Shipping and billing addresses per customer (multiple per customer, default flags) |
| `payment_methods` | Tokenized payment methods: credit/debit cards, UPI, wallet, COD |

### Catalog Domain
| Table | What It Stores |
|-------|---------------|
| `sellers` | Marketplace sellers — business name, rating, fulfillment type, contact, default return window |
| `categories` | Hierarchical product categories (parent/child via `parent_category_id` self-reference) |
| `products` | Full product record — name, brand, SKU, price, discount, stock, dimensions, warranty, flags |
| `product_images` | Multiple images per product with primary flag and display ordering |
| `product_features` | Key-value specs grouped by feature group (e.g. Display > Refresh Rate > 120Hz) |
| `return_policies` | Per-product return rules: window days, condition required, eligible reason codes, refund type, restocking fee, shipping responsibility, non-returnable conditions |

### Shopping Domain
| Table | What It Stores |
|-------|---------------|
| `cart_items` | Items in a customer's active cart or saved-for-later list |
| `wishlists` | Named customer wishlists (public or private) |
| `wishlist_items` | Products added to a wishlist with optional note |
| `coupons` | Discount codes: percent/fixed/free shipping, validity window, usage limits |
| `customer_coupon_usage` | Audit of which customer used which coupon on which order |

### Order Domain
| Table | What It Stores |
|-------|---------------|
| `orders` | Full order record: status, payment status, pricing breakdown, shipping details, tracking, delivery dates |
| `order_items` | Line items per order: product, seller, quantity, price, discount, tax, item-level status |
| `order_status_history` | Full audit trail of every status change on an order |
| `shipment_tracking` | Individual carrier scan events (picked up → in transit → out for delivery → delivered) |

### Returns & Refunds Domain
| Table | What It Stores |
|-------|---------------|
| `return_requests` | Return request lifecycle: reason code, condition reported, preferred resolution, status from pending to completed/rejected |
| `refund_transactions` | Financial refund record: amount, method, status, payment reference, completion timestamp |

### Reviews & Engagement Domain
| Table | What It Stores |
|-------|---------------|
| `product_reviews` | Customer reviews: rating, title, body, pros/cons, verified purchase flag, helpful votes |
| `customer_notifications` | In-app notifications for order updates, return updates, refund processing, promos |

---

## 7. The 10 Products — Quick Reference

| # | Product | SKU | Price | Seller | Return Window | Refund | Restocking |
|---|---------|-----|-------|--------|--------------|--------|------------|
| 1 | NovaStar X20 Smartphone | NS-X20-BLK | $799.99 | TechVault | 15 days | Full | 15% if opened + changed_mind |
| 2 | TechBook Pro 15 Laptop | TB-PRO15-SLV | $1,199.99 | TechVault | 30 days | Full | 0% |
| 3 | SoundWave Pro ANC Headphones | SW-ANC-PRO | $299.99 | TechVault | 30 days | Full | 0% |
| 4 | SwiftStride Runner Pro Shoes | SS-RUN-PRO-10 | $129.99 | FashionForward | 30 days | Full | 0% |
| 5 | BrewMaster Elite Coffee Maker | BM-ELITE-BLK | $189.99 | HomeEssentials | 30 days | Full | 0% |
| 6 | The Art of Clean Code (Book) | BOOK-TACC-2025 | $24.99 | HomeEssentials | 7 days | Store Credit | 0% |
| 7 | ErgoPlus Mesh Office Chair | EP-MESH-CHR-BLK | $349.99 | HomeEssentials | 30 days | Full | 0% |
| 8 | GlowLab Advanced Skincare Set | GL-ADV-SET-30ML | $79.99 | FashionForward | 15 days | Store Credit | 0% |
| 9 | Cyber Quest 2025 (Video Game) | CQ-2025-PS5 | $59.99 | TechVault | 15 days | Store Credit | 0% |
| 10 | SteelEdge Pro 8-Piece Knife Set | SE-PRO-8PC | $149.99 | HomeEssentials | 30 days | Full | 0% |

**Return window is always measured from `actual_delivery_date` in the `orders` table — not the order date.**

---

## 8. Seed Data — What's in the Database

| Entity | Count | Key Details |
|--------|-------|-------------|
| Sellers | 3 | TechVault (platform-fulfilled), FashionForward (seller-fulfilled), HomeEssentials (platform-fulfilled) |
| Categories | 8 | 5 parent (Electronics, Apparel, Kitchen & Home, Books, Gaming) + 3 child (Smartphones, Laptops, Headphones) |
| Products | 10 | All active, with images, features, and return policies |
| Customers | 5 | Alice (gold), Bob (prime), Carol (standard), David (silver), Emma (gold) |
| Addresses | 8 | Multiple addresses per customer; home/work/other labels |
| Payment Methods | 7 | Visa, Mastercard, Amex, Debit (Visa), UPI, COD |
| Coupons | 2 | SAVE10 (10% off), FREESHIP (free shipping) |
| Orders | 10 | Mix of: delivered-in-window, delivered-past-window, out-for-delivery, return-initiated, refunded, cancelled |
| Order Items | ~15 | Spread across orders, varied products |
| Order Status History | Full trail | Every order has status progression events |
| Shipment Tracking | Full trail | Carrier scan events per delivered order |
| Return Requests | 3 | pending, completed, rejected |
| Refund Transactions | 2 | 1 original payment refund, 1 store credit |
| Reviews | 5 | Verified purchases across 3 products |
| Notifications | 5 | One per notification type |

---

## 9. Build Progress

| Component | Status | Notes |
|-----------|--------|-------|
| `communication.md` — team hub | ✅ Live | Single source of truth for all tasks |
| `requirements.txt` | ✅ Complete | Azure, LangChain, LangGraph, Cohere, sentence-transformers |
| `.env.example` | ✅ Complete | All Azure credential placeholders |
| `PROJECT_OVERVIEW.md` | ✅ Complete | This file — updated continuously |
| `database/schema.sql` — 22 tables | ✅ Verified & Merged | FK check clean, all indexes present |
| `database/seed_data.sql` | ✅ Verified & Merged | 5 customers, 10 products, 10 orders, returns, refunds |
| `database/setup_db.py` | ✅ Verified & Merged | Run once to recreate `ecommerce.db` |
| `policies/` — 20 markdown files | ✅ On main | Platform policy, 10 product policies, 8 company legal docs, index |
| `chatbot/state.py` | ✅ Documented | ChatState TypedDict with field-level annotations |
| `chatbot/safety.py` | ✅ Documented | Azure Content Safety: Prompt Shield + Text Analysis + output check |
| `chatbot/sanitizer.py` | ✅ Documented | Regex-based cross-user probe and injection detection |
| `chatbot/auth.py` | ✅ Documented | Customer auth, dual-mode DB (SQLite/Azure SQL) |
| `chatbot/judge.py` | ✅ Documented | LLM-as-judge router with heuristic fallback |
| `chatbot/graph.py` | ✅ Documented | LangGraph StateGraph with flow diagram |
| `chatbot/tools/sql_tool.py` | ✅ Documented | 5 customer-scoped SQL intents, return eligibility math |
| `chatbot/tools/rag_tool.py` | ✅ Documented | 3-stage pipeline: hybrid search → Cohere rerank → top 5 |
| `chatbot/indexer.py` | ✅ Complete | One-time script to embed + upload policy docs to Azure AI Search |
| **All 10 pipeline tests** | ✅ **10/10 passing** | Safety, auth, routing, SQL, RAG, return eligibility |
| FastAPI chatbot endpoint | 🔲 Next — TASK-007 | REST API layer + response generator (GPT-4.1) |
| Customer login flow (API) | 🔲 TASK-007 | `POST /login` endpoint |
| End-to-end conversation testing | 🔲 TASK-008 | Simulate full chat sessions |
| Azure SQL migration | 🔲 Future | Switch from SQLite to Azure SQL in production |
| Azure Container Apps deployment | 🔲 Future | Containerise and deploy |

---

## 10. Key Design Rules (Chatbot Must Respect These)

1. **Return window starts from `actual_delivery_date`**, not `order_date`. Always use the `orders.actual_delivery_date` field.
2. **Return reason codes are validated per product.** The `return_policies.eligible_return_reasons` field is a comma-separated list of valid codes for that product. A reason not in the list = auto-reject.
3. **Item condition is evaluated on receipt**, not on the customer's word. The chatbot collects `item_condition_reported` from the customer, but final approval happens after inspection.
4. **Restocking fees are reason-dependent.** For the NovaStar Smartphone, 15% applies only on `changed_mind`. For `defective`, fee is 0%. The chatbot must check `return_policies.special_conditions` to surface this correctly.
5. **Store credit vs full refund is product-specific.** Books, skincare, and video games issue store credit only. The chatbot must not promise a full refund for these categories.
6. **Seller-fulfilled items** (FashionForward products: shoes, skincare) follow seller policy. Platform still enforces minimum standards and steps in on disputes.
7. **`ecommerce.db` is not committed.** It is generated locally by `setup_db.py`. This is intentional — the database file changes with every run.

---

## 11. Next Steps (Upcoming Tasks)

| Task | Assigned To | Description |
|------|-------------|-------------|
| TASK-003 (active) | Dev-2 | Rebrand all policies to "A to Z Shopping Services" + create 8 company policy docs |
| TASK-004 (upcoming) | Dev-1 | Build LangGraph agent graph + Azure SQL query tool (Python) |
| TASK-005 (upcoming) | Dev-2 | Build Azure AI Search RAG tool — embed all policy docs, create search index |
| TASK-006 (upcoming) | Dev-1 | Build FastAPI chatbot endpoint + Azure OpenAI integration |
| TASK-007 (upcoming) | Both | End-to-end conversation testing across all return and policy scenarios |

---

## 12. Getting Started (Local Development)

```bash
# 1. Clone and install dependencies
pip install -r requirements.txt

# 2. Set up environment
cp .env.example .env
# Edit .env with your Azure credentials

# 3. Build the local SQLite database
python3 database/setup_db.py

# 4. Verify database
# Expected output: 22 tables, all with row counts, FK check: clean
```

---

*Last updated: 2026-06-01 by Manager*
