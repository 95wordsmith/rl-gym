# Import report — amazon

Written by `gymctl import-mcp`. It records what was read, what was decided automatically and what a person
decided in `import.json` / `tools/handlers.py`. Re-running the import rewrites this file.

## Summary

- Tools: **163**
- Tables: **68**
- Seed databases: **1** (`db_1763988172951_2dldkf3x2`)
- Bound handler: **163**
- Unresolved: **0**
- Tool tests on the default database: **529 passed, 0 failed, 0 skipped** (529 cases)

## Corrected parameter rules

From `import.json` → `input_corrections`. Everything else about the tools' parameters is as published.

| Tool | Parameter | Published rule | Rule in this gym | Why |
|---|---|---|---|---|
| `get_inbound_plan_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `list_packing_options_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `list_inbound_plan_pallets_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `list_placement_options_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `get_shipment_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `get_shipment_fba` | `shipment_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `list_shipment_boxes_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `list_shipment_boxes_fba` | `shipment_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `list_shipment_content_update_previews_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `list_shipment_content_update_previews_fba` | `shipment_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `get_shipment_content_update_preview_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `get_shipment_content_update_preview_fba` | `shipment_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `get_self_ship_appointment_slots_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `get_self_ship_appointment_slots_fba` | `shipment_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `schedule_self_ship_appointment_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `schedule_self_ship_appointment_fba` | `shipment_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `list_transportation_options_fba` | `inboundPlanId` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `list_transportation_options_fba` | `placementOptionId` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the placement options (PL82307513) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `list_transportation_options_fba` | `shipmentId` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `list_shipment_items_fba` | `inboundPlanId` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `list_shipment_items_fba` | `shipmentId` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `list_shipment_pallets_fba` | `inboundPlanId` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `list_shipment_pallets_fba` | `shipmentId` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `update_inbound_plan_name_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `cancel_inbound_plan_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `set_packing_information_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `set_packing_information_fba` | `packageGroupings[].packingGroupId` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the packing groups (PG1187425) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `set_packing_information_fba` | `packageGroupings[].shipmentId` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `generate_packing_options_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `confirm_packing_option_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `generate_placement_options_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `confirm_placement_option_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `confirm_placement_option_fba` | `placementOptionId` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the placement options (PL82307513) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `generate_shipment_content_update_previews_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `generate_shipment_content_update_previews_fba` | `shipment_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `confirm_shipment_content_update_preview_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `confirm_shipment_content_update_preview_fba` | `shipment_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `list_delivery_window_options_2024_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `list_delivery_window_options_2024_fba` | `shipment_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `generate_delivery_window_options_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `generate_delivery_window_options_fba` | `shipment_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `confirm_delivery_window_options_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `confirm_delivery_window_options_fba` | `shipment_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `update_shipment_name_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `update_shipment_name_fba` | `shipment_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `cancel_self_ship_appointment_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `cancel_self_ship_appointment_fba` | `shipment_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `update_shipment_tracking_details_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `update_shipment_tracking_details_fba` | `shipment_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `update_shipment_source_address_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `update_shipment_source_address_fba` | `shipment_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `generate_transportation_options_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `generate_transportation_options_fba` | `placement_option_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the placement options (PL82307513) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `generate_transportation_options_fba` | `shipment_transportation_configurations[].shipment_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `confirm_transportation_options_fba` | `inbound_plan_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `confirm_transportation_options_fba` | `transportation_selections[].shipment_id` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `generate_self_ship_appointment_slots_fba` | `inboundPlanId` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the inbound plans (IBP9777869) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |
| `generate_self_ship_appointment_slots_fba` | `shipmentId` | minLength: `38` | minLength: `1` | The published rule demands exactly 38 characters, but the identifiers of the shipments (FBA59018576) in the gym's data are shorter, so no stored record could be named. Shorter identifiers are accepted; the upper bound stays. |

## Seed databases

| Id | Name | Exported | Latest record | Rows | Tables |
|---|---|---|---|---:|---:|
| `db_1763988172951_2dldkf3x2` | amazon_v4_11_24_2025 | 2025-11-24 12:43:32 | 2025-11-24 10:03:14 | 5,208 | 68 |

## Table layout (inferred)

`i` whole number, `n` number, `b` true/false, `ts` time stamp, `d` date, `j` JSON, `→` reference, `!` unique, `++` numbered automatically.

```
marketplaces [23] pk=marketplace_id :: marketplace_id, name, country_code, default_currency_code, default_language_code, domain_name, created_at:ts, updated_at:ts
sellers [25] pk=seller_id :: seller_id, seller_name, business_type, selling_plan, company_registration_number, company_tax_identification_number, created_at:ts, updated_at:ts
buyers [40] pk=buyer_id :: buyer_id, email!, name, county, tax_info:j, created_at:ts, updated_at:ts
product_types [30] pk=id :: id:i, product_type_name, description, is_active:b, created_at:ts, updated_at:ts
fee_categories [35] pk=id :: id:i, category_name, parent_category, referral_fee_rate:n, minimum_referral_fee:n, maximum_referral_fee:n, closing_fee:n, is_active:b, created_at:ts, updated_at:ts
account_status_rules [15] pk=id :: id:i, rule_name, condition_type, condition_value:n, status_result, priority:i, is_active, created_at:ts, updated_at:ts
awd_prep_category_reference [12] pk=code :: code, description, is_active, created_at:ts, updated_at:ts
awd_owner_reference [2] pk=code :: code, description, is_active, created_at:ts, updated_at:ts
awd_destination_region_reference [8] pk=code :: code, description, is_active, created_at:ts, updated_at:ts
awd_carrier_codes [20] pk=id :: id:i, carrier_code_type, carrier_code_value, created_at:ts
awd_addresses [50] pk=id :: id:i, address_line1, address_line2, address_line3, city, state_or_region, postal_code, country_code, district, county, name, phone_number, created_at:ts, updated_at:ts
awd_inventory_config [15] pk=id :: id:i, config_key, config_value, description, is_active, created_at:ts, updated_at:ts
awd_inventory_items [80] pk=id :: id:i, sku!, total_inbound_quantity:i, total_onhand_quantity:i, expiration_details:j, inventory_details:j, created_at:ts, updated_at:ts
report_documents [35] pk=report_document_id :: report_document_id, url, encryption_details:j, compression_algorithm, content, content_type, created_at:ts
report_schedules [20] pk=report_schedule_id :: report_schedule_id, report_type, marketplace_ids:j, report_options:j, period, status, next_report_creation_time:ts, created_at:ts, updated_at:ts
reports [30] pk=report_id :: report_id, report_type, marketplace_ids:j, data_start_time:ts, data_end_time:ts, report_schedule_id, created_time:ts, processing_start_time:ts, processing_end_time:ts, processing_status, report_document_id, report_document_url, compression_algorithm, encryption_details:j, report_options:j, created_at:ts, updated_at:ts
feed_documents [30] pk=feed_document_id :: feed_document_id, url, encryption_details:j, compression_algorithm, content, content_type, document_type, created_at:ts
feeds [25] pk=feed_id :: feed_id, feed_type, marketplace_ids:j, input_feed_document_id, feed_options:j, processing_status, processing_start_time:ts, processing_end_time:ts, result_feed_document_id, created_time:ts, created_at:ts, updated_at:ts
feed_results [40] pk=id :: id:i, feed_id→feeds, message_id, result_code, result_message_code, result_description, additional_info:j, created_at:ts
notification_destinations [15] pk=destination_id :: destination_id, name, resource:j, created_at:ts, updated_at:ts
notification_subscriptions [20] pk=subscription_id :: subscription_id, notification_type, payload_version, destination_id→notification_destinations, processing_directive:j, created_at:ts, updated_at:ts
notification_events [50] pk=id :: id:i, notification_type, payload_version, event_time:ts, notification_metadata:j, notification_payload:j, marketplace_id→marketplaces, seller_id→sellers, processed, created_at:ts
businesses [25] pk=id :: id:i, seller_id→sellers, business_name, business_non_latin_name, address_line1, address_line2, city, state_or_province_code, postal_code, country_code, created_at:ts, updated_at:ts
business_contacts [40] pk=id :: id:i, seller_id→sellers, contact_name, contact_non_latin_name, address_line1, address_line2, city, state_or_province_code, postal_code, country_code, is_primary:b, created_at:ts, updated_at:ts
seller_wallet_accounts [48] pk=id :: id:i, seller_id→sellers, account_id, account_type, currency_code, balance:n, available_balance:n, pending_balance:n, account_status, account_holder_name, bank_account_number_format, bank_name, bank_account_ownership_type, routing_number, bank_number_format, account_country_code, account_currency, bank_account_number_tail, bank_account_holder_status, created_at:ts, updated_at:ts
seller_tokens [30] pk=id :: id:i, seller_id→sellers, token, expires_at:ts, created_at:ts, updated_at:ts
marketplace_participations [73] pk=id :: id:i, seller_id→sellers, marketplace_id→marketplaces, account_id, is_participating, has_suspended_listings, created_at:ts, updated_at:ts
seller_feedback [45] pk=id :: id:i, seller_id→sellers, marketplace_id→marketplaces, positive_feedback_rating:n, feedback_count:i, created_at:ts, updated_at:ts
competitive_pricing_defaults [15] pk=marketplace_id :: marketplace_id, default_price_multiplier:n, default_shipping_cost:n, default_offer_type, default_quantity_tier:i, default_condition, default_competitor_prefix, created_at:ts, updated_at:ts
offer_summary_configurations [15] pk=id :: id:i, marketplace_id→marketplaces, default_offer_type, default_quantity_tier:i, default_quantity_discount_type, default_shipping_amount:n, default_points_number:i, default_points_monetary_amount:n, is_active, created_at:ts, updated_at:ts
fulfillment_service_levels [15] pk=id :: id:i, marketplace_id→marketplaces, order_cutoff_hour:i, weekend_processing, holiday_processing, default_item_weight_value:n, default_weight_unit, business_start_hour:i, business_end_hour:i, timezone_offset, is_active, created_at:ts, updated_at:ts
fulfillment_fee_configurations [15] pk=id :: id:i, marketplace_id→marketplaces, base_fulfillment_fee:n, weight_fee_per_unit:n, weight_unit, dimensional_weight_divisor:i, dimensional_fee_per_unit:n, packaging_fee:n, handling_fee:n, currency_code, is_active, created_at:ts, updated_at:ts
invoices_attributes [15] pk=id :: id:i, marketplace_id→marketplaces, _invoice_status_options:j, _invoice_type_options:j, _transaction_identifier_name_options:j, _transaction_type_options:j, created_at:ts, updated_at:ts
currency_exchange_rates [84] pk=id :: id:i, from_currency, to_currency, base_rate:n, effective_rate:n, spread_percentage:n, rate_direction, marketplace_id→marketplaces, is_active, last_updated:ts, created_at:ts, updated_at:ts
wallet_fees [80] pk=id :: id:i, fee_id, transaction_id, marketplace_id→marketplaces, fee_type, fee_rate_value, fee_amount:n, fee_currency, description, is_active, created_at:ts, updated_at:ts
wallet_transactions [120] pk=id :: id:i, transaction_id, marketplace_id→marketplaces, seller_id→sellers, transaction_type, transaction_status, transaction_description, source_account_id, source_account_holder_name, source_bank_name, source_bank_account_format, source_bank_account_number_tail, source_bank_account_country_code, source_bank_currency, destination_account_id, destination_account_holder_name, destination_bank_name, destination_bank_account_format, destination_bank_account_number_tail, destination_account_country_code, destination_account_currency, source_currency_code, source_currency_amount:n, base_amount_currency_code, base_amount_currency_amount:n, fx_rate_id, base_rate:n, effective_fx_rate:n, rate_direction, transfer_amount_currency_code, transfer_amount_currency_amount:n, final_amount_currency_code, final_amount_currency_amount:n, fees:j, transaction_request_date:ts, expected_completion_date:ts, transaction_actual_completion_date:ts, last_update_date:ts, request_time:ts, requester_name, transaction_requester_source, transaction_failure_reason, created_at:ts, updated_at:ts
transfer_schedules [40] pk=id :: id:i, transfer_schedule_id, marketplace_id→marketplaces, seller_id→sellers, transaction_type, transfer_schedule_status, source_account_id, source_currency_code, destination_account_id, destination_bank_account_number, destination_account_holder_name, bank_account_id, bank_account_holder_name, bank_account_number_format, bank_name, bank_account_ownership_type, routing_number, bank_number_format, account_country_code, account_currency, bank_account_number_tail, bank_account_holder_status, schedule_start_date:ts, schedule_end_date:ts, schedule_expression_type, recurring_frequency, schedule_type, payment_preference_payment_type, payment_preference_value:n, created_at:ts, updated_at:ts
transfer_schedule_failures [25] pk=id :: id:i, transfer_schedule_id, transfer_schedule_failure_date:ts, transfer_schedule_failure_reason, created_at:ts, updated_at:ts
browse_nodes [100] pk=id :: id:i, browse_node_id, display_name, marketplace_id→marketplaces, created_at:ts, updated_at:ts
catalog_items [150] pk=id :: id:i, asin, marketplace_id→marketplaces, product_type_id:i→product_types, brand, color, size, item_name, manufacturer, part_number, model, attributes:j, dimensions:j, identifiers:j, images, product_types:j, relationships, sales_ranks, summaries, variations:j, vendor_details, created_at:ts, updated_at:ts
catalog_item_browse_nodes [178] pk=id :: id:i, catalog_item_id:i→catalog_items, browse_node_id:i→browse_nodes, created_at:ts
listings_items [200] pk=id :: id:i, seller_id→sellers, sku, catalog_item_id:i→catalog_items, title, description, price:n, quantity:i, status, buying_price:n, regular_price:n, business_price:n, quantity_discount_prices:j, fulfillment_channel, fulfillment_availability:j, condition_note, item_condition, shipping_cost:n, cost_price:n, parent_asin, variation_theme, created_at:ts, updated_at:ts
listing_marketplaces [240] pk=listing_id,marketplace_id :: listing_id:i→listings_items, marketplace_id→marketplaces, created_at:ts
inventory_summaries [176] pk=id :: id:i, listing_item_id:i→listings_items, marketplace_id→marketplaces, fn_sku, last_updated_time:ts, total_quantity:i, name
orders [200] pk=amazon_order_id :: amazon_order_id, seller_order_id, purchase_date:ts, last_update_date:ts, order_status, shipment_status, fulfillment_channel, sales_channel, marketplace_id→marketplaces, buyer_id→buyers, shipping_address:j, payment_method, order_total:n, number_of_items_shipped:i, number_of_items_unshipped:i, is_replacement_order, promised_ship_date:ts, is_estimated_ship_date_set, verification_status, verification_requires_merchant_action, verification_rejection_reason, verification_review_date, verification_external_reviewer_id, regulated_information
order_items [350] pk=order_item_id :: order_item_id, amazon_order_id→orders, listing_item_id:i→listings_items, quantity_ordered:i, quantity_shipped:i, item_price:n, shipping_price:n, item_tax:n, is_gift
order_shipments [220] pk=id :: id:i, amazon_order_id→orders, package_reference_id, marketplace_id→marketplaces, carrier_code, carrier_name, shipping_method, tracking_number, ship_date:ts, cod_collection_method, ship_from_supply_source_id, ship_from_address:j, created_at:ts, updated_at:ts
order_shipment_items [379] pk=id :: id:i, shipment_id:i→order_shipments, order_item_id→order_items, quantity_shipped:i, created_at:ts
inbound_plans [60] pk=inbound_plan_id :: inbound_plan_id, name, source_address:j, status, marketplace_ids:j, contact_information:j, intended_box_contents_source, packing_options:j, created_at:ts, updated_at:ts
inbound_plan_items [120] pk=id :: id:i, inbound_plan_id→inbound_plans, seller_sku, msku, fn_sku, asin, quantity:i, unit_cost:n, prep_instruction→awd_prep_category_reference, label_owner→awd_owner_reference, item_description, created_at:ts, updated_at:ts
packing_groups [80] pk=packing_group_id :: packing_group_id, inbound_plan_id→inbound_plans, packing_group_name, packing_option, created_at:ts, updated_at:ts
placement_options [70] pk=id :: id:i, inbound_plan_id→inbound_plans, placement_option_id, status, shipment_ids:j, fees:j, discounts:j, expiration:ts, created_at:ts, updated_at:ts
shipments [80] pk=shipment_id :: shipment_id, inbound_plan_id→inbound_plans, shipment_name, ship_from_address:j, destination_fulfillment_center_id, marketplace_id→marketplaces, shipment_status, label_prep_preference, are_cases_required, confirmed_need_by_date:ts, box_contents_source, estimated_box_contents_fee:n, shipment_items:j, bill_of_lading_download_url, carrier_name, tracking_number, estimated_delivery_date:ts, created_at:ts, updated_at:ts
fulfillment_orders [100] pk=seller_fulfillment_order_id :: seller_fulfillment_order_id, marketplace_id→marketplaces, displayable_order_id, displayable_order_date:ts, displayable_order_comment, shipping_speed_category, delivery_window:j, destination_address:j, fulfillment_action, fulfillment_policy, cod_settings:j, ship_from_country_code, shipping_instructions, fulfillment_order_status, status_updated_date:ts, notification_emails:j, feature_constraints, delivery_preferences, created_at:ts, updated_at:ts
fulfillment_order_items [180] pk=id :: id:i, seller_fulfillment_order_id→fulfillment_orders, seller_sku, seller_fulfillment_order_item_id, quantity:i, gift_message, displayable_comment, fulfillment_network_sku, order_item_disposition, cancelled_quantity:i, unfulfillable_quantity:i, estimated_ship_date:ts, estimated_arrival_date:ts, per_unit_price:j, per_unit_tax:j, per_unit_declared_value:j, created_at:ts, updated_at:ts
fulfillment_shipments [120] pk=id :: id:i, amazon_shipment_id, seller_fulfillment_order_id→fulfillment_orders, fulfillment_center_id, shipment_status, shipping_date:ts, estimated_arrival_date:ts, shipping_notes, fulfillment_shipment_items:j, created_at:ts, updated_at:ts
fulfillment_packages [128] pk=id :: id:i, package_number:i, amazon_shipment_id, carrier_code, tracking_number, customer_tracking_link, carrier_phone_number, carrier_url, ship_date:ts, estimated_arrival_date:ts, ship_to_address:j, delivery_window:j, package_items:j, package_status, package_weight:j, package_dimensions:j, current_status, current_status_description, signed_for_by, additional_location_info, tracking_events:j, proof_of_delivery_photo_url, created_at:ts, updated_at:ts
shipping_configurations [79] pk=id :: id:i, seller_id→sellers, marketplace_id→marketplaces, fulfillment_channel, minimum_hours:i, maximum_hours:i, ship_from_state, ship_from_country, is_fulfilled_by_amazon, is_prime_eligible, is_national_prime, created_at:ts, updated_at:ts
product_category_mappings [80] pk=id :: id:i, product_type, fee_category_id:i→fee_categories, marketplace_id→marketplaces, priority:i, is_active:b, created_at:ts, updated_at:ts
invoices [35] pk=id :: id, marketplace_id→marketplaces, date:ts, error_code, external_invoice_id, gov_response:j, invoice_type, series, status, created_at:ts, updated_at:ts
invoice_transactions [45] pk=id :: id:i, invoice_id→invoices, name, identifier, transaction_type, created_at:ts
awd_inbound_orders [50] pk=order_id :: order_id, external_reference_id, seller_id→sellers, order_status, created_at:ts, updated_at:ts
awd_distribution_packages [90] pk=id :: id:i, order_id→awd_inbound_orders, package_type, count:i, created_at:ts, updated_at:ts
awd_products [120] pk=id :: id:i, package_id:i→awd_distribution_packages, listing_item_id:i→listings_items, quantity:i, expiration:ts, created_at:ts, updated_at:ts
awd_inbound_shipments [55] pk=shipment_id :: shipment_id, order_id→awd_inbound_orders, external_reference_id, origin_address_id:i→awd_addresses, destination_address_id:i→awd_addresses, shipment_status, ship_by:ts, destination_region→awd_destination_region_reference, warehouse_reference_id, created_at:ts, updated_at:ts
awd_booking [50] pk=id :: id:i, booking_id, shipment_id→awd_inbound_shipments, carrier_code_id:i→awd_carrier_codes, created_at:ts, updated_at:ts
customer_feedback_items [68] pk=id :: id:i, catalog_item_id:i→catalog_items, country_code, created_at:ts, updated_at:ts
review_topics [100] pk=id :: id:i, customer_feedback_item_id:i→customer_feedback_items, browse_node_id:i→browse_nodes, topic, sentiment, number_of_mentions:i, occurrence_percentage:n, star_rating_impact:n, created_at:ts, updated_at:ts
```

Overrides from `import.json` → `schema`:

```json
{
  "tables": {
    "listings_items": {
      "columns": {
        "sku": {
          "unique": false
        }
      }
    }
  },
  "extra_sql": "-- Tables added for state that the tools must keep and the exported data has no place for.\n-- They start empty; nothing in them is seed data.\n\n-- FBA inbound plans (2024 workflow): packing options offered for a plan, and which one was confirmed.\nCREATE TABLE packing_options (\n  packing_option_id TEXT PRIMARY KEY,\n  inbound_plan_id TEXT NOT NULL REFERENCES inbound_plans(inbound_plan_id),\n  option_type TEXT NOT NULL,\n  packing_group_ids JSON,\n  expiration TIMESTAMP,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n-- Boxes entered with set_packing_information_fba, for a packing group or for a shipment.\nCREATE TABLE inbound_boxes (\n  box_id TEXT PRIMARY KEY,\n  inbound_plan_id TEXT NOT NULL REFERENCES inbound_plans(inbound_plan_id),\n  packing_group_id TEXT REFERENCES packing_groups(packing_group_id),\n  shipment_id TEXT REFERENCES shipments(shipment_id),\n  content_information_source TEXT,\n  quantity INTEGER NOT NULL,\n  dimensions JSON,\n  weight JSON,\n  items JSON,\n  created_at TIMESTAMP\n);\n-- Pallets named when transportation options are generated for a shipment.\nCREATE TABLE inbound_pallets (\n  pallet_id TEXT PRIMARY KEY,\n  inbound_plan_id TEXT NOT NULL REFERENCES inbound_plans(inbound_plan_id),\n  shipment_id TEXT NOT NULL REFERENCES shipments(shipment_id),\n  quantity INTEGER NOT NULL,\n  dimensions JSON,\n  weight JSON,\n  stackability TEXT,\n  created_at TIMESTAMP\n);\nCREATE TABLE transportation_options (\n  transportation_option_id TEXT PRIMARY KEY,\n  inbound_plan_id TEXT NOT NULL REFERENCES inbound_plans(inbound_plan_id),\n  placement_option_id TEXT,\n  shipment_id TEXT NOT NULL REFERENCES shipments(shipment_id),\n  shipping_mode TEXT,\n  shipping_solution TEXT,\n  ready_to_ship_window_start TIMESTAMP,\n  contact_information JSON,\n  status TEXT NOT NULL,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\nCREATE TABLE delivery_window_options (\n  delivery_window_option_id TEXT PRIMARY KEY,\n  inbound_plan_id TEXT NOT NULL REFERENCES inbound_plans(inbound_plan_id),\n  shipment_id TEXT NOT NULL REFERENCES shipments(shipment_id),\n  start_date TIMESTAMP NOT NULL,\n  end_date TIMESTAMP NOT NULL,\n  availability_type TEXT,\n  valid_until TIMESTAMP,\n  status TEXT NOT NULL,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\nCREATE TABLE self_ship_appointment_slots (\n  slot_id TEXT PRIMARY KEY,\n  inbound_plan_id TEXT NOT NULL REFERENCES inbound_plans(inbound_plan_id),\n  shipment_id TEXT NOT NULL REFERENCES shipments(shipment_id),\n  start_time TIMESTAMP NOT NULL,\n  end_time TIMESTAMP NOT NULL,\n  expires_at TIMESTAMP,\n  created_at TIMESTAMP\n);\nCREATE TABLE self_ship_appointments (\n  appointment_id INTEGER PRIMARY KEY,\n  inbound_plan_id TEXT NOT NULL REFERENCES inbound_plans(inbound_plan_id),\n  shipment_id TEXT NOT NULL REFERENCES shipments(shipment_id),\n  slot_id TEXT NOT NULL REFERENCES self_ship_appointment_slots(slot_id),\n  start_time TIMESTAMP,\n  end_time TIMESTAMP,\n  status TEXT NOT NULL,\n  reason_comment TEXT,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\nCREATE TABLE shipment_content_update_previews (\n  content_update_preview_id TEXT PRIMARY KEY,\n  inbound_plan_id TEXT NOT NULL REFERENCES inbound_plans(inbound_plan_id),\n  shipment_id TEXT NOT NULL REFERENCES shipments(shipment_id),\n  requested_updates JSON,\n  expiration TIMESTAMP,\n  status TEXT NOT NULL,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n-- One row per call of a tool that works \"asynchronously\" at Amazon; read with get_inbound_operation_status_fba.\nCREATE TABLE inbound_operations (\n  operation_id TEXT PRIMARY KEY,\n  operation TEXT NOT NULL,\n  operation_status TEXT NOT NULL,\n  inbound_plan_id TEXT,\n  shipment_id TEXT,\n  operation_problems JSON,\n  created_at TIMESTAMP\n);\nCREATE TABLE msku_prep_details (\n  id INTEGER PRIMARY KEY,\n  seller_id TEXT NOT NULL REFERENCES sellers(seller_id),\n  marketplace_id TEXT NOT NULL REFERENCES marketplaces(marketplace_id),\n  msku TEXT NOT NULL,\n  prep_category TEXT NOT NULL,\n  prep_types JSON,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\nCREATE TABLE item_compliance_details (\n  id INTEGER PRIMARY KEY,\n  seller_id TEXT NOT NULL REFERENCES sellers(seller_id),\n  marketplace_id TEXT NOT NULL REFERENCES marketplaces(marketplace_id),\n  msku TEXT NOT NULL,\n  tax_details JSON,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n-- Exports of invoices asked for with create_invoices_export.\nCREATE TABLE invoices_exports (\n  export_id TEXT PRIMARY KEY,\n  marketplace_id TEXT NOT NULL REFERENCES marketplaces(marketplace_id),\n  status TEXT NOT NULL,\n  file_format TEXT,\n  filters JSON,\n  invoice_ids JSON,\n  invoices_document_ids JSON,\n  error_message TEXT,\n  generate_export_started_at TIMESTAMP,\n  generate_export_finished_at TIMESTAMP,\n  created_at TIMESTAMP\n);\n-- Returns of multi-channel fulfilment order items asked for with create_fulfillment_return.\nCREATE TABLE fulfillment_returns (\n  id INTEGER PRIMARY KEY,\n  seller_fulfillment_order_id TEXT NOT NULL REFERENCES fulfillment_orders(seller_fulfillment_order_id),\n  seller_return_item_id TEXT NOT NULL,\n  seller_fulfillment_order_item_id TEXT NOT NULL,\n  amazon_shipment_id TEXT NOT NULL,\n  return_reason_code TEXT NOT NULL,\n  return_comment TEXT,\n  return_authorization_id TEXT,\n  status TEXT NOT NULL,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n-- Weight and size of the cases and pallets of an AWD inbound order (create_inbound, update_inbound).\nCREATE TABLE awd_package_measurements (\n  package_id INTEGER PRIMARY KEY,\n  weight JSON,\n  dimensions JSON,\n  volume JSON,\n  created_at TIMESTAMP\n);\n"
}
```

## Tools

| Tool | How | What it does |
|---|---|---|
| `add_inventory` | handler | handler add_inventory |
| `cancel_feed` | handler | handler cancel_feed |
| `cancel_fulfillment_order` | handler | handler cancel_fulfillment_order |
| `cancel_inbound` | handler | handler cancel_inbound |
| `cancel_inbound_plan_fba` | handler | handler cancel_inbound_plan_fba |
| `cancel_report` | handler | handler cancel_report |
| `cancel_report_schedule` | handler | handler cancel_report_schedule |
| `cancel_self_ship_appointment_fba` | handler | handler cancel_self_ship_appointment_fba |
| `check_inbound_eligibility` | handler | handler check_inbound_eligibility |
| `confirm_delivery_window_options_fba` | handler | handler confirm_delivery_window_options_fba |
| `confirm_inbound` | handler | handler confirm_inbound |
| `confirm_packing_option_fba` | handler | handler confirm_packing_option_fba |
| `confirm_placement_option_fba` | handler | handler confirm_placement_option_fba |
| `confirm_shipment` | handler | handler confirm_shipment |
| `confirm_shipment_content_update_preview_fba` | handler | handler confirm_shipment_content_update_preview_fba |
| `confirm_transportation_options_fba` | handler | handler confirm_transportation_options_fba |
| `create_destination` | handler | handler create_destination |
| `create_feed` | handler | handler create_feed |
| `create_feed_document` | handler | handler create_feed_document |
| `create_fulfillment_order` | handler | handler create_fulfillment_order |
| `create_fulfillment_return` | handler | handler create_fulfillment_return |
| `create_inbound` | handler | handler create_inbound |
| `create_inbound_plan_fba` | handler | handler create_inbound_plan_fba |
| `create_inventory_item` | handler | handler create_inventory_item |
| `create_invoices_export` | handler | handler create_invoices_export |
| `create_marketplace_item_labels_fba` | handler | handler create_marketplace_item_labels_fba |
| `create_or_update_listing` | handler | handler create_or_update_listing |
| `create_report` | handler | handler create_report |
| `create_report_schedule` | handler | handler create_report_schedule |
| `create_subscription` | handler | handler create_subscription |
| `create_transaction` | handler | handler create_transaction |
| `create_transfer_schedule` | handler | handler create_transfer_schedule |
| `delete_destination` | handler | handler delete_destination |
| `delete_inventory_item` | handler | handler delete_inventory_item |
| `delete_listing_item` | handler | handler delete_listing_item |
| `delete_schedule_transaction` | handler | handler delete_schedule_transaction |
| `delete_subscription_by_id` | handler | handler delete_subscription_by_id |
| `delivery_offers` | handler | handler delivery_offers |
| `generate_delivery_window_options_fba` | handler | handler generate_delivery_window_options_fba |
| `generate_packing_options_fba` | handler | handler generate_packing_options_fba |
| `generate_placement_options_fba` | handler | handler generate_placement_options_fba |
| `generate_self_ship_appointment_slots_fba` | handler | handler generate_self_ship_appointment_slots_fba |
| `generate_shipment_content_update_previews_fba` | handler | handler generate_shipment_content_update_previews_fba |
| `generate_transportation_options_fba` | handler | handler generate_transportation_options_fba |
| `get_account` | handler | handler get_account |
| `get_bill_of_lading` | handler | handler get_bill_of_lading |
| `get_browse_node_return_topics_cf` | handler | handler get_browse_node_return_topics_cf |
| `get_browse_node_return_trends_cf` | handler | handler get_browse_node_return_trends_cf |
| `get_browse_node_review_topics_cf` | handler | handler get_browse_node_review_topics_cf |
| `get_browse_node_review_trends_cf` | handler | handler get_browse_node_review_trends_cf |
| `get_catalog_item` | handler | handler get_catalog_item |
| `get_competitive_pricing` | handler | handler get_competitive_pricing |
| `get_competitive_summary_batch` | handler | handler get_competitive_summary_batch |
| `get_delivery_challan_document_fba` | handler | handler get_delivery_challan_document_fba |
| `get_destination` | handler | handler get_destination |
| `get_destinations` | handler | handler get_destinations |
| `get_feature_inventory` | handler | handler get_feature_inventory |
| `get_feature_sku` | handler | handler get_feature_sku |
| `get_featured_offer_expected_price_batch` | handler | handler get_featured_offer_expected_price_batch |
| `get_features` | handler | handler get_features |
| `get_feed` | handler | handler get_feed |
| `get_feed_document` | handler | handler get_feed_document |
| `get_feeds` | handler | handler get_feeds |
| `get_fulfillment_order` | handler | handler get_fulfillment_order |
| `get_fulfillment_preview` | handler | handler get_fulfillment_preview |
| `get_inbound` | handler | handler get_inbound |
| `get_inbound_operation_status_fba` | handler | handler get_inbound_operation_status_fba |
| `get_inbound_plan_fba` | handler | handler get_inbound_plan_fba |
| `get_inbound_shipment` | handler | handler get_inbound_shipment |
| `get_inbound_shipment_labels` | handler | handler get_inbound_shipment_labels |
| `get_inventory_summaries` | handler | handler get_inventory_summaries |
| `get_invoice` | handler | handler get_invoice |
| `get_invoices` | handler | handler get_invoices |
| `get_invoices_attributes` | handler | handler get_invoices_attributes |
| `get_invoices_document` | handler | handler get_invoices_document |
| `get_invoices_export` | handler | handler get_invoices_export |
| `get_invoices_exports` | handler | handler get_invoices_exports |
| `get_item_browse_node_cf` | handler | handler get_item_browse_node_cf |
| `get_item_offers` | handler | handler get_item_offers |
| `get_item_offers_batch` | handler | handler get_item_offers_batch |
| `get_item_review_topics_cf` | handler | handler get_item_review_topics_cf |
| `get_item_review_trends_cf` | handler | handler get_item_review_trends_cf |
| `get_labels_fba` | handler | handler get_labels_fba |
| `get_listing_item` | handler | handler get_listing_item |
| `get_listing_offers` | handler | handler get_listing_offers |
| `get_listing_offers_batch` | handler | handler get_listing_offers_batch |
| `get_marketplace_participations` | handler | handler get_marketplace_participations |
| `get_my_fees_estimate_for_asin` | handler | handler get_my_fees_estimate_for_asin |
| `get_my_fees_estimate_for_sku` | handler | handler get_my_fees_estimate_for_sku |
| `get_my_fees_estimates` | handler | handler get_my_fees_estimates |
| `get_order` | handler | handler get_order |
| `get_order_address` | handler | handler get_order_address |
| `get_order_buyer_info` | handler | handler get_order_buyer_info |
| `get_order_items` | handler | handler get_order_items |
| `get_order_items_buyer_info` | handler | handler get_order_items_buyer_info |
| `get_order_regulated_info` | handler | handler get_order_regulated_info |
| `get_orders` | handler | handler get_orders |
| `get_package_tracking_details` | handler | handler get_package_tracking_details |
| `get_prep_instructions_fba` | handler | handler get_prep_instructions_fba |
| `get_pricing` | handler | handler get_pricing |
| `get_product_type_definition` | handler | handler get_product_type_definition |
| `get_report` | handler | handler get_report |
| `get_report_document` | handler | handler get_report_document |
| `get_report_schedule` | handler | handler get_report_schedule |
| `get_report_schedules` | handler | handler get_report_schedules |
| `get_reports` | handler | handler get_reports |
| `get_self_ship_appointment_slots_fba` | handler | handler get_self_ship_appointment_slots_fba |
| `get_seller_wallet` | handler | handler get_seller_wallet |
| `get_shipment_content_update_preview_fba` | handler | handler get_shipment_content_update_preview_fba |
| `get_shipment_details` | handler | handler get_shipment_details |
| `get_shipment_fba` | handler | handler get_shipment_fba |
| `get_shipment_items_by_shipment_id_fba` | handler | handler get_shipment_items_by_shipment_id_fba |
| `get_shipment_items_fba` | handler | handler get_shipment_items_fba |
| `get_shipments_fba` | handler | handler get_shipments_fba |
| `get_subscription` | handler | handler get_subscription |
| `get_subscription_by_id` | handler | handler get_subscription_by_id |
| `get_transaction` | handler | handler get_transaction |
| `get_transfer_preview` | handler | handler get_transfer_preview |
| `get_transfer_schedule` | handler | handler get_transfer_schedule |
| `list_account_balances` | handler | handler list_account_balances |
| `list_account_transactions` | handler | handler list_account_transactions |
| `list_accounts` | handler | handler list_accounts |
| `list_all_fulfillment_orders` | handler | handler list_all_fulfillment_orders |
| `list_delivery_window_options_2024_fba` | handler | handler list_delivery_window_options_2024_fba |
| `list_delivery_window_options_fba` | handler | handler list_delivery_window_options_fba |
| `list_inbound_plan_boxes_fba` | handler | handler list_inbound_plan_boxes_fba |
| `list_inbound_plan_items_fba` | handler | handler list_inbound_plan_items_fba |
| `list_inbound_plan_pallets_fba` | handler | handler list_inbound_plan_pallets_fba |
| `list_inbound_plans_fba` | handler | handler list_inbound_plans_fba |
| `list_inbound_shipments` | handler | handler list_inbound_shipments |
| `list_inventory` | handler | handler list_inventory |
| `list_item_compliance_details_fba` | handler | handler list_item_compliance_details_fba |
| `list_packing_group_boxes_fba` | handler | handler list_packing_group_boxes_fba |
| `list_packing_group_items_fba` | handler | handler list_packing_group_items_fba |
| `list_packing_options_fba` | handler | handler list_packing_options_fba |
| `list_placement_options_fba` | handler | handler list_placement_options_fba |
| `list_prep_details_fba` | handler | handler list_prep_details_fba |
| `list_return_reason_codes` | handler | handler list_return_reason_codes |
| `list_shipment_boxes_fba` | handler | handler list_shipment_boxes_fba |
| `list_shipment_content_update_previews_fba` | handler | handler list_shipment_content_update_previews_fba |
| `list_shipment_items_fba` | handler | handler list_shipment_items_fba |
| `list_shipment_pallets_fba` | handler | handler list_shipment_pallets_fba |
| `list_transfer_schedules` | handler | handler list_transfer_schedules |
| `list_transportation_options_fba` | handler | handler list_transportation_options_fba |
| `schedule_self_ship_appointment_fba` | handler | handler schedule_self_ship_appointment_fba |
| `search_catalog_items` | handler | handler search_catalog_items |
| `search_listings_items` | handler | handler search_listings_items |
| `search_product_types` | handler | handler search_product_types |
| `set_packing_information_fba` | handler | handler set_packing_information_fba |
| `set_prep_details_fba` | handler | handler set_prep_details_fba |
| `submit_fulfillment_order_status_update` | handler | handler submit_fulfillment_order_status_update |
| `update_fulfillment_order` | handler | handler update_fulfillment_order |
| `update_inbound` | handler | handler update_inbound |
| `update_inbound_plan_name_fba` | handler | handler update_inbound_plan_name_fba |
| `update_inbound_shipment_transport_details` | handler | handler update_inbound_shipment_transport_details |
| `update_item_compliance_details_fba` | handler | handler update_item_compliance_details_fba |
| `update_listing_partial` | handler | handler update_listing_partial |
| `update_shipment_name_fba` | handler | handler update_shipment_name_fba |
| `update_shipment_source_address_fba` | handler | handler update_shipment_source_address_fba |
| `update_shipment_status` | handler | handler update_shipment_status |
| `update_shipment_tracking_details_fba` | handler | handler update_shipment_tracking_details_fba |
| `update_transfer_schedule` | handler | handler update_transfer_schedule |
| `update_verification_status` | handler | handler update_verification_status |
