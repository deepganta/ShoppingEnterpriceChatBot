PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS customers (
    customer_id TEXT PRIMARY KEY,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone TEXT,
    password_hash TEXT NOT NULL,
    date_of_birth TEXT,
    gender TEXT CHECK (gender IN ('female', 'male', 'non_binary', 'prefer_not_to_say')),
    account_status TEXT NOT NULL CHECK (account_status IN ('active', 'suspended', 'closed')),
    email_verified INTEGER NOT NULL DEFAULT 0 CHECK (email_verified IN (0, 1)),
    loyalty_tier TEXT NOT NULL DEFAULT 'standard' CHECK (loyalty_tier IN ('standard', 'silver', 'gold', 'prime')),
    total_orders INTEGER NOT NULL DEFAULT 0 CHECK (total_orders >= 0),
    total_spent REAL NOT NULL DEFAULT 0 CHECK (total_spent >= 0),
    preferred_language TEXT NOT NULL DEFAULT 'en',
    created_at TEXT NOT NULL,
    last_login_at TEXT
);

CREATE TABLE IF NOT EXISTS customer_addresses (
    address_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    address_label TEXT NOT NULL CHECK (address_label IN ('home', 'work', 'other')),
    recipient_name TEXT NOT NULL,
    recipient_phone TEXT,
    address_line_1 TEXT NOT NULL,
    address_line_2 TEXT,
    city TEXT NOT NULL,
    state TEXT NOT NULL,
    zip_code TEXT NOT NULL,
    country TEXT NOT NULL DEFAULT 'US',
    is_default_shipping INTEGER NOT NULL DEFAULT 0 CHECK (is_default_shipping IN (0, 1)),
    is_default_billing INTEGER NOT NULL DEFAULT 0 CHECK (is_default_billing IN (0, 1)),
    created_at TEXT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS payment_methods (
    payment_method_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    method_type TEXT NOT NULL CHECK (method_type IN ('credit_card', 'debit_card', 'upi', 'wallet', 'cod')),
    card_last4 TEXT,
    card_brand TEXT CHECK (card_brand IS NULL OR card_brand IN ('visa', 'mastercard', 'amex', 'rupay')),
    card_expiry_month INTEGER,
    card_expiry_year INTEGER,
    cardholder_name TEXT,
    billing_address_id TEXT,
    is_default INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
    FOREIGN KEY (billing_address_id) REFERENCES customer_addresses(address_id) ON DELETE SET NULL,
    CHECK (
        (method_type IN ('credit_card', 'debit_card') AND card_last4 IS NOT NULL AND card_brand IS NOT NULL) OR
        method_type IN ('upi', 'wallet', 'cod')
    )
);

CREATE TABLE IF NOT EXISTS sellers (
    seller_id TEXT PRIMARY KEY,
    business_name TEXT NOT NULL,
    display_name TEXT NOT NULL,
    seller_rating REAL NOT NULL CHECK (seller_rating BETWEEN 0 AND 5),
    total_reviews INTEGER NOT NULL DEFAULT 0 CHECK (total_reviews >= 0),
    is_verified INTEGER NOT NULL CHECK (is_verified IN (0, 1)),
    fulfillment_type TEXT NOT NULL CHECK (fulfillment_type IN ('platform_fulfilled', 'seller_fulfilled')),
    location TEXT,
    contact_email TEXT,
    return_policy_days_default INTEGER NOT NULL CHECK (return_policy_days_default >= 0),
    seller_since TEXT NOT NULL,
    total_products INTEGER NOT NULL DEFAULT 0 CHECK (total_products >= 0),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS categories (
    category_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    parent_category_id INTEGER,
    slug TEXT NOT NULL UNIQUE,
    description TEXT,
    display_order INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL,
    FOREIGN KEY (parent_category_id) REFERENCES categories(category_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS products (
    product_id TEXT PRIMARY KEY,
    seller_id TEXT NOT NULL,
    category_id INTEGER NOT NULL,
    product_name TEXT NOT NULL,
    brand TEXT NOT NULL,
    model_number TEXT,
    sku TEXT NOT NULL UNIQUE,
    short_description TEXT NOT NULL,
    long_description TEXT NOT NULL,
    price REAL NOT NULL CHECK (price >= 0),
    original_price REAL NOT NULL CHECK (original_price >= price),
    discount_percent REAL NOT NULL DEFAULT 0 CHECK (discount_percent >= 0 AND discount_percent <= 100),
    currency TEXT NOT NULL DEFAULT 'USD',
    stock_quantity INTEGER NOT NULL CHECK (stock_quantity >= 0),
    stock_status TEXT NOT NULL CHECK (stock_status IN ('in_stock', 'out_of_stock', 'limited', 'pre_order')),
    weight_kg REAL,
    length_cm REAL,
    width_cm REAL,
    height_cm REAL,
    warranty_months INTEGER NOT NULL DEFAULT 0 CHECK (warranty_months >= 0),
    is_returnable INTEGER NOT NULL DEFAULT 1 CHECK (is_returnable IN (0, 1)),
    is_cod_available INTEGER NOT NULL DEFAULT 1 CHECK (is_cod_available IN (0, 1)),
    avg_rating REAL NOT NULL DEFAULT 0 CHECK (avg_rating BETWEEN 0 AND 5),
    review_count INTEGER NOT NULL DEFAULT 0 CHECK (review_count >= 0),
    total_sold INTEGER NOT NULL DEFAULT 0 CHECK (total_sold >= 0),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (seller_id) REFERENCES sellers(seller_id) ON DELETE RESTRICT,
    FOREIGN KEY (category_id) REFERENCES categories(category_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS product_images (
    image_id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id TEXT NOT NULL,
    image_url TEXT NOT NULL,
    alt_text TEXT,
    is_primary INTEGER NOT NULL DEFAULT 0 CHECK (is_primary IN (0, 1)),
    display_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS product_features (
    feature_id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id TEXT NOT NULL,
    feature_group TEXT NOT NULL,
    feature_name TEXT NOT NULL,
    feature_value TEXT NOT NULL,
    display_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS return_policies (
    policy_id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id TEXT NOT NULL UNIQUE,
    return_window_days INTEGER NOT NULL CHECK (return_window_days >= 0),
    condition_required TEXT NOT NULL,
    eligible_return_reasons TEXT NOT NULL,
    refund_type TEXT NOT NULL CHECK (refund_type IN ('full_refund', 'store_credit', 'partial_refund')),
    restocking_fee_percent REAL NOT NULL DEFAULT 0 CHECK (restocking_fee_percent >= 0 AND restocking_fee_percent <= 100),
    return_shipping_paid_by TEXT NOT NULL CHECK (return_shipping_paid_by IN ('customer', 'platform', 'seller')),
    replacement_eligible INTEGER NOT NULL DEFAULT 0 CHECK (replacement_eligible IN (0, 1)),
    non_returnable_if TEXT,
    special_conditions TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS cart_items (
    cart_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 1 CHECK (quantity > 0),
    price_at_add REAL NOT NULL CHECK (price_at_add >= 0),
    saved_for_later INTEGER NOT NULL DEFAULT 0 CHECK (saved_for_later IN (0, 1)),
    added_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS wishlists (
    wishlist_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    name TEXT NOT NULL,
    is_public INTEGER NOT NULL DEFAULT 0 CHECK (is_public IN (0, 1)),
    created_at TEXT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS wishlist_items (
    item_id INTEGER PRIMARY KEY AUTOINCREMENT,
    wishlist_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    added_at TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (wishlist_id) REFERENCES wishlists(wishlist_id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS coupons (
    coupon_id TEXT PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    coupon_type TEXT NOT NULL CHECK (coupon_type IN ('percent', 'fixed', 'free_shipping')),
    discount_value REAL NOT NULL CHECK (discount_value >= 0),
    min_order_amount REAL NOT NULL DEFAULT 0 CHECK (min_order_amount >= 0),
    max_discount_amount REAL,
    valid_from TEXT NOT NULL,
    valid_until TEXT NOT NULL,
    usage_limit_total INTEGER NOT NULL CHECK (usage_limit_total >= 0),
    usage_limit_per_customer INTEGER NOT NULL DEFAULT 1 CHECK (usage_limit_per_customer >= 0),
    used_count INTEGER NOT NULL DEFAULT 0 CHECK (used_count >= 0),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    order_status TEXT NOT NULL CHECK (
        order_status IN (
            'pending',
            'confirmed',
            'processing',
            'shipped',
            'out_for_delivery',
            'delivered',
            'cancelled',
            'return_initiated',
            'return_in_transit',
            'returned',
            'refunded'
        )
    ),
    payment_status TEXT NOT NULL CHECK (payment_status IN ('pending', 'paid', 'failed', 'refunded', 'partially_refunded')),
    subtotal REAL NOT NULL CHECK (subtotal >= 0),
    tax_amount REAL NOT NULL CHECK (tax_amount >= 0),
    shipping_cost REAL NOT NULL CHECK (shipping_cost >= 0),
    discount_amount REAL NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    coupon_code TEXT,
    coupon_discount REAL NOT NULL DEFAULT 0 CHECK (coupon_discount >= 0),
    total_amount REAL NOT NULL CHECK (total_amount >= 0),
    shipping_address_id TEXT NOT NULL,
    billing_address_id TEXT NOT NULL,
    payment_method_id TEXT,
    shipping_method TEXT NOT NULL CHECK (shipping_method IN ('standard', 'express', 'same_day')),
    estimated_delivery_date TEXT,
    actual_delivery_date TEXT,
    tracking_number TEXT,
    shipping_carrier TEXT,
    cancellation_reason TEXT,
    special_instructions TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE RESTRICT,
    FOREIGN KEY (shipping_address_id) REFERENCES customer_addresses(address_id) ON DELETE RESTRICT,
    FOREIGN KEY (billing_address_id) REFERENCES customer_addresses(address_id) ON DELETE RESTRICT,
    FOREIGN KEY (payment_method_id) REFERENCES payment_methods(payment_method_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS customer_coupon_usage (
    usage_id INTEGER PRIMARY KEY AUTOINCREMENT,
    coupon_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    used_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (coupon_id) REFERENCES coupons(coupon_id) ON DELETE CASCADE,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE,
    UNIQUE (coupon_id, customer_id, order_id)
);

CREATE TABLE IF NOT EXISTS order_items (
    item_id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    seller_id TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price REAL NOT NULL CHECK (unit_price >= 0),
    original_unit_price REAL NOT NULL CHECK (original_unit_price >= 0),
    discount_applied REAL NOT NULL DEFAULT 0 CHECK (discount_applied >= 0),
    tax_rate REAL NOT NULL CHECK (tax_rate >= 0),
    tax_amount REAL NOT NULL CHECK (tax_amount >= 0),
    total_price REAL NOT NULL CHECK (total_price >= 0),
    item_status TEXT NOT NULL CHECK (item_status IN ('active', 'cancelled', 'return_requested', 'returned', 'refunded')),
    is_gift INTEGER NOT NULL DEFAULT 0 CHECK (is_gift IN (0, 1)),
    gift_message TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE RESTRICT,
    FOREIGN KEY (seller_id) REFERENCES sellers(seller_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS order_status_history (
    history_id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id TEXT NOT NULL,
    previous_status TEXT,
    new_status TEXT NOT NULL,
    notes TEXT,
    location TEXT,
    changed_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS shipment_tracking (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id TEXT NOT NULL,
    event_type TEXT NOT NULL CHECK (
        event_type IN (
            'order_placed',
            'confirmed',
            'picked_up',
            'in_transit',
            'out_for_delivery',
            'delivered',
            'failed_delivery_attempt',
            'returned_to_sender'
        )
    ),
    location TEXT,
    description TEXT NOT NULL,
    event_timestamp TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS return_requests (
    return_id TEXT PRIMARY KEY,
    order_item_id INTEGER NOT NULL UNIQUE,
    customer_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 1 CHECK (quantity > 0),
    return_reason_code TEXT NOT NULL CHECK (
        return_reason_code IN (
            'wrong_item',
            'defective',
            'damaged_in_transit',
            'not_as_described',
            'changed_mind',
            'missing_parts',
            'late_delivery',
            'other'
        )
    ),
    return_reason_description TEXT,
    item_condition_reported TEXT NOT NULL CHECK (
        item_condition_reported IN ('factory_sealed', 'like_new', 'good', 'acceptable', 'damaged')
    ),
    has_original_packaging INTEGER NOT NULL CHECK (has_original_packaging IN (0, 1)),
    has_all_accessories INTEGER NOT NULL CHECK (has_all_accessories IN (0, 1)),
    preferred_resolution TEXT NOT NULL CHECK (preferred_resolution IN ('full_refund', 'replacement', 'store_credit')),
    status TEXT NOT NULL CHECK (
        status IN ('pending', 'approved', 'pickup_scheduled', 'picked_up', 'received', 'inspected', 'completed', 'rejected')
    ),
    initiated_at TEXT NOT NULL,
    approved_at TEXT,
    pickup_scheduled_date TEXT,
    received_at TEXT,
    completed_at TEXT,
    rejection_reason TEXT,
    inspector_notes TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (order_item_id) REFERENCES order_items(item_id) ON DELETE RESTRICT,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE RESTRICT,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS refund_transactions (
    refund_id TEXT PRIMARY KEY,
    return_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    amount REAL NOT NULL CHECK (amount >= 0),
    refund_method TEXT NOT NULL CHECK (refund_method IN ('original_payment', 'store_credit', 'bank_transfer')),
    refund_status TEXT NOT NULL CHECK (refund_status IN ('initiated', 'processing', 'completed', 'failed')),
    payment_reference TEXT,
    initiated_at TEXT NOT NULL,
    completed_at TEXT,
    failure_reason TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (return_id) REFERENCES return_requests(return_id) ON DELETE RESTRICT,
    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE RESTRICT,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS product_reviews (
    review_id TEXT PRIMARY KEY,
    product_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    order_item_id INTEGER NOT NULL UNIQUE,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    pros TEXT,
    cons TEXT,
    is_verified_purchase INTEGER NOT NULL DEFAULT 1 CHECK (is_verified_purchase IN (0, 1)),
    is_approved INTEGER NOT NULL DEFAULT 1 CHECK (is_approved IN (0, 1)),
    helpful_count INTEGER NOT NULL DEFAULT 0 CHECK (helpful_count >= 0),
    not_helpful_count INTEGER NOT NULL DEFAULT 0 CHECK (not_helpful_count >= 0),
    created_at TEXT NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
    FOREIGN KEY (order_item_id) REFERENCES order_items(item_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS customer_notifications (
    notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT NOT NULL,
    notification_type TEXT NOT NULL CHECK (
        notification_type IN ('order_update', 'return_update', 'promo', 'refund_processed', 'review_request', 'account_alert')
    ),
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    reference_id TEXT,
    reference_type TEXT NOT NULL CHECK (reference_type IN ('order', 'return', 'refund', 'product')),
    is_read INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0, 1)),
    created_at TEXT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_customer_addresses_customer ON customer_addresses(customer_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_customer_addresses_default_shipping ON customer_addresses(customer_id) WHERE is_default_shipping = 1;
CREATE UNIQUE INDEX IF NOT EXISTS idx_customer_addresses_default_billing ON customer_addresses(customer_id) WHERE is_default_billing = 1;

CREATE INDEX IF NOT EXISTS idx_payment_methods_customer ON payment_methods(customer_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_payment_methods_default ON payment_methods(customer_id) WHERE is_default = 1;

CREATE UNIQUE INDEX IF NOT EXISTS idx_categories_name_parent ON categories(name, parent_category_id);

CREATE INDEX IF NOT EXISTS idx_products_seller ON products(seller_id);
CREATE INDEX IF NOT EXISTS idx_products_category ON products(category_id);
CREATE INDEX IF NOT EXISTS idx_products_stock_status ON products(stock_status);

CREATE INDEX IF NOT EXISTS idx_product_images_product ON product_images(product_id, display_order);
CREATE UNIQUE INDEX IF NOT EXISTS idx_product_images_primary ON product_images(product_id) WHERE is_primary = 1;

CREATE INDEX IF NOT EXISTS idx_product_features_product ON product_features(product_id, feature_group);

CREATE INDEX IF NOT EXISTS idx_cart_items_customer ON cart_items(customer_id, saved_for_later);
CREATE UNIQUE INDEX IF NOT EXISTS idx_cart_items_customer_product ON cart_items(customer_id, product_id, saved_for_later);

CREATE INDEX IF NOT EXISTS idx_wishlists_customer ON wishlists(customer_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_wishlist_items_unique_product ON wishlist_items(wishlist_id, product_id);

CREATE INDEX IF NOT EXISTS idx_orders_customer_status ON orders(customer_id, order_status, created_at);
CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_order_items_product ON order_items(product_id);
CREATE INDEX IF NOT EXISTS idx_order_status_history_order ON order_status_history(order_id, changed_at);
CREATE INDEX IF NOT EXISTS idx_shipment_tracking_order ON shipment_tracking(order_id, event_timestamp);

CREATE INDEX IF NOT EXISTS idx_customer_coupon_usage_customer ON customer_coupon_usage(customer_id, used_at);

CREATE INDEX IF NOT EXISTS idx_return_requests_customer_status ON return_requests(customer_id, status, initiated_at);
CREATE INDEX IF NOT EXISTS idx_refund_transactions_customer_status ON refund_transactions(customer_id, refund_status, initiated_at);

CREATE INDEX IF NOT EXISTS idx_product_reviews_product ON product_reviews(product_id, created_at);
CREATE INDEX IF NOT EXISTS idx_customer_notifications_customer ON customer_notifications(customer_id, is_read, created_at);
