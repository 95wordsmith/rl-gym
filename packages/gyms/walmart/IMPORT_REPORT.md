# Import report — walmart

Written by `gymctl import-mcp`. It records what was read, what was decided automatically and what a person
decided in `import.json` / `tools/handlers.py`. Re-running the import rewrites this file.

## Summary

- Tools: **175**
- Tables: **127**
- Seed databases: **1** (`db_1769595177761_tkiekf7ux`)
- Bound handler: **175**
- Unresolved: **0**
- Tool tests on the default database: **576 passed, 0 failed, 0 skipped** (576 cases)

## Corrected parameter rules

From `import.json` → `input_corrections`. Everything else about the tools' parameters is as published.

| Tool | Parameter | Published rule | Rule in this gym | Why |
|---|---|---|---|---|
| `create_a_new_campaign` | `metadata.startDate` | pattern: `"yyyy-MM-dd"` | pattern: `"^\\d{4}-\\d{2}-\\d{2}$"` | The published pattern is the literal text 'yyyy-MM-dd', which no date can match (and an unanchored match would accept only text containing those letters). The format it names, a date as YYYY-MM-DD, is what is checked. |
| `create_a_new_campaign` | `metadata.endDate` | pattern: `"yyyy-MM-dd"` | pattern: `"^\\d{4}-\\d{2}-\\d{2}$"` | The published pattern is the literal text 'yyyy-MM-dd', which no date can match (and an unanchored match would accept only text containing those letters). The format it names, a date as YYYY-MM-DD, is what is checked. |
| `update_an_existing_campaign` | `metadata.startDate` | pattern: `"yyyy-MM-dd"` | pattern: `"^\\d{4}-\\d{2}-\\d{2}$"` | The published pattern is the literal text 'yyyy-MM-dd', which no date can match (and an unanchored match would accept only text containing those letters). The format it names, a date as YYYY-MM-DD, is what is checked. |
| `update_an_existing_campaign` | `metadata.endDate` | pattern: `"yyyy-MM-dd"` | pattern: `"^\\d{4}-\\d{2}-\\d{2}$"` | The published pattern is the literal text 'yyyy-MM-dd', which no date can match (and an unanchored match would accept only text containing those letters). The format it names, a date as YYYY-MM-DD, is what is checked. |
| `item_listing_quality_details` | `filters[].values[]` | type: `"integer"` | no type | The published rule allows only integers as filter values, but the filter fields categoryName, productType, conditionList, wfsFlag and hasIssues take names and yes/no values, so those filters could never be used. Any scalar value is accepted and checked by the tool against the field. |

## Seed databases

| Id | Name | Exported | Latest record | Rows | Tables |
|---|---|---|---|---:|---:|
| `db_1769595177761_tkiekf7ux` | haseeb-walmart-gym-28-jan-2026 | 2026-01-28 10:13:39 | 2026-01-28 10:12:44 | 692 | 127 |

## Table layout (inferred)

`i` whole number, `n` number, `b` true/false, `ts` time stamp, `d` date, `j` JSON, `→` reference, `!` unique, `++` numbered automatically.

```
mart [3] pk=mart_id :: mart_id, mart_name, country_code, currency_code, is_active:b, legacy_mart_code, created_at:ts, updated_at:ts
country [5] pk=country_code :: country_code, country_name
state_region [10] pk=region_code :: country_code, region_code, region_name
category [10] pk=category_id :: category_id, category_name, parent_category_id→category, category_level:i, is_active:b, commission_rate:n
address [9] pk=address_id :: address_id, address_type, address_line_1, address_line_2, city, region_code, postal_code, country_code, latitude:n, longitude:n
seller [4] pk=seller_id :: seller_id, seller_name, company_name, business_type, website_url, primary_email, primary_phone, business_address_id→address, country_code, region_code, seller_status, performance_tier, fulfillment_preference, commission_rate:n, is_pro_seller:b, is_active:b, raw_json
customer [4] pk=customer_id :: customer_id, email, first_name, last_name, full_name, phone, default_shipping_address_id→address, default_billing_address_id→address, customer_type, loyalty_tier, total_orders:i, total_spent:n, last_order_date:d, is_active:b, raw_json
fulfillment_center [5] pk=center_id :: center_id, center_name, center_type, seller_id→seller, address_id→address, contact_email, contact_phone, is_active:b, is_wfs_center:b, raw_json
item [10] pk=item_id :: item_id, seller_id→seller, sku, wpid, product_name, product_description, brand, manufacturer, upc, gtin, category_id→category, product_type, item_status, published_status, lifecycle_status, availability, condition, price_amount:n, msrp:n, price_currency, weight:n, weight_unit, is_wfs_eligible:b, variant_group_id, main_image_url, raw_json
inventory [6] pk=inventory_id :: inventory_id, item_id, seller_id→seller, sku, fulfillment_center_id→fulfillment_center, quantity_available:i, quantity_reserved:i, quantity_inbound:i, last_updated:ts
shipment [3] pk=shipment_id :: shipment_id, order_id, seller_id→seller, fulfillment_center_id→fulfillment_center, carrier_code, carrier_name, tracking_number, tracking_url, ship_from_address_id→address, ship_to_address_id→address, estimated_delivery_date:d, actual_delivery_date:d, shipping_cost:n, shipment_status, raw_json
pricing [6] pk=pricing_id :: pricing_id, item_id, seller_id→seller, sku, price_type, base_price:n, sale_price:n, currency_code, effective_from:ts, effective_to:ts, is_active:b, raw_json
advertising_campaign [3] pk=campaign_id :: campaign_id, seller_id→seller, campaign_name, campaign_type, campaign_status, daily_budget:n, total_budget:n, start_date:d, end_date:d, total_spend:n, total_impressions:i, total_clicks:i, total_conversions:i, raw_json
review [3] pk=review_id :: review_id, item_id, seller_id→seller, customer_id→customer, order_id, rating:i, review_title, review_text, review_status, is_verified_purchase:b, helpful_votes:i, review_date:d, response_from_seller, seller_response_date:d, raw_json
disputes [5] pk=dispute_id :: dispute_id, seller_id→seller, product_id, product_id_type, dispute_status, request_type, last_updated_date:ts, status_reason, item_name, item_description, changed_by, notes, created_at:ts, updated_at:ts, raw_json:j, resolved_at:ts, error_message
claim [4] pk=claim_id :: claim_id, claim_number, seller_id→seller, purchase_order_no, purchase_order_line_no, sales_order_no, sales_order_line_no, fulfiller_line_id, return_order_id→customer_return_order, claim_type, claim_status, claims_group, quantity:i, claim_amount:n, currency, tracking_no, carrier, payment_status, customer_name, fulfillment_center_id→fulfillment_center, fulfillment_center_name, ship_method, ordered_date:ts, deliver_by_date:ts, ship_by_date:ts, sku, product_name, charges_per_item:n, notes, auto_reject_countdown_message, documents:j, claim_date:ts, created_at:ts, updated_at:ts, resolved_at:ts, raw_json
claim_history [9] pk=history_id :: history_id, claim_id→claim, author, status, notes, documents, timestamp:ts, created_at:ts, raw_json
notification [4] pk=notification_id :: notification_id, seller_id→seller, event_type, webhook_url, is_active:b, secret_token, retry_count:i, max_retries:i, last_attempted:ts, last_success:ts, raw_json
event_type [6] pk=event_type :: event_type, event_version, resource_name, description, created_at:ts, updated_at:ts, raw_json
subscription [5] pk=subscription_id :: subscription_id, partner_id, event_type→event_type, event_version, resource_name, status, event_url, auth_details:j, headers:j, created_at:ts, updated_at:ts, raw_json
subscription_history [5] pk=- :: subscription_id, partner_id, action, previous_status, new_status, previous_url, new_url, changed_by, change_reason, created_at:ts, raw_json
test_notification [3] pk=- :: partner_id, event_type, event_version, resource_name, event_url, auth_details:j, headers:j, test_status, response_code:i, response_message, response_time_ms:i, error_message, retry_count:i, created_at:ts, completed_at:ts, raw_json
report [5] pk=report_id :: report_id, seller_id→seller, report_type, report_status, report_name, parameters:j, file_url, file_size:i, requested_at:ts, generated_at:ts, expires_at:ts, raw_json:j
oauth_access_tokens [8] pk=id :: id, access_token, channel_type, service_name, scope, status, seller_id→seller, created_at:ts, last_used_at:ts, expires_at:ts
assortment_recommendations [7] pk=recommendation_id :: recommendation_id, seller_id→seller, recommendation_type, primary_variant_item_id, item_name, category, brand, gtin, upc, isbn, ean, product_type, price_currency, price_amount:n, demand_level, demand_score:n, expected_sales_increase:n, confidence_score:n, competitor_count:i, average_price:n, price_position, market_share:n, estimated_margin:n, revenue_opportunity:n, investment_required:n, risk_level, seasonality, volatility:n, recommendation_reason, algorithm_version, data_freshness, availability_status, shopping_trend, demand_month, potential_sales, potential_sales_rank, shopping_trends:j, demand_sales_trends:j, search_keywords:j, offer_count:i, free_shipping, rating:n, rating_count:i, has_variants:b, walmart_item_id, walmart_url, wfs_indicator:i, walmart_item_price_amount:n, walmart_item_price_currency, walmart_shipping_price_amount:n, walmart_shipping_price_currency, competitors_data:j, generated_at:ts, last_updated:ts, is_active:b
recommendation_variants [15] pk=variant_id :: variant_id, recommendation_id→assortment_recommendations, primary_variant_item_id, variant_item_id, variant_name, gtin, upc, size_attr, color_attr, style_attr, price_currency, price_amount:n, availability_status, inventory_level, last_restocked:ts, sales_velocity:n, conversion_rate:n, average_rating:n, review_count:i, return_rate:n, rank:i, total_competitors:i, price_advantage:n, created_at:ts, updated_at:ts, is_active:b
recommendation_trends [34] pk=trend_id :: trend_id, recommendation_id→assortment_recommendations, trend_period, period_date, trend_type, trend_year, trend_value:n, currency, is_forecast:b, average_price:n, price_min:n, price_max:n, created_at:ts, demand_score:n
recommendation_categorizations [12] pk=categorization_id :: categorization_id, seller_id→seller, categorization_type, name, recommendation_count:i, average_confidence:n, total_revenue_opportunity:n, average_margin:n, competition_level, growth_potential, market_size, growth_rate:n, seasonality_desc, entry_barriers, key_recommendation_1_id→assortment_recommendations, key_recommendation_1_name, key_recommendation_1_confidence:n, key_recommendation_2_id→assortment_recommendations, key_recommendation_2_name, key_recommendation_2_confidence:n, data_freshness, generated_at:ts
recommendation_rejections [6] pk=rejection_id :: rejection_id, seller_id→seller, recommendation_type, item_recommendation_id, item_name, rejection_status, rejection_codes:j, processed_by_algorithm:i, feedback_applied:i, rejection_timestamp:ts, custom_rejection_message
feed [9] pk=feed_id :: feed_id, feed_source, feed_type, partner_id, batch_id, file_name, items_received:i, items_succeeded:i, items_failed:i, items_processing:i, item_data_error_count:i, item_system_error_count:i, item_timeout_error_count:i, feed_status, feed_date:i, modified_dtm:i, channel_type, org_id, raw_json
feed_error [4] pk=- :: feed_id→feed, error_type, error_code, error_description, raw_json:j
item_ingestion_status [10] pk=id :: id:i++, feed_id→feed, mart_id:i, sku, wpid, item_id, ingestion_status, product_identifiers:j, raw_json, index:i
item_ingestion_error [4] pk=- :: item_status_id:i→item_ingestion_status, feed_id→feed, error_type, error_code, error_description, raw_json:j
insight_item [3] pk=id :: id:i++, product_id, seller_id→seller, item_id→item, sku, product_name, category, product_type, condition, brand, quality_score:n, offer_score:n, content_score:n, rating_review_score:n, competitive_price_score:n, shipping_score:n, transactibility_score:n, page_views:i, last_30_days_page_views:i, last_30_days_conversion_rate:n, gmv:n, wfs_enabled:b, is_customer_favorites:b, is_in_stock:b, is_fast_and_free_shipping:b, fast_shipping_regions_count:i, free_shipping_regions_count:i, fast_shipping_flag:b, free_shipping_flag:b, offer_issue_count:i, content_issue_count:i, post_purchase_issues, priority, image_url, updated_timestamp:ts, score_details:j, stats:j, quality_score_data:j, trends:j
seller_incentive [3] pk=partner_id :: partner_id, seller_id→seller, current_tier, eligible_tier, pro_seller_badge_enrolled_date:ts, next_refresh_date:ts, is_tier_override:b, tier_override, reason_codes:j, orders:n, active_days:n, on_time_delivery_rate:n, cancellation_rate:n, seller_response_rate:n, shipping_score:n, content_score:n, price_mb_score:n, orders_tier, active_days_tier, on_time_delivery_tier, cancellation_tier, seller_response_tier, shipping_tier, content_tier, price_mb_tier, criteria_metadata:j, criteria_tier:j, rewards:j
unpublished_item [5] pk=item_id :: item_id, seller_id→seller, sku, gtin, product_name, brand, product_type, condition, price_amount:n, price_currency, market_price_amount:n, market_price_currency, gmv_amount:i, gmv_currency, conversion_rate:i, customer_rating, page_views:i, publish_status, lifecycle_status, unpublish_reasons, market_trending, items_with_inventory:i, offer_start_date:d, offer_end_date:d, unpublished_date:d, market_price:j, price:j, gmv_amount_obj:j
unpublished_item_count [7] pk=- :: seller_id→seller, unpublished_reason_code, unpublished_count, unpublished_value, from_date:d
listing_quality_score [3] pk=seller_id :: seller_id, listing_quality:n, offer_score:n, content_score:n, rating_review_score:n, competitive_price_score:n, shipping_score:n, transactibility_score:n, defect_ratio:i, item_defect_count:i, view_trending_items:b, wfs_flag, score:j, post_purchase_quality:j
category_brand_count [6] pk=- :: seller_id→seller, count_type, name, count:i, view_trending_items:b, wfs_flag:b, has_issue:b, limit_used:i, offset_used:i, product_type:j
performance_metrics [34] pk=- :: seller_id→seller, metric_type, report_duration:i, shipping_method, cumulative_rate:n, cumulative_rate_trend, impacted_customer_count:i, impacted_customer_trend, performance_standard, performance_risk_level, updated_timestamp:ts, seller_accountable_drivers:j, non_accountable_drivers:j, payload:j, impacted_order_count:i, impacted_order_trend, recommended_rate:n, infraction_drivers:j, recommended_accuracy:n, gmv_loss:n, orders_impacted:i, orders_impacted_trend, recommendations:j, gmv_loss_trend
insight_content_issue [6] pk=- :: insight_item_id:i→insight_item, attribute_name, attribute_value, score:n, issue_count:i, is_editable:b, is_spec_attribute:b, issues:j
insight_offer_issue [5] pk=- :: insight_item_id:i→insight_item, issue_type, total_issue:i, issue_count:i, score:i, issue_title, issue_desc, price_amount:n, price_currency, competitor_price_amount:n, competitor_price_currency, walmart_shipping:n, competitor_shipping:n, competitor_url, asin, shipping_type, max_issue:i, issues:j
order_channel_details [3] pk=channel_id :: channel_id, partner_id, seller_id→seller, order_channel_name, box_catalog_type, shipping, return_address_id→address, active, seller_name, partial_fulfillment, mart_id, carrier_preferences, created_date:ts, modified_date:ts, raw_json
customer_fulfillment_order [3] pk=fulfillment_order_id :: fulfillment_order_id, seller_id→seller, order_channel_id→order_channel_details, seller_order_id, customer_order_no, order_placed_time:ts, order_status, order_type, customer_name, customer_phone, customer_email, needs_confirmation:b, partial_fulfillments:i, customer_first_name, customer_last_name, total_order_amount:n, currency_code, created_at:ts, updated_at:ts, raw_json
customer_fulfillment_order_line [4] pk=line_id :: line_id, fulfillment_order_id→customer_fulfillment_order, seller_line_id, sku, item_description, quantity:i, unit_of_measure, unit_price:n, total_price:n, shipping_method, fulfillment_type, ship_to_address_id→address, ship_to_contact_name, ship_to_contact_phone, ship_to_contact_email, ship_to_first_name, ship_to_last_name, line_status, last_modified:ts, created_at:ts, updated_at:ts, raw_json
inbound_order [8] pk=inbound_order_id :: inbound_order_id, seller_id→seller, fulfillment_center_id→fulfillment_center, return_address_id→address, order_status, expected_delivery_date:ts, updated_expected_delivery_date:ts, actual_delivery_date:ts, total_units:i, received_units:i, inventory_transfer_service, created_at:ts, updated_at:ts, raw_json:j
inbound_shipment [8] pk=shipment_id :: shipment_id, inbound_order_id→inbound_order, seller_id→seller, fulfillment_center_id→fulfillment_center, ship_to_address_id→address, shipment_status, carrier_name, tracking_numbers:j, shipment_units:i, received_units:i, expected_delivery_date:ts, updated_expected_delivery_date:ts, actual_delivery_date:ts, created_at:ts, updated_at:ts, raw_json
carrier_rate_quote [6] pk=quote_id :: quote_id, shipment_id→inbound_shipment, seller_id→seller, quote_type, carrier_id, carrier_name, estimated_delivery_date_time:ts, quote_creation_date:ts, currency, net_charge:n, discount_charge:n, total_billing_weight:n, transit_days, quote_status, effective_date:ts, expiry_date:ts, mode, created_at:ts, updated_at:ts, raw_json
quote_shipment_package [5] pk=package_id :: package_id, quote_id→carrier_rate_quote, package_sequence_number:i, weight:n, weight_uom, length:n, height:n, width:n, length_uom, package_type, no_of_packages:i, is_stackable:b, billing_weight:n, net_charge:n, created_at:ts, raw_json
inbound_shipment_item [12] pk=item_id :: item_id, shipment_id→inbound_shipment, product_id, product_type, sku, item_desc, item_qty:i, vendor_pack_qty:i, inner_pack_qty:i, received_qty:i, damaged_qty:i, fill_rate:n, expected_delivery_date:ts, updated_expected_delivery_date:ts, add_on_services:j, dimensions:j, item_weight_qty:n, non_sort_item:b, ship_node, created_at:ts, updated_at:ts, raw_json
customer_return_order [4] pk=return_order_id :: return_order_id, seller_return_order_id, seller_order_id, seller_id→seller, origin_system_order_id, channel_name, return_status, mart_id, bu_id, created_at:ts, updated_at:ts, raw_json
customer_return_order_line [4] pk=line_id :: line_id, return_order_id→customer_return_order, line_no, seller_order_id, return_reason, return_reason_desc, sku, quantity:i, unit_of_measure, image_url, fault_category, inspection_comments, disposition_code, created_at:ts, updated_at:ts, raw_json
return_line_quantity_info [4] pk=info_id :: info_id, return_line_id→customer_return_order_line, status, status_code:i, status_description, status_quantity:i, unit_of_measure, created_at:ts
return_tracking_status [6] pk=tracking_id :: tracking_id, return_line_id→customer_return_order_line, tracking_status, quantity:i, unit_of_measure, current_tracking_status_time:ts, created_at:ts
return_line_group [2] pk=group_id :: group_id, return_order_id→customer_return_order, group_no, label_image_url, carrier_name, tracking_no, tracking_url, ship_from_address_id→address, ship_to_address_id→address, created_at:ts, updated_at:ts, raw_json
return_group_lines [3] pk=group_line_id :: group_line_id, group_id→return_line_group, return_order_line_number:i, created_at:ts
order_line_quantity_info [4] pk=info_id :: info_id, line_id→customer_fulfillment_order_line, status, status_description, status_quantity:i, unit_of_measure, created_at:ts
customer_order_shipment [3] pk=shipment_id :: shipment_id, fulfillment_order_id→customer_fulfillment_order, shipment_status, status_description, purchase_order_id, scac, tracking_no, external_tracking_url, shipment_no, actual_shipment_date:ts, package_asn, carrier_description, carrier_service_code, package_id, last_modified:ts, created_at:ts, updated_at:ts, raw_json
customer_shipment_line [4] pk=shipment_line_id :: shipment_line_id, shipment_id→customer_order_shipment, shipment_line_no, fulfiller_line_id, quantity:i, unit_of_measure, created_at:ts
customer_shipment_date [6] pk=date_id :: date_id, shipment_id→customer_order_shipment, date_type_id, actual_date:ts, expected_date:ts, created_at:ts
hazmat_item [3] pk=hazmat_item_id :: hazmat_item_id, seller_id→seller, gtin, sku, product_name, category, sub_category, hazmat_status, primary_image, created_at:ts, updated_at:ts, errors:j, raw_json
performance_order_report [35] pk=- :: seller_id→seller, order_id, item_id, sku, product_name, report_type, report_duration:i, metric_impact, order_value:n, order_date:ts, cancellation_date:ts, issue_reason, issue_category, seller_accountable:i, cancellation_reason_code, tracking_number, carrier_code, expected_delivery_date:ts, actual_delivery_date:ts, delivery_status, delay_reason, shipping_method, refund_date:ts, refund_amount:n, refund_reason_code, return_reason_code
ship_node_inventory [10] pk=inventory_id :: inventory_id, sku, seller_id→seller, ship_node, input_qty_amount:i, input_qty_unit, avail_to_sell_qty_amount:i, avail_to_sell_qty_unit, reserved_qty_amount:i, reserved_qty_unit, inventory_available_date:d, last_updated:ts, service_type, status, raw_json
wfs_inventory [9] pk=wfs_inventory_id :: wfs_inventory_id, sku, seller_id→seller, gtin, item_name, item_id, offer_id, brand, item_condition, publishing_status, item_lifecycle, stock_status, available_units:i, inbound_units:i, onhand_units:i, inventory_review_units:i, inventory_movement_units:i, age_0_to_90_days:i, age_91_to_180_days:i, age_181_to_270_days:i, age_271_to_365_days:i, age_365_plus_days:i, sales_forecast_week_1_to_4:n, sales_forecast_week_5_to_8:n, sales_forecast_week_9_to_12:n, sell_through_rate:n, days_of_supply, suggested_units:i, surplus_units:i, first_in_stock_date:d, out_of_stock_date:d, modified_date:ts, ship_node_type, created_at:ts, updated_at:ts, raw_json
inventory_history [5] pk=history_id :: history_id, inventory_id→ship_node_inventory, sku, seller_id→seller, ship_node, change_type, old_available_qty:i, new_available_qty:i, old_reserved_qty:i, new_reserved_qty:i, change_reason, change_source, change_timestamp:ts, raw_json
lag_time [8] pk=- :: seller_id→seller, sku, fulfillment_lag_time:i, additional_attributes:j, feed_id, version, feed_date:d, raw_json:j, created_at:ts, updated_at:ts
report_request [7] pk=request_id :: request_id, seller_id→seller, request_status, request_submission_date:ts, report_type, report_version, src, report_generation_date:ts, payload:j, download_url, download_url_expiration_time:ts, created_at:ts, updated_at:ts, raw_json:j
report_schedule [5] pk=schedule_id :: schedule_id, seller_id→seller, request_submission_date:ts, report_type, report_version, report_summary, schedule_start_date:ts, next_scheduled_time:ts, frequency, repeats_every:i, hour:i, day_of_month:i, payload:j, created_at:ts, updated_at:ts, request_modified_time:ts, raw_json, day_of_week:i, month_of_year:i
orders [4] pk=order_id :: order_id, seller_id→seller, customer_id→customer, fulfillment_center_id→fulfillment_center, purchase_order_id, customer_order_id, customer_email_id, order_type, order_date:ts, buyer_id, mart, is_guest:b, payment_types:j, order_summary:j, ship_node_type, ship_node_name, ship_node_id, raw_json:j, created_at:ts, updated_at:ts
shipping_info [4] pk=order_id :: order_id, phone, estimated_delivery_date:ts, estimated_ship_date:ts, method_code, carrier_method_name, postal_address:j, created_at:ts, updated_at:ts
order_lines [4] pk=order_line_id :: order_line_id, order_id→orders, item_id→item, line_number, product_name, sku, condition, image_url, weight_value, weight_unit, quantity_amount, quantity_unit, status_date:ts, seller_order_id, created_at:ts, updated_at:ts
order_line_charges [7] pk=- :: order_line_id→order_lines, charge_type, charge_name, charge_amount:n, charge_currency, tax_name, tax_amount:n, tax_currency, created_at:ts
order_line_statuses [10] pk=- :: order_line_id→order_lines, status, status_amount, status_unit, tracking_info:j, created_at:ts
order_tracking [2] pk=- :: order_line_id→order_lines, tracking_number, tracking_url, carrier_name, method_code, ship_date_time:i, package_asn, return_center_address:j, created_at:ts, updated_at:ts
order_refunds [1] pk=refund_id :: order_line_id→order_lines, refund_id, refund_comments, is_full_refund:b, refund_charges:j, created_at:ts
gtin_exemption [3] pk=exemption_id :: exemption_id, seller_id→seller, submission_id, category, product_type, brand, exemption_status, submission_time:i, created_at:ts, updated_at:ts
product_spec [3] pk=spec_id :: spec_id, feed_type, version, product_type, schema_json:j, created_at:ts, updated_at:ts
taxonomy_category [2] pk=category_id :: category_id, category_name, description, version, feed_type, created_at:ts, updated_at:ts
taxonomy_product_type_group [2] pk=group_id :: group_id, category_id→taxonomy_category, group_name, description, created_at:ts, updated_at:ts
taxonomy_product_type [3] pk=product_type_id :: product_type_id, group_id→taxonomy_product_type_group, product_type_name, description, created_at:ts, updated_at:ts
taxonomy_department [2] pk=department_id :: department_id, group_id→taxonomy_product_type_group, department_name, department_number, created_at:ts, updated_at:ts
legacy_taxonomy_category [2] pk=category_id :: category_id, category_name, version, created_at:ts, updated_at:ts
legacy_taxonomy_subcategory [2] pk=subcategory_id :: subcategory_id, category_id→legacy_taxonomy_category, subcategory_name, subcategory_id_code, created_at:ts, updated_at:ts
walmart_catalog_item [10] pk=catalog_item_id :: catalog_item_id, item_id, title, brand, product_type, condition, is_marketplace_item, upc, gtin, search_keywords, price_amount, price_currency, customer_rating, images:j, description, properties, created_at:ts, updated_at:ts
payment_performance [4] pk=partner_id :: seller_id→seller, partner_id, refund_rate_seller_fault_7day:n, refund_rate_customer_fault_7day:n, ots_7day:n, otd_7day:n, vtr_7day:n, cancellation_seller_fault_7day:n, cancellation_customer_fault_7day:n, refund_rate_seller_fault_14day:n, refund_rate_customer_fault_14day:n, ots_14day:n, otd_14day:n, vtr_14day:n, cancellation_seller_fault_14day:n, cancellation_customer_fault_14day:n, refund_rate_seller_fault_30day:n, refund_rate_customer_fault_30day:n, ots_30day:n, otd_30day:n, vtr_30day:n, cancellation_seller_fault_30day:n, cancellation_customer_fault_30day:n, refund_rate_seller_fault_60day:n, refund_rate_customer_fault_60day:n, ots_60day:n, otd_60day:n, vtr_60day:n, cancellation_seller_fault_60day:n, cancellation_customer_fault_60day:n, refund_rate_seller_fault_90day:n, refund_rate_customer_fault_90day:n, ots_90day:n, otd_90day:n, vtr_90day:n, cancellation_seller_fault_90day:n, cancellation_customer_fault_90day:n, created_at:ts, updated_at:ts, raw_json:j
payment_statement [4] pk=partner_id :: seller_id→seller, partner_id, outstanding_mca_balance:n, store_front_url, seller_status, payment_status, tenure:i, opening_balance:n, order_activity:n, walmart_fulfillment_services:n, other_activities:n, reserve:n, paid_to_you:i, closing_balance:n, scheduled_settlement_date:d, payment_processor, settle_cycle, reserve_to_date:n, last_updated_date:d, hold_amt:n, hold_dates, transaction_details:j, created_at:ts, updated_at:ts, raw_json:j
recon_report_date [15] pk=- :: seller_id→seller, report_date:d, report_version, is_available:b, created_at:ts, updated_at:ts
recon_report [5] pk=id :: id:i++, seller_id→seller, report_date:d, report_version, filename, content_type, file_size:i, file_data, total_records:i, description, created_at:ts, updated_at:ts, json_data:j
recon_report_transaction [3] pk=- :: seller_id→seller, recon_report_id:i→recon_report, report_date:d, period_start_date, period_end_date, currency, transaction_type, total_payable, transaction_description, transaction_posted_timestamp, shipping_method, partner_item_name, customer_order_line, contract_category, product_tax_code, ship_to_zipcode, ship_to_city, ship_to_state, transaction_key, ship_qty, amount, partner_gtin, amount_type, fulfillment_type, customer_order_number, purchase_order_number, product_type, partner_item_id, purchase_order_line, created_at:ts, raw_json:j
entity_match [4] pk=seller_id :: seller_id, business_registration_number, name, country_of_incorporation, status, created_at:ts, updated_at:ts, raw_json:j
repricer_strategy [3] pk=id :: id:i++, strategy_collection_id, seller_id→seller, repricer_strategy_name, enabled:b, enable_repricer_for_promotion:b, restore_seller_price_without_target:b, enable_buybox_meet_external:b, compare_with_3p_offer_only:b, assigned_count:i, created_at:ts, updated_at:ts, raw_json:j
repricer_strategy_rule [3] pk=- :: strategy_id:i→repricer_strategy, strategy_type, adjustment_type, adjustment_value:n, created_at:ts, raw_json:j
repricer_item_assignment [3] pk=- :: strategy_id:i→repricer_strategy, seller_id→seller, sku, minimum_seller_allowed_price:n, maximum_seller_allowed_price:n, feed_id, created_at:ts, updated_at:ts, raw_json:j
price_incentive_item [3] pk=sku_id :: seller_id→seller, item_id, product_name, product_url, product_image_url, sku_id, current_price:n, target_price:n, shipping_price:n, incentive_type, base_referral_fee:n, reduced_referral_fee:n, enrollment_type, enrollment_date, incentive_status, inventory_count, start_date, expiration_date, incentive_id, created_at:ts, updated_at:ts, raw_json:j
pricing_insight [4] pk=- :: seller_id→seller, item_name, sku, current_price:n, buy_box_base_price:n, buy_box_total_price:n, buy_box_win_rate, competitor_price:n, comparison_price:n, fulfillment, inventory_count:i, gmv_30:n, in_demand:i, price_competitive:i, walmart_funded_status, created_at:ts, updated_at:ts, raw_json:j
walmart_funded_incentives_preference [3] pk=seller_id :: seller_id, auto_enroll_enabled:b, is_disabled:b, disabled_until:ts, created_at:ts, updated_at:ts, raw_json:j
cap_program [3] pk=seller_id,mart_id :: seller_id→seller, mart_id→mart, subsidy_enrolled:b, subsidy_preference:b, created_at:ts, updated_at:ts, raw_json:j
incentives_enrollment [3] pk=- :: seller_id→seller, sku, incentive_type, enrollment_status, referral_fee_incentive_enrollment, incentive_id, feed_id, target_price:n, base_referral_fee:n, reduced_referral_fee:n, enrollment_type, enrollment_date:ts, start_date:ts, expiration_date:ts, created_at:ts, updated_at:ts, raw_json:j, walmart_funded_incentives_enrollment
bulk_price_feed [2] pk=id :: id:i++, feed_id, seller_id→seller, feed_type, process_mode, mart→mart, selling_channel, version, locale, feed_date:ts, feed_status, items_received:i, items_succeeded:i, items_failed:i, created_at:ts, updated_at:ts, raw_json:j
bulk_price_item [3] pk=- :: feed_id_ref:i, sku, price_amount:n, price_currency, processing_status, created_at:ts, processed_at:ts, raw_json:j, msrp_amount:n
price_update [2] pk=id :: id:i++, seller_id→seller, sku, offer_id, replace_all, created_at:ts, updated_at:ts, raw_json:j
price_update_entry [2] pk=- :: price_update_id:i→price_update, current_price_type, current_price_amount:n, current_price_currency, created_at:ts, raw_json:j, effective_date:ts, expiration_date:ts, promo_id, process_mode, comparison_price_type, comparison_price_amount:n, comparison_price_currency, price_display_codes
promotional_price [3] pk=id :: id:i++, seller_id→seller, sku, offer_id, replace_all, created_at:ts, updated_at:ts, raw_json:j
promotional_price_entry [3] pk=- :: promotional_price_id:i→promotional_price, effective_date:ts, expiration_date:ts, promo_id, process_mode, current_price_type, current_price_amount:n, current_price_currency, comparison_price_type, comparison_price_amount:n, comparison_price_currency, price_display_codes, created_at:ts, raw_json:j
bulk_promotional_price_feed [2] pk=id :: id:i++, feed_id, seller_id→seller, feed_type, mart→mart, version, locale, feed_status, items_received:i, items_succeeded:i, items_failed:i, created_at:ts, updated_at:ts, raw_json:j
bulk_promotional_price_item [3] pk=- :: feed_id_ref:i, sku, price_amount:n, price_currency, promo_id, promotion_setting_action, promotion_type, promotion_price:n, promotion_start_datetime:ts, promotion_end_datetime:ts, processing_status, created_at:ts, processed_at:ts, raw_json:j, msrp_amount:n, promotion_placement
promotional_price_lookup [3] pk=- :: seller_id→seller, sku, offer_id, item_id→item, wpid, product_type, current_price_amount:n, current_price_currency, current_price_type, comparison_price_amount:n, comparison_price_currency, comparison_price_type, savings_amount:n, savings_percent:n, promo_id, effective_date:ts, expiration_date:ts, process_mode, is_clearance:b, is_rollback:b, is_reduced_price:b, is_strikethrough:b, created_at:ts, updated_at:ts, raw_json:j
shipment_quantity_recommendation [4] pk=- :: seller_id→seller, item_id→item, gtin, upc, vendor_sku, max_qty:i, suggested_qty:i, request_type, request_identifier, recommendation_status, recommendation_date:ts, created_at:ts, updated_at:ts, raw_json:j
recommendation_request [3] pk=id :: id:i++, request_id, seller_id→seller, request_type, gtins_count:i, skus_count:i, total_items_requested:i, items_found:i, items_not_found:i, response_status, processing_time_ms:i, request_timestamp:ts, response_timestamp:ts, request_json:j, response_json:j, error_code, error_message
recommendation_request_item [4] pk=- :: request_id_ref:i, requested_identifier, identifier_type, found:i, item_id→item, gtin, upc, vendor_sku, max_qty:i, suggested_qty:i, created_at:ts, raw_json:j, error_code, error_message
recommendation_history [3] pk=- :: seller_id→seller, item_id→item, gtin, vendor_sku, previous_max_qty:i, previous_suggested_qty:i, new_max_qty:i, new_suggested_qty:i, change_type, change_reason, percent_change_max:n, percent_change_suggested:n, change_timestamp:ts, effective_from:ts, effective_to, raw_json:j
return_orders [3] pk=return_order_id :: return_id, return_order_id, customer_order_id, seller_id→seller, customer_email_id, customer_first_name, customer_last_name, return_type, replacement_customer_order_id, return_order_date:ts, return_by_date:ts, refund_mode, total_refund_amount:n, total_refund_currency, return_channel_name, created_at:ts, updated_at:ts, raw_json:j
return_order_lines [3] pk=line_id :: line_id, return_order_id→return_orders, return_order_line_number:i, sales_order_line_number:i, seller_order_id, purchase_order_id, purchase_order_line_number:i, seller_id→seller, return_reason, return_description, exception_item_type, is_return_for_exception:b, sku, condition, product_name, item_weight_value:n, item_weight_unit, unit_price_amount:n, unit_price_currency, quantity_value:n, quantity_unit, cancellable_qty:i, refunded_qty:n, rechargeable_qty:n, return_expected_flag:b, is_fast_replacement:b, is_keep_it:b, last_item:i, refund_covered_by, status, status_time:ts, current_delivery_status, current_refund_status, created_at:ts, updated_at:ts, raw_json:j
return_item_overrides [3] pk=override_id :: override_id, seller_id→seller, sku, return_center_alias, is_keep_it, is_return_restricted, feed_id→feed, feed_date:ts, created_at:ts, updated_at:ts, raw_json:j
refund_requests [2] pk=refund_id :: refund_id, return_order_id→return_orders, customer_order_id, seller_id→seller, requested_at:ts, processed_at:ts, raw_json:j
refund_lines [2] pk=refund_line_id :: refund_line_id, refund_id→refund_requests, return_order_line_number:i, quantity_value:n, quantity_unit, created_at:ts
reviews_acceleration_categories [5] pk=category_id :: category_id, category_name, category_description, has_eligible_items:b, has_enrolled_items:b, has_complete_items:b, created_at:ts, updated_at:ts
reviews_acceleration_items [5] pk=rap_item_id :: rap_item_id, seller_id→seller, item_id→item, sku, item_name, item_priority:i, item_status, date_range, sales:i, impressions:i, current_page_views:i, current_reviews:i, reviews_collected:i, target_reviews:i, enrolled_date:ts, completed_date:ts, created_at:ts, updated_at:ts, raw_json:j
reviews_acceleration_item_categories [5] pk=item_category_id :: item_category_id, rap_item_id→reviews_acceleration_items, category_id→reviews_acceleration_categories, created_at:ts
reviews_acceleration_bulk_updates [3] pk=update_id :: update_id, seller_id→seller, status_action, items_requested:i, items_succeeded:i, items_failed:i, processing_status, requested_at:ts, processed_at:ts, raw_json:j
reviews_acceleration_bulk_update_items [4] pk=update_item_id :: update_item_id, update_id→reviews_acceleration_bulk_updates, item_id, sku, item_description, target_reviews:i, processing_status, created_at:ts, raw_json:j, error_code, error_description, error_category, error_severity
reviews_acceleration_filters [3] pk=filter_id :: filter_id, seller_id→seller, item_status, date_range, price_minimum:n, price_maximum:n, search_field, search_values:j, sort_field, sort_order, sort_priority:i, scroll_id, total_items_found:i, items_fetched:i, requested_at:ts, raw_json:j
reviews_acceleration_filter_categories [2] pk=filter_category_id :: filter_category_id, filter_id→reviews_acceleration_filters, category_name, created_at:ts
reviews_acceleration_category_requests [3] pk=request_id :: request_id, seller_id→seller, requested_statuses:j, categories_found:j, requested_at:ts, raw_json:j
account_level_settings [3] pk=id :: id, seller_id→seller, sunday_working:i, saturday_working:i, additional_days_off:j, created_at:ts, updated_at:ts
fulfillment_centers [4] pk=id :: id, seller_id→seller, ship_node, node_type, ship_node_name, status, time_zone, distributor_supported_services:j, custom_node_id, address_line1, address_line2, city, state, country, postal_code, shipping_details:j, calendar_day_configuration:j, created_at:ts, updated_at:ts
shipping_templates [5] pk=id :: id, seller_id→seller, name, type, rate_model_type, status, shipping_methods:j, created_at:ts, updated_at:ts
```

Overrides from `import.json` → `schema`:

```json
{
  "tables": {
    "feed_error": {
      "pk": []
    },
    "item_ingestion_error": {
      "pk": []
    },
    "test_notification": {
      "pk": []
    },
    "price_update_entry": {
      "pk": []
    },
    "promotional_price_entry": {
      "pk": []
    },
    "order_tracking": {
      "pk": []
    },
    "promotional_price_lookup": {
      "pk": []
    },
    "incentives_enrollment": {
      "pk": []
    },
    "repricer_strategy_rule": {
      "pk": []
    },
    "unpublished_item_count": {
      "pk": []
    },
    "bulk_promotional_price_item": {
      "pk": []
    },
    "customer_order_shipment": {
      "pk": "shipment_id"
    },
    "customer_return_order": {
      "pk": "return_order_id"
    }
  },
  "fks": {
    "price_update_entry.price_update_id": "price_update.id",
    "promotional_price_entry.promotional_price_id": "promotional_price.id",
    "repricer_strategy_rule.strategy_id": "repricer_strategy.id"
  },
  "no_fk": [
    "item.upc",
    "insight_item.sku",
    "unpublished_item.unpublish_reasons",
    "shipping_info.method_code",
    "promotional_price_entry.promo_id",
    "promotional_price_lookup.promo_id",
    "shipment_quantity_recommendation.upc",
    "recommendation_request_item.upc",
    "return_order_lines.sku",
    "return_order_lines.purchase_order_id",
    "incentives_enrollment.sku",
    "return_item_overrides.sku",
    "customer_return_order.origin_system_order_id",
    "claim.fulfiller_line_id",
    "inbound_shipment_item.ship_node",
    "orders.ship_node_id",
    "test_notification.event_type",
    "subscription_history.subscription_id"
  ],
  "extra_sql": "-- Columns and tables added for state that the tools must keep and the exported data has no place for.\n-- The added tables start empty and the added columns start NULL; nothing in them is seed data.\n\n-- Advertising campaigns: the bidding settings of a campaign and the SKUs advertised in it.\nALTER TABLE \"advertising_campaign\" ADD COLUMN \"bidding_strategy_type\" TEXT;\nALTER TABLE \"advertising_campaign\" ADD COLUMN \"target_roas\" REAL;\nCREATE TABLE \"advertising_campaign_item\" (\n    \"campaign_id\" TEXT NOT NULL REFERENCES \"advertising_campaign\"(\"campaign_id\"),\n    \"sku\" TEXT NOT NULL,\n    \"added_at\" TIMESTAMP,\n    PRIMARY KEY (\"campaign_id\", \"sku\")\n);\n\n-- Carrier rate quotes: where the freight is picked up, the pickup appointment, the booking, when the quote\n-- was confirmed, and whether its charge was worked out by the tools (true) or came with the data (NULL).\nALTER TABLE \"carrier_rate_quote\" ADD COLUMN \"origin_location\" JSON;\nALTER TABLE \"carrier_rate_quote\" ADD COLUMN \"pickup_schedule\" JSON;\nALTER TABLE \"carrier_rate_quote\" ADD COLUMN \"booking_details\" JSON;\nALTER TABLE \"carrier_rate_quote\" ADD COLUMN \"confirmed_at\" TIMESTAMP;\nALTER TABLE \"carrier_rate_quote\" ADD COLUMN \"is_estimate\" BOOLEAN;\n\n-- Labels requested for an inbound shipment (receiving labels and carrier labels). No file exists.\nCREATE TABLE \"inbound_shipment_label\" (\n    \"label_id\" TEXT PRIMARY KEY,\n    \"shipment_id\" TEXT NOT NULL REFERENCES \"inbound_shipment\"(\"shipment_id\"),\n    \"seller_id\" TEXT,\n    \"label_type\" TEXT,\n    \"label_size\" TEXT,\n    \"label_format\" TEXT,\n    \"load_types\" JSON,\n    \"ship_date\" DATE,\n    \"quote_id\" TEXT,\n    \"label_status\" TEXT,\n    \"requested_at\" TIMESTAMP\n);\n\n-- Which shipping template a SKU uses at a ship node (SKU_TEMPLATE_MAP feeds, get_item_associations).\nCREATE TABLE \"item_shipping_template\" (\n    \"seller_id\" TEXT NOT NULL,\n    \"sku\" TEXT NOT NULL,\n    \"ship_node\" TEXT NOT NULL,\n    \"template_id\" TEXT,\n    \"created_at\" TIMESTAMP,\n    \"updated_at\" TIMESTAMP,\n    PRIMARY KEY (\"seller_id\", \"sku\", \"ship_node\")\n);\n\n-- Why an order line was cancelled (cancel_order_lines).\nALTER TABLE \"order_line_statuses\" ADD COLUMN \"cancellation_reason\" TEXT;\n\n-- Whether an item ships by a manual template or by the simplified shipping settings, and the simplified\n-- settings a fulfilment centre overrides the account settings with.\nALTER TABLE \"item\" ADD COLUMN \"shipping_configuration\" TEXT;\nALTER TABLE \"fulfillment_centers\" ADD COLUMN \"simplified_shipping_settings\" JSON;\n"
}
```

## Notes

- table subscription_history: no primary key could be identified
- table test_notification: no primary key could be identified
- table feed_error: no primary key could be identified
- table item_ingestion_error: no primary key could be identified
- table unpublished_item_count: no primary key could be identified
- table category_brand_count: no primary key could be identified
- table performance_metrics: no primary key could be identified
- table insight_content_issue: no primary key could be identified
- table insight_offer_issue: no primary key could be identified
- table performance_order_report: no primary key could be identified
- table lag_time: no primary key could be identified
- table order_line_charges: no primary key could be identified
- table order_line_statuses: no primary key could be identified
- table order_tracking: no primary key could be identified
- table recon_report_date: no primary key could be identified
- table recon_report_transaction: no primary key could be identified
- table repricer_strategy_rule: no primary key could be identified
- table repricer_item_assignment: no primary key could be identified
- table pricing_insight: no primary key could be identified
- table incentives_enrollment: no primary key could be identified
- table bulk_price_item: no primary key could be identified
- table price_update_entry: no primary key could be identified
- table promotional_price_entry: no primary key could be identified
- table bulk_promotional_price_item: no primary key could be identified
- table promotional_price_lookup: no primary key could be identified
- table shipment_quantity_recommendation: no primary key could be identified
- table recommendation_request_item: no primary key could be identified
- table recommendation_history: no primary key could be identified

## Tools

| Tool | How | What it does |
|---|---|---|
| `acknowledge_orders` | handler | handler acknowledge_orders |
| `all_feed_statuses` | handler | handler all_feed_statuses |
| `all_items` | handler | handler all_items |
| `all_orders` | handler | handler all_orders |
| `all_released_orders` | handler | handler all_released_orders |
| `all_subscriptions` | handler | handler all_subscriptions |
| `an_item` | handler | handler an_item |
| `an_order` | handler | handler an_order |
| `assign_unassign_items_to_from_repricer_strategy` | handler | handler assign_unassign_items_to_from_repricer_strategy |
| `available_recon_report_dates` | handler | handler available_recon_report_dates |
| `available_recon_report_dates_legacy` | handler | handler available_recon_report_dates_legacy |
| `bulk_item_inventory_update` | handler | handler bulk_item_inventory_update |
| `bulk_item_migration_for_simplified_shipping_configuration` | handler | handler bulk_item_migration_for_simplified_shipping_configuration |
| `bulk_item_setup_multiple` | handler | handler bulk_item_setup_multiple |
| `bulk_update_item_status` | handler | handler bulk_update_item_status |
| `cancel_booking_new` | handler | handler cancel_booking_new |
| `cancel_carrier_rate_quote` | handler | handler cancel_carrier_rate_quote |
| `cancel_customer_order` | handler | handler cancel_customer_order |
| `cancel_customer_return_order` | handler | handler cancel_customer_return_order |
| `cancel_inbound_shipment` | handler | handler cancel_inbound_shipment |
| `cancel_order_lines` | handler | handler cancel_order_lines |
| `cancellations_performance_metrics` | handler | handler cancellations_performance_metrics |
| `catalog_search` | handler | handler catalog_search |
| `check_eligibility_of_items` | handler | handler check_eligibility_of_items |
| `confirm_carrier_rate_quote` | handler | handler confirm_carrier_rate_quote |
| `convert_items_for_wfs` | handler | handler convert_items_for_wfs |
| `create_a_new_campaign` | handler | handler create_a_new_campaign |
| `create_account_level_settings` | handler | handler create_account_level_settings |
| `create_booking_new` | handler | handler create_booking_new |
| `create_carrier_rate_quote` | handler | handler create_carrier_rate_quote |
| `create_carrier_rate_quote_new` | handler | handler create_carrier_rate_quote_new |
| `create_customer_order` | handler | handler create_customer_order |
| `create_customer_return_order` | handler | handler create_customer_return_order |
| `create_fulfillment_center` | handler | handler create_fulfillment_center |
| `create_inbound_shipment` | handler | handler create_inbound_shipment |
| `create_inbound_shipment_label` | handler | handler create_inbound_shipment_label |
| `create_inbound_shipment_label_deprecated` | handler | handler create_inbound_shipment_label_deprecated |
| `create_mcs_sales_channel_details` | handler | handler create_mcs_sales_channel_details |
| `create_report_request` | handler | handler create_report_request |
| `create_report_schedule` | handler | handler create_report_schedule |
| `create_repricer_strategy` | handler | handler create_repricer_strategy |
| `create_shipping_templates` | handler | handler create_shipping_templates |
| `create_subscription` | handler | handler create_subscription |
| `delete_an_existing_campaign` | handler | handler delete_an_existing_campaign |
| `delete_report_schedule` | handler | handler delete_report_schedule |
| `delete_repricer_strategy` | handler | handler delete_repricer_strategy |
| `delete_subscription` | handler | handler delete_subscription |
| `dispute_status` | handler | handler dispute_status |
| `dispute_submission` | handler | handler dispute_submission |
| `download_claim_documents` | handler | handler download_claim_documents |
| `download_label_new` | handler | handler download_label_new |
| `download_report_url` | handler | handler download_report_url |
| `entity_match` | handler | handler entity_match |
| `event_types` | handler | handler event_types |
| `feed_item_status` | handler | handler feed_item_status |
| `fetch_delivery_promise_details` | handler | handler fetch_delivery_promise_details |
| `fetch_inbound_preview` | handler | handler fetch_inbound_preview |
| `generate_label_new` | handler | handler generate_label_new |
| `get_account_level_settings` | handler | handler get_account_level_settings |
| `get_all_claims` | handler | handler get_all_claims |
| `get_all_report_requests` | handler | handler get_all_report_requests |
| `get_all_report_schedules` | handler | handler get_all_report_schedules |
| `get_billing_history` | handler | handler get_billing_history |
| `get_booking_new` | handler | handler get_booking_new |
| `get_campaign_details` | handler | handler get_campaign_details |
| `get_campaign_level_performance_data` | handler | handler get_campaign_level_performance_data |
| `get_cancelled_orders_report_in_microsoft_xlsx_format` | handler | handler get_cancelled_orders_report_in_microsoft_xlsx_format |
| `get_carrier_method_accuracy_report_xlsx` | handler | handler get_carrier_method_accuracy_report_xlsx |
| `get_carrier_rate_quote` | handler | handler get_carrier_rate_quote |
| `get_carrier_rate_quote_new` | handler | handler get_carrier_rate_quote_new |
| `get_categories` | handler | handler get_categories |
| `get_categorization` | handler | handler get_categorization |
| `get_claim_details` | handler | handler get_claim_details |
| `get_claim_history` | handler | handler get_claim_history |
| `get_customer_return_orders_status` | handler | handler get_customer_return_orders_status |
| `get_feed_error_report` | handler | handler get_feed_error_report |
| `get_fulfillment_orders_status` | handler | handler get_fulfillment_orders_status |
| `get_inbound_shipment_errors` | handler | handler get_inbound_shipment_errors |
| `get_inbound_shipment_items` | handler | handler get_inbound_shipment_items |
| `get_inventory_log_for_a_wfs_item` | handler | handler get_inventory_log_for_a_wfs_item |
| `get_item_associations` | handler | handler get_item_associations |
| `get_item_count_by_groups` | handler | handler get_item_count_by_groups |
| `get_item_level_performance_data` | handler | handler get_item_level_performance_data |
| `get_items_count_by_status` | handler | handler get_items_count_by_status |
| `get_mcs_sales_channel_details` | handler | handler get_mcs_sales_channel_details |
| `get_on_time_delivery_orders_report_in_microsoft_xlsx_format` | handler | handler get_on_time_delivery_orders_report_in_microsoft_xlsx_format |
| `get_on_time_shipment_rate_report_xlsx` | handler | handler get_on_time_shipment_rate_report_xlsx |
| `get_pickup_seller_schedule_new` | handler | handler get_pickup_seller_schedule_new |
| `get_pricing_insights` | handler | handler get_pricing_insights |
| `get_rap_post_purchase_items` | handler | handler get_rap_post_purchase_items |
| `get_recommendation_trends` | handler | handler get_recommendation_trends |
| `get_recommendations` | handler | handler get_recommendations |
| `get_refunded_orders_report_in_microsoft_xlsx_format` | handler | handler get_refunded_orders_report_in_microsoft_xlsx_format |
| `get_returns` | handler | handler get_returns |
| `get_seller_response_rate_orders_in_microsoft_xlsx_format` | handler | handler get_seller_response_rate_orders_in_microsoft_xlsx_format |
| `get_ship_from_location_accuracy_metrics` | handler | handler get_ship_from_location_accuracy_metrics |
| `get_ship_from_location_accuracy_report_xlsx` | handler | handler get_ship_from_location_accuracy_report_xlsx |
| `get_shipment_tracking_new` | handler | handler get_shipment_tracking_new |
| `get_shipments` | handler | handler get_shipments |
| `get_shipping_estimates` | handler | handler get_shipping_estimates |
| `get_shipping_template_details` | handler | handler get_shipping_template_details |
| `get_single_report_schedules` | handler | handler get_single_report_schedules |
| `get_spec` | handler | handler get_spec |
| `get_top_recommended_items_from_your_catalog` | handler | handler get_top_recommended_items_from_your_catalog |
| `get_valid_tracking_orders_report_in_microsoft_xlsx_format` | handler | handler get_valid_tracking_orders_report_in_microsoft_xlsx_format |
| `get_variants` | handler | handler get_variants |
| `get_wfs_inventory_health_report` | handler | handler get_wfs_inventory_health_report |
| `get_wfs_inventory_reconciliation_report` | handler | handler get_wfs_inventory_reconciliation_report |
| `gtin_exemption_status` | handler | handler gtin_exemption_status |
| `hazmat_items_on_hold` | handler | handler hazmat_items_on_hold |
| `inventory` | handler | handler inventory |
| `issue_refund` | handler | handler issue_refund |
| `item_count_with_listing_quality_issues` | handler | handler item_count_with_listing_quality_issues |
| `item_listing_quality_details` | handler | handler item_listing_quality_details |
| `item_search` | handler | handler item_search |
| `lag_time` | handler | handler lag_time |
| `multiple_item_inventory_for_all_ship_nodes` | handler | handler multiple_item_inventory_for_all_ship_nodes |
| `on_time_delivery_performance_metrics` | handler | handler on_time_delivery_performance_metrics |
| `payment_statement_report` | handler | handler payment_statement_report |
| `performance_report` | handler | handler performance_report |
| `print_bill_of_lading_bol_new` | handler | handler print_bill_of_lading_bol_new |
| `print_carrier_label` | handler | handler print_carrier_label |
| `pro_seller_tier_and_rewards_status` | handler | handler pro_seller_tier_and_rewards_status |
| `promotional_prices` | handler | handler promotional_prices |
| `recommended_shipment_quantity` | handler | handler recommended_shipment_quantity |
| `recon_report` | handler | handler recon_report |
| `recon_report_json` | handler | handler recon_report_json |
| `recon_report_legacy` | handler | handler recon_report_legacy |
| `refund_order_lines` | handler | handler refund_order_lines |
| `refund_performance_metrics` | handler | handler refund_performance_metrics |
| `reject_recommendations` | handler | handler reject_recommendations |
| `report_request_status` | handler | handler report_request_status |
| `retire_an_item` | handler | handler retire_an_item |
| `retrieve_price_incentives_data` | handler | handler retrieve_price_incentives_data |
| `retrieve_repricer_strategy_details` | handler | handler retrieve_repricer_strategy_details |
| `seller_listing_quality_score` | handler | handler seller_listing_quality_score |
| `seller_response_rate_performance_metrics` | handler | handler seller_response_rate_performance_metrics |
| `set_up_cap_sku_all_legacy` | handler | handler set_up_cap_sku_all_legacy |
| `ship_order_lines` | handler | handler ship_order_lines |
| `simplified_shipping_settings_metrics_carrier_method_accuracy` | handler | handler simplified_shipping_settings_metrics_carrier_method_accuracy |
| `simplified_shipping_settings_metrics_on_time_shipment_rate` | handler | handler simplified_shipping_settings_metrics_on_time_shipment_rate |
| `single_item_inventory_by_ship_node` | handler | handler single_item_inventory_by_ship_node |
| `stop_a_running_campaign` | handler | handler stop_a_running_campaign |
| `submit_a_claim` | handler | handler submit_a_claim |
| `submit_additional_information` | handler | handler submit_additional_information |
| `taxonomy` | handler | handler taxonomy |
| `test_notification` | handler | handler test_notification |
| `token_api` | handler | handler token_api |
| `token_detail` | handler | handler token_detail |
| `unpublished_item_counts` | handler | handler unpublished_item_counts |
| `unpublished_items` | handler | handler unpublished_items |
| `update_a_promotional_price` | handler | handler update_a_promotional_price |
| `update_an_existing_campaign` | handler | handler update_an_existing_campaign |
| `update_bulk_prices_legacy` | handler | handler update_bulk_prices_legacy |
| `update_bulk_promotional_price_new_flow` | handler | handler update_bulk_promotional_price_new_flow |
| `update_fc_level_simplified_shipping_settings` | handler | handler update_fc_level_simplified_shipping_settings |
| `update_inventory` | handler | handler update_inventory |
| `update_item_inventory_per_ship_node` | handler | handler update_item_inventory_per_ship_node |
| `update_lag_time` | handler | handler update_lag_time |
| `update_mcs_sales_channel_details` | handler | handler update_mcs_sales_channel_details |
| `update_pickup_scheduling_new` | handler | handler update_pickup_scheduling_new |
| `update_pricing_for_a_single_item` | handler | handler update_pricing_for_a_single_item |
| `update_pricing_for_multiple_items_in_bulk_new` | handler | handler update_pricing_for_multiple_items_in_bulk_new |
| `update_reduced_referral_fee_incentives_enrollment` | handler | handler update_reduced_referral_fee_incentives_enrollment |
| `update_report_schedule` | handler | handler update_report_schedule |
| `update_repricer_strategy` | handler | handler update_repricer_strategy |
| `update_shipment_quantities` | handler | handler update_shipment_quantities |
| `update_shipment_tracking` | handler | handler update_shipment_tracking |
| `update_subscription` | handler | handler update_subscription |
| `update_walmart_funded_incentives_enrollment_for_all_items` | handler | handler update_walmart_funded_incentives_enrollment_for_all_items |
| `update_walmart_funded_incentives_enrollment_for_specific_items` | handler | handler update_walmart_funded_incentives_enrollment_for_specific_items |
| `updates_bulk_promotional_prices` | handler | handler updates_bulk_promotional_prices |
| `valid_tracking_rate_performance_metrics` | handler | handler valid_tracking_rate_performance_metrics |
| `wfs_inventory_legacy` | handler | handler wfs_inventory_legacy |
| `wfs_inventory_new` | handler | handler wfs_inventory_new |
