# Team Communication Hub

> This file is the single source of truth for all task assignments, progress updates, and completion reports.
> All team members — Manager, Developer 1, and Developer 2 — read and write here.

---

## Team Roster

| Role | Name | Branch | Responsibility |
|------|------|--------|----------------|
| Manager | Claude (Head Manager) | `main` | Planning, task assignment, merge approval, reporting to client |
| Developer 1 | Dev-1 | `dev-1` | Assigned tasks by Manager, commits to `dev-1`, reports here |
| Developer 2 | Dev-2 | `dev-2` | Assigned tasks by Manager, commits to `dev-2`, reports here |

---

## Communication Protocol

- **Manager → Developer**: Post a new task block under `## Task Log` with status `[ASSIGNED]`
- **Developer → Manager**: Update the task block with progress notes and change status to `[IN PROGRESS]` or `[DONE]`
- **Manager Review**: Manager marks tasks `[VERIFIED]` or `[REVISION NEEDED]` after checking work
- **All timestamps**: Use format `YYYY-MM-DD HH:MM`

---

## Git Branching Workflow

```
main  ──────────────────────────────────► (always stable, Manager-controlled)
  │
  ├──► dev-1  (Developer 1 works here, commits all changes to this branch)
  │
  └──► dev-2  (Developer 2 works here, commits all changes to this branch)
```

**Rules:**
1. Developers **never commit directly to `main`**
2. Each developer works exclusively on their own branch (`dev-1` or `dev-2`)
3. When a task is complete, the developer commits all changes with a clear message and reports `[DONE]` here
4. **Manager reviews** the branch, then approves the merge into `main`
5. After merge is approved and done, Manager posts `[MERGED → main]` in the task block
6. Developers pull the latest `main` before starting the next task to stay in sync

**Commit message format developers must follow:**
```
[Dev-1] short description of what was done

- bullet point of change 1
- bullet point of change 2
```

---

## Status Legend

| Tag | Meaning |
|-----|---------|
| `[ASSIGNED]` | Task given to developer, not yet started |
| `[IN PROGRESS]` | Developer is actively working |
| `[DONE]` | Developer finished, committed to their branch, reported back |
| `[VERIFIED]` | Manager confirmed work is correct, ready to merge |
| `[MERGED → main]` | Manager merged the branch into main |
| `[REVISION NEEDED]` | Manager found issues, developer must fix and re-commit |
| `[BLOCKED]` | Developer cannot proceed — needs input |

---

## Task Log

> Tasks will appear below as they are assigned. Most recent task at the top.

---

### [ASSIGNED] TASK-001 — Database Schema & Seed Data — Dev-1
**Assigned by:** Manager
**Assigned at:** 2026-06-01 00:00
**Branch:** `dev-1`

**Context:**
We are building an Amazon-like e-commerce platform chatbot. The chatbot must be able to:
- Authenticate users and retrieve their order history
- Check whether a product is within its return window
- Surface product details, seller info, pricing, and features

**Your deliverables:**

1. `database/schema.sql` — Full SQL schema with these tables:
   - `users` — user_id, name, email, password_hash, phone, address, created_at, last_login
   - `sellers` — seller_id, seller_name, seller_rating, location, contact_email, joined_date, total_sales
   - `categories` — category_id, category_name, description
   - `products` — product_id, seller_id (FK), category_id (FK), product_name, description, price, stock_quantity, rating, review_count, image_url, created_at
   - `product_features` — feature_id, product_id (FK), feature_name, feature_value
   - `return_policies` — policy_id, product_id (FK), return_window_days, condition_required, refund_type, policy_notes
   - `orders` — order_id, user_id (FK), order_date, total_amount, status, shipping_address, delivery_date
   - `order_items` — item_id, order_id (FK), product_id (FK), quantity, unit_price, total_price
   - `returns` — return_id, order_item_id (FK), user_id (FK), request_date, reason, status, refund_amount, resolution_notes

2. `database/seed_data.sql` — Realistic fake INSERT data including:
   - 3 fake sellers
   - 5 categories (Electronics, Apparel, Kitchen, Books, Beauty & Gaming)
   - **Exactly 10 products** (see product list below)
   - Product features for each product (at least 4–6 features per product)
   - Return policy for each product (see policy windows below)
   - 3 fake users
   - 5–8 orders spread across users with order items and delivery dates in the past

3. `database/setup_db.py` — Python script using `sqlite3` that:
   - Creates `ecommerce.db` by running schema.sql then seed_data.sql
   - Prints confirmation of tables created and row counts

**The 10 products and their return windows:**
| # | Product Name | Category | Price | Return Window | Condition |
|---|---|---|---|---|---|
| 1 | NovaStar X20 Smartphone | Electronics | $799.99 | 15 days | Unopened or defective |
| 2 | TechBook Pro 15 Laptop | Electronics | $1,199.99 | 30 days | Any condition |
| 3 | SoundWave Pro ANC Headphones | Electronics | $299.99 | 30 days | Any condition |
| 4 | SwiftStride Runner Pro Shoes | Apparel | $129.99 | 30 days | Unworn with tags |
| 5 | BrewMaster Elite Coffee Maker | Kitchen | $189.99 | 30 days | Any condition |
| 6 | The Art of Clean Code (Book) | Books | $24.99 | 7 days | Unopened only |
| 7 | ErgoPlus Mesh Office Chair | Furniture | $349.99 | 30 days | Unassembled only |
| 8 | GlowLab Advanced Skincare Set | Beauty | $79.99 | 15 days | Unopened only |
| 9 | Cyber Quest 2025 (Video Game) | Gaming | $59.99 | 15 days | Unopened only |
| 10 | SteelEdge Pro Knife Set | Kitchen | $149.99 | 30 days | Any condition |

**Done criteria:**
- All files created in `database/` folder
- `setup_db.py` runs without errors and creates `ecommerce.db`
- All 9 tables created, all 10 products inserted with features and return policies
- Report back with commit hash and list of files created

---

### [ASSIGNED] TASK-002 — Policy Documentation for RAG — Dev-2
**Assigned by:** Manager
**Assigned at:** 2026-06-01 00:00
**Branch:** `dev-2`

**Context:**
We are building an Amazon-like e-commerce platform chatbot. The chatbot will use RAG (Retrieval Augmented Generation) to answer customer questions about policies. You are building the policy knowledge base that the chatbot will retrieve from.

**Your deliverables:**

1. `policies/platform_policy.md` — General platform-wide policy document covering:
   - Overall return & refund philosophy
   - How to initiate a return
   - Refund processing timelines (3–5 business days)
   - Exceptions and non-returnable item types
   - Seller responsibility vs platform responsibility
   - Dispute resolution process
   - Privacy and data policy summary
   - Payment security statement

2. One file per product in `policies/products/` — **10 files total**, named `product_01_novastar_x20.md` through `product_10_steeldge_knife_set.md`:
   Each file must include these sections:
   - `## Product Overview` — name, category, price, seller, brief description
   - `## Return Policy` — return window in days, eligible conditions, what voids the return
   - `## Refund Details` — refund type (full/partial/store credit), timeline, how it's processed
   - `## Warranty` — warranty period and what it covers
   - `## Special Notes` — anything a customer service chatbot should know (e.g. "digital games are non-returnable if download code is used")
   - `## FAQ` — 3–5 realistic customer questions with answers for this product

3. `policies/policy_index.md` — A master index listing all policy files, what each covers, and key facts (return window, refund type) in a table — this is the top-level RAG entry point.

**The 10 products (must match Dev-1's database exactly):**
| # | Product | Return Window | Condition | Refund Type |
|---|---|---|---|---|
| 1 | NovaStar X20 Smartphone | 15 days | Unopened or defective | Full refund |
| 2 | TechBook Pro 15 Laptop | 30 days | Any condition | Full refund |
| 3 | SoundWave Pro ANC Headphones | 30 days | Any condition | Full refund |
| 4 | SwiftStride Runner Pro Shoes | 30 days | Unworn with tags | Full refund |
| 5 | BrewMaster Elite Coffee Maker | 30 days | Any condition | Full refund |
| 6 | The Art of Clean Code (Book) | 7 days | Unopened only | Store credit |
| 7 | ErgoPlus Mesh Office Chair | 30 days | Unassembled only | Full refund |
| 8 | GlowLab Advanced Skincare Set | 15 days | Unopened only | Store credit |
| 9 | Cyber Quest 2025 (Video Game) | 15 days | Unopened only | Store credit |
| 10 | SteelEdge Pro Knife Set | 30 days | Any condition | Full refund |

**Done criteria:**
- `policies/platform_policy.md` created with all sections
- All 10 product policy files created under `policies/products/`
- `policies/policy_index.md` created with master table
- All documents are detailed enough to answer real customer questions
- Report back with commit hash and list of files created

---

## Notes & Decisions

> Shared context, architectural decisions, or clarifications that affect the whole team.

**2026-06-01 — Manager:**
- Database uses SQLite for portability (no server setup needed)
- Dev-1 and Dev-2 are working in parallel. Dev-1 owns `database/`, Dev-2 owns `policies/`. No file overlap expected.
- Products and return windows are defined in TASK-001 and TASK-002 above — both developers must use identical product names, prices, and return windows to ensure the chatbot's database and policy docs stay in sync.
- Schema uses UUIDs for user/order/product/seller primary keys for future scalability.
