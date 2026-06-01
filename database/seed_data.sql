PRAGMA foreign_keys = ON;
BEGIN TRANSACTION;

INSERT INTO sellers (
    seller_id, business_name, display_name, seller_rating, total_reviews, is_verified,
    fulfillment_type, location, contact_email, return_policy_days_default, seller_since,
    total_products, is_active, created_at
) VALUES
    ('s-001', 'TechVault Electronics', 'TechVault', 4.7, 12840, 1, 'platform_fulfilled', 'Austin, TX', 'support@techvault.example', 30, '2018-03-14', 4, 1, '2018-03-14 09:00:00'),
    ('s-002', 'FashionForward', 'FashionForward', 4.4, 8230, 1, 'seller_fulfilled', 'Los Angeles, CA', 'care@fashionforward.example', 30, '2019-07-22', 2, 1, '2019-07-22 10:30:00'),
    ('s-003', 'HomeEssentials Co.', 'HomeEssentials', 4.5, 9641, 1, 'platform_fulfilled', 'Columbus, OH', 'hello@homeessentials.example', 30, '2017-11-03', 4, 1, '2017-11-03 08:45:00');

INSERT INTO categories (
    category_id, name, parent_category_id, slug, description, display_order, is_active, created_at
) VALUES
    (1, 'Electronics', NULL, 'electronics', 'Phones, laptops, audio gear, and connected devices.', 1, 1, '2025-01-01 00:00:00'),
    (2, 'Apparel', NULL, 'apparel', 'Shoes, beauty, and wearable lifestyle products.', 2, 1, '2025-01-01 00:00:00'),
    (3, 'Kitchen & Home', NULL, 'kitchen-home', 'Home setup, appliances, kitchenware, and decor.', 3, 1, '2025-01-01 00:00:00'),
    (4, 'Books', NULL, 'books', 'Printed and digital reading material.', 4, 1, '2025-01-01 00:00:00'),
    (5, 'Gaming', NULL, 'gaming', 'Console and PC games plus gaming accessories.', 5, 1, '2025-01-01 00:00:00'),
    (6, 'Smartphones', 1, 'smartphones', 'Flagship and mid-range smartphones.', 1, 1, '2025-01-01 00:00:00'),
    (7, 'Laptops', 1, 'laptops', 'Performance, productivity, and creator laptops.', 2, 1, '2025-01-01 00:00:00'),
    (8, 'Headphones', 1, 'headphones', 'Wireless, ANC, and audiophile headphone options.', 3, 1, '2025-01-01 00:00:00');

INSERT INTO products (
    product_id, seller_id, category_id, product_name, brand, model_number, sku,
    short_description, long_description, price, original_price, discount_percent,
    currency, stock_quantity, stock_status, weight_kg, length_cm, width_cm, height_cm,
    warranty_months, is_returnable, is_cod_available, avg_rating, review_count,
    total_sold, is_active, created_at, updated_at
) VALUES
    ('p-001', 's-001', 6, 'NovaStar X20 Smartphone', 'NovaStar', 'X20-BLK-256', 'NS-X20-BLK',
     '6.7-inch flagship Android phone with 200MP camera and 120Hz AMOLED display.',
     'NovaStar X20 is a premium 5G handset built for heavy multitasking, mobile photography, and all-day battery performance with fast charging and a high-brightness AMOLED panel.',
     799.99, 899.99, 11, 'USD', 45, 'in_stock', 0.19, 16.2, 7.6, 0.82, 12, 1, 1, 4.5, 2, 28, 1, '2026-02-10 09:00:00', '2026-05-30 12:15:00'),
    ('p-002', 's-001', 7, 'TechBook Pro 15 Laptop', 'TechBook', 'PRO15-SLV-32-1TB', 'TB-PRO15-SLV',
     '15.6-inch creator laptop with RTX graphics, DDR5 memory, and fast SSD storage.',
     'TechBook Pro 15 is designed for engineering, content creation, and gaming workloads with a high-refresh display, RTX graphics, and an aluminum chassis.',
     1199.99, 1399.99, 14, 'USD', 20, 'limited', 1.80, 35.7, 24.6, 1.79, 24, 1, 1, 0, 0, 11, 1, '2026-02-15 10:00:00', '2026-05-29 15:40:00'),
    ('p-003', 's-001', 8, 'SoundWave Pro ANC Headphones', 'SoundWave', 'ANC-PRO-GRY', 'SW-ANC-PRO',
     'Premium over-ear headphones with adaptive ANC and 40-hour battery life.',
     'SoundWave Pro blends rich audio tuning, strong noise cancellation, and multi-device Bluetooth support for commuters and remote workers.',
     299.99, 349.99, 14, 'USD', 80, 'in_stock', 0.25, 19.8, 17.6, 8.9, 12, 1, 1, 4.0, 1, 41, 1, '2026-01-28 11:30:00', '2026-05-31 09:10:00'),
    ('p-004', 's-002', 2, 'SwiftStride Runner Pro Shoes', 'SwiftStride', 'RUN-PRO-M10', 'SS-RUN-PRO-10',
     'Lightweight running shoes with responsive foam and breathable knit upper.',
     'Runner Pro is tuned for daily training with reinforced heel support, road-ready traction, and a stable fit for long runs and gym sessions.',
     129.99, 129.99, 0, 'USD', 120, 'in_stock', 0.60, 32.0, 20.5, 12.3, 0, 1, 1, 0, 0, 19, 1, '2026-02-05 13:15:00', '2026-05-30 17:00:00'),
    ('p-005', 's-003', 3, 'BrewMaster Elite Coffee Maker', 'BrewMaster', 'ELITE-BLK-12C', 'BM-ELITE-BLK',
     '12-cup programmable coffee maker with thermal control and brew strength options.',
     'BrewMaster Elite supports auto-brew scheduling, pause-and-pour, and a removable water reservoir for fast weekday brewing.',
     189.99, 229.99, 17, 'USD', 35, 'in_stock', 2.10, 34.0, 22.0, 38.5, 12, 1, 1, 4.5, 2, 14, 1, '2026-01-20 08:20:00', '2026-05-28 14:00:00'),
    ('p-006', 's-003', 4, 'The Art of Clean Code', 'O''Reilly', 'TACC-2025', 'BOOK-TACC-2025',
     'Modern software craftsmanship book focused on maintainability and team-scale code quality.',
     'The Art of Clean Code combines refactoring patterns, testing discipline, and review heuristics for engineering teams building production software.',
     24.99, 24.99, 0, 'USD', 200, 'in_stock', 0.40, 23.2, 15.4, 2.4, 0, 1, 1, 0, 0, 67, 1, '2026-01-18 09:45:00', '2026-05-22 16:15:00'),
    ('p-007', 's-003', 3, 'ErgoPlus Mesh Office Chair', 'ErgoPlus', 'MESH-CHR-BLK', 'EP-MESH-CHR-BLK',
     'Ergonomic office chair with mesh back, adjustable lumbar, and 3D armrests.',
     'ErgoPlus Mesh Office Chair is built for long desk sessions with airflow mesh, tilt lock, and height-tuned support for hybrid work setups.',
     349.99, 399.99, 12, 'USD', 15, 'limited', 12.50, 71.0, 36.0, 64.0, 24, 1, 1, 0, 0, 9, 1, '2026-02-22 12:00:00', '2026-05-27 18:30:00'),
    ('p-008', 's-002', 2, 'GlowLab Advanced Skincare Set', 'GlowLab', 'ADV-SET-30ML', 'GL-ADV-SET-30ML',
     'Five-step skincare bundle with cleanser, serum, moisturizer, and night repair.',
     'GlowLab Advanced Skincare Set targets hydration and texture improvement with fragrance-free actives packaged for a 30-day routine.',
     79.99, 99.99, 20, 'USD', 60, 'in_stock', 0.35, 22.0, 16.0, 8.0, 0, 1, 1, 0, 0, 18, 1, '2026-02-08 14:10:00', '2026-05-24 10:45:00'),
    ('p-009', 's-001', 5, 'Cyber Quest 2025', 'CyberStudios', 'CQ-2025-PS5', 'CQ-2025-PS5',
     'PS5 action RPG with online co-op, ray-traced visuals, and seasonal events.',
     'Cyber Quest 2025 is a story-driven sci-fi RPG featuring drop-in co-op missions, performance mode, and regular seasonal content updates.',
     59.99, 69.99, 14, 'USD', 150, 'in_stock', 0.10, 17.0, 13.5, 1.5, 0, 1, 1, 0, 0, 33, 1, '2026-03-02 15:00:00', '2026-05-31 08:10:00'),
    ('p-010', 's-003', 3, 'SteelEdge Pro 8-Piece Knife Set', 'SteelEdge', 'PRO-8PC', 'SE-PRO-8PC',
     'Forged stainless steel knife set with storage block and honing steel.',
     'SteelEdge Pro includes essential kitchen knives with full-tang construction, balanced handles, and a hardwood block for countertop storage.',
     149.99, 179.99, 17, 'USD', 50, 'in_stock', 1.90, 37.5, 15.0, 12.5, 60, 1, 1, 0, 0, 12, 1, '2026-02-18 11:05:00', '2026-05-26 13:25:00');

INSERT INTO product_images (product_id, image_url, alt_text, is_primary, display_order, created_at) VALUES
    ('p-001', 'https://cdn.shopsmart.example/products/p-001/front.webp', 'NovaStar X20 front view in black finish', 1, 1, '2026-02-10 09:05:00'),
    ('p-001', 'https://cdn.shopsmart.example/products/p-001/camera.webp', 'NovaStar X20 rear camera module close-up', 0, 2, '2026-02-10 09:05:00'),
    ('p-002', 'https://cdn.shopsmart.example/products/p-002/open.webp', 'TechBook Pro 15 open on desk', 1, 1, '2026-02-15 10:05:00'),
    ('p-002', 'https://cdn.shopsmart.example/products/p-002/ports.webp', 'TechBook Pro 15 side ports detail', 0, 2, '2026-02-15 10:05:00'),
    ('p-003', 'https://cdn.shopsmart.example/products/p-003/hero.webp', 'SoundWave Pro headphones hero shot', 1, 1, '2026-01-28 11:35:00'),
    ('p-003', 'https://cdn.shopsmart.example/products/p-003/folded.webp', 'SoundWave Pro folded for travel case', 0, 2, '2026-01-28 11:35:00'),
    ('p-004', 'https://cdn.shopsmart.example/products/p-004/pair.webp', 'SwiftStride Runner Pro shoes pair view', 1, 1, '2026-02-05 13:20:00'),
    ('p-004', 'https://cdn.shopsmart.example/products/p-004/sole.webp', 'SwiftStride outsole traction pattern', 0, 2, '2026-02-05 13:20:00'),
    ('p-005', 'https://cdn.shopsmart.example/products/p-005/front.webp', 'BrewMaster Elite coffee maker front view', 1, 1, '2026-01-20 08:25:00'),
    ('p-005', 'https://cdn.shopsmart.example/products/p-005/control-panel.webp', 'BrewMaster Elite control panel close-up', 0, 2, '2026-01-20 08:25:00'),
    ('p-006', 'https://cdn.shopsmart.example/products/p-006/cover.webp', 'The Art of Clean Code book cover', 1, 1, '2026-01-18 09:50:00'),
    ('p-006', 'https://cdn.shopsmart.example/products/p-006/spread.webp', 'Sample spread from The Art of Clean Code', 0, 2, '2026-01-18 09:50:00'),
    ('p-007', 'https://cdn.shopsmart.example/products/p-007/front.webp', 'ErgoPlus Mesh Chair assembled front view', 1, 1, '2026-02-22 12:05:00'),
    ('p-007', 'https://cdn.shopsmart.example/products/p-007/lumbar.webp', 'ErgoPlus lumbar support adjustment detail', 0, 2, '2026-02-22 12:05:00'),
    ('p-008', 'https://cdn.shopsmart.example/products/p-008/kit.webp', 'GlowLab skincare set arranged on counter', 1, 1, '2026-02-08 14:15:00'),
    ('p-008', 'https://cdn.shopsmart.example/products/p-008/bottles.webp', 'GlowLab bottles and ingredient list detail', 0, 2, '2026-02-08 14:15:00'),
    ('p-009', 'https://cdn.shopsmart.example/products/p-009/cover.webp', 'Cyber Quest 2025 PS5 cover art', 1, 1, '2026-03-02 15:05:00'),
    ('p-009', 'https://cdn.shopsmart.example/products/p-009/gameplay.webp', 'Cyber Quest 2025 gameplay screenshot', 0, 2, '2026-03-02 15:05:00'),
    ('p-010', 'https://cdn.shopsmart.example/products/p-010/set.webp', 'SteelEdge knife set with wooden block', 1, 1, '2026-02-18 11:10:00'),
    ('p-010', 'https://cdn.shopsmart.example/products/p-010/knife-closeup.webp', 'SteelEdge chef knife close-up', 0, 2, '2026-02-18 11:10:00');

INSERT INTO product_features (product_id, feature_group, feature_name, feature_value, display_order, created_at) VALUES
    ('p-001', 'Display', 'Panel', '6.7-inch AMOLED', 1, '2026-02-10 09:10:00'),
    ('p-001', 'Display', 'Refresh Rate', '120Hz adaptive refresh', 2, '2026-02-10 09:10:00'),
    ('p-001', 'Performance', 'Processor', 'Snapdragon 8 Gen 3', 3, '2026-02-10 09:10:00'),
    ('p-001', 'Performance', 'Memory', '12GB RAM / 256GB storage', 4, '2026-02-10 09:10:00'),
    ('p-001', 'Camera', 'Main Camera', '200MP main with OIS and 4K video', 5, '2026-02-10 09:10:00'),
    ('p-001', 'Battery', 'Battery', '5000mAh with 65W wired charging', 6, '2026-02-10 09:10:00'),
    ('p-001', 'Connectivity', 'Wireless', '5G, WiFi 7, Bluetooth 5.3', 7, '2026-02-10 09:10:00'),

    ('p-002', 'Display', 'Screen', '15.6-inch IPS 2560x1600', 1, '2026-02-15 10:10:00'),
    ('p-002', 'Display', 'Refresh Rate', '165Hz refresh rate', 2, '2026-02-15 10:10:00'),
    ('p-002', 'Performance', 'CPU', 'Intel Core i7-14700H', 3, '2026-02-15 10:10:00'),
    ('p-002', 'Performance', 'Memory', '32GB DDR5', 4, '2026-02-15 10:10:00'),
    ('p-002', 'Storage', 'Drive', '1TB NVMe SSD', 5, '2026-02-15 10:10:00'),
    ('p-002', 'Graphics', 'GPU', 'NVIDIA RTX 4060 8GB', 6, '2026-02-15 10:10:00'),
    ('p-002', 'I/O', 'Ports', 'Thunderbolt 4, HDMI 2.1, 3x USB-A', 7, '2026-02-15 10:10:00'),

    ('p-003', 'Audio', 'Drivers', '40mm dynamic drivers', 1, '2026-01-28 11:40:00'),
    ('p-003', 'Audio', 'Noise Control', 'Adaptive active noise cancellation', 2, '2026-01-28 11:40:00'),
    ('p-003', 'Battery', 'Playback', 'Up to 40 hours with ANC on', 3, '2026-01-28 11:40:00'),
    ('p-003', 'Comfort', 'Ear Cushions', 'Memory foam ear cups', 4, '2026-01-28 11:40:00'),
    ('p-003', 'Connectivity', 'Bluetooth', 'Bluetooth 5.3 multipoint pairing', 5, '2026-01-28 11:40:00'),
    ('p-003', 'Controls', 'Voice Assistants', 'Siri and Google Assistant support', 6, '2026-01-28 11:40:00'),
    ('p-003', 'Accessories', 'Included', 'Hard travel case and USB-C cable', 7, '2026-01-28 11:40:00'),

    ('p-004', 'Fit', 'Upper', 'Engineered knit upper', 1, '2026-02-05 13:25:00'),
    ('p-004', 'Fit', 'Closure', 'Traditional lace closure with heel lock', 2, '2026-02-05 13:25:00'),
    ('p-004', 'Cushioning', 'Midsole', 'Nitro-response foam midsole', 3, '2026-02-05 13:25:00'),
    ('p-004', 'Traction', 'Outsole', 'Carbon rubber road outsole', 4, '2026-02-05 13:25:00'),
    ('p-004', 'Support', 'Arch Support', 'Neutral support geometry', 5, '2026-02-05 13:25:00'),
    ('p-004', 'Use Case', 'Recommended Use', 'Daily training and treadmill runs', 6, '2026-02-05 13:25:00'),
    ('p-004', 'Care', 'Cleaning', 'Spot clean and air dry only', 7, '2026-02-05 13:25:00'),

    ('p-005', 'Brewing', 'Capacity', '12-cup carafe capacity', 1, '2026-01-20 08:30:00'),
    ('p-005', 'Brewing', 'Brew Modes', 'Regular and bold brew strength', 2, '2026-01-20 08:30:00'),
    ('p-005', 'Controls', 'Scheduler', '24-hour programmable auto brew', 3, '2026-01-20 08:30:00'),
    ('p-005', 'Maintenance', 'Reservoir', 'Removable water tank with filter basket', 4, '2026-01-20 08:30:00'),
    ('p-005', 'Safety', 'Auto Shutoff', 'Two-hour automatic shutoff', 5, '2026-01-20 08:30:00'),
    ('p-005', 'Included', 'Accessories', 'Reusable filter and measuring scoop', 6, '2026-01-20 08:30:00'),
    ('p-005', 'Materials', 'Finish', 'Matte black heat-resistant housing', 7, '2026-01-20 08:30:00'),

    ('p-006', 'Edition', 'Publication Year', '2025 edition', 1, '2026-01-18 09:55:00'),
    ('p-006', 'Format', 'Binding', 'Paperback', 2, '2026-01-18 09:55:00'),
    ('p-006', 'Content', 'Focus', 'Refactoring, reviews, tests, and maintainability', 3, '2026-01-18 09:55:00'),
    ('p-006', 'Details', 'Pages', '412 pages', 4, '2026-01-18 09:55:00'),
    ('p-006', 'Details', 'Language', 'English', 5, '2026-01-18 09:55:00'),
    ('p-006', 'Publisher', 'Publisher', 'O''Reilly Media', 6, '2026-01-18 09:55:00'),
    ('p-006', 'Identifiers', 'ISBN', '978-1-4920-2025-7', 7, '2026-01-18 09:55:00'),

    ('p-007', 'Ergonomics', 'Lumbar Support', 'Adjustable lumbar support pad', 1, '2026-02-22 12:10:00'),
    ('p-007', 'Ergonomics', 'Armrests', '3D adjustable armrests', 2, '2026-02-22 12:10:00'),
    ('p-007', 'Build', 'Frame', 'Steel frame with mesh backrest', 3, '2026-02-22 12:10:00'),
    ('p-007', 'Adjustability', 'Tilt', 'Synchro tilt with three lock positions', 4, '2026-02-22 12:10:00'),
    ('p-007', 'Dimensions', 'Seat Height', '46cm to 56cm seat height range', 5, '2026-02-22 12:10:00'),
    ('p-007', 'Capacity', 'Weight Capacity', 'Supports up to 136kg', 6, '2026-02-22 12:10:00'),
    ('p-007', 'Assembly', 'Included Tools', 'Allen key and fastener kit included', 7, '2026-02-22 12:10:00'),

    ('p-008', 'Contents', 'Included Items', 'Cleanser, toner, serum, moisturizer, night repair cream', 1, '2026-02-08 14:20:00'),
    ('p-008', 'Skin Type', 'Recommended For', 'Normal, dry, and combination skin', 2, '2026-02-08 14:20:00'),
    ('p-008', 'Formula', 'Key Actives', 'Niacinamide, ceramides, hyaluronic acid', 3, '2026-02-08 14:20:00'),
    ('p-008', 'Formula', 'Free From', 'Fragrance-free and cruelty-free', 4, '2026-02-08 14:20:00'),
    ('p-008', 'Usage', 'Routine', 'Morning and evening five-step routine', 5, '2026-02-08 14:20:00'),
    ('p-008', 'Packaging', 'Travel Friendly', '30ml component sizes', 6, '2026-02-08 14:20:00'),
    ('p-008', 'Shelf Life', 'After Opening', '12 months after opening', 7, '2026-02-08 14:20:00'),

    ('p-009', 'Platform', 'Supported Platform', 'PlayStation 5 physical disc', 1, '2026-03-02 15:10:00'),
    ('p-009', 'Gameplay', 'Genre', 'Action RPG with open-world missions', 2, '2026-03-02 15:10:00'),
    ('p-009', 'Gameplay', 'Modes', 'Single-player campaign and online co-op', 3, '2026-03-02 15:10:00'),
    ('p-009', 'Performance', 'Visual Modes', '4K quality mode and 60fps performance mode', 4, '2026-03-02 15:10:00'),
    ('p-009', 'Storage', 'Install Size', '88GB required storage', 5, '2026-03-02 15:10:00'),
    ('p-009', 'Rating', 'ESRB', 'Teen', 6, '2026-03-02 15:10:00'),
    ('p-009', 'Release', 'Release Date', '2026-03-15', 7, '2026-03-02 15:10:00'),

    ('p-010', 'Materials', 'Blade Material', 'Forged high-carbon stainless steel', 1, '2026-02-18 11:15:00'),
    ('p-010', 'Contents', 'Included Pieces', 'Chef, bread, utility, paring, santoku, shears, steel, block', 2, '2026-02-18 11:15:00'),
    ('p-010', 'Design', 'Construction', 'Full tang with triple-riveted handles', 3, '2026-02-18 11:15:00'),
    ('p-010', 'Performance', 'Edge', '15-degree precision ground edge', 4, '2026-02-18 11:15:00'),
    ('p-010', 'Care', 'Maintenance', 'Hand wash and dry immediately', 5, '2026-02-18 11:15:00'),
    ('p-010', 'Storage', 'Block', 'Acacia wood countertop block', 6, '2026-02-18 11:15:00'),
    ('p-010', 'Warranty', 'Coverage', 'Limited 60-month manufacturer warranty', 7, '2026-02-18 11:15:00');

INSERT INTO return_policies (
    product_id, return_window_days, condition_required, eligible_return_reasons,
    refund_type, restocking_fee_percent, return_shipping_paid_by, replacement_eligible,
    non_returnable_if, special_conditions, created_at
) VALUES
    ('p-001', 15, 'Factory sealed or defective', 'wrong_item,defective,damaged_in_transit,not_as_described,changed_mind,missing_parts', 'full_refund', 15, 'customer', 1, 'IMEI registered or screen cracked by customer', 'Restocking fee is waived and platform-paid return shipping applies when a defect is confirmed.', '2026-02-10 09:20:00'),
    ('p-002', 30, 'Any condition', 'wrong_item,defective,damaged_in_transit,not_as_described,changed_mind,missing_parts,late_delivery,other', 'full_refund', 0, 'platform', 1, 'Physical damage caused by customer', 'Open-box returns are accepted if all included accessories are returned.', '2026-02-15 10:20:00'),
    ('p-003', 30, 'Any condition', 'wrong_item,defective,damaged_in_transit,not_as_described,changed_mind,missing_parts,late_delivery,other', 'full_refund', 0, 'platform', 1, 'Physical damage caused by customer', 'Replacement is offered when stock is available; otherwise refund to original payment method.', '2026-01-28 11:50:00'),
    ('p-004', 30, 'Unworn, all tags attached', 'wrong_item,defective,not_as_described', 'full_refund', 0, 'platform', 0, 'Worn outdoors or tags removed', 'Returns are inspected for sole wear before approval.', '2026-02-05 13:30:00'),
    ('p-005', 30, 'Any condition', 'wrong_item,defective,damaged_in_transit,not_as_described,changed_mind,missing_parts,late_delivery,other', 'full_refund', 0, 'platform', 1, 'Coffee residue inside, hygiene concerns, or physical damage caused after delivery', 'Original accessories and drip basket must be included.', '2026-01-20 08:35:00'),
    ('p-006', 7, 'Unopened, shrink wrap intact', 'wrong_item,damaged_in_transit', 'store_credit', 0, 'platform', 0, 'Seal broken or pages written in', 'Approved returns are issued as store credit according to publisher handling rules.', '2026-01-18 10:00:00'),
    ('p-007', 30, 'Fully unassembled, all parts present', 'wrong_item,defective,damaged_in_transit,not_as_described,changed_mind,missing_parts,late_delivery,other', 'full_refund', 0, 'platform', 0, 'Chair assembled, fabric torn, or hardware parts missing', 'Original carton is required for carrier pickup scheduling.', '2026-02-22 12:15:00'),
    ('p-008', 15, 'Unopened, hygiene seal intact', 'wrong_item,defective,damaged_in_transit', 'store_credit', 0, 'platform', 0, 'Opened, used, or seal broken', 'No exchanges once the seal is broken due to hygiene policy.', '2026-02-08 14:25:00'),
    ('p-009', 15, 'Unopened, game seal intact', 'wrong_item,defective,damaged_in_transit', 'store_credit', 0, 'platform', 0, 'Download code redeemed or disc scratched by customer', 'Physical media must be returned with original artwork and insert.', '2026-03-02 15:15:00'),
    ('p-010', 30, 'Any condition', 'wrong_item,defective,damaged_in_transit,not_as_described,changed_mind,missing_parts,late_delivery,other', 'full_refund', 0, 'platform', 1, 'Knives sharpened or modified, or handles damaged', 'Protective blade sleeves must be used for carrier pickup.', '2026-02-18 11:20:00');

INSERT INTO customers (
    customer_id, first_name, last_name, email, phone, password_hash, date_of_birth, gender,
    account_status, email_verified, loyalty_tier, total_orders, total_spent, preferred_language,
    created_at, last_login_at
) VALUES
    ('cust-001', 'Alice', 'Johnson', 'alice.johnson@email.com', '+1-512-555-0131', 'pbkdf2$sha256$150000$alice$ee1a5b8b0f', '1991-04-18', 'female', 'active', 1, 'gold', 3, 1006.70, 'en', '2024-09-12 08:10:00', '2026-06-01 08:12:00'),
    ('cust-002', 'Bob', 'Martinez', 'bob.martinez@email.com', '+1-305-555-0144', 'pbkdf2$sha256$150000$bob$dd2c7c18aa', '1988-11-02', 'male', 'active', 1, 'prime', 2, 1638.72, 'en', '2023-12-01 14:35:00', '2026-05-31 21:45:00'),
    ('cust-003', 'Carol', 'Smith', 'carol.smith@email.com', '+1-773-555-0177', 'pbkdf2$sha256$150000$carol$74b451f2ce', '1995-02-25', 'female', 'active', 1, 'standard', 2, 595.23, 'en', '2025-01-19 10:05:00', '2026-05-30 19:10:00'),
    ('cust-004', 'David', 'Lee', 'david.lee@email.com', '+1-206-555-0192', 'pbkdf2$sha256$150000$david$3c78631ac0', '1986-06-14', 'male', 'active', 1, 'silver', 2, 463.79, 'en', '2024-05-06 09:25:00', '2026-05-31 07:55:00'),
    ('cust-005', 'Emma', 'Wilson', 'emma.wilson@email.com', '+1-617-555-0118', 'pbkdf2$sha256$150000$emma$2aa01f7bcc', '1993-09-09', 'female', 'active', 1, 'gold', 1, 952.58, 'en', '2024-11-22 16:20:00', '2026-05-29 23:10:00');

INSERT INTO customer_addresses (
    address_id, customer_id, address_label, recipient_name, recipient_phone, address_line_1,
    address_line_2, city, state, zip_code, country, is_default_shipping, is_default_billing, created_at
) VALUES
    ('addr-001', 'cust-001', 'home', 'Alice Johnson', '+1-512-555-0131', '1842 Barton Skyway', 'Apt 4B', 'Austin', 'TX', '78704', 'US', 1, 1, '2024-09-12 08:12:00'),
    ('addr-002', 'cust-001', 'work', 'Alice Johnson', '+1-512-555-0131', '410 Congress Ave', 'Suite 920', 'Austin', 'TX', '78701', 'US', 0, 0, '2025-02-02 09:00:00'),
    ('addr-003', 'cust-002', 'home', 'Bob Martinez', '+1-305-555-0144', '912 Biscayne Blvd', 'Unit 12C', 'Miami', 'FL', '33132', 'US', 1, 1, '2023-12-01 14:40:00'),
    ('addr-004', 'cust-002', 'work', 'Bob Martinez', '+1-305-555-0144', '88 Brickell Plaza', 'Floor 18', 'Miami', 'FL', '33131', 'US', 0, 0, '2024-03-08 11:25:00'),
    ('addr-005', 'cust-003', 'home', 'Carol Smith', '+1-773-555-0177', '1540 W Addison St', NULL, 'Chicago', 'IL', '60613', 'US', 1, 1, '2025-01-19 10:10:00'),
    ('addr-006', 'cust-004', 'home', 'David Lee', '+1-206-555-0192', '2406 Pine St', 'Unit 5', 'Seattle', 'WA', '98101', 'US', 1, 1, '2024-05-06 09:30:00'),
    ('addr-007', 'cust-004', 'work', 'David Lee', '+1-206-555-0192', '500 Terry Ave N', 'Desk 44', 'Seattle', 'WA', '98109', 'US', 0, 0, '2024-06-10 12:05:00'),
    ('addr-008', 'cust-005', 'home', 'Emma Wilson', '+1-617-555-0118', '63 Salem Street', 'Unit 3', 'Boston', 'MA', '02113', 'US', 1, 1, '2024-11-22 16:25:00');

INSERT INTO payment_methods (
    payment_method_id, customer_id, method_type, card_last4, card_brand, card_expiry_month,
    card_expiry_year, cardholder_name, billing_address_id, is_default, is_active, created_at
) VALUES
    ('pm-001', 'cust-001', 'credit_card', '4242', 'visa', 9, 2028, 'Alice Johnson', 'addr-001', 1, 1, '2024-09-12 08:15:00'),
    ('pm-002', 'cust-001', 'cod', NULL, NULL, NULL, NULL, 'Alice Johnson', 'addr-001', 0, 1, '2025-04-03 10:10:00'),
    ('pm-003', 'cust-002', 'credit_card', '5454', 'mastercard', 3, 2029, 'Bob Martinez', 'addr-003', 1, 1, '2023-12-01 14:42:00'),
    ('pm-004', 'cust-003', 'debit_card', '1122', 'visa', 7, 2027, 'Carol Smith', 'addr-005', 1, 1, '2025-01-19 10:15:00'),
    ('pm-005', 'cust-004', 'credit_card', '3005', 'amex', 11, 2028, 'David Lee', 'addr-006', 1, 1, '2024-05-06 09:35:00'),
    ('pm-006', 'cust-004', 'upi', NULL, NULL, NULL, NULL, 'David Lee', 'addr-006', 0, 1, '2025-01-11 08:45:00'),
    ('pm-007', 'cust-005', 'credit_card', '1881', 'visa', 5, 2029, 'Emma Wilson', 'addr-008', 1, 1, '2024-11-22 16:27:00');

INSERT INTO coupons (
    coupon_id, code, coupon_type, discount_value, min_order_amount, max_discount_amount,
    valid_from, valid_until, usage_limit_total, usage_limit_per_customer, used_count, is_active, created_at
) VALUES
    ('cp-001', 'SAVE10', 'percent', 10, 100, 50, '2026-05-01', '2026-06-30', 1000, 1, 1, 1, '2026-05-01 00:00:00'),
    ('cp-002', 'FREESHIP', 'free_shipping', 5.99, 25, 5.99, '2026-05-01', '2026-06-30', 2000, 2, 1, 1, '2026-05-01 00:00:00');

INSERT INTO wishlists (wishlist_id, customer_id, name, is_public, created_at) VALUES
    ('wl-001', 'cust-001', 'Birthday Upgrades', 0, '2026-05-10 18:30:00'),
    ('wl-002', 'cust-005', 'Home Refresh', 1, '2026-05-14 20:15:00');

INSERT INTO wishlist_items (wishlist_id, product_id, added_at, note, created_at) VALUES
    ('wl-001', 'p-002', '2026-05-10 18:31:00', 'Considering this for remote work setup.', '2026-05-10 18:31:00'),
    ('wl-001', 'p-007', '2026-05-10 18:32:00', 'Need better back support at home office.', '2026-05-10 18:32:00'),
    ('wl-001', 'p-010', '2026-05-11 09:10:00', 'Gift option for parents.', '2026-05-11 09:10:00'),
    ('wl-002', 'p-005', '2026-05-14 20:16:00', 'Kitchen upgrade after current machine fails.', '2026-05-14 20:16:00'),
    ('wl-002', 'p-007', '2026-05-14 20:17:00', 'Desk chair shortlist for study room.', '2026-05-14 20:17:00');

INSERT INTO cart_items (customer_id, product_id, quantity, price_at_add, saved_for_later, added_at, created_at) VALUES
    ('cust-001', 'p-002', 1, 1199.99, 0, '2026-05-31 20:05:00', '2026-05-31 20:05:00'),
    ('cust-005', 'p-009', 2, 59.99, 0, '2026-05-30 22:10:00', '2026-05-30 22:10:00');

INSERT INTO orders (
    order_id, customer_id, order_status, payment_status, subtotal, tax_amount, shipping_cost,
    discount_amount, coupon_code, coupon_discount, total_amount, shipping_address_id,
    billing_address_id, payment_method_id, shipping_method, estimated_delivery_date,
    actual_delivery_date, tracking_number, shipping_carrier, cancellation_reason,
    special_instructions, created_at, updated_at
) VALUES
    ('ord-001', 'cust-001', 'delivered', 'paid', 799.99, 66.00, 0.00, 100.00, NULL, 0.00, 865.99, 'addr-001', 'addr-001', 'pm-001', 'standard', '2026-05-28', '2026-05-28', 'TRK-NSX20-001', 'ShipFast', NULL, 'Leave at front desk if unattended.', '2026-05-24 09:12:00', '2026-05-28 16:40:00'),
    ('ord-002', 'cust-002', 'delivered', 'paid', 1499.98, 123.75, 14.99, 250.00, NULL, 0.00, 1638.72, 'addr-003', 'addr-003', 'pm-003', 'express', '2026-05-24', '2026-05-24', 'TRK-TBP15-002', 'QuickAir', NULL, 'Signature required for laptop delivery.', '2026-05-20 10:05:00', '2026-05-24 18:05:00'),
    ('ord-003', 'cust-003', 'delivered', 'paid', 214.98, 17.74, 5.99, 40.00, 'SAVE10', 21.50, 217.21, 'addr-005', 'addr-005', 'pm-004', 'standard', '2026-05-21', '2026-05-21', 'TRK-BMEL-003', 'GroundLine', NULL, 'Call on arrival because building door is locked.', '2026-05-18 08:40:00', '2026-05-21 15:10:00'),
    ('ord-004', 'cust-003', 'delivered', 'paid', 339.98, 28.05, 9.99, 70.00, NULL, 0.00, 378.02, 'addr-005', 'addr-005', 'pm-004', 'standard', '2026-04-18', '2026-04-18', 'TRK-SET-004', 'GroundLine', NULL, NULL, '2026-04-10 11:15:00', '2026-04-18 14:45:00'),
    ('ord-005', 'cust-004', 'delivered', 'paid', 349.99, 28.87, 19.99, 50.00, NULL, 0.00, 398.85, 'addr-006', 'addr-006', 'pm-005', 'express', '2026-03-25', '2026-03-25', 'TRK-ERG-005', 'PrimeFreight', NULL, 'Deliver to concierge desk.', '2026-03-20 13:35:00', '2026-03-25 17:30:00'),
    ('ord-006', 'cust-005', 'delivered', 'paid', 879.98, 72.60, 0.00, 120.00, NULL, 0.00, 952.58, 'addr-008', 'addr-008', 'pm-007', 'standard', '2026-04-28', '2026-04-28', 'TRK-EMM-006', 'ShipFast', NULL, NULL, '2026-04-22 15:20:00', '2026-04-28 12:10:00'),
    ('ord-007', 'cust-004', 'out_for_delivery', 'paid', 59.99, 4.95, 5.99, 10.00, 'FREESHIP', 5.99, 64.94, 'addr-007', 'addr-006', 'pm-006', 'same_day', '2026-06-01', NULL, 'TRK-CQ25-007', 'MetroDash', NULL, 'Reception closes at 6 PM.', '2026-05-30 09:30:00', '2026-06-01 08:40:00'),
    ('ord-008', 'cust-001', 'return_initiated', 'paid', 129.99, 10.72, 0.00, 0.00, NULL, 0.00, 140.71, 'addr-001', 'addr-001', 'pm-002', 'standard', '2026-05-29', '2026-05-29', 'TRK-SSRP-008', 'ShipFast', NULL, NULL, '2026-05-26 12:15:00', '2026-05-31 10:20:00'),
    ('ord-009', 'cust-002', 'refunded', 'refunded', 299.99, 24.75, 0.00, 50.00, NULL, 0.00, 324.74, 'addr-003', 'addr-003', 'pm-003', 'standard', '2026-05-12', '2026-05-12', 'TRK-SWAP-009', 'ShipFast', NULL, NULL, '2026-05-08 14:22:00', '2026-05-21 16:05:00'),
    ('ord-010', 'cust-001', 'cancelled', 'pending', 299.99, 24.75, 0.00, 50.00, NULL, 0.00, 324.74, 'addr-002', 'addr-001', 'pm-001', 'standard', '2026-06-03', NULL, NULL, NULL, 'Customer requested cancellation before shipment release.', NULL, '2026-05-31 07:05:00', '2026-05-31 07:50:00');

INSERT INTO customer_coupon_usage (coupon_id, customer_id, order_id, used_at, created_at) VALUES
    ('cp-001', 'cust-003', 'ord-003', '2026-05-18 08:40:00', '2026-05-18 08:40:00'),
    ('cp-002', 'cust-004', 'ord-007', '2026-05-30 09:30:00', '2026-05-30 09:30:00');

INSERT INTO order_items (
    item_id, order_id, product_id, seller_id, quantity, unit_price, original_unit_price,
    discount_applied, tax_rate, tax_amount, total_price, item_status, is_gift, gift_message, created_at
) VALUES
    (1, 'ord-001', 'p-001', 's-001', 1, 799.99, 899.99, 100.00, 8.25, 66.00, 865.99, 'active', 0, NULL, '2026-05-24 09:13:00'),
    (2, 'ord-002', 'p-002', 's-001', 1, 1199.99, 1399.99, 200.00, 8.25, 99.00, 1298.99, 'active', 0, NULL, '2026-05-20 10:06:00'),
    (3, 'ord-002', 'p-003', 's-001', 1, 299.99, 349.99, 50.00, 8.25, 24.75, 324.74, 'active', 1, 'Happy anniversary!', '2026-05-20 10:06:30'),
    (4, 'ord-003', 'p-005', 's-003', 1, 189.99, 229.99, 40.00, 8.25, 15.68, 205.67, 'active', 0, NULL, '2026-05-18 08:41:00'),
    (5, 'ord-003', 'p-006', 's-003', 1, 24.99, 24.99, 0.00, 8.25, 2.06, 27.05, 'active', 0, NULL, '2026-05-18 08:41:10'),
    (6, 'ord-004', 'p-010', 's-003', 1, 149.99, 179.99, 30.00, 8.25, 12.37, 162.36, 'active', 0, NULL, '2026-04-10 11:16:00'),
    (7, 'ord-004', 'p-005', 's-003', 1, 189.99, 229.99, 40.00, 8.25, 15.68, 205.67, 'active', 0, NULL, '2026-04-10 11:16:10'),
    (8, 'ord-005', 'p-007', 's-003', 1, 349.99, 399.99, 50.00, 8.25, 28.87, 378.86, 'active', 0, NULL, '2026-03-20 13:36:00'),
    (9, 'ord-006', 'p-001', 's-001', 1, 799.99, 899.99, 100.00, 8.25, 66.00, 865.99, 'active', 0, NULL, '2026-04-22 15:21:00'),
    (10, 'ord-006', 'p-008', 's-002', 1, 79.99, 99.99, 20.00, 8.25, 6.60, 86.59, 'active', 0, NULL, '2026-04-22 15:21:10'),
    (11, 'ord-007', 'p-009', 's-001', 1, 59.99, 69.99, 10.00, 8.25, 4.95, 64.94, 'active', 0, NULL, '2026-05-30 09:31:00'),
    (12, 'ord-008', 'p-004', 's-002', 1, 129.99, 129.99, 0.00, 8.25, 10.72, 140.71, 'return_requested', 0, NULL, '2026-05-26 12:16:00'),
    (13, 'ord-009', 'p-003', 's-001', 1, 299.99, 349.99, 50.00, 8.25, 24.75, 324.74, 'refunded', 0, NULL, '2026-05-08 14:23:00'),
    (14, 'ord-010', 'p-003', 's-001', 1, 299.99, 349.99, 50.00, 8.25, 24.75, 324.74, 'cancelled', 0, NULL, '2026-05-31 07:06:00');

INSERT INTO order_status_history (order_id, previous_status, new_status, notes, location, changed_at, created_at) VALUES
    ('ord-001', NULL, 'pending', 'Order placed successfully.', 'Austin, TX', '2026-05-24 09:12:00', '2026-05-24 09:12:00'),
    ('ord-001', 'pending', 'confirmed', 'Payment authorized and order confirmed.', 'Austin, TX', '2026-05-24 09:15:00', '2026-05-24 09:15:00'),
    ('ord-001', 'confirmed', 'processing', 'Warehouse started picking the unit.', 'Dallas, TX', '2026-05-24 11:30:00', '2026-05-24 11:30:00'),
    ('ord-001', 'processing', 'shipped', 'Package handed to ShipFast.', 'Dallas, TX', '2026-05-25 08:40:00', '2026-05-25 08:40:00'),
    ('ord-001', 'shipped', 'delivered', 'Delivered to residential address.', 'Austin, TX', '2026-05-28 16:40:00', '2026-05-28 16:40:00'),

    ('ord-002', NULL, 'pending', 'Order placed successfully.', 'Miami, FL', '2026-05-20 10:05:00', '2026-05-20 10:05:00'),
    ('ord-002', 'pending', 'confirmed', 'Card payment approved.', 'Miami, FL', '2026-05-20 10:08:00', '2026-05-20 10:08:00'),
    ('ord-002', 'confirmed', 'processing', 'Laptop and headset packed together.', 'Atlanta, GA', '2026-05-20 14:15:00', '2026-05-20 14:15:00'),
    ('ord-002', 'processing', 'shipped', 'Express shipment departed hub.', 'Atlanta, GA', '2026-05-21 06:05:00', '2026-05-21 06:05:00'),
    ('ord-002', 'shipped', 'delivered', 'Recipient signed for package.', 'Miami, FL', '2026-05-24 18:05:00', '2026-05-24 18:05:00'),

    ('ord-003', NULL, 'pending', 'Order placed successfully.', 'Chicago, IL', '2026-05-18 08:40:00', '2026-05-18 08:40:00'),
    ('ord-003', 'pending', 'confirmed', 'Debit card charged and order confirmed.', 'Chicago, IL', '2026-05-18 08:42:00', '2026-05-18 08:42:00'),
    ('ord-003', 'confirmed', 'processing', 'Kitchen appliance staged for shipment.', 'Columbus, OH', '2026-05-18 16:30:00', '2026-05-18 16:30:00'),
    ('ord-003', 'processing', 'shipped', 'Ground shipment in carrier network.', 'Columbus, OH', '2026-05-19 09:10:00', '2026-05-19 09:10:00'),
    ('ord-003', 'shipped', 'delivered', 'Left with front desk after phone confirmation.', 'Chicago, IL', '2026-05-21 15:10:00', '2026-05-21 15:10:00'),

    ('ord-004', NULL, 'pending', 'Order placed successfully.', 'Chicago, IL', '2026-04-10 11:15:00', '2026-04-10 11:15:00'),
    ('ord-004', 'pending', 'confirmed', 'Payment captured.', 'Chicago, IL', '2026-04-10 11:18:00', '2026-04-10 11:18:00'),
    ('ord-004', 'confirmed', 'processing', 'Knife set packed with coffee maker.', 'Columbus, OH', '2026-04-11 09:20:00', '2026-04-11 09:20:00'),
    ('ord-004', 'processing', 'shipped', 'GroundLine picked up the parcel.', 'Columbus, OH', '2026-04-12 07:45:00', '2026-04-12 07:45:00'),
    ('ord-004', 'shipped', 'delivered', 'Package delivered to apartment mailbox room.', 'Chicago, IL', '2026-04-18 14:45:00', '2026-04-18 14:45:00'),

    ('ord-005', NULL, 'pending', 'Order placed successfully.', 'Seattle, WA', '2026-03-20 13:35:00', '2026-03-20 13:35:00'),
    ('ord-005', 'pending', 'confirmed', 'Amex charge approved.', 'Seattle, WA', '2026-03-20 13:37:00', '2026-03-20 13:37:00'),
    ('ord-005', 'confirmed', 'processing', 'Large item picked and boxed.', 'Columbus, OH', '2026-03-21 10:50:00', '2026-03-21 10:50:00'),
    ('ord-005', 'processing', 'shipped', 'PrimeFreight linehaul departed warehouse.', 'Columbus, OH', '2026-03-22 06:10:00', '2026-03-22 06:10:00'),
    ('ord-005', 'shipped', 'delivered', 'Concierge accepted the chair carton.', 'Seattle, WA', '2026-03-25 17:30:00', '2026-03-25 17:30:00'),

    ('ord-006', NULL, 'pending', 'Order placed successfully.', 'Boston, MA', '2026-04-22 15:20:00', '2026-04-22 15:20:00'),
    ('ord-006', 'pending', 'confirmed', 'Card payment approved.', 'Boston, MA', '2026-04-22 15:24:00', '2026-04-22 15:24:00'),
    ('ord-006', 'confirmed', 'processing', 'Multi-item order packed.', 'Dallas, TX', '2026-04-23 11:40:00', '2026-04-23 11:40:00'),
    ('ord-006', 'processing', 'shipped', 'Shipment departed Dallas hub.', 'Dallas, TX', '2026-04-24 08:25:00', '2026-04-24 08:25:00'),
    ('ord-006', 'shipped', 'delivered', 'Package delivered to customer mailbox room.', 'Boston, MA', '2026-04-28 12:10:00', '2026-04-28 12:10:00'),

    ('ord-007', NULL, 'pending', 'Order placed successfully.', 'Seattle, WA', '2026-05-30 09:30:00', '2026-05-30 09:30:00'),
    ('ord-007', 'pending', 'confirmed', 'UPI payment captured.', 'Seattle, WA', '2026-05-30 09:31:00', '2026-05-30 09:31:00'),
    ('ord-007', 'confirmed', 'shipped', 'Same-day courier picked up the package.', 'Seattle, WA', '2026-05-31 13:05:00', '2026-05-31 13:05:00'),
    ('ord-007', 'shipped', 'out_for_delivery', 'Courier is en route to office address.', 'Seattle, WA', '2026-06-01 08:40:00', '2026-06-01 08:40:00'),

    ('ord-008', NULL, 'pending', 'Order placed successfully.', 'Austin, TX', '2026-05-26 12:15:00', '2026-05-26 12:15:00'),
    ('ord-008', 'pending', 'confirmed', 'Cash on delivery order confirmed.', 'Austin, TX', '2026-05-26 12:17:00', '2026-05-26 12:17:00'),
    ('ord-008', 'confirmed', 'processing', 'Shoes picked from seller inventory.', 'Los Angeles, CA', '2026-05-26 17:20:00', '2026-05-26 17:20:00'),
    ('ord-008', 'processing', 'shipped', 'Parcel inducted into ShipFast.', 'Los Angeles, CA', '2026-05-27 09:05:00', '2026-05-27 09:05:00'),
    ('ord-008', 'shipped', 'delivered', 'Delivered and cash collected at doorstep.', 'Austin, TX', '2026-05-29 14:25:00', '2026-05-29 14:25:00'),
    ('ord-008', 'delivered', 'return_initiated', 'Customer reported fit issue and opened a return request.', 'Austin, TX', '2026-05-31 10:20:00', '2026-05-31 10:20:00'),

    ('ord-009', NULL, 'pending', 'Order placed successfully.', 'Miami, FL', '2026-05-08 14:22:00', '2026-05-08 14:22:00'),
    ('ord-009', 'pending', 'confirmed', 'Payment authorized.', 'Miami, FL', '2026-05-08 14:24:00', '2026-05-08 14:24:00'),
    ('ord-009', 'confirmed', 'shipped', 'Headphones shipped from regional warehouse.', 'Atlanta, GA', '2026-05-09 07:45:00', '2026-05-09 07:45:00'),
    ('ord-009', 'shipped', 'delivered', 'Delivered to customer home.', 'Miami, FL', '2026-05-12 11:15:00', '2026-05-12 11:15:00'),
    ('ord-009', 'delivered', 'return_initiated', 'Customer reported intermittent right earcup audio.', 'Miami, FL', '2026-05-14 09:30:00', '2026-05-14 09:30:00'),
    ('ord-009', 'return_initiated', 'returned', 'Returned unit received and inspected.', 'Atlanta, GA', '2026-05-19 13:20:00', '2026-05-19 13:20:00'),
    ('ord-009', 'returned', 'refunded', 'Refund and goodwill store credit completed.', 'Miami, FL', '2026-05-21 16:05:00', '2026-05-21 16:05:00'),

    ('ord-010', NULL, 'pending', 'Order placed successfully.', 'Austin, TX', '2026-05-31 07:05:00', '2026-05-31 07:05:00'),
    ('ord-010', 'pending', 'confirmed', 'Card authorization completed before release.', 'Austin, TX', '2026-05-31 07:06:00', '2026-05-31 07:06:00'),
    ('ord-010', 'confirmed', 'cancelled', 'Customer cancelled before shipment creation.', 'Austin, TX', '2026-05-31 07:50:00', '2026-05-31 07:50:00');

INSERT INTO shipment_tracking (order_id, event_type, location, description, event_timestamp, created_at) VALUES
    ('ord-001', 'order_placed', 'Austin, TX', 'Order received by ShopSmart.', '2026-05-24 09:12:00', '2026-05-24 09:12:00'),
    ('ord-001', 'confirmed', 'Austin, TX', 'Payment authorization confirmed.', '2026-05-24 09:15:00', '2026-05-24 09:15:00'),
    ('ord-001', 'in_transit', 'Dallas, TX', 'Package departed fulfillment center.', '2026-05-25 08:40:00', '2026-05-25 08:40:00'),
    ('ord-001', 'delivered', 'Austin, TX', 'Delivered to front desk.', '2026-05-28 16:40:00', '2026-05-28 16:40:00'),

    ('ord-002', 'order_placed', 'Miami, FL', 'Order received by ShopSmart.', '2026-05-20 10:05:00', '2026-05-20 10:05:00'),
    ('ord-002', 'confirmed', 'Miami, FL', 'Payment captured for express order.', '2026-05-20 10:08:00', '2026-05-20 10:08:00'),
    ('ord-002', 'in_transit', 'Atlanta, GA', 'Express parcel departed sort facility.', '2026-05-21 06:05:00', '2026-05-21 06:05:00'),
    ('ord-002', 'delivered', 'Miami, FL', 'Signed delivery completed.', '2026-05-24 18:05:00', '2026-05-24 18:05:00'),

    ('ord-003', 'order_placed', 'Chicago, IL', 'Order received by ShopSmart.', '2026-05-18 08:40:00', '2026-05-18 08:40:00'),
    ('ord-003', 'confirmed', 'Chicago, IL', 'Debit card payment approved.', '2026-05-18 08:42:00', '2026-05-18 08:42:00'),
    ('ord-003', 'in_transit', 'Columbus, OH', 'Ground shipment left warehouse.', '2026-05-19 09:10:00', '2026-05-19 09:10:00'),
    ('ord-003', 'delivered', 'Chicago, IL', 'Delivered to front desk contact.', '2026-05-21 15:10:00', '2026-05-21 15:10:00'),

    ('ord-004', 'order_placed', 'Chicago, IL', 'Order received by ShopSmart.', '2026-04-10 11:15:00', '2026-04-10 11:15:00'),
    ('ord-004', 'confirmed', 'Chicago, IL', 'Payment approved.', '2026-04-10 11:18:00', '2026-04-10 11:18:00'),
    ('ord-004', 'in_transit', 'Columbus, OH', 'Parcel moving through carrier network.', '2026-04-12 07:45:00', '2026-04-12 07:45:00'),
    ('ord-004', 'delivered', 'Chicago, IL', 'Package delivered to mail room.', '2026-04-18 14:45:00', '2026-04-18 14:45:00'),

    ('ord-005', 'order_placed', 'Seattle, WA', 'Order received by ShopSmart.', '2026-03-20 13:35:00', '2026-03-20 13:35:00'),
    ('ord-005', 'confirmed', 'Seattle, WA', 'Payment confirmed.', '2026-03-20 13:37:00', '2026-03-20 13:37:00'),
    ('ord-005', 'in_transit', 'Columbus, OH', 'Large parcel departed linehaul center.', '2026-03-22 06:10:00', '2026-03-22 06:10:00'),
    ('ord-005', 'delivered', 'Seattle, WA', 'Concierge accepted delivery.', '2026-03-25 17:30:00', '2026-03-25 17:30:00'),

    ('ord-006', 'order_placed', 'Boston, MA', 'Order received by ShopSmart.', '2026-04-22 15:20:00', '2026-04-22 15:20:00'),
    ('ord-006', 'confirmed', 'Boston, MA', 'Payment approved.', '2026-04-22 15:24:00', '2026-04-22 15:24:00'),
    ('ord-006', 'in_transit', 'Dallas, TX', 'Shipment departed regional hub.', '2026-04-24 08:25:00', '2026-04-24 08:25:00'),
    ('ord-006', 'delivered', 'Boston, MA', 'Delivered to secured package room.', '2026-04-28 12:10:00', '2026-04-28 12:10:00'),

    ('ord-007', 'order_placed', 'Seattle, WA', 'Same-day order placed.', '2026-05-30 09:30:00', '2026-05-30 09:30:00'),
    ('ord-007', 'confirmed', 'Seattle, WA', 'UPI payment confirmed.', '2026-05-30 09:31:00', '2026-05-30 09:31:00'),
    ('ord-007', 'in_transit', 'Seattle, WA', 'Courier departed pickup point.', '2026-05-31 13:05:00', '2026-05-31 13:05:00'),
    ('ord-007', 'out_for_delivery', 'Seattle, WA', 'Courier is approaching destination.', '2026-06-01 08:40:00', '2026-06-01 08:40:00'),

    ('ord-008', 'order_placed', 'Austin, TX', 'Cash on delivery order placed.', '2026-05-26 12:15:00', '2026-05-26 12:15:00'),
    ('ord-008', 'confirmed', 'Austin, TX', 'Order confirmed for seller shipment.', '2026-05-26 12:17:00', '2026-05-26 12:17:00'),
    ('ord-008', 'in_transit', 'Los Angeles, CA', 'Parcel left seller facility.', '2026-05-27 09:05:00', '2026-05-27 09:05:00'),
    ('ord-008', 'delivered', 'Austin, TX', 'Delivered to doorstep and payment collected.', '2026-05-29 14:25:00', '2026-05-29 14:25:00'),

    ('ord-009', 'order_placed', 'Miami, FL', 'Order received by ShopSmart.', '2026-05-08 14:22:00', '2026-05-08 14:22:00'),
    ('ord-009', 'confirmed', 'Miami, FL', 'Card payment confirmed.', '2026-05-08 14:24:00', '2026-05-08 14:24:00'),
    ('ord-009', 'in_transit', 'Atlanta, GA', 'Shipment in transit to destination.', '2026-05-09 07:45:00', '2026-05-09 07:45:00'),
    ('ord-009', 'delivered', 'Miami, FL', 'Headphones delivered to porch.', '2026-05-12 11:15:00', '2026-05-12 11:15:00'),
    ('ord-009', 'returned_to_sender', 'Atlanta, GA', 'Returned unit received back at inspection center.', '2026-05-19 13:20:00', '2026-05-19 13:20:00'),

    ('ord-010', 'order_placed', 'Austin, TX', 'Order received by ShopSmart.', '2026-05-31 07:05:00', '2026-05-31 07:05:00'),
    ('ord-010', 'confirmed', 'Austin, TX', 'Payment authorization created before cancellation.', '2026-05-31 07:06:00', '2026-05-31 07:06:00');

INSERT INTO return_requests (
    return_id, order_item_id, customer_id, product_id, quantity, return_reason_code,
    return_reason_description, item_condition_reported, has_original_packaging, has_all_accessories,
    preferred_resolution, status, initiated_at, approved_at, pickup_scheduled_date,
    received_at, completed_at, rejection_reason, inspector_notes, created_at
) VALUES
    ('ret-001', 12, 'cust-001', 'p-004', 1, 'not_as_described', 'Shoes fit narrower than listing expected and pinch during use indoors.', 'like_new', 1, 1, 'full_refund', 'pending', '2026-05-31 10:20:00', NULL, NULL, NULL, NULL, NULL, 'Customer uploaded sizing photos and requested courier pickup.', '2026-05-31 10:20:00'),
    ('ret-002', 13, 'cust-002', 'p-003', 1, 'defective', 'Right earcup audio cuts out after ten minutes of playback.', 'good', 1, 1, 'full_refund', 'completed', '2026-05-14 09:30:00', '2026-05-14 12:10:00', '2026-05-15', '2026-05-18 11:05:00', '2026-05-21 16:05:00', NULL, 'Inspection confirmed intermittent hardware fault and approved refund plus goodwill credit.', '2026-05-14 09:30:00'),
    ('ret-003', 10, 'cust-005', 'p-008', 1, 'changed_mind', 'Customer tried to return after deciding product was not needed.', 'factory_sealed', 1, 1, 'store_credit', 'rejected', '2026-05-29 09:45:00', NULL, NULL, NULL, NULL, 'Return window expired on 2026-05-13 for this hygiene-sealed product.', 'Policy reviewed with customer and late return was declined.', '2026-05-29 09:45:00');

INSERT INTO refund_transactions (
    refund_id, return_id, order_id, customer_id, amount, refund_method, refund_status,
    payment_reference, initiated_at, completed_at, failure_reason, created_at
) VALUES
    ('rf-001', 'ret-002', 'ord-009', 'cust-002', 299.99, 'original_payment', 'completed', 'REF-ORIG-20260521-0001', '2026-05-19 14:00:00', '2026-05-21 15:20:00', NULL, '2026-05-19 14:00:00'),
    ('rf-002', 'ret-002', 'ord-009', 'cust-002', 15.00, 'store_credit', 'completed', 'SC-20260521-0042', '2026-05-21 15:25:00', '2026-05-21 16:05:00', NULL, '2026-05-21 15:25:00');

INSERT INTO product_reviews (
    review_id, product_id, customer_id, order_item_id, rating, title, body, pros, cons,
    is_verified_purchase, is_approved, helpful_count, not_helpful_count, created_at
) VALUES
    ('rev-001', 'p-001', 'cust-001', 1, 5, 'Excellent camera and battery life', 'The phone has been fast, the display is bright outdoors, and the battery easily lasts a full day with navigation and video calls.', 'Great camera detail; smooth performance; fast charging', 'Fingerprint sensor placement took a day to get used to', 1, 1, 14, 1, '2026-05-30 19:10:00'),
    ('rev-002', 'p-003', 'cust-002', 3, 4, 'Strong ANC for flights', 'Noise cancellation is impressive and the sound is warm. Ear cups get a bit warm on long sessions but overall it is a very good travel headset.', 'Effective ANC; comfortable fit; solid battery life', 'Touch controls can be overly sensitive', 1, 1, 8, 0, '2026-05-27 12:40:00'),
    ('rev-003', 'p-005', 'cust-003', 4, 5, 'Reliable weekday coffee maker', 'Setup was easy and the timer is dependable. Coffee stays hot without tasting burnt and the removable reservoir makes cleaning simple.', 'Easy cleaning; bold mode works well; useful timer', 'Carafe lid could pour more smoothly', 1, 1, 11, 0, '2026-05-26 08:20:00'),
    ('rev-004', 'p-005', 'cust-003', 7, 4, 'Good replacement for our old brewer', 'This is our second purchase for a family member. It brews consistently and feels sturdy, though the water level markings are a bit hard to read.', 'Consistent brewing; sturdy body', 'Water markings are subtle', 1, 1, 4, 0, '2026-04-25 09:05:00'),
    ('rev-005', 'p-001', 'cust-005', 9, 4, 'Premium feel with great screen', 'The screen quality is excellent and the phone feels premium. I would prefer slightly smaller dimensions, but performance and cameras are top tier.', 'Excellent screen; fast processor; premium build', 'Large size for smaller hands', 1, 1, 6, 1, '2026-05-05 18:30:00');

INSERT INTO customer_notifications (
    customer_id, notification_type, title, body, reference_id, reference_type, is_read, created_at
) VALUES
    ('cust-004', 'order_update', 'Your order is out for delivery', 'Order ord-007 is out for delivery today and should arrive before 6 PM.', 'ord-007', 'order', 0, '2026-06-01 08:45:00'),
    ('cust-001', 'return_update', 'Return request received', 'We received your return request for order ord-008 and will review it within 24 hours.', 'ret-001', 'return', 0, '2026-05-31 10:22:00'),
    ('cust-003', 'promo', 'Save on home upgrades this week', 'Use code SAVE10 on eligible home and kitchen products before 2026-06-30.', 'p-005', 'product', 1, '2026-05-20 07:00:00'),
    ('cust-002', 'refund_processed', 'Refund completed for your return', 'Your refund for order ord-009 has been completed. Original payment refund and store credit are both available now.', 'rf-001', 'refund', 0, '2026-05-21 16:10:00'),
    ('cust-001', 'review_request', 'How was your NovaStar X20?', 'Your order ord-001 was delivered. Share a review to help other shoppers.', 'p-001', 'product', 1, '2026-05-29 09:00:00');

COMMIT;
