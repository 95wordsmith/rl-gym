-- Database Seed Data for: paypal_v4_db
-- Database ID: db_1773823625139_8fp7lqivz
-- MCP Server: paypal_v4
-- Created: 2026-03-18 08:47:17.008384+00:00
-- Description: No description provided
-- NOTE: This is the stored seed SQL (deterministic starting state).

-- ============================================
-- SEED DATA (SQL Statements)
-- ============================================

-- PayPal Clone Complete Sample Data
-- Generated from all module seed data
-- Total tables: 39
-- Total records: 287
--

-- PayPal OAuth2 Clients - Realistic Production Data
-- These represent actual integration types: e-commerce platforms, POS systems, ERPs

INSERT INTO oauth_applications (id, client_id, client_secret, application_name, environment, status, created_at, updated_at) VALUES ('prod-client-001', 'AYSq3RDGsmBLJE-otTkBtM-jBRd1TCQwFf9RGfwddNXWz0uFU9ztymylOhRS', 'EGnHDxD_qRPdaLdZz8iKoH3jTWU6evr6dtChHPQObm0R8zkrDOFHaZgOvhBI', 'ShopifyCommerce Pro', 'sandbox', 'active', '2023-01-15T10:30:00', '2024-12-01T14:22:30');
INSERT INTO oauth_applications (id, client_id, client_secret, application_name, environment, status, created_at, updated_at) VALUES ('prod-client-002', 'AWlMGZwpQPgFqF9DQKA-WU9Hz3M6UBnWvJT7e5mXwJRqmTpKpXP1Q8HNJPzB', 'ECLxeTqKfhMpWZyVhEPvqJbSFzxVfscmKQqYMtoNMU9Q1Jm8doxQpB2W1t6X', 'WooCommerce Gateway', 'sandbox', 'active', '2023-03-22T08:15:00', '2024-11-28T16:45:12');
INSERT INTO oauth_applications (id, client_id, client_secret, application_name, environment, status, created_at, updated_at) VALUES ('prod-client-003', 'AbN0UBpSLZ4pcBaG0sYNW9T6jz2P8eXpCw3rKJbRXMqGxPc1IvUCr1M4dQWE', 'EJKFPCqF8mmKq2Dk6NM7rQ1RbJXDhLs9qatOYPu4ZLMN1pFKdTXVGuBxW3Pq', 'Salesforce Commerce Cloud', 'sandbox', 'active', '2022-11-05T14:20:00', '2024-12-10T09:30:45');
INSERT INTO oauth_applications (id, client_id, client_secret, application_name, environment, status, created_at, updated_at) VALUES ('prod-client-004', 'AcKYLZwAH5QUxBKn6N8QMhzFRTfcqKJBQ1XZyMqK2P5gKxP2dTVLmN3RSTUV', 'EDsVWfQRKLMN8pQr3TUVWxYZ1aBcDeFgHjKmNpQrStUvWxYz2AbCdEfGhJkM', 'Square Point of Sale Bridge', 'sandbox', 'active', '2023-06-18T11:45:00', '2024-12-05T13:15:20');
INSERT INTO oauth_applications (id, client_id, client_secret, application_name, environment, status, created_at, updated_at) VALUES ('prod-client-005', 'ATxAHKmGFpQ8RJbN7P9SXUzBcDeF2HkMqNpRsT3VWyA4CeGjKmNqStUwX5Za', 'EPrStUvWxYz1AbCdEfGhJkLmNpQrStUvWxYz2AbCdEfGhJkMnPqRsTuVwXyZ', 'BigCommerce PayPal Express', 'sandbox', 'active', '2023-02-28T09:10:00', '2024-11-20T15:55:18');
INSERT INTO oauth_applications (id, client_id, client_secret, application_name, environment, status, created_at, updated_at) VALUES ('sandbox-client-001', 'AS7Zq4SFGnPMNqRt8VXa1BcDfGjLpQsTwYaBdEgHkMnQrUvXyZ2CeFhJmOpR', 'ENqStVwXyZ3BcDfGhKlMnPqSuVwXz1AbCeFgHjKmNpRsTuVwXyZ2AbDeFgHj', 'Development Sandbox - TechStartup Inc', 'sandbox', 'active', '2024-10-01T12:00:00', '2024-12-12T10:30:00');
INSERT INTO oauth_applications (id, client_id, client_secret, application_name, environment, status, created_at, updated_at) VALUES ('prod-client-006', 'AQmNpRsTuVwXyZ1AbCdEfGhJkLmOpQrStUvWxYz2BcDeFgHjKmNpQrStUvWx', 'EFgHjKmNpQrStUvWxYz2AbCdEfGhJkLmNpQrStUvWxYz1AbCdEfGhJkMnOpQ', 'Magento 2 Payment Module', 'sandbox', 'active', '2022-08-14T16:25:00', '2024-12-08T11:40:30');
INSERT INTO oauth_applications (id, client_id, client_secret, application_name, environment, status, created_at, updated_at) VALUES ('prod-client-007', 'ARsTuVwXyZ2AbCdEfGhJkLmNpQrStUvWxYz3BcDeFgHjKmOpQrStUvWxYz4A', 'EGhJkLmNpQrStUvWxYz2AbCdEfGhJkMnOpQrStUvWxYz1AbCdEfGhJkLmNpQ', 'Oracle NetSuite Integration', 'sandbox', 'active', '2023-04-07T13:50:00', '2024-12-11T08:25:15');
INSERT INTO oauth_applications (id, client_id, client_secret, application_name, environment, status, created_at, updated_at) VALUES ('prod-client-008', 'AStUvWxYz1AbCdEfGhJkLmNpQrStUvWxYz2BcDeFgHjKmOpQrStUvWxYz3AbC', 'EHjKmNpQrStUvWxYz2AbCdEfGhJkLmOpQrStUvWxYz1AbCdEfGhJkMnPqRsT', 'SAP Commerce Cloud Connector', 'sandbox', 'active', '2023-07-21T10:15:00', '2024-12-09T14:50:25');
INSERT INTO oauth_applications (id, client_id, client_secret, application_name, environment, status, created_at, updated_at) VALUES ('inactive-client-001', 'ATuVwXyZ2AbCdEfGhJkLmNpQrStUvWxYz3BcDeFgHjKmOpQrStUvWxYz4AbCd', 'EJkLmNpQrStUvWxYz2AbCdEfGhJkMnOpQrStUvWxYz1AbCdEfGhJkLmNpQrS', 'Legacy System - Deprecated', 'sandbox', 'inactive', '2021-05-10T08:30:00', '2024-06-15T12:00:00');

-- Total OAuth2 Clients: 10
-- Active Clients: 9
-- Inactive Clients: 1
-- OAuth Access Tokens - Test Data for Multiple Client Scenarios
-- Each token represents different permissions and test scenarios

INSERT INTO oauth_access_tokens (id, application_id, user_id, access_token, token_type, scope, expires_in, expires_at, app_id, nonce, status, created_at, tenant_id) VALUES ('TOK-SUPER-ADMIN-ALL-SCOPES', 'prod-client-001', 'user-001', 'A21AAAdminnAe83WydnDmbMZYH0T00aeUObmB_WPRCGHIJKLMNOPQRSTUVWXYZ0123456789-_abcdefghijklmnopqrstuvwxyzABCDEFG', 'Bearer', 'https://uri.paypal.com/services/payments/payment/authcapture https://uri.paypal.com/services/payments/refund https://uri.paypal.com/services/payments/payment https://uri.paypal.com/services/payments/realtimepayment https://uri.paypal.com/services/payments/referenced-payouts https://uri.paypal.com/services/invoicing https://uri.paypal.com/services/invoicing/invoices https://uri.paypal.com/services/invoicing/invoices/read https://uri.paypal.com/services/invoicing/invoices/readwrite https://uri.paypal.com/services/invoicing https://uri.paypal.com/services/payments/refund https://uri.paypal.com/services/vault/payment-tokens/create https://uri.paypal.com/services/vault/payment-tokens/delete https://uri.paypal.com/services/vault/payment-tokens/read https://uri.paypal.com/services/vault/payment-tokens/readwrite https://uri.paypal.com/services/subscriptions https://uri.paypal.com/services/billing/subscriptions https://uri.paypal.com/services/billing/plans https://uri.paypal.com/services/recurring-payments https://uri.paypal.com/services/reporting/balances/read https://uri.paypal.com/services/reporting/search/read https://uri.paypal.com/services/reporting/transactions https://uri.paypal.com/services/applications/webhooks https://uri.paypal.com/services/webhooks/notifications/read https://uri.paypal.com/services/webhooks/notifications/write https://uri.paypal.com/services/disputes/read-buyer https://uri.paypal.com/services/disputes/read-seller https://uri.paypal.com/services/disputes/update-buyer https://uri.paypal.com/services/disputes/update-seller https://uri.paypal.com/services/shipping/trackers/read https://uri.paypal.com/services/shipping/trackers/readwrite https://uri.paypal.com/services/payment-experience/web-profiles https://uri.paypal.com/services/express-checkout https://uri.paypal.com/services/catalog https://uri.paypal.com/services/pos/merchant https://uri.paypal.com/services/risk/raas/transaction-context https://uri.paypal.com/payments/payouts https://uri.paypal.com/services/vault/setup-tokens https://uri.paypal.com/services/customer/partner-referrals openid email profile', 604800, '2026-03-25T08:46:50.100538', 'APP-ADMIN00000000001', 'nonce_277901324ccf925837d39f85cc2a3277', 'active', '2026-03-18T08:46:50.102337', 'tenant_admin_000');
INSERT INTO oauth_access_tokens (id, application_id, user_id, access_token, token_type, scope, expires_in, expires_at, app_id, nonce, status, created_at, tenant_id) VALUES ('TOK-TEST-ALL-PERMISSIONS', 'prod-client-003', 'user-001', 'TEST_TOKEN_ALL_PERMISSIONS_2024', 'Bearer', 'https://uri.paypal.com/services/payments/payment/authcapture https://uri.paypal.com/services/payments/refund https://uri.paypal.com/services/payments/payment https://uri.paypal.com/services/payments/realtimepayment https://uri.paypal.com/services/payments/referenced-payouts https://uri.paypal.com/services/invoicing https://uri.paypal.com/services/invoicing/invoices https://uri.paypal.com/services/invoicing/invoices/read https://uri.paypal.com/services/invoicing/invoices/readwrite https://uri.paypal.com/services/vault/payment-tokens/create https://uri.paypal.com/services/vault/payment-tokens/delete https://uri.paypal.com/services/vault/payment-tokens/read https://uri.paypal.com/services/vault/payment-tokens/readwrite https://uri.paypal.com/services/vault/setup-tokens https://uri.paypal.com/services/subscriptions https://uri.paypal.com/services/billing/subscriptions https://uri.paypal.com/services/billing/plans https://uri.paypal.com/services/recurring-payments https://uri.paypal.com/services/reporting/balances/read https://uri.paypal.com/services/reporting/search/read https://uri.paypal.com/services/reporting/transactions https://uri.paypal.com/services/applications/webhooks https://uri.paypal.com/services/webhooks/notifications/read https://uri.paypal.com/services/webhooks/notifications/write https://uri.paypal.com/services/disputes/read-buyer https://uri.paypal.com/services/disputes/read-seller https://uri.paypal.com/services/disputes/update-buyer https://uri.paypal.com/services/disputes/update-seller https://uri.paypal.com/services/shipping/trackers/read https://uri.paypal.com/services/shipping/trackers/readwrite https://uri.paypal.com/services/payment-experience/web-profiles https://uri.paypal.com/services/express-checkout https://uri.paypal.com/services/catalog https://uri.paypal.com/services/pos/merchant https://uri.paypal.com/services/risk/raas/transaction-context https://uri.paypal.com/payments/payouts https://uri.paypal.com/services/orders openid email profile', 2592000, '2026-04-17T08:46:50.102356', 'APP-TEST-ALL-PERMS', 'nonce_1dc48e1e1ba741a11f527c51c3abd095', 'active', '2026-03-18T08:46:50.102387', 'tenant_test_all');
INSERT INTO oauth_access_tokens (id, application_id, user_id, access_token, token_type, scope, expires_in, expires_at, app_id, nonce, status, created_at, tenant_id) VALUES ('TOK-SHOPIFY-FULL-ACCESS', 'prod-client-001', 'user-002', 'A21AAKjyk5kdZBNs0H4pYgOFrvJ0rxnqDGaI8GOGHIJKLMNOPQRSTUVWXYZ0123456789-_abcdefghijklmnopqrstuvwxyzABCDEFG', 'Bearer', 'https://uri.paypal.com/services/invoicing https://uri.paypal.com/services/vault/payment-tokens/readwrite https://uri.paypal.com/services/payments/payment/authcapture https://uri.paypal.com/services/payments/refund https://uri.paypal.com/services/applications/webhooks https://uri.paypal.com/services/payment-experience/web-profiles, https://uri.paypal.com/services/invoicing/invoices/readwrite', 172800, '2026-03-20T08:46:50.102485', 'APP-80W284485P519543T', 'nonce_0a9460e354aa30ed167e6e41feb41b33', 'active', '2026-03-18T08:46:50.102491', 'tenant_shopify_001');
INSERT INTO oauth_access_tokens (id, application_id, user_id, access_token, token_type, scope, expires_in, expires_at, app_id, nonce, status, created_at, tenant_id) VALUES ('TOK-WOOCOMMERCE-BASIC', 'prod-client-002', 'user-003', 'A21AALmRCtfTZDRiCosm4STK-7r_y74jidS6J67GHIJKLMNOPQRSTUVWXYZ0123456789-_abcdefghijklmnopqrstuvwxyzABCDEFG', 'Bearer', 'https://uri.paypal.com/services/payments/payment/authcapture https://uri.paypal.com/services/payments/refund', 172800, '2026-03-20T08:46:50.102537', 'APP-4PC48451C0871532L', 'nonce_fcf44f1cc0c53c24ef8fff96619104d6', 'active', '2026-03-18T08:46:50.102542', 'tenant_woo_001');
INSERT INTO oauth_access_tokens (id, application_id, user_id, access_token, token_type, scope, expires_in, expires_at, app_id, nonce, status, created_at, tenant_id) VALUES ('TOK-SALESFORCE-ENTERPRISE', 'prod-client-003', 'user-003', 'A21AAPqdX93HJlj_bOp5-__QXPM2BzmNxXQjVwPGHIJKLMNOPQRSTUVWXYZ0123456789-_abcdefghijklmnopqrstuvwxyzABCDEFG', 'Bearer', 'https://uri.paypal.com/services/invoicing https://uri.paypal.com/services/payments/payment/authcapture https://uri.paypal.com/services/payments/refund https://uri.paypal.com/services/vault/payment-tokens/readwrite https://uri.paypal.com/services/subscriptions https://uri.paypal.com/payments/payouts https://uri.paypal.com/services/applications/webhooks, https://uri.paypal.com/services/invoicing/invoices/readwrite', 172800, '2026-03-20T08:46:50.102566', 'APP-2W135987EX290224F', 'nonce_b29a8780a7b6e77e2249072b36e93e54', 'active', '2026-03-18T08:46:50.102569', 'tenant_salesforce_001');
INSERT INTO oauth_access_tokens (id, application_id, user_id, access_token, token_type, scope, expires_in, expires_at, app_id, nonce, status, created_at, tenant_id) VALUES ('TOK-SQUARE-POS', 'prod-client-004', 'user-004', 'A21AARtNCZuinPlB-JUjMKqIL-eiCKTeY0jBInGGHIJKLMNOPQRSTUVWXYZ0123456789-_abcdefghijklmnopqrstuvwxyzABCDEFG', 'Bearer', 'https://uri.paypal.com/services/payments/payment/authcapture https://uri.paypal.com/services/payments/refund https://uri.paypal.com/services/pos/merchant', 172800, '2026-03-20T08:46:50.102611', 'APP-7HF89452KL336952S', 'nonce_a8e670842005890c747354ebec5130a2', 'active', '2026-03-18T08:46:50.102614', 'tenant_square_001');
INSERT INTO oauth_access_tokens (id, application_id, user_id, access_token, token_type, scope, expires_in, expires_at, app_id, nonce, status, created_at, tenant_id) VALUES ('TOK-BIGCOMMERCE-STANDARD', 'prod-client-005', 'user-004', 'A21AASuPVzINyXsDt6pFDFyorClbuMThiHXlxOfGHIJKLMNOPQRSTUVWXYZ0123456789-_abcdefghijklmnopqrstuvwxyzABCDEFG', 'Bearer', 'https://uri.paypal.com/services/payments/payment/authcapture https://uri.paypal.com/services/payments/refund https://uri.paypal.com/services/express-checkout', 172800, '2026-03-20T08:46:50.102637', 'APP-5NR74163WS773062J', 'nonce_0c0e303cd8119a92e7fd0b2be3233d61', 'active', '2026-03-18T08:46:50.102639', 'tenant_bigcommerce_001');
INSERT INTO oauth_access_tokens (id, application_id, user_id, access_token, token_type, scope, expires_in, expires_at, app_id, nonce, status, created_at, tenant_id) VALUES ('TOK-SANDBOX-TEST', 'sandbox-client-001', 'user-004', 'A21AATv5KnvKlEZF4xSMakJ869qzh7ILEqPuTHlGHIJKLMNOPQRSTUVWXYZ0123456789-_abcdefghijklmnopqrstuvwxyzABCDEFG', 'Bearer', 'https://uri.paypal.com/services/payments/payment/authcapture https://uri.paypal.com/services/payments/refund openid', 172800, '2026-03-20T08:46:50.102691', 'APP-1DV58374KP884573M', 'nonce_a05f93fbb1d0927f07b91bf225f81c48', 'active', '2026-03-18T08:46:50.102772', 'tenant_sandbox_001');
INSERT INTO oauth_access_tokens (id, application_id, user_id, access_token, token_type, scope, expires_in, expires_at, app_id, nonce, status, created_at, tenant_id) VALUES ('TOK-MAGENTO-COMMERCE', 'prod-client-006', 'user-003', 'A21AAUwW-KdjGT-IHWKhDn6x35XmbVkYTlE7uovGHIJKLMNOPQRSTUVWXYZ0123456789-_abcdefghijklmnopqrstuvwxyzABCDEFG', 'Bearer', 'https://uri.paypal.com/services/payments/payment/authcapture https://uri.paypal.com/services/payments/refund https://uri.paypal.com/services/reporting/transactions', 172800, '2026-03-20T08:46:50.102805', 'APP-9KL25487FD558241A', 'nonce_e632ab7496d4e72e3fbac132cb7a16e5', 'active', '2026-03-18T08:46:50.102810', 'tenant_magento_001');
INSERT INTO oauth_access_tokens (id, application_id, user_id, access_token, token_type, scope, expires_in, expires_at, app_id, nonce, status, created_at, tenant_id) VALUES ('TOK-ORACLE-NETSUITE', 'prod-client-007', 'user-005', 'A21AAVxD3Ag-H9iGdUFsDuOwx39ndiA_qq7SQrqGHIJKLMNOPQRSTUVWXYZ0123456789-_abcdefghijklmnopqrstuvwxyzABCDEFG', 'Bearer', 'https://uri.paypal.com/services/invoicing https://uri.paypal.com/services/payments/payment/authcapture https://uri.paypal.com/services/payments/refund https://uri.paypal.com/payments/payouts https://uri.paypal.com/services/reporting/balances/read https://uri.paypal.com/services/applications/webhooks', 172800, '2026-03-20T08:46:50.102841', 'APP-3JH68924LK447396P', 'nonce_f95f24e8da50ee9c515b19d2e45e3b2d', 'active', '2026-03-18T08:46:50.102844', 'tenant_oracle_001');
INSERT INTO oauth_access_tokens (id, application_id, user_id, access_token, token_type, scope, expires_in, expires_at, app_id, nonce, status, created_at, tenant_id) VALUES ('TOK-SAP-CONNECTOR', 'prod-client-008', 'user-004', 'A21AAWyzPkB3qkl1XjDVTRO58ebE2yEPWV7TBXzGHIJKLMNOPQRSTUVWXYZ0123456789-_abcdefghijklmnopqrstuvwxyzABCDEFG', 'Bearer', 'https://uri.paypal.com/services/payments/payment/authcapture https://uri.paypal.com/services/payments/refund https://uri.paypal.com/services/disputes/read-seller', 172800, '2026-03-20T08:46:50.102866', 'APP-6TY89523MN669852K', 'nonce_c02986119aad1602b8ec4a41de364a63', 'active', '2026-03-18T08:46:50.102868', 'tenant_sap_001');
INSERT INTO oauth_access_tokens (id, application_id, user_id, access_token, token_type, scope, expires_in, expires_at, app_id, nonce, status, created_at, tenant_id) VALUES ('TOK-EXPIRED-TEST', 'prod-client-001', 'user-004', 'A21AAXzcGvGWACUGS_cC_7WeTxUtq23Ws8UE9jhGHIJKLMNOPQRSTUVWXYZ0123456789-_abcdefghijklmnopqrstuvwxyzABCDEFG', 'Bearer', 'https://uri.paypal.com/services/payments/payment/authcapture', 0, '2026-03-18T07:46:50.102890', 'APP-80W284485P519543T', 'nonce_a841ad0e5fc00c67b3414d7321f449e0', 'expired', '2026-03-17T22:46:50.102895', 'tenant_expired_test');
INSERT INTO oauth_access_tokens (id, application_id, user_id, access_token, token_type, scope, expires_in, expires_at, app_id, nonce, status, created_at, tenant_id) VALUES ('TOK-LIMITED-SCOPE', 'prod-client-001', 'user-004', 'A21AAYarqoIrmcbV8istp3CN_Z9_CNB_JSzA3lZGHIJKLMNOPQRSTUVWXYZ0123456789-_abcdefghijklmnopqrstuvwxyzABCDEFG', 'Bearer', 'https://uri.paypal.com/services/payments/payment/authcapture', 172800, '2026-03-20T08:46:50.102918', 'APP-80W284485P519543T', 'nonce_16942d9c127a6ee939083044ca5213dd', 'active', '2026-03-18T08:46:50.102921', 'tenant_limited_scope');
INSERT INTO oauth_access_tokens (id, application_id, user_id, access_token, token_type, scope, expires_in, expires_at, app_id, nonce, status, created_at, tenant_id) VALUES ('TOK-REVOKED-TEST', 'inactive-client-001', 'user-002', 'A21AAZbMR7gY5XbvWiUORxlmVGBw-fnLf3KsYLYGHIJKLMNOPQRSTUVWXYZ0123456789-_abcdefghijklmnopqrstuvwxyzABCDEFG', 'Bearer', 'https://uri.paypal.com/services/payments/payment/authcapture', 32400, '2026-03-18T17:46:50.102942', 'APP-0XC63985PL227863D', 'nonce_56d0e2bdb865bfd31b21edf516de46f9', 'revoked', '2026-02-16T08:46:50.102945', 'tenant_revoked_test');
INSERT INTO oauth_access_tokens (id, application_id, user_id, access_token, token_type, scope, expires_in, expires_at, app_id, nonce, status, created_at, tenant_id) VALUES ('TOK-EXPIRED-VAULT', 'prod-client-002', 'user-001', 'A21AAXc8g70TseABovxkMZuF2VRFSF8R_WuEMpqGHIJKLMNOPQRSTUVWXYZ0123456789-_abcdefghijklmnopqrstuvwxyzABCDEFG', 'Bearer', 'https://uri.paypal.com/services/vault/payment-tokens/readwrite https://uri.paypal.com/services/payments/payment/authcapture', 0, '2026-03-15T08:46:50.102967', 'APP-4PC48451C0871532L', 'nonce_26b33de0f8269781fcd37a900588a11d', 'expired', '2026-03-13T08:46:50.102969', 'tenant_expired_vault');
INSERT INTO oauth_access_tokens (id, application_id, user_id, access_token, token_type, scope, expires_in, expires_at, app_id, nonce, status, created_at, tenant_id) VALUES ('TOK-EXPIRED-REPORTING', 'prod-client-006', 'user-001', 'A21AAXdnbamx-1R3W-bIEMBhszDLl48vK2M306NGHIJKLMNOPQRSTUVWXYZ0123456789-_abcdefghijklmnopqrstuvwxyzABCDEFG', 'Bearer', 'https://uri.paypal.com/services/reporting/transactions https://uri.paypal.com/services/reporting/search/read', 0, '2026-03-18T02:46:50.102991', 'APP-9KL25487FD558241A', 'nonce_95b5484d9e29f85aa1ad7a3a095fbbc7', 'expired', '2026-03-17T08:46:50.102994', 'tenant_expired_reporting');

-- Total OAuth Access Tokens: 16
-- Active Tokens: 12
-- Expired Tokens: 3
-- Revoked Tokens: 1
-- PayPal User Accounts - Realistic Production Data
-- These represent actual user types: business owners, freelancers, personal users

INSERT INTO users (id, payer_id, merchant_id, email, email_verified, username, name, given_name, family_name, middle_name, picture, gender, birthdate, zoneinfo, locale, phone_number, phone_number_verified, address, account_type, verified_account, age_range, account_status, account_creation_date, updated_at, last_login_at) VALUES ('user-001', 'Z3KXHEQQ8RK3G', 'DEFAULT-MERCHANT', 'john.anderson@techstartup.com', TRUE, 'john_anderson', 'John Anderson', 'John', 'Anderson', 'Michael', 'https://www.paypalobjects.com/digitalassets/c/website/marketing/global/shared/global-assets/default-avatar.png', 'male', '1985-03-15', 'America/Los_Angeles', 'en_US', '+1 415-555-0123', TRUE, '{''street_address'': ''2211 North First Street'', ''locality'': ''San Jose'', ''region'': ''CA'', ''postal_code'': ''95131'', ''country'': ''US''}', 'BUSINESS', TRUE, '35-40', 'ACTIVE', '2015-06-12T10:30:00', '2024-11-15T14:22:30', '2024-12-20T09:15:00');
INSERT INTO users (id, payer_id, merchant_id, email, email_verified, username, name, given_name, family_name, middle_name, picture, gender, birthdate, zoneinfo, locale, phone_number, phone_number_verified, address, account_type, verified_account, age_range, account_status, account_creation_date, updated_at, last_login_at) VALUES ('user-002', 'YH8N4FGJLP9QW', 'MERCH-SARAH-MITCHELL-002', 'sarah.mitchell@shopify-store.com', TRUE, 'sarah_mitchell', 'Sarah Mitchell', 'Sarah', 'Mitchell', NULL, 'https://www.paypalobjects.com/digitalassets/c/website/marketing/global/shared/global-assets/default-avatar.png', 'female', '1990-07-22', 'America/New_York', 'en_US', '+1 212-555-0198', TRUE, '{''street_address'': ''350 5th Avenue'', ''locality'': ''New York'', ''region'': ''NY'', ''postal_code'': ''10118'', ''country'': ''US''}', 'PREMIER', TRUE, '30-35', 'ACTIVE', '2018-02-05T08:15:00', '2024-12-10T16:45:12', '2024-12-21T11:30:00');
INSERT INTO users (id, payer_id, merchant_id, email, email_verified, username, name, given_name, family_name, middle_name, picture, gender, birthdate, zoneinfo, locale, phone_number, phone_number_verified, address, account_type, verified_account, age_range, account_status, account_creation_date, updated_at, last_login_at) VALUES ('user-003', 'M5T2VWXK7J8PL', 'MERCH-ROBERT-CHEN-003', 'robert.chen@personal.email', TRUE, 'robert_chen', 'Robert Chen', 'Robert', 'Chen', 'Wei', 'https://www.paypalobjects.com/digitalassets/c/website/marketing/global/shared/global-assets/default-avatar.png', 'male', '1988-11-30', 'America/Chicago', 'en_US', '+1 312-555-0156', TRUE, '{''street_address'': ''233 S Wacker Drive'', ''locality'': ''Chicago'', ''region'': ''IL'', ''postal_code'': ''60606'', ''country'': ''US''}', 'PERSONAL', TRUE, '35-40', 'ACTIVE', '2012-09-18T14:20:00', '2024-11-28T09:30:45', '2024-12-19T20:45:00');
INSERT INTO users (id, payer_id, merchant_id, email, email_verified, username, name, given_name, family_name, middle_name, picture, gender, birthdate, zoneinfo, locale, phone_number, phone_number_verified, address, account_type, verified_account, age_range, account_status, account_creation_date, updated_at, last_login_at) VALUES ('user-004', 'K9P3NQRS6M2VX', 'MERCH-EMMA-WILSON-004', 'emma.wilson@ecommerce-empire.com', TRUE, 'emma_wilson', 'Emma Wilson', 'Emma', 'Wilson', 'Grace', 'https://www.paypalobjects.com/digitalassets/c/website/marketing/global/shared/global-assets/default-avatar.png', 'female', '1992-04-18', 'America/Los_Angeles', 'en_US', '+1 310-555-0177', TRUE, '{''street_address'': ''10250 Santa Monica Blvd'', ''locality'': ''Los Angeles'', ''region'': ''CA'', ''postal_code'': ''90067'', ''country'': ''US''}', 'BUSINESS', TRUE, '30-35', 'ACTIVE', '2019-03-25T11:45:00', '2024-12-05T13:15:20', '2024-12-21T15:20:00');
INSERT INTO users (id, payer_id, merchant_id, email, email_verified, username, name, given_name, family_name, middle_name, picture, gender, birthdate, zoneinfo, locale, phone_number, phone_number_verified, address, account_type, verified_account, age_range, account_status, account_creation_date, updated_at, last_login_at) VALUES ('user-005', 'W7L4HBQZ2N8JT', 'MERCH-MICHAEL-BROWN-005', 'michael.brown@consulting-firm.com', TRUE, 'michael_brown', 'Michael Brown', 'Michael', 'Brown', 'James', 'https://www.paypalobjects.com/digitalassets/c/website/marketing/global/shared/global-assets/default-avatar.png', 'male', '1980-09-10', 'America/Denver', 'en_US', '+1 303-555-0142', TRUE, '{''street_address'': ''1801 California Street'', ''locality'': ''Denver'', ''region'': ''CO'', ''postal_code'': ''80202'', ''country'': ''US''}', 'BUSINESS', TRUE, '40-45', 'ACTIVE', '2010-01-15T09:10:00', '2024-11-20T15:55:18', '2024-12-20T08:30:00');
INSERT INTO users (id, payer_id, merchant_id, email, email_verified, username, name, given_name, family_name, middle_name, picture, gender, birthdate, zoneinfo, locale, phone_number, phone_number_verified, address, account_type, verified_account, age_range, account_status, account_creation_date, updated_at, last_login_at) VALUES ('user-006', 'P3Q8MJXN5K7WL', 'MERCH-LISA-GARCIA-006', 'lisa.garcia@freelancer.email', TRUE, 'lisa_garcia', 'Lisa Garcia', 'Lisa', 'Garcia', 'Marie', 'https://www.paypalobjects.com/digitalassets/c/website/marketing/global/shared/global-assets/default-avatar.png', 'female', '1995-01-25', 'America/Phoenix', 'en_US', '+1 602-555-0189', TRUE, '{''street_address'': ''201 E Washington Street'', ''locality'': ''Phoenix'', ''region'': ''AZ'', ''postal_code'': ''85004'', ''country'': ''US''}', 'PREMIER', TRUE, '25-30', 'ACTIVE', '2020-08-10T12:00:00', '2024-12-12T10:30:00', '2024-12-21T14:00:00');
INSERT INTO users (id, payer_id, merchant_id, email, email_verified, username, name, given_name, family_name, middle_name, picture, gender, birthdate, zoneinfo, locale, phone_number, phone_number_verified, address, account_type, verified_account, age_range, account_status, account_creation_date, updated_at, last_login_at) VALUES ('user-007', 'V2N9RWQP4H6KM', 'MERCH-DAVID-KIM-007', 'david.kim@tech-solutions.io', TRUE, 'david_kim', 'David Kim', 'David', 'Kim', NULL, 'https://www.paypalobjects.com/digitalassets/c/website/marketing/global/shared/global-assets/default-avatar.png', 'male', '1987-06-08', 'America/Los_Angeles', 'en_US', '+1 408-555-0134', TRUE, '{''street_address'': ''1 Hacker Way'', ''locality'': ''Menlo Park'', ''region'': ''CA'', ''postal_code'': ''94025'', ''country'': ''US''}', 'BUSINESS', TRUE, '35-40', 'ACTIVE', '2016-04-20T16:25:00', '2024-12-08T11:40:30', '2024-12-21T10:15:00');
INSERT INTO users (id, payer_id, merchant_id, email, email_verified, username, name, given_name, family_name, middle_name, picture, gender, birthdate, zoneinfo, locale, phone_number, phone_number_verified, address, account_type, verified_account, age_range, account_status, account_creation_date, updated_at, last_login_at) VALUES ('user-008', 'G8K5LTMS3Q9VN', 'MERCH-JENNIFER-TAYLOR-008', 'jennifer.taylor@retail-chain.com', TRUE, 'jennifer_taylor', 'Jennifer Taylor', 'Jennifer', 'Taylor', 'Ann', 'https://www.paypalobjects.com/digitalassets/c/website/marketing/global/shared/global-assets/default-avatar.png', 'female', '1983-12-03', 'America/New_York', 'en_US', '+1 646-555-0167', TRUE, '{''street_address'': ''1585 Broadway'', ''locality'': ''New York'', ''region'': ''NY'', ''postal_code'': ''10036'', ''country'': ''US''}', 'BUSINESS', TRUE, '40-45', 'ACTIVE', '2014-07-30T10:15:00', '2024-12-11T08:25:15', '2024-12-21T09:45:00');
INSERT INTO users (id, payer_id, merchant_id, email, email_verified, username, name, given_name, family_name, middle_name, picture, gender, birthdate, zoneinfo, locale, phone_number, phone_number_verified, address, account_type, verified_account, age_range, account_status, account_creation_date, updated_at, last_login_at) VALUES ('user-009', 'T4Y7HXZL6B3QP', 'MERCH-ALEX-RODRIGUEZ-009', 'alex.rodriguez@personal.account', TRUE, 'alex_rodriguez', 'Alex Rodriguez', 'Alex', 'Rodriguez', NULL, 'https://www.paypalobjects.com/digitalassets/c/website/marketing/global/shared/global-assets/default-avatar.png', 'male', '1991-08-14', 'America/Miami', 'en_US', '+1 305-555-0145', FALSE, '{''street_address'': ''1601 Biscayne Blvd'', ''locality'': ''Miami'', ''region'': ''FL'', ''postal_code'': ''33132'', ''country'': ''US''}', 'PERSONAL', TRUE, '30-35', 'ACTIVE', '2017-11-02T13:50:00', '2024-12-09T14:50:25', '2024-12-18T19:30:00');
INSERT INTO users (id, payer_id, merchant_id, email, email_verified, username, name, given_name, family_name, middle_name, picture, gender, birthdate, zoneinfo, locale, phone_number, phone_number_verified, address, account_type, verified_account, age_range, account_status, account_creation_date, updated_at, last_login_at) VALUES ('user-010', 'F6W2KQNM8X5RP', 'MERCH-TEST-USER-010', 'test.user@sandbox-account.com', FALSE, 'test_user', 'Test User', 'Test', 'User', NULL, NULL, NULL, NULL, 'America/Los_Angeles', 'en_US', NULL, FALSE, NULL, 'PERSONAL', FALSE, NULL, 'ACTIVE', '2024-10-01T08:30:00', '2024-12-15T12:00:00', '2024-12-21T16:00:00');

-- Total Users: 10
-- Business Accounts: 5
-- Personal Accounts: 3
-- Premier Accounts: 2
-- PayPal Vault Setup Tokens - Realistic Production Data
-- These represent various payment methods and setup scenarios

INSERT INTO vault_setup_tokens (id, tenant_id, payment_source_type, payment_source_data, customer_id, merchant_customer_id, status, approval_url, approved_at, verification_method, converted_to_payment_token, payment_token_id, expires_at, created_at, updated_at) VALUES ('5C991763VB2781612', 'default', 'paypal', '{"description": "Monthly subscription for Premium Plan", "shipping": {"name": {"full_name": "Jennifer Wilson"}, "address": {"address_line_1": "789 Market Street", "address_line_2": "Suite 400", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94103", "country_code": "US"}}, "usage_pattern": "IMMEDIATE", "usage_type": "MERCHANT", "customer_type": "CONSUMER"}', 'customer_789012345678', 'CUST-2024-JW-789', 'APPROVED', NULL, '2026-03-18T07:46:50.116215', NULL, FALSE, NULL, NULL, datetime('now'), datetime('now'));
INSERT INTO vault_setup_tokens (id, tenant_id, payment_source_type, payment_source_data, customer_id, merchant_customer_id, status, approval_url, approved_at, verification_method, converted_to_payment_token, payment_token_id, expires_at, created_at, updated_at) VALUES ('3B772541KL9823401', 'default', 'paypal', '{"description": "One-time purchase authorization", "usage_pattern": "DEFERRED", "usage_type": "PLATFORM", "customer_type": "BUSINESS"}', 'customer_345678901234', 'BIZ-2024-TechCorp-001', 'PAYER_ACTION_REQUIRED', 'https://www.sandbox.paypal.com/checkoutnow?token=3B772541KL9823401', NULL, NULL, FALSE, NULL, NULL, datetime('now'), datetime('now'));
INSERT INTO vault_setup_tokens (id, tenant_id, payment_source_type, payment_source_data, customer_id, merchant_customer_id, status, approval_url, approved_at, verification_method, converted_to_payment_token, payment_token_id, expires_at, created_at, updated_at) VALUES ('7D883652MN4567823', 'default', 'card', '{"last_digits": "4242", "brand": "VISA", "type": "CREDIT", "expiry": "2027-12", "billing_address": {"address_line_1": "123 Main Street", "admin_area_1": "NY", "admin_area_2": "New York", "postal_code": "10001", "country_code": "US"}}', 'customer_123456789012', 'NYC-2024-MS-001', 'APPROVED', NULL, '2026-03-18T06:46:50.116228', 'SCA_WHEN_REQUIRED', FALSE, NULL, NULL, datetime('now'), datetime('now'));
INSERT INTO vault_setup_tokens (id, tenant_id, payment_source_type, payment_source_data, customer_id, merchant_customer_id, status, approval_url, approved_at, verification_method, converted_to_payment_token, payment_token_id, expires_at, created_at, updated_at) VALUES ('9F225763PQ7890134', 'default', 'card', '{"last_digits": "5555", "brand": "MASTERCARD", "type": "DEBIT", "expiry": "2026-08", "billing_address": {"address_line_1": "456 Oak Avenue", "address_line_2": "Apt 12B", "admin_area_1": "TX", "admin_area_2": "Austin", "postal_code": "78701", "country_code": "US"}}', 'customer_567890123456', 'ATX-2024-RJ-002', 'PAYER_ACTION_REQUIRED', 'https://www.sandbox.paypal.com/checkoutnow?token=9F225763PQ7890134', NULL, 'SCA_ALWAYS', FALSE, NULL, NULL, datetime('now'), datetime('now'));
INSERT INTO vault_setup_tokens (id, tenant_id, payment_source_type, payment_source_data, customer_id, merchant_customer_id, status, approval_url, approved_at, verification_method, converted_to_payment_token, payment_token_id, expires_at, created_at, updated_at) VALUES ('2K447892RS1234567', 'default', 'card', '{"last_digits": "0005", "brand": "AMEX", "type": "CREDIT", "expiry": "2028-03", "billing_address": {"address_line_1": "100 Wall Street", "address_line_2": "Floor 25", "admin_area_1": "NY", "admin_area_2": "New York", "postal_code": "10005", "country_code": "US"}}', 'customer_890123456789', 'CORP-2024-GS-100', 'APPROVED', NULL, '2026-03-18T08:16:50.116233', 'NO_VERIFICATION', FALSE, NULL, NULL, datetime('now'), datetime('now'));
INSERT INTO vault_setup_tokens (id, tenant_id, payment_source_type, payment_source_data, customer_id, merchant_customer_id, status, approval_url, approved_at, verification_method, converted_to_payment_token, payment_token_id, expires_at, created_at, updated_at) VALUES ('6H558901TU3456789', 'default', 'card', '{"last_digits": "1117", "brand": "DISCOVER", "type": "CREDIT", "expiry": "2027-05", "billing_address": {"address_line_1": "789 Pine Street", "admin_area_1": "WA", "admin_area_2": "Seattle", "postal_code": "98101", "country_code": "US"}}', 'customer_234567890123', 'SEA-2024-KL-003', 'APPROVED', NULL, '2026-03-17T08:46:50.116237', NULL, FALSE, NULL, NULL, datetime('now'), datetime('now'));
INSERT INTO vault_setup_tokens (id, tenant_id, payment_source_type, payment_source_data, customer_id, merchant_customer_id, status, approval_url, approved_at, verification_method, converted_to_payment_token, payment_token_id, expires_at, created_at, updated_at) VALUES ('4L669012VW5678901', 'default', 'card', '{"last_digits": "9999", "brand": "VISA", "type": "DEBIT", "expiry": "2026-11", "billing_address": {"address_line_1": "10 Downing Street", "admin_area_1": "London", "admin_area_2": "Westminster", "postal_code": "SW1A 2AA", "country_code": "GB"}}', 'customer_678901234567', 'UK-2024-PM-010', 'PAYER_ACTION_REQUIRED', 'https://www.sandbox.paypal.com/checkoutnow?token=4L669012VW5678901', NULL, 'SCA_ALWAYS', FALSE, NULL, NULL, datetime('now'), datetime('now'));
INSERT INTO vault_setup_tokens (id, tenant_id, payment_source_type, payment_source_data, customer_id, merchant_customer_id, status, approval_url, approved_at, verification_method, converted_to_payment_token, payment_token_id, expires_at, created_at, updated_at) VALUES ('8N770123XY8901234', 'default', 'card', '{"last_digits": "3333", "brand": "VISA", "type": "CREDIT", "expiry": "2025-06"}', NULL, NULL, 'PAYER_ACTION_REQUIRED', NULL, NULL, NULL, FALSE, NULL, '2026-03-18T07:46:50.116240', '2026-03-18T04:46:50.116242', datetime('now'));
INSERT INTO vault_setup_tokens (id, tenant_id, payment_source_type, payment_source_data, customer_id, merchant_customer_id, status, approval_url, approved_at, verification_method, converted_to_payment_token, payment_token_id, expires_at, created_at, updated_at) VALUES ('1P882345YZ2345678', 'default', 'paypal', '{"email_address": "john.doe@example.com", "payer_id": "PAYER123456789"}', 'customer_901234567890', 'CONV-2024-JD-001', 'APPROVED', NULL, '2026-03-16T08:46:50.116245', NULL, TRUE, 'PMT-1234567890ABCDEF', NULL, datetime('now'), datetime('now'));

-- Total Setup Tokens: 9
-- PayPal tokens: 3
-- Card tokens: 6
-- PayPal Vault Payment Tokens - Realistic Production Data
-- These represent vaulted payment methods for recurring transactions

INSERT INTO vault_payment_tokens (id, tenant_id, setup_token_id, payment_source_type, payment_source_data, customer_id, merchant_customer_id, is_primary, is_active, usage_count, last_used_at, created_at) VALUES ('PMT-4C7P-8N2K-5M9Q', 'default', '7D883652MN4567823', 'card', '{"last_digits": "4242", "brand": "VISA", "type": "CREDIT", "expiry": "2027-12", "name": "Michael Smith", "billing_address": {"address_line_1": "123 Main Street", "admin_area_1": "NY", "admin_area_2": "New York", "postal_code": "10001", "country_code": "US"}}', 'customer_123456789012', 'NYC-2024-MS-001', TRUE, TRUE, '42', '2026-03-17T08:46:50.125136', datetime('now'));
INSERT INTO vault_payment_tokens (id, tenant_id, setup_token_id, payment_source_type, payment_source_data, customer_id, merchant_customer_id, is_primary, is_active, usage_count, last_used_at, created_at) VALUES ('VLT-9K3L-2P7R-8X5N', 'default', '9F225763PQ7890134', 'card', '{"last_digits": "5555", "brand": "MASTERCARD", "type": "DEBIT", "expiry": "2026-08", "name": "Robert Johnson", "billing_address": {"address_line_1": "456 Oak Avenue", "address_line_2": "Apt 12B", "admin_area_1": "TX", "admin_area_2": "Austin", "postal_code": "78701", "country_code": "US"}}', 'customer_567890123456', 'ATX-2024-RJ-002', FALSE, TRUE, '15', '2026-03-15T08:46:50.125148', datetime('now'));
INSERT INTO vault_payment_tokens (id, tenant_id, setup_token_id, payment_source_type, payment_source_data, customer_id, merchant_customer_id, is_primary, is_active, usage_count, last_used_at, created_at) VALUES ('TOK-7B5N-3Q9M-2K8P', 'default', '5C991763VB2781612', 'paypal', '{"email_address": "jennifer.wilson@example.com", "payer_id": "2J6QB8YJQSJRJ", "account_id": "3K7RC9ZKQTKSJ", "name": {"given_name": "Jennifer", "surname": "Wilson"}, "address": {"address_line_1": "789 Market Street", "address_line_2": "Suite 400", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94103", "country_code": "US"}}', 'customer_789012345678', 'CUST-2024-JW-789', TRUE, TRUE, '128', '2026-03-17T20:46:50.125153', datetime('now'));
INSERT INTO vault_payment_tokens (id, tenant_id, setup_token_id, payment_source_type, payment_source_data, customer_id, merchant_customer_id, is_primary, is_active, usage_count, last_used_at, created_at) VALUES ('PMT-5D8Q-1N6K-7L3M', 'default', '2K447892RS1234567', 'card', '{"last_digits": "0005", "brand": "AMEX", "type": "CREDIT", "expiry": "2028-03", "name": "Goldman Sachs Corp", "billing_address": {"address_line_1": "100 Wall Street", "address_line_2": "Floor 25", "admin_area_1": "NY", "admin_area_2": "New York", "postal_code": "10005", "country_code": "US"}}', 'customer_890123456789', 'CORP-2024-GS-100', FALSE, TRUE, '89', '2026-03-18T02:46:50.125158', datetime('now'));
INSERT INTO vault_payment_tokens (id, tenant_id, setup_token_id, payment_source_type, payment_source_data, customer_id, merchant_customer_id, is_primary, is_active, usage_count, last_used_at, created_at) VALUES ('VLT-2M9P-6K4N-8R7Q', 'default', '3B772541KL9823401', 'paypal', '{"email_address": "accounting@techcorp.com", "payer_id": "4L8RD2XMQVKSN", "account_id": "5M9SE3YNRWLTP", "name": {"given_name": "Tech", "surname": "Corporation"}, "phone_number": {"national_number": "4155551234", "country_code": "1"}}', 'customer_345678901234', 'BIZ-2024-TechCorp-001', TRUE, TRUE, '256', '2026-03-18T08:16:50.125161', datetime('now'));
INSERT INTO vault_payment_tokens (id, tenant_id, setup_token_id, payment_source_type, payment_source_data, customer_id, merchant_customer_id, is_primary, is_active, usage_count, last_used_at, created_at) VALUES ('TOK-8L2M-5P9K-3N6Q', 'default', '6H558901TU3456789', 'card', '{"last_digits": "1117", "brand": "DISCOVER", "type": "CREDIT", "expiry": "2027-05", "name": "Karen Lee", "billing_address": {"address_line_1": "789 Pine Street", "admin_area_1": "WA", "admin_area_2": "Seattle", "postal_code": "98101", "country_code": "US"}}', 'customer_234567890123', 'SEA-2024-KL-003', FALSE, TRUE, '7', '2026-03-11T08:46:50.125164', datetime('now'));
INSERT INTO vault_payment_tokens (id, tenant_id, setup_token_id, payment_source_type, payment_source_data, customer_id, merchant_customer_id, is_primary, is_active, usage_count, last_used_at, created_at) VALUES ('PMT-3Q7N-9K5M-2L8P', 'default', '4L669012VW5678901', 'card', '{"last_digits": "9999", "brand": "VISA", "type": "DEBIT", "expiry": "2026-11", "name": "Prime Minister", "billing_address": {"address_line_1": "10 Downing Street", "admin_area_1": "London", "admin_area_2": "Westminster", "postal_code": "SW1A 2AA", "country_code": "GB"}}', 'customer_678901234567', 'UK-2024-PM-010', TRUE, TRUE, '1', '2026-03-04T08:46:50.125166', datetime('now'));
INSERT INTO vault_payment_tokens (id, tenant_id, setup_token_id, payment_source_type, payment_source_data, customer_id, merchant_customer_id, is_primary, is_active, usage_count, last_used_at, created_at) VALUES ('VLT-6N8K-4M2P-9Q5L', 'default', 'DELETED_SETUP_001', 'card', '{"last_digits": "8888", "brand": "VISA", "type": "CREDIT", "expiry": "2025-01"}', 'customer_deleted_001', 'DEL-2024-001', FALSE, FALSE, '0', NULL, datetime('now'));
INSERT INTO vault_payment_tokens (id, tenant_id, setup_token_id, payment_source_type, payment_source_data, customer_id, merchant_customer_id, is_primary, is_active, usage_count, last_used_at, created_at) VALUES ('PMT-BygeLlrpZF-001', 'default', 'SETUP_BygeLlrpZF_001', 'card', '{"last_digits": "1234", "brand": "VISA", "type": "CREDIT", "expiry": "2026-12", "name": "Sarah Thompson", "billing_address": {"address_line_1": "123 Main Street", "address_line_2": "Apt 4B", "admin_area_1": "NY", "admin_area_2": "New York", "postal_code": "10001", "country_code": "US"}}', 'BygeLlrpZF', 'cust10491@merchant.com', TRUE, TRUE, '25', '2026-03-16T08:46:50.125169', datetime('now'));
INSERT INTO vault_payment_tokens (id, tenant_id, setup_token_id, payment_source_type, payment_source_data, customer_id, merchant_customer_id, is_primary, is_active, usage_count, last_used_at, created_at) VALUES ('PMT-NewCustomerNoTokens-001', 'default', 'SETUP_NewCustomerNoTokens_001', 'card', '{"last_digits": "5678", "brand": "MASTERCARD", "type": "DEBIT", "expiry": "2027-06", "name": "John Doe", "billing_address": {"address_line_1": "789 New Street", "admin_area_1": "TX", "admin_area_2": "Houston", "postal_code": "77001", "country_code": "US"}}', 'NewCustomerNoTokens', 'newuser@example.com', TRUE, FALSE, '0', NULL, datetime('now'));

-- Total Payment Tokens: 10
-- PayPal tokens: 2
-- Card tokens: 8
-- Primary tokens: 6
-- Active tokens: 8
-- PayPal Catalog Products - Realistic Production Data
-- These represent actual products sold by PayPal merchants

INSERT INTO products (id, name, description, type, category, image_url, home_url, create_time, update_time) VALUES ('PROD-5YE932MEQK4MS001A', 'Premium Shopify Theme - Modern Store', 'Professional responsive e-commerce theme with advanced customization options, mobile-first design, and built-in SEO optimization', 'DIGITAL', 'SOFTWARE', 'https://cdn.shopify.com/theme-store/modern-store-preview.jpg', 'https://themes.shopify.com/modern-store', '2024-01-15T10:30:00', '2024-12-01T14:22:30');
INSERT INTO products (id, name, description, type, category, image_url, home_url, create_time, update_time) VALUES ('PROD-6XB24663H4094933L', 'Professional Video Editing Course', 'Complete 40-hour masterclass on Adobe Premiere Pro and After Effects with lifetime access and certification', 'DIGITAL', 'ONLINE_SERVICES', 'https://courses.creativepro.com/video-editing-masterclass.jpg', 'https://creativepro.com/courses/video-editing', '2024-02-10T08:15:00', '2024-11-28T16:45:12');
INSERT INTO products (id, name, description, type, category, image_url, home_url, create_time, update_time) VALUES ('PROD-7YM35774N9055821K', 'Wireless Noise-Canceling Headphones', 'Premium over-ear headphones with 30-hour battery life, active noise cancellation, and Hi-Res audio support', 'PHYSICAL', 'PHYSICAL_GOODS', 'https://electronics-store.com/products/wireless-headphones-pro.jpg', 'https://electronics-store.com/audio/headphones/nc-pro', '2024-03-05T14:20:00', '2024-12-10T09:30:45');
INSERT INTO products (id, name, description, type, category, image_url, home_url, create_time, update_time) VALUES ('PROD-9PQ47JKNM6YR80000', 'Monthly Business Consulting', '4 hours of strategic business consulting per month including market analysis, growth planning, and performance optimization', 'SERVICE', 'PROFESSIONAL_SERVICES', 'https://consulting-firm.com/services/business-strategy.jpg', 'https://consulting-firm.com/services/monthly-consulting', '2023-11-15T11:45:00', '2024-12-05T13:15:20');
INSERT INTO products (id, name, description, type, category, image_url, home_url, create_time, update_time) VALUES ('PROD-3WK58LPTN2QM90000', 'Organic Coffee Subscription Box', 'Monthly delivery of premium single-origin organic coffee beans from small farms worldwide - 2 bags per month', 'PHYSICAL', 'PHYSICAL_GOODS', 'https://coffee-subscription.com/products/organic-monthly-box.jpg', 'https://coffee-subscription.com/subscriptions/organic', '2024-04-18T09:10:00', '2024-11-20T15:55:18');
INSERT INTO products (id, name, description, type, category, image_url, home_url, create_time, update_time) VALUES ('PROD-7HN93KXMP4BV50000', 'Fitness Tracking App - Annual Plan', 'Full-featured fitness tracking application with personalized workout plans, nutrition tracking, and progress analytics', 'DIGITAL', 'SOFTWARE', 'https://fittrack-app.com/assets/app-preview.png', 'https://fittrack-app.com/pricing/annual', '2024-05-28T12:00:00', '2024-12-12T10:30:00');
INSERT INTO products (id, name, description, type, category, image_url, home_url, create_time, update_time) VALUES ('PROD-4MZ86WQLS7PT30000', 'Handcrafted Leather Wallet', 'Premium full-grain leather bifold wallet with RFID blocking, 8 card slots, and bill compartment - Handmade in Italy', 'PHYSICAL', 'PHYSICAL_GOODS', 'https://leather-goods.com/products/classic-bifold-wallet.jpg', 'https://leather-goods.com/wallets/classic-bifold', '2024-06-14T16:25:00', '2024-12-08T11:40:30');
INSERT INTO products (id, name, description, type, category, image_url, home_url, create_time, update_time) VALUES ('PROD-6VB72JQNK8XM40000', 'Web Development Bootcamp', '12-week intensive bootcamp covering HTML, CSS, JavaScript, React, Node.js, and MongoDB with job placement assistance', 'SERVICE', 'ONLINE_SERVICES', 'https://tech-academy.com/bootcamps/web-development.jpg', 'https://tech-academy.com/bootcamps/full-stack', '2024-07-07T13:50:00', '2024-12-11T08:25:15');
INSERT INTO products (id, name, description, type, category, image_url, home_url, create_time, update_time) VALUES ('PROD-8XQ95TMLP3NV70000', 'Smart Home Security System', 'Complete home security package with 4 cameras, motion sensors, smart doorbell, and 24/7 professional monitoring', 'PHYSICAL', 'PHYSICAL_GOODS', 'https://secure-home-tech.com/products/complete-system.jpg', 'https://secure-home-tech.com/systems/professional', '2024-08-21T10:15:00', '2024-12-09T14:50:25');
INSERT INTO products (id, name, description, type, category, image_url, home_url, create_time, update_time) VALUES ('PROD-2KP47NQMS8YL60000', 'Yoga Studio Membership - Monthly', 'Unlimited access to all yoga classes, workshops, and meditation sessions at our downtown location', 'SERVICE', 'MEMBERSHIP_CLUBS_AND_ORGANIZATIONS', 'https://zen-yoga-studio.com/membership/unlimited.jpg', 'https://zen-yoga-studio.com/membership', '2024-09-10T08:30:00', '2024-12-15T12:00:00');
INSERT INTO products (id, name, description, type, category, image_url, home_url, create_time, update_time) VALUES ('PROD-5LM83WQPT7KN20000', 'Digital Marketing Strategy Package', 'Comprehensive digital marketing audit, strategy development, and 3-month implementation plan with analytics setup', 'SERVICE', 'PROFESSIONAL_SERVICES', 'https://digital-agency.com/services/strategy-package.jpg', 'https://digital-agency.com/services/marketing-strategy', '2024-10-05T11:20:00', '2024-12-18T09:45:30');
INSERT INTO products (id, name, description, type, category, image_url, home_url, create_time, update_time) VALUES ('PROD-9TY62KLNP4MV80000', 'Artisan Chocolate Gift Box', 'Luxury collection of 24 handcrafted chocolates with unique flavors, beautifully packaged for gifting', 'PHYSICAL', 'PHYSICAL_GOODS', 'https://chocolate-boutique.com/products/luxury-gift-box.jpg', 'https://chocolate-boutique.com/gifts/premium-collection', '2024-11-12T14:35:00', '2024-12-19T16:20:15');
INSERT INTO products (id, name, description, type, category, image_url, home_url, create_time, update_time) VALUES ('PROD-3QK85NWMS7PL40000', 'Language Learning App - Lifetime Access', 'Learn 14 languages with AI-powered lessons, native speaker recordings, and interactive exercises - one-time purchase', 'DIGITAL', 'SOFTWARE', 'https://polyglot-app.com/assets/lifetime-access.png', 'https://polyglot-app.com/pricing/lifetime', '2024-12-01T09:10:00', '2024-12-20T11:15:45');
INSERT INTO products (id, name, description, type, category, image_url, home_url, create_time, update_time) VALUES ('PROD-7WP93KQNM5VX80000', 'Weekend City Tour Package', '2-day guided tour including transportation, museum entries, local cuisine experiences, and professional photography', 'SERVICE', 'TRAVEL_AND_TOURISM', 'https://city-tours.com/packages/weekend-explorer.jpg', 'https://city-tours.com/tours/weekend-package', '2024-12-05T13:25:00', '2024-12-21T08:30:20');
INSERT INTO products (id, name, description, type, category, image_url, home_url, create_time, update_time) VALUES ('PROD-4NL72MQWS8KP60000', 'Electric Standing Desk', 'Height-adjustable electric standing desk with memory presets, cable management, and bamboo desktop - 60x30 inches', 'PHYSICAL', 'PHYSICAL_GOODS', 'https://office-furniture.com/products/electric-standing-desk.jpg', 'https://office-furniture.com/desks/standing/electric-60', '2024-12-08T10:40:00', '2024-12-21T14:55:30');

-- Total Products: 15
-- Digital Products: 4
-- Physical Products: 6
-- Service Products: 5
-- Payment Experience Web Profiles
-- Realistic e-commerce checkout experiences

INSERT OR IGNORE INTO web_profiles (
    id, name, temporary, flow_config, input_fields, presentation, created_at
) VALUES (
    'XP-TECH-MARK-PLAC-TEMP',
    'TechGadgets Premium Checkout',
    0,
    '{"landing_page_type": "billing", "bank_txn_pending_url": "https://techgadgets.com/payment/pending", "user_action": "continue", "return_uri_http_method": "GET"}',
    '{"no_shipping": 0, "address_override": 0}',
    '{"brand_name": "TechGadgets Store", "logo_image": "https://techgadgets.com/assets/logo.png", "locale_code": "US"}',
    '2026-02-16 08:46:50'
);
INSERT OR IGNORE INTO web_profiles (
    id, name, temporary, flow_config, input_fields, presentation, created_at
) VALUES (
    'XP-FASH-BOUT-IQUE-TEMP',
    'Fashion Boutique Express Checkout',
    0,
    '{"landing_page_type": "login", "user_action": "continue", "return_uri_http_method": "POST"}',
    '{"no_shipping": 0, "address_override": 1}',
    '{"brand_name": "Elegance Fashion House", "logo_image": "https://elegancefashion.com/images/brand-logo.png", "locale_code": "GB"}',
    '2026-02-21 08:46:50'
);
INSERT OR IGNORE INTO web_profiles (
    id, name, temporary, flow_config, input_fields, presentation, created_at
) VALUES (
    'XP-RFV4-PVD8-AGHJ-8E5J',
    'Digital Downloads Instant Access',
    0,
    '{"landing_page_type": "Billing", "user_action": "continue", "return_uri_http_method": "GET"}',
    '{"no_shipping": 1, "address_override": 0}',
    '{"brand_name": "GameHub Digital Store", "logo_image": "https://gamehub.io/assets/logo-header.png", "locale_code": "US"}',
    '2026-02-26 08:46:50'
);
INSERT OR IGNORE INTO web_profiles (
    id, name, temporary, flow_config, input_fields, presentation, created_at
) VALUES (
    'XP-B9K2-MN7Q-WXYZ-3F8H',
    'Handmade Artisan Marketplace',
    0,
    '{"landing_page_type": "Login", "bank_txn_pending_url": "https://artisanmarket.com/order/bank-pending", "return_uri_http_method": "GET"}',
    '{"no_shipping": 2, "address_override": 0}',
    '{"brand_name": "Artisan Collective", "logo_image": "https://artisanmarket.com/brand/logo.jpg", "locale_code": "CA"}',
    '2026-02-28 08:46:50'
);
INSERT OR IGNORE INTO web_profiles (
    id, name, temporary, flow_config, input_fields, presentation, created_at
) VALUES (
    'XP-C4D7-PQ9R-STUV-2G5K',
    'Premium Subscription Service',
    0,
    '{"landing_page_type": "Billing", "user_action": "continue", "return_uri_http_method": "POST"}',
    '{"no_shipping": 1, "address_override": 0}',
    '{"brand_name": "CloudStream Pro", "logo_image": "https://cloudstream.tv/images/pro-logo.svg", "locale_code": "US"}',
    '2026-03-03 08:46:50'
);
INSERT OR IGNORE INTO web_profiles (
    id, name, temporary, flow_config, input_fields, presentation, created_at
) VALUES (
    'XP-D8E3-QW6T-YUI9-4H7L',
    'QuickBites Food Delivery',
    1,
    '{"landing_page_type": "Login", "user_action": "continue", "return_uri_http_method": "GET"}',
    '{"no_shipping": 0, "address_override": 1}',
    '{"brand_name": "QuickBites Delivery", "logo_image": "https://quickbites.food/assets/logo.png", "locale_code": "US"}',
    '2026-03-06 08:46:50'
);
INSERT OR IGNORE INTO web_profiles (
    id, name, temporary, flow_config, input_fields, presentation, created_at
) VALUES (
    'XP-E5F9-RT2Y-OPAS-6I8M',
    'Academic Books Online',
    0,
    '{"landing_page_type": "Billing", "bank_txn_pending_url": "https://edubooks.com/payment/processing", "user_action": "continue", "return_uri_http_method": "GET"}',
    '{"no_shipping": 0, "address_override": 0}',
    '{"brand_name": "EduBooks Academic Press", "logo_image": "https://edubooks.com/static/logo.png", "locale_code": "AU"}',
    '2026-03-08 08:46:50'
);
INSERT OR IGNORE INTO web_profiles (
    id, name, temporary, flow_config, input_fields, presentation, created_at
) VALUES (
    'XP-F6G0-SU3Z-QWER-7J9N',
    'FitPro Equipment Store',
    0,
    '{"landing_page_type": "Login", "user_action": "continue", "return_uri_http_method": "POST"}',
    '{"no_shipping": 0, "address_override": 0}',
    '{"brand_name": "FitPro Athletics", "logo_image": "https://fitpro.shop/images/fitpro-logo.png", "locale_code": "US"}',
    '2026-03-10 08:46:50'
);
INSERT OR IGNORE INTO web_profiles (
    id, name, temporary, flow_config, input_fields, presentation, created_at
) VALUES (
    'XP-G7H2-VW8Y-ZABC-0K3O',
    'Global Travel Booking Portal',
    0,
    '{"landing_page_type": "Billing", "bank_txn_pending_url": "https://globaltravel.com/booking/bank-payment", "user_action": "continue", "return_uri_http_method": "GET"}',
    '{"no_shipping": 1, "address_override": 0}',
    '{"brand_name": "Global Travel Adventures", "logo_image": "https://globaltravel.com/brand/logo-main.jpg", "locale_code": "GB"}',
    '2026-03-13 08:46:50'
);
INSERT OR IGNORE INTO web_profiles (
    id, name, temporary, flow_config, input_fields, presentation, created_at
) VALUES (
    'XP-H8I3-WX9Z-ABCD-1L4P',
    'Vinyl Records & Music Store',
    0,
    '{"landing_page_type": "Login", "user_action": "continue", "return_uri_http_method": "GET"}',
    '{"no_shipping": 0, "address_override": 0}',
    '{"brand_name": "Retro Vinyl Collective", "logo_image": "https://retrovinyl.music/assets/vintage-logo.png", "locale_code": "US"}',
    '2025-08-30 08:46:50'
);
INSERT OR IGNORE INTO web_profiles (
    id, name, temporary, flow_config, input_fields, presentation, created_at
) VALUES (
    'XP-I9J4-XY0A-BCDE-2M5Q',
    'International Marketplace',
    0,
    '{"landing_page_type": "Billing", "bank_txn_pending_url": "https://intlmarket.com/payment/bank-pending", "user_action": "continue", "return_uri_http_method": "POST"}',
    '{"no_shipping": 2, "address_override": 1}',
    '{"brand_name": "Global Marketplace International", "logo_image": "https://intlmarket.com/brand/global-logo.png", "locale_code": "de_DE"}',
    '2026-03-03 08:46:50'
);
INSERT OR IGNORE INTO web_profiles (
    id, name, temporary, flow_config, input_fields, presentation, created_at
) VALUES (
    'XP-J0K5-YZ1B-CDEF-3N6R',
    'Minimal Checkout Experience',
    1,
    '{"landing_page_type": "Login", "user_action": "continue", "return_uri_http_method": "GET"}',
    '{"no_shipping": 1, "address_override": 0}',
    '{"brand_name": "SimplePay", "logo_image": "https://simplepay.com/assets/minimal-logo.png", "locale_code": "ja_JP"}',
    '2026-03-18 06:46:50'
);
INSERT OR IGNORE INTO web_profiles (
    id, name, temporary, flow_config, input_fields, presentation, created_at
) VALUES (
    'XP-K1L6-ZA2C-DEFG-4O7S',
    'Full Featured E-commerce',
    0,
    '{"landing_page_type": "Billing", "bank_txn_pending_url": "https://fullecommerce.com/checkout/bank-processing", "user_action": "commit", "return_uri_http_method": "POST"}',
    '{"no_shipping": 0, "address_override": 1}',
    '{"brand_name": "Full Featured Store", "logo_image": "https://fullecommerce.com/images/store-logo.jpg", "locale_code": "pt_BR"}',
    '2026-03-11 08:46:50'
);
INSERT OR IGNORE INTO web_profiles (
    id, name, temporary, flow_config, input_fields, presentation, created_at
) VALUES (
    'XP-L2M7-AB3D-EFGH-5P8T',
    'Digital Services Platform',
    0,
    '{"landing_page_type": "Login", "user_action": "commit", "return_uri_http_method": "GET"}',
    '{"no_shipping": 1, "address_override": 0}',
    '{"brand_name": "Digital Services Hub", "logo_image": "https://digitalservices.com/brand/hub-logo.png", "locale_code": "zh_CN"}',
    '2026-02-21 08:46:50'
);
INSERT OR IGNORE INTO web_profiles (
    id, name, temporary, flow_config, input_fields, presentation, created_at
) VALUES (
    'XP-M3N8-BC4E-FGHI-6Q9U',
    'Test Profile 18',
    0,
    '{"landing_page_type": "Login", "user_action": "continue", "return_uri_http_method": "GET"}',
    '{"no_shipping": 0, "address_override": 0}',
    '{"brand_name": "Test Store 18", "logo_image": "https://teststore18.com/logo.png", "locale_code": "FR"}',
    '2026-03-14 08:46:50'
);
INSERT OR IGNORE INTO web_profiles (
    id, name, temporary, flow_config, input_fields, presentation, created_at
) VALUES (
    'XP-N4O9-CD5F-GHIJ-7R0V',
    'Test Profile 19',
    0,
    '{"landing_page_type": "Billing", "user_action": "commit", "return_uri_http_method": "POST"}',
    '{"no_shipping": 1, "address_override": 1}',
    '{"brand_name": "Test Store 19", "logo_image": "https://teststore19.com/logo.jpg", "locale_code": "IT"}',
    '2026-03-13 08:46:50'
);
INSERT OR IGNORE INTO web_profiles (
    id, name, temporary, flow_config, input_fields, presentation, created_at
) VALUES (
    'XP-O5P0-DE6G-HIJK-8S1W',
    'Test Profile 20',
    0,
    '{"landing_page_type": "Login", "bank_txn_pending_url": "https://teststore20.com/pending", "user_action": "commit", "return_uri_http_method": "GET"}',
    '{"no_shipping": 2, "address_override": 0}',
    '{"brand_name": "Test Store 20", "logo_image": "https://teststore20.com/logo.png", "locale_code": "ES"}',
    '2026-03-12 08:46:50'
);
INSERT OR IGNORE INTO web_profiles (
    id, name, temporary, flow_config, input_fields, presentation, created_at
) VALUES (
    'XP-P6Q1-EF7H-IJKL-9T2X',
    'Test Profile 21 - Should Not Appear',
    0,
    '{"landing_page_type": "Billing", "user_action": "continue", "return_uri_http_method": "POST"}',
    '{"no_shipping": 0, "address_override": 1}',
    '{"brand_name": "Test Store 21", "logo_image": "https://teststore21.com/logo.gif", "locale_code": "NL"}',
    '2026-03-11 08:46:50'
);

-- Orders table
INSERT INTO orders (         id, status, intent, create_time, update_time, return_url, cancel_url, brand_name, locale, landing_page, shipping_preference, user_action, prefer, paypal_request_id, paypal_partner_attribution_id, paypal_client_metadata_id, paypal_auth_assertion       ) VALUES (         'E25FB2BB78AC405C', 'PAYER_ACTION_REQUIRED', 'AUTHORIZE', '2026-02-18 08:46:50', '2026-02-19 22:46:50', 'https://example.com/return/E25FB2BB78AC405C', 'https://example.com/cancel/E25FB2BB78AC405C', 'Brand 0', 'en-US', 'LOGIN', 'NO_SHIPPING', 'CONTINUE', 'return=minimal', '1bd0f935-e0d7-4d05-842b-4a91b9baa21b', 'PARTNER-0000', 'CLIENTMETA-0000', 'AUTHASSERT-0000'       );
INSERT INTO orders (         id, status, intent, create_time, update_time, return_url, cancel_url, brand_name, locale, landing_page, shipping_preference, user_action, prefer, paypal_request_id, paypal_partner_attribution_id, paypal_client_metadata_id, paypal_auth_assertion       ) VALUES (         '830375A8BB0B4888', 'CREATED', 'CAPTURE', '2026-02-19 08:46:50', '2026-02-20 10:46:50', 'https://example.com/return/830375A8BB0B4888', 'https://example.com/cancel/830375A8BB0B4888', 'Brand 1', 'en-US', 'BILLING', 'SET_PROVIDED_ADDRESS', 'PAY_NOW', 'return=minimal', '60aa750a-e46d-4ba4-8749-602acde990ff', 'PARTNER-0001', 'CLIENTMETA-0001', 'AUTHASSERT-0001'       );
INSERT INTO orders (         id, status, intent, create_time, update_time, return_url, cancel_url, brand_name, locale, landing_page, shipping_preference, user_action, prefer, paypal_request_id, paypal_partner_attribution_id, paypal_client_metadata_id, paypal_auth_assertion       ) VALUES (         '08507E79732D426F', 'VOIDED', 'CAPTURE', '2026-02-28 08:46:50', '2026-02-28 13:46:50', 'https://example.com/return/08507E79732D426F', 'https://example.com/cancel/08507E79732D426F', 'Brand 2', 'en-US', 'BILLING', 'SET_PROVIDED_ADDRESS', 'PAY_NOW', 'return=minimal', '694ba126-6bb2-458d-a8d7-43846ef9ed02', 'PARTNER-0002', 'CLIENTMETA-0002', 'AUTHASSERT-0002'       );
INSERT INTO orders (         id, status, intent, create_time, update_time, return_url, cancel_url, brand_name, locale, landing_page, shipping_preference, user_action, prefer, paypal_request_id, paypal_partner_attribution_id, paypal_client_metadata_id, paypal_auth_assertion       ) VALUES (         '235672D1819747F5', 'PAYER_ACTION_REQUIRED', 'AUTHORIZE', '2026-03-14 08:46:50', '2026-03-14 17:46:50', 'https://example.com/return/235672D1819747F5', 'https://example.com/cancel/235672D1819747F5', 'Brand 3', 'en-US', 'BILLING', 'SET_PROVIDED_ADDRESS', 'PAY_NOW', 'return=minimal', 'a021601a-2ded-4737-a480-7ccc470b6e79', 'PARTNER-0003', 'CLIENTMETA-0003', 'AUTHASSERT-0003'       );
INSERT INTO orders (         id, status, intent, create_time, update_time, return_url, cancel_url, brand_name, locale, landing_page, shipping_preference, user_action, prefer, paypal_request_id, paypal_partner_attribution_id, paypal_client_metadata_id, paypal_auth_assertion       ) VALUES (         'B27A59756AA2440C', 'VOIDED', 'AUTHORIZE', '2026-03-17 08:46:50', '2026-03-17 22:46:50', 'https://example.com/return/B27A59756AA2440C', 'https://example.com/cancel/B27A59756AA2440C', 'Brand 4', 'en-US', 'BILLING', 'GET_FROM_FILE', 'CONTINUE', 'return=minimal', 'fa7284d2-e246-4354-bc8d-e77ed0b8df0c', 'PARTNER-0004', 'CLIENTMETA-0004', 'AUTHASSERT-0004'       );
INSERT INTO orders (         id, status, intent, create_time, update_time, return_url, cancel_url, brand_name, locale, landing_page, shipping_preference, user_action, prefer, paypal_request_id, paypal_partner_attribution_id, paypal_client_metadata_id, paypal_auth_assertion       ) VALUES (         '5DA1E5DC273E4371', 'CREATED', 'AUTHORIZE', '2026-02-22 08:46:50', '2026-02-23 23:46:50', 'https://example.com/return/5DA1E5DC273E4371', 'https://example.com/cancel/5DA1E5DC273E4371', 'Brand 5', 'en-US', 'BILLING', 'NO_SHIPPING', 'PAY_NOW', 'return=representation', '2120d291-38dd-40d0-882b-76078919825f', 'PARTNER-0005', 'CLIENTMETA-0005', 'AUTHASSERT-0005'       );
INSERT INTO orders (         id, status, intent, create_time, update_time, return_url, cancel_url, brand_name, locale, landing_page, shipping_preference, user_action, prefer, paypal_request_id, paypal_partner_attribution_id, paypal_client_metadata_id, paypal_auth_assertion       ) VALUES (         '0DB06D1E82274CB8', 'PAYER_ACTION_REQUIRED', 'CAPTURE', '2026-03-16 08:46:50', '2026-03-18 06:46:50', 'https://example.com/return/0DB06D1E82274CB8', 'https://example.com/cancel/0DB06D1E82274CB8', 'Brand 6', 'en-US', 'BILLING', 'GET_FROM_FILE', 'PAY_NOW', 'return=minimal', '826d30ec-ab43-4f35-a789-59c8c041d8ae', 'PARTNER-0006', 'CLIENTMETA-0006', 'AUTHASSERT-0006'       );
INSERT INTO orders (         id, status, intent, create_time, update_time, return_url, cancel_url, brand_name, locale, landing_page, shipping_preference, user_action, prefer, paypal_request_id, paypal_partner_attribution_id, paypal_client_metadata_id, paypal_auth_assertion       ) VALUES (         '44655AAC87C44BB5', 'VOIDED', 'CAPTURE', '2026-02-20 08:46:50', '2026-02-21 22:46:50', 'https://example.com/return/44655AAC87C44BB5', 'https://example.com/cancel/44655AAC87C44BB5', 'Brand 7', 'en-US', 'BILLING', 'NO_SHIPPING', 'CONTINUE', 'return=representation', 'f2fbfd23-38a5-46ec-8f6a-7b2b9f342618', 'PARTNER-0007', 'CLIENTMETA-0007', 'AUTHASSERT-0007'       );
INSERT INTO orders (         id, status, intent, create_time, update_time, return_url, cancel_url, brand_name, locale, landing_page, shipping_preference, user_action, prefer, paypal_request_id, paypal_partner_attribution_id, paypal_client_metadata_id, paypal_auth_assertion       ) VALUES (         '4D5437A81E9A4C8B', 'CREATED', 'AUTHORIZE', '2026-03-09 08:46:50', '2026-03-10 07:46:50', 'https://example.com/return/4D5437A81E9A4C8B', 'https://example.com/cancel/4D5437A81E9A4C8B', 'Brand 8', 'en-US', 'LOGIN', 'SET_PROVIDED_ADDRESS', 'PAY_NOW', 'return=minimal', 'e6dbaf4a-e9c4-4c43-ae18-a6fe56321e01', 'PARTNER-0008', 'CLIENTMETA-0008', 'AUTHASSERT-0008'       );
INSERT INTO orders (         id, status, intent, create_time, update_time, return_url, cancel_url, brand_name, locale, landing_page, shipping_preference, user_action, prefer, paypal_request_id, paypal_partner_attribution_id, paypal_client_metadata_id, paypal_auth_assertion       ) VALUES (         '973A31CFD7354548', 'COMPLETED', 'CAPTURE', '2026-02-17 08:46:50', '2026-02-18 09:46:50', 'https://example.com/return/973A31CFD7354548', 'https://example.com/cancel/973A31CFD7354548', 'Brand 9', 'en-US', 'LOGIN', 'NO_SHIPPING', 'CONTINUE', 'return=minimal', '465c31e8-c1e6-415c-bc54-596c8ca587cb', 'PARTNER-0009', 'CLIENTMETA-0009', 'AUTHASSERT-0009'       );
-- Purchase Units table
INSERT INTO purchase_units (         id, order_id, reference_id, description, custom_id, invoice_id, soft_descriptor, currency_code, value, amount_breakdown, shipping_name, shipping_address, payee, supplementary_data, payment_instruction       ) VALUES (         '477F283B86304397', 'E25FB2BB78AC405C', 'REF-0000', 'Order 0 description', 'CUST-0000', 'INV-000000', 'SOFT0000', 'USD', '504', '{"item_total": {"currency_code": "USD", "value": "878"}, "shipping": {"currency_code": "USD", "value": "29"}, "tax_total": {"currency_code": "USD", "value": "32"}}', '{"full_name": "User0 Test0"}', '{"address_line_1": "0 Main St", "address_line_2": "Apt 0", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94100", "country_code": "CA"}', '{"email_address": "user0@example.com", "merchant_id": "MERCHANT0000"}', '{"note": "Supplementary note 0"}', '{"disbursement_mode": "INSTANT"}'       );
INSERT INTO purchase_units (         id, order_id, reference_id, description, custom_id, invoice_id, soft_descriptor, currency_code, value, amount_breakdown, shipping_name, shipping_address, payee, supplementary_data, payment_instruction       ) VALUES (         '75BC8588293145B5', '830375A8BB0B4888', 'REF-0001', 'Order 1 description', 'CUST-0001', 'INV-000001', 'SOFT0001', 'USD', '1076', '{"item_total": {"currency_code": "USD", "value": "369"}, "shipping": {"currency_code": "USD", "value": "29"}, "tax_total": {"currency_code": "USD", "value": "80"}}', '{"full_name": "User1 Test1"}', '{"address_line_1": "1 Main St", "address_line_2": "Apt 1", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94101", "country_code": "CA"}', '{"email_address": "user1@example.com", "merchant_id": "MERCHANT0001"}', '{"note": "Supplementary note 1"}', '{"disbursement_mode": "INSTANT"}'       );
INSERT INTO purchase_units (         id, order_id, reference_id, description, custom_id, invoice_id, soft_descriptor, currency_code, value, amount_breakdown, shipping_name, shipping_address, payee, supplementary_data, payment_instruction       ) VALUES (         '79BF1903C1964A1C', '08507E79732D426F', 'REF-0002', 'Order 2 description', 'CUST-0002', 'INV-000002', 'SOFT0002', 'USD', '1825', '{"item_total": {"currency_code": "USD", "value": "958"}, "shipping": {"currency_code": "USD", "value": "9"}, "tax_total": {"currency_code": "USD", "value": "17"}}', '{"full_name": "User2 Test2"}', '{"address_line_1": "2 Main St", "address_line_2": "Apt 2", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94102", "country_code": "US"}', '{"email_address": "user2@example.com", "merchant_id": "MERCHANT0002"}', '{"note": "Supplementary note 2"}', '{"disbursement_mode": "INSTANT"}'       );
INSERT INTO purchase_units (         id, order_id, reference_id, description, custom_id, invoice_id, soft_descriptor, currency_code, value, amount_breakdown, shipping_name, shipping_address, payee, supplementary_data, payment_instruction       ) VALUES (         '4A332CBBB04C4F6C', '235672D1819747F5', 'REF-0003', 'Order 3 description', 'CUST-0003', 'INV-000003', 'SOFT0003', 'USD', '154', '{"item_total": {"currency_code": "USD", "value": "695"}, "shipping": {"currency_code": "USD", "value": "19"}, "tax_total": {"currency_code": "USD", "value": "47"}}', '{"full_name": "User3 Test3"}', '{"address_line_1": "3 Main St", "address_line_2": "Apt 3", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94103", "country_code": "GB"}', '{"email_address": "user3@example.com", "merchant_id": "MERCHANT0003"}', '{"note": "Supplementary note 3"}', '{"disbursement_mode": "INSTANT"}'       );
INSERT INTO purchase_units (         id, order_id, reference_id, description, custom_id, invoice_id, soft_descriptor, currency_code, value, amount_breakdown, shipping_name, shipping_address, payee, supplementary_data, payment_instruction       ) VALUES (         'C8076E70EBC84471', 'B27A59756AA2440C', 'REF-0004', 'Order 4 description', 'CUST-0004', 'INV-000004', 'SOFT0004', 'USD', '1730', '{"item_total": {"currency_code": "USD", "value": "466"}, "shipping": {"currency_code": "USD", "value": "45"}, "tax_total": {"currency_code": "USD", "value": "53"}}', '{"full_name": "User4 Test4"}', '{"address_line_1": "4 Main St", "address_line_2": "Apt 4", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94104", "country_code": "US"}', '{"email_address": "user4@example.com", "merchant_id": "MERCHANT0004"}', '{"note": "Supplementary note 4"}', '{"disbursement_mode": "INSTANT"}'       );
INSERT INTO purchase_units (         id, order_id, reference_id, description, custom_id, invoice_id, soft_descriptor, currency_code, value, amount_breakdown, shipping_name, shipping_address, payee, supplementary_data, payment_instruction       ) VALUES (         'D4B35F49617447B7', '5DA1E5DC273E4371', 'REF-0005', 'Order 5 description', 'CUST-0005', 'INV-000005', 'SOFT0005', 'USD', '1702', '{"item_total": {"currency_code": "USD", "value": "951"}, "shipping": {"currency_code": "USD", "value": "43"}, "tax_total": {"currency_code": "USD", "value": "87"}}', '{"full_name": "User5 Test5"}', '{"address_line_1": "5 Main St", "address_line_2": "Apt 5", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94105", "country_code": "US"}', '{"email_address": "user5@example.com", "merchant_id": "MERCHANT0005"}', '{"note": "Supplementary note 5"}', '{"disbursement_mode": "INSTANT"}'       );
INSERT INTO purchase_units (         id, order_id, reference_id, description, custom_id, invoice_id, soft_descriptor, currency_code, value, amount_breakdown, shipping_name, shipping_address, payee, supplementary_data, payment_instruction       ) VALUES (         '3A7FC2D89B054F34', '0DB06D1E82274CB8', 'REF-0006', 'Order 6 description', 'CUST-0006', 'INV-000006', 'SOFT0006', 'USD', '1250', '{"item_total": {"currency_code": "USD", "value": "845"}, "shipping": {"currency_code": "USD", "value": "36"}, "tax_total": {"currency_code": "USD", "value": "1"}}', '{"full_name": "User6 Test6"}', '{"address_line_1": "6 Main St", "address_line_2": "Apt 6", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94106", "country_code": "AU"}', '{"email_address": "user6@example.com", "merchant_id": "MERCHANT0006"}', '{"note": "Supplementary note 6"}', '{"disbursement_mode": "INSTANT"}'       );
INSERT INTO purchase_units (         id, order_id, reference_id, description, custom_id, invoice_id, soft_descriptor, currency_code, value, amount_breakdown, shipping_name, shipping_address, payee, supplementary_data, payment_instruction       ) VALUES (         'DB187D9422FA4BEA', '44655AAC87C44BB5', 'REF-0007', 'Order 7 description', 'CUST-0007', 'INV-000007', 'SOFT0007', 'USD', '1273', '{"item_total": {"currency_code": "USD", "value": "705"}, "shipping": {"currency_code": "USD", "value": "21"}, "tax_total": {"currency_code": "USD", "value": "97"}}', '{"full_name": "User7 Test7"}', '{"address_line_1": "7 Main St", "address_line_2": "Apt 7", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94107", "country_code": "US"}', '{"email_address": "user7@example.com", "merchant_id": "MERCHANT0007"}', '{"note": "Supplementary note 7"}', '{"disbursement_mode": "INSTANT"}'       );
INSERT INTO purchase_units (         id, order_id, reference_id, description, custom_id, invoice_id, soft_descriptor, currency_code, value, amount_breakdown, shipping_name, shipping_address, payee, supplementary_data, payment_instruction       ) VALUES (         'FADD9FDE9F594EA2', '4D5437A81E9A4C8B', 'REF-0008', 'Order 8 description', 'CUST-0008', 'INV-000008', 'SOFT0008', 'USD', '180', '{"item_total": {"currency_code": "USD", "value": "920"}, "shipping": {"currency_code": "USD", "value": "39"}, "tax_total": {"currency_code": "USD", "value": "100"}}', '{"full_name": "User8 Test8"}', '{"address_line_1": "8 Main St", "address_line_2": "Apt 8", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94108", "country_code": "US"}', '{"email_address": "user8@example.com", "merchant_id": "MERCHANT0008"}', '{"note": "Supplementary note 8"}', '{"disbursement_mode": "INSTANT"}'       );
INSERT INTO purchase_units (         id, order_id, reference_id, description, custom_id, invoice_id, soft_descriptor, currency_code, value, amount_breakdown, shipping_name, shipping_address, payee, supplementary_data, payment_instruction       ) VALUES (         '83E9966739924B26', '973A31CFD7354548', 'REF-0009', 'Order 9 description', 'CUST-0009', 'INV-000009', 'SOFT0009', 'USD', '1023', '{"item_total": {"currency_code": "USD", "value": "165"}, "shipping": {"currency_code": "USD", "value": "15"}, "tax_total": {"currency_code": "USD", "value": "81"}}', '{"full_name": "User9 Test9"}', '{"address_line_1": "9 Main St", "address_line_2": "Apt 9", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94109", "country_code": "AU"}', '{"email_address": "user9@example.com", "merchant_id": "MERCHANT0009"}', '{"note": "Supplementary note 9"}', '{"disbursement_mode": "INSTANT"}'       );
-- Payers table
INSERT INTO payers (         id, order_id, email_address, payer_id, name_prefix, given_name, middle_name, surname, name_suffix, full_name, phone_type, phone_country_code, phone_national_number, phone_extension, address       ) VALUES (         'C4D45DD178EC43A0', 'E25FB2BB78AC405C', 'user0@example.com', 'PAYER000000', 'Mr.', 'User0', 'Middle0', 'Test0', 'Jr.', 'User0 Middle0 Test0', 'None', '+1', '5550000000', '123', '{"address_line_1": "0 Main St", "address_line_2": "Apt 0", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94100", "country_code": "CA"}'       );
INSERT INTO payers (         id, order_id, email_address, payer_id, name_prefix, given_name, middle_name, surname, name_suffix, full_name, phone_type, phone_country_code, phone_national_number, phone_extension, address       ) VALUES (         '5E6ACC551FEC4811', '830375A8BB0B4888', 'user1@example.com', 'PAYER000001', 'Mr.', 'User1', 'Middle1', 'Test1', 'Jr.', 'User1 Middle1 Test1', 'WORK', '+1', '5550000001', '123', '{"address_line_1": "1 Main St", "address_line_2": "Apt 1", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94101", "country_code": "CA"}'       );
INSERT INTO payers (         id, order_id, email_address, payer_id, name_prefix, given_name, middle_name, surname, name_suffix, full_name, phone_type, phone_country_code, phone_national_number, phone_extension, address       ) VALUES (         '0746B42F527D4B83', '08507E79732D426F', 'user2@example.com', 'PAYER000002', 'Mr.', 'User2', 'Middle2', 'Test2', 'Jr.', 'User2 Middle2 Test2', 'HOME', '+1', '5550000002', '123', '{"address_line_1": "2 Main St", "address_line_2": "Apt 2", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94102", "country_code": "US"}'       );
INSERT INTO payers (         id, order_id, email_address, payer_id, name_prefix, given_name, middle_name, surname, name_suffix, full_name, phone_type, phone_country_code, phone_national_number, phone_extension, address       ) VALUES (         '0D958AC9B7214228', '235672D1819747F5', 'user3@example.com', 'PAYER000003', 'Mr.', 'User3', 'Middle3', 'Test3', 'Jr.', 'User3 Middle3 Test3', 'WORK', '+1', '5550000003', '123', '{"address_line_1": "3 Main St", "address_line_2": "Apt 3", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94103", "country_code": "US"}'       );
INSERT INTO payers (         id, order_id, email_address, payer_id, name_prefix, given_name, middle_name, surname, name_suffix, full_name, phone_type, phone_country_code, phone_national_number, phone_extension, address       ) VALUES (         'EB442BAACCA24F36', 'B27A59756AA2440C', 'user4@example.com', 'PAYER000004', 'Mr.', 'User4', 'Middle4', 'Test4', 'Jr.', 'User4 Middle4 Test4', 'None', '+1', '5550000004', '123', '{"address_line_1": "4 Main St", "address_line_2": "Apt 4", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94104", "country_code": "GB"}'       );
INSERT INTO payers (         id, order_id, email_address, payer_id, name_prefix, given_name, middle_name, surname, name_suffix, full_name, phone_type, phone_country_code, phone_national_number, phone_extension, address       ) VALUES (         '8A36DCFA3D23478A', '5DA1E5DC273E4371', 'user5@example.com', 'PAYER000005', 'Mr.', 'User5', 'Middle5', 'Test5', 'Jr.', 'User5 Middle5 Test5', 'WORK', '+1', '5550000005', '123', '{"address_line_1": "5 Main St", "address_line_2": "Apt 5", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94105", "country_code": "CA"}'       );
INSERT INTO payers (         id, order_id, email_address, payer_id, name_prefix, given_name, middle_name, surname, name_suffix, full_name, phone_type, phone_country_code, phone_national_number, phone_extension, address       ) VALUES (         '8EC9025C474F405A', '0DB06D1E82274CB8', 'user6@example.com', 'PAYER000006', 'Mr.', 'User6', 'Middle6', 'Test6', 'Jr.', 'User6 Middle6 Test6', 'HOME', '+1', '5550000006', '123', '{"address_line_1": "6 Main St", "address_line_2": "Apt 6", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94106", "country_code": "CA"}'       );
INSERT INTO payers (         id, order_id, email_address, payer_id, name_prefix, given_name, middle_name, surname, name_suffix, full_name, phone_type, phone_country_code, phone_national_number, phone_extension, address       ) VALUES (         'B1748B5FB41A4965', '44655AAC87C44BB5', 'user7@example.com', 'PAYER000007', 'Mr.', 'User7', 'Middle7', 'Test7', 'Jr.', 'User7 Middle7 Test7', 'None', '+1', '5550000007', '123', '{"address_line_1": "7 Main St", "address_line_2": "Apt 7", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94107", "country_code": "AU"}'       );
INSERT INTO payers (         id, order_id, email_address, payer_id, name_prefix, given_name, middle_name, surname, name_suffix, full_name, phone_type, phone_country_code, phone_national_number, phone_extension, address       ) VALUES (         'E2FBC87B52C648EB', '4D5437A81E9A4C8B', 'user8@example.com', 'PAYER000008', 'Mr.', 'User8', 'Middle8', 'Test8', 'Jr.', 'User8 Middle8 Test8', 'WORK', '+1', '5550000008', '123', '{"address_line_1": "8 Main St", "address_line_2": "Apt 8", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94108", "country_code": "US"}'       );
INSERT INTO payers (         id, order_id, email_address, payer_id, name_prefix, given_name, middle_name, surname, name_suffix, full_name, phone_type, phone_country_code, phone_national_number, phone_extension, address       ) VALUES (         '21C18B90E2DF45F2', '973A31CFD7354548', 'user9@example.com', 'PAYER000009', 'Mr.', 'User9', 'Middle9', 'Test9', 'Jr.', 'User9 Middle9 Test9', 'WORK', '+1', '5550000009', '123', '{"address_line_1": "9 Main St", "address_line_2": "Apt 9", "admin_area_1": "CA", "admin_area_2": "San Francisco", "postal_code": "94109", "country_code": "GB"}'       );
-- Order Status History table
INSERT INTO order_status_history (         id, order_id, status, status_time, created_at       ) VALUES (         '53D334B6240B4AF6', 'E25FB2BB78AC405C', 'PAYER_ACTION_REQUIRED', '2026-02-18 08:46:50', '2026-02-18 08:46:50'       );
INSERT INTO order_status_history (         id, order_id, status, status_time, created_at       ) VALUES (         'A53C8F8C598142A9', '830375A8BB0B4888', 'CREATED', '2026-02-19 08:46:50', '2026-02-19 08:46:50'       );
INSERT INTO order_status_history (         id, order_id, status, status_time, created_at       ) VALUES (         'F2A4D1ABAEF141B6', '08507E79732D426F', 'VOIDED', '2026-02-28 08:46:50', '2026-02-28 08:46:50'       );
INSERT INTO order_status_history (         id, order_id, status, status_time, created_at       ) VALUES (         '2900711B2F8A4C2E', '235672D1819747F5', 'PAYER_ACTION_REQUIRED', '2026-03-14 08:46:50', '2026-03-14 08:46:50'       );
INSERT INTO order_status_history (         id, order_id, status, status_time, created_at       ) VALUES (         '283E0CF5360A45E4', 'B27A59756AA2440C', 'VOIDED', '2026-03-17 08:46:50', '2026-03-17 08:46:50'       );
INSERT INTO order_status_history (         id, order_id, status, status_time, created_at       ) VALUES (         'FB292E181CB8483F', '5DA1E5DC273E4371', 'CREATED', '2026-02-22 08:46:50', '2026-02-22 08:46:50'       );
INSERT INTO order_status_history (         id, order_id, status, status_time, created_at       ) VALUES (         '094838DFEA18446E', '0DB06D1E82274CB8', 'PAYER_ACTION_REQUIRED', '2026-03-16 08:46:50', '2026-03-16 08:46:50'       );
INSERT INTO order_status_history (         id, order_id, status, status_time, created_at       ) VALUES (         'D17CCC3D07FD4D7E', '44655AAC87C44BB5', 'VOIDED', '2026-02-20 08:46:50', '2026-02-20 08:46:50'       );
INSERT INTO order_status_history (         id, order_id, status, status_time, created_at       ) VALUES (         '04A3636092604994', '4D5437A81E9A4C8B', 'CREATED', '2026-03-09 08:46:50', '2026-03-09 08:46:50'       );
INSERT INTO order_status_history (         id, order_id, status, status_time, created_at       ) VALUES (         '4932C5D42A5A4ABE', '973A31CFD7354548', 'COMPLETED', '2026-02-17 08:46:50', '2026-02-17 08:46:50'       );
-- PayPal Payments - Authorizations and Captures
-- Realistic production-like payment data

INSERT INTO payment_authorizations (id, status, amount_currency_code, amount_value, 
        invoice_id, custom_id, create_time, update_time) VALUES (
        '3H645393CX485670N', 'CREATED', 'USD', '249.99',
        'INV-2024-000123', 'ECOMM-ORDER-456789',
        datetime('now'), datetime('now'));
INSERT INTO payment_authorizations (id, status, amount_currency_code, amount_value, 
        invoice_id, custom_id, create_time, update_time) VALUES (
        '8JW83475MT098765A', 'CREATED', 'USD', '39.95',
        'SUB-2024-003456', 'SUBSCRIPTION-MONTHLY-789',
        datetime('now'), datetime('now'));
INSERT INTO payment_authorizations (id, status, amount_currency_code, amount_value, 
        invoice_id, custom_id, create_time, update_time) VALUES (
        '4R789012QP567834C', 'CAPTURED', 'USD', '1299.00',
        'INV-2024-000789', 'ELECTRONICS-ORDER-123456',
        datetime('now'), datetime('now'));
INSERT INTO payment_authorizations (id, status, amount_currency_code, amount_value, 
        invoice_id, custom_id, create_time, update_time) VALUES (
        '6T234567HK890123D', 'CREATED', 'EUR', '89.50',
        'INV-2024-001234', 'EU-ORDER-789012',
        datetime('now'), datetime('now'));
INSERT INTO payment_authorizations (id, status, amount_currency_code, amount_value, 
        invoice_id, custom_id, create_time, update_time) VALUES (
        '9S567890MN234567E', 'PARTIALLY_CAPTURED', 'USD', '500.00',
        'INV-2024-002345', 'MULTI-ITEM-ORDER-345678',
        datetime('now'), datetime('now'));
INSERT INTO payment_authorizations (id, status, amount_currency_code, amount_value, 
        invoice_id, custom_id, create_time, update_time) VALUES (
        '2C890123PQ345678F', 'DENIED', 'USD', '75.25',
        'INV-2024-003456', 'SUSPICIOUS-ORDER-456789',
        datetime('now'), datetime('now'));
INSERT INTO payment_authorizations (id, status, amount_currency_code, amount_value, 
        invoice_id, custom_id, create_time, update_time) VALUES (
        '7F123456RS678901G', 'EXPIRED', 'USD', '199.99',
        'INV-2024-000999', 'ABANDONED-CART-567890',
        datetime('now'), datetime('now'));
INSERT INTO payment_authorizations (id, status, amount_currency_code, amount_value, 
        invoice_id, custom_id, create_time, update_time) VALUES (
        '5E456789TU012345H', 'VOIDED', 'GBP', '150.75',
        'INV-2024-001111', 'CANCELLED-ORDER-678901',
        datetime('now'), datetime('now'));

INSERT INTO authorization_captures (id, authorization_id, status, 
        amount_currency_code, amount_value, final_capture, 
        create_time, update_time) VALUES (
        '8RC75493XY567890A', '4R789012QP567834C', 'COMPLETED',
        'USD', '1299.00', 
        TRUE,
        datetime('now'), datetime('now'));
INSERT INTO authorization_captures (id, authorization_id, status, 
        amount_currency_code, amount_value, final_capture, 
        create_time, update_time) VALUES (
        '9SC86504AB678901B', '9S567890MN234567E', 'COMPLETED',
        'USD', '300.00', 
        FALSE,
        datetime('now'), datetime('now'));
INSERT INTO authorization_captures (id, authorization_id, status, 
        amount_currency_code, amount_value, final_capture, 
        create_time, update_time) VALUES (
        '1TD97615BC789012C', '9S567890MN234567E', 'COMPLETED',
        'USD', '150.00', 
        FALSE,
        datetime('now'), datetime('now'));

-- Total Authorizations: 8
-- Total Captures: 3
-- PayPal Payouts - Batch Payments
-- Regular payout batches and items

-- Payout Batches
INSERT INTO payout_batches (
    id, sender_batch_id, payout_batch_id, tenant_id, recipient_type, email_subject, 
    email_message, note, batch_status, total_amount, total_fee, currency, 
    total_items, processed_items, errors_count, time_created, time_completed
) VALUES (
    'PAYOUTS-001',
    'PAYROLL-202412-001',
    'PB-8K2L4M6N8P0Q2R4S',
    'DEFAULT-MERCHANT',
    'EMAIL',
    'Your Payment Has Been Processed',
    'Your payment has been successfully processed and sent to your account.',
    'Automated payout batch',
    'SUCCESS',
    16500.0,
    25.00,
    'USD',
    3,
    3,
    0,
    '2026-03-18 08:46:52',
    '2026-03-18 06:46:52'
);
INSERT INTO payout_batches (
    id, sender_batch_id, payout_batch_id, tenant_id, recipient_type, email_subject, 
    email_message, note, batch_status, total_amount, total_fee, currency, 
    total_items, processed_items, errors_count, time_created, time_completed
) VALUES (
    'PAYOUTS-002',
    'AFFILIATE-COMM-20241201',
    'PB-9T3U5V7W9X1Y3Z5A',
    'DEFAULT-MERCHANT',
    'EMAIL',
    'Your Payment Has Been Processed',
    'Your payment has been successfully processed and sent to your account.',
    'Automated payout batch',
    'PROCESSING',
    2145.75,
    25.00,
    'USD',
    5,
    3,
    0,
    '2026-03-18 08:46:52',
    NULL
);
INSERT INTO payout_batches (
    id, sender_batch_id, payout_batch_id, tenant_id, recipient_type, email_subject, 
    email_message, note, batch_status, total_amount, total_fee, currency, 
    total_items, processed_items, errors_count, time_created, time_completed
) VALUES (
    'PAYOUTS-003',
    'MARKETPLACE-20241201-1430',
    'PB-2B4C6D8E0F2G4H6I',
    'DEFAULT-MERCHANT',
    'EMAIL',
    'Your Payment Has Been Processed',
    'Your payment has been successfully processed and sent to your account.',
    'Automated payout batch',
    'PENDING',
    8923.45,
    25.00,
    'USD',
    10,
    0,
    0,
    '2026-03-18 08:46:52',
    NULL
);

-- Payout Items
INSERT INTO payout_items (
    id, payout_batch_id, payout_item_id, tenant_id, sender_item_id, recipient_type,
    receiver, amount, currency, fee_amount, fee_currency, transaction_status,
    note, time_processed
) VALUES (
    'PI-001',
    'PAYOUTS-001',
    '5UL43624FH021463C',
    'DEFAULT-MERCHANT',
    'EMP-001-DEC2024',
    'EMAIL',
    'john.doe@techcompany.com',
    5500.0,
    'USD',
    1.00,
    'USD',
    'SUCCESS',
    'December 2024 salary - Software Engineer',
    '2026-03-18 07:16:52'
);
INSERT INTO payout_items (
    id, payout_batch_id, payout_item_id, tenant_id, sender_item_id, recipient_type,
    receiver, amount, currency, fee_amount, fee_currency, transaction_status,
    note, time_processed
) VALUES (
    'PI-002',
    'PAYOUTS-001',
    '6VM54735GI132574D',
    'DEFAULT-MERCHANT',
    'EMP-002-DEC2024',
    'EMAIL',
    'sarah.johnson@techcompany.com',
    4800.0,
    'USD',
    1.00,
    'USD',
    'SUCCESS',
    'December 2024 salary - Product Manager',
    '2026-03-18 07:16:52'
);
INSERT INTO payout_items (
    id, payout_batch_id, payout_item_id, tenant_id, sender_item_id, recipient_type,
    receiver, amount, currency, fee_amount, fee_currency, transaction_status,
    note, time_processed
) VALUES (
    'PI-003',
    'PAYOUTS-001',
    '7WN65846HJ243685E',
    'DEFAULT-MERCHANT',
    'EMP-003-DEC2024',
    'EMAIL',
    'mike.wilson@techcompany.com',
    6200.0,
    'USD',
    1.00,
    'USD',
    'SUCCESS',
    'December 2024 salary - Senior Developer',
    '2026-03-18 07:16:52'
);
INSERT INTO payout_items (
    id, payout_batch_id, payout_item_id, tenant_id, sender_item_id, recipient_type,
    receiver, amount, currency, fee_amount, fee_currency, transaction_status,
    note, time_processed
) VALUES (
    'PI-004',
    'PAYOUTS-002',
    '8XO76957IK354796F',
    'DEFAULT-MERCHANT',
    'AFF-2024W48-001',
    'EMAIL',
    'affiliate.partner1@gmail.com',
    324.5,
    'USD',
    1.00,
    'USD',
    'SUCCESS',
    'Commission for 45 sales - Week 48',
    '2026-03-18 08:46:52'
);
INSERT INTO payout_items (
    id, payout_batch_id, payout_item_id, tenant_id, sender_item_id, recipient_type,
    receiver, amount, currency, fee_amount, fee_currency, transaction_status,
    note, time_processed
) VALUES (
    'PI-005',
    'PAYOUTS-002',
    '9YP87068JL465807G',
    'DEFAULT-MERCHANT',
    'AFF-2024W48-002',
    'EMAIL',
    'topaffiliate@marketing.com',
    892.75,
    'USD',
    1.00,
    'USD',
    'SUCCESS',
    'Commission for 127 sales - Week 48',
    '2026-03-18 08:46:52'
);
INSERT INTO payout_items (
    id, payout_batch_id, payout_item_id, tenant_id, sender_item_id, recipient_type,
    receiver, amount, currency, fee_amount, fee_currency, transaction_status,
    note, time_processed
) VALUES (
    'PI-006',
    'PAYOUTS-002',
    '0ZQ98179KM576918H',
    'DEFAULT-MERCHANT',
    'AFF-2024W48-003',
    'EMAIL',
    'blogger.reviews@outlook.com',
    156.25,
    'USD',
    1.00,
    'USD',
    'PENDING',
    'Commission for 22 sales - Week 48',
    NULL
);
INSERT INTO payout_items (
    id, payout_batch_id, payout_item_id, tenant_id, sender_item_id, recipient_type,
    receiver, amount, currency, fee_amount, fee_currency, transaction_status,
    note, time_processed
) VALUES (
    'PI-007',
    'PAYOUTS-003',
    '1AR09280LN687019I',
    'DEFAULT-MERCHANT',
    'MKT-20241201-E001',
    'EMAIL',
    'electronics.seller@marketplace.com',
    1245.8,
    'USD',
    1.00,
    'USD',
    'PENDING',
    'Sales earnings for Electronics Store - 38 items sold',
    NULL
);
INSERT INTO payout_items (
    id, payout_batch_id, payout_item_id, tenant_id, sender_item_id, recipient_type,
    receiver, amount, currency, fee_amount, fee_currency, transaction_status,
    note, time_processed
) VALUES (
    'PI-008',
    'PAYOUTS-003',
    '2BS10391MO798120J',
    'DEFAULT-MERCHANT',
    'MKT-20241201-F001',
    'EMAIL',
    'fashion.boutique@sellers.com',
    567.3,
    'USD',
    1.00,
    'USD',
    'PENDING',
    'Sales earnings for Fashion Boutique - 22 items sold',
    NULL
);
INSERT INTO payout_items (
    id, payout_batch_id, payout_item_id, tenant_id, sender_item_id, recipient_type,
    receiver, amount, currency, fee_amount, fee_currency, transaction_status,
    note, time_processed
) VALUES (
    'PI-009',
    'PAYOUTS-003',
    '3CT21402NP809231K',
    'DEFAULT-MERCHANT',
    'MKT-20241201-H001',
    'EMAIL',
    'homegarden.pro@vendor.net',
    892.15,
    'USD',
    1.00,
    'USD',
    'PENDING',
    'Sales earnings for Home & Garden - 45 items sold',
    NULL
);

-- Referenced Payouts - Batch Payments
-- Sample data for referenced_payout_batches and referenced_payout_items tables

-- Referenced Payout Batches
INSERT INTO referenced_payout_batches (
    id, batch_id, sender_batch_id, tenant_id, batch_status, total_items, processed_items, 
    success_items, failed_items, total_amount, currency, total_fee, 
    time_created, time_completed, batch_metadata
) VALUES (
    'RPB-001',
    'REFBATCH-8K2L4M6N8P0Q2R4S',
    'REF-PAYROLL-202412-001',
    'DEFAULT-MERCHANT',
    'SUCCESS',
    3,
    3,
    3,
    0,
    16500.0,
    'USD',
    25.0,
    '2026-03-18 06:46:52',
    '2026-03-18 07:16:52',
    '{"created_by": "referenced_batch_api", "force_async": false, "sync_limit_exceeded": false}'
);
INSERT INTO referenced_payout_batches (
    id, batch_id, sender_batch_id, tenant_id, batch_status, total_items, processed_items, 
    success_items, failed_items, total_amount, currency, total_fee, 
    time_created, time_completed, batch_metadata
) VALUES (
    'RPB-002',
    'REFBATCH-9T3U5V7W9X1Y3Z5A',
    'REF-AFFILIATE-COMM-20241201',
    'DEFAULT-MERCHANT',
    'PROCESSING',
    3,
    3,
    2,
    1,
    2145.75,
    'USD',
    15.5,
    '2026-03-18 07:46:52',
    NULL,
    '{"created_by": "referenced_batch_api", "force_async": true, "sync_limit_exceeded": false}'
);
INSERT INTO referenced_payout_batches (
    id, batch_id, sender_batch_id, tenant_id, batch_status, total_items, processed_items, 
    success_items, failed_items, total_amount, currency, total_fee, 
    time_created, time_completed, batch_metadata
) VALUES (
    'RPB-003',
    'REFBATCH-2B4C6D8E0F2G4H6I',
    'REF-MARKETPLACE-20241201-1430',
    'DEFAULT-MERCHANT',
    'PENDING',
    3,
    0,
    0,
    0,
    8923.45,
    'USD',
    45.0,
    '2026-03-18 08:16:52',
    NULL,
    '{"created_by": "referenced_batch_api", "force_async": false, "sync_limit_exceeded": true}'
);

-- Referenced Payout Items
INSERT INTO referenced_payout_items (
    id, item_id, payout_batch_id, tenant_id, processing_state_status, processing_state_reason,
    reference_id, reference_type, payout_transaction_id, disbursement_transaction_id,
    external_merchant_id, external_reference_id, payout_destination, invoice_id, custom,
    payee_email, payout_amount_value, payout_amount_currency, links, time_created,
    time_updated, item_metadata
) VALUES (
    'RPI-001',
    'ITEM-8K2L4M6N',
    'REFBATCH-8K2L4M6N8P0Q2R4S',
    'DEFAULT-MERCHANT',
    'SUCCESS',
    'PAYOUT_ALREADY_COMPLETED_FOR_REFERENCE',
    'REF-8K2L4M6N',
    'TRANSACTION_ID',
    'PTXN-8K2L4M6N',
    'DTXN-8K2L4M6N',
    'MERCHANT-8K2L',
    'EXT-8K2L4M',
    'DEST-8K2L4M6N8P0Q2R4S',
    'INV-8K2L4M',
    'Employee salary payout - December 2024',
    'john.doe@techcompany.com',
    '5500.00',
    'USD',
    '[]',
    '2026-03-18 06:46:52',
    '2026-03-18 07:16:52',
    '{"employee_id": "EMP-001", "department": "Engineering", "position": "Software Engineer"}'
);
INSERT INTO referenced_payout_items (
    id, item_id, payout_batch_id, tenant_id, processing_state_status, processing_state_reason,
    reference_id, reference_type, payout_transaction_id, disbursement_transaction_id,
    external_merchant_id, external_reference_id, payout_destination, invoice_id, custom,
    payee_email, payout_amount_value, payout_amount_currency, links, time_created,
    time_updated, item_metadata
) VALUES (
    'RPI-002',
    'ITEM-9T3U5V7W',
    'REFBATCH-8K2L4M6N8P0Q2R4S',
    'DEFAULT-MERCHANT',
    'SUCCESS',
    'PAYOUT_ALREADY_COMPLETED_FOR_REFERENCE',
    'REF-9T3U5V7W',
    'TRANSACTION_ID',
    'PTXN-9T3U5V7W',
    'DTXN-9T3U5V7W',
    'MERCHANT-9T3U',
    'EXT-9T3U5V',
    'DEST-9T3U5V7W9X1Y3Z5A',
    'INV-9T3U5V',
    'Employee salary payout - December 2024',
    'sarah.johnson@techcompany.com',
    '4800.00',
    'USD',
    '[]',
    '2026-03-18 06:46:52',
    '2026-03-18 07:16:52',
    '{"employee_id": "EMP-002", "department": "Product", "position": "Product Manager"}'
);
INSERT INTO referenced_payout_items (
    id, item_id, payout_batch_id, tenant_id, processing_state_status, processing_state_reason,
    reference_id, reference_type, payout_transaction_id, disbursement_transaction_id,
    external_merchant_id, external_reference_id, payout_destination, invoice_id, custom,
    payee_email, payout_amount_value, payout_amount_currency, links, time_created,
    time_updated, item_metadata
) VALUES (
    'RPI-003',
    'ITEM-2B4C6D8E',
    'REFBATCH-8K2L4M6N8P0Q2R4S',
    'DEFAULT-MERCHANT',
    'SUCCESS',
    'PAYOUT_ALREADY_COMPLETED_FOR_REFERENCE',
    'REF-2B4C6D8E',
    'TRANSACTION_ID',
    'PTXN-2B4C6D8E',
    'DTXN-2B4C6D8E',
    'MERCHANT-2B4C',
    'EXT-2B4C6D',
    'DEST-2B4C6D8E0F2G4H6I',
    'INV-2B4C6D',
    'Employee salary payout - December 2024',
    'mike.wilson@techcompany.com',
    '6200.00',
    'USD',
    '[]',
    '2026-03-18 06:46:52',
    '2026-03-18 07:16:52',
    '{"employee_id": "EMP-003", "department": "Engineering", "position": "Senior Developer"}'
);
INSERT INTO referenced_payout_items (
    id, item_id, payout_batch_id, tenant_id, processing_state_status, processing_state_reason,
    reference_id, reference_type, payout_transaction_id, disbursement_transaction_id,
    external_merchant_id, external_reference_id, payout_destination, invoice_id, custom,
    payee_email, payout_amount_value, payout_amount_currency, links, time_created,
    time_updated, item_metadata
) VALUES (
    'RPI-004',
    'ITEM-5F7G9H1J',
    'REFBATCH-9T3U5V7W9X1Y3Z5A',
    'DEFAULT-MERCHANT',
    'SUCCESS',
    'PAYOUT_ALREADY_COMPLETED_FOR_REFERENCE',
    'REF-5F7G9H1J',
    'TRANSACTION_ID',
    'PTXN-5F7G9H1J',
    'DTXN-5F7G9H1J',
    'MERCHANT-5F7G',
    'EXT-5F7G9H',
    'DEST-5F7G9H1J3K5L7M9N',
    'INV-5F7G9H',
    'Affiliate commission payout - Week 48',
    'affiliate.partner1@gmail.com',
    '324.50',
    'USD',
    '[]',
    '2026-03-18 07:46:52',
    '2026-03-18 08:01:52',
    '{"affiliate_id": "AFF-001", "sales_count": 45, "commission_rate": "7.5%"}'
);
INSERT INTO referenced_payout_items (
    id, item_id, payout_batch_id, tenant_id, processing_state_status, processing_state_reason,
    reference_id, reference_type, payout_transaction_id, disbursement_transaction_id,
    external_merchant_id, external_reference_id, payout_destination, invoice_id, custom,
    payee_email, payout_amount_value, payout_amount_currency, links, time_created,
    time_updated, item_metadata
) VALUES (
    'RPI-005',
    'ITEM-6G8H0J2K',
    'REFBATCH-9T3U5V7W9X1Y3Z5A',
    'DEFAULT-MERCHANT',
    'SUCCESS',
    'PAYOUT_ALREADY_COMPLETED_FOR_REFERENCE',
    'REF-6G8H0J2K',
    'TRANSACTION_ID',
    'PTXN-6G8H0J2K',
    'DTXN-6G8H0J2K',
    'MERCHANT-6G8H',
    'EXT-6G8H0J',
    'DEST-6G8H0J2K4L6M8N0P',
    'INV-6G8H0J',
    'Affiliate commission payout - Week 48',
    'topaffiliate@marketing.com',
    '892.75',
    'USD',
    '[]',
    '2026-03-18 07:46:52',
    '2026-03-18 08:16:52',
    '{"affiliate_id": "AFF-002", "sales_count": 127, "commission_rate": "7.5%"}'
);
INSERT INTO referenced_payout_items (
    id, item_id, payout_batch_id, tenant_id, processing_state_status, processing_state_reason,
    reference_id, reference_type, payout_transaction_id, disbursement_transaction_id,
    external_merchant_id, external_reference_id, payout_destination, invoice_id, custom,
    payee_email, payout_amount_value, payout_amount_currency, links, time_created,
    time_updated, item_metadata
) VALUES (
    'RPI-006',
    'ITEM-7H9J1K3L',
    'REFBATCH-9T3U5V7W9X1Y3Z5A',
    'DEFAULT-MERCHANT',
    'PROCESSING',
    'PAYOUT_INITIATED',
    'REF-7H9J1K3L',
    'TRANSACTION_ID',
    'PTXN-7H9J1K3L',
    'DTXN-7H9J1K3L',
    'MERCHANT-7H9J',
    'EXT-7H9J1K',
    'DEST-7H9J1K3L5M7N9P1Q',
    'INV-7H9J1K',
    'Affiliate commission payout - Week 48',
    'blogger.reviews@outlook.com',
    '156.25',
    'USD',
    '[]',
    '2026-03-18 07:46:52',
    NULL,
    '{"affiliate_id": "AFF-003", "sales_count": 22, "commission_rate": "7.5%"}'
);
INSERT INTO referenced_payout_items (
    id, item_id, payout_batch_id, tenant_id, processing_state_status, processing_state_reason,
    reference_id, reference_type, payout_transaction_id, disbursement_transaction_id,
    external_merchant_id, external_reference_id, payout_destination, invoice_id, custom,
    payee_email, payout_amount_value, payout_amount_currency, links, time_created,
    time_updated, item_metadata
) VALUES (
    'RPI-007',
    'ITEM-8J0K2L4M',
    'REFBATCH-2B4C6D8E0F2G4H6I',
    'DEFAULT-MERCHANT',
    'PENDING',
    'TRANSACTION_PENDING_FROM_RECEIPIENT',
    'REF-8J0K2L4M',
    'TRANSACTION_ID',
    'PTXN-8J0K2L4M',
    'DTXN-8J0K2L4M',
    'MERCHANT-8J0K',
    'EXT-8J0K2L',
    'DEST-8J0K2L4M6N8P0Q2R',
    'INV-8J0K2L',
    'Marketplace seller payout - Electronics Store',
    'electronics.seller@marketplace.com',
    '1245.80',
    'USD',
    '[]',
    '2026-03-18 08:16:52',
    NULL,
    '{"seller_id": "SELLER-001", "store_type": "Electronics", "items_sold": 38}'
);
INSERT INTO referenced_payout_items (
    id, item_id, payout_batch_id, tenant_id, processing_state_status, processing_state_reason,
    reference_id, reference_type, payout_transaction_id, disbursement_transaction_id,
    external_merchant_id, external_reference_id, payout_destination, invoice_id, custom,
    payee_email, payout_amount_value, payout_amount_currency, links, time_created,
    time_updated, item_metadata
) VALUES (
    'RPI-008',
    'ITEM-9K1L3M5N',
    'REFBATCH-2B4C6D8E0F2G4H6I',
    'DEFAULT-MERCHANT',
    'PENDING',
    'TRANSACTION_PENDING_FROM_RECEIPIENT',
    'REF-9K1L3M5N',
    'TRANSACTION_ID',
    'PTXN-9K1L3M5N',
    'DTXN-9K1L3M5N',
    'MERCHANT-9K1L',
    'EXT-9K1L3M',
    'DEST-9K1L3M5N7P9Q1R3S',
    'INV-9K1L3M',
    'Marketplace seller payout - Fashion Boutique',
    'fashion.boutique@sellers.com',
    '567.30',
    'USD',
    '[]',
    '2026-03-18 08:16:52',
    NULL,
    '{"seller_id": "SELLER-002", "store_type": "Fashion", "items_sold": 22}'
);
INSERT INTO referenced_payout_items (
    id, item_id, payout_batch_id, tenant_id, processing_state_status, processing_state_reason,
    reference_id, reference_type, payout_transaction_id, disbursement_transaction_id,
    external_merchant_id, external_reference_id, payout_destination, invoice_id, custom,
    payee_email, payout_amount_value, payout_amount_currency, links, time_created,
    time_updated, item_metadata
) VALUES (
    'RPI-009',
    'ITEM-0L2M4N6O',
    'REFBATCH-2B4C6D8E0F2G4H6I',
    'DEFAULT-MERCHANT',
    'PENDING',
    'TRANSACTION_PENDING_FROM_RECEIPIENT',
    'REF-0L2M4N6O',
    'TRANSACTION_ID',
    'PTXN-0L2M4N6O',
    'DTXN-0L2M4N6O',
    'MERCHANT-0L2M',
    'EXT-0L2M4N',
    'DEST-0L2M4N6O8P0Q2R4S',
    'INV-0L2M4N',
    'Marketplace seller payout - Home & Garden',
    'homegarden.pro@vendor.net',
    '892.15',
    'USD',
    '[]',
    '2026-03-18 08:16:52',
    NULL,
    '{"seller_id": "SELLER-003", "store_type": "Home & Garden", "items_sold": 45}'
);

INSERT INTO billing_plans (id, product_id, name, description, status, billing_cycles, payment_preferences, taxes, quantity_supported, create_time, update_time)
        VALUES ('P-5ML4271244454362WXNWU5NQ', 'PROD-5YE932MEQK4MS001A', 'Premium Streaming Service - Monthly', 'Ad-free streaming with 4K quality and offline downloads', 'ACTIVE',
        '[{"frequency": {"interval_unit": "MONTH", "interval_count": 1}, "tenure_type": "TRIAL", "sequence": 1, "total_cycles": 1, "pricing_scheme": {"fixed_price": {"currency_code": "USD", "value": "0.00"}}}, {"frequency": {"interval_unit": "MONTH", "interval_count": 1}, "tenure_type": "REGULAR", "sequence": 2, "total_cycles": 0, "pricing_scheme": {"fixed_price": {"currency_code": "USD", "value": "15.99"}}}]', '{"auto_bill_outstanding": true, "setup_fee_failure_action": "CANCEL", "payment_failure_threshold": 3}', '{"percentage": "8.75", "inclusive": false}', False,
        datetime('now'), datetime('now'));
INSERT INTO billing_plans (id, product_id, name, description, status, billing_cycles, payment_preferences, taxes, quantity_supported, create_time, update_time)
        VALUES ('P-82J71283FN512510MLXLLN5Y', 'PROD-6XB24663H4094933LA', 'Professional Software Suite - Annual', 'Complete productivity suite with cloud storage and collaboration tools', 'ACTIVE',
        '[{"frequency": {"interval_unit": "DAY", "interval_count": 7}, "tenure_type": "TRIAL", "sequence": 1, "total_cycles": 1, "pricing_scheme": {"fixed_price": {"currency_code": "USD", "value": "0.00"}}}, {"frequency": {"interval_unit": "YEAR", "interval_count": 1}, "tenure_type": "REGULAR", "sequence": 2, "total_cycles": 0, "pricing_scheme": {"fixed_price": {"currency_code": "USD", "value": "299.99"}}}]', '{"auto_bill_outstanding": true, "setup_fee": {"currency_code": "USD", "value": "25.00"}, "setup_fee_failure_action": "CONTINUE", "payment_failure_threshold": 2}', '{"percentage": "10.25", "inclusive": false}', True,
        datetime('now'), datetime('now'));
INSERT INTO billing_plans (id, product_id, name, description, status, billing_cycles, payment_preferences, taxes, quantity_supported, create_time, update_time)
        VALUES ('P-3RK19283FD5126339LXLLM4A', 'PROD-7YM35774N9055821KA', 'Fitness App Pro - Quarterly', 'Personalized workout plans with nutrition tracking and coach support', 'ACTIVE',
        '[{"frequency": {"interval_unit": "MONTH", "interval_count": 3}, "tenure_type": "REGULAR", "sequence": 1, "total_cycles": 0, "pricing_scheme": {"fixed_price": {"currency_code": "USD", "value": "39.99"}}}]', '{"auto_bill_outstanding": true, "setup_fee_failure_action": "CANCEL", "payment_failure_threshold": 2}', '{"percentage": "5.0", "inclusive": true}', False,
        datetime('now'), datetime('now'));
INSERT INTO billing_plans (id, product_id, name, description, status, billing_cycles, payment_preferences, taxes, quantity_supported, create_time, update_time)
        VALUES ('P-9SX48264VH8429710LXLLNTZ', 'PROD-8ZN46885H3950824LA', 'Cloud Storage Business - Tiered Monthly', 'Scalable cloud storage with enterprise features', 'ACTIVE',
        '[{"frequency": {"interval_unit": "MONTH", "interval_count": 1}, "tenure_type": "REGULAR", "sequence": 1, "total_cycles": 0, "pricing_scheme": {"pricing_model": "TIERED", "tiers": [{"starting_quantity": "1", "ending_quantity": "5", "amount": {"currency_code": "USD", "value": "9.99"}}, {"starting_quantity": "6", "ending_quantity": "20", "amount": {"currency_code": "USD", "value": "7.99"}}, {"starting_quantity": "21", "amount": {"currency_code": "USD", "value": "5.99"}}]}}]', '{"auto_bill_outstanding": true, "setup_fee": {"currency_code": "USD", "value": "49.99"}, "setup_fee_failure_action": "CONTINUE", "payment_failure_threshold": 5}', '{"percentage": "7.5", "inclusive": false}', True,
        datetime('now'), datetime('now'));
INSERT INTO billing_plans (id, product_id, name, description, status, billing_cycles, payment_preferences, taxes, quantity_supported, create_time, update_time)
        VALUES ('P-2UX38475KN3517228LXLLOPA', 'PROD-9AP57996L8062935MA', 'Online Learning Platform - Basic', 'Access to core courses and community forums', 'ACTIVE',
        '[{"frequency": {"interval_unit": "MONTH", "interval_count": 1}, "tenure_type": "TRIAL", "sequence": 1, "total_cycles": 2, "pricing_scheme": {"fixed_price": {"currency_code": "USD", "value": "4.99"}}}, {"frequency": {"interval_unit": "MONTH", "interval_count": 1}, "tenure_type": "REGULAR", "sequence": 2, "total_cycles": 0, "pricing_scheme": {"fixed_price": {"currency_code": "USD", "value": "19.99"}}}]', '{"auto_bill_outstanding": false, "setup_fee_failure_action": "CANCEL", "payment_failure_threshold": 1}', '{"percentage": "5.0", "inclusive": true}', False,
        datetime('now'), datetime('now'));
INSERT INTO billing_plans (id, product_id, name, description, status, billing_cycles, payment_preferences, taxes, quantity_supported, create_time, update_time)
        VALUES ('P-7DC92847PG4038549LXLLPQR', 'PROD-1BQ68997M9173046NA', 'VPN Service Premium - Semi-Annual', 'Secure VPN with unlimited bandwidth and global servers', 'ACTIVE',
        '[{"frequency": {"interval_unit": "MONTH", "interval_count": 6}, "tenure_type": "REGULAR", "sequence": 1, "total_cycles": 0, "pricing_scheme": {"fixed_price": {"currency_code": "USD", "value": "59.94"}}}]', '{"auto_bill_outstanding": true, "setup_fee_failure_action": "CANCEL", "payment_failure_threshold": 2}', '{"percentage": "8.25", "inclusive": true}', False,
        datetime('now'), datetime('now'));
INSERT INTO billing_plans (id, product_id, name, description, status, billing_cycles, payment_preferences, taxes, quantity_supported, create_time, update_time)
        VALUES ('P-4NM73956TH5149661LXLLQST', 'PROD-2CR79108N0284157PA', 'Digital Magazine Subscription', 'Weekly digital magazine with exclusive content and archives', 'ACTIVE',
        '[{"frequency": {"interval_unit": "WEEK", "interval_count": 1}, "tenure_type": "REGULAR", "sequence": 1, "total_cycles": 52, "pricing_scheme": {"fixed_price": {"currency_code": "USD", "value": "2.99"}}}]', '{"auto_bill_outstanding": true, "setup_fee_failure_action": "CANCEL", "payment_failure_threshold": 2}', '{"percentage": "6.5", "inclusive": false}', False,
        datetime('now'), datetime('now'));
INSERT INTO billing_plans (id, product_id, name, description, status, billing_cycles, payment_preferences, taxes, quantity_supported, create_time, update_time)
        VALUES ('P-8FV84057UG6260772LXLLRTU', 'PROD-3DS80219P1395268QA', 'Gaming Server Hosting - Pro', 'Dedicated game server with mod support and DDoS protection', 'INACTIVE',
        '[{"frequency": {"interval_unit": "MONTH", "interval_count": 1}, "tenure_type": "REGULAR", "sequence": 1, "total_cycles": 0, "pricing_scheme": {"fixed_price": {"currency_code": "USD", "value": "24.99"}}}]', '{"auto_bill_outstanding": true, "setup_fee": {"currency_code": "USD", "value": "15.00"}, "setup_fee_failure_action": "CONTINUE", "payment_failure_threshold": 1}', '{"percentage": "7.0", "inclusive": true}', True,
        datetime('now'), datetime('now'));
INSERT INTO subscriptions (id, plan_id, status, status_update_time, plan_overridden, quantity, custom_id,
        shipping_amount_value, shipping_amount_currency, subscriber_id, start_time, create_time, application_context)
        VALUES ('I-NETFLIX4K789', 'P-5ML4271244454362WXNWU5NQ', 'ACTIVE', '2026-03-18T08:46:52.366364', false,
        '1', 'STREAM-PREMIUM-001', 10.00, 'USD', 'SUB-001',
        '2026-02-16T08:46:52.366375', '2026-02-16T08:46:52.366375', '{"brand_name": "StreamFlix Premium", "locale": "en-US", "shipping_preference": "NO_SHIPPING", "user_action": "SUBSCRIBE_NOW"}');
INSERT INTO subscription_billing_info (subscription_id, outstanding_balance_value, outstanding_balance_currency, failed_payments_count)
        VALUES ('I-NETFLIX4K789', 49.99, 'USD', 0);
INSERT INTO subscriptions (id, plan_id, status, status_update_time, plan_overridden, quantity, custom_id,
        shipping_amount_value, shipping_amount_currency, subscriber_id, start_time, create_time, application_context)
        VALUES ('I-MUSIC365PRO', 'P-82J71283FN512510MLXLLN5Y', 'ACTIVE', '2026-03-18T08:46:52.366404', false,
        '5', 'MUSIC-FAMILY-002', 10.00, 'USD', 'SUB-001',
        '2026-02-16T08:46:52.366405', '2026-02-16T08:46:52.366405', '{"brand_name": "MusicStream Pro", "locale": "en-US", "shipping_preference": "NO_SHIPPING", "user_action": "SUBSCRIBE_NOW", "payment_method": {"payer_selected": "PAYPAL", "payee_preferred": "IMMEDIATE_PAYMENT_REQUIRED"}}');
INSERT INTO subscription_billing_info (subscription_id, outstanding_balance_value, outstanding_balance_currency, failed_payments_count)
        VALUES ('I-MUSIC365PRO', 12.50, 'USD', 0);
INSERT INTO subscriptions (id, plan_id, status, status_update_time, plan_overridden, quantity, custom_id,
        shipping_amount_value, shipping_amount_currency, subscriber_id, start_time, create_time, application_context)
        VALUES ('I-ADOBECC2025', 'P-3RK19283FD5126339LXLLM4A', 'ACTIVE', '2026-03-18T08:46:52.366425', false,
        '1', 'ADOBE-CREATIVE-003', 10.00, 'USD', 'SUB-001',
        '2026-02-16T08:46:52.366426', '2026-02-16T08:46:52.366426', '{"brand_name": "Adobe Creative Suite", "locale": "en-US", "shipping_preference": "SET_PROVIDED_ADDRESS", "user_action": "SUBSCRIBE_NOW"}');
INSERT INTO subscription_billing_info (subscription_id, outstanding_balance_value, outstanding_balance_currency, failed_payments_count)
        VALUES ('I-ADOBECC2025', 67.89, 'USD', 0);
INSERT INTO subscriptions (id, plan_id, status, status_update_time, plan_overridden, quantity, custom_id,
        shipping_amount_value, shipping_amount_currency, subscriber_id, start_time, create_time, application_context)
        VALUES ('I-FITPRO2025X', 'P-9SX48264VH8429710LXLLNTZ', 'ACTIVE', '2026-03-18T08:46:52.366436', false,
        '2', 'GYM-COUPLE-004', 10.00, 'USD', 'SUB-001',
        '2026-02-16T08:46:52.366437', '2026-02-16T08:46:52.366437', '{"brand_name": "FitPro Wellness Center", "locale": "en-US", "shipping_preference": "NO_SHIPPING", "user_action": "SUBSCRIBE_NOW"}');
INSERT INTO subscription_billing_info (subscription_id, outstanding_balance_value, outstanding_balance_currency, failed_payments_count)
        VALUES ('I-FITPRO2025X', 0.00, 'USD', 0);
INSERT INTO subscriptions (id, plan_id, status, status_update_time, plan_overridden, quantity, custom_id,
        shipping_amount_value, shipping_amount_currency, subscriber_id, start_time, create_time, application_context)
        VALUES ('I-CLOUD500GB', 'P-2UX38475KN3517228LXLLOPA', 'SUSPENDED', '2026-03-18T08:46:52.366446', false,
        '1', 'CLOUD-STORAGE-005', 10.00, 'USD', 'SUB-001',
        '2026-02-16T08:46:52.366447', '2026-02-16T08:46:52.366447', '{"brand_name": "CloudVault Pro", "locale": "en-US", "shipping_preference": "NO_SHIPPING", "user_action": "SUBSCRIBE_NOW"}');
INSERT INTO subscription_billing_info (subscription_id, outstanding_balance_value, outstanding_balance_currency, failed_payments_count)
        VALUES ('I-CLOUD500GB', 29.99, 'USD', 3);
INSERT INTO subscriptions (id, plan_id, status, status_update_time, plan_overridden, quantity, custom_id,
        shipping_amount_value, shipping_amount_currency, subscriber_id, start_time, create_time, application_context)
        VALUES ('I-LEARN2025PRO', 'P-7DC92847PG4038549LXLLPQR', 'APPROVAL_PENDING', '2026-03-18T08:46:52.366456', false,
        '1', 'COURSE-PRO-006', 10.00, 'USD', 'SUB-001',
        '2026-02-16T08:46:52.366457', '2026-02-16T08:46:52.366457', '{"brand_name": "LearnPro Academy", "locale": "en-US", "shipping_preference": "NO_SHIPPING", "user_action": "SUBSCRIBE_NOW", "return_url": "https://learnpro.com/success", "cancel_url": "https://learnpro.com/cancel"}');
INSERT INTO subscription_billing_info (subscription_id, outstanding_balance_value, outstanding_balance_currency, failed_payments_count)
        VALUES ('I-LEARN2025PRO', 67.89, 'USD', 3);
INSERT INTO subscriptions (id, plan_id, status, status_update_time, plan_overridden, quantity, custom_id,
        shipping_amount_value, shipping_amount_currency, subscriber_id, start_time, create_time, application_context)
        VALUES ('I-MEALS7DAYS', 'P-4NM73956TH5149661LXLLQST', 'ACTIVE', '2026-03-18T08:46:52.366475', false,
        '4', 'MEAL-WEEKLY-007', 10.00, 'USD', 'SUB-001',
        '2026-02-16T08:46:52.366476', '2026-02-16T08:46:52.366476', '{"brand_name": "FreshMeals Direct", "locale": "en-US", "shipping_preference": "SET_PROVIDED_ADDRESS", "user_action": "SUBSCRIBE_NOW"}');
INSERT INTO subscription_billing_info (subscription_id, outstanding_balance_value, outstanding_balance_currency, failed_payments_count)
        VALUES ('I-MEALS7DAYS', 0.00, 'USD', 0);
INSERT INTO subscriptions (id, plan_id, status, status_update_time, plan_overridden, quantity, custom_id,
        shipping_amount_value, shipping_amount_currency, subscriber_id, start_time, create_time, application_context)
        VALUES ('I-VPNPRO2025', 'P-8FV84057UG6260772LXLLRTU', 'ACTIVE', '2026-03-18T08:46:52.366490', false,
        '1', 'VPN-SECURE-008', 10.00, 'USD', 'SUB-001',
        '2026-02-16T08:46:52.366491', '2026-02-16T08:46:52.366491', '{"brand_name": "SecureVPN Pro", "locale": "en-US", "shipping_preference": "NO_SHIPPING", "user_action": "SUBSCRIBE_NOW"}');
INSERT INTO subscription_billing_info (subscription_id, outstanding_balance_value, outstanding_balance_currency, failed_payments_count)
        VALUES ('I-VPNPRO2025', 15.49, 'USD', 0);
INSERT INTO subscriptions (id, plan_id, status, status_update_time, plan_overridden, quantity, custom_id,
        shipping_amount_value, shipping_amount_currency, subscriber_id, start_time, create_time, application_context)
        VALUES ('I-NEWS365DAY', 'P-5ML4271244454362WXNWU5NQ', 'ACTIVE', '2026-03-18T08:46:52.366521', false,
        '1', 'NEWS-DIGITAL-009', 10.00, 'USD', 'SUB-001',
        '2026-02-16T08:46:52.366523', '2026-02-16T08:46:52.366523', '{"brand_name": "Global News Premium", "locale": "en-US", "shipping_preference": "NO_SHIPPING", "user_action": "SUBSCRIBE_NOW"}');
INSERT INTO subscription_billing_info (subscription_id, outstanding_balance_value, outstanding_balance_currency, failed_payments_count)
        VALUES ('I-NEWS365DAY', 49.99, 'USD', 0);
INSERT INTO subscriptions (id, plan_id, status, status_update_time, plan_overridden, quantity, custom_id,
        shipping_amount_value, shipping_amount_currency, subscriber_id, start_time, create_time, application_context)
        VALUES ('I-OFFICE365BIZ', 'P-82J71283FN512510MLXLLN5Y', 'ACTIVE', '2026-03-18T08:46:52.366538', false,
        '25', 'MS365-BUSINESS-010', 10.00, 'USD', 'SUB-001',
        '2026-02-16T08:46:52.366539', '2026-02-16T08:46:52.366539', '{"brand_name": "Microsoft 365 Business", "locale": "en-US", "shipping_preference": "SET_PROVIDED_ADDRESS", "user_action": "SUBSCRIBE_NOW", "payment_method": {"payer_selected": "PAYPAL", "payee_preferred": "IMMEDIATE_PAYMENT_REQUIRED"}}');
INSERT INTO subscription_billing_info (subscription_id, outstanding_balance_value, outstanding_balance_currency, failed_payments_count)
        VALUES ('I-OFFICE365BIZ', 89.99, 'USD', 0);
INSERT INTO subscription_transactions (
            id, subscription_id, status, gross_amount_value, gross_amount_currency,
            fee_amount_value, fee_amount_currency, net_amount_value, net_amount_currency,
            payer_name, payer_email, time
        ) VALUES (
            'TRANS-NETFLIX001', 'I-NETFLIX4K789', 'COMPLETED', 19.99, 'USD',
            NULL, NULL, NULL, NULL,
            'Sarah Johnson', 'sarah.johnson@example.com', '2026-02-16T08:46:52.366539'
        );
INSERT INTO subscription_transactions (
            id, subscription_id, status, gross_amount_value, gross_amount_currency,
            fee_amount_value, fee_amount_currency, net_amount_value, net_amount_currency,
            payer_name, payer_email, time
        ) VALUES (
            'TRANS-MUSIC001', 'I-MUSIC365PRO', 'COMPLETED', 14.99, 'USD',
            NULL, NULL, NULL, NULL,
            'Michael Chen', 'm.chen@techcorp.com', '2026-02-16T08:46:52.366539'
        );
-- Invoicing Module Data
-- Invoices, payments, refunds, and templates

INSERT INTO invoices (
    id, status, detail, invoicer, primary_recipients, additional_recipients, configuration, amount, due_amount, links, due_date, create_time, update_time, merchant_id
) VALUES (
    'INV2-C82X-JNN9-Y6S5-CNXW',
    'DRAFT',
    '{"invoice_number": "#123", "reference": "deal-refernce-update", "invoice_date": "2018-11-12", "currency_code": "USD", "note": "Thank you for your business.", "term": "No refunds after 30 days.", "memo": "This is a long contract", "payment_term": {"term_type": "NET_10", "due_date": "2018-11-22"}, "metadata": {"create_time": "2018-11-12T08:00:20Z", "recipient_view_url": "https://www.api-m.paypal.com/invoice/p#Z56S5LLAQ52LCPZ5", "invoicer_view_url": "https://www.api-m.paypal.com/invoice/details/INV2-Z56S-5LLA-Q52L-CPZ5"}}',
    '{"name": {"given_name": "David", "surname": "Larusso"}, "address": {"address_line_1": "1234 First Street", "address_line_2": "337673 Hillside Court", "admin_area_2": "Anytown", "admin_area_1": "CA", "postal_code": "98765", "country_code": "US"}, "email_address": "merchant@example.com", "phones": [{"country_code": "001", "national_number": "4085551234", "phone_type": "MOBILE"}], "website": "https://example.com", "tax_id": "ABcNkWSfb5ICTt73nD3QON1fnnpgNKBy-Jb5SeuGj185MNNw6g", "logo_url": "https://example.com/logo.PNG", "additional_notes": "2-4"}',
    '[{"billing_info": {"business_name": "Stephanie Meyers Consulting", "name": {"given_name": "Stephanie", "surname": "Meyers"}, "address": {"address_line_1": "1234 Main Street", "admin_area_2": "Anytown", "admin_area_1": "CA", "postal_code": "98765", "country_code": "US"}, "email_address": "bill-me@example.com", "phones": [{"country_code": "001", "national_number": "4884551234", "phone_type": "HOME"}], "additional_info": "add-info"}, "shipping_info": {"name": {"given_name": "Stephanie", "surname": "Meyers"}, "address": {"address_line_1": "1234 Main Street", "admin_area_2": "Anytown", "admin_area_1": "CA", "postal_code": "98765", "country_code": "US"}}}]',
    '[]',
    '{"partial_payment": {"allow_partial_payment": true, "minimum_amount_due": {"currency_code": "USD", "value": "20.00"}}, "allow_tip": true, "tax_calculated_after_discount": true, "tax_inclusive": false, "template_id": "TEMP-19V05281TU309413B"}',
    '{"currency_code": "USD", "value": "74.21", "breakdown": {"item_total": {"currency_code": "USD", "value": "60.00"}, "custom": {"label": "Packing Charges", "amount": {"currency_code": "USD", "value": "10.00"}}, "shipping": {"amount": {"currency_code": "USD", "value": "10.00"}, "tax": {"name": "Sales Tax", "percent": "7.25", "amount": {"currency_code": "USD", "value": "0.73"}}}, "discount": {"item_discount": {"currency_code": "USD", "value": "-7.50"}, "invoice_discount": {"percent": "5", "amount": {"currency_code": "USD", "value": "-2.63"}}}, "tax_total": {"currency_code": "USD", "value": "4.34"}}}',
    '{"currency_code": "USD", "value": "74.21"}',
    '[{"href": "https://api-m.paypal.com/v2/invoicing/invoices/INV2-Z56S-5LLA-Q52L-CPZ5", "rel": "self", "method": "GET"}, {"href": "https://api-m.paypal.com/v2/invoicing/invoices/INV2-Z56S-5LLA-Q52L-CPZ5/send", "rel": "send", "method": "POST"}, {"href": "https://api-m.paypal.com/v2/invoicing/invoices/INV2-Z56S-5LLA-Q52L-CPZ5/update", "rel": "replace", "method": "PUT"}, {"href": "https://api-m.paypal.com/v2/invoicing/invoices/INV2-Z56S-5LLA-Q52L-CPZ5", "rel": "delete", "method": "DELETE"}]',
    NULL,
    '2026-03-18',
    '2026-03-18',
    'DEFAULT-MERCHANT'
);
INSERT INTO invoices (
    id, status, detail, invoicer, primary_recipients, additional_recipients, configuration, amount, due_amount, links, due_date, create_time, update_time, merchant_id
) VALUES (
    'INV2-WEBDEV-2024-001',
    'SENT',
    '{"invoice_number": "#WD-2024-001", "reference": "web-development-project", "invoice_date": "2024-01-05", "currency_code": "USD", "note": "Website development project - Phase 1", "term": "Payment due within 30 days", "memo": "Custom e-commerce website with payment integration", "payment_term": {"term_type": "NET_30", "due_date": "2024-02-05"}}',
    '{"name": {"given_name": "Tech", "surname": "Solutions"}, "email_address": "billing@techsolutions.com", "website": "https://techsolutions.com"}',
    '[{"billing_info": {"business_name": "Alice Johnson Startup", "name": {"given_name": "Alice", "surname": "Johnson"}, "email_address": "alice@startup.com"}}]',
    '[]',
    '{"partial_payment": {"allow_partial_payment": true}}',
    '{"currency_code": "USD", "value": "2500.00"}',
    '{"currency_code": "USD", "value": "0.00"}',
    '[]',
    NULL,
    '2026-03-18',
    '2026-03-18',
    'DEFAULT-MERCHANT'
);
INSERT INTO invoices (
    id, status, detail, invoicer, primary_recipients, additional_recipients, configuration, amount, due_amount, links, due_date, create_time, update_time, merchant_id
) VALUES (
    'INV2-CONSULTING-2024-002',
    'PAID',
    '{"invoice_number": "#CONS-2024-002", "reference": "business-consulting-q1", "invoice_date": "2024-02-01", "currency_code": "USD", "note": "Q1 2024 Business Consulting Services", "payment_term": {"term_type": "NET_15"}}',
    '{"name": {"given_name": "Business", "surname": "Advisors"}, "email_address": "invoices@bizadvisors.com"}',
    '[{"billing_info": {"business_name": "Bob Smith Company", "name": {"given_name": "Bob", "surname": "Smith"}, "email_address": "bob@company.com"}}]',
    '[]',
    '{}',
    '{"currency_code": "USD", "value": "1500.00"}',
    '{"currency_code": "USD", "value": "0.00"}',
    '[]',
    NULL,
    '2026-03-18',
    '2026-03-18',
    'DEFAULT-MERCHANT'
);
INSERT INTO invoices (
    id, status, detail, invoicer, primary_recipients, additional_recipients, configuration, amount, due_amount, links, due_date, create_time, update_time, merchant_id
) VALUES (
    'INV2-PHOTOGRAPHY-2024-003',
    'PARTIALLY_PAID',
    '{"invoice_number": "#PHOTO-2024-003", "reference": "corporate-event-photography", "invoice_date": "2024-03-10", "currency_code": "USD", "note": "Corporate event photography services"}',
    '{"name": {"given_name": "Creative", "surname": "Studios"}, "email_address": "billing@creativestudios.com"}',
    '[{"billing_info": {"business_name": "Carol Davis Events", "name": {"given_name": "Carol", "surname": "Davis"}, "email_address": "carol@events.com"}}]',
    '[]',
    '{}',
    '{"currency_code": "USD", "value": "1800.00"}',
    '{"currency_code": "USD", "value": "950.00"}',
    '[]',
    NULL,
    '2026-03-18',
    '2026-03-18',
    'DEFAULT-MERCHANT'
);
INSERT INTO invoices (
    id, status, detail, invoicer, primary_recipients, additional_recipients, configuration, amount, due_amount, links, due_date, create_time, update_time, merchant_id
) VALUES (
    'INV2-ACCOUNTING-2024-004',
    'PARTIALLY_PAID',
    '{"invoice_number": "#ACC-2024-004", "reference": "tax-preparation-services", "invoice_date": "2024-04-01", "currency_code": "USD", "note": "Annual tax preparation and filing"}',
    '{"name": {"given_name": "Tax", "surname": "Professionals"}, "email_address": "billing@taxpros.com"}',
    '[{"billing_info": {"business_name": "David Wilson Small Business", "name": {"given_name": "David", "surname": "Wilson"}, "email_address": "david@smallbiz.com"}}]',
    '[]',
    '{}',
    '{"currency_code": "USD", "value": "99.00"}',
    '{"currency_code": "USD", "value": "0.00"}',
    '[]',
    NULL,
    '2026-03-18',
    '2026-03-18',
    'DEFAULT-MERCHANT'
);
-- Invoice Items Data
INSERT INTO invoice_items (
        id, invoice_id, name, description, quantity, unit_amount_value, unit_amount_currency,
        tax, tax_name, tax_percent, position, item_date, discount
    ) VALUES (
        'ITEM-001',
        'INV2-WEBDEV-2024-001',
        'Website Design - Homepage',
        'Custom responsive homepage design with mobile optimization',
        '1',
        '2500.00',
        'USD',
        '{"name": "CA State Tax", "percent": "7.25"}',
        'CA State Tax',
        '7.25',
        0,
        '2024-08-15',
        '{"percent": "0"}'
    );
INSERT INTO invoice_items (
        id, invoice_id, name, description, quantity, unit_amount_value, unit_amount_currency,
        tax, tax_name, tax_percent, position, item_date, discount
    ) VALUES (
        'ITEM-002',
        'INV2-WEBDEV-2024-001',
        'Website Design - Product Pages',
        'Design for 10 product pages with interactive elements',
        '10',
        '350.00',
        'USD',
        '{"name": "CA State Tax", "percent": "7.25"}',
        'CA State Tax',
        '7.25',
        1,
        '2024-08-15',
        '{"percent": "5"}'
    );
INSERT INTO invoice_items (
        id, invoice_id, name, description, quantity, unit_amount_value, unit_amount_currency,
        tax, tax_name, tax_percent, position, item_date, discount
    ) VALUES (
        'ITEM-003',
        'INV2-CONSULTING-2024-002',
        'Business Strategy Consultation',
        'Strategic planning and market analysis session',
        '8',
        '250.00',
        'USD',
        '{"name": "NY State Tax", "percent": "8.875"}',
        'NY State Tax',
        '8.875',
        2,
        '2024-08-10',
        '{"percent": "0"}'
    );
INSERT INTO invoice_items (
        id, invoice_id, name, description, quantity, unit_amount_value, unit_amount_currency,
        tax, tax_name, tax_percent, position, item_date, discount
    ) VALUES (
        'ITEM-004',
        'INV2-PHOTOGRAPHY-2024-003',
        'Event Photography - Full Day',
        '8-hour coverage of corporate event with 2 photographers',
        '1',
        '3200.00',
        'USD',
        '{"name": "FL State Tax", "percent": "6.00"}',
        'FL State Tax',
        '6.00',
        3,
        '2024-07-25',
        '{"percent": "0"}'
    );
INSERT INTO invoice_items (
        id, invoice_id, name, description, quantity, unit_amount_value, unit_amount_currency,
        tax, tax_name, tax_percent, position, item_date, discount
    ) VALUES (
        'ITEM-005',
        'INV2-ACCOUNTING-2024-004',
        'Quarterly Tax Preparation',
        'Q2 2024 tax preparation and filing',
        '1',
        '850.00',
        'USD',
        '{"name": "MA State Tax", "percent": "6.25"}',
        'MA State Tax',
        '6.25',
        4,
        '2024-08-20',
        '{"percent": "0"}'
    );
INSERT INTO invoice_items (
        id, invoice_id, name, description, quantity, unit_amount_value, unit_amount_currency,
        tax, tax_name, tax_percent, position, item_date, discount
    ) VALUES (
        'ITEM-006',
        'INV2-C82X-JNN9-Y6S5-CNXW',
        'Corporate Lunch Catering',
        'Buffet lunch for 50 people including setup',
        '50',
        '28.00',
        'USD',
        '{"name": "WA State Tax", "percent": "6.50"}',
        'WA State Tax',
        '6.50',
        5,
        '2024-08-18',
        '{"percent": "10"}'
    );
-- Invoice Payments Data
INSERT INTO invoice_payments (
    id, invoice_id, payment_type, payment_method, payment_date, amount_value, amount_currency,
    transaction_id, note, shipping_info, created_at, created_by, merchant_id, is_partial, remaining_balance
) VALUES (
    'PAY-WEBDEV-001-FULL',
    'INV2-WEBDEV-2024-001',
    'PAYMENT',
    'PAYPAL',
    '2024-01-10',
    '2500.00',
    'USD',
    'TXN-PAYPAL-001',
    'Full payment received via PayPal',
    NULL,
    '2026-03-18T08:46:52.381977',
    'system',
    'DEFAULT-MERCHANT',
    0,
    '0.00'
);
INSERT INTO invoice_payments (
    id, invoice_id, payment_type, payment_method, payment_date, amount_value, amount_currency,
    transaction_id, note, shipping_info, created_at, created_by, merchant_id, is_partial, remaining_balance
) VALUES (
    'PAY-CONSULTING-002-PARTIAL1',
    'INV2-CONSULTING-2024-002',
    'PAYMENT',
    'CREDIT_CARD',
    '2024-01-12',
    '1000.00',
    'USD',
    'TXN-CC-002A',
    'Partial payment - first installment',
    NULL,
    '2026-03-18T08:46:52.381983',
    'system',
    'DEFAULT-MERCHANT',
    1,
    '500.00'
);
INSERT INTO invoice_payments (
    id, invoice_id, payment_type, payment_method, payment_date, amount_value, amount_currency,
    transaction_id, note, shipping_info, created_at, created_by, merchant_id, is_partial, remaining_balance
) VALUES (
    'PAY-CONSULTING-002-PARTIAL2',
    'INV2-CONSULTING-2024-002',
    'PAYMENT',
    'BANK_TRANSFER',
    '2024-01-15',
    '500.00',
    'USD',
    'TXN-BANK-002B',
    'Final payment via bank transfer',
    NULL,
    '2026-03-18T08:46:52.381987',
    'system',
    'DEFAULT-MERCHANT',
    0,
    '0.00'
);
INSERT INTO invoice_payments (
    id, invoice_id, payment_type, payment_method, payment_date, amount_value, amount_currency,
    transaction_id, note, shipping_info, created_at, created_by, merchant_id, is_partial, remaining_balance
) VALUES (
    'PAY-PHOTOGRAPHY-003-OVER',
    'INV2-PHOTOGRAPHY-2024-003',
    'PAYMENT',
    'PAYPAL',
    '2024-01-08',
    '850.00',
    'USD',
    'TXN-PAYPAL-003',
    'Partial payment received',
    NULL,
    '2026-03-18T08:46:52.381990',
    'system',
    'DEFAULT-MERCHANT',
    1,
    '950.00'
);
INSERT INTO invoice_payments (
    id, invoice_id, payment_type, payment_method, payment_date, amount_value, amount_currency,
    transaction_id, note, shipping_info, created_at, created_by, merchant_id, is_partial, remaining_balance
) VALUES (
    'PAY-ACCOUNTING-004-1',
    'INV2-ACCOUNTING-2024-004',
    'PAYMENT',
    'CREDIT_CARD',
    '2024-01-05',
    '50.00',
    'USD',
    'TXN-CC-004A',
    'Partial payment - first installment',
    NULL,
    '2026-03-18T08:46:52.381993',
    'system',
    'DEFAULT-MERCHANT',
    1,
    '49.00'
);
INSERT INTO invoice_payments (
    id, invoice_id, payment_type, payment_method, payment_date, amount_value, amount_currency,
    transaction_id, note, shipping_info, created_at, created_by, merchant_id, is_partial, remaining_balance
) VALUES (
    'PAY-ACCOUNTING-004-2',
    'INV2-ACCOUNTING-2024-004',
    'PAYMENT',
    'CREDIT_CARD',
    '2024-01-12',
    '49.00',
    'USD',
    'TXN-CC-004B',
    'Final payment - remaining balance',
    NULL,
    '2026-03-18T08:46:52.381995',
    'system',
    'DEFAULT-MERCHANT',
    0,
    '0.00'
);
INSERT INTO invoice_payments (
    id, invoice_id, payment_type, payment_method, payment_date, amount_value, amount_currency,
    transaction_id, note, shipping_info, created_at, created_by, merchant_id, is_partial, remaining_balance
) VALUES (
    'PAY-C82X-CASH',
    'INV2-C82X-JNN9-Y6S5-CNXW',
    'PAYMENT',
    'CASH',
    '2024-01-14',
    '750.00',
    'USD',
    'TXN-CASH-005',
    'Cash payment received in person',
    NULL,
    '2026-03-18T08:46:52.381997',
    'system',
    'DEFAULT-MERCHANT',
    0,
    '0.00'
);
INSERT INTO invoice_payments (
    id, invoice_id, payment_type, payment_method, payment_date, amount_value, amount_currency,
    transaction_id, note, shipping_info, created_at, created_by, merchant_id, is_partial, remaining_balance
) VALUES (
    'PAY-HOSTING-006-WIRE',
    'INV2-HOSTING-2024-006',
    'PAYMENT',
    'WIRE_TRANSFER',
    '2024-01-11',
    '1200.00',
    'USD',
    'TXN-WIRE-006',
    'Annual hosting payment via wire transfer',
    NULL,
    '2026-03-18T08:46:52.381999',
    'system',
    'DEFAULT-MERCHANT',
    0,
    '0.00'
);
-- Invoice Templates Data
INSERT OR IGNORE INTO invoice_templates (
    id, name, default_template, standard_template, unit_of_measure, template_info, settings
) VALUES (
    'TEMP-240827-PRO001',
    'Professional Services Invoice',
    1,
    0,
    'HOURS',
    '{"detail": {"reference": "PROF-2024", "note": "Thank you for your business. Payment is due within the terms specified below.", "terms_and_conditions": "1. Services are provided as per the agreed scope of work.\n2. Additional work will be billed separately.\n3. Late payments may incur a 1.5% monthly interest charge.\n4. All disputes must be reported within 7 days of invoice date.", "memo": "Internal reference: Consulting services", "payment_term": {"term_type": "NET_30"}}, "invoicer": {"name": {"given_name": "John", "surname": "Smith", "alternate_full_name": "TechConsult Pro LLC"}, "email_address": "billing@techconsultpro.com", "address": {"address_line_1": "123 Business Park Drive", "address_line_2": "Suite 450", "admin_area_2": "San Francisco", "admin_area_1": "CA", "postal_code": "94105", "country_code": "US"}, "phones": [{"country_code": "1", "national_number": "4155551234", "phone_type": "MOBILE"}], "website": "https://www.techconsultpro.com", "tax_id": "98-7654321", "logo_url": "https://example.com/logos/techconsult.png", "additional_notes": "Business Hours: Mon-Fri 9AM-6PM PST"}, "items": [{"name": "Senior Developer Consultation", "description": "Full-stack development and architecture consulting", "quantity": "40", "unit_amount": {"currency_code": "USD", "value": "175.00"}, "unit_of_measure": "HOURS", "tax": {"name": "Sales Tax", "percent": "8.5"}}, {"name": "Project Management", "description": "Agile project management and sprint planning", "quantity": "20", "unit_amount": {"currency_code": "USD", "value": "150.00"}, "unit_of_measure": "HOURS", "tax": {"name": "Sales Tax", "percent": "8.5"}}], "configuration": {"tax_calculated_after_discount": true, "tax_inclusive": false, "allow_tip": false, "partial_payment": {"allow_partial_payment": true, "minimum_amount_due": {"currency_code": "USD", "value": "2500.00"}}}}',
    '{"template_item_settings": [{"field_name": "ITEMS_QUANTITY", "display_preference": {"hidden": false}}, {"field_name": "ITEMS_DATE", "display_preference": {"hidden": false}}]}'
);
INSERT OR IGNORE INTO invoice_templates (
    id, name, default_template, standard_template, unit_of_measure, template_info, settings
) VALUES (
    'TEMP-240827-RETAIL01',
    'Retail Sales Invoice',
    0,
    0,
    'QUANTITY',
    '{"detail": {"reference": "RETAIL-2024", "note": "Thank you for shopping with us! Please retain this invoice for your records.", "terms_and_conditions": "Returns accepted within 30 days with receipt. Sale items are final sale.", "payment_term": {"term_type": "DUE_ON_RECEIPT"}}, "invoicer": {"name": {"alternate_full_name": "Elite Electronics Store"}, "email_address": "sales@eliteelectronics.com", "address": {"address_line_1": "789 Market Street", "admin_area_2": "New York", "admin_area_1": "NY", "postal_code": "10013", "country_code": "US"}, "phones": [{"country_code": "1", "national_number": "2125559876", "phone_type": "HOME"}], "website": "https://www.eliteelectronics.com", "tax_id": "12-3456789", "additional_notes": "Store Hours: Daily 10AM-9PM"}, "items": [{"name": "4K Smart TV 55-inch", "description": "Ultra HD Smart LED TV with HDR and built-in streaming apps", "quantity": "1", "unit_amount": {"currency_code": "USD", "value": "899.99"}, "unit_of_measure": "QUANTITY", "discount": {"percent": "10"}, "tax": {"name": "NY State Tax", "percent": "8.875"}}, {"name": "HDMI Cable Premium", "description": "High-speed HDMI 2.1 cable, 6ft", "quantity": "2", "unit_amount": {"currency_code": "USD", "value": "24.99"}, "unit_of_measure": "QUANTITY", "tax": {"name": "NY State Tax", "percent": "8.875"}}, {"name": "Wall Mount Bracket", "description": "Universal TV wall mount for 32-70 inch TVs", "quantity": "1", "unit_amount": {"currency_code": "USD", "value": "49.99"}, "unit_of_measure": "QUANTITY", "tax": {"name": "NY State Tax", "percent": "8.875"}}], "configuration": {"tax_calculated_after_discount": true, "tax_inclusive": false, "allow_tip": true}}',
    '{"template_item_settings": [{"field_name": "ITEMS_DISCOUNT", "display_preference": {"hidden": false}}], "template_subtotal_settings": [{"field_name": "DISCOUNT", "display_preference": {"hidden": false}}, {"field_name": "SHIPPING", "display_preference": {"hidden": false}}]}'
);
INSERT OR IGNORE INTO invoice_templates (
    id, name, default_template, standard_template, unit_of_measure, template_info, settings
) VALUES (
    'TEMP-240827-SUB001',
    'Subscription Service Invoice',
    0,
    0,
    'AMOUNT',
    '{"detail": {"reference": "SUB-MONTHLY-2024", "note": "This invoice is for your monthly subscription. Your subscription will auto-renew unless cancelled.", "terms_and_conditions": "Subscription terms apply. Cancel anytime with 30 days notice. Pro-rated refunds available.", "payment_term": {"term_type": "DUE_ON_RECEIPT"}}, "invoicer": {"name": {"alternate_full_name": "CloudFlow SaaS Platform"}, "email_address": "billing@cloudflow.io", "address": {"address_line_1": "2000 Innovation Way", "admin_area_2": "Seattle", "admin_area_1": "WA", "postal_code": "98101", "country_code": "US"}, "phones": [{"country_code": "1", "national_number": "2065551000", "extension": "200", "phone_type": "HOME"}], "website": "https://www.cloudflow.io", "tax_id": "91-2345678", "logo_url": "https://example.com/logos/cloudflow.png"}, "items": [{"name": "CloudFlow Pro Plan", "description": "Monthly subscription - Unlimited users, 1TB storage, Premium support", "quantity": "1", "unit_amount": {"currency_code": "USD", "value": "299.00"}, "unit_of_measure": "AMOUNT"}, {"name": "Additional Storage", "description": "Extra 500GB cloud storage", "quantity": "1", "unit_amount": {"currency_code": "USD", "value": "49.00"}, "unit_of_measure": "AMOUNT"}, {"name": "API Access Add-on", "description": "Advanced API access with higher rate limits", "quantity": "1", "unit_amount": {"currency_code": "USD", "value": "99.00"}, "unit_of_measure": "AMOUNT"}], "configuration": {"tax_calculated_after_discount": true, "tax_inclusive": false, "allow_tip": false}}',
    '{}'
);
INSERT OR IGNORE INTO invoice_templates (
    id, name, default_template, standard_template, unit_of_measure, template_info, settings
) VALUES (
    'TEMP-240827-FREELANCE01',
    'Freelance Design Invoice',
    0,
    0,
    'AMOUNT',
    '{"detail": {"reference": "DESIGN-2024", "note": "Thank you for choosing our design services. We appreciate your business!", "terms_and_conditions": "50% deposit required to begin work. Final files delivered upon full payment. Includes 2 rounds of revisions.", "memo": "Project: Brand redesign and marketing materials", "payment_term": {"term_type": "NET_15"}}, "invoicer": {"name": {"given_name": "Sarah", "surname": "Johnson", "alternate_full_name": "Creative Designs Studio"}, "email_address": "sarah@creativedesignsstudio.com", "address": {"address_line_1": "456 Art District Lane", "admin_area_2": "Los Angeles", "admin_area_1": "CA", "postal_code": "90028", "country_code": "US"}, "phones": [{"country_code": "1", "national_number": "3235554567", "phone_type": "MOBILE"}], "website": "https://www.creativedesignsstudio.com", "tax_id": "45-6789012", "additional_notes": "Available Mon-Fri 9AM-5PM PST"}, "items": [{"name": "Logo Design", "description": "Complete brand logo design with variations and style guide", "quantity": "1", "unit_amount": {"currency_code": "USD", "value": "1500.00"}, "unit_of_measure": "AMOUNT"}, {"name": "Business Card Design", "description": "Professional business card design, double-sided", "quantity": "1", "unit_amount": {"currency_code": "USD", "value": "300.00"}, "unit_of_measure": "AMOUNT"}, {"name": "Social Media Templates", "description": "Set of 10 customizable social media post templates", "quantity": "1", "unit_amount": {"currency_code": "USD", "value": "750.00"}, "unit_of_measure": "AMOUNT"}, {"name": "Brand Guidelines Document", "description": "Comprehensive brand style guide PDF", "quantity": "1", "unit_amount": {"currency_code": "USD", "value": "500.00"}, "unit_of_measure": "AMOUNT"}], "configuration": {"tax_calculated_after_discount": true, "tax_inclusive": false, "allow_tip": true, "partial_payment": {"allow_partial_payment": true, "minimum_amount_due": {"currency_code": "USD", "value": "1500.00"}}}}',
    '{"template_item_settings": [{"field_name": "ITEMS_DATE", "display_preference": {"hidden": true}}]}'
);
INSERT OR IGNORE INTO invoice_templates (
    id, name, default_template, standard_template, unit_of_measure, template_info, settings
) VALUES (
    'TEMP-240827-MEDICAL01',
    'Medical Services Invoice',
    0,
    0,
    'QUANTITY',
    '{"detail": {"reference": "MED-2024", "note": "Insurance information has been submitted. This invoice reflects your portion after insurance.", "terms_and_conditions": "Payment plans available upon request. Please contact our billing department for assistance.", "payment_term": {"term_type": "NET_30"}}, "invoicer": {"name": {"alternate_full_name": "HealthFirst Medical Center"}, "email_address": "billing@healthfirstmed.com", "address": {"address_line_1": "100 Medical Plaza", "address_line_2": "Building A", "admin_area_2": "Chicago", "admin_area_1": "IL", "postal_code": "60601", "country_code": "US"}, "phones": [{"country_code": "1", "national_number": "3125558900", "extension": "1234", "phone_type": "HOME"}, {"country_code": "1", "national_number": "3125558901", "phone_type": "FAX"}], "website": "https://www.healthfirstmed.com", "tax_id": "36-4567890", "additional_notes": "Billing Dept Hours: Mon-Fri 8AM-5PM CST"}, "items": [{"name": "Office Visit - Level 3", "description": "Established patient office visit, moderate complexity", "quantity": "1", "unit_amount": {"currency_code": "USD", "value": "150.00"}, "unit_of_measure": "QUANTITY"}, {"name": "Lab Work - Basic Panel", "description": "Complete blood count and metabolic panel", "quantity": "1", "unit_amount": {"currency_code": "USD", "value": "85.00"}, "unit_of_measure": "QUANTITY"}, {"name": "X-Ray Chest", "description": "Chest X-ray, 2 views", "quantity": "1", "unit_amount": {"currency_code": "USD", "value": "120.00"}, "unit_of_measure": "QUANTITY"}], "configuration": {"tax_calculated_after_discount": false, "tax_inclusive": true, "allow_tip": false, "partial_payment": {"allow_partial_payment": true, "minimum_amount_due": {"currency_code": "USD", "value": "50.00"}}}}',
    '{}'
);
INSERT OR IGNORE INTO invoice_templates (
    id, name, default_template, standard_template, unit_of_measure, template_info, settings
) VALUES (
    'TEMP-SYSTEM-QTY',
    'System Template - Quantity',
    0,
    1,
    'QUANTITY',
    '{"detail": {"payment_term": {"term_type": "DUE_ON_RECEIPT"}}, "configuration": {"tax_calculated_after_discount": true, "tax_inclusive": false}}',
    '{}'
);
INSERT OR IGNORE INTO invoice_templates (
    id, name, default_template, standard_template, unit_of_measure, template_info, settings
) VALUES (
    'TEMP-SYSTEM-HRS',
    'System Template - Hours',
    0,
    1,
    'HOURS',
    '{"detail": {"payment_term": {"term_type": "NET_30"}}, "configuration": {"tax_calculated_after_discount": true, "tax_inclusive": false}}',
    '{}'
);
INSERT OR IGNORE INTO invoice_templates (
    id, name, default_template, standard_template, unit_of_measure, template_info, settings
) VALUES (
    'TEMP-SYSTEM-AMT',
    'System Template - Amount',
    0,
    1,
    'AMOUNT',
    '{"detail": {"payment_term": {"term_type": "DUE_ON_RECEIPT"}}, "configuration": {"tax_calculated_after_discount": true, "tax_inclusive": false}}',
    '{}'
);

INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-V3JTS8BF', 'DEGS20LX7WB340NCW', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T2252',
            'PAYMENT', 'S',
            'Purchase from TechGadgets Store', 
            'Order #TG-272388',
            'INV-726065', 
            NULL,
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-03 22:46:52', '2026-03-03 23:43:52',
            229.96, 'USD',
            6.97, 'USD',
            0, 0,
            0,
            21229.41,
            21079.99,
            1, 0,
            '{"account_id": "PAYER-984865", "email_address": "d.wilson@email.com", "payer_name": {"given_name": "David", "surname": "Wilson"}, "country_code": "US", "payer_status": "VERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Wireless Earbuds Pro", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "149.99"}}, {"item_name": "USB-C Charging Cable", "item_quantity": "2", "item_unit_price": {"currency_code": "USD", "value": "19.99"}}, {"item_name": "Phone Case Premium", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "39.99"}}]}', '{"store_id": "STORE-160", "terminal_id": "TERM-1657"}',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-Q68NWN1I', 'IGKM2P9LKPY0P9Q39', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T9835',
            'PAYMENT', 'S',
            'Monthly Subscription - Premium Plan', 
            'SUB-PREMIUM-451476',
            'INV-528224', 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'CREDITCARD',
            'CREDITCARD',
            'VISA',
            NULL,
            '2026-03-14 04:46:52', '2026-03-14 05:42:52',
            19.99, 'USD',
            0.88, 'USD',
            0, 5.99,
            0,
            18011.57,
            17712.64,
            1, 0,
            '{"account_id": "PAYER-360002", "email_address": "m.brown@email.com", "payer_name": {"given_name": "Michael", "surname": "Brown"}, "country_code": "CA", "payer_status": "VERIFIED"}', '{"name": "Michael Brown", "method": "Priority", "address": {"line1": "3873 Main Street", "city": "Chicago", "state": "AZ", "postal_code": "71879", "country_code": "CA"}}',
            '{"item_details": [{"item_name": "Premium Subscription", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "19.99"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-SQ5G85VK', 'DY7GRTX80ZHVK4E0H', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T9359',
            'REFUND', 'S',
            'Refund for Order', 
            'REFUND-271261',
            NULL, 
            NULL,
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-06 10:46:52', '2026-03-06 11:26:52',
            -1261.47, 'GBP',
            0.0, 'USD',
            0, 0,
            0,
            41211.16,
            41017.07,
            1, 0,
            '{"account_id": "PAYER-922607", "email_address": "payments@globaltraders.com", "payer_name": {"alternate_full_name": "Global Traders Inc"}, "country_code": "US", "payer_status": "VERIFIED"}', 'null',
            'null', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-X0WWC7H3', 'DKGPTML481P37DRBF', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T6689',
            'PAYMENT', 'S',
            'Monthly Subscription - Premium Plan', 
            'SUB-PREMIUM-749106',
            'INV-552305', 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'CREDITCARD',
            'CREDITCARD',
            'VISA',
            NULL,
            '2026-02-16 11:46:52', '2026-02-16 12:44:52',
            19.99, 'GBP',
            0.88, 'USD',
            0, 14.99,
            0,
            39359.06,
            38880.26,
            1, 0,
            '{"account_id": "PAYER-611098", "email_address": "sarah.davis@email.com", "payer_name": {"given_name": "Sarah", "surname": "Davis"}, "country_code": "GB", "payer_status": "UNVERIFIED"}', '{"name": "Sarah Davis", "method": "Express", "address": {"line1": "5033 Main Street", "city": "Los Angeles", "state": "TX", "postal_code": "32185", "country_code": "GB"}}',
            '{"item_details": [{"item_name": "Premium Subscription", "item_quantity": "1", "item_unit_price": {"currency_code": "GBP", "value": "19.99"}}]}', '{"store_id": "STORE-814", "terminal_id": "TERM-7807"}',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-JOVKY2JP', '8UHDXDJQA5OR50KES', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T4721',
            'PAYMENT', 'S',
            'Purchase from TechGadgets Store', 
            'Order #TG-912005',
            'INV-378453', 
            'CUST-8843',
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-09 06:46:52', '2026-03-09 06:47:52',
            229.96, 'USD',
            6.97, 'USD',
            0, 0,
            0,
            5498.02,
            5157.03,
            1, 0,
            '{"account_id": "PAYER-551544", "email_address": "john.smith@email.com", "payer_name": {"given_name": "John", "surname": "Smith"}, "country_code": "US", "payer_status": "UNVERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Wireless Earbuds Pro", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "149.99"}}, {"item_name": "USB-C Charging Cable", "item_quantity": "2", "item_unit_price": {"currency_code": "USD", "value": "19.99"}}, {"item_name": "Phone Case Premium", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "39.99"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-BAAB8H1Y', 'S2DC0LT6GZKL4NHPL', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T1748',
            'PAYMENT', 'S',
            'Purchase from TechGadgets Store', 
            'Order #TG-380531',
            'INV-567701', 
            NULL,
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-11 22:46:52', '2026-03-11 22:56:52',
            229.96, 'USD',
            6.97, 'USD',
            0, 0,
            0,
            28970.36,
            28615.12,
            1, 0,
            '{"account_id": "PAYER-244902", "email_address": "emma.j@email.com", "payer_name": {"given_name": "Emma", "surname": "Johnson"}, "country_code": "US", "payer_status": "VERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Wireless Earbuds Pro", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "149.99"}}, {"item_name": "USB-C Charging Cable", "item_quantity": "2", "item_unit_price": {"currency_code": "USD", "value": "19.99"}}, {"item_name": "Phone Case Premium", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "39.99"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-TEMVF802', 'C52N4J0S2KDW5FOHE', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T5642',
            'PAYMENT', 'S',
            'Fashion Express Order', 
            'FE-ORDER-916989',
            'INV-907573', 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'CREDITCARD',
            'CREDITCARD',
            'VISA',
            NULL,
            '2026-02-26 07:46:52', '2026-02-26 08:42:52',
            209.95999999999998, 'USD',
            6.39, 'USD',
            0, 0,
            0,
            7148.9,
            7130.0,
            1, 0,
            '{"account_id": "PAYER-578731", "email_address": "emma.j@email.com", "payer_name": {"given_name": "Emma", "surname": "Johnson"}, "country_code": "US", "payer_status": "VERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Designer Jeans", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "89.99"}}, {"item_name": "Cotton T-Shirt", "item_quantity": "3", "item_unit_price": {"currency_code": "USD", "value": "24.99"}}, {"item_name": "Leather Belt", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "45.0"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-407J5DYD', 'WLUKHEKQFNHO1VUP6', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T9586',
            'REFUND', 'S',
            'Refund for Order', 
            'REFUND-313633',
            NULL, 
            NULL,
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-14 10:46:52', '2026-03-14 11:03:52',
            -296.46, 'EUR',
            0.0, 'USD',
            0, 0,
            0,
            9909.67,
            9486.25,
            1, 0,
            '{"account_id": "PAYER-715285", "email_address": "lisa.a@email.com", "payer_name": {"given_name": "Lisa", "surname": "Anderson"}, "country_code": "AU", "payer_status": "VERIFIED"}', 'null',
            'null', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-EJ6AEICE', 'BIBOJ3XJDQ3A3OJIX', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T6056',
            'PAYMENT', 'S',
            'Fashion Express Order', 
            'FE-ORDER-726694',
            'INV-391968', 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'CREDITCARD',
            'CREDITCARD',
            'VISA',
            NULL,
            '2026-03-02 21:46:52', '2026-03-02 22:44:52',
            209.95999999999998, 'EUR',
            6.39, 'USD',
            0, 0,
            0,
            12756.98,
            12391.6,
            1, 0,
            '{"account_id": "PAYER-354832", "email_address": "payments@globaltraders.com", "payer_name": {"alternate_full_name": "Global Traders Inc"}, "country_code": "US", "payer_status": "UNVERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Designer Jeans", "item_quantity": "1", "item_unit_price": {"currency_code": "EUR", "value": "89.99"}}, {"item_name": "Cotton T-Shirt", "item_quantity": "3", "item_unit_price": {"currency_code": "EUR", "value": "24.99"}}, {"item_name": "Leather Belt", "item_quantity": "1", "item_unit_price": {"currency_code": "EUR", "value": "45.0"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-YAGW89DI', 'XIAZEPC4PHEH9XZ22', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T6916',
            'PAYMENT', 'S',
            'Monthly Subscription - Premium Plan', 
            'SUB-PREMIUM-487889',
            'INV-277228', 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'CREDITCARD',
            'CREDITCARD',
            'VISA',
            NULL,
            '2026-02-22 19:46:52', '2026-02-22 19:54:52',
            19.99, 'GBP',
            0.88, 'USD',
            0, 9.99,
            0,
            6472.89,
            6431.46,
            1, 0,
            '{"account_id": "PAYER-788887", "email_address": "payments@globaltraders.com", "payer_name": {"alternate_full_name": "Global Traders Inc"}, "country_code": "US", "payer_status": "VERIFIED"}', '{"name": "Global Traders Inc", "method": "Express", "address": {"line1": "3122 Main Street", "city": "Houston", "state": "AZ", "postal_code": "13635", "country_code": "US"}}',
            '{"item_details": [{"item_name": "Premium Subscription", "item_quantity": "1", "item_unit_price": {"currency_code": "GBP", "value": "19.99"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-NJ2V3MC2', 'N8RFL85R6YQ65MV8N', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T3061',
            'TRANSFER', 'S',
            'Transfer to Bank Account', 
            'TRANSFER-BANK-465512',
            NULL, 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'BANK',
            'BANK',
            NULL,
            'BNK860935740',
            '2026-03-09 19:46:52', '2026-03-09 20:31:52',
            396.95, 'USD',
            2.86, 'USD',
            0, 0,
            0,
            48682.89,
            48202.95,
            1, 0,
            '{"account_id": "PAYER-861281", "email_address": "payments@globaltraders.com", "payer_name": {"alternate_full_name": "Global Traders Inc"}, "country_code": "US", "payer_status": "UNVERIFIED"}', 'null',
            'null', '{"store_id": "STORE-716", "terminal_id": "TERM-7557"}',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-4848EXMX', 'KOBGV8FJ628HHC15K', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T6430',
            'PAYMENT', 'S',
            'Consulting Services Invoice', 
            'INV-CONSULT-931176',
            'INV-291770', 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'BANK',
            'BANK',
            NULL,
            'BNK433493355',
            '2026-03-15 18:46:52', '2026-03-15 19:08:52',
            750.0, 'USD',
            22.05, 'USD',
            0, 0,
            0,
            46442.26,
            46141.25,
            1, 0,
            '{"account_id": "PAYER-631592", "email_address": "m.brown@email.com", "payer_name": {"given_name": "Michael", "surname": "Brown"}, "country_code": "CA", "payer_status": "VERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Business Consulting (5 hours)", "item_quantity": "5", "item_unit_price": {"currency_code": "USD", "value": "150.0"}}]}', '{"store_id": "STORE-684", "terminal_id": "TERM-9610"}',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-Q3TBFQL5', 'A4LEOIDD46QTG5P5F', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T7273',
            'REFUND', 'S',
            'Refund for Order', 
            'REFUND-148576',
            NULL, 
            NULL,
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-02-27 17:46:52', '2026-02-27 18:29:52',
            -1936.88, 'USD',
            0.0, 'USD',
            0, 0,
            0,
            1439.97,
            1024.84,
            1, 0,
            '{"account_id": "PAYER-913090", "email_address": "payments@globaltraders.com", "payer_name": {"alternate_full_name": "Global Traders Inc"}, "country_code": "US", "payer_status": "UNVERIFIED"}', 'null',
            'null', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-76KSYE52', 'L5012GQXFI95OCJX6', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T1837',
            'AUTHORIZATION', 'P',
            'Authorization Hold', 
            'AUTH-974589',
            NULL, 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'CREDITCARD',
            'CREDITCARD',
            'VISA',
            NULL,
            '2026-02-20 23:46:52', '2026-02-21 00:43:52',
            1037.34, 'USD',
            2.08, 'USD',
            0, 0,
            0,
            NULL,
            NULL,
            0, 0,
            '{"account_id": "PAYER-962789", "email_address": "billing@techsolutions.com", "payer_name": {"alternate_full_name": "Tech Solutions LLC"}, "country_code": "US", "payer_status": "VERIFIED"}', 'null',
            'null', '{"store_id": "STORE-591", "terminal_id": "TERM-9181"}',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-EHOOHQWZ', 'G55BOQ3V06GDCTVU4', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T1809',
            'PAYMENT', 'S',
            'Consulting Services Invoice', 
            'INV-CONSULT-542593',
            'INV-679531', 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'BANK',
            'BANK',
            NULL,
            'BNK519765027',
            '2026-03-01 21:46:52', '2026-03-01 22:16:52',
            750.0, 'USD',
            22.05, 'USD',
            0, 0,
            0,
            9923.33,
            9462.0,
            1, 0,
            '{"account_id": "PAYER-752500", "email_address": "emma.j@email.com", "payer_name": {"given_name": "Emma", "surname": "Johnson"}, "country_code": "US", "payer_status": "UNVERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Business Consulting (5 hours)", "item_quantity": "5", "item_unit_price": {"currency_code": "USD", "value": "150.0"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-EKYFAWLR', 'BOE12F0KXFLEK7R8Q', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T8537',
            'PAYMENT', 'S',
            'Marketplace Purchase', 
            'MKT-823323',
            'INV-526056', 
            NULL,
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-08 14:46:52', '2026-03-08 15:10:52',
            389.0, 'GBP',
            11.58, 'USD',
            0, 0,
            0,
            16828.16,
            16648.63,
            1, 0,
            '{"account_id": "PAYER-146604", "email_address": "emma.j@email.com", "payer_name": {"given_name": "Emma", "surname": "Johnson"}, "country_code": "US", "payer_status": "VERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Vintage Camera", "item_quantity": "1", "item_unit_price": {"currency_code": "GBP", "value": "299.0"}}, {"item_name": "Camera Lens Filter", "item_quantity": "2", "item_unit_price": {"currency_code": "GBP", "value": "45.0"}}]}', '{"store_id": "STORE-623", "terminal_id": "TERM-9949"}',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-WQZDMO1J', 'GATMQ8ZBJAZXVDZYW', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T6566',
            'PAYMENT', 'S',
            'Digital Books Purchase', 
            'EBOOK-773646',
            'INV-855647', 
            'CUST-6898',
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-15 11:46:52', '2026-03-15 12:30:52',
            54.98, 'USD',
            1.89, 'USD',
            0, 0,
            0,
            42522.96,
            42416.32,
            1, 0,
            '{"account_id": "PAYER-757290", "email_address": "d.wilson@email.com", "payer_name": {"given_name": "David", "surname": "Wilson"}, "country_code": "US", "payer_status": "VERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Python Programming Guide", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "29.99"}}, {"item_name": "Web Development Basics", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "24.99"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-RNJN8JD4', 'ZUZR3WXJW9DYNZROW', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T8090',
            'PAYMENT', 'S',
            'Consulting Services Invoice', 
            'INV-CONSULT-427412',
            'INV-875664', 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'BANK',
            'BANK',
            NULL,
            'BNK135570420',
            '2026-03-06 00:46:52', '2026-03-06 00:57:52',
            750.0, 'USD',
            22.05, 'USD',
            0, 14.99,
            0,
            6941.62,
            6534.92,
            1, 0,
            '{"account_id": "PAYER-203388", "email_address": "r.taylor@email.com", "payer_name": {"given_name": "Robert", "surname": "Taylor"}, "country_code": "US", "payer_status": "VERIFIED"}', '{"name": "Robert Taylor", "method": "Priority", "address": {"line1": "9180 Main Street", "city": "New York", "state": "AZ", "postal_code": "15338", "country_code": "US"}}',
            '{"item_details": [{"item_name": "Business Consulting (5 hours)", "item_quantity": "5", "item_unit_price": {"currency_code": "USD", "value": "150.0"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-QI6NQF81', 'BJVMXH39NP01Z2UXR', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T5134',
            'TRANSFER', 'S',
            'Transfer to Bank Account', 
            'TRANSFER-BANK-767293',
            NULL, 
            'CUST-1816',
            'NOT_ELIGIBLE',
            NULL,
            'BANK',
            'BANK',
            NULL,
            'BNK552188320',
            '2026-02-27 17:46:52', '2026-02-27 18:45:52',
            1192.82, 'USD',
            4.17, 'USD',
            0, 0,
            0,
            24143.65,
            24005.58,
            1, 0,
            '{"account_id": "PAYER-857345", "email_address": "john.smith@email.com", "payer_name": {"given_name": "John", "surname": "Smith"}, "country_code": "US", "payer_status": "VERIFIED"}', 'null',
            'null', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-6VTTM58P', 'HTIUVPJNJ448P1D1O', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T1767',
            'PAYMENT', 'S',
            'Digital Books Purchase', 
            'EBOOK-246713',
            'INV-390900', 
            NULL,
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-10 18:46:52', '2026-03-10 18:54:52',
            54.98, 'USD',
            1.89, 'USD',
            0, 0,
            0,
            34317.2,
            34042.79,
            1, 0,
            '{"account_id": "PAYER-218838", "email_address": "lisa.a@email.com", "payer_name": {"given_name": "Lisa", "surname": "Anderson"}, "country_code": "AU", "payer_status": "VERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Python Programming Guide", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "29.99"}}, {"item_name": "Web Development Basics", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "24.99"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-HGECF4PD', 'H9I1V57DREV9Y2FZP', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T2752',
            'PAYMENT', 'S',
            'Consulting Services Invoice', 
            'INV-CONSULT-841208',
            'INV-512526', 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'BANK',
            'BANK',
            NULL,
            'BNK440044447',
            '2026-03-06 16:46:52', '2026-03-06 17:41:52',
            750.0, 'USD',
            22.05, 'USD',
            0, 5.99,
            0,
            6080.18,
            5581.19,
            1, 0,
            '{"account_id": "PAYER-962674", "email_address": "sarah.davis@email.com", "payer_name": {"given_name": "Sarah", "surname": "Davis"}, "country_code": "GB", "payer_status": "UNVERIFIED"}', '{"name": "Sarah Davis", "method": "Express", "address": {"line1": "3867 Main Street", "city": "Chicago", "state": "IL", "postal_code": "35619", "country_code": "GB"}}',
            '{"item_details": [{"item_name": "Business Consulting (5 hours)", "item_quantity": "5", "item_unit_price": {"currency_code": "USD", "value": "150.0"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-ERLSXB1X', '44UC4EB7DW8GSIPPC', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T8196',
            'PAYMENT', 'S',
            'Fashion Express Order', 
            'FE-ORDER-530904',
            'INV-813253', 
            'CUST-4206',
            'NOT_ELIGIBLE',
            NULL,
            'CREDITCARD',
            'CREDITCARD',
            'VISA',
            NULL,
            '2026-02-21 13:46:52', '2026-02-21 14:27:52',
            209.95999999999998, 'USD',
            6.39, 'USD',
            0, 0,
            0,
            26850.35,
            26712.83,
            1, 0,
            '{"account_id": "PAYER-855116", "email_address": "john.smith@email.com", "payer_name": {"given_name": "John", "surname": "Smith"}, "country_code": "US", "payer_status": "VERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Designer Jeans", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "89.99"}}, {"item_name": "Cotton T-Shirt", "item_quantity": "3", "item_unit_price": {"currency_code": "USD", "value": "24.99"}}, {"item_name": "Leather Belt", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "45.0"}}]}', '{"store_id": "STORE-413", "terminal_id": "TERM-8269"}',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-EFOH7HI0', '415NRPN31F1JLBL20', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T3858',
            'PAYMENT', 'S',
            'Marketplace Purchase', 
            'MKT-746737',
            'INV-969933', 
            NULL,
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-16 04:46:52', '2026-03-16 05:33:52',
            389.0, 'GBP',
            11.58, 'USD',
            0, 0,
            0,
            45703.83,
            45675.32,
            1, 0,
            '{"account_id": "PAYER-337153", "email_address": "john.smith@email.com", "payer_name": {"given_name": "John", "surname": "Smith"}, "country_code": "US", "payer_status": "VERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Vintage Camera", "item_quantity": "1", "item_unit_price": {"currency_code": "GBP", "value": "299.0"}}, {"item_name": "Camera Lens Filter", "item_quantity": "2", "item_unit_price": {"currency_code": "GBP", "value": "45.0"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-VM2QEP5S', 'IX83DP896SG1SPJBJ', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T2111',
            'PAYMENT', 'S',
            'Consulting Services Invoice', 
            'INV-CONSULT-336053',
            'INV-163004', 
            'CUST-9410',
            'NOT_ELIGIBLE',
            NULL,
            'BANK',
            'BANK',
            NULL,
            'BNK260034445',
            '2026-03-02 01:46:52', '2026-03-02 02:36:52',
            750.0, 'USD',
            22.05, 'USD',
            0, 5.99,
            0,
            45063.55,
            44884.43,
            1, 0,
            '{"account_id": "PAYER-205366", "email_address": "d.wilson@email.com", "payer_name": {"given_name": "David", "surname": "Wilson"}, "country_code": "US", "payer_status": "VERIFIED"}', '{"name": "David Wilson", "method": "Express", "address": {"line1": "682 Main Street", "city": "Chicago", "state": "CA", "postal_code": "60140", "country_code": "US"}}',
            '{"item_details": [{"item_name": "Business Consulting (5 hours)", "item_quantity": "5", "item_unit_price": {"currency_code": "USD", "value": "150.0"}}]}', '{"store_id": "STORE-266", "terminal_id": "TERM-9053"}',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-FROWL8AV', 'EXE5S1L8ITHRCGPV8', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T8367',
            'PAYMENT', 'S',
            'Marketplace Purchase', 
            'MKT-903126',
            'INV-253930', 
            NULL,
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-02-24 20:46:52', '2026-02-24 21:04:52',
            389.0, 'USD',
            11.58, 'USD',
            0, 5.99,
            0,
            1833.66,
            1408.01,
            1, 0,
            '{"account_id": "PAYER-978689", "email_address": "payments@globaltraders.com", "payer_name": {"alternate_full_name": "Global Traders Inc"}, "country_code": "US", "payer_status": "VERIFIED"}', '{"name": "Global Traders Inc", "method": "Express", "address": {"line1": "3831 Main Street", "city": "Houston", "state": "CA", "postal_code": "68848", "country_code": "US"}}',
            '{"item_details": [{"item_name": "Vintage Camera", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "299.0"}}, {"item_name": "Camera Lens Filter", "item_quantity": "2", "item_unit_price": {"currency_code": "USD", "value": "45.0"}}]}', '{"store_id": "STORE-717", "terminal_id": "TERM-5740"}',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-VL9OAJH2', 'MPIRQ7VVLEIO6V21D', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T1376',
            'AUTHORIZATION', 'P',
            'Authorization Hold', 
            'AUTH-386678',
            NULL, 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'CREDITCARD',
            'CREDITCARD',
            'VISA',
            NULL,
            '2026-03-11 18:46:52', '2026-03-11 19:42:52',
            1770.11, 'USD',
            3.87, 'USD',
            0, 0,
            0,
            NULL,
            NULL,
            0, 0,
            '{"account_id": "PAYER-353096", "email_address": "emma.j@email.com", "payer_name": {"given_name": "Emma", "surname": "Johnson"}, "country_code": "US", "payer_status": "VERIFIED"}', 'null',
            'null', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-XHC3HMJO', '8KBDGRBG6WJQQMRRX', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T6556',
            'TRANSFER', 'S',
            'Transfer to Bank Account', 
            'TRANSFER-BANK-749984',
            NULL, 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'BANK',
            'BANK',
            NULL,
            'BNK405400254',
            '2026-02-22 02:46:52', '2026-02-22 03:31:52',
            1729.71, 'USD',
            2.97, 'USD',
            0, 0,
            0,
            34136.81,
            33948.81,
            1, 0,
            '{"account_id": "PAYER-360214", "email_address": "sarah.davis@email.com", "payer_name": {"given_name": "Sarah", "surname": "Davis"}, "country_code": "GB", "payer_status": "UNVERIFIED"}', 'null',
            'null', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-L2XM3D0P', 'X2JZ7R8IML6BX9ZTR', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T2158',
            'REFUND', 'S',
            'Refund for Order', 
            'REFUND-376785',
            NULL, 
            NULL,
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-01 07:46:52', '2026-03-01 08:41:52',
            -515.66, 'GBP',
            0.0, 'USD',
            0, 0,
            0,
            4947.38,
            4775.91,
            1, 0,
            '{"account_id": "PAYER-487704", "email_address": "d.wilson@email.com", "payer_name": {"given_name": "David", "surname": "Wilson"}, "country_code": "US", "payer_status": "UNVERIFIED"}', 'null',
            'null', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-69XO9R5F', 'DQKNLEL2H8L4TVFZT', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T4241',
            'AUTHORIZATION', 'P',
            'Authorization Hold', 
            'AUTH-545425',
            NULL, 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'CREDITCARD',
            'CREDITCARD',
            'VISA',
            NULL,
            '2026-03-17 17:46:52', '2026-03-17 18:14:52',
            1389.89, 'EUR',
            2.58, 'USD',
            0, 0,
            0,
            NULL,
            NULL,
            0, 0,
            '{"account_id": "PAYER-180686", "email_address": "billing@techsolutions.com", "payer_name": {"alternate_full_name": "Tech Solutions LLC"}, "country_code": "US", "payer_status": "VERIFIED"}', 'null',
            'null', '{"store_id": "STORE-633", "terminal_id": "TERM-8836"}',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-HCNYEKS9', 'IVX2158U5YAVQV43U', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T7277',
            'PAYMENT', 'S',
            'Fashion Express Order', 
            'FE-ORDER-137605',
            'INV-264147', 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'CREDITCARD',
            'CREDITCARD',
            'VISA',
            NULL,
            '2026-03-16 08:46:52', '2026-03-16 09:05:52',
            209.95999999999998, 'USD',
            6.39, 'USD',
            0, 0,
            0,
            1181.19,
            728.23,
            1, 0,
            '{"account_id": "PAYER-438645", "email_address": "john.smith@email.com", "payer_name": {"given_name": "John", "surname": "Smith"}, "country_code": "US", "payer_status": "VERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Designer Jeans", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "89.99"}}, {"item_name": "Cotton T-Shirt", "item_quantity": "3", "item_unit_price": {"currency_code": "USD", "value": "24.99"}}, {"item_name": "Leather Belt", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "45.0"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-CRADLDP2', '86AR01YNE7KBGFASQ', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T9802',
            'REFUND', 'S',
            'Refund for Order', 
            'REFUND-274536',
            NULL, 
            'CUST-3894',
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-02-24 07:46:52', '2026-02-24 08:12:52',
            -1850.02, 'USD',
            0.0, 'USD',
            0, 0,
            0,
            49721.8,
            49495.79,
            1, 0,
            '{"account_id": "PAYER-956461", "email_address": "sarah.davis@email.com", "payer_name": {"given_name": "Sarah", "surname": "Davis"}, "country_code": "GB", "payer_status": "VERIFIED"}', 'null',
            'null', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-5KTJPC4L', 'Y5XOFYSZQPBJPRLNV', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T1195',
            'PAYMENT', 'S',
            'Marketplace Purchase', 
            'MKT-383201',
            'INV-409746', 
            NULL,
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-07 07:46:52', '2026-03-07 08:21:52',
            389.0, 'EUR',
            11.58, 'USD',
            0, 0,
            0,
            13297.5,
            13060.34,
            1, 0,
            '{"account_id": "PAYER-270943", "email_address": "sarah.davis@email.com", "payer_name": {"given_name": "Sarah", "surname": "Davis"}, "country_code": "GB", "payer_status": "UNVERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Vintage Camera", "item_quantity": "1", "item_unit_price": {"currency_code": "EUR", "value": "299.0"}}, {"item_name": "Camera Lens Filter", "item_quantity": "2", "item_unit_price": {"currency_code": "EUR", "value": "45.0"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-OWZ867V3', 'SRLZV77FJXQZ8460B', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T2415',
            'PAYMENT', 'S',
            'Purchase from TechGadgets Store', 
            'Order #TG-141293',
            'INV-760601', 
            NULL,
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-02-17 18:46:52', '2026-02-17 19:14:52',
            229.96, 'EUR',
            6.97, 'USD',
            0, 5.99,
            0,
            44927.25,
            44815.24,
            1, 0,
            '{"account_id": "PAYER-480156", "email_address": "d.wilson@email.com", "payer_name": {"given_name": "David", "surname": "Wilson"}, "country_code": "US", "payer_status": "UNVERIFIED"}', '{"name": "David Wilson", "method": "Standard", "address": {"line1": "1480 Main Street", "city": "New York", "state": "IL", "postal_code": "23148", "country_code": "US"}}',
            '{"item_details": [{"item_name": "Wireless Earbuds Pro", "item_quantity": "1", "item_unit_price": {"currency_code": "EUR", "value": "149.99"}}, {"item_name": "USB-C Charging Cable", "item_quantity": "2", "item_unit_price": {"currency_code": "EUR", "value": "19.99"}}, {"item_name": "Phone Case Premium", "item_quantity": "1", "item_unit_price": {"currency_code": "EUR", "value": "39.99"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-4BV9SWUL', '3U1R62B4QCQ5GTMQD', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T8902',
            'PAYMENT', 'S',
            'Monthly Subscription - Premium Plan', 
            'SUB-PREMIUM-845392',
            'INV-467309', 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'CREDITCARD',
            'CREDITCARD',
            'VISA',
            NULL,
            '2026-02-17 08:46:52', '2026-02-17 09:30:52',
            19.99, 'GBP',
            0.88, 'USD',
            0, 14.99,
            0,
            47705.35,
            47552.37,
            1, 0,
            '{"account_id": "PAYER-446780", "email_address": "d.wilson@email.com", "payer_name": {"given_name": "David", "surname": "Wilson"}, "country_code": "US", "payer_status": "VERIFIED"}', '{"name": "David Wilson", "method": "Express", "address": {"line1": "5207 Main Street", "city": "Phoenix", "state": "AZ", "postal_code": "98355", "country_code": "US"}}',
            '{"item_details": [{"item_name": "Premium Subscription", "item_quantity": "1", "item_unit_price": {"currency_code": "GBP", "value": "19.99"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-BPD4FR0P', '68WS26D1336WNRQ28', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T6948',
            'PAYMENT', 'S',
            'Purchase from TechGadgets Store', 
            'Order #TG-945676',
            'INV-699979', 
            NULL,
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-08 01:46:52', '2026-03-08 02:41:52',
            229.96, 'USD',
            6.97, 'USD',
            0, 14.99,
            0,
            4233.55,
            3764.98,
            1, 0,
            '{"account_id": "PAYER-243461", "email_address": "lisa.a@email.com", "payer_name": {"given_name": "Lisa", "surname": "Anderson"}, "country_code": "AU", "payer_status": "UNVERIFIED"}', '{"name": "Lisa Anderson", "method": "Priority", "address": {"line1": "2389 Main Street", "city": "Los Angeles", "state": "IL", "postal_code": "57589", "country_code": "AU"}}',
            '{"item_details": [{"item_name": "Wireless Earbuds Pro", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "149.99"}}, {"item_name": "USB-C Charging Cable", "item_quantity": "2", "item_unit_price": {"currency_code": "USD", "value": "19.99"}}, {"item_name": "Phone Case Premium", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "39.99"}}]}', '{"store_id": "STORE-967", "terminal_id": "TERM-2333"}',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-X1641G02', 'NE52HOKCZHWT6ZODD', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T3491',
            'PAYMENT', 'S',
            'Monthly Subscription - Premium Plan', 
            'SUB-PREMIUM-144357',
            'INV-480680', 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'CREDITCARD',
            'CREDITCARD',
            'VISA',
            NULL,
            '2026-03-14 20:46:52', '2026-03-14 21:31:52',
            19.99, 'USD',
            0.88, 'USD',
            0, 0,
            0,
            26173.2,
            26000.63,
            1, 0,
            '{"account_id": "PAYER-630553", "email_address": "lisa.a@email.com", "payer_name": {"given_name": "Lisa", "surname": "Anderson"}, "country_code": "AU", "payer_status": "VERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Premium Subscription", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "19.99"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-ZLRQLFYY', 'RUBZ43K4QQB37DHEX', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T1679',
            'REFUND', 'S',
            'Refund for Order', 
            'REFUND-537416',
            NULL, 
            'CUST-6480',
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-02-20 05:46:52', '2026-02-20 06:39:52',
            -295.73, 'GBP',
            0.0, 'USD',
            0, 0,
            0,
            9300.65,
            8892.46,
            1, 0,
            '{"account_id": "PAYER-813987", "email_address": "emma.j@email.com", "payer_name": {"given_name": "Emma", "surname": "Johnson"}, "country_code": "US", "payer_status": "UNVERIFIED"}', 'null',
            'null', '{"store_id": "STORE-587", "terminal_id": "TERM-1541"}',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-5N5BOUR4', '5ZGU07EZVCZT7D1FX', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T8184',
            'PAYMENT', 'S',
            'Monthly Subscription - Premium Plan', 
            'SUB-PREMIUM-464529',
            'INV-724190', 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'CREDITCARD',
            'CREDITCARD',
            'VISA',
            NULL,
            '2026-02-22 19:46:52', '2026-02-22 20:36:52',
            19.99, 'USD',
            0.88, 'USD',
            0, 9.99,
            0,
            34462.39,
            34218.85,
            1, 0,
            '{"account_id": "PAYER-596427", "email_address": "d.wilson@email.com", "payer_name": {"given_name": "David", "surname": "Wilson"}, "country_code": "US", "payer_status": "VERIFIED"}', '{"name": "David Wilson", "method": "Standard", "address": {"line1": "2114 Main Street", "city": "Los Angeles", "state": "NY", "postal_code": "48630", "country_code": "US"}}',
            '{"item_details": [{"item_name": "Premium Subscription", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "19.99"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-G7WMNU4I', 'OOKSAMPWJ9XJTN7UJ', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T8298',
            'REFUND', 'S',
            'Refund for Order', 
            'REFUND-450565',
            NULL, 
            NULL,
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-12 20:46:52', '2026-03-12 21:31:52',
            -1990.67, 'USD',
            0.0, 'USD',
            0, 0,
            0,
            27938.45,
            27856.05,
            1, 0,
            '{"account_id": "PAYER-295226", "email_address": "d.wilson@email.com", "payer_name": {"given_name": "David", "surname": "Wilson"}, "country_code": "US", "payer_status": "UNVERIFIED"}', 'null',
            'null', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-3404LN97', 'G7ISOS1KR0ZU1DBHD', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T3148',
            'AUTHORIZATION', 'P',
            'Authorization Hold', 
            'AUTH-483414',
            NULL, 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'CREDITCARD',
            'CREDITCARD',
            'VISA',
            NULL,
            '2026-03-02 18:46:52', '2026-03-02 18:49:52',
            1143.93, 'GBP',
            3.15, 'USD',
            0, 0,
            0,
            NULL,
            NULL,
            0, 0,
            '{"account_id": "PAYER-466376", "email_address": "billing@techsolutions.com", "payer_name": {"alternate_full_name": "Tech Solutions LLC"}, "country_code": "US", "payer_status": "VERIFIED"}', 'null',
            'null', '{"store_id": "STORE-111", "terminal_id": "TERM-7805"}',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-459K7X0L', 'PDXJM109EXJSW18EL', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T1193',
            'PAYMENT', 'S',
            'Digital Books Purchase', 
            'EBOOK-775319',
            'INV-314184', 
            'CUST-9159',
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-14 02:46:52', '2026-03-14 03:14:52',
            54.98, 'GBP',
            1.89, 'USD',
            0, 5.99,
            0,
            31037.88,
            30943.29,
            1, 0,
            '{"account_id": "PAYER-713546", "email_address": "m.brown@email.com", "payer_name": {"given_name": "Michael", "surname": "Brown"}, "country_code": "CA", "payer_status": "VERIFIED"}', '{"name": "Michael Brown", "method": "Express", "address": {"line1": "5892 Main Street", "city": "New York", "state": "IL", "postal_code": "97543", "country_code": "CA"}}',
            '{"item_details": [{"item_name": "Python Programming Guide", "item_quantity": "1", "item_unit_price": {"currency_code": "GBP", "value": "29.99"}}, {"item_name": "Web Development Basics", "item_quantity": "1", "item_unit_price": {"currency_code": "GBP", "value": "24.99"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-ALAOQRY8', 'J7VU24NP25QK4YMVS', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T2861',
            'PAYMENT', 'S',
            'Purchase from TechGadgets Store', 
            'Order #TG-928353',
            'INV-887526', 
            'CUST-6015',
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-03 19:46:52', '2026-03-03 20:03:52',
            229.96, 'EUR',
            6.97, 'USD',
            0, 0,
            0,
            48412.94,
            48407.9,
            1, 0,
            '{"account_id": "PAYER-372961", "email_address": "m.brown@email.com", "payer_name": {"given_name": "Michael", "surname": "Brown"}, "country_code": "CA", "payer_status": "VERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Wireless Earbuds Pro", "item_quantity": "1", "item_unit_price": {"currency_code": "EUR", "value": "149.99"}}, {"item_name": "USB-C Charging Cable", "item_quantity": "2", "item_unit_price": {"currency_code": "EUR", "value": "19.99"}}, {"item_name": "Phone Case Premium", "item_quantity": "1", "item_unit_price": {"currency_code": "EUR", "value": "39.99"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-RFMHMBRF', 'ANPHMVOO7S22DXR3Q', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T6118',
            'REFUND', 'S',
            'Refund for Order', 
            'REFUND-195722',
            NULL, 
            'CUST-7516',
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-02 09:46:52', '2026-03-02 09:53:52',
            -715.11, 'USD',
            0.0, 'USD',
            0, 0,
            0,
            26197.74,
            25951.63,
            1, 0,
            '{"account_id": "PAYER-726241", "email_address": "d.wilson@email.com", "payer_name": {"given_name": "David", "surname": "Wilson"}, "country_code": "US", "payer_status": "VERIFIED"}', 'null',
            'null', '{"store_id": "STORE-635", "terminal_id": "TERM-1032"}',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-1QOK8MVQ', '097RLKSC2Z5EJOSY0', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T1356',
            'PAYMENT', 'S',
            'Digital Books Purchase', 
            'EBOOK-179100',
            'INV-459576', 
            NULL,
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-05 14:46:52', '2026-03-05 15:23:52',
            54.98, 'GBP',
            1.89, 'USD',
            0, 0,
            0,
            39934.03,
            39619.29,
            1, 0,
            '{"account_id": "PAYER-256693", "email_address": "r.taylor@email.com", "payer_name": {"given_name": "Robert", "surname": "Taylor"}, "country_code": "US", "payer_status": "UNVERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Python Programming Guide", "item_quantity": "1", "item_unit_price": {"currency_code": "GBP", "value": "29.99"}}, {"item_name": "Web Development Basics", "item_quantity": "1", "item_unit_price": {"currency_code": "GBP", "value": "24.99"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-YKWC7QAS', 'IC0FRCX4OCEK1I2Z0', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T5676',
            'REFUND', 'S',
            'Refund for Order', 
            'REFUND-925573',
            NULL, 
            NULL,
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-13 03:46:52', '2026-03-13 04:30:52',
            -480.91, 'USD',
            0.0, 'USD',
            0, 0,
            0,
            14561.26,
            14351.63,
            1, 0,
            '{"account_id": "PAYER-176009", "email_address": "john.smith@email.com", "payer_name": {"given_name": "John", "surname": "Smith"}, "country_code": "US", "payer_status": "UNVERIFIED"}', 'null',
            'null', '{"store_id": "STORE-690", "terminal_id": "TERM-3617"}',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-HYG2P3CP', '5JZV9V0YLXV0Q6NEJ', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T2297',
            'PAYMENT', 'S',
            'Marketplace Purchase', 
            'MKT-729217',
            'INV-378631', 
            NULL,
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-11 08:46:52', '2026-03-11 09:36:52',
            389.0, 'USD',
            11.58, 'USD',
            0, 0,
            0,
            7752.44,
            7271.14,
            1, 0,
            '{"account_id": "PAYER-112141", "email_address": "m.brown@email.com", "payer_name": {"given_name": "Michael", "surname": "Brown"}, "country_code": "CA", "payer_status": "UNVERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Vintage Camera", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "299.0"}}, {"item_name": "Camera Lens Filter", "item_quantity": "2", "item_unit_price": {"currency_code": "USD", "value": "45.0"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-4KDQWZ9D', 'KZ6XG5LEGKKNVF9ZK', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T1276',
            'PAYMENT', 'S',
            'Marketplace Purchase', 
            'MKT-535089',
            'INV-344683', 
            NULL,
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-02-16 14:46:52', '2026-02-16 15:16:52',
            389.0, 'USD',
            11.58, 'USD',
            0, 0,
            0,
            5085.99,
            5066.8,
            1, 0,
            '{"account_id": "PAYER-455523", "email_address": "payments@globaltraders.com", "payer_name": {"alternate_full_name": "Global Traders Inc"}, "country_code": "US", "payer_status": "UNVERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Vintage Camera", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "299.0"}}, {"item_name": "Camera Lens Filter", "item_quantity": "2", "item_unit_price": {"currency_code": "USD", "value": "45.0"}}]}', '{"store_id": "STORE-758", "terminal_id": "TERM-5977"}',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-0KSYVUYE', '0LT0WJ55KQRY93J44', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T9770',
            'PAYMENT', 'S',
            'Consulting Services Invoice', 
            'INV-CONSULT-573747',
            'INV-622526', 
            NULL,
            'NOT_ELIGIBLE',
            NULL,
            'BANK',
            'BANK',
            NULL,
            'BNK645743953',
            '2026-03-14 05:46:52', '2026-03-14 06:17:52',
            750.0, 'USD',
            22.05, 'USD',
            0, 0,
            0,
            12047.33,
            11783.36,
            1, 0,
            '{"account_id": "PAYER-440441", "email_address": "emma.j@email.com", "payer_name": {"given_name": "Emma", "surname": "Johnson"}, "country_code": "US", "payer_status": "UNVERIFIED"}', 'null',
            '{"item_details": [{"item_name": "Business Consulting (5 hours)", "item_quantity": "5", "item_unit_price": {"currency_code": "USD", "value": "150.0"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-T9JDWY2M', 'NLIHV75UYJG8G6HRQ', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T1578',
            'PAYMENT', 'S',
            'Monthly Subscription - Premium Plan', 
            'SUB-PREMIUM-396248',
            'INV-611482', 
            'CUST-5726',
            'NOT_ELIGIBLE',
            NULL,
            'CREDITCARD',
            'CREDITCARD',
            'VISA',
            NULL,
            '2026-03-05 21:46:52', '2026-03-05 22:06:52',
            19.99, 'USD',
            0.88, 'USD',
            0, 14.99,
            0,
            7417.9,
            6967.48,
            1, 0,
            '{"account_id": "PAYER-254172", "email_address": "r.taylor@email.com", "payer_name": {"given_name": "Robert", "surname": "Taylor"}, "country_code": "US", "payer_status": "UNVERIFIED"}', '{"name": "Robert Taylor", "method": "Standard", "address": {"line1": "8713 Main Street", "city": "Houston", "state": "CA", "postal_code": "13487", "country_code": "US"}}',
            '{"item_details": [{"item_name": "Premium Subscription", "item_quantity": "1", "item_unit_price": {"currency_code": "USD", "value": "19.99"}}]}', 'null',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_transactions (
            id, transaction_id, merchant_id, paypal_account_id, transaction_event_code,
            transaction_type, transaction_status, transaction_subject, transaction_note,
            invoice_id, custom_field, protection_eligibility, credit_term,
            payment_method_type, instrument_type, instrument_sub_type, bank_reference_id,
            transaction_initiation_date, transaction_updated_date,
            transaction_amount, transaction_currency, fee_amount, fee_currency,
            insurance_amount, shipping_amount, shipping_discount_amount,
            ending_balance, available_balance, balance_affecting, deleted,
            payer_info, shipping_info, cart_info, store_info, auction_info, incentive_info,
            created_at, updated_at
        ) VALUES (
            'INT-260318084652-4Q8Q2I5Y', 'TOJ41LHYWAZEIGRFV', 'tenant_admin_000',
            'ACCT-TENANT_ADM', 'T4114',
            'PAYMENT', 'S',
            'Marketplace Purchase', 
            'MKT-732965',
            'INV-950949', 
            NULL,
            'ELIGIBLE',
            NULL,
            'PAYPAL',
            'PAYPAL',
            NULL,
            NULL,
            '2026-03-16 01:46:52', '2026-03-16 02:36:52',
            389.0, 'EUR',
            11.58, 'USD',
            0, 9.99,
            0,
            9623.38,
            9222.21,
            1, 0,
            '{"account_id": "PAYER-517674", "email_address": "lisa.a@email.com", "payer_name": {"given_name": "Lisa", "surname": "Anderson"}, "country_code": "AU", "payer_status": "VERIFIED"}', '{"name": "Lisa Anderson", "method": "Standard", "address": {"line1": "1385 Main Street", "city": "Chicago", "state": "NY", "postal_code": "64479", "country_code": "AU"}}',
            '{"item_details": [{"item_name": "Vintage Camera", "item_quantity": "1", "item_unit_price": {"currency_code": "EUR", "value": "299.0"}}, {"item_name": "Camera Lens Filter", "item_quantity": "2", "item_unit_price": {"currency_code": "EUR", "value": "45.0"}}]}', '{"store_id": "STORE-258", "terminal_id": "TERM-7227"}',
            null, null,
            '2026-03-18 08:46:52', '2026-03-18 08:46:52'
        );
INSERT INTO reporting_balances (
                    id, merchant_id, account_id, currency, is_primary,
                    total_balance, available_balance, withheld_balance,
                    pending_balance, reserve_balance, instant_balance,
                    as_of_time, last_refresh_time, created_at, updated_at, deleted
                ) VALUES (
                    1,
                    'DEFAULT-MERCHANT',
                    '2J5M7SAMN9C2N',
                    'USD',
                    1,
                    45678.90,
                    42500.00,
                    3178.90,
                    500.00,
                    100.00,
                    42400.00,
                    '2026-02-01 08:46:52',
                    '2026-02-01 08:48:52',
                    '2026-02-01 08:46:52',
                    '2026-02-01 08:52:52',
                    0
                );
INSERT INTO reporting_balances (
                    id, merchant_id, account_id, currency, is_primary,
                    total_balance, available_balance, withheld_balance,
                    pending_balance, reserve_balance, instant_balance,
                    as_of_time, last_refresh_time, created_at, updated_at, deleted
                ) VALUES (
                    2,
                    'DEFAULT-MERCHANT',
                    '2J5M7SAMN9C2N',
                    'EUR',
                    0,
                    12345.67,
                    11800.00,
                    545.67,
                    0.00,
                    0.00,
                    11800.00,
                    '2026-02-01 14:46:52',
                    '2026-02-01 14:48:52',
                    '2026-02-01 14:46:52',
                    '2026-02-01 14:52:52',
                    0
                );
INSERT INTO reporting_balances (
                    id, merchant_id, account_id, currency, is_primary,
                    total_balance, available_balance, withheld_balance,
                    pending_balance, reserve_balance, instant_balance,
                    as_of_time, last_refresh_time, created_at, updated_at, deleted
                ) VALUES (
                    3,
                    'DEFAULT-MERCHANT',
                    '2J5M7SAMN9C2N',
                    'GBP',
                    0,
                    8901.23,
                    8901.23,
                    0.00,
                    0.00,
                    0.00,
                    8901.23,
                    '2026-02-01 20:46:52',
                    '2026-02-01 20:48:52',
                    '2026-02-01 20:46:52',
                    '2026-02-01 20:52:52',
                    0
                );
INSERT INTO reporting_balances (
                    id, merchant_id, account_id, currency, is_primary,
                    total_balance, available_balance, withheld_balance,
                    pending_balance, reserve_balance, instant_balance,
                    as_of_time, last_refresh_time, created_at, updated_at, deleted
                ) VALUES (
                    4,
                    'DEFAULT-MERCHANT',
                    '2J5M7SAMN9C2N',
                    'CAD',
                    0,
                    7800.50,
                    7550.50,
                    250.00,
                    25.00,
                    0.00,
                    7545.50,
                    '2026-02-02 02:46:52',
                    '2026-02-02 02:48:52',
                    '2026-02-02 02:46:52',
                    '2026-02-02 02:52:52',
                    0
                );
INSERT INTO reporting_balances (
                    id, merchant_id, account_id, currency, is_primary,
                    total_balance, available_balance, withheld_balance,
                    pending_balance, reserve_balance, instant_balance,
                    as_of_time, last_refresh_time, created_at, updated_at, deleted
                ) VALUES (
                    5,
                    'DEFAULT-MERCHANT',
                    '2J5M7SAMN9C2N',
                    'JPY',
                    0,
                    950000.00,
                    948500.00,
                    1500.00,
                    0.00,
                    0.00,
                    948500.00,
                    '2026-02-02 08:46:52',
                    '2026-02-02 08:48:52',
                    '2026-02-02 08:46:52',
                    '2026-02-02 08:52:52',
                    0
                );
INSERT INTO reporting_balances (
                    id, merchant_id, account_id, currency, is_primary,
                    total_balance, available_balance, withheld_balance,
                    pending_balance, reserve_balance, instant_balance,
                    as_of_time, last_refresh_time, created_at, updated_at, deleted
                ) VALUES (
                    6,
                    'DEFAULT-MERCHANT',
                    '7K8L2QWERTY89',
                    'USD',
                    1,
                    20450.00,
                    20000.00,
                    450.00,
                    300.00,
                    50.00,
                    19940.00,
                    '2026-02-02 14:46:52',
                    '2026-02-02 14:48:52',
                    '2026-02-02 14:46:52',
                    '2026-02-02 14:52:52',
                    0
                );
INSERT INTO reporting_balances (
                    id, merchant_id, account_id, currency, is_primary,
                    total_balance, available_balance, withheld_balance,
                    pending_balance, reserve_balance, instant_balance,
                    as_of_time, last_refresh_time, created_at, updated_at, deleted
                ) VALUES (
                    7,
                    'DEFAULT-MERCHANT',
                    '7K8L2QWERTY89',
                    'AUD',
                    0,
                    12000.00,
                    11850.00,
                    150.00,
                    0.00,
                    0.00,
                    11850.00,
                    '2026-02-02 20:46:52',
                    '2026-02-02 20:48:52',
                    '2026-02-02 20:46:52',
                    '2026-02-02 20:52:52',
                    0
                );
INSERT INTO reporting_balances (
                    id, merchant_id, account_id, currency, is_primary,
                    total_balance, available_balance, withheld_balance,
                    pending_balance, reserve_balance, instant_balance,
                    as_of_time, last_refresh_time, created_at, updated_at, deleted
                ) VALUES (
                    8,
                    'DEFAULT-MERCHANT',
                    '7K8L2QWERTY89',
                    'CHF',
                    0,
                    5400.00,
                    5400.00,
                    0.00,
                    0.00,
                    0.00,
                    5400.00,
                    '2026-02-03 02:46:52',
                    '2026-02-03 02:48:52',
                    '2026-02-03 02:46:52',
                    '2026-02-03 02:52:52',
                    0
                );
INSERT INTO reporting_balances (
                    id, merchant_id, account_id, currency, is_primary,
                    total_balance, available_balance, withheld_balance,
                    pending_balance, reserve_balance, instant_balance,
                    as_of_time, last_refresh_time, created_at, updated_at, deleted
                ) VALUES (
                    9,
                    'DEFAULT-MERCHANT',
                    '7K8L2QWERTY89',
                    'SEK',
                    0,
                    87000.00,
                    86000.00,
                    1000.00,
                    0.00,
                    0.00,
                    86000.00,
                    '2026-02-03 08:46:52',
                    '2026-02-03 08:48:52',
                    '2026-02-03 08:46:52',
                    '2026-02-03 08:52:52',
                    0
                );
INSERT INTO reporting_balances (
                    id, merchant_id, account_id, currency, is_primary,
                    total_balance, available_balance, withheld_balance,
                    pending_balance, reserve_balance, instant_balance,
                    as_of_time, last_refresh_time, created_at, updated_at, deleted
                ) VALUES (
                    10,
                    'DEFAULT-MERCHANT',
                    '7K8L2QWERTY89',
                    'EUR',
                    0,
                    3100.75,
                    3000.75,
                    100.00,
                    25.00,
                    0.00,
                    2995.75,
                    '2026-02-03 14:46:52',
                    '2026-02-03 14:48:52',
                    '2026-02-03 14:46:52',
                    '2026-02-03 14:52:52',
                    0
                );
INSERT INTO reporting_crypto_balances (
                    id, merchant_id, account_id, asset_symbol, quantity,
                    as_of_time, last_refresh_time, created_at, updated_at, deleted
                ) VALUES (
                    1,
                    'DEFAULT-MERCHANT',
                    '2J5M7SAMN9C2N',
                    'BTC',
                    '0.00512814',
                    '2026-02-01 08:46:52',
                    '2026-02-01 08:48:52',
                    '2026-02-01 08:46:52',
                    '2026-02-01 08:52:52',
                    0
                );
INSERT INTO reporting_crypto_balances (
                    id, merchant_id, account_id, asset_symbol, quantity,
                    as_of_time, last_refresh_time, created_at, updated_at, deleted
                ) VALUES (
                    2,
                    'DEFAULT-MERCHANT',
                    '2J5M7SAMN9C2N',
                    'ETH',
                    '1.25478900',
                    '2026-02-01 14:46:52',
                    '2026-02-01 14:48:52',
                    '2026-02-01 14:46:52',
                    '2026-02-01 14:52:52',
                    0
                );
INSERT INTO reporting_crypto_balances (
                    id, merchant_id, account_id, asset_symbol, quantity,
                    as_of_time, last_refresh_time, created_at, updated_at, deleted
                ) VALUES (
                    3,
                    'DEFAULT-MERCHANT',
                    '2J5M7SAMN9C2N',
                    'USDT',
                    '500.00',
                    '2026-02-01 20:46:52',
                    '2026-02-01 20:48:52',
                    '2026-02-01 20:46:52',
                    '2026-02-01 20:52:52',
                    0
                );
INSERT INTO reporting_crypto_balances (
                    id, merchant_id, account_id, asset_symbol, quantity,
                    as_of_time, last_refresh_time, created_at, updated_at, deleted
                ) VALUES (
                    4,
                    'DEFAULT-MERCHANT',
                    '7K8L2QWERTY89',
                    'BTC',
                    '0.02145678',
                    '2026-02-02 02:46:52',
                    '2026-02-02 02:48:52',
                    '2026-02-02 02:46:52',
                    '2026-02-02 02:52:52',
                    0
                );
INSERT INTO reporting_crypto_balances (
                    id, merchant_id, account_id, asset_symbol, quantity,
                    as_of_time, last_refresh_time, created_at, updated_at, deleted
                ) VALUES (
                    5,
                    'DEFAULT-MERCHANT',
                    '7K8L2QWERTY89',
                    'SOL',
                    '15.789012',
                    '2026-02-02 08:46:52',
                    '2026-02-02 08:48:52',
                    '2026-02-02 08:46:52',
                    '2026-02-02 08:52:52',
                    0
                );
INSERT INTO reporting_crypto_balances (
                    id, merchant_id, account_id, asset_symbol, quantity,
                    as_of_time, last_refresh_time, created_at, updated_at, deleted
                ) VALUES (
                    6,
                    'DEFAULT-MERCHANT',
                    '7K8L2QWERTY89',
                    'MATIC',
                    '250.50',
                    '2026-02-02 14:46:52',
                    '2026-02-02 14:48:52',
                    '2026-02-02 14:46:52',
                    '2026-02-02 14:52:52',
                    0
                );
INSERT OR IGNORE INTO shipping_trackers (
            merchant_id, transaction_id, tracking_number, tracking_number_type, status, carrier,
            shipment_date, quantity, notify_buyer, shipment_direction, shipment_uploader,
            account_id, tracking_url, deleted, created_at, updated_at
        ) VALUES (
            'DEFAULT-MERCHANT',
            'TXN-001',
            '123456789012',
            'CARRIER_PROVIDED',
            'SHIPPED',
            'FEDEX',
            '2024-01-15',
            1,
            1,
            'FORWARD',
            'MERCHANT',
            '2X3Y4Z5A6B7C8',
            'https://track.fedex.com/123456789012',
            0,
            datetime('now'),
            datetime('now')
        );
INSERT OR IGNORE INTO shipping_trackers (
            merchant_id, transaction_id, tracking_number, tracking_number_type, status, carrier,
            shipment_date, quantity, notify_buyer, shipment_direction, shipment_uploader,
            account_id, tracking_url, deleted, created_at, updated_at
        ) VALUES (
            'DEFAULT-MERCHANT',
            'TXN-002',
            '1Z1234567890123456',
            'CARRIER_PROVIDED',
            'IN_TRANSIT',
            'UPS',
            '2024-01-16',
            2,
            1,
            'FORWARD',
            'MERCHANT',
            '2X3Y4Z5A6B7C8',
            'https://track.ups.com/1Z1234567890123456',
            0,
            datetime('now'),
            datetime('now')
        );
INSERT OR IGNORE INTO shipping_trackers (
            merchant_id, transaction_id, tracking_number, tracking_number_type, status, carrier,
            shipment_date, quantity, notify_buyer, shipment_direction, shipment_uploader,
            account_id, tracking_url, deleted, created_at, updated_at
        ) VALUES (
            'DEFAULT-MERCHANT',
            'TXN-003',
            '91234567890123456789',
            'CARRIER_PROVIDED',
            'DELIVERED',
            'USPS',
            '2024-01-17',
            1,
            0,
            'FORWARD',
            'MERCHANT',
            '2X3Y4Z5A6B7C8',
            'https://track.usps.com/91234567890123456789',
            0,
            datetime('now'),
            datetime('now')
        );
INSERT OR IGNORE INTO tracking_events (
            merchant_id, transaction_id, event_type, old_value, new_value,
            event_description, triggered_by, event_time
        ) VALUES (
            'DEFAULT-MERCHANT',
            'TXN-001',
            'STATUS_CHANGE',
            'PENDING',
            'SHIPPED',
            'Package picked up by carrier',
            'system',
            datetime('now')
        );
INSERT OR IGNORE INTO tracking_events (
            merchant_id, transaction_id, event_type, old_value, new_value,
            event_description, triggered_by, event_time
        ) VALUES (
            'DEFAULT-MERCHANT',
            'TXN-002',
            'STATUS_CHANGE',
            'SHIPPED',
            'IN_TRANSIT',
            'Package in transit',
            'system',
            datetime('now')
        );
INSERT OR IGNORE INTO tracking_events (
            merchant_id, transaction_id, event_type, old_value, new_value,
            event_description, triggered_by, event_time
        ) VALUES (
            'DEFAULT-MERCHANT',
            'TXN-003',
            'STATUS_CHANGE',
            'IN_TRANSIT',
            'DELIVERED',
            'Package delivered to recipient',
            'system',
            datetime('now')
        );
-- Disputes Data
-- Customer disputes and chargebacks

INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-48A9E31F',
    'DISP-100000',
    'TXN-100000',
    '2026-01-02 08:46:52.419671+00:00',
    '2026-01-04 10:46:52.419671+00:00',
    'UNAUTHORISED',
    'OPEN',
    'REQUIRED_ACTION',
    'INQUIRY',
    'INTERNAL',
    2702,
    'USD',
    NULL,
    NULL,
    'buyer2327@example.com',
    'Buyer 8251',
    'seller8955@example.com',
    'Seller 3070',
    'I did not authorize this transaction. My account was compromised.',
    'Transaction was completed with valid authentication. IP address matches previous purchases.',
    NULL,
    NULL,
    NULL,
    'DEFAULT-MERCHANT',
    'EXT-100000',
    'Auto-generated dispute for digital subscription'
);
INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-12345678',
    'DISP-100001',
    'TXN-100001',
    '2026-02-14 08:46:52.419743+00:00',
    '2026-02-14 21:46:52.419743+00:00',
    'UNAUTHORISED',
    'RESOLVED',
    'RESOLVED',
    'CHARGEBACK',
    'EBAY',
    531,
    'GBP',
    'TXN-756332',
    'TXN-427999',
    'buyer8619@example.com',
    'Buyer 2078',
    'seller5062@example.com',
    'Seller 4963',
    'I did not authorize this transaction. My account was compromised.',
    'Transaction was completed with valid authentication. IP address matches previous purchases.',
    NULL,
    NULL,
    '2026-03-14 08:46:52.419754+00:00',
    'DEFAULT-MERCHANT',
    'EXT-100001',
    'Auto-generated dispute for cryptocurrency'
);
INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-ABCDEF12',
    'DISP-100002',
    'TXN-100002',
    '2026-01-12 08:46:52.419771+00:00',
    '2026-01-14 13:46:52.419771+00:00',
    'UNAUTHORISED',
    'RESOLVED',
    'RESOLVED',
    'CHARGEBACK',
    'EXTERNAL',
    3293,
    'CAD',
    NULL,
    'TXN-357909',
    'buyer6211@example.com',
    'Buyer 5429',
    'seller1566@example.com',
    'Seller 9768',
    'I did not authorize this transaction. My account was compromised.',
    'Transaction was completed with valid authentication. IP address matches previous purchases.',
    NULL,
    NULL,
    '2026-03-12 08:46:52.419777+00:00',
    'DEFAULT-MERCHANT',
    'EXT-100002',
    'Auto-generated dispute for online course'
);
INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-42942',
    'DISP-870370',
    'TXN-343680',
    '2025-12-28 08:46:52.419791+00:00',
    '2025-12-30 04:46:52.419791+00:00',
    'DUPLICATE_TRANSACTION',
    'UNDER_REVIEW',
    'UNDER_PAYPAL_REVIEW',
    'INQUIRY',
    'EBAY',
    75,
    'USD',
    NULL,
    NULL,
    'buyer8910@example.com',
    'Buyer 3638',
    'seller5037@example.com',
    'Seller 5585',
    'I was charged twice for the same order. Please refund the duplicate charge.',
    'Investigating the duplicate charge. Will process refund if confirmed.',
    NULL,
    NULL,
    NULL,
    'DEFAULT-MERCHANT',
    'EXT-943198',
    'Auto-generated dispute for subscription service'
);
INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-44600',
    'DISP-591445',
    'TXN-912104',
    '2025-12-25 08:46:52.419811+00:00',
    '2025-12-27 11:46:52.419811+00:00',
    'CREDIT_NOT_PROCESSED',
    'UNDER_REVIEW',
    'UNDER_PAYPAL_REVIEW',
    'INQUIRY',
    'EBAY',
    566,
    'USD',
    NULL,
    NULL,
    'buyer6964@example.com',
    'Buyer 3239',
    'seller8035@example.com',
    'Seller 8166',
    'I returned the home appliance on 2025-12-25 but havent received my refund yet.',
    'Return is being processed. Refund will be issued within 5-7 business days.',
    NULL,
    NULL,
    NULL,
    'DEFAULT-MERCHANT',
    'EXT-176904',
    'Auto-generated dispute for home appliance'
);
INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-96624',
    'DISP-509026',
    'TXN-560286',
    '2026-01-07 08:46:52.419832+00:00',
    '2026-01-08 23:46:52.419832+00:00',
    'MERCHANDISE_OR_SERVICE_NOT_AS_DESCRIBED',
    'UNDER_REVIEW',
    'UNDER_PAYPAL_REVIEW',
    'CHARGEBACK',
    'EBAY',
    1497,
    'GBP',
    'TXN-481565',
    'TXN-365858',
    'buyer6724@example.com',
    'Buyer 9588',
    'seller2957@example.com',
    'Seller 7634',
    'The watch I received is completely different from what was advertised. Its a counterfeit product.',
    'All our products are genuine. We can offer a partial refund or exchange.',
    NULL,
    NULL,
    NULL,
    'DEFAULT-MERCHANT',
    'EXT-954667',
    'Auto-generated dispute for watch'
);
INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-46075',
    'DISP-304611',
    'TXN-283004',
    '2026-01-18 08:46:52.419852+00:00',
    '2026-01-18 16:46:52.419852+00:00',
    'CREDIT_NOT_PROCESSED',
    'OPEN',
    'REQUIRED_ACTION',
    'INQUIRY',
    'EBAY',
    147,
    'AUD',
    NULL,
    'TXN-223109',
    'buyer8979@example.com',
    'Buyer 2478',
    'seller9855@example.com',
    'Seller 7286',
    'I returned the clothing on 2026-01-18 but havent received my refund yet.',
    'Return is being processed. Refund will be issued within 5-7 business days.',
    NULL,
    NULL,
    NULL,
    'DEFAULT-MERCHANT',
    'EXT-632428',
    'Auto-generated dispute for clothing'
);
INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-68543',
    'DISP-362348',
    'TXN-402814',
    '2026-01-07 08:46:52.419875+00:00',
    '2026-01-09 07:46:52.419875+00:00',
    'DUPLICATE_TRANSACTION',
    'OPEN',
    'REQUIRED_ACTION',
    'INQUIRY',
    'EBAY',
    401,
    'GBP',
    'TXN-945001',
    NULL,
    'buyer7783@example.com',
    'Buyer 5441',
    'seller5847@example.com',
    'Seller 4566',
    'I was charged twice for the same order. Please refund the duplicate charge.',
    'Investigating the duplicate charge. Will process refund if confirmed.',
    NULL,
    NULL,
    NULL,
    'DEFAULT-MERCHANT',
    'EXT-938623',
    'Auto-generated dispute for food delivery'
);
INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-35203',
    'DISP-999733',
    'TXN-472063',
    '2026-03-09 08:46:52.419899+00:00',
    '2026-03-11 00:46:52.419899+00:00',
    'UNAUTHORISED',
    'WAITING_FOR_BUYER_RESPONSE',
    'REQUIRED_ACTION',
    'INQUIRY',
    'EBAY',
    4942,
    'CAD',
    'TXN-827589',
    NULL,
    'buyer1447@example.com',
    'Buyer 2391',
    'seller1244@example.com',
    'Seller 8031',
    'I did not authorize this transaction. My account was compromised.',
    'Transaction was completed with valid authentication. IP address matches previous purchases.',
    NULL,
    '2026-03-21 00:46:52.419899+00:00',
    NULL,
    'DEFAULT-MERCHANT',
    'EXT-468868',
    'Auto-generated dispute for digital subscription'
);
INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-50560',
    'DISP-123356',
    'TXN-580848',
    '2026-01-02 08:46:52.419933+00:00',
    '2026-01-04 09:46:52.419933+00:00',
    'MERCHANDISE_OR_SERVICE_NOT_AS_DESCRIBED',
    'WAITING_FOR_BUYER_RESPONSE',
    'REQUIRED_ACTION',
    'INQUIRY',
    'INTERNAL',
    1400,
    'GBP',
    'TXN-728087',
    'TXN-777410',
    'buyer1971@example.com',
    'Buyer 8924',
    'seller4496@example.com',
    'Seller 7769',
    'The watch I received is completely different from what was advertised. Its a counterfeit product.',
    'All our products are genuine. We can offer a partial refund or exchange.',
    NULL,
    '2026-01-12 09:46:52.419933+00:00',
    NULL,
    'DEFAULT-MERCHANT',
    'EXT-496465',
    'Auto-generated dispute for watch'
);
INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-89360',
    'DISP-456508',
    'TXN-856680',
    '2026-03-13 08:46:52.419954+00:00',
    '2026-03-13 09:46:52.419954+00:00',
    'MERCHANDISE_OR_SERVICE_NOT_AS_DESCRIBED',
    'WAITING_FOR_BUYER_RESPONSE',
    'REQUIRED_ACTION',
    'INQUIRY',
    'INTERNAL',
    1249,
    'USD',
    'TXN-286143',
    'TXN-593407',
    'buyer1408@example.com',
    'Buyer 8411',
    'seller8810@example.com',
    'Seller 5761',
    'The perfume I received is completely different from what was advertised. Its a counterfeit product.',
    'All our products are genuine. We can offer a partial refund or exchange.',
    NULL,
    '2026-03-23 09:46:52.419954+00:00',
    NULL,
    'DEFAULT-MERCHANT',
    'EXT-590299',
    'Auto-generated dispute for perfume'
);
INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-54001',
    'DISP-243266',
    'TXN-326531',
    '2026-01-04 08:46:52.419972+00:00',
    '2026-01-04 15:46:52.419972+00:00',
    'MERCHANDISE_OR_SERVICE_NOT_AS_DESCRIBED',
    'RESOLVED',
    'RESOLVED',
    'CHARGEBACK',
    'EXTERNAL',
    79,
    'CAD',
    'TXN-848443',
    'TXN-898553',
    'buyer7710@example.com',
    'Buyer 6192',
    'seller2064@example.com',
    'Seller 2313',
    'The shoes I received is completely different from what was advertised. Its a counterfeit product.',
    'All our products are genuine. We can offer a partial refund or exchange.',
    NULL,
    NULL,
    '2026-03-16 08:46:52.419979+00:00',
    'DEFAULT-MERCHANT',
    'EXT-742602',
    'Auto-generated dispute for shoes'
);
INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-13926',
    'DISP-133320',
    'TXN-935201',
    '2026-02-11 08:46:52.419992+00:00',
    '2026-02-14 00:46:52.419992+00:00',
    'UNAUTHORISED',
    'UNDER_REVIEW',
    'UNDER_PAYPAL_REVIEW',
    'INQUIRY',
    'PAYPAL_RESOLUTION_CENTER',
    907,
    'USD',
    'TXN-637573',
    'TXN-692266',
    'buyer3263@example.com',
    'Buyer 7419',
    'seller8661@example.com',
    'Seller 6540',
    'I did not authorize this transaction. My account was compromised.',
    'Transaction was completed with valid authentication. IP address matches previous purchases.',
    NULL,
    NULL,
    NULL,
    'DEFAULT-MERCHANT',
    'EXT-132514',
    'Auto-generated dispute for online course'
);
INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-69919',
    'DISP-435315',
    'TXN-629461',
    '2026-03-03 08:46:52.420010+00:00',
    '2026-03-04 03:46:52.420010+00:00',
    'MERCHANDISE_OR_SERVICE_NOT_AS_DESCRIBED',
    'OPEN',
    'REQUIRED_ACTION',
    'INQUIRY',
    'INTERNAL',
    196,
    'AUD',
    NULL,
    'TXN-949433',
    'buyer5074@example.com',
    'Buyer 1052',
    'seller3904@example.com',
    'Seller 7417',
    'The watch I received is completely different from what was advertised. Its a counterfeit product.',
    'All our products are genuine. We can offer a partial refund or exchange.',
    NULL,
    NULL,
    NULL,
    'DEFAULT-MERCHANT',
    'EXT-979020',
    'Auto-generated dispute for watch'
);
INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-54226',
    'DISP-432329',
    'TXN-381421',
    '2025-12-19 08:46:52.420025+00:00',
    '2025-12-20 22:46:52.420025+00:00',
    'UNAUTHORISED',
    'OTHER',
    'RESOLVED',
    'ARBITRATION',
    'EXTERNAL',
    3945,
    'GBP',
    'TXN-362863',
    NULL,
    'buyer6545@example.com',
    'Buyer 6075',
    'seller3206@example.com',
    'Seller 4272',
    'I did not authorize this transaction. My account was compromised.',
    'Transaction was completed with valid authentication. IP address matches previous purchases.',
    NULL,
    NULL,
    '2026-03-12 08:46:52.420030+00:00',
    'DEFAULT-MERCHANT',
    'EXT-732646',
    'Auto-generated dispute for software license'
);
INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-11270',
    'DISP-602895',
    'TXN-960106',
    '2026-01-30 08:46:52.420044+00:00',
    '2026-02-01 07:46:52.420044+00:00',
    'DUPLICATE_TRANSACTION',
    'UNDER_REVIEW',
    'UNDER_PAYPAL_REVIEW',
    'CHARGEBACK',
    'INTERNAL',
    401,
    'USD',
    NULL,
    'TXN-140278',
    'buyer7479@example.com',
    'Buyer 5846',
    'seller3382@example.com',
    'Seller 8418',
    'I was charged twice for the same order. Please refund the duplicate charge.',
    'Investigating the duplicate charge. Will process refund if confirmed.',
    NULL,
    NULL,
    NULL,
    'DEFAULT-MERCHANT',
    'EXT-331207',
    'Auto-generated dispute for subscription service'
);
INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-72534',
    'DISP-497017',
    'TXN-552486',
    '2026-03-17 08:46:52.420060+00:00',
    '2026-03-18 16:46:52.420060+00:00',
    'MERCHANDISE_OR_SERVICE_NOT_AS_DESCRIBED',
    'WAITING_FOR_SELLER_RESPONSE',
    'REQUIRED_OTHER_PARTY_ACTION',
    'INQUIRY',
    'PAYPAL_RESOLUTION_CENTER',
    482,
    'GBP',
    'TXN-565283',
    NULL,
    'buyer9232@example.com',
    'Buyer 2421',
    'seller5278@example.com',
    'Seller 3126',
    'The jewelry I received is completely different from what was advertised. Its a counterfeit product.',
    'All our products are genuine. We can offer a partial refund or exchange.',
    '2026-03-26 16:46:52.420060+00:00',
    NULL,
    NULL,
    'DEFAULT-MERCHANT',
    'EXT-278174',
    'Auto-generated dispute for jewelry'
);
INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-91504',
    'DISP-986206',
    'TXN-479634',
    '2026-01-02 08:46:52.420077+00:00',
    '2026-01-05 07:46:52.420077+00:00',
    'CREDIT_NOT_PROCESSED',
    'WAITING_FOR_SELLER_RESPONSE',
    'REQUIRED_OTHER_PARTY_ACTION',
    'INQUIRY',
    'PAYPAL_RESOLUTION_CENTER',
    729,
    'GBP',
    NULL,
    NULL,
    'buyer5916@example.com',
    'Buyer 5759',
    'seller4812@example.com',
    'Seller 5559',
    'I returned the toy on 2026-01-02 but havent received my refund yet.',
    'Return is being processed. Refund will be issued within 5-7 business days.',
    '2026-01-12 07:46:52.420077+00:00',
    NULL,
    NULL,
    'DEFAULT-MERCHANT',
    'EXT-875958',
    'Auto-generated dispute for toy'
);
INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-13369',
    'DISP-962034',
    'TXN-614641',
    '2026-01-31 08:46:52.420093+00:00',
    '2026-02-01 13:46:52.420093+00:00',
    'DUPLICATE_TRANSACTION',
    'OTHER',
    'RESOLVED',
    'ARBITRATION',
    'PAYPAL_RESOLUTION_CENTER',
    249,
    'GBP',
    'TXN-671957',
    'TXN-577050',
    'buyer2402@example.com',
    'Buyer 3569',
    'seller9716@example.com',
    'Seller 7538',
    'I was charged twice for the same order. Please refund the duplicate charge.',
    'Investigating the duplicate charge. Will process refund if confirmed.',
    NULL,
    NULL,
    '2026-03-14 08:46:52.420098+00:00',
    'DEFAULT-MERCHANT',
    'EXT-477614',
    'Auto-generated dispute for ride service'
);
INSERT OR IGNORE INTO disputes (
    dispute_id, id, disputed_transaction_id, create_time, update_time,
    reason, status, dispute_state, dispute_life_cycle_stage, dispute_channel,
    dispute_amount_value, dispute_amount_currency,
    buyer_transaction_id, seller_transaction_id,
    buyer_email, buyer_name, seller_email, seller_name,
    buyer_message, seller_response,
    seller_response_due_date, buyer_response_due_date, resolved_time,
    merchant_id, external_id, notes
) VALUES (
    'PP-D-77270',
    'DISP-523673',
    'TXN-158777',
    '2026-01-05 08:46:52.420112+00:00',
    '2026-01-07 08:46:52.420112+00:00',
    'MERCHANDISE_OR_SERVICE_NOT_AS_DESCRIBED',
    'WAITING_FOR_BUYER_RESPONSE',
    'REQUIRED_ACTION',
    'INQUIRY',
    'EXTERNAL',
    368,
    'AUD',
    NULL,
    'TXN-489655',
    'buyer2554@example.com',
    'Buyer 8534',
    'seller7906@example.com',
    'Seller 9236',
    'The jewelry I received is completely different from what was advertised. Its a counterfeit product.',
    'All our products are genuine. We can offer a partial refund or exchange.',
    NULL,
    '2026-01-17 08:46:52.420112+00:00',
    NULL,
    'DEFAULT-MERCHANT',
    'EXT-850519',
    'Auto-generated dispute for jewelry'
);

-- Dispute Messages

INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-691389',
    'PP-D-48A9E31F',
    'BUYER',
    '2026-03-01 11:46:52.420313+00:00',
    'I have uploaded the requested documentation. Please review.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-331552',
    'PP-D-48A9E31F',
    'SELLER',
    '2026-03-02 06:46:52.420325+00:00',
    'We have processed the refund as requested. Please allow 3-5 business days.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-389113',
    'PP-D-48A9E31F',
    'PAYPAL',
    '2026-03-13 22:46:52.420333+00:00',
    'Please provide additional documentation to support your claim.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-371076',
    'PP-D-12345678',
    'PAYPAL',
    '2026-02-17 05:46:52.420350+00:00',
    'Please provide additional documentation to support your claim.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-168925',
    'PP-D-ABCDEF12',
    'SELLER',
    '2026-03-09 12:46:52.420359+00:00',
    'We apologize for the inconvenience. We can offer a full refund or replacement.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-297297',
    'PP-D-42942',
    'SELLER',
    '2026-03-05 04:46:52.420368+00:00',
    'We have processed the refund as requested. Please allow 3-5 business days.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-725373',
    'PP-D-44600',
    'BUYER',
    '2026-02-16 16:46:52.420377+00:00',
    'I need help with this dispute. The item I received doesn''t match the description.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-232931',
    'PP-D-44600',
    'PAYPAL',
    '2026-03-14 06:46:52.420381+00:00',
    'This dispute has been reviewed and a decision has been made.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-545626',
    'PP-D-96624',
    'BUYER',
    '2026-03-03 07:46:52.420391+00:00',
    'I have uploaded the requested documentation. Please review.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-693270',
    'PP-D-96624',
    'PAYPAL',
    '2026-02-22 02:46:52.420394+00:00',
    'This dispute has been reviewed and a decision has been made.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-496613',
    'PP-D-46075',
    'SELLER',
    '2026-03-08 11:46:52.420404+00:00',
    'We have processed the refund as requested. Please allow 3-5 business days.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-102505',
    'PP-D-68543',
    'SELLER',
    '2026-03-16 18:46:52.420412+00:00',
    'We have processed the refund as requested. Please allow 3-5 business days.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-373974',
    'PP-D-35203',
    'SELLER',
    '2026-03-15 18:46:52.420419+00:00',
    'We have processed the refund as requested. Please allow 3-5 business days.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-173490',
    'PP-D-50560',
    'SELLER',
    '2026-02-26 12:46:52.420426+00:00',
    'We have processed the refund as requested. Please allow 3-5 business days.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-780008',
    'PP-D-50560',
    'PAYPAL',
    '2026-03-16 14:46:52.420430+00:00',
    'Please provide additional documentation to support your claim.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-484387',
    'PP-D-89360',
    'PAYPAL',
    '2026-03-05 03:46:52.420438+00:00',
    'This dispute has been reviewed and a decision has been made.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-441717',
    'PP-D-54001',
    'SELLER',
    '2026-02-27 03:46:52.420444+00:00',
    'We have processed the refund as requested. Please allow 3-5 business days.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-244645',
    'PP-D-54001',
    'SELLER',
    '2026-02-21 10:46:52.420448+00:00',
    'We have processed the refund as requested. Please allow 3-5 business days.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-200329',
    'PP-D-54001',
    'BUYER',
    '2026-02-20 08:46:52.420452+00:00',
    'I have uploaded the requested documentation. Please review.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-880967',
    'PP-D-13926',
    'BUYER',
    '2026-02-27 00:46:52.420462+00:00',
    'I need help with this dispute. The item I received doesn''t match the description.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-505024',
    'PP-D-13926',
    'SELLER',
    '2026-03-15 09:46:52.420466+00:00',
    'We have processed the refund as requested. Please allow 3-5 business days.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-756425',
    'PP-D-13926',
    'BUYER',
    '2026-02-26 15:46:52.420469+00:00',
    'I need help with this dispute. The item I received doesn''t match the description.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-951218',
    'PP-D-69919',
    'BUYER',
    '2026-02-19 05:46:52.420481+00:00',
    'I have uploaded the requested documentation. Please review.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-419619',
    'PP-D-69919',
    'SELLER',
    '2026-02-27 14:46:52.420484+00:00',
    'We have processed the refund as requested. Please allow 3-5 business days.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-280184',
    'PP-D-54226',
    'BUYER',
    '2026-03-16 08:46:52.420493+00:00',
    'I have uploaded the requested documentation. Please review.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-333570',
    'PP-D-54226',
    'PAYPAL',
    '2026-03-03 01:46:52.420496+00:00',
    'Please provide additional documentation to support your claim.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-965554',
    'PP-D-54226',
    'BUYER',
    '2026-03-12 15:46:52.420500+00:00',
    'I need help with this dispute. The item I received doesn''t match the description.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-582440',
    'PP-D-11270',
    'SELLER',
    '2026-02-15 09:46:52.420529+00:00',
    'We have processed the refund as requested. Please allow 3-5 business days.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-881872',
    'PP-D-11270',
    'PAYPAL',
    '2026-03-14 16:46:52.420533+00:00',
    'Please provide additional documentation to support your claim.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-956385',
    'PP-D-72534',
    'PAYPAL',
    '2026-03-06 15:46:52.420541+00:00',
    'Please provide additional documentation to support your claim.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-680709',
    'PP-D-72534',
    'BUYER',
    '2026-02-17 13:46:52.420545+00:00',
    'I have uploaded the requested documentation. Please review.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-639275',
    'PP-D-72534',
    'SELLER',
    '2026-02-23 06:46:52.420548+00:00',
    'We apologize for the inconvenience. We can offer a full refund or replacement.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-691910',
    'PP-D-91504',
    'BUYER',
    '2026-03-16 20:46:52.420559+00:00',
    'I have uploaded the requested documentation. Please review.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-577009',
    'PP-D-13369',
    'BUYER',
    '2026-03-10 01:46:52.420566+00:00',
    'I have uploaded the requested documentation. Please review.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-258557',
    'PP-D-77270',
    'BUYER',
    '2026-03-12 15:46:52.420572+00:00',
    'I have uploaded the requested documentation. Please review.'
);
INSERT OR IGNORE INTO dispute_messages (
    id, dispute_id, posted_by, time_posted, content
) VALUES (
    'MSG-121446',
    'PP-D-77270',
    'PAYPAL',
    '2026-03-09 21:46:52.420576+00:00',
    'This dispute has been reviewed and a decision has been made.'
);

-- Dispute Evidence

INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-389283',
    'PP-D-48A9E31F',
    'PROOF_OF_REFUND',
    '{"note": "Evidence for proof of refund", "document_name": "proof_of_refund_document.pdf", "uploaded_by": "BUYER"}',
    '2026-03-03 13:46:52.420591+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-613617',
    'PP-D-12345678',
    'PROOF_OF_DELIVERY',
    '{"note": "Evidence for proof of delivery", "document_name": "proof_of_delivery_document.pdf", "uploaded_by": "SELLER"}',
    '2026-03-13 13:46:52.420626+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-451031',
    'PP-D-ABCDEF12',
    'PROOF_OF_FULFILLMENT',
    '{"note": "Evidence for proof of fulfillment", "document_name": "proof_of_fulfillment_document.pdf", "uploaded_by": "SELLER"}',
    '2026-02-28 05:46:52.420643+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-621377',
    'PP-D-ABCDEF12',
    'PROOF_OF_DELIVERY',
    '{"note": "Evidence for proof of delivery", "document_name": "proof_of_delivery_document.pdf", "uploaded_by": "SELLER"}',
    '2026-03-04 21:46:52.420649+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-810742',
    'PP-D-42942',
    'PROOF_OF_RECEIPT',
    '{"note": "Evidence for proof of receipt", "document_name": "proof_of_receipt_document.pdf", "uploaded_by": "SELLER"}',
    '2026-03-07 16:46:52.420668+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-806188',
    'PP-D-44600',
    'PROOF_OF_RECEIPT',
    '{"note": "Evidence for proof of receipt", "document_name": "proof_of_receipt_document.pdf", "uploaded_by": "SELLER"}',
    '2026-03-16 22:46:52.420682+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-218110',
    'PP-D-44600',
    'TRACKING_INFORMATION',
    '{"note": "Evidence for tracking information", "document_name": "tracking_information_document.pdf", "uploaded_by": "BUYER"}',
    '2026-02-18 22:46:52.420687+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-321422',
    'PP-D-96624',
    'PROOF_OF_DELIVERY',
    '{"note": "Evidence for proof of delivery", "document_name": "proof_of_delivery_document.pdf", "uploaded_by": "BUYER"}',
    '2026-03-12 17:46:52.420704+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-811880',
    'PP-D-46075',
    'PROOF_OF_DELIVERY',
    '{"note": "Evidence for proof of delivery", "document_name": "proof_of_delivery_document.pdf", "uploaded_by": "SELLER"}',
    '2026-02-23 21:46:52.420715+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-895213',
    'PP-D-68543',
    'PROOF_OF_FULFILLMENT',
    '{"note": "Evidence for proof of fulfillment", "document_name": "proof_of_fulfillment_document.pdf", "uploaded_by": "SELLER"}',
    '2026-03-14 23:46:52.420727+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-840792',
    'PP-D-35203',
    'PROOF_OF_DELIVERY',
    '{"note": "Evidence for proof of delivery", "document_name": "proof_of_delivery_document.pdf", "uploaded_by": "BUYER"}',
    '2026-02-16 14:46:52.420738+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-185461',
    'PP-D-50560',
    'PROOF_OF_REFUND',
    '{"note": "Evidence for proof of refund", "document_name": "proof_of_refund_document.pdf", "uploaded_by": "SELLER"}',
    '2026-02-21 03:46:52.420750+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-160774',
    'PP-D-50560',
    'PROOF_OF_REFUND',
    '{"note": "Evidence for proof of refund", "document_name": "proof_of_refund_document.pdf", "uploaded_by": "BUYER"}',
    '2026-03-14 20:46:52.420755+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-493281',
    'PP-D-89360',
    'PROOF_OF_DELIVERY',
    '{"note": "Evidence for proof of delivery", "document_name": "proof_of_delivery_document.pdf", "uploaded_by": "SELLER"}',
    '2026-03-09 06:46:52.420772+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-182844',
    'PP-D-54001',
    'PROOF_OF_REFUND',
    '{"note": "Evidence for proof of refund", "document_name": "proof_of_refund_document.pdf", "uploaded_by": "BUYER"}',
    '2026-03-01 00:46:52.420783+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-944458',
    'PP-D-13926',
    'PROOF_OF_DELIVERY',
    '{"note": "Evidence for proof of delivery", "document_name": "proof_of_delivery_document.pdf", "uploaded_by": "SELLER"}',
    '2026-03-05 21:46:52.420794+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-785974',
    'PP-D-13926',
    'PROOF_OF_REFUND',
    '{"note": "Evidence for proof of refund", "document_name": "proof_of_refund_document.pdf", "uploaded_by": "SELLER"}',
    '2026-02-17 01:46:52.420799+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-827907',
    'PP-D-69919',
    'TRACKING_INFORMATION',
    '{"note": "Evidence for tracking information", "document_name": "tracking_information_document.pdf", "uploaded_by": "BUYER"}',
    '2026-02-22 14:46:52.420813+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-594747',
    'PP-D-54226',
    'TRACKING_INFORMATION',
    '{"note": "Evidence for tracking information", "document_name": "tracking_information_document.pdf", "uploaded_by": "SELLER"}',
    '2026-03-06 18:46:52.420824+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-256330',
    'PP-D-11270',
    'PROOF_OF_DELIVERY',
    '{"note": "Evidence for proof of delivery", "document_name": "proof_of_delivery_document.pdf", "uploaded_by": "SELLER"}',
    '2026-02-17 16:46:52.420835+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-561566',
    'PP-D-11270',
    'PROOF_OF_REFUND',
    '{"note": "Evidence for proof of refund", "document_name": "proof_of_refund_document.pdf", "uploaded_by": "BUYER"}',
    '2026-02-20 17:46:52.420839+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-526125',
    'PP-D-72534',
    'PROOF_OF_REFUND',
    '{"note": "Evidence for proof of refund", "document_name": "proof_of_refund_document.pdf", "uploaded_by": "SELLER"}',
    '2026-03-10 05:46:52.420853+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-658449',
    'PP-D-72534',
    'TRACKING_INFORMATION',
    '{"note": "Evidence for tracking information", "document_name": "tracking_information_document.pdf", "uploaded_by": "BUYER"}',
    '2026-03-15 23:46:52.420858+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-716108',
    'PP-D-91504',
    'PROOF_OF_RECEIPT',
    '{"note": "Evidence for proof of receipt", "document_name": "proof_of_receipt_document.pdf", "uploaded_by": "BUYER"}',
    '2026-03-16 10:46:52.420873+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-260391',
    'PP-D-13369',
    'PROOF_OF_FULFILLMENT',
    '{"note": "Evidence for proof of fulfillment", "document_name": "proof_of_fulfillment_document.pdf", "uploaded_by": "BUYER"}',
    '2026-02-25 01:46:52.420883+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-677048',
    'PP-D-13369',
    'TRACKING_INFORMATION',
    '{"note": "Evidence for tracking information", "document_name": "tracking_information_document.pdf", "uploaded_by": "BUYER"}',
    '2026-03-17 20:46:52.420887+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-313814',
    'PP-D-77270',
    'PROOF_OF_DELIVERY',
    '{"note": "Evidence for proof of delivery", "document_name": "proof_of_delivery_document.pdf", "uploaded_by": "BUYER"}',
    '2026-02-28 12:46:52.420902+00:00'
);
INSERT OR IGNORE INTO dispute_evidence (
    id, dispute_id, evidence_type, evidence_info, time_posted
) VALUES (
    'EVD-701102',
    'PP-D-77270',
    'PROOF_OF_FULFILLMENT',
    '{"note": "Evidence for proof of fulfillment", "document_name": "proof_of_fulfillment_document.pdf", "uploaded_by": "BUYER"}',
    '2026-03-01 20:46:52.420907+00:00'
);

-- PayPal Webhooks - Event Types and Webhooks

INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.AUTHORIZATION.CREATED', 'A payment authorization was created', 'ENABLED', 'PAYMENT.AUTHORIZATION', '["1.0", "2.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.AUTHORIZATION.VOIDED', 'A payment authorization was voided', 'ENABLED', 'PAYMENT.AUTHORIZATION', '["1.0", "2.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.CAPTURE.COMPLETED', 'A payment capture was completed', 'ENABLED', 'PAYMENT.CAPTURE', '["1.0", "2.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.CAPTURE.DENIED', 'A payment capture was denied', 'ENABLED', 'PAYMENT.CAPTURE', '["1.0", "2.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.CAPTURE.PENDING', 'A payment capture is pending', 'ENABLED', 'PAYMENT.CAPTURE', '["1.0", "2.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.CAPTURE.REFUNDED', 'A payment capture was refunded', 'ENABLED', 'PAYMENT.CAPTURE', '["1.0", "2.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.CAPTURE.REVERSED', 'A payment capture was reversed', 'ENABLED', 'PAYMENT.CAPTURE', '["1.0", "2.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('CHECKOUT.ORDER.APPROVED', 'A checkout order was approved by buyer', 'ENABLED', 'CHECKOUT.ORDER', '["2.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('CHECKOUT.ORDER.SAVED', 'A checkout order was saved', 'ENABLED', 'CHECKOUT.ORDER', '["2.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('CHECKOUT.ORDER.VOIDED', 'A checkout order was voided', 'ENABLED', 'CHECKOUT.ORDER', '["2.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('CHECKOUT.ORDER.COMPLETED', 'A checkout order was completed', 'ENABLED', 'CHECKOUT.ORDER', '["2.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('CHECKOUT.PAYMENT-APPROVAL.REVERSED', 'A payment approval was reversed', 'ENABLED', 'CHECKOUT.PAYMENT', '["2.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('CUSTOMER.DISPUTE.CREATED', 'A customer dispute was created', 'ENABLED', 'CUSTOMER.DISPUTE', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('CUSTOMER.DISPUTE.RESOLVED', 'A customer dispute was resolved', 'ENABLED', 'CUSTOMER.DISPUTE', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('CUSTOMER.DISPUTE.UPDATED', 'A customer dispute was updated', 'ENABLED', 'CUSTOMER.DISPUTE', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('BILLING.SUBSCRIPTION.CREATED', 'A billing subscription was created', 'ENABLED', 'BILLING.SUBSCRIPTION', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('BILLING.SUBSCRIPTION.ACTIVATED', 'A billing subscription was activated', 'ENABLED', 'BILLING.SUBSCRIPTION', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('BILLING.SUBSCRIPTION.UPDATED', 'A billing subscription was updated', 'ENABLED', 'BILLING.SUBSCRIPTION', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('BILLING.SUBSCRIPTION.EXPIRED', 'A billing subscription has expired', 'ENABLED', 'BILLING.SUBSCRIPTION', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('BILLING.SUBSCRIPTION.CANCELLED', 'A billing subscription was cancelled', 'ENABLED', 'BILLING.SUBSCRIPTION', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('BILLING.SUBSCRIPTION.SUSPENDED', 'A billing subscription was suspended', 'ENABLED', 'BILLING.SUBSCRIPTION', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('BILLING.SUBSCRIPTION.PAYMENT.FAILED', 'A billing subscription payment failed', 'ENABLED', 'BILLING.SUBSCRIPTION', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('BILLING.PLAN.CREATED', 'A billing plan was created', 'ENABLED', 'BILLING.PLAN', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('BILLING.PLAN.UPDATED', 'A billing plan was updated', 'ENABLED', 'BILLING.PLAN', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('BILLING.PLAN.PRICING-CHANGE.ACTIVATED', 'A billing plan pricing change was activated', 'ENABLED', 'BILLING.PLAN', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('INVOICING.INVOICE.CREATED', 'An invoice was created', 'ENABLED', 'INVOICING.INVOICE', '["1.0", "2.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('INVOICING.INVOICE.UPDATED', 'An invoice was updated', 'ENABLED', 'INVOICING.INVOICE', '["1.0", "2.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('INVOICING.INVOICE.CANCELLED', 'An invoice was cancelled', 'ENABLED', 'INVOICING.INVOICE', '["1.0", "2.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('INVOICING.INVOICE.PAID', 'An invoice was paid', 'ENABLED', 'INVOICING.INVOICE', '["1.0", "2.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('INVOICING.INVOICE.REFUNDED', 'An invoice was refunded', 'ENABLED', 'INVOICING.INVOICE', '["1.0", "2.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('INVOICING.INVOICE.SCHEDULED', 'An invoice was scheduled', 'ENABLED', 'INVOICING.INVOICE', '["2.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('VAULT.CREDIT-CARD.CREATED', 'A credit card was vaulted', 'ENABLED', 'VAULT', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('VAULT.CREDIT-CARD.DELETED', 'A vaulted credit card was deleted', 'ENABLED', 'VAULT', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('VAULT.CREDIT-CARD.UPDATED', 'A vaulted credit card was updated', 'ENABLED', 'VAULT', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.ORDER.CANCELLED', 'A payment order was cancelled', 'ENABLED', 'PAYMENT.ORDER', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.ORDER.CREATED', 'A payment order was created', 'ENABLED', 'PAYMENT.ORDER', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.PAYOUTSBATCH.DENIED', 'A payouts batch was denied', 'ENABLED', 'PAYMENT.PAYOUTS', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.PAYOUTSBATCH.PROCESSING', 'A payouts batch is processing', 'ENABLED', 'PAYMENT.PAYOUTS', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.PAYOUTSBATCH.SUCCESS', 'A payouts batch succeeded', 'ENABLED', 'PAYMENT.PAYOUTS', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.PAYOUTS-ITEM.BLOCKED', 'A payout item was blocked', 'ENABLED', 'PAYMENT.PAYOUTS', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.PAYOUTS-ITEM.CANCELED', 'A payout item was canceled', 'ENABLED', 'PAYMENT.PAYOUTS', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.PAYOUTS-ITEM.DENIED', 'A payout item was denied', 'ENABLED', 'PAYMENT.PAYOUTS', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.PAYOUTS-ITEM.FAILED', 'A payout item failed', 'ENABLED', 'PAYMENT.PAYOUTS', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.PAYOUTS-ITEM.HELD', 'A payout item was held', 'ENABLED', 'PAYMENT.PAYOUTS', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.PAYOUTS-ITEM.REFUNDED', 'A payout item was refunded', 'ENABLED', 'PAYMENT.PAYOUTS', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.PAYOUTS-ITEM.RETURNED', 'A payout item was returned', 'ENABLED', 'PAYMENT.PAYOUTS', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.PAYOUTS-ITEM.SUCCEEDED', 'A payout item succeeded', 'ENABLED', 'PAYMENT.PAYOUTS', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.PAYOUTS-ITEM.UNCLAIMED', 'A payout item was unclaimed', 'ENABLED', 'PAYMENT.PAYOUTS', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.REFERENCED-PAYOUTS-ITEM.COMPLETED', 'A referenced payout item was completed', 'ENABLED', 'PAYMENT.REFERENCED-PAYOUTS', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.SALE.COMPLETED', 'A sale payment was completed', 'ENABLED', 'PAYMENT.SALE', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.SALE.DENIED', 'A sale payment was denied', 'ENABLED', 'PAYMENT.SALE', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.SALE.PENDING', 'A sale payment is pending', 'ENABLED', 'PAYMENT.SALE', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.SALE.REFUNDED', 'A sale payment was refunded', 'ENABLED', 'PAYMENT.SALE', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('PAYMENT.SALE.REVERSED', 'A sale payment was reversed', 'ENABLED', 'PAYMENT.SALE', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('RISK.DISPUTE.CREATED', 'A risk dispute was created', 'ENABLED', 'RISK.DISPUTE', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('MERCHANT.ONBOARDING.COMPLETED', 'Merchant onboarding was completed', 'ENABLED', 'MERCHANT', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('MERCHANT.PARTNER-CONSENT.GRANTED', 'Merchant granted partner consent', 'ENABLED', 'MERCHANT', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('MERCHANT.PARTNER-CONSENT.REVOKED', 'Merchant revoked partner consent', 'ENABLED', 'MERCHANT', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('MERCHANT.PRODUCT-SUBSCRIPTION.CREATED', 'A merchant product subscription was created', 'ENABLED', 'MERCHANT', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('MERCHANT.PRODUCT-SUBSCRIPTION.UPDATED', 'A merchant product subscription was updated', 'ENABLED', 'MERCHANT', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('MERCHANT.PRODUCT-SUBSCRIPTION.CANCELLED', 'A merchant product subscription was cancelled', 'ENABLED', 'MERCHANT', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('CATALOG.PRODUCT.CREATED', 'A catalog product was created', 'ENABLED', 'CATALOG.PRODUCT', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('CATALOG.PRODUCT.UPDATED', 'A catalog product was updated', 'ENABLED', 'CATALOG.PRODUCT', '["1.0"]', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhook_event_types (name, description, status, category, resource_versions, created_at, updated_at) VALUES ('CATALOG.PRODUCT.DELETED', 'A catalog product was deleted', 'ENABLED', 'CATALOG.PRODUCT', '["1.0"]', datetime('now'), datetime('now'));

INSERT OR IGNORE INTO webhooks (id, url, merchant_id, status, created_at, updated_at) VALUES ('WH-0001', 'https://example.com/webhooks/paypal/core', 'DEFAULT-MERCHANT', 'ENABLED', datetime('now'), datetime('now'));
INSERT OR IGNORE INTO webhooks (id, url, merchant_id, status, created_at, updated_at) VALUES ('WH-0002', 'https://example.com/webhooks/paypal/disputes', 'DEFAULT-MERCHANT', 'ENABLED', datetime('now'), datetime('now'));

-- Webhook Event Subscriptions (association table)
INSERT OR IGNORE INTO webhook_event_subscriptions (webhook_id, event_type_id) SELECT 'WH-0001', id FROM webhook_event_types WHERE name = 'PAYMENT.AUTHORIZATION.CREATED';
INSERT OR IGNORE INTO webhook_event_subscriptions (webhook_id, event_type_id) SELECT 'WH-0001', id FROM webhook_event_types WHERE name = 'PAYMENT.CAPTURE.COMPLETED';
INSERT OR IGNORE INTO webhook_event_subscriptions (webhook_id, event_type_id) SELECT 'WH-0001', id FROM webhook_event_types WHERE name = 'CHECKOUT.ORDER.APPROVED';
INSERT OR IGNORE INTO webhook_event_subscriptions (webhook_id, event_type_id) SELECT 'WH-0002', id FROM webhook_event_types WHERE name = 'CUSTOMER.DISPUTE.CREATED';
INSERT OR IGNORE INTO webhook_event_subscriptions (webhook_id, event_type_id) SELECT 'WH-0002', id FROM webhook_event_types WHERE name = 'CUSTOMER.DISPUTE.UPDATED';
INSERT OR IGNORE INTO webhook_event_subscriptions (webhook_id, event_type_id) SELECT 'WH-0002', id FROM webhook_event_types WHERE name = 'CUSTOMER.DISPUTE.RESOLVED';

-- Webhook Events
INSERT OR IGNORE INTO webhook_events (id, event_version, create_time, resource_type, event_type, summary, resource, merchant_id, created_at) VALUES ('WH-1EVT-0001', '1.0', '2024-01-15T10:30:00+00:00', 'authorization', 'PAYMENT.AUTHORIZATION.CREATED', 'Payment authorization created for order #12345', '{"id": "AUTH-123456789", "status": "CREATED", "amount": {"currency_code": "USD", "value": "100.00"}, "create_time": "2024-01-15T10:30:00Z", "update_time": "2024-01-15T10:30:00Z"}', 'DEFAULT-MERCHANT', datetime('now'));
INSERT OR IGNORE INTO webhook_events (id, event_version, create_time, resource_type, event_type, summary, resource, merchant_id, created_at) VALUES ('WH-1EVT-0002', '1.0', '2024-01-15T10:35:00+00:00', 'capture', 'PAYMENT.CAPTURE.COMPLETED', 'Payment capture completed for authorization AUTH-123456789', '{"id": "CAPT-987654321", "status": "COMPLETED", "amount": {"currency_code": "USD", "value": "100.00"}, "create_time": "2024-01-15T10:35:00Z", "update_time": "2024-01-15T10:35:00Z"}', 'DEFAULT-MERCHANT', datetime('now'));
INSERT OR IGNORE INTO webhook_events (id, event_version, create_time, resource_type, event_type, summary, resource, merchant_id, created_at) VALUES ('WH-1EVT-0003', '2.0', '2024-01-15T11:00:00+00:00', 'order', 'CHECKOUT.ORDER.APPROVED', 'Checkout order approved by buyer', '{"id": "ORDER-456789123", "status": "APPROVED", "amount": {"currency_code": "USD", "value": "150.00"}, "create_time": "2024-01-15T11:00:00Z", "update_time": "2024-01-15T11:00:00Z"}', 'DEFAULT-MERCHANT', datetime('now'));
INSERT OR IGNORE INTO webhook_events (id, event_version, create_time, resource_type, event_type, summary, resource, merchant_id, created_at) VALUES ('WH-1EVT-0004', '1.0', '2024-01-16T14:20:00+00:00', 'subscription', 'BILLING.SUBSCRIPTION.CREATED', 'Billing subscription created for plan PLAN-123456', '{"id": "SUB-555666777", "status": "APPROVAL_PENDING", "plan_id": "PLAN-123456", "create_time": "2024-01-16T14:20:00Z", "update_time": "2024-01-16T14:20:00Z"}', 'DEFAULT-MERCHANT', datetime('now'));
INSERT OR IGNORE INTO webhook_events (id, event_version, create_time, resource_type, event_type, summary, resource, merchant_id, created_at) VALUES ('WH-1EVT-0005', '1.0', '2024-01-16T14:25:00+00:00', 'subscription', 'BILLING.SUBSCRIPTION.ACTIVATED', 'Billing subscription activated for plan PLAN-123456', '{"id": "SUB-555666777", "status": "ACTIVE", "plan_id": "PLAN-123456", "create_time": "2024-01-16T14:25:00Z", "update_time": "2024-01-16T14:25:00Z"}', 'DEFAULT-MERCHANT', datetime('now'));
INSERT OR IGNORE INTO webhook_events (id, event_version, create_time, resource_type, event_type, summary, resource, merchant_id, created_at) VALUES ('WH-1EVT-0006', '1.0', '2024-01-17T08:45:00+00:00', 'sale', 'PAYMENT.SALE.COMPLETED', 'Sale payment completed successfully', '{"id": "SALE-777888999", "status": "COMPLETED", "amount": {"currency_code": "USD", "value": "75.50"}, "create_time": "2024-01-17T08:45:00Z", "update_time": "2024-01-17T08:45:00Z"}', 'DEFAULT-MERCHANT', datetime('now'));
INSERT OR IGNORE INTO webhook_events (id, event_version, create_time, resource_type, event_type, summary, resource, merchant_id, created_at) VALUES ('WH-1EVT-0007', '1.0', '2024-01-17T16:30:00+00:00', 'capture', 'PAYMENT.CAPTURE.DENIED', 'Payment capture denied due to insufficient funds', '{"id": "CAPT-111222333", "status": "DENIED", "amount": {"currency_code": "USD", "value": "200.00"}, "create_time": "2024-01-17T16:30:00Z", "update_time": "2024-01-17T16:30:00Z"}', 'DEFAULT-MERCHANT', datetime('now'));
INSERT OR IGNORE INTO webhook_events (id, event_version, create_time, resource_type, event_type, summary, resource, merchant_id, created_at) VALUES ('WH-1EVT-0008', '2.0', '2024-01-18T12:15:00+00:00', 'order', 'CHECKOUT.ORDER.COMPLETED', 'Checkout order completed successfully', '{"id": "ORDER-999888777", "status": "COMPLETED", "amount": {"currency_code": "USD", "value": "299.99"}, "create_time": "2024-01-18T12:15:00Z", "update_time": "2024-01-18T12:15:00Z"}', 'DEFAULT-MERCHANT', datetime('now'));

-- Webhook Signatures
INSERT OR IGNORE INTO webhook_signatures (auth_algo, cert_url, transmission_id, transmission_sig, transmission_time, webhook_id, webhook_event, verification_status, verified_at, merchant_id, created_at) VALUES ('SHA256withRSA', 'https://api.paypal.com/v1/notifications/certs/CERT-360caa42-fca2a594-1d40-001ca3b7d4b6', 'TX-VALID-123456789', 'lmI95Jx3Y8HPjQHNQdyBY9SJE52MADBM79mfMEWCEvWZPVDJZEG8CSWbnMQWAK2QUW6FvVZ/VQOSBUOz5/nAhPFKjvGrCYJNlqgzU4Nw8+Iq9E6q8/OLZjG7W5K2YT+u', '2025-10-30T19:25:00Z', 'WH-0001', '{"event_version": "1.0", "resource_version": "1.0", "create_time": "2025-10-30T19:25:00Z", "resource_type": "subscription", "event_type": "BILLING.SUBSCRIPTION.CREATED", "summary": "Subscription created", "resource": {"id": "I-NETFLIX4K789", "status": "ACTIVE", "plan_id": "P-5ML4271244454362WXNWU5NQ"}}', 'SUCCESS', datetime('now'), 'DEFAULT-MERCHANT', datetime('now'));
INSERT OR IGNORE INTO webhook_signatures (auth_algo, cert_url, transmission_id, transmission_sig, transmission_time, webhook_id, webhook_event, verification_status, verified_at, merchant_id, created_at) VALUES ('SHA256withRSA', 'https://api.sandbox.paypal.com/v1/notifications/certs/CERT-sandbox-123456', 'TX-VALID-987654321', 'nOp96Kc4Z9IPkRINOePbZ0SRL63NAECN80oGOEXDFvWaQWEaKWEMDa2WboMRAX3RV7Zs2XA/VRPTCVPQz6/oB5QKuKrKrYJQLrptU5Oy9', '2025-10-30T19:20:00Z', 'WH-0002', '{"event_version": "1.0", "resource_version": "1.0", "create_time": "2025-10-30T19:20:00Z", "resource_type": "capture", "event_type": "PAYMENT.CAPTURE.COMPLETED", "summary": "Payment capture completed", "resource": {"id": "CAPT-987654321", "status": "COMPLETED", "amount": {"currency_code": "USD", "value": "100.00"}}}', 'SUCCESS', datetime('now'), 'DEFAULT-MERCHANT', datetime('now'));
INSERT OR IGNORE INTO webhook_signatures (auth_algo, cert_url, transmission_id, transmission_sig, transmission_time, webhook_id, webhook_event, verification_status, verified_at, merchant_id, created_at) VALUES ('MD5withRSA', 'https://malicious.com/cert.pem', 'TX-INVALID-123456789', 'invalid_signature_123', '2025-10-30T19:15:00Z', 'WH-0001', '{"event_version": "1.0", "resource_version": "1.0", "event_type": "BILLING.SUBSCRIPTION.CREATED"}', 'FAILURE', NULL, 'DEFAULT-MERCHANT', datetime('now'));

-- Webhook seed data complete
-- PayPal Webhook Lookups

INSERT OR IGNORE INTO webhook_lookups (id, tenant_id, url, app_id, status, create_time, update_time) VALUES ('0EH40505U7160970P', 'default', 'https://example.com/webhook', 'APP-80W284485P519543T', 'ENABLED', '2024-01-15T08:30:00Z', '2024-01-15T08:30:00Z');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('MEM1NBBZ7LVNX4XWW', '0EH40505U7160970P', 'PAYMENT.AUTHORIZATION.CREATED', 'A payment authorization was successfully created', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('DPKC8A0XHWN60WFOY', '0EH40505U7160970P', 'PAYMENT.CAPTURE.COMPLETED', 'A payment capture was completed', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('CHAX8AP9C2DSTPGMV', '0EH40505U7160970P', 'CHECKOUT.ORDER.APPROVED', 'A buyer approved a checkout order', 'ENABLED', '[{"resource_version": "2.0"}]');
INSERT OR IGNORE INTO webhook_lookups (id, tenant_id, url, app_id, status, create_time, update_time) VALUES ('9XK82394FK923847A', 'default', 'https://test-merchant.com/paypal/events', 'APP-5ML17288VY673554C', 'ENABLED', '2024-02-01T10:00:00Z', '2024-02-15T14:30:00Z');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('O4SJB5XBRNA4E7CRW', '9XK82394FK923847A', 'BILLING.SUBSCRIPTION.ACTIVATED', 'A subscription was activated', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('42G0BXCF4LMEQVLDR', '9XK82394FK923847A', 'BILLING.SUBSCRIPTION.CANCELLED', 'A subscription was cancelled', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('GFITGNYDECDLPBTQG', '9XK82394FK923847A', 'BILLING.SUBSCRIPTION.PAYMENT.FAILED', 'Payment for a subscription failed', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookups (id, tenant_id, url, app_id, status, create_time, update_time) VALUES ('H8QEPHM4WDPOHEYDP', 'default', 'https://api.example-ecommerce.com/paypal/webhooks', 'APP-7EI2XR15THCK', 'ENABLED', '2025-12-01T08:46:52.435492Z', '2025-12-06T08:46:52.435492Z');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('RUMD1T3Y3KPV8RE90', 'H8QEPHM4WDPOHEYDP', 'BILLING.SUBSCRIPTION.SUSPENDED', 'A subscription was suspended', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('VU9GYU3XW6MCQ1UR9', 'H8QEPHM4WDPOHEYDP', 'PAYMENT.CAPTURE.COMPLETED', 'A payment capture was completed', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('GILAU8BHR1NUCSY30', 'H8QEPHM4WDPOHEYDP', 'BILLING.SUBSCRIPTION.ACTIVATED', 'A subscription was activated', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('LJD9O9MEUPRXWP88B', 'H8QEPHM4WDPOHEYDP', 'BILLING.SUBSCRIPTION.UPDATED', 'A subscription was updated', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('5FGTSTGAARH00H93E', 'H8QEPHM4WDPOHEYDP', 'BILLING.SUBSCRIPTION.EXPIRED', 'A subscription expired', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('GPOBP323H01HN5OXJ', 'H8QEPHM4WDPOHEYDP', 'PAYMENT.AUTHORIZATION.CREATED', 'A payment authorization was successfully created', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('8LKZ2RG1NW8D51PKI', 'H8QEPHM4WDPOHEYDP', 'CUSTOMER.DISPUTE.UPDATED', 'A customer dispute was updated', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('M11BVNZJJMCXWL8P8', 'H8QEPHM4WDPOHEYDP', 'PAYMENT.AUTHORIZATION.VOIDED', 'A payment authorization was voided', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookups (id, tenant_id, url, app_id, status, create_time, update_time) VALUES ('6V79AP4LB7Q57RFW6', 'default', 'https://shop.digitalgoods.io/webhook/paypal', 'APP-VYB22G9V3X70', 'ENABLED', '2025-08-07T08:46:52.435582Z', '2025-08-17T08:46:52.435582Z');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('8M22D6G6H2H2MSD7B', '6V79AP4LB7Q57RFW6', 'CUSTOMER.DISPUTE.CREATED', 'A customer dispute was created', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('HJHSMZQ9HZYU18P18', '6V79AP4LB7Q57RFW6', 'BILLING.SUBSCRIPTION.PAYMENT.FAILED', 'Payment for a subscription failed', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('IRB00WXGEVJT9EL8D', '6V79AP4LB7Q57RFW6', 'PAYMENT.AUTHORIZATION.CREATED', 'A payment authorization was successfully created', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('SM3JW62P8HSTG9V83', '6V79AP4LB7Q57RFW6', 'MERCHANT.ONBOARDING.COMPLETED', 'Merchant onboarding was completed', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('H13KEBRYWMM3KJY6D', '6V79AP4LB7Q57RFW6', 'PAYMENT.AUTHORIZATION.VOIDED', 'A payment authorization was voided', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('ONKG7AYPYJVZ4SPED', '6V79AP4LB7Q57RFW6', 'CHECKOUT.ORDER.APPROVED', 'A buyer approved a checkout order', 'ENABLED', '[{"resource_version": "2.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('5C8HIQGEE5B3BWZQN', '6V79AP4LB7Q57RFW6', 'PAYMENT.CAPTURE.DENIED', 'A payment capture was denied', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('ZC0FCR6R8KX9ZZ6V9', '6V79AP4LB7Q57RFW6', 'PAYMENT.CAPTURE.REVERSED', 'PayPal reversed a payment capture', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookups (id, tenant_id, url, app_id, status, create_time, update_time) VALUES ('Z59CW0P8D7P18T9MX', 'default', 'https://marketplace.techstore.com/payments/paypal-webhook', 'APP-4WWDLUCKP7VG', 'ENABLED', '2025-10-11T08:46:52.435604Z', '2025-10-28T08:46:52.435604Z');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('VFZR6LT19G6MCLMSY', 'Z59CW0P8D7P18T9MX', 'BILLING.SUBSCRIPTION.UPDATED', 'A subscription was updated', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('4B34I15MK8HSEIGUN', 'Z59CW0P8D7P18T9MX', 'CHECKOUT.ORDER.PROCESSED', 'A checkout order was processed', 'ENABLED', '[{"resource_version": "2.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('NCOIU3KYPVWNXGM1T', 'Z59CW0P8D7P18T9MX', 'BILLING.SUBSCRIPTION.EXPIRED', 'A subscription expired', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('VR6ZGMQGXNC7102B6', 'Z59CW0P8D7P18T9MX', 'CUSTOMER.DISPUTE.UPDATED', 'A customer dispute was updated', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('CQAMBZL4O5RSFSTQI', 'Z59CW0P8D7P18T9MX', 'BILLING.SUBSCRIPTION.RE-ACTIVATED', 'A subscription was re-activated', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('TZ28DJMEMYL377AKZ', 'Z59CW0P8D7P18T9MX', 'CHECKOUT.ORDER.COMPLETED', 'A checkout order was completed', 'ENABLED', '[{"resource_version": "2.0"}]');
INSERT OR IGNORE INTO webhook_lookups (id, tenant_id, url, app_id, status, create_time, update_time) VALUES ('83TRIA16PBLU6TEYW', 'default', 'https://subscription-service.saas.io/billing/webhooks/paypal', 'APP-YFVKP7PRQHUO', 'ENABLED', '2025-10-09T08:46:52.435622Z', '2025-10-13T08:46:52.435622Z');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('RDEUSL1VXS4Q5R0TE', '83TRIA16PBLU6TEYW', 'PAYMENT.CAPTURE.REVERSED', 'PayPal reversed a payment capture', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('TT034SY9ZYQ339T4O', '83TRIA16PBLU6TEYW', 'BILLING.SUBSCRIPTION.RE-ACTIVATED', 'A subscription was re-activated', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('CWDGIFO8P5HVAOFLE', '83TRIA16PBLU6TEYW', 'BILLING.SUBSCRIPTION.SUSPENDED', 'A subscription was suspended', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('62METTPE3VHRRFR2G', '83TRIA16PBLU6TEYW', 'VAULT.CREDIT-CARD.DELETED', 'A vaulted credit card was deleted', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('S5E2X01671KG26NRK', '83TRIA16PBLU6TEYW', 'PAYMENT.CAPTURE.REFUNDED', 'A merchant refunded a payment capture', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('JSJVNI6ZC85037QQB', '83TRIA16PBLU6TEYW', 'MERCHANT.PARTNER-CONSENT.REVOKED', 'Merchant revoked consent for partner', 'ENABLED', '[{"resource_version": "1.0"}]');
INSERT OR IGNORE INTO webhook_lookups (id, tenant_id, url, app_id, status, create_time, update_time) VALUES ('77IBWH8AF1TEYUCTU', 'default', 'https://api.onlinecourses.edu/payment-notifications/paypal', 'APP-PHHILDMXI87L', 'ENABLED', '2025-09-19T08:46:52.435642Z', '2025-10-12T08:46:52.435642Z');
INSERT OR IGNORE INTO webhook_lookup_event_types (id, webhook_id, event_name, description, status, resource_versions) VALUES ('4YOL6653N6LNGKLUD', '77IBWH8AF1TEYUCTU', 'BILLING.SUBSCRIPTION.SUSPENDED', 'A subscription was suspended', 'ENABLED', '[{"resource_version": "1.0"}]');

-- Webhook lookups seed data complete
-- Partner Referrals Sample Data
-- Generated from realistic business scenarios

INSERT INTO partner_referrals (
    id, partner_id, tracking_id, email, preferred_language_code, legal_country_code,
    business_entity, individual_owners, operations, products, capabilities, legal_consents,
    partner_config, status, action_url, action_url_expiry, return_url, created_at, updated_at
) VALUES (
    'ABC123XYZ456',
    'PARTNER_MARKETPLACE_001',
    'SELLER-2024-001',
    'john.smith@techstore.com',
    'en-US',
    'US',
    '{"business_type": "CORPORATION", "business_industry": {"category": "454", "mcc_code": "5734"}, "names": [{"type": "LEGAL", "name": "TechStore Solutions Inc."}, {"type": "DOING_BUSINESS_AS", "name": "TechStore Online"}], "addresses": [{"type": "BUSINESS", "address_line_1": "123 Innovation Drive", "address_line_2": "Suite 400", "admin_area_2": "San Francisco", "admin_area_1": "CA", "postal_code": "94105", "country_code": "US"}], "phones": [{"country_code": "1", "national_number": "4155551234", "type": "WORK"}, {"country_code": "1", "national_number": "4155555678", "type": "FAX"}], "emails": [{"email": "info@techstore.com", "type": "BUSINESS"}, {"email": "support@techstore.com", "type": "CUSTOMER_SERVICE"}], "website": "https://www.techstore.com", "annual_sales_volume_range": {"minimum_amount": {"currency_code": "USD", "value": "1000000"}, "maximum_amount": {"currency_code": "USD", "value": "5000000"}}, "average_monthly_volume_range": {"minimum_amount": {"currency_code": "USD", "value": "83000"}, "maximum_amount": {"currency_code": "USD", "value": "417000"}}, "business_description": "Online retailer specializing in consumer electronics, computer hardware, and software solutions for businesses and individuals."}',
    '[{"names": [{"prefix": "Mr.", "given_name": "John", "surname": "Smith", "middle_name": "Michael", "full_name": "John Michael Smith"}], "citizenship": "US", "date_of_birth": {"event_type": "BIRTH", "event_date": "1975-06-15"}, "identity_documents": [{"type": "SOCIAL_SECURITY_NUMBER", "value": "XXX-XX-1234", "issuer_country_code": "US"}]}]',
    '[{"operation": "API_INTEGRATION", "api_integration_preference": {"rest_api_integration": {"integration_method": "PAYPAL", "integration_type": "THIRD_PARTY"}}}]',
    '[{"name": "PPCP"}, {"name": "ADVANCED_VAULTING"}, {"name": "PAYMENT_METHODS"}]',
    '[{"capability": "PAYPAL_WALLET_VAULTING_ADVANCED"}, {"capability": "APPLE_PAY"}, {"capability": "GOOGLE_PAY"}, {"capability": "CUSTOM_CARD_FIELDS"}]',
    '[{"type": "SHARE_DATA_CONSENT", "granted": true}, {"type": "PRIVACY_POLICY", "granted": true}, {"type": "TERMS_OF_SERVICE", "granted": true}]',
    '{"partner_logo_url": "https://marketplace.example.com/logo.png", "return_url": "https://marketplace.example.com/onboarding/complete", "show_add_credit_card": true}',
    'CREATED',
    'https://www.paypal.com/partner-referral/onboard?partner_referral_id=ABC123XYZ456',
    '2026-03-18 08:46:52',
    'https://marketplace.example.com/onboarding/complete',
    '2026-02-16 08:46:52',
    '2026-02-16 10:46:52'
);
INSERT INTO referral_events (
    id, referral_id, event_type, event_data, event_timestamp, actor_type, actor_id
) VALUES (
    'ABC123XYZ456_EVENT_001',
    'ABC123XYZ456',
    'CREATED',
    '{"source": "partner_api", "version": "2.0"}',
    '2026-02-16 08:46:52',
    'PARTNER',
    'PARTNER_MARKETPLACE_001'
);
INSERT INTO referral_events (
    id, referral_id, event_type, event_data, event_timestamp, actor_type, actor_id
) VALUES (
    'ABC123XYZ456_EVENT_002',
    'ABC123XYZ456',
    'VIEWED',
    '{"viewed_at": "2026-02-16T09:46:52.442309"}',
    '2026-02-16 09:46:52',
    'CUSTOMER',
    'john.smith@techstore.com'
);
INSERT INTO referral_events (
    id, referral_id, event_type, event_data, event_timestamp, actor_type, actor_id
) VALUES (
    'ABC123XYZ456_EVENT_003',
    'ABC123XYZ456',
    'COMPLETED',
    '{"completed_at": "2026-02-17T08:46:52.442309"}',
    '2026-02-16 10:46:52',
    'CUSTOMER',
    'john.smith@techstore.com'
);
INSERT INTO partner_referrals (
    id, partner_id, tracking_id, email, preferred_language_code, legal_country_code,
    business_entity, individual_owners, operations, products, capabilities, legal_consents,
    partner_config, status, action_url, action_url_expiry, return_url, created_at, updated_at
) VALUES (
    'DEF789UVW012',
    'PARTNER_PLATFORM_002',
    'BOUTIQUE-2024-002',
    'emily@fashionboutique.com',
    'en-US',
    'US',
    '{"business_type": "LIMITED_LIABILITY_COMPANY", "business_industry": {"category": "448", "mcc_code": "5651"}, "names": [{"type": "LEGAL", "name": "Fashion Forward Boutique LLC"}], "addresses": [{"type": "BUSINESS", "address_line_1": "456 Style Avenue", "admin_area_2": "Los Angeles", "admin_area_1": "CA", "postal_code": "90028", "country_code": "US"}], "phones": [{"country_code": "1", "national_number": "3235551234", "type": "WORK"}], "emails": [{"email": "contact@fashionboutique.com", "type": "BUSINESS"}], "website": "https://www.fashionboutique.com", "annual_sales_volume_range": {"minimum_amount": {"currency_code": "USD", "value": "500000"}, "maximum_amount": {"currency_code": "USD", "value": "1000000"}}, "business_description": "Trendy fashion boutique offering curated collections of women''s clothing, accessories, and jewelry from emerging designers."}',
    '[{"names": [{"given_name": "Emily", "surname": "Johnson", "full_name": "Emily Johnson"}], "citizenship": "US", "date_of_birth": {"event_type": "BIRTH", "event_date": "1985-03-22"}}]',
    '[{"operation": "PPCP"}]',
    '[{"name": "PPCP_STANDARD"}, {"name": "EXPRESS_CHECKOUT"}]',
    '[{"capability": "RECEIVE_MONEY"}, {"capability": "SEND_MONEY"}, {"capability": "ACCEPT_CARD_NOT_PRESENT"}]',
    '[{"type": "SHARE_DATA_CONSENT", "granted": true}, {"type": "PRIVACY_POLICY", "granted": true}]',
    '{}',
    'CREATED',
    'https://www.paypal.com/partner-referral/onboard?partner_referral_id=DEF789UVW012',
    '2026-03-25 08:46:52',
    'https://partner.example.com/onboarding/complete?partner_referral_id=DEF789UVW012',
    '2026-02-23 08:46:52',
    '2026-02-23 10:46:52'
);
INSERT INTO referral_events (
    id, referral_id, event_type, event_data, event_timestamp, actor_type, actor_id
) VALUES (
    'DEF789UVW012_EVENT_001',
    'DEF789UVW012',
    'CREATED',
    '{"source": "partner_api", "version": "2.0"}',
    '2026-02-23 08:46:52',
    'PARTNER',
    'PARTNER_PLATFORM_002'
);
INSERT INTO referral_events (
    id, referral_id, event_type, event_data, event_timestamp, actor_type, actor_id
) VALUES (
    'DEF789UVW012_EVENT_002',
    'DEF789UVW012',
    'VIEWED',
    '{"viewed_at": "2026-02-23T09:46:52.442440"}',
    '2026-02-23 09:46:52',
    'CUSTOMER',
    'emily@fashionboutique.com'
);
INSERT INTO referral_events (
    id, referral_id, event_type, event_data, event_timestamp, actor_type, actor_id
) VALUES (
    'DEF789UVW012_EVENT_003',
    'DEF789UVW012',
    'COMPLETED',
    '{"completed_at": "2026-02-24T08:46:52.442440"}',
    '2026-02-23 10:46:52',
    'CUSTOMER',
    'emily@fashionboutique.com'
);
INSERT INTO partner_referrals (
    id, partner_id, tracking_id, email, preferred_language_code, legal_country_code,
    business_entity, individual_owners, operations, products, capabilities, legal_consents,
    partner_config, status, action_url, action_url_expiry, return_url, created_at, updated_at
) VALUES (
    'GHI345RST678',
    'PARTNER_SAAS_003',
    'RESTAURANT-2024-003',
    'owner@mamaspizza.com',
    'en-US',
    'US',
    '{"business_type": "INDIVIDUAL", "business_industry": {"category": "722", "mcc_code": "5812"}, "names": [{"type": "LEGAL", "name": "Mama''s Pizza Kitchen"}], "addresses": [{"type": "BUSINESS", "address_line_1": "789 Main Street", "admin_area_2": "Brooklyn", "admin_area_1": "NY", "postal_code": "11201", "country_code": "US"}], "phones": [{"country_code": "1", "national_number": "7185551234", "type": "WORK"}], "emails": [{"email": "orders@mamaspizza.com", "type": "BUSINESS"}], "website": "https://www.mamaspizza.com", "annual_sales_volume_range": {"minimum_amount": {"currency_code": "USD", "value": "250000"}, "maximum_amount": {"currency_code": "USD", "value": "500000"}}, "business_description": "Family-owned pizzeria serving authentic Italian pizza and pasta dishes for dine-in, takeout, and delivery."}',
    '[{"names": [{"given_name": "Maria", "surname": "Rossi", "full_name": "Maria Rossi"}], "citizenship": "US", "date_of_birth": {"event_type": "BIRTH", "event_date": "1970-09-10"}}]',
    '[{"operation": "API_INTEGRATION", "api_integration_preference": {"rest_api_integration": {"integration_method": "PAYPAL", "integration_type": "FIRST_PARTY"}}}]',
    '[{"name": "PPCP_STANDARD"}]',
    '[{"capability": "RECEIVE_MONEY"}, {"capability": "CARD_PROCESSING_VIRTUAL_TERMINAL"}]',
    '[{"type": "SHARE_DATA_CONSENT", "granted": true}, {"type": "TERMS_OF_SERVICE", "granted": true}]',
    '{}',
    'CREATED',
    'https://www.paypal.com/partner-referral/onboard?partner_referral_id=GHI345RST678',
    '2026-04-01 08:46:52',
    'https://partner.example.com/onboarding/complete?partner_referral_id=GHI345RST678',
    '2026-03-02 08:46:52',
    '2026-03-02 10:46:52'
);
INSERT INTO referral_events (
    id, referral_id, event_type, event_data, event_timestamp, actor_type, actor_id
) VALUES (
    'GHI345RST678_EVENT_001',
    'GHI345RST678',
    'CREATED',
    '{"source": "partner_api", "version": "2.0"}',
    '2026-03-02 08:46:52',
    'PARTNER',
    'PARTNER_SAAS_003'
);
INSERT INTO referral_events (
    id, referral_id, event_type, event_data, event_timestamp, actor_type, actor_id
) VALUES (
    'GHI345RST678_EVENT_002',
    'GHI345RST678',
    'VIEWED',
    '{"viewed_at": "2026-03-02T09:46:52.442544"}',
    '2026-03-02 09:46:52',
    'CUSTOMER',
    'owner@mamaspizza.com'
);
INSERT INTO partner_referrals (
    id, partner_id, tracking_id, email, preferred_language_code, legal_country_code,
    business_entity, individual_owners, operations, products, capabilities, legal_consents,
    partner_config, status, action_url, action_url_expiry, return_url, created_at, updated_at
) VALUES (
    'JKL901MNO234',
    'PARTNER_FINTECH_004',
    'CONSULTANT-2024-004',
    'david@techconsulting.io',
    'en-GB',
    'GB',
    '{"business_type": "LIMITED_LIABILITY_COMPANY", "business_industry": {"category": "541", "mcc_code": "7392"}, "names": [{"type": "LEGAL", "name": "Tech Consulting Solutions Ltd"}], "addresses": [{"type": "BUSINESS", "address_line_1": "10 Downing Street", "address_line_2": "Floor 3", "admin_area_2": "London", "admin_area_1": "England", "postal_code": "SW1A 2AA", "country_code": "GB"}], "phones": [{"country_code": "44", "national_number": "2012345678", "type": "WORK"}], "emails": [{"email": "hello@techconsulting.io", "type": "BUSINESS"}], "website": "https://www.techconsulting.io", "annual_sales_volume_range": {"minimum_amount": {"currency_code": "GBP", "value": "750000"}, "maximum_amount": {"currency_code": "GBP", "value": "2000000"}}, "business_description": "Digital transformation consultancy helping businesses modernize their technology stack and implement cloud solutions."}',
    '[{"names": [{"prefix": "Dr.", "given_name": "David", "surname": "Williams", "full_name": "Dr. David Williams"}], "citizenship": "GB", "date_of_birth": {"event_type": "BIRTH", "event_date": "1978-12-05"}}]',
    '[{"operation": "API_INTEGRATION"}]',
    '[{"name": "PPCP_ADVANCED"}, {"name": "ADVANCED_VAULTING"}]',
    '[{"capability": "RECEIVE_MONEY"}, {"capability": "SEND_MONEY"}, {"capability": "WITHDRAW_MONEY"}]',
    '[{"type": "SHARE_DATA_CONSENT", "granted": true}, {"type": "PRIVACY_POLICY", "granted": true}, {"type": "TERMS_OF_SERVICE", "granted": true}]',
    '{}',
    'CREATED',
    'https://www.paypal.com/partner-referral/onboard?partner_referral_id=JKL901MNO234',
    '2026-04-08 08:46:52',
    'https://partner.example.com/onboarding/complete?partner_referral_id=JKL901MNO234',
    '2026-03-09 08:46:52',
    '2026-03-09 10:46:52'
);
INSERT INTO referral_events (
    id, referral_id, event_type, event_data, event_timestamp, actor_type, actor_id
) VALUES (
    'JKL901MNO234_EVENT_001',
    'JKL901MNO234',
    'CREATED',
    '{"source": "partner_api", "version": "2.0"}',
    '2026-03-09 08:46:52',
    'PARTNER',
    'PARTNER_FINTECH_004'
);
INSERT INTO referral_events (
    id, referral_id, event_type, event_data, event_timestamp, actor_type, actor_id
) VALUES (
    'JKL901MNO234_EVENT_002',
    'JKL901MNO234',
    'VIEWED',
    '{"viewed_at": "2026-03-09T09:46:52.442666"}',
    '2026-03-09 09:46:52',
    'CUSTOMER',
    'david@techconsulting.io'
);
INSERT INTO partner_referrals (
    id, partner_id, tracking_id, email, preferred_language_code, legal_country_code,
    business_entity, individual_owners, operations, products, capabilities, legal_consents,
    partner_config, status, action_url, action_url_expiry, return_url, created_at, updated_at
) VALUES (
    'PQR567STU890',
    'PARTNER_ECOMMERCE_005',
    'NONPROFIT-2024-005',
    'director@communityfoundation.org',
    'en-US',
    'US',
    '{"business_type": "NONPROFIT", "business_industry": {"category": "813", "mcc_code": "8398"}, "names": [{"type": "LEGAL", "name": "Community Foundation for Education"}], "addresses": [{"type": "BUSINESS", "address_line_1": "321 Hope Street", "admin_area_2": "Boston", "admin_area_1": "MA", "postal_code": "02108", "country_code": "US"}], "phones": [{"country_code": "1", "national_number": "6175551234", "type": "WORK"}], "emails": [{"email": "info@communityfoundation.org", "type": "BUSINESS"}], "website": "https://www.communityfoundation.org", "annual_sales_volume_range": {"minimum_amount": {"currency_code": "USD", "value": "100000"}, "maximum_amount": {"currency_code": "USD", "value": "500000"}}, "business_description": "Non-profit organization focused on providing educational resources and scholarships to underserved communities."}',
    '[{"names": [{"given_name": "Sarah", "surname": "Martinez", "full_name": "Sarah Martinez"}], "citizenship": "US", "date_of_birth": {"event_type": "BIRTH", "event_date": "1982-07-20"}}]',
    '[{"operation": "PPCP"}]',
    '[{"name": "EXPRESS_CHECKOUT"}]',
    '[{"capability": "RECEIVE_MONEY"}]',
    '[{"type": "SHARE_DATA_CONSENT", "granted": true}, {"type": "PRIVACY_POLICY", "granted": true}]',
    '{}',
    'CREATED',
    'https://www.paypal.com/partner-referral/onboard?partner_referral_id=PQR567STU890',
    '2026-04-15 08:46:52',
    'https://partner.example.com/onboarding/complete?partner_referral_id=PQR567STU890',
    '2026-03-16 08:46:52',
    '2026-03-16 10:46:52'
);
INSERT INTO referral_events (
    id, referral_id, event_type, event_data, event_timestamp, actor_type, actor_id
) VALUES (
    'PQR567STU890_EVENT_001',
    'PQR567STU890',
    'CREATED',
    '{"source": "partner_api", "version": "2.0"}',
    '2026-03-16 08:46:52',
    'PARTNER',
    'PARTNER_ECOMMERCE_005'
);
INSERT INTO referral_events (
    id, referral_id, event_type, event_data, event_timestamp, actor_type, actor_id
) VALUES (
    'PQR567STU890_EVENT_002',
    'PQR567STU890',
    'VIEWED',
    '{"viewed_at": "2026-03-16T09:46:52.442725"}',
    '2026-03-16 09:46:52',
    'CUSTOMER',
    'director@communityfoundation.org'
);


-- ============================================
-- End of Seed Data
-- ============================================
