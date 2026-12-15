# Import report — paypal

Written by `gymctl import-mcp`. It records what was read, what was decided automatically and what a person
decided in `import.json` / `tools/handlers.py`. Re-running the import rewrites this file.

## Summary

- Tools: **115**
- Tables: **42**
- Seed databases: **1** (`db_1773823625139_8fp7lqivz`)
- Bound handler: **115**
- Unresolved: **0**
- Tool tests on the default database: **374 passed, 0 failed, 0 skipped** (374 cases)

## Corrected parameter rules

From `import.json` → `input_corrections`. Everything else about the tools' parameters is as published.

| Tool | Parameter | Published rule | Rule in this gym | Why |
|---|---|---|---|---|
| `get_web_profile` | `profile_id` | pattern: `"^[A-Z0-9]{2}-[A-Z0-9]{17}$"` | pattern: `"^XP-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}$"` | The published pattern fits 20 characters while the published length is exactly 22, so no id could ever be accepted. The pattern of update_web_profile, patch_web_profile and delete_web_profile is used. |
| `get_invoice_template` | `template_id` | maxLength: `22` | maxLength: `30` | One template in the data has an id of 23 characters, one more than the published limit. The limit update_invoice_template publishes (30) is used. |
| `delete_invoice_template` | `template_id` | maxLength: `22` | maxLength: `30` | One template in the data has an id of 23 characters, one more than the published limit. The limit update_invoice_template publishes (30) is used. |
| `list_shipping_trackers` | `transaction_id` | pattern: `"^[a-zA-Z0-9]*$"` | pattern: `"^[a-zA-Z0-9-]*$"` | The transaction ids in the data contain hyphens (TXN-001), which the published pattern rejects, so no stored tracker could be reached. Hyphens are allowed, as they are in the id of get_shipping_tracker. |
| `update_shipping_tracker` | `transaction_id` | pattern: `"^[a-zA-Z0-9]*$"` | pattern: `"^[a-zA-Z0-9-]*$"` | The transaction ids in the data contain hyphens (TXN-001), which the published pattern rejects, so no stored tracker could be reached. Hyphens are allowed, as they are in the id of get_shipping_tracker. |

## Seed databases

| Id | Name | Exported | Latest record | Rows | Tables |
|---|---|---|---|---:|---:|
| `db_1773823625139_8fp7lqivz` | paypal_v4_db | 2026-03-18 08:47:17 | 2026-03-18 16:46:52 | 518 | 42 |

## Table layout (inferred)

`i` whole number, `n` number, `b` true/false, `ts` time stamp, `d` date, `j` JSON, `→` reference, `!` unique, `++` numbered automatically.

```
oauth_applications [10] pk=id :: id, client_id, client_secret, application_name, environment, status, created_at:ts, updated_at:ts
oauth_access_tokens [16] pk=id :: id, application_id→oauth_applications, user_id→users, access_token, token_type, scope, expires_in:i, expires_at:ts, app_id, nonce, status, created_at:ts, tenant_id
users [10] pk=id :: id, payer_id, merchant_id, email, email_verified:b, username, name, given_name, family_name, middle_name, picture, gender, birthdate:d, zoneinfo, locale, phone_number, phone_number_verified:b, address, account_type, verified_account:i, age_range, account_status, account_creation_date:ts, updated_at:ts, last_login_at:ts
vault_setup_tokens [9] pk=id :: id, tenant_id, payment_source_type, payment_source_data:j, customer_id, merchant_customer_id, status, approval_url, approved_at:ts, verification_method, converted_to_payment_token:i, payment_token_id, expires_at:ts, created_at:ts, updated_at:ts
vault_payment_tokens [10] pk=id :: id, tenant_id, setup_token_id, payment_source_type, payment_source_data:j, customer_id, merchant_customer_id, is_primary:b, is_active:b, usage_count:i, last_used_at:ts, created_at:ts
products [15] pk=id :: id, name, description, type, category, image_url, home_url, create_time:ts, update_time:ts
web_profiles [18] pk=id :: id, name, temporary:b, flow_config:j, input_fields:j, presentation:j, created_at:ts
orders [10] pk=id :: id, status, intent, create_time:ts, update_time:ts, return_url, cancel_url, brand_name, locale, landing_page, shipping_preference, user_action, prefer, paypal_request_id, paypal_partner_attribution_id, paypal_client_metadata_id, paypal_auth_assertion
purchase_units [10] pk=id :: id, order_id→orders, reference_id, description, custom_id, invoice_id, soft_descriptor, currency_code, value, amount_breakdown:j, shipping_name:j, shipping_address:j, payee:j, supplementary_data:j, payment_instruction:j
payers [10] pk=id :: id, order_id→orders, email_address, payer_id, name_prefix, given_name, middle_name, surname, name_suffix, full_name, phone_type, phone_country_code, phone_national_number, phone_extension, address:j
order_status_history [10] pk=id :: id, order_id→orders, status, status_time:ts, created_at:ts
payment_authorizations [8] pk=id :: id, status, amount_currency_code, amount_value, invoice_id, custom_id, create_time:ts, update_time:ts
authorization_captures [3] pk=id :: id, authorization_id→payment_authorizations, status, amount_currency_code, amount_value, final_capture:b, create_time:ts, update_time:ts
payout_batches [3] pk=id :: id, sender_batch_id, payout_batch_id, tenant_id, recipient_type, email_subject, email_message, note, batch_status, total_amount:n, total_fee:n, currency, total_items:i, processed_items:i, errors_count:i, time_created:ts, time_completed:ts
payout_items [9] pk=id :: id, payout_batch_id→payout_batches, payout_item_id, tenant_id, sender_item_id, recipient_type, receiver, amount:n, currency, fee_amount:n, fee_currency, transaction_status, note, time_processed:ts
referenced_payout_batches [3] pk=id :: id, batch_id, sender_batch_id, tenant_id, batch_status, total_items:i, processed_items:i, success_items:i, failed_items:i, total_amount:n, currency, total_fee:n, time_created:ts, time_completed:ts, batch_metadata:j
referenced_payout_items [9] pk=id :: id, item_id, payout_batch_id, tenant_id, processing_state_status, processing_state_reason, reference_id, reference_type, payout_transaction_id, disbursement_transaction_id, external_merchant_id, external_reference_id, payout_destination, invoice_id, custom, payee_email, payout_amount_value, payout_amount_currency, links:j, time_created:ts, time_updated:ts, item_metadata:j
billing_plans [8] pk=id :: id, product_id, name, description, status, billing_cycles:j, payment_preferences:j, taxes:j, quantity_supported:b, create_time:ts, update_time:ts
subscriptions [10] pk=id :: id, plan_id→billing_plans, status, status_update_time:ts, plan_overridden:i, quantity, custom_id, shipping_amount_value:n, shipping_amount_currency, subscriber_id, start_time:ts, create_time:ts, application_context:j
subscription_billing_info [10] pk=subscription_id :: subscription_id, outstanding_balance_value:n, outstanding_balance_currency, failed_payments_count:i
subscription_transactions [2] pk=id :: id, subscription_id→subscriptions, status, gross_amount_value:n, gross_amount_currency, fee_amount_value, fee_amount_currency, net_amount_value, net_amount_currency, payer_name, payer_email, time:ts
invoices [5] pk=id :: id, status, detail:j, invoicer:j, primary_recipients:j, additional_recipients:j, configuration:j, amount:j, due_amount:j, links:j, due_date, create_time:d, update_time:d, merchant_id
invoice_items [6] pk=id :: id, invoice_id→invoices, name, description, quantity, unit_amount_value, unit_amount_currency, tax:j, tax_name, tax_percent, position:i, item_date:d, discount:j
invoice_payments [8] pk=id :: id, invoice_id, payment_type, payment_method, payment_date:d, amount_value, amount_currency, transaction_id, note, shipping_info, created_at:ts, created_by, merchant_id, is_partial:b, remaining_balance
invoice_templates [8] pk=id :: id, name, default_template:b, standard_template:i, unit_of_measure, template_info:j, settings:j
reporting_transactions [50] pk=id :: id, transaction_id, merchant_id, paypal_account_id, transaction_event_code, transaction_type, transaction_status, transaction_subject, transaction_note, invoice_id, custom_field, protection_eligibility, credit_term, payment_method_type, instrument_type, instrument_sub_type, bank_reference_id, transaction_initiation_date:ts, transaction_updated_date:ts, transaction_amount:n, transaction_currency, fee_amount:n, fee_currency, insurance_amount:i, shipping_amount:n, shipping_discount_amount:i, ending_balance:n, available_balance:n, balance_affecting:i, deleted:b, payer_info:j, shipping_info, cart_info, store_info, auction_info, incentive_info, created_at:ts, updated_at:ts
reporting_balances [10] pk=id :: id:i, merchant_id, account_id, currency, is_primary:b, total_balance:n, available_balance:n, withheld_balance:n, pending_balance:n, reserve_balance:n, instant_balance:n, as_of_time:ts, last_refresh_time:ts, created_at:ts, updated_at:ts, deleted:b
reporting_crypto_balances [6] pk=id :: id:i, merchant_id, account_id, asset_symbol, quantity, as_of_time:ts, last_refresh_time:ts, created_at:ts, updated_at:ts, deleted:b
shipping_trackers [3] pk=transaction_id :: merchant_id, transaction_id, tracking_number, tracking_number_type, status, carrier, shipment_date:d, quantity:i, notify_buyer:b, shipment_direction, shipment_uploader, account_id, tracking_url, deleted:b, created_at:ts, updated_at:ts
tracking_events [3] pk=- :: merchant_id, transaction_id→shipping_trackers, event_type, old_value, new_value, event_description, triggered_by, event_time:ts
disputes [20] pk=dispute_id :: dispute_id, id, disputed_transaction_id, create_time:ts, update_time:ts, reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel, dispute_amount_value:i, dispute_amount_currency, buyer_transaction_id, seller_transaction_id, buyer_email, buyer_name, seller_email, seller_name, buyer_message, seller_response, seller_response_due_date:ts, buyer_response_due_date:ts, resolved_time:ts, merchant_id, external_id, notes
dispute_messages [36] pk=id :: id, dispute_id→disputes, posted_by, time_posted:ts, content
dispute_evidence [28] pk=id :: id, dispute_id→disputes, evidence_type, evidence_info:j, time_posted:ts
webhook_event_types [64] pk=id :: id:i++, name, description, status, category, resource_versions:j, created_at:ts, updated_at:ts
webhooks [2] pk=id :: id, url, merchant_id, status, created_at:ts, updated_at:ts
webhook_event_subscriptions [6] pk=webhook_id,event_type_id :: webhook_id→webhooks, event_type_id:i→webhook_event_types
webhook_events [8] pk=id :: id, event_version, create_time:ts, resource_type, event_type, summary, resource:j, merchant_id, created_at:ts
webhook_signatures [3] pk=transmission_id :: auth_algo, cert_url, transmission_id, transmission_sig, transmission_time:ts, webhook_id, webhook_event:j, verification_status, verified_at:ts, merchant_id, created_at:ts
webhook_lookups [7] pk=id :: id, tenant_id, url, app_id, status, create_time:ts, update_time:ts
webhook_lookup_event_types [35] pk=id :: id, webhook_id→webhook_lookups, event_name, description, status, resource_versions:j
partner_referrals [5] pk=id :: id, partner_id, tracking_id, email, preferred_language_code, legal_country_code, business_entity:j, individual_owners:j, operations:j, products:j, capabilities:j, legal_consents:j, partner_config:j, status, action_url, action_url_expiry:ts, return_url, created_at:ts, updated_at:ts
referral_events [12] pk=id :: id, referral_id→partner_referrals, event_type, event_data:j, event_timestamp:ts, actor_type, actor_id
```

Overrides from `import.json` → `schema`:

```json
{
  "tables": {
    "disputes": {
      "pk": "dispute_id"
    },
    "tracking_events": {
      "pk": []
    },
    "webhook_event_subscriptions": {
      "pk": [
        "webhook_id",
        "event_type_id"
      ]
    },
    "vault_payment_tokens": {
      "columns": {
        "usage_count": {
          "type": "INTEGER"
        }
      }
    }
  },
  "fks": {
    "dispute_messages.dispute_id": "disputes.dispute_id",
    "dispute_evidence.dispute_id": "disputes.dispute_id"
  },
  "no_fk": [
    "webhook_signatures.webhook_id"
  ],
  "extra_sql": "-- The line items of an order's purchase units. The published data has purchase units but no table for their items.\nCREATE TABLE order_items (\n  id TEXT PRIMARY KEY,\n  purchase_unit_id TEXT NOT NULL REFERENCES purchase_units(id),\n  position INTEGER NOT NULL,\n  name TEXT NOT NULL,\n  description TEXT,\n  sku TEXT,\n  category TEXT,\n  quantity TEXT NOT NULL,\n  unit_amount_value TEXT NOT NULL,\n  unit_amount_currency TEXT NOT NULL\n);\n-- How an order is paid. A card is kept in masked form only: last digits, brand, expiry, name and billing address.\nCREATE TABLE order_payment_sources (\n  order_id TEXT PRIMARY KEY REFERENCES orders(id),\n  source_type TEXT NOT NULL,\n  source_data JSON,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n-- Which authorizations and captures belong to which order. The published payment tables carry no order column.\nCREATE TABLE order_payments (\n  payment_id TEXT PRIMARY KEY,\n  payment_type TEXT NOT NULL,\n  order_id TEXT NOT NULL REFERENCES orders(id),\n  purchase_unit_id TEXT REFERENCES purchase_units(id),\n  created_at TIMESTAMP\n);\n-- Refunds of captured payments. The published data has authorizations and captures but nowhere to keep a refund.\nCREATE TABLE capture_refunds (\n  id TEXT PRIMARY KEY,\n  capture_id TEXT NOT NULL REFERENCES authorization_captures(id),\n  status TEXT NOT NULL,\n  amount_currency_code TEXT NOT NULL,\n  amount_value TEXT NOT NULL,\n  invoice_id TEXT,\n  note_to_payer TEXT,\n  create_time TIMESTAMP,\n  update_time TIMESTAMP\n);\n-- Who a subscription is for. The published subscriptions table only has a subscriber_id with nothing behind it.\nCREATE TABLE subscribers (\n  subscription_id TEXT PRIMARY KEY REFERENCES subscriptions(id),\n  given_name TEXT,\n  surname TEXT,\n  email_address TEXT,\n  shipping_address JSON,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n-- What happened to a subscription and why: the reasons given when it was suspended, cancelled, revised or charged.\nCREATE TABLE subscription_events (\n  id TEXT PRIMARY KEY,\n  subscription_id TEXT NOT NULL REFERENCES subscriptions(id),\n  event_type TEXT NOT NULL,\n  status TEXT,\n  note TEXT,\n  details JSON,\n  created_at TIMESTAMP\n);\n-- E-mails about invoices that a real account would have sent (invoice, reminder, cancellation). Nothing leaves a gym.\nCREATE TABLE invoice_notifications (\n  id TEXT PRIMARY KEY,\n  invoice_id TEXT NOT NULL REFERENCES invoices(id),\n  kind TEXT NOT NULL,\n  subject TEXT,\n  note TEXT,\n  send_to_invoicer BOOLEAN,\n  send_to_recipient BOOLEAN,\n  additional_recipients JSON,\n  created_at TIMESTAMP\n);\n-- Settlement offers made in a dispute and what became of them.\nCREATE TABLE dispute_offers (\n  id TEXT PRIMARY KEY,\n  dispute_id TEXT NOT NULL REFERENCES disputes(dispute_id),\n  offer_type TEXT NOT NULL,\n  offer_amount_value TEXT,\n  offer_amount_currency TEXT,\n  note TEXT,\n  return_shipping_address JSON,\n  invoice_id TEXT,\n  status TEXT NOT NULL,\n  response_note TEXT,\n  responded_at TIMESTAMP,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n-- How a dispute ended: who decided, for whom, and how much was refunded.\nCREATE TABLE dispute_outcomes (\n  dispute_id TEXT PRIMARY KEY REFERENCES disputes(dispute_id),\n  outcome_code TEXT NOT NULL,\n  amount_refunded_value TEXT,\n  amount_refunded_currency TEXT,\n  decided_by TEXT,\n  accept_claim_type TEXT,\n  accept_claim_reason TEXT,\n  note TEXT,\n  invoice_id TEXT,\n  return_shipping_address JSON,\n  return_shipment_info JSON,\n  created_at TIMESTAMP\n);\n-- The contact details a merchant leaves on a dispute.\nCREATE TABLE dispute_communication_details (\n  dispute_id TEXT PRIMARY KEY REFERENCES disputes(dispute_id),\n  email TEXT,\n  note TEXT,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n-- Webhook notifications that were asked for (resent or simulated). They are recorded, never sent.\nCREATE TABLE webhook_deliveries (\n  id TEXT PRIMARY KEY,\n  event_id TEXT NOT NULL REFERENCES webhook_events(id),\n  webhook_id TEXT,\n  url TEXT,\n  kind TEXT NOT NULL,\n  status TEXT NOT NULL,\n  created_at TIMESTAMP\n);"
}
```

## Notes

- table tracking_events: no primary key could be identified

## Tools

| Tool | How | What it does |
|---|---|---|
| `accept_dispute_claim` | handler | handler accept_dispute_claim |
| `accept_dispute_offer` | handler | handler accept_dispute_offer |
| `acknowledge_dispute_return_item` | handler | handler acknowledge_dispute_return_item |
| `activate_billing_plan` | handler | handler activate_billing_plan |
| `activate_subscription` | handler | handler activate_subscription |
| `add_shipping_tracker` | handler | handler add_shipping_tracker |
| `add_shipping_trackers_batch` | handler | handler add_shipping_trackers_batch |
| `adjudicate_dispute` | handler | handler adjudicate_dispute |
| `appeal_dispute` | handler | handler appeal_dispute |
| `authorize_order` | handler | handler authorize_order |
| `cancel_invoice` | handler | handler cancel_invoice |
| `cancel_payout_item` | handler | handler cancel_payout_item |
| `cancel_subscription` | handler | handler cancel_subscription |
| `capture_authorization` | handler | handler capture_authorization |
| `capture_order` | handler | handler capture_order |
| `capture_subscription` | handler | handler capture_subscription |
| `confirm_payment_source` | handler | handler confirm_payment_source |
| `create_billing_plan` | handler | handler create_billing_plan |
| `create_invoice` | handler | handler create_invoice |
| `create_invoice_template` | handler | handler create_invoice_template |
| `create_order` | handler | handler create_order |
| `create_partner_referral` | handler | handler create_partner_referral |
| `create_payout` | handler | handler create_payout |
| `create_referenced_batch_payout` | handler | handler create_referenced_batch_payout |
| `create_referenced_payout_item` | handler | handler create_referenced_payout_item |
| `create_subscription` | handler | handler create_subscription |
| `create_vault_payment_token` | handler | handler create_vault_payment_token |
| `create_web_profile` | handler | handler create_web_profile |
| `create_webhook` | handler | handler create_webhook |
| `create_webhook_lookup` | handler | handler create_webhook_lookup |
| `deactivate_billing_plan` | handler | handler deactivate_billing_plan |
| `delete_invoice` | handler | handler delete_invoice |
| `delete_invoice_payment` | handler | handler delete_invoice_payment |
| `delete_invoice_refund` | handler | handler delete_invoice_refund |
| `delete_invoice_template` | handler | handler delete_invoice_template |
| `delete_vault_payment_token` | handler | handler delete_vault_payment_token |
| `delete_web_profile` | handler | handler delete_web_profile |
| `delete_webhook` | handler | handler delete_webhook |
| `delete_webhook_lookup` | handler | handler delete_webhook_lookup |
| `deny_dispute_offer` | handler | handler deny_dispute_offer |
| `escalate_dispute` | handler | handler escalate_dispute |
| `generate_invoice_number` | handler | handler generate_invoice_number |
| `generate_invoice_qr_code` | handler | handler generate_invoice_qr_code |
| `get_authorization` | handler | handler get_authorization |
| `get_billing_plan_by_id` | handler | handler get_billing_plan_by_id |
| `get_capture_details` | handler | handler get_capture_details |
| `get_customer_dispute` | handler | handler get_customer_dispute |
| `get_invoice_details` | handler | handler get_invoice_details |
| `get_invoice_template` | handler | handler get_invoice_template |
| `get_order` | handler | handler get_order |
| `get_partner_referral` | handler | handler get_partner_referral |
| `get_payout_batch` | handler | handler get_payout_batch |
| `get_payout_item` | handler | handler get_payout_item |
| `get_referenced_payout_batch` | handler | handler get_referenced_payout_batch |
| `get_referenced_payout_item` | handler | handler get_referenced_payout_item |
| `get_refund_details` | handler | handler get_refund_details |
| `get_shipping_tracker` | handler | handler get_shipping_tracker |
| `get_subscription` | handler | handler get_subscription |
| `get_vault_payment_token` | handler | handler get_vault_payment_token |
| `get_vault_setup_token` | handler | handler get_vault_setup_token |
| `get_web_profile` | handler | handler get_web_profile |
| `get_webhook_lookup` | handler | handler get_webhook_lookup |
| `list_balances` | handler | handler list_balances |
| `list_billing_plans` | handler | handler list_billing_plans |
| `list_customer_disputes` | handler | handler list_customer_disputes |
| `list_invoice_templates` | handler | handler list_invoice_templates |
| `list_invoices` | handler | handler list_invoices |
| `list_shipping_trackers` | handler | handler list_shipping_trackers |
| `list_subscription_transactions` | handler | handler list_subscription_transactions |
| `list_transactions` | handler | handler list_transactions |
| `list_vault_payment_tokens` | handler | handler list_vault_payment_tokens |
| `list_web_profiles` | handler | handler list_web_profiles |
| `list_webhook_event_subscriptions` | handler | handler list_webhook_event_subscriptions |
| `list_webhook_event_types` | handler | handler list_webhook_event_types |
| `list_webhook_events` | handler | handler list_webhook_events |
| `list_webhook_lookups` | handler | handler list_webhook_lookups |
| `list_webhooks` | handler | handler list_webhooks |
| `make_dispute_offer` | handler | handler make_dispute_offer |
| `patch_subscription` | handler | handler patch_subscription |
| `patch_web_profile` | handler | handler patch_web_profile |
| `paypal_create_product` | handler | handler paypal_create_product |
| `paypal_create_vault_setup_token` | handler | handler paypal_create_vault_setup_token |
| `paypal_get_product` | handler | handler paypal_get_product |
| `paypal_list_products` | handler | handler paypal_list_products |
| `paypal_update_product` | handler | handler paypal_update_product |
| `provide_dispute_evidence` | handler | handler provide_dispute_evidence |
| `provide_dispute_supporting_info` | handler | handler provide_dispute_supporting_info |
| `reauthorize_payment` | handler | handler reauthorize_payment |
| `record_invoice_refund` | handler | handler record_invoice_refund |
| `record_payment` | handler | handler record_payment |
| `refund_captured_payment` | handler | handler refund_captured_payment |
| `remind_invoice` | handler | handler remind_invoice |
| `resend_webhook_event` | handler | handler resend_webhook_event |
| `revise_subscription` | handler | handler revise_subscription |
| `search_invoices` | handler | handler search_invoices |
| `send_dispute_message` | handler | handler send_dispute_message |
| `send_invoice` | handler | handler send_invoice |
| `show_webhook` | handler | handler show_webhook |
| `show_webhook_event_details` | handler | handler show_webhook_event_details |
| `simulate_webhook_event` | handler | handler simulate_webhook_event |
| `suspend_subscription` | handler | handler suspend_subscription |
| `track_order` | handler | handler track_order |
| `update_billing_plan` | handler | handler update_billing_plan |
| `update_customer_dispute` | handler | handler update_customer_dispute |
| `update_dispute_lifecycle` | handler | handler update_dispute_lifecycle |
| `update_invoice` | handler | handler update_invoice |
| `update_invoice_template` | handler | handler update_invoice_template |
| `update_order` | handler | handler update_order |
| `update_pricing_schemes` | handler | handler update_pricing_schemes |
| `update_shipping_tracker` | handler | handler update_shipping_tracker |
| `update_tracker` | handler | handler update_tracker |
| `update_web_profile` | handler | handler update_web_profile |
| `update_webhook` | handler | handler update_webhook |
| `verify_webhook_signature` | handler | handler verify_webhook_signature |
| `void_authorization` | handler | handler void_authorization |
