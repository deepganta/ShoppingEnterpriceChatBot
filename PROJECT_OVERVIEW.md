# ShopSmart Chatbot — Project Overview

> This document is the living reference for the entire project. It covers what we are building, why every decision was made, what every file does, the current build state, and what comes next. Update it whenever a major component is added or changed.

---

## 1. What We Are Building

**ShopSmart** is an Amazon-like e-commerce platform. The immediate deliverable is a **customer-facing AI chatbot** that handles the following interactions in real time:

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

## 3. Technology Decisions

### SQLite
**Why:** File-based, zero server setup, fully portable. The entire database is a single `.db` file. Ideal for development and prototyping. The schema is deliberately designed to migrate to PostgreSQL with minimal changes (swap `TEXT` PKs to `UUID`, `AUTOINCREMENT` to `SERIAL`).

**Why not PostgreSQL now:** Adding a server process increases setup friction at this stage. SQLite removes that friction without limiting the schema design.

### Python (`sqlite3` standard library)
**Why:** No external dependencies. The `setup_db.py` script uses only Python's built-in `sqlite3` module. Any machine with Python 3 can run it. No `pip install` required.

### RAG (Retrieval Augmented Generation) for Policies
**Why not hardcode policies in the DB:** Policies are prose documents with nuance — conditions, exceptions, edge cases, FAQs. Storing them as structured SQL rows loses the natural language context the LLM needs to answer questions accurately. RAG lets the chatbot retrieve the relevant policy chunk and reason over it in natural language.

**Why markdown:** Markdown is human-readable, version-controllable, easy to update, and chunks cleanly for embedding. Every policy file follows a consistent section structure so the RAG retrieval is predictable.

### Git Branching (main / dev-1 / dev-2)
**Why:** Two developers (Dev-1 and Dev-2) work in parallel on completely separate file domains. Branch isolation prevents conflicts and ensures `main` is always stable. The Manager reviews each branch before merging.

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
| `policies/platform_policy.md` | Platform-wide rules that apply to all products and all customers. The chatbot loads this first for any policy question. Covers: return eligibility rules, all 7 return reason codes, item condition definitions, refund timelines by payment method, non-returnable categories, the return process step-by-step, dispute resolution, restocking fees, warranty vs return distinction, privacy, and payment security. |
| `policies/policy_index.md` | Master RAG entry point. Contains a table of all 10 products with their return window, accepted reason codes, refund type, and restocking fees. Also includes platform-wide override rules and a chatbot decision tree for return requests. The chatbot should always load this first before deciding which product policy file to retrieve. |
| `policies/products/product_01_novastar_x20.md` | NovaStar X20 Smartphone — 15-day return, full refund, 15% restocking if opened + changed_mind. Critical rule: IMEI registered = non-returnable. Conditional shipping: platform pays if defective, customer pays if changed_mind. |
| `policies/products/product_02_techbook_pro15.md` | TechBook Pro 15 Laptop — 30-day return, full refund, any condition, 0% restocking. Platform pays return shipping. Accidental damage not covered. |
| `policies/products/product_03_soundwave_anc.md` | SoundWave Pro ANC Headphones — 30-day return, full refund, any condition. Ear cushions and cables covered under 12-month warranty. |
| `policies/products/product_04_swiftstride_shoes.md` | SwiftStride Runner Pro Shoes — 30-day return, unworn with tags, full refund. Outdoor wear on outsole voids return. |
| `policies/products/product_05_brewmaster_coffee.md` | BrewMaster Elite Coffee Maker — 30-day return, any condition, full refund. Coffee residue inside = rejected on hygiene grounds. |
| `policies/products/product_06_art_of_clean_code.md` | The Art of Clean Code (Book) — 7-day return, unopened only, store credit. Broken shrink wrap = instant rejection. |
| `policies/products/product_07_ergoplus_chair.md` | ErgoPlus Mesh Office Chair — 30-day return, fully unassembled, full refund. One bolt inserted = assembled = non-returnable. |
| `policies/products/product_08_glowlab_skincare.md` | GlowLab Advanced Skincare Set — 15-day return, unopened hygiene seal, store credit. One broken seal in the set voids the entire set. |
| `policies/products/product_09_cyber_quest_2025.md` | Cyber Quest 2025 (Video Game) — 15-day return, unopened, store credit. Download code redeemed = non-returnable regardless of disc condition. |
| `policies/products/product_10_steeldge_knife_set.md` | SteelEdge Pro 8-Piece Knife Set — 30-day return, any condition, full refund. All 8 knives + block must be returned. Partial sets rejected. |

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

| Component | Status | Branch | Notes |
|-----------|--------|--------|-------|
| `communication.md` — team hub | ✅ Complete | `main` | Live and in use |
| `database/schema.sql` — 22 tables | ✅ Verified & Merged | `main` (from `dev-1`) | FK check clean |
| `database/seed_data.sql` — seed data | ✅ Verified & Merged | `main` (from `dev-1`) | All 22 tables seeded |
| `database/setup_db.py` — setup script | ✅ Verified & Merged | `main` (from `dev-1`) | Run to recreate `ecommerce.db` |
| `policies/platform_policy.md` | ⚠️ Pending Review | `dev-2` | Files delivered, awaiting formal review & merge |
| `policies/products/` — 10 product files | ⚠️ Pending Review | `dev-2` | Files delivered, awaiting formal review & merge |
| `policies/policy_index.md` | ⚠️ Pending Review | `dev-2` | Files delivered, awaiting formal review & merge |
| Chatbot LLM layer | 🔲 Not started | — | Next phase after policies are merged |
| Chatbot DB query layer | 🔲 Not started | — | Next phase |
| Chatbot RAG integration | 🔲 Not started | — | Next phase |
| Customer login flow | 🔲 Not started | — | Next phase |
| Return request flow | 🔲 Not started | — | Next phase |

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

1. **Manager review of TASK-002** (Dev-2 policy docs) — verify all 12 files against the spec, check conditional rules, confirm policy_index decision tree
2. **Merge `dev-2` into `main`** after verification
3. **TASK-003 (TBD)** — Build the chatbot query layer: Python functions that query `ecommerce.db` based on customer intent (get orders, check return eligibility, initiate return)
4. **TASK-004 (TBD)** — Build the RAG pipeline: embed policy documents, set up vector search, wire into chatbot
5. **TASK-005 (TBD)** — Build the chatbot LLM integration: connect query layer + RAG to an LLM, handle customer login context, generate responses
6. **TASK-006 (TBD)** — End-to-end testing: simulate full customer conversations covering all return scenarios

---

*Last updated: 2026-06-01 by Manager*
