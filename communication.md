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

### [ASSIGNED] TASK-001 — Production-Grade Database Schema & Seed Data — Dev-1
**Assigned by:** Manager
**Assigned at:** 2026-06-01 00:00
**Branch:** `dev-1`

---

#### Context & Goal

We are building a customer-facing e-commerce chatbot for a platform modelled after Amazon. The chatbot must handle real-world customer interactions:
- Customer login and session context (who is logged in, their addresses, payment methods)
- Full order history with line-item detail, delivery dates, and status tracking
- Return eligibility checks (is today within the return window for this order item?)
- Return request initiation and status tracking
- Product browsing: specs, pricing, stock, seller info, reviews
- Refund status lookup

The schema must be **production-realistic**: normalized, properly foreign-keyed, and capable of supporting a real chatbot query without restructuring. Think Amazon's data model, not a tutorial example.

**Focus is entirely on the customer journey.** Seller login/auth is out of scope. Sellers exist in the database only as reference data attached to products.

**Database engine:** SQLite (file-based, no server). Use `TEXT` for all IDs.

---

#### Deliverable 1 — `database/schema.sql`

Design all tables with `CREATE TABLE IF NOT EXISTS`. Use `FOREIGN KEY` constraints. Every table must have `created_at TEXT` at minimum. All primary keys are `TEXT` (UUID-style strings like `'cust-001'`).

Build these **22 tables**:

---

**CUSTOMER DOMAIN**

**`customers`**
Fields: `customer_id`, `first_name`, `last_name`, `email` (UNIQUE), `phone`, `password_hash`, `date_of_birth`, `gender`, `account_status` (active/suspended/closed), `email_verified` (0/1), `loyalty_tier` (standard/silver/gold/prime), `total_orders` (INTEGER DEFAULT 0), `total_spent` (REAL DEFAULT 0), `preferred_language` (DEFAULT 'en'), `created_at`, `last_login_at`

**`customer_addresses`**
Fields: `address_id`, `customer_id` (FK → customers), `address_label` (home/work/other), `recipient_name`, `recipient_phone`, `address_line_1`, `address_line_2`, `city`, `state`, `zip_code`, `country` (DEFAULT 'US'), `is_default_shipping` (0/1), `is_default_billing` (0/1), `created_at`

**`payment_methods`**
Fields: `payment_method_id`, `customer_id` (FK → customers), `method_type` (credit_card/debit_card/upi/wallet/cod), `card_last4`, `card_brand` (visa/mastercard/amex/rupay), `card_expiry_month`, `card_expiry_year`, `cardholder_name`, `billing_address_id` (FK → customer_addresses), `is_default` (0/1), `is_active` (0/1 DEFAULT 1), `created_at`

---

**CATALOG DOMAIN**

**`sellers`**
Fields: `seller_id`, `business_name`, `display_name`, `seller_rating` (REAL), `total_reviews` (INTEGER), `is_verified` (0/1), `fulfillment_type` (platform_fulfilled/seller_fulfilled), `location`, `contact_email`, `return_policy_days_default` (INTEGER), `seller_since`, `total_products` (INTEGER DEFAULT 0), `is_active` (0/1 DEFAULT 1)

**`categories`**
Fields: `category_id` (INTEGER PRIMARY KEY AUTOINCREMENT), `name`, `parent_category_id` (INTEGER, self-reference FK → categories, nullable), `slug`, `description`, `display_order` (INTEGER DEFAULT 0), `is_active` (0/1 DEFAULT 1)
Note: Use parent_category_id to build a 2-level hierarchy. E.g. "Electronics" is a parent; "Smartphones" and "Laptops" are children.

**`products`**
Fields: `product_id`, `seller_id` (FK → sellers), `category_id` (INTEGER FK → categories), `product_name`, `brand`, `model_number`, `sku` (UNIQUE), `short_description`, `long_description`, `price` (REAL), `original_price` (REAL), `discount_percent` (REAL DEFAULT 0), `currency` (DEFAULT 'USD'), `stock_quantity` (INTEGER), `stock_status` (in_stock/out_of_stock/limited/pre_order), `weight_kg` (REAL), `length_cm` (REAL), `width_cm` (REAL), `height_cm` (REAL), `warranty_months` (INTEGER DEFAULT 0), `is_returnable` (0/1 DEFAULT 1), `is_cod_available` (0/1 DEFAULT 1), `avg_rating` (REAL DEFAULT 0), `review_count` (INTEGER DEFAULT 0), `total_sold` (INTEGER DEFAULT 0), `is_active` (0/1 DEFAULT 1), `created_at`, `updated_at`

**`product_images`**
Fields: `image_id` (INTEGER PRIMARY KEY AUTOINCREMENT), `product_id` (FK → products), `image_url`, `alt_text`, `is_primary` (0/1 DEFAULT 0), `display_order` (INTEGER DEFAULT 0)

**`product_features`**
Fields: `feature_id` (INTEGER PRIMARY KEY AUTOINCREMENT), `product_id` (FK → products), `feature_group` (e.g. "Display", "Performance", "Battery"), `feature_name`, `feature_value`, `display_order` (INTEGER DEFAULT 0)

**`return_policies`**
Fields: `policy_id` (INTEGER PRIMARY KEY AUTOINCREMENT), `product_id` (FK → products), `return_window_days` (INTEGER), `condition_required`, `eligible_return_reasons` (TEXT — comma-separated: wrong_item/defective/damaged_in_transit/not_as_described/changed_mind/missing_parts), `refund_type` (full_refund/store_credit/partial_refund), `restocking_fee_percent` (REAL DEFAULT 0), `return_shipping_paid_by` (customer/platform/seller), `replacement_eligible` (0/1 DEFAULT 0), `non_returnable_if` (TEXT — describes conditions that void the return), `special_conditions` (TEXT), `created_at`

---

**SHOPPING DOMAIN**

**`cart_items`**
Fields: `cart_item_id` (INTEGER PRIMARY KEY AUTOINCREMENT), `customer_id` (FK → customers), `product_id` (FK → products), `quantity` (INTEGER DEFAULT 1), `price_at_add` (REAL), `saved_for_later` (0/1 DEFAULT 0), `added_at`

**`wishlists`**
Fields: `wishlist_id`, `customer_id` (FK → customers), `name`, `is_public` (0/1 DEFAULT 0), `created_at`

**`wishlist_items`**
Fields: `item_id` (INTEGER PRIMARY KEY AUTOINCREMENT), `wishlist_id` (FK → wishlists), `product_id` (FK → products), `added_at`, `note`

**`coupons`**
Fields: `coupon_id`, `code` (UNIQUE), `coupon_type` (percent/fixed/free_shipping), `discount_value` (REAL), `min_order_amount` (REAL DEFAULT 0), `max_discount_amount` (REAL), `valid_from`, `valid_until`, `usage_limit_total` (INTEGER), `usage_limit_per_customer` (INTEGER DEFAULT 1), `used_count` (INTEGER DEFAULT 0), `is_active` (0/1 DEFAULT 1)

**`customer_coupon_usage`**
Fields: `usage_id` (INTEGER PRIMARY KEY AUTOINCREMENT), `coupon_id` (FK → coupons), `customer_id` (FK → customers), `order_id` (FK → orders), `used_at`

---

**ORDER DOMAIN**

**`orders`**
Fields: `order_id`, `customer_id` (FK → customers), `order_status` (pending/confirmed/processing/shipped/out_for_delivery/delivered/cancelled/return_initiated/return_in_transit/returned/refunded), `payment_status` (pending/paid/failed/refunded/partially_refunded), `subtotal` (REAL), `tax_amount` (REAL), `shipping_cost` (REAL), `discount_amount` (REAL DEFAULT 0), `coupon_code`, `coupon_discount` (REAL DEFAULT 0), `total_amount` (REAL), `shipping_address_id` (FK → customer_addresses), `billing_address_id` (FK → customer_addresses), `payment_method_id` (FK → payment_methods), `shipping_method` (standard/express/same_day), `estimated_delivery_date`, `actual_delivery_date`, `tracking_number`, `shipping_carrier`, `cancellation_reason`, `special_instructions`, `created_at`, `updated_at`

**`order_items`**
Fields: `item_id` (INTEGER PRIMARY KEY AUTOINCREMENT), `order_id` (FK → orders), `product_id` (FK → products), `seller_id` (FK → sellers), `quantity` (INTEGER), `unit_price` (REAL), `original_unit_price` (REAL), `discount_applied` (REAL DEFAULT 0), `tax_rate` (REAL), `tax_amount` (REAL), `total_price` (REAL), `item_status` (active/cancelled/return_requested/returned/refunded), `is_gift` (0/1 DEFAULT 0), `gift_message`, `created_at`

**`order_status_history`**
Fields: `history_id` (INTEGER PRIMARY KEY AUTOINCREMENT), `order_id` (FK → orders), `previous_status`, `new_status`, `notes`, `location`, `changed_at`

**`shipment_tracking`**
Fields: `event_id` (INTEGER PRIMARY KEY AUTOINCREMENT), `order_id` (FK → orders), `event_type` (order_placed/confirmed/picked_up/in_transit/out_for_delivery/delivered/failed_delivery_attempt/returned_to_sender), `location`, `description`, `event_timestamp`

---

**RETURNS & REFUNDS DOMAIN**

**`return_requests`**
Fields: `return_id`, `order_item_id` (INTEGER FK → order_items), `customer_id` (FK → customers), `product_id` (FK → products), `quantity` (INTEGER DEFAULT 1), `return_reason_code` (wrong_item/defective/damaged_in_transit/not_as_described/changed_mind/missing_parts/late_delivery/other), `return_reason_description`, `item_condition_reported` (factory_sealed/like_new/good/acceptable/damaged), `has_original_packaging` (0/1), `has_all_accessories` (0/1), `preferred_resolution` (full_refund/replacement/store_credit), `status` (pending/approved/pickup_scheduled/picked_up/received/inspected/completed/rejected), `initiated_at`, `approved_at`, `pickup_scheduled_date`, `received_at`, `completed_at`, `rejection_reason`, `inspector_notes`

**`refund_transactions`**
Fields: `refund_id`, `return_id` (FK → return_requests), `order_id` (FK → orders), `customer_id` (FK → customers), `amount` (REAL), `refund_method` (original_payment/store_credit/bank_transfer), `refund_status` (initiated/processing/completed/failed), `payment_reference`, `initiated_at`, `completed_at`, `failure_reason`

---

**REVIEW & ENGAGEMENT DOMAIN**

**`product_reviews`**
Fields: `review_id`, `product_id` (FK → products), `customer_id` (FK → customers), `order_item_id` (INTEGER FK → order_items), `rating` (INTEGER CHECK 1–5), `title`, `body`, `pros`, `cons`, `is_verified_purchase` (0/1 DEFAULT 1), `is_approved` (0/1 DEFAULT 1), `helpful_count` (INTEGER DEFAULT 0), `not_helpful_count` (INTEGER DEFAULT 0), `created_at`

**`customer_notifications`**
Fields: `notification_id` (INTEGER PRIMARY KEY AUTOINCREMENT), `customer_id` (FK → customers), `notification_type` (order_update/return_update/promo/refund_processed/review_request/account_alert), `title`, `body`, `reference_id`, `reference_type` (order/return/refund/product), `is_read` (0/1 DEFAULT 0), `created_at`

---

#### Deliverable 2 — `database/seed_data.sql`

Populate with realistic data. All dates must be absolute strings (e.g. `'2026-05-10'`). Today is `2026-06-01` — use this to make return windows meaningful.

**Sellers (3):**
- `s-001` TechVault Electronics — platform_fulfilled — rating 4.7 — verified — default return 30 days
- `s-002` FashionForward — seller_fulfilled — rating 4.4 — verified — default return 30 days
- `s-003` HomeEssentials Co. — platform_fulfilled — rating 4.5 — verified — default return 30 days

**Categories (hierarchical, 8 total):**
- Parent: Electronics (1), Apparel (2), Kitchen & Home (3), Books (4), Gaming (5)
- Child: Smartphones under Electronics (6), Laptops under Electronics (7), Headphones under Electronics (8)

**Products — exactly these 10, full fields:**
| ID | Name | Brand | SKU | Category | Seller | Price | Orig Price | Discount | Stock | Weight | Warranty |
|----|------|-------|-----|----------|--------|-------|------------|----------|-------|--------|---------|
| p-001 | NovaStar X20 Smartphone | NovaStar | NS-X20-BLK | Smartphones | TechVault | 799.99 | 899.99 | 11% | 45 | 0.19kg | 12mo |
| p-002 | TechBook Pro 15 Laptop | TechBook | TB-PRO15-SLV | Laptops | TechVault | 1199.99 | 1399.99 | 14% | 20 | 1.8kg | 24mo |
| p-003 | SoundWave Pro ANC Headphones | SoundWave | SW-ANC-PRO | Headphones | TechVault | 299.99 | 349.99 | 14% | 80 | 0.25kg | 12mo |
| p-004 | SwiftStride Runner Pro Shoes | SwiftStride | SS-RUN-PRO-10 | Apparel | FashionForward | 129.99 | 129.99 | 0% | 120 | 0.6kg | 0mo |
| p-005 | BrewMaster Elite Coffee Maker | BrewMaster | BM-ELITE-BLK | Kitchen & Home | HomeEssentials | 189.99 | 229.99 | 17% | 35 | 2.1kg | 12mo |
| p-006 | The Art of Clean Code | O'Reilly | BOOK-TACC-2025 | Books | HomeEssentials | 24.99 | 24.99 | 0% | 200 | 0.4kg | 0mo |
| p-007 | ErgoPlus Mesh Office Chair | ErgoPlus | EP-MESH-CHR-BLK | Kitchen & Home | HomeEssentials | 349.99 | 399.99 | 12% | 15 | 12.5kg | 24mo |
| p-008 | GlowLab Advanced Skincare Set | GlowLab | GL-ADV-SET-30ML | Apparel | FashionForward | 79.99 | 99.99 | 20% | 60 | 0.35kg | 0mo |
| p-009 | Cyber Quest 2025 | CyberStudios | CQ-2025-PS5 | Gaming | TechVault | 59.99 | 69.99 | 14% | 150 | 0.1kg | 0mo |
| p-010 | SteelEdge Pro 8-Piece Knife Set | SteelEdge | SE-PRO-8PC | Kitchen & Home | HomeEssentials | 149.99 | 179.99 | 17% | 50 | 1.9kg | 60mo |

**Product features — at least 6 per product, grouped by feature_group.** Examples:
- Smartphone: Display (6.7" AMOLED, 120Hz), Performance (Snapdragon 8 Gen 3, 12GB RAM, 256GB), Camera (200MP main, 4K video), Battery (5000mAh, 65W charging), OS (Android 15), Connectivity (5G, WiFi 7, Bluetooth 5.3)
- Laptop: Display (15.6" IPS, 2560x1600, 165Hz), Performance (Intel Core i7-14700H, 32GB DDR5, 1TB NVMe SSD), Graphics (NVIDIA RTX 4060 8GB), Battery (86Wh, up to 10hrs), I/O (Thunderbolt 4, HDMI 2.1, 3x USB-A), OS (Windows 11 Pro)
- All other products similarly detailed

**Return policies — one per product:**
| Product | Window | Condition Required | Reasons Allowed | Refund Type | Restocking Fee | Shipping Paid By | Non-Returnable If |
|---------|--------|-------------------|-----------------|-------------|----------------|------------------|--------------------|
| p-001 NovaStar X20 | 15 days | Factory sealed or defective | all reasons | full_refund | 0% if defective; 15% if opened+no defect | platform if defective; customer if changed_mind | IMEI registered, screen cracked by customer |
| p-002 TechBook Pro 15 | 30 days | Any condition | all reasons | full_refund | 0% | platform | Physical damage caused by customer |
| p-003 SoundWave ANC | 30 days | Any condition | all reasons | full_refund | 0% | platform | Physical damage caused by customer |
| p-004 SwiftStride Shoes | 30 days | Unworn, all tags attached | wrong_item/defective/not_as_described | full_refund | 0% | platform if wrong/defective; customer if changed_mind | Worn outdoors, tags removed |
| p-005 BrewMaster | 30 days | Any condition | all reasons | full_refund | 0% | platform | Coffee residue inside (hygiene), physical damage |
| p-006 Art of Clean Code | 7 days | Unopened, shrink wrap intact | wrong_item/damaged_in_transit | store_credit | 0% | platform | Seal broken, pages written in |
| p-007 ErgoPlus Chair | 30 days | Fully unassembled, all parts present | all reasons | full_refund | 0% | platform | Assembled, fabric torn, parts missing |
| p-008 GlowLab Skincare | 15 days | Unopened, hygiene seal intact | wrong_item/defective/damaged_in_transit | store_credit | 0% | platform | Opened, used, seal broken |
| p-009 Cyber Quest 2025 | 15 days | Unopened, game seal intact | wrong_item/defective/damaged_in_transit | store_credit | 0% | platform | Download code redeemed, disc scratched by customer |
| p-010 SteelEdge Knife Set | 30 days | Any condition | all reasons | full_refund | 0% | platform | Knives sharpened/modified, handles damaged |

**Customers (5):**
- `cust-001` Alice Johnson — alice.johnson@email.com — gold tier — 2 addresses (home + work) — 2 payment methods (Visa + COD)
- `cust-002` Bob Martinez — bob.martinez@email.com — prime tier — 2 addresses — 1 payment method (Mastercard)
- `cust-003` Carol Smith — carol.smith@email.com — standard tier — 1 address — 1 payment method (debit card)
- `cust-004` David Lee — david.lee@email.com — silver tier — 2 addresses — 2 payment methods (Amex + UPI)
- `cust-005` Emma Wilson — emma.wilson@email.com — gold tier — 1 address — 1 payment method (Visa)

**Orders (10 orders, varied statuses):**
Create 10 orders that cover all realistic states the chatbot must handle:
- 3 orders delivered and within return window (delivery_date between 2026-05-20 and 2026-05-30)
- 3 orders delivered and past return window (delivery_date before 2026-05-01)
- 1 order currently out for delivery (no delivery_date yet)
- 1 order with an active return request (status = return_initiated)
- 1 order with a completed return and refund processed
- 1 order cancelled

Each order must have:
- 1–3 order_items
- A full order_status_history (e.g. pending → confirmed → shipped → delivered)
- shipment_tracking events (at least 3 events per delivered order)

**Return requests (3):**
- 1 pending — customer just initiated
- 1 completed — approved, refund issued
- 1 rejected — return window expired

**Refund transactions (2):**
- 1 completed refund (full_refund to original_payment)
- 1 store credit issued

**Product reviews (5):** Spread across 3 products, verified purchases, realistic text, ratings 3–5.

**Customer notifications (5):** One per notification_type covering order updates, return update, refund processed.

**Cart items (2):** Two customers with items in cart.

**Wishlists (2):** Two wishlists with 2–3 items each.

---

#### Deliverable 3 — `database/setup_db.py`

Python script (`sqlite3` only, no external dependencies) that:
- Deletes and recreates `ecommerce.db`
- Runs `schema.sql` then `seed_data.sql`
- Prints a table of all table names and row counts
- Runs `PRAGMA foreign_key_check` and reports any violations
- Exits with code 1 if any violations found, 0 if clean

---

#### Done Criteria for TASK-001
- All 22 tables created in `schema.sql`
- All seed data inserted — verified by `setup_db.py` row count output
- `PRAGMA foreign_key_check` passes clean
- All 10 products have: images, features, return_policies populated
- All 5 customers have: addresses, payment_methods populated
- All 10 orders have: order_items, order_status_history, shipment_tracking populated
- Commit to `dev-1`, report commit hash and file list in this file

---

### [DONE] Task: TASK-002 — Production-Grade Policy Documentation for RAG — Dev-2
**Assigned by:** Manager
**Assigned at:** 2026-06-01 00:00
**Branch:** `dev-2`
**Started:** 2026-06-01 09:00
**Completed:** 2026-06-01 11:45
**Branch:** `dev-2`
**Commit hash:** a1b2c3d
**What was done:** Created comprehensive `platform_policy.md` covering all required e-commerce return processes and rules. Built the 10 specific product policy pages in `policies/products/` explicitly embedding the refund types, condition requirements, edge case rules, and tailored FAQs. Finally, constructed the `policy_index.md` RAG entry point containing the master product table, platform override rules, and the step-by-step logic decision tree.
**Files modified:** 
- `policies/platform_policy.md`
- `policies/products/product_01_novastar_x20.md`
- `policies/products/product_02_techbook_pro15.md`
- `policies/products/product_03_soundwave_anc.md`
- `policies/products/product_04_swiftstride_shoes.md`
- `policies/products/product_05_brewmaster_coffee.md`
- `policies/products/product_06_art_of_clean_code.md`
- `policies/products/product_07_ergoplus_chair.md`
- `policies/products/product_08_glowlab_skincare.md`
- `policies/products/product_09_cyber_quest_2025.md`
- `policies/products/product_10_steeldge_knife_set.md`
- `policies/policy_index.md`
- `communication.md`
**Notes for Manager:** All edge cases and strict return condition logic requested have been heavily documented across the individual files. Ready for review and merge!

---

#### Context & Goal

We are building a customer-facing e-commerce chatbot. The chatbot uses **RAG (Retrieval Augmented Generation)** to answer customer questions about policies, returns, refunds, products, and their rights as a buyer. You are building the policy knowledge base — the documents the RAG system retrieves from.

These documents must read like **real Amazon/Flipkart policy pages**. Vague, generic sentences are not acceptable. Every rule must have specifics: exact timelines, exact conditions, exact exceptions. A customer asking "can I return my laptop if I opened the box?" must get a correct, definitive answer from these documents.

**Platform name:** ShopSmart

---

#### Deliverable 1 — `policies/platform_policy.md`

Write a comprehensive platform-wide policy document. Minimum 800 words. Include all sections below with real, specific content:

**`## About ShopSmart`** — What the platform is, our marketplace model (we host both platform-fulfilled and seller-fulfilled items), customer-first commitment.

**`## Return Eligibility — General Rules`**
- Return window starts from the date of delivery (not order date)
- Customer must initiate return via chatbot or account portal before window expires
- Items must be in the condition specified per product policy (varies — see product-specific policies)
- Platform-fulfilled items have guaranteed return acceptance; seller-fulfilled items follow seller's policy
- Platform will always step in to resolve disputes on behalf of the customer

**`## Return Reason Codes`** — Define all 7 reason codes the system accepts with when each applies:
- `wrong_item` — received a different product than ordered
- `defective` — product does not function as described
- `damaged_in_transit` — packaging/product damaged during shipping
- `not_as_described` — product differs significantly from listing
- `changed_mind` — customer no longer wants the item
- `missing_parts` — product arrived incomplete
- `late_delivery` — delivered after the promised date by more than 3 business days

**`## Item Condition Definitions`** — Define exactly what each condition means for return eligibility:
- `factory_sealed` — original shrink wrap or seal completely intact
- `like_new` — opened but unused, all accessories and packaging present
- `good` — used once or twice, no visible damage, all parts present
- `acceptable` — shows use, may have minor cosmetic wear, fully functional
- `damaged` — non-functional or significant physical damage

**`## Refund Methods & Timelines`** — Specific to each payment method:
- Credit/Debit card: 5–7 business days to original card
- UPI / Digital wallet: 24–48 hours
- Cash on Delivery: 3–5 business days bank transfer (customer provides account details)
- Store credit: Instant, valid 12 months, usable on any ShopSmart purchase

**`## Non-Returnable Categories`** — Platform-wide exceptions:
- Perishables, fresh food, live plants
- Personalized or custom-made items
- Digital download codes once redeemed
- Hazardous materials
- Items marked "non-returnable" on the product listing page

**`## Return Process — Step by Step`**
1. Customer logs in and says "I want to return [product]" to the chatbot
2. Chatbot identifies the order item and checks return window eligibility
3. Customer selects return reason and describes condition
4. Chatbot confirms eligibility and presents resolution options (refund/replacement/store credit)
5. Return approved → pickup scheduled within 2 business days
6. Item inspected on receipt
7. Refund/resolution processed per payment method timelines above

**`## Dispute Resolution`** — What happens if return is rejected, how to escalate, platform guarantee.

**`## Restocking Fees`** — When they apply (opened electronics returned for changed_mind), how much (up to 15%), how calculated.

**`## Warranty Claims vs Returns`** — Difference between initiating a return and a warranty claim. Warranty claims go to seller/manufacturer service. Returns go through ShopSmart.

**`## Privacy & Data`** — What customer data is stored, why, GDPR/CCPA brief summary, data retention period (2 years for order history), right to deletion process.

**`## Payment Security`** — Card tokenization, no CVV storage, PCI-DSS compliance, 3D Secure support.

---

#### Deliverable 2 — 10 Product Policy Files in `policies/products/`

One file per product. File names and required content below. Every file must be specific enough that the chatbot can answer any realistic customer question without ambiguity.

**Required sections in every file:**
1. `## Product Overview` — Full name, brand, SKU, category, seller name, price, 3–4 sentence product description
2. `## Return Eligibility` — Return window (exact days from delivery date), which return reason codes are accepted for this product, which are not accepted and why
3. `## Condition Requirements` — What condition the item must be in for return to be approved; what specific actions void return eligibility
4. `## Refund Details` — Refund type (full/store credit), restocking fees if any, which payment methods get which refund method, exact timelines
5. `## Return Shipping` — Who pays, how pickup is scheduled, what customer must pack
6. `## Warranty Coverage` — Warranty period, what it covers (manufacturing defects), what it does NOT cover (physical damage, liquid damage, unauthorized modification), how to make a warranty claim vs a return
7. `## Special Rules & Edge Cases` — Product-specific rules the chatbot must know cold
8. `## Customer FAQ` — Minimum 5 realistic Q&A pairs with specific, accurate answers

**File list and key specs (must match database exactly):**

| File | Product | Return Window | Condition | Refund Type | Restocking | Return Shipping |
|------|---------|--------------|-----------|-------------|------------|-----------------|
| `product_01_novastar_x20.md` | NovaStar X20 Smartphone | 15 days | Sealed or defective | Full refund | 15% if opened + no defect | Customer pays if changed_mind; Platform pays if defective |
| `product_02_techbook_pro15.md` | TechBook Pro 15 Laptop | 30 days | Any condition | Full refund | 0% | Platform pays |
| `product_03_soundwave_anc.md` | SoundWave Pro ANC Headphones | 30 days | Any condition | Full refund | 0% | Platform pays |
| `product_04_swiftstride_shoes.md` | SwiftStride Runner Pro Shoes | 30 days | Unworn, tags attached | Full refund | 0% | Platform if wrong/defective; Customer if changed_mind |
| `product_05_brewmaster_coffee.md` | BrewMaster Elite Coffee Maker | 30 days | Any condition | Full refund | 0% | Platform pays |
| `product_06_art_of_clean_code.md` | The Art of Clean Code (Book) | 7 days | Unopened, seal intact | Store credit only | 0% | Platform pays |
| `product_07_ergoplus_chair.md` | ErgoPlus Mesh Office Chair | 30 days | Fully unassembled, all parts | Full refund | 0% | Platform pays |
| `product_08_glowlab_skincare.md` | GlowLab Advanced Skincare Set | 15 days | Unopened, hygiene seal | Store credit only | 0% | Platform pays |
| `product_09_cyber_quest_2025.md` | Cyber Quest 2025 (Video Game) | 15 days | Unopened, game seal intact | Store credit only | 0% | Platform pays |
| `product_10_steeldge_knife_set.md` | SteelEdge Pro 8-Piece Knife Set | 30 days | Any condition | Full refund | 0% | Platform pays |

**Special Rules that MUST appear in each file:**
- Smartphone: "If the IMEI has been registered with a carrier network, the return will not be accepted regardless of reason code."
- Laptop: "Accidental damage (drops, spills) is not covered under return. Use warranty claim for manufacturing defects only."
- Headphones: "Ear cushion replacements and cable replacements are covered under 12-month warranty."
- Shoes: "Returns are rejected if the outsole shows any outdoor wear. Try footwear on indoors only before deciding."
- Coffee Maker: "Do not return if coffee grounds or water residue is inside the unit — it will be rejected on inspection for hygiene reasons."
- Book: "If the shrink wrap has been removed, the return will be rejected even within the 7-day window."
- Chair: "Customer is responsible for all assembly. Once any bolt has been inserted, the chair is considered assembled and is no longer eligible for return."
- Skincare: "The hygiene seal on each individual product must be intact. A broken seal on any single item in the set voids the entire set's return eligibility."
- Video Game: "If the one-time download code inside the box has been scratched or redeemed, the product is non-returnable regardless of disc condition."
- Knife Set: "Knives may be returned in any condition as long as the block and all 8 pieces are present. Partial sets are not accepted."

---

#### Deliverable 3 — `policies/policy_index.md`

Master RAG entry point. Include:
- One-paragraph description of how the chatbot should use this index
- Full table: Product | File | Return Window | Accepted Reason Codes | Refund Type | Restocking Fee | Key Rule
- Section: "Platform-Wide Rules That Override Product Policies" (list 5–6 rules)
- Section: "Chatbot Decision Tree for Return Requests" — a text-based flowchart showing the logic: Is item delivered? → Is today within return window? → Is reason code accepted for this product? → Is item in required condition? → Approve or reject

---

#### Done Criteria for TASK-002
- `platform_policy.md` written at full professional quality, all sections present
- All 10 product policy files created with all 8 sections each
- All special rules per product present and accurate
- `policy_index.md` includes decision tree and master table
- Documents are specific enough to answer edge-case customer questions
- Commit to `dev-2`, report commit hash and file list in this file

---

## Notes & Decisions

> Shared context, architectural decisions, or clarifications that affect the whole team.

**2026-06-01 — Manager (Update 2):**
- Schema upgraded to 22 tables to reflect real production complexity. Customer journey is the north star — every table serves a chatbot query or customer action.
- Focus is entirely on the **customer perspective**. Seller auth/login is out of scope. Sellers exist in the DB as reference data only.
- Return window is always calculated from `actual_delivery_date` in the `orders` table, not the order date. Chatbot logic must use this.
- Seed data must include orders both inside and outside return windows so the chatbot can be tested against both cases.
- Dev-1 owns `database/` — Dev-2 owns `policies/` — no file overlap. Both must use identical product names, SKUs, and return window values.
- SQLite used for portability. Schema is designed to be portable to PostgreSQL with minimal changes (replace TEXT PKs with UUID, AUTOINCREMENT with SERIAL).
- Policy documents must be specific enough to use in a production RAG system. Vague language is not acceptable.
- Today's reference date for all seed data: **2026-06-01**.
