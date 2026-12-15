# Import report — doordash

Written by `gymctl import-mcp`. It records what was read, what was decided automatically and what a person
decided in `import.json` / `tools/handlers.py`. Re-running the import rewrites this file.

## Summary

- Tools: **80**
- Tables: **55**
- Seed databases: **1** (`db_1776352221470_pnqkid16m`)
- Bound handler: **80**
- Unresolved: **0**
- Tool tests on the default database: **219 passed, 0 failed, 0 skipped** (219 cases)

## Seed databases

| Id | Name | Exported | Latest record | Rows | Tables |
|---|---|---|---|---:|---:|
| `db_1776352221470_pnqkid16m` | doordash_himanshu_185_1 | 2026-04-16 15:11:34 | 2025-12-30 04:11:51 | 64,229 | 55 |

## Table layout (inferred)

`i` whole number, `n` number, `b` true/false, `ts` time stamp, `d` date, `j` JSON, `→` reference, `!` unique, `++` numbered automatically.

```
timezones [20] pk=timezone_id :: timezone_id:i, name, description, created_at:ts, updated_at:ts, deleted_at:ts
cuisines [150] pk=cuisine_id :: cuisine_id, name, description, created_at:ts, updated_at:ts, deleted_at:ts
users [500] pk=user_id :: user_id, email!, name, phone, password_hash, user_type, partner_id, static_token, deleted_at:ts, created_at:ts, updated_at:ts
password_reset_tokens [100] pk=token_id :: token_id, user_id→users, reset_token, expires_at:ts, used_at:ts, created_at:ts, updated_at:ts, deleted_at:ts
addresses [697] pk=address_id :: address_id, user_id→users, label, raw, formatted, lat:n, lng:n, is_deliverable:b, notes, created_at:ts, updated_at:ts, deleted_at:ts
tags [150] pk=tag_id :: tag_id, name, category, created_at:ts, updated_at:ts, deleted_at:ts
drivers [300] pk=driver_id :: driver_id, name, phone, vehicle_type, status, created_at:ts, updated_at:ts, deleted_at:ts
app_config [150] pk=config_id :: config_id, config_key, config_value, config_type, category, is_active:b, created_at:ts, updated_at:ts, deleted_at:ts
stores [118] pk=store_id :: store_id, name, description, address_id→addresses, lat:n, lng:n, rating_avg:n, price_level:i, delivery_time_min:i, delivery_fee_cents:i, delivery_radius_km:n, delivery_time_per_km_min:i, serviceability_note, owner_user_id→users, onboarding_status, status_note, created_at:ts, updated_at:ts, deleted_at:ts
categories [590] pk=category_id :: category_id, store_id→stores, name, sort_order:i, created_at:ts, updated_at:ts, deleted_at:ts
menu_items [3265] pk=item_id :: item_id, store_id→stores, category_id→categories, name, description, price_cents:i, currency, inventory:i, is_available:b, created_at:ts, updated_at:ts, deleted_at:ts
coupons [150] pk=coupon_id :: coupon_id, code, type, value:i, min_order_cents:i, valid_from:ts, valid_to:ts, is_active:b, usage_limit:i, used_count:i, created_at:ts, updated_at:ts, deleted_at:ts
store_documents [358] pk=document_id :: document_id, store_id→stores, document_type, document_url, created_at:ts, updated_at:ts, deleted_at:ts
faq_sections [15] pk=section_id :: section_id, section_key, title, sort_order:i, is_active:b, created_at:ts, updated_at:ts, deleted_at:ts
faq_items [66] pk=faq_id :: faq_id, faq_key, section_id→faq_sections, question, answer, sort_order:i, is_active:b, helpful_count:i, created_at:ts, updated_at:ts, deleted_at:ts
help_docs [150] pk=doc_id :: doc_id, doc_key, title, content_url, format, summary, is_active:b, created_at:ts, updated_at:ts, deleted_at:ts
feedback [200] pk=feedback_id :: feedback_id, user_id→users, category, subject, message, platform, app_version, contact_email, status, created_at:ts, updated_at:ts, deleted_at:ts
report_exports [150] pk=export_id :: export_id, report_type, format, status, filters:j, requested_by→users, download_url, size_bytes:i, requested_at:ts, generated_at:ts, error_message, created_at:ts, updated_at:ts, deleted_at:ts
personas [150] pk=persona_id :: persona_id, user_id→users, name, default_address_id→addresses, default_payment_method_id→payment_methods, deleted_at:ts, created_at:ts, updated_at:ts
payment_methods [1034] pk=payment_method_id :: payment_method_id, user_id→users, persona_id→personas, provider, payment_token, brand, last4, exp_month:i, exp_year:i, is_default:b, created_at:ts, updated_at:ts, deleted_at:ts
carts [1000] pk=cart_id :: cart_id, user_id→users, persona_id→personas, store_id→stores, status, subtotal_cents:i, currency, notes, expires_at:ts, deleted_at:ts, created_at:ts, updated_at:ts
checkouts [800] pk=checkout_id :: checkout_id, cart_id→carts, user_id→users, payment_method_id→payment_methods, coupon_id→coupons, subtotal_cents:i, delivery_fee_cents:i, tax_cents:i, discount_cents:i, total_cents:i, currency, status, idempotency_key, expires_at:ts, created_at:ts, updated_at:ts, deleted_at:ts
orders [800] pk=order_id :: order_id, checkout_id→checkouts, cart_id→carts, user_id→users, store_id→stores, status, placed_at:ts, estimated_delivery_time:ts, delivered_at:ts, total_cents:i, currency, delivery_fee_cents:i, tax_cents:i, discount_cents:i, store_confirmation_id, request_notes, delivery_instructions, idempotency_key, created_at:ts, updated_at:ts, deleted_at:ts
store_hours [150] pk=store_hour_id :: store_hour_id, store_id→stores, timezone_id:i→timezones, day_of_week:i, open_time, close_time, is_closed:b, created_at:ts, updated_at:ts, deleted_at:ts
store_images [384] pk=image_id :: image_id, store_id→stores, url, alt_text, sort_order:i, created_at:ts, updated_at:ts, deleted_at:ts
rating_aggregate [118] pk=store_id :: store_id, avg_rating:n, rating_count:i, last_updated:ts, created_at:ts, updated_at:ts, deleted_at:ts
store_tags [450] pk=store_id,tag_id :: store_id→stores, tag_id→tags, created_at:ts, updated_at:ts, deleted_at:ts
store_cuisines [329] pk=store_id,cuisine_id :: store_id→stores, cuisine_id→cuisines, created_at:ts, updated_at:ts, deleted_at:ts
webhook_subscriptions [100] pk=subscription_id :: subscription_id, name, url, secret, status, last_success_at:ts, created_at:ts, updated_at:ts, deleted_at:ts
webhook_subscription_events [265] pk=subscription_id,event_type :: subscription_id→webhook_subscriptions, event_type, created_at:ts, updated_at:ts, deleted_at:ts
support_agents [25] pk=agent_id :: agent_id, name, email!, is_active:b, created_at:ts, updated_at:ts, deleted_at:ts
order_audit_log [4022] pk=audit_id :: audit_id, order_id→orders, action, actor_id, metadata_json:j, created_at:ts, updated_at:ts, deleted_at:ts
deliveries [800] pk=delivery_id :: delivery_id, order_id→orders, provider_delivery_id, provider, driver_id→drivers, status, eta_minutes:i, pickup_eta:ts, dropoff_eta:ts, created_at:ts, updated_at:ts, deleted_at:ts
delivery_quotes [1400] pk=quote_id :: quote_id, pickup_address_id→addresses, dropoff_address_id→addresses, provider, fee_cents:i, eta_minutes:i, available:b, expires_at:ts, created_at:ts, updated_at:ts, deleted_at:ts
support_tickets [250] pk=ticket_id :: ticket_id, ticket_number, user_id→users, order_id→orders, subject, description, priority, status, assigned_to→support_agents, contact_method, created_at:ts, updated_at:ts, deleted_at:ts
currencies [44] pk=currency_id :: currency_id, code, name, symbol, minor_unit:i, created_at:ts, updated_at:ts, deleted_at:ts
cart_items [2741] pk=line_id :: line_id, cart_id→carts, item_id→menu_items, name_snapshot, quantity:i, unit_price_cents:i, line_total_cents:i, created_at:ts, updated_at:ts, deleted_at:ts
order_items [2193] pk=order_item_id :: order_item_id, order_id→orders, item_id→menu_items, name_snapshot, quantity:i, unit_price_cents:i, line_total_cents:i, created_at:ts, updated_at:ts, deleted_at:ts
notifications [200] pk=notification_id :: notification_id, type, payload:j, sent_at:ts, created_at:ts, updated_at:ts, deleted_at:ts
user_notifications [800] pk=notification_id,user_id :: notification_id→notifications, user_id→users, is_read:b, read_at:ts, created_at:ts, updated_at:ts, deleted_at:ts
item_modifiers [9795] pk=modifier_id :: modifier_id, item_id→menu_items, name, price_cents:i, max_select:i, min_select:i, is_required:b, created_at:ts, updated_at:ts, deleted_at:ts
order_item_modifiers [2444] pk=order_item_id,modifier_id :: order_item_id→order_items, modifier_id→item_modifiers, price_cents:i, quantity:i, created_at:ts, updated_at:ts, deleted_at:ts
feedback_attachments [100] pk=attachment_id :: attachment_id, feedback_id→feedback, file_path, file_name, content_type, file_size_bytes:i, created_at:ts, updated_at:ts, deleted_at:ts
menu_ingests [600] pk=ingest_id :: ingest_id, store_id→stores, status, menu_version:ts, errors:j, submitted_at:ts, completed_at:ts, submitted_by→users, created_at:ts, updated_at:ts, deleted_at:ts
item_tags [11458] pk=item_id,tag_id :: item_id→menu_items, tag_id→tags, created_at:ts, updated_at:ts, deleted_at:ts
reviews [255] pk=review_id :: review_id, order_id→orders, user_id→users, store_id→stores, rating:i, comment, would_recommend:b, helpful_count:i, created_at:ts, updated_at:ts, deleted_at:ts
support_ticket_messages [873] pk=message_id :: message_id, message_number, ticket_id→support_tickets, author_type, author_id, body, created_at:ts, updated_at:ts, deleted_at:ts
review_photos [226] pk=photo_id :: photo_id, review_id→reviews, photo_url, created_at:ts, updated_at:ts, deleted_at:ts
support_ticket_message_attachments [155] pk=attachment_id :: attachment_id, message_id→support_ticket_messages, file_path, file_name, content_type, file_size_bytes:i, created_at:ts, updated_at:ts, deleted_at:ts
webhook_events [500] pk=event_id :: event_id, subscription_id→webhook_subscriptions, payload:j, status, attempts:i, response_code:i, sent_at:ts, created_at:ts, updated_at:ts, deleted_at:ts
payment_authorizations [800] pk=payment_authorization_id :: payment_authorization_id, checkout_id→checkouts, payment_method_id→payment_methods, order_id→orders, status, amount_cents:i, currency, provider, provider_transaction_id, authorized_at:ts, captured_at:ts, idempotency_key, created_at:ts, updated_at:ts, deleted_at:ts
disputes [94] pk=dispute_id :: dispute_id, order_id→orders, user_id→users, payment_authorization_id→payment_authorizations, reason, amount_cents:i, currency, status, resolution, resolved_by→users, resolved_at:ts, notes, submitted_at:ts, created_at:ts, updated_at:ts, deleted_at:ts
refunds [128] pk=refund_id :: refund_id, order_id→orders, payment_authorization_id→payment_authorizations, dispute_id→disputes, amount_cents:i, currency, status, reason, refund_method, processed_by, provider_refund_id, refunded_at:ts, created_at:ts, updated_at:ts, deleted_at:ts
item_images [6899] pk=image_id :: image_id, item_id→menu_items, url, alt_text, sort_order:i, created_at:ts, updated_at:ts, deleted_at:ts
delivery_locations [4718] pk=location_id :: location_id, delivery_id→deliveries, lat:n, lng:n, timestamp:ts, sequence_number:i, created_at:ts, updated_at:ts, deleted_at:ts
```

Overrides from `import.json` → `schema`:

```json
{
  "tables": {
    "webhook_subscription_events": {
      "pk": [
        "subscription_id",
        "event_type"
      ]
    }
  },
  "extra_sql": "-- Which modifiers a cart line was given. The published data has order_item_modifiers but nothing for carts,\n-- so without this table a chosen modifier would be lost between the cart and the order.\nCREATE TABLE cart_item_modifiers (\n  line_id TEXT NOT NULL REFERENCES cart_items(line_id),\n  modifier_id TEXT NOT NULL REFERENCES item_modifiers(modifier_id),\n  price_cents INTEGER,\n  quantity INTEGER,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP,\n  deleted_at TIMESTAMP,\n  PRIMARY KEY (line_id, modifier_id)\n);\n-- The coupon apply_coupon put on a cart that is not being checked out yet (carts have no column for it).\nCREATE TABLE cart_coupons (\n  cart_id TEXT PRIMARY KEY REFERENCES carts(cart_id),\n  coupon_id TEXT NOT NULL REFERENCES coupons(coupon_id),\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP,\n  deleted_at TIMESTAMP\n);"
}
```

## Tools

| Tool | How | What it does |
|---|---|---|
| `apply_coupon` | handler | handler apply_coupon |
| `broadcast_notification` | handler | handler broadcast_notification |
| `cancel_order` | handler | handler cancel_order |
| `charge_payment` | handler | handler charge_payment |
| `check_store_serviceability` | handler | handler check_store_serviceability |
| `create_address` | handler | handler create_address |
| `create_cart` | handler | handler create_cart |
| `create_checkout` | handler | handler create_checkout |
| `create_persona` | handler | handler create_persona |
| `create_store` | handler | handler create_store |
| `create_support_ticket` | handler | handler create_support_ticket |
| `create_webhook_subscription` | handler | handler create_webhook_subscription |
| `delete_address` | handler | handler delete_address |
| `delete_cart` | handler | handler delete_cart |
| `delete_persona` | handler | handler delete_persona |
| `delete_store` | handler | handler delete_store |
| `delete_webhook_subscription` | handler | handler delete_webhook_subscription |
| `export_reports` | handler | handler export_reports |
| `get_address` | handler | handler get_address |
| `get_admin_metrics` | handler | handler get_admin_metrics |
| `get_cart` | handler | handler get_cart |
| `get_checkout` | handler | handler get_checkout |
| `get_config` | handler | handler get_config |
| `get_documentation` | handler | handler get_documentation |
| `get_export_report_status` | handler | handler get_export_report_status |
| `get_faq` | handler | handler get_faq |
| `get_lat_and_lng` | handler | handler get_lat_and_lng |
| `get_menu_item` | handler | handler get_menu_item |
| `get_notifications` | handler | handler get_notifications |
| `get_order` | handler | handler get_order |
| `get_order_audit` | handler | handler get_order_audit |
| `get_order_details` | handler | handler get_order_details |
| `get_payment_method` | handler | handler get_payment_method |
| `get_personas` | handler | handler get_personas |
| `get_store` | handler | handler get_store |
| `get_store_hours` | handler | handler get_store_hours |
| `get_store_images` | handler | handler get_store_images |
| `get_store_menu` | handler | handler get_store_menu |
| `get_store_ratings` | handler | handler get_store_ratings |
| `get_store_reviews` | handler | handler get_store_reviews |
| `get_support_ticket` | handler | handler get_support_ticket |
| `get_user_reviews` | handler | handler get_user_reviews |
| `get_webhook_subscription` | handler | handler get_webhook_subscription |
| `list_addresses` | handler | handler list_addresses |
| `list_carts` | handler | handler list_carts |
| `list_disputes` | handler | handler list_disputes |
| `list_orders` | handler | handler list_orders |
| `list_store_onboarding` | handler | handler list_store_onboarding |
| `list_webhook_events` | handler | handler list_webhook_events |
| `mark_notification_read` | handler | handler mark_notification_read |
| `place_order` | handler | handler place_order |
| `process_refund` | handler | handler process_refund |
| `receive_menu_webhook` | handler | handler receive_menu_webhook |
| `receive_order_webhook` | handler | handler receive_order_webhook |
| `reconcile_payments` | handler | handler reconcile_payments |
| `refund_payment` | handler | handler refund_payment |
| `reorder` | handler | handler reorder |
| `replay_webhook_event` | handler | handler replay_webhook_event |
| `resolve_dispute` | handler | handler resolve_dispute |
| `search_addresses` | handler | handler search_addresses |
| `search_menu_items` | handler | handler search_menu_items |
| `search_orders` | handler | handler search_orders |
| `search_stores` | handler | handler search_stores |
| `search_users` | handler | handler search_users |
| `send_notification` | handler | handler send_notification |
| `submit_feedback` | handler | handler submit_feedback |
| `submit_review` | handler | handler submit_review |
| `tokenize_payment_method` | handler | handler tokenize_payment_method |
| `update_cart` | handler | handler update_cart |
| `update_cart_items` | handler | handler update_cart_items |
| `update_menu_item` | handler | handler update_menu_item |
| `update_persona` | handler | handler update_persona |
| `update_store` | handler | handler update_store |
| `update_store_hours` | handler | handler update_store_hours |
| `update_store_onboarding` | handler | handler update_store_onboarding |
| `update_support_ticket` | handler | handler update_support_ticket |
| `update_webhook_subscription` | handler | handler update_webhook_subscription |
| `upload_store_menu` | handler | handler upload_store_menu |
| `validate_address` | handler | handler validate_address |
| `validate_coupon` | handler | handler validate_coupon |
