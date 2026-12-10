# Database Schema — Yalinnette Beauty

> Generated from the Django models (`apps/*/models.py`) on 2026-12-08. PostgreSQL 17. All timestamps are stored in UTC (`USE_TZ=True`); the business calendar is America/Puerto_Rico.

Integrity rules enforced in the database (not only in Python):

- `inventory_inventory`: CHECK `on_hand >= 0`, `reserved >= 0`, `reserved <= on_hand` (via model constraints).
- `inventory_inventorymovement` and `audit_auditlog`: append-only — a PL/pgSQL trigger (`yb_reject_mutation`) rejects UPDATE and DELETE.
- `accounts_user`: case-insensitive unique email (`Lower(email)` unique constraint).
- Money columns are `numeric(…, 2)`; amounts sent to Stripe are integer cents computed server-side.

## `accounts`

### User — `accounts_user`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `password` | varchar(128) | no |  |
| `last_login` | timestamp with time zone | yes |  |
| `is_superuser` | boolean | no |  |
| `created_at` | timestamp with time zone | no | indexed |
| `updated_at` | timestamp with time zone | no |  |
| `public_id` | uuid | no | unique |
| `email` | varchar(254) | no | unique |
| `first_name` | varchar(80) | no |  |
| `last_name` | varchar(80) | no |  |
| `role` | varchar(20) | no | indexed; choices: CUSTOMER, ADMIN, SUPER_ADMIN |
| `is_active` | boolean | no |  |
| `is_staff` | boolean | no |  |
| `email_verified` | boolean | no |  |
| `blocked_at` | timestamp with time zone | yes |  |
| `blocked_reason` | varchar(255) | no |  |
| `terms_accepted_at` | timestamp with time zone | yes |  |
| `password_changed_at` | timestamp with time zone | yes |  |
| `last_login_ip` | inet | yes |  |

Constraints: `user_email_ci_unique`, `user_role_valid`

### CustomerProfile — `accounts_customerprofile`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `created_at` | timestamp with time zone | no | indexed |
| `updated_at` | timestamp with time zone | no |  |
| `user_id` | bigint | no | unique; FK → accounts_user (CASCADE) |
| `phone_primary` | varchar(20) | no |  |
| `phone_secondary` | varchar(20) | no |  |
| `avatar` | varchar(100) | no |  |
| `stripe_customer_id` | varchar(64) | no | indexed |
| `default_payment_method_id` | varchar(64) | no |  |
| `marketing_opt_in` | boolean | no |  |

### AdminProfile — `accounts_adminprofile`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `created_at` | timestamp with time zone | no | indexed |
| `updated_at` | timestamp with time zone | no |  |
| `user_id` | bigint | no | unique; FK → accounts_user (CASCADE) |
| `phone` | varchar(20) | no |  |
| `avatar` | varchar(100) | no |  |
| `title` | varchar(80) | no |  |

### Address — `accounts_address`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `created_at` | timestamp with time zone | no | indexed |
| `updated_at` | timestamp with time zone | no |  |
| `user_id` | bigint | no | indexed; FK → accounts_user (CASCADE) |
| `kind` | varchar(12) | no | choices: postal, physical, shipping |
| `label` | varchar(60) | no |  |
| `recipient_name` | varchar(160) | no |  |
| `line1` | varchar(160) | no |  |
| `line2` | varchar(160) | no |  |
| `urbanization` | varchar(120) | no |  |
| `city` | varchar(80) | no |  |
| `state` | varchar(40) | no |  |
| `postal_code` | varchar(10) | no |  |
| `country` | varchar(2) | no |  |
| `phone` | varchar(20) | no |  |
| `is_default` | boolean | no |  |

Constraints: `one_default_address_per_kind`

### OneTimeToken — `accounts_onetimetoken`

Single-use, expiring token (email verification, password reset, email change, admin invite).

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `user_id` | bigint | no | indexed; FK → accounts_user (CASCADE) |
| `purpose` | varchar(20) | no | choices: verify_email, password_reset, email_change, admin_invite |
| `token_hash` | varchar(64) | no | unique |
| `payload` | jsonb | no |  |
| `created_at` | timestamp with time zone | no |  |
| `expires_at` | timestamp with time zone | no |  |
| `used_at` | timestamp with time zone | yes |  |

### UserSession — `accounts_usersession`

Server-side registry of a user's active sessions (for listing and remote revocation).

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `user_id` | bigint | no | indexed; FK → accounts_user (CASCADE) |
| `session_key` | varchar(40) | no | unique |
| `public_id` | uuid | no | unique |
| `ip_address` | inet | yes |  |
| `user_agent` | varchar(400) | no |  |
| `auth_method` | varchar(30) | no |  |
| `created_at` | timestamp with time zone | no |  |
| `last_seen_at` | timestamp with time zone | no |  |
| `expires_at` | timestamp with time zone | yes |  |
| `revoked_at` | timestamp with time zone | yes |  |

## `security`

### MFACredential — `security_mfacredential`

TOTP authenticator (Microsoft/Google Authenticator, etc.). The secret is encrypted at rest.

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `created_at` | timestamp with time zone | no | indexed |
| `updated_at` | timestamp with time zone | no |  |
| `user_id` | bigint | no | indexed; FK → accounts_user (CASCADE) |
| `name` | varchar(60) | no |  |
| `secret_encrypted` | text | no |  |
| `confirmed` | boolean | no |  |
| `last_used_step` | bigint | no |  |

Constraints: `one_confirmed_totp_per_user`

### RecoveryCode — `security_recoverycode`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `user_id` | bigint | no | indexed; FK → accounts_user (CASCADE) |
| `code_hash` | varchar(255) | no |  |
| `created_at` | timestamp with time zone | no |  |
| `used_at` | timestamp with time zone | yes |  |

### WebAuthnCredential — `security_webauthncredential`

Passkey / FIDO2 security key / platform authenticator.

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `created_at` | timestamp with time zone | no | indexed |
| `updated_at` | timestamp with time zone | no |  |
| `user_id` | bigint | no | indexed; FK → accounts_user (CASCADE) |
| `public_id` | uuid | no | unique |
| `name` | varchar(60) | no |  |
| `credential_id` | varchar(512) | no | unique |
| `public_key` | bytea | no |  |
| `sign_count` | bigint | no |  |
| `transports` | jsonb | no |  |
| `aaguid` | varchar(40) | no |  |
| `device_type` | varchar(20) | no |  |
| `backed_up` | boolean | no |  |
| `last_used_at` | timestamp with time zone | yes |  |
| `revoked_at` | timestamp with time zone | yes |  |

### WebAuthnUserHandle — `security_webauthnuserhandle`

Opaque, random user handle (never the email or DB id) sent to authenticators.

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `user_id` | bigint | no | unique; FK → accounts_user (CASCADE) |
| `handle` | varchar(128) | no | unique |

## `audit`

### AuditLog — `audit_auditlog`

Append-only security and business audit trail.

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | uuid | no | PK |
| `timestamp` | timestamp with time zone | no | indexed |
| `actor_id` | bigint | yes | indexed; FK → accounts_user (SET_NULL) |
| `actor_email` | varchar(254) | no |  |
| `action` | varchar(60) | no | indexed |
| `resource_type` | varchar(60) | no |  |
| `resource_id` | varchar(64) | no |  |
| `result` | varchar(12) | no |  |
| `ip_address` | inet | yes |  |
| `user_agent` | varchar(400) | no |  |
| `correlation_id` | varchar(64) | no |  |
| `changes` | jsonb | no |  |

## `notifications`

### Notification — `notifications_notification`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `created_at` | timestamp with time zone | no | indexed |
| `updated_at` | timestamp with time zone | no |  |
| `user_id` | bigint | yes | indexed; FK → accounts_user (SET_NULL) |
| `to_email` | varchar(254) | no |  |
| `template` | varchar(60) | no |  |
| `subject` | varchar(200) | no |  |
| `dedupe_key` | varchar(200) | no | unique |
| `status` | varchar(10) | no | indexed; choices: pending, sent, failed |
| `attempts` | smallint | no |  |
| `last_error` | varchar(300) | no |  |
| `sent_at` | timestamp with time zone | yes |  |

## `commerce`

### StoreSettings — `commerce_storesettings`

Singleton commercial configuration (taxes, delivery, pickup). Editable by SUPER_ADMIN.

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `created_at` | timestamp with time zone | no | indexed |
| `updated_at` | timestamp with time zone | no |  |
| `singleton` | boolean | no | unique |
| `store_name` | varchar(80) | no |  |
| `support_email` | varchar(254) | no |  |
| `support_phone` | varchar(20) | no |  |
| `tax_enabled` | boolean | no |  |
| `tax_label` | varchar(20) | no |  |
| `tax_rate_percent` | numeric(5, 3) | no |  |
| `tax_applies_to_shipping` | boolean | no |  |
| `pickup_enabled` | boolean | no |  |
| `pickup_instructions` | varchar(300) | no |  |
| `shipping_enabled` | boolean | no |  |
| `shipping_flat_fee` | numeric(8, 2) | no |  |
| `free_shipping_threshold` | numeric(10, 2) | yes |  |
| `low_stock_default` | integer | no |  |
| `admin_notification_email` | varchar(254) | no |  |

## `catalog`

### Category — `catalog_category`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `created_at` | timestamp with time zone | no | indexed |
| `updated_at` | timestamp with time zone | no |  |
| `name` | varchar(80) | no | unique |
| `slug` | varchar(90) | no | unique |
| `description` | text | no |  |
| `image` | varchar(100) | no |  |
| `is_active` | boolean | no | indexed |
| `sort_order` | integer | no |  |

### Product — `catalog_product`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `created_at` | timestamp with time zone | no | indexed |
| `updated_at` | timestamp with time zone | no |  |
| `public_id` | uuid | no | unique |
| `sku` | varchar(40) | no | unique |
| `barcode` | varchar(40) | no |  |
| `name` | varchar(140) | no | indexed |
| `slug` | varchar(160) | no | unique |
| `brand` | varchar(80) | no | indexed |
| `category_id` | bigint | no | indexed; FK → catalog_category (PROTECT) |
| `description` | text | no |  |
| `unit_cost` | numeric(10, 2) | no |  |
| `price` | numeric(10, 2) | no |  |
| `taxable` | boolean | no |  |
| `status` | varchar(12) | no | indexed; choices: draft, published, blocked, archived |
| `blocked_reason` | varchar(200) | no |  |
| `published_at` | timestamp with time zone | yes |  |

Constraints: `product_price_non_negative`, `product_cost_non_negative`

### ProductImage — `catalog_productimage`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `created_at` | timestamp with time zone | no | indexed |
| `updated_at` | timestamp with time zone | no |  |
| `product_id` | bigint | no | indexed; FK → catalog_product (CASCADE) |
| `image` | varchar(100) | no |  |
| `alt_text` | varchar(160) | no |  |
| `position` | integer | no |  |
| `is_primary` | boolean | no |  |

Constraints: `one_primary_image_per_product`

### ProductDailyStat — `catalog_productdailystat`

Daily interest metrics for the 'popular' ranking (detail views).

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `product_id` | bigint | no | indexed; FK → catalog_product (CASCADE) |
| `date` | date | no |  |
| `views` | integer | no |  |

Constraints: `one_stat_per_product_day`

## `inventory`

### Inventory — `inventory_inventory`

Stock of one product. available = on_hand - reserved (never negative; enforced by DB constraints).

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `product_id` | bigint | no | unique; FK → catalog_product (CASCADE) |
| `on_hand` | integer | no |  |
| `reserved` | integer | no |  |
| `min_stock` | integer | no |  |
| `last_movement_at` | timestamp with time zone | yes |  |
| `updated_at` | timestamp with time zone | no |  |

Constraints: `inventory_on_hand_non_negative`, `inventory_reserved_non_negative`, `inventory_reserved_lte_on_hand`

### InventoryMovement — `inventory_inventorymovement`

Append-only stock ledger. Corrections are new ADJUSTMENT movements, never edits.

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `public_id` | uuid | no | unique |
| `product_id` | bigint | no | indexed; FK → catalog_product (PROTECT) |
| `type` | varchar(24) | no | indexed; choices: purchase_in, sale_out, return_in, damage_out, loss_out, adjustment, reservation, reservation_release |
| `quantity` | integer | no |  |
| `on_hand_before` | integer | no |  |
| `on_hand_after` | integer | no |  |
| `reserved_before` | integer | no |  |
| `reserved_after` | integer | no |  |
| `unit_cost` | numeric(10, 2) | yes |  |
| `reason` | varchar(255) | no |  |
| `reference` | varchar(80) | no | indexed |
| `order_id` | bigint | yes | indexed; FK → orders_order (PROTECT) |
| `created_by_id` | bigint | yes | indexed; FK → accounts_user (PROTECT) |
| `created_at` | timestamp with time zone | no | indexed |

### InventoryReservation — `inventory_inventoryreservation`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `order_id` | bigint | no | indexed; FK → orders_order (CASCADE) |
| `product_id` | bigint | no | indexed; FK → catalog_product (PROTECT) |
| `quantity` | integer | no |  |
| `status` | varchar(10) | no | indexed; choices: active, consumed, released |
| `expires_at` | timestamp with time zone | no | indexed |
| `created_at` | timestamp with time zone | no |  |
| `resolved_at` | timestamp with time zone | yes |  |

Constraints: `one_reservation_per_order_product`

## `cart`

### Cart — `cart_cart`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `created_at` | timestamp with time zone | no | indexed |
| `updated_at` | timestamp with time zone | no |  |
| `user_id` | bigint | no | unique; FK → accounts_user (CASCADE) |

### CartItem — `cart_cartitem`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `created_at` | timestamp with time zone | no | indexed |
| `updated_at` | timestamp with time zone | no |  |
| `cart_id` | bigint | no | indexed; FK → cart_cart (CASCADE) |
| `product_id` | bigint | no | indexed; FK → catalog_product (CASCADE) |
| `quantity` | integer | no |  |

Constraints: `one_line_per_product`, `cart_quantity_range`

## `orders`

### Order — `orders_order`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `created_at` | timestamp with time zone | no | indexed |
| `updated_at` | timestamp with time zone | no |  |
| `public_id` | uuid | no | unique |
| `number` | varchar(20) | no | unique |
| `customer_id` | bigint | no | indexed; FK → accounts_user (PROTECT) |
| `customer_email` | varchar(254) | no |  |
| `customer_name` | varchar(170) | no |  |
| `payment_status` | varchar(20) | no | indexed; choices: pending, processing, paid, failed, cancelled, refunded, partially_refunded |
| `fulfillment_status` | varchar(20) | no | indexed; choices: unfulfilled, processing, ready_for_pickup, shipped, delivered, cancelled |
| `delivery_method` | varchar(10) | no | choices: pickup, shipping |
| `shipping_address` | jsonb | no |  |
| `currency` | varchar(3) | no |  |
| `subtotal` | numeric(12, 2) | no |  |
| `discount_total` | numeric(12, 2) | no |  |
| `shipping_total` | numeric(12, 2) | no |  |
| `tax_total` | numeric(12, 2) | no |  |
| `tax_rate_percent` | numeric(5, 3) | no |  |
| `total` | numeric(12, 2) | no |  |
| `refunded_total` | numeric(12, 2) | no |  |
| `paid_at` | timestamp with time zone | yes | indexed |
| `cancelled_at` | timestamp with time zone | yes |  |
| `tracking_number` | varchar(80) | no |  |
| `notes` | varchar(500) | no |  |
| `requires_attention` | boolean | no |  |

Constraints: `order_total_non_negative`, `order_refund_lte_total`

### OrderItem — `orders_orderitem`

Historical snapshot: later catalog edits never change sold name/SKU/cost/price.

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `order_id` | bigint | no | indexed; FK → orders_order (CASCADE) |
| `product_id` | bigint | no | indexed; FK → catalog_product (PROTECT) |
| `product_name` | varchar(140) | no |  |
| `sku` | varchar(40) | no |  |
| `brand` | varchar(80) | no |  |
| `category_name` | varchar(80) | no |  |
| `unit_cost` | numeric(10, 2) | no |  |
| `unit_price` | numeric(10, 2) | no |  |
| `quantity` | integer | no |  |
| `taxable` | boolean | no |  |
| `line_subtotal` | numeric(12, 2) | no |  |
| `line_tax` | numeric(12, 2) | no |  |

Constraints: `order_item_quantity_positive`

### OrderStatusHistory — `orders_orderstatushistory`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `order_id` | bigint | no | indexed; FK → orders_order (CASCADE) |
| `field` | varchar(20) | no |  |
| `from_value` | varchar(20) | no |  |
| `to_value` | varchar(20) | no |  |
| `note` | varchar(255) | no |  |
| `actor_id` | bigint | yes | indexed; FK → accounts_user (SET_NULL) |
| `created_at` | timestamp with time zone | no |  |

## `payments`

### Payment — `payments_payment`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `created_at` | timestamp with time zone | no | indexed |
| `updated_at` | timestamp with time zone | no |  |
| `order_id` | bigint | no | indexed; FK → orders_order (PROTECT) |
| `provider` | varchar(10) | no |  |
| `stripe_payment_intent_id` | varchar(64) | no | unique |
| `amount` | numeric(12, 2) | no |  |
| `currency` | varchar(3) | no |  |
| `status` | varchar(20) | no | indexed; choices: requires_payment, processing, succeeded, failed, canceled |
| `fee` | numeric(10, 2) | yes |  |
| `card_brand` | varchar(20) | no |  |
| `card_last4` | varchar(4) | no |  |
| `failure_message` | varchar(255) | no |  |
| `succeeded_at` | timestamp with time zone | yes |  |
| `livemode` | boolean | no |  |

### PaymentEvent — `payments_paymentevent`

Every Stripe webhook event, stored once (idempotency by event id).

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `stripe_event_id` | varchar(80) | no | unique |
| `type` | varchar(80) | no | indexed |
| `payment_id` | bigint | yes | indexed; FK → payments_payment (SET_NULL) |
| `livemode` | boolean | no |  |
| `stripe_created` | timestamp with time zone | no |  |
| `received_at` | timestamp with time zone | no |  |
| `processed_at` | timestamp with time zone | yes |  |
| `outcome` | varchar(120) | no |  |
| `payload` | jsonb | no |  |

### Refund — `payments_refund`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `created_at` | timestamp with time zone | no | indexed |
| `updated_at` | timestamp with time zone | no |  |
| `order_id` | bigint | no | indexed; FK → orders_order (PROTECT) |
| `payment_id` | bigint | no | indexed; FK → payments_payment (PROTECT) |
| `stripe_refund_id` | varchar(64) | yes | unique |
| `amount` | numeric(12, 2) | no |  |
| `reason` | varchar(255) | no |  |
| `restock` | boolean | no |  |
| `status` | varchar(12) | no | choices: pending, succeeded, failed, canceled |
| `created_by_id` | bigint | yes | indexed; FK → accounts_user (PROTECT) |
| `succeeded_at` | timestamp with time zone | yes |  |

## `product_requests`

### ProductRequest — `product_requests_productrequest`

Out-of-stock interest. Not a purchase: no charge, no order, no inventory change.

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `created_at` | timestamp with time zone | no | indexed |
| `updated_at` | timestamp with time zone | no |  |
| `customer_id` | bigint | no | indexed; FK → accounts_user (CASCADE) |
| `product_id` | bigint | no | indexed; FK → catalog_product (CASCADE) |
| `quantity` | integer | no |  |
| `note` | varchar(300) | no |  |
| `status` | varchar(10) | no | indexed; choices: pending, available, notified, closed |
| `notified_at` | timestamp with time zone | yes |  |

Constraints: `one_active_request_per_customer_product`, `request_quantity_range`

## `expenses`

### Expense — `expenses_expense`

| Column | Type | Null | Notes |
|---|---|---|---|
| `id` | bigint | no | PK |
| `created_at` | timestamp with time zone | no | indexed |
| `updated_at` | timestamp with time zone | no |  |
| `public_id` | uuid | no | unique |
| `concept` | varchar(140) | no |  |
| `category` | varchar(20) | no | indexed; choices: merchandise, transport, packaging, advertising, infrastructure, software, commissions, other |
| `amount` | numeric(12, 2) | no |  |
| `date` | date | no | indexed |
| `reference` | varchar(80) | no |  |
| `description` | text | no |  |
| `attachment` | varchar(100) | no |  |
| `created_by_id` | bigint | no | indexed; FK → accounts_user (PROTECT) |
| `voided_at` | timestamp with time zone | yes |  |
| `void_reason` | varchar(255) | no |  |
| `corrects_id` | bigint | yes | indexed; FK → expenses_expense (PROTECT) |

Constraints: `expense_amount_positive`

