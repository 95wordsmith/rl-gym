-- E-commerce & Order Management gym schema.
-- Timestamps are ISO-8601 UTC strings (e.g. 2026-02-10T09:00:00Z).
-- All money columns are integer minor units (US cents); there are no floating point amounts anywhere.

CREATE TABLE staff (
  id         TEXT PRIMARY KEY,
  name       TEXT NOT NULL,
  email      TEXT NOT NULL UNIQUE,
  role       TEXT NOT NULL CHECK (role IN ('viewer', 'support_agent', 'support_lead', 'catalog_manager', 'admin')),
  title      TEXT NOT NULL,
  team       TEXT NOT NULL,
  is_active  INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
  created_at TEXT NOT NULL
);

CREATE TABLE categories (
  id          TEXT PRIMARY KEY,
  name        TEXT NOT NULL UNIQUE,
  parent_id   TEXT REFERENCES categories(id),
  description TEXT NOT NULL
);
CREATE INDEX idx_categories_parent ON categories(parent_id);

CREATE TABLE products (
  id          TEXT PRIMARY KEY,
  sku         TEXT NOT NULL UNIQUE,
  name        TEXT NOT NULL,
  variant     TEXT NOT NULL,
  description TEXT NOT NULL,
  category_id TEXT NOT NULL REFERENCES categories(id),
  price_cents INTEGER NOT NULL CHECK (price_cents > 0),
  status      TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('draft', 'active', 'discontinued')),
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL
);
CREATE INDEX idx_products_name ON products(name);
CREATE INDEX idx_products_category ON products(category_id);
CREATE INDEX idx_products_status ON products(status);

-- One row per product. available = quantity_on_hand - quantity_reserved.
CREATE TABLE inventory (
  product_id        TEXT PRIMARY KEY REFERENCES products(id),
  quantity_on_hand  INTEGER NOT NULL CHECK (quantity_on_hand >= 0),
  quantity_reserved INTEGER NOT NULL DEFAULT 0 CHECK (quantity_reserved >= 0),
  reorder_level     INTEGER NOT NULL DEFAULT 0 CHECK (reorder_level >= 0),
  bin_location      TEXT NOT NULL,
  updated_at        TEXT NOT NULL,
  CHECK (quantity_reserved <= quantity_on_hand)
);

CREATE TABLE customers (
  id         TEXT PRIMARY KEY,
  name       TEXT NOT NULL,
  email      TEXT NOT NULL UNIQUE,
  phone      TEXT,
  segment    TEXT NOT NULL DEFAULT 'retail' CHECK (segment IN ('retail', 'wholesale')),
  created_at TEXT NOT NULL
);
CREATE INDEX idx_customers_name ON customers(name);

CREATE TABLE addresses (
  id             TEXT PRIMARY KEY,
  customer_id    TEXT NOT NULL REFERENCES customers(id),
  label          TEXT NOT NULL,
  recipient_name TEXT NOT NULL,
  line1          TEXT NOT NULL,
  line2          TEXT,
  city           TEXT NOT NULL,
  state          TEXT NOT NULL,
  postal_code    TEXT NOT NULL,
  country        TEXT NOT NULL DEFAULT 'US',
  is_default     INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
  created_at     TEXT NOT NULL,
  updated_at     TEXT NOT NULL
);
CREATE INDEX idx_addresses_customer ON addresses(customer_id);

-- The ship_* columns are a snapshot taken when the order was placed (or when the shipping address was
-- last changed); editing the customer's address book never rewrites them.
CREATE TABLE orders (
  id                  TEXT PRIMARY KEY,
  customer_id         TEXT NOT NULL REFERENCES customers(id),
  status              TEXT NOT NULL CHECK (status IN ('pending', 'paid', 'fulfilled', 'shipped', 'delivered', 'cancelled', 'returned')),
  channel             TEXT NOT NULL DEFAULT 'web' CHECK (channel IN ('web', 'mobile', 'phone')),
  currency            TEXT NOT NULL DEFAULT 'USD' CHECK (currency = 'USD'),
  subtotal_cents      INTEGER NOT NULL CHECK (subtotal_cents >= 0),
  shipping_cents      INTEGER NOT NULL CHECK (shipping_cents >= 0),
  total_cents         INTEGER NOT NULL,
  shipping_method     TEXT NOT NULL CHECK (shipping_method IN ('standard', 'express', 'overnight')),
  shipping_address_id TEXT REFERENCES addresses(id),
  ship_name           TEXT NOT NULL,
  ship_line1          TEXT NOT NULL,
  ship_line2          TEXT,
  ship_city           TEXT NOT NULL,
  ship_state          TEXT NOT NULL,
  ship_postal_code    TEXT NOT NULL,
  ship_country        TEXT NOT NULL DEFAULT 'US',
  created_at          TEXT NOT NULL,
  updated_at          TEXT NOT NULL,
  paid_at             TEXT,
  fulfilled_at        TEXT,
  shipped_at          TEXT,
  delivered_at        TEXT,
  cancelled_at        TEXT,
  returned_at         TEXT,
  cancel_reason       TEXT CHECK (cancel_reason IS NULL OR cancel_reason IN ('customer_request', 'payment_failed', 'out_of_stock', 'duplicate_order', 'fraud_suspected', 'other')),
  CHECK (total_cents = subtotal_cents + shipping_cents)
);
CREATE INDEX idx_orders_customer ON orders(customer_id);
CREATE INDEX idx_orders_status ON orders(status);
CREATE INDEX idx_orders_created ON orders(created_at);

CREATE TABLE order_items (
  id               TEXT PRIMARY KEY,
  order_id         TEXT NOT NULL REFERENCES orders(id),
  product_id       TEXT NOT NULL REFERENCES products(id),
  quantity         INTEGER NOT NULL CHECK (quantity > 0),
  unit_price_cents INTEGER NOT NULL CHECK (unit_price_cents > 0),
  line_total_cents INTEGER NOT NULL,
  UNIQUE (order_id, product_id),
  CHECK (line_total_cents = quantity * unit_price_cents)
);
CREATE INDEX idx_order_items_order ON order_items(order_id);
CREATE INDEX idx_order_items_product ON order_items(product_id);

-- refunded_cents is the sum of this payment's refunds in status 'processed'.
CREATE TABLE payments (
  id             TEXT PRIMARY KEY,
  order_id       TEXT NOT NULL REFERENCES orders(id),
  method         TEXT NOT NULL CHECK (method IN ('card', 'paypal', 'bank_transfer', 'gift_card')),
  status         TEXT NOT NULL CHECK (status IN ('authorized', 'captured', 'voided', 'failed')),
  amount_cents   INTEGER NOT NULL CHECK (amount_cents > 0),
  refunded_cents INTEGER NOT NULL DEFAULT 0 CHECK (refunded_cents >= 0),
  reference      TEXT NOT NULL UNIQUE,
  card_last4     TEXT,
  failure_reason TEXT,
  created_at     TEXT NOT NULL,
  captured_at    TEXT,
  voided_at      TEXT,
  CHECK (refunded_cents <= amount_cents)
);
CREATE INDEX idx_payments_order ON payments(order_id);
CREATE INDEX idx_payments_status ON payments(status);

CREATE TABLE refunds (
  id            TEXT PRIMARY KEY,
  payment_id    TEXT NOT NULL REFERENCES payments(id),
  order_id      TEXT NOT NULL REFERENCES orders(id),
  order_item_id TEXT REFERENCES order_items(id),
  amount_cents  INTEGER NOT NULL CHECK (amount_cents > 0),
  reason        TEXT NOT NULL CHECK (reason IN ('damaged_item', 'wrong_item', 'not_received', 'returned_item', 'order_cancelled', 'price_adjustment', 'duplicate_charge', 'goodwill')),
  status        TEXT NOT NULL CHECK (status IN ('processed', 'pending_approval', 'rejected')),
  note          TEXT,
  requested_by  TEXT NOT NULL REFERENCES staff(id),
  reviewed_by   TEXT REFERENCES staff(id),
  created_at    TEXT NOT NULL,
  processed_at  TEXT,
  reviewed_at   TEXT
);
CREATE INDEX idx_refunds_payment ON refunds(payment_id);
CREATE INDEX idx_refunds_order ON refunds(order_id);
CREATE INDEX idx_refunds_status ON refunds(status);

CREATE TABLE shipments (
  id              TEXT PRIMARY KEY,
  order_id        TEXT NOT NULL REFERENCES orders(id),
  carrier         TEXT NOT NULL CHECK (carrier IN ('UPS', 'FedEx', 'USPS', 'DHL')),
  service         TEXT NOT NULL CHECK (service IN ('standard', 'express', 'overnight')),
  tracking_number TEXT NOT NULL UNIQUE,
  status          TEXT NOT NULL CHECK (status IN ('label_created', 'in_transit', 'delivered', 'exception', 'returned', 'cancelled')),
  created_at      TEXT NOT NULL,
  updated_at      TEXT NOT NULL,
  shipped_at      TEXT,
  delivered_at    TEXT
);
CREATE INDEX idx_shipments_order ON shipments(order_id);
CREATE INDEX idx_shipments_status ON shipments(status);

CREATE TABLE order_notes (
  id         TEXT PRIMARY KEY,
  order_id   TEXT NOT NULL REFERENCES orders(id),
  author_id  TEXT NOT NULL REFERENCES staff(id),
  body       TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX idx_order_notes_order ON order_notes(order_id);

-- Audit trail of back-office (staff) actions. Customer self-service actions are not recorded here.
CREATE TABLE audit_log (
  id          INTEGER PRIMARY KEY,
  actor_id    TEXT NOT NULL REFERENCES staff(id),
  action      TEXT NOT NULL,
  entity_type TEXT NOT NULL CHECK (entity_type IN ('order', 'payment', 'refund', 'shipment', 'product', 'inventory', 'address')),
  entity_id   TEXT NOT NULL,
  order_id    TEXT REFERENCES orders(id),
  old_value   TEXT,
  new_value   TEXT,
  note        TEXT,
  created_at  TEXT NOT NULL
);
CREATE INDEX idx_audit_entity ON audit_log(entity_type, entity_id);
CREATE INDEX idx_audit_order ON audit_log(order_id);
