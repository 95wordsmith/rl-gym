-- Database Seed Data for: nafees-workday-internal-26-2
-- Database ID: db_1772163273743_6w9st8dgs
-- MCP Server: workday-internal
-- Created: 2026-02-27 03:34:40.642610+00:00
-- Description: No description provided
-- NOTE: This is the stored seed SQL (deterministic starting state).

-- ============================================
-- SEED DATA (SQL Statements)
-- ============================================


-- Workday Sample Data - 100% Schema Compliant
-- Two Organizations: TechCorp (b00bc992ef25f1a9a8d63291e20efc8d) and Acme Corp (f110c2ad94b69b230064a186c23327d2)
-- ===========================================

-- Organizations (organizations)
INSERT INTO organizations (organization_id, organization_name, organization_type, parent_organization_id, organization_code, organization_status, organization_manager_id, effective_start_date, effective_end_date, deleted_at, created_at, updated_at) VALUES
('b00bc992ef25f1a9a8d63291e20efc8d', 'TechCorp', 'Company', NULL, 'TECH', 'Active', NULL, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f110c2ad94b69b230064a186c23327d2', 'Acme Corp', 'Company', NULL, 'ACME', 'Active', NULL, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('72ca36d6192d02defdd7eb7c510b2ec7', 'Engineering', 'Department', 'b00bc992ef25f1a9a8d63291e20efc8d', 'TECH-ENG', 'Active', NULL, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('7fdf03ea0380e34565d7b179ef00995d', 'Marketing', 'Department', 'b00bc992ef25f1a9a8d63291e20efc8d', 'TECH-MKT', 'Active', NULL, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0acbea14be08b33a92fed63bd57752e1', 'Product Development', 'Department', 'f110c2ad94b69b230064a186c23327d2', 'ACME-PROD', 'Active', NULL, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e0a5bce39e8a40306b4ffca8cb2a8396', 'Finance', 'Department', 'f110c2ad94b69b230064a186c23327d2', 'ACME-FIN', 'Active', NULL, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Job Profiles (job_profiles)
INSERT INTO job_profiles (job_profile_id, job_family, job_level, job_title, job_description, minimum_requirements, preferred_qualifications, career_stream, created_at, updated_at) VALUES
('2ec5b53f814e88e614ed5631cf90799a', 'Engineering', 'Senior', 'Senior Software Engineer', 'Designs, develops, modifies, and maintains software applications', '5+ years of software development experience', 'Experience with cloud platforms', 'Technical', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('6d84fd5ede0dc3ba5c588319961fd283', 'Engineering', 'Mid', 'Software Engineer', 'Develops and maintains software applications', '2+ years of software development experience', 'Experience with CI/CD pipelines', 'Technical', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0192854b3d77d9a01f521ce8331f5e8b', 'Marketing', 'Senior', 'Marketing Manager', 'Plans, develops, and executes marketing strategies', '5+ years of marketing experience', 'Experience with digital marketing', 'Management', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5e0a0b5b060ef79e0506cef95921893b', 'Product', 'Senior', 'Product Manager', 'Defines product vision, strategy, and roadmap', '4+ years of product management experience', 'Agile certification', 'Management', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0dc7c97b926e4d897ae8c010576c1f60', 'Finance', 'Mid', 'Financial Analyst', 'Analyzes financial data and prepares reports', '3+ years of finance experience', 'CFA certification', 'Professional', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Pay Groups (pay_groups)
INSERT INTO pay_groups (pay_group_id, pay_group_name, pay_frequency, organization_id, description, created_at, updated_at) VALUES
('0b325e6aa622b14bd47ebb5fdc2fac9b', 'TechCorp Biweekly', 'Biweekly', 'b00bc992ef25f1a9a8d63291e20efc8d', 'Standard biweekly pay schedule for TechCorp employees', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5bb66471fea83a39720468f7f0cce5a5', 'TechCorp Monthly', 'Monthly', 'b00bc992ef25f1a9a8d63291e20efc8d', 'Monthly pay schedule for TechCorp executives', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d71f18e16c8238095068f52dc4a6e081', 'Acme Corp Biweekly', 'Biweekly', 'f110c2ad94b69b230064a186c23327d2', 'Standard biweekly pay schedule for Acme Corp employees', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Minimum Wage Country Regions (minimum_wage_country_regions)
INSERT INTO minimum_wage_country_regions (id, descriptor, country_code, created_at, updated_at) VALUES
('country_region_us', 'United States', 'US', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('country_region_ca', 'Canada', 'CA', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('country_region_ca_state', 'California', 'US', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('country_region_ny_state', 'New York', 'US', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('country_region_sf_city', 'San Francisco', 'US', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('country_region_sea_city', 'Seattle', 'US', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Minimum Wage Tax Authorities (minimum_wage_tax_authorities)
INSERT INTO minimum_wage_tax_authorities (id, descriptor, tax_authority_type, payroll_authority_tax_code, country_region_id, created_at, updated_at) VALUES
('federal_us', 'Federal Tax Authority', 'Federal', 'FED', 'country_region_us', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('federal_ca', 'Canada Federal Tax Authority', 'Federal', 'CAN', 'country_region_ca', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('state_ca', 'California State Tax Authority', 'State', 'CA', 'country_region_ca_state', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('state_ny', 'New York State Tax Authority', 'State', 'NY', 'country_region_ny_state', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('local_sf', 'San Francisco City Tax Authority', 'Local', 'SF', 'country_region_sf_city', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('local_sea', 'Seattle City Tax Authority', 'Local', 'SEA', 'country_region_sea_city', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Minimum Wage Instances (minimum_wage_instances)
INSERT INTO minimum_wage_instances (id, tax_authority_id, effective_date, rate, jira_id, created_at, updated_at) VALUES
('wage_instance_federal_us', 'federal_us', datetime('2025-01-01 00:00:00'), 7.25, 'WAGE-2025-001', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('wage_instance_federal_ca', 'federal_ca', datetime('2025-01-01 00:00:00'), 17.30, 'WAGE-2025-006', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('wage_instance_state_ca', 'state_ca', datetime('2025-01-01 00:00:00'), 16.00, 'WAGE-2025-002', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('wage_instance_state_ny', 'state_ny', datetime('2025-01-01 00:00:00'), 15.00, 'WAGE-2025-003', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('wage_instance_local_sf', 'local_sf', datetime('2025-01-01 00:00:00'), 18.07, 'WAGE-2025-004', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('wage_instance_local_sea', 'local_sea', datetime('2025-01-01 00:00:00'), 19.97, 'WAGE-2025-005', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Minimum Wage Countries (minimum_wage_countries)
INSERT INTO minimum_wage_countries (id, descriptor, country_code, created_at, updated_at) VALUES
('country_us', 'United States', 'US', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('country_ca', 'Canada', 'CA', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Positions (positions)
INSERT INTO positions (position_id, position_title, job_profile_id, position_status, organization_id, fte, scheduled_hours_per_week, pay_group_id, created_at, updated_at) VALUES
('13c6e10ea3b15c146c757f1901ed807a', 'Senior Software Engineer, TechCorp', '2ec5b53f814e88e614ed5631cf90799a', 'Active', '72ca36d6192d02defdd7eb7c510b2ec7', 1.0, 40.0, '0b325e6aa622b14bd47ebb5fdc2fac9b', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('cb2f80bf1be2008af759e47c893f45f5', 'Software Engineer, TechCorp', '6d84fd5ede0dc3ba5c588319961fd283', 'Active', '72ca36d6192d02defdd7eb7c510b2ec7', 1.0, 40.0, '0b325e6aa622b14bd47ebb5fdc2fac9b', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('09b210049c3ea6a419089ac6f8aeee44', 'Marketing Manager, TechCorp', '0192854b3d77d9a01f521ce8331f5e8b', 'Active', '7fdf03ea0380e34565d7b179ef00995d', 1.0, 40.0, '0b325e6aa622b14bd47ebb5fdc2fac9b', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9e4b67e127e5e5153d962767d7e99378', 'Product Manager, Acme Corp', '5e0a0b5b060ef79e0506cef95921893b', 'Active', '0acbea14be08b33a92fed63bd57752e1', 1.0, 40.0, 'd71f18e16c8238095068f52dc4a6e081', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b28467398f9822c83b73574561c36fee', 'Financial Analyst, Acme Corp', '0dc7c97b926e4d897ae8c010576c1f60', 'Active', 'e0a5bce39e8a40306b4ffca8cb2a8396', 0.8, 32.0, 'd71f18e16c8238095068f52dc4a6e081', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('fa9fd18db3bd8e2d24680e020f7af964', 'Software Engineer, Acme Corp', '6d84fd5ede0dc3ba5c588319961fd283', 'Vacant', '0acbea14be08b33a92fed63bd57752e1', 1.0, 40.0, 'd71f18e16c8238095068f52dc4a6e081', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Workers (workers)
INSERT INTO workers (worker_id, person_id, worker_status, worker_type, hire_date, termination_date, deleted_at, active, created_at, updated_at) VALUES
('9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'd1c8d7c75293f04d4960ea512e7f1235', 'Active', 'Employee', datetime('2023-02-15 00:00:00'), NULL, NULL, 1, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
('9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', 'b7e0abd0593e9df870dd392f777eb16a', 'Active', 'Employee', datetime('2023-03-01 00:00:00'), NULL, NULL, 1, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
('9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', 'c96eeab0cdf2f03b27447035ba1134ee', 'Active', 'Employee', datetime('2023-03-15 00:00:00'), NULL, NULL, 1, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
('9f2c1a4e7b8d44e2a1c0b7e6d5f4a004', '62af75366fbf13cd9ea999e5ade40306', 'Active', 'Employee', datetime('2023-04-01 00:00:00'), NULL, NULL, 1, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
('9f2c1a4e7b8d44e2a1c0b7e6d5f4a005', 'a74daf798c7e28adf60c637a5c8f2f0b', 'On_Leave', 'Employee', datetime('2023-02-01 00:00:00'), NULL, NULL, 1, datetime('2023-02-01 00:00:00'), datetime('2023-05-15 00:00:00')),
('9f2c1a4e7b8d44e2a1c0b7e6d5f4a006', '0c63c9915bed112e8d09bdc57d8cba1c', 'Terminated', 'Contractor', datetime('2023-01-15 00:00:00'), datetime('2023-06-30 00:00:00'), NULL, 0, datetime('2023-01-15 00:00:00'), datetime('2023-06-30 00:00:00')),
('892100a3e3d72004c13969a74929b46d', NULL, 'Active', 'Employee', datetime('2023-04-01 00:00:00'), NULL, NULL, 1, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
('f820089da69e7b340950a0b19dfdae71', NULL, 'Active', 'Employee', datetime('2023-03-15 00:00:00'), NULL, NULL, 1, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
('54e9a7bd77269efeb66fbedbb60274fe', NULL, 'Active', 'Employee', datetime('2023-02-01 00:00:00'), NULL, NULL, 1, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
('e2728b1e35a3f520714fb45ea4de8dea', NULL, 'Active', 'Employee', datetime('2023-03-01 00:00:00'), NULL, NULL, 1, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
('d8c8d3538ced724f39f7b741baadb8de', NULL, 'Active', 'Employee', datetime('2023-06-01 00:00:00'), NULL, NULL, 1, datetime('2023-06-01 00:00:00'), datetime('2023-06-01 00:00:00')),
('a73daa424458ce9edd13fc3e589e111b', NULL, 'Active', 'Employee', datetime('2023-02-01 00:00:00'), NULL, NULL, 1, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00'));

-- Worker Personal Info (worker_personal_info)
INSERT INTO worker_personal_info (personal_info_id, worker_id, first_name, middle_name, last_name, preferred_name, date_of_birth, email_address, phone_number, address_line1, address_line2, city, state, postal_code, country, emergency_contact_name, emergency_contact_phone, created_at, updated_at) VALUES
(1, '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'John', NULL, 'Smith', 'Johnny', datetime('1985-03-15 00:00:00'), 'john.smith@techcorp.com', '+15551234567', '123 Main St', 'Apt 4B', 'San Francisco', 'CA', '94105', 'USA', 'Jane Smith', '+15551239999', datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(2, '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', 'Sarah', 'Jane', 'Johnson', 'Sarah', datetime('1990-07-22 00:00:00'), 'sarah.johnson@techcorp.com', '+15552345678', '456 Market St', NULL, 'San Francisco', 'CA', '94103', 'USA', 'Michael Johnson', '+15552349999', datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(3, '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', 'Robert', 'Lee', 'Williams', 'Rob', datetime('1988-11-08 00:00:00'), 'robert.williams@techcorp.com', '+15553456789', '789 Oak St', NULL, 'San Jose', 'CA', '95112', 'USA', 'Emily Williams', '+15553459999', datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(4, '9f2c1a4e7b8d44e2a1c0b7e6d5f4a004', 'Lisa', NULL, 'Chen', 'Lisa', datetime('1992-01-30 00:00:00'), 'lisa.chen@acme.com', '+15554567890', '101 Pine St', 'Suite 200', 'New York', 'NY', '10001', 'USA', 'David Chen', '+15554569999', datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(5, '9f2c1a4e7b8d44e2a1c0b7e6d5f4a005', 'Michael', 'David', 'Brown', 'Mike', datetime('1987-09-12 00:00:00'), 'michael.brown@acme.com', '+15555678901', '202 Maple Ave', NULL, 'Chicago', 'IL', '60601', 'USA', 'Jennifer Brown', '+15555679999', datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
(6, '9f2c1a4e7b8d44e2a1c0b7e6d5f4a006', 'Jennifer', 'Marie', 'Davis', 'Jen', datetime('1989-05-18 00:00:00'), 'jennifer.davis@contractor.com', '+15556789012', '303 Cedar Blvd', 'Unit 5C', 'Boston', 'MA', '02108', 'USA', 'Thomas Davis', '+15556789999', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00'));

-- Worker Work Contact Info (worker_work_contact_info)
INSERT INTO worker_work_contact_info (work_contact_info_id, worker_id, work_email, work_phone, work_address_text, work_location_id, created_at, updated_at) VALUES
(1, '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'john.smith@techcorp.com', '+15551230001', '123 Main Street, San Francisco, CA, 94105', '8fdbdb93cddff2879aa8c24d9ee50983', datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(2, '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', 'sarah.johnson@techcorp.com', '+15552340002', '456 Market Street, San Francisco, CA, 94103', '8fdbdb93cddff2879aa8c24d9ee50983', datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(3, '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', 'robert.williams@techcorp.com', '+15553450003', '789 Innovation Drive, Palo Alto, CA, 94301', '1a2d70f5e0fb5abdd43d35c7559f9a2d', datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(4, '9f2c1a4e7b8d44e2a1c0b7e6d5f4a004', 'lisa.chen@acme.com', '+15554560004', '456 Broadway, New York, NY, 10013', '013e9f65787c92f0059ffc3d80f65520', datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(5, '9f2c1a4e7b8d44e2a1c0b7e6d5f4a005', 'michael.brown@acme.com', '+15555670005', '202 Maple Ave, Chicago, IL, 60601', '013e9f65787c92f0059ffc3d80f65520', datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00'));

-- Worker Position Assignments (worker_position_assignments)
INSERT INTO worker_position_assignments (assignment_id, worker_id, position_id, organization_id, assignment_type, assignment_status, start_date, end_date, percent_of_position, salary_amount, currency_code, created_at, updated_at) VALUES
(1, '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', '13c6e10ea3b15c146c757f1901ed807a', '72ca36d6192d02defdd7eb7c510b2ec7', 'Primary', 'Active', datetime('2023-02-15 00:00:00'), NULL, 100.0, 150000.0, 'USD', datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(2, '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', 'cb2f80bf1be2008af759e47c893f45f5', '72ca36d6192d02defdd7eb7c510b2ec7', 'Primary', 'Active', datetime('2023-03-01 00:00:00'), NULL, 100.0, 110000.0, 'USD', datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(3, '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', '09b210049c3ea6a419089ac6f8aeee44', '7fdf03ea0380e34565d7b179ef00995d', 'Primary', 'Active', datetime('2023-03-15 00:00:00'), NULL, 100.0, 125000.0, 'USD', datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(4, '9f2c1a4e7b8d44e2a1c0b7e6d5f4a004', '9e4b67e127e5e5153d962767d7e99378', '0acbea14be08b33a92fed63bd57752e1', 'Primary', 'Active', datetime('2023-04-01 00:00:00'), NULL, 100.0, 130000.0, 'USD', datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(5, '9f2c1a4e7b8d44e2a1c0b7e6d5f4a005', 'b28467398f9822c83b73574561c36fee', 'e0a5bce39e8a40306b4ffca8cb2a8396', 'Primary', 'Active', datetime('2023-02-01 00:00:00'), NULL, 80.0, 85000.0, 'USD', datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
(6, '9f2c1a4e7b8d44e2a1c0b7e6d5f4a006', 'cb2f80bf1be2008af759e47c893f45f5', '72ca36d6192d02defdd7eb7c510b2ec7', 'Temporary', 'Inactive', datetime('2023-01-15 00:00:00'), datetime('2023-06-30 00:00:00'), 100.0, 120000.0, 'USD', datetime('2023-01-15 00:00:00'), datetime('2023-06-30 00:00:00')),
(7, 'e2728b1e35a3f520714fb45ea4de8dea', '13c6e10ea3b15c146c757f1901ed807a', '72ca36d6192d02defdd7eb7c510b2ec7', 'Primary', 'Active', datetime('2023-03-01 00:00:00'), NULL, 100.0, 120000.0, 'USD', datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(8, 'f820089da69e7b340950a0b19dfdae71', 'cb2f80bf1be2008af759e47c893f45f5', '72ca36d6192d02defdd7eb7c510b2ec7', 'Primary', 'Active', datetime('2023-03-15 00:00:00'), NULL, 100.0, 110000.0, 'USD', datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00'));

-- Worker Organizations (worker_organizations)
INSERT INTO worker_organizations (id, worker_id, org_id, role, active, deleted_at, created_at, updated_at) VALUES
('1f32b54e2f283c71d516ffebddc0021e', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'b00bc992ef25f1a9a8d63291e20efc8d', 'employee', 1, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
('742ecfa05bd284c43acd38c49065d08d', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', 'b00bc992ef25f1a9a8d63291e20efc8d', 'employee', 1, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
('cd8403c59b55c184df8327d78ada6352', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', 'b00bc992ef25f1a9a8d63291e20efc8d', 'employee', 1, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
('ed6f714a68137ed74977b884f3818d0d', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a004', 'f110c2ad94b69b230064a186c23327d2', 'employee', 1, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
('acb82c03aca8bd69faed0436b4534d93', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a005', 'f110c2ad94b69b230064a186c23327d2', 'employee', 1, NULL, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
('d5d0e3a3fd42e3435762cee4ad2d9e6c', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a006', 'b00bc992ef25f1a9a8d63291e20efc8d', 'contractor', 0, datetime('2023-06-30 00:00:00'), datetime('2023-01-15 00:00:00'), datetime('2023-06-30 00:00:00'));

-- Users (users)
INSERT INTO users (user_id, email, full_name, static_token, role, status, worker_id, organization_id, is_global_admin, created_at, updated_at) VALUES
(1, 'john.smith@techcorp.com', 'John Smith', 'token_john_2023', 'admin', 'active', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'b00bc992ef25f1a9a8d63291e20efc8d', 0, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(2, 'sarah.johnson@techcorp.com', 'Sarah Johnson', 'token_sarah_2023', 'hr_manager', 'active', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', 'b00bc992ef25f1a9a8d63291e20efc8d', 0, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(3, 'robert.williams@techcorp.com', 'Robert Williams', 'token_robert_2023', 'manager', 'active', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', 'b00bc992ef25f1a9a8d63291e20efc8d', 0, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(4, 'lisa.chen@acme.com', 'Lisa Chen', 'token_lisa_2023', 'admin', 'active', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a004', 'f110c2ad94b69b230064a186c23327d2', 0, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(5, 'michael.brown@acme.com', 'Michael Brown', 'token_michael_2023', 'employee', 'active', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a005', 'f110c2ad94b69b230064a186c23327d2', 0, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
(6, 'jennifer.davis@contractor.com', 'Jennifer Davis', 'token_jennifer_2023', 'contractor', 'inactive', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a006', 'b00bc992ef25f1a9a8d63291e20efc8d', 0, datetime('2023-01-15 00:00:00'), datetime('2023-06-30 00:00:00')),
(7, 'admin@workday.com', 'System Administrator', 'token_admin_2023', 'admin', 'active', NULL, NULL, 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Security Policies (security_policies)
INSERT INTO security_policies (policy_id, policy_name, policy_type, policy_description, resource_type, created_at, updated_at) VALUES
(1, 'Process: Supplier Invoice Work Queue', 'Process', 'Approve and process supplier invoices in work queue', 'supplier_invoices', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(2, 'Self-Service: Document Scanning', 'Self-Service', 'Upload and scan documents for invoices via OCR', 'supplier_invoices', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(3, 'Process: Supplier Invoice - Request', 'Process', 'Create, edit and submit supplier invoice requests', 'supplier_invoices', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(4, 'View: Supplier Invoice Request', 'View', 'View supplier invoice request data', 'supplier_invoices', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(5, 'Self-Service: Supplier Invoice Request', 'Self-Service', 'Submit own supplier invoice requests', 'supplier_invoices', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(6, 'Process: Worker Data Management', 'Process', 'Manage worker personal and employment data', 'workers', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(7, 'Self-Service: View My Info', 'Self-Service', 'View own worker information', 'workers', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(8, 'Process: Time Entry Review', 'Process', 'Review and approve time entries', 'time_entries', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(9, 'Self-Service: Enter Time', 'Self-Service', 'Submit time entries', 'time_entries', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(10, 'Process: Recruiting Management', 'Process', 'Manage candidates and interviews', 'candidates', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(11, 'Process: Payroll Processing', 'Process', 'Process payroll for employees', 'payroll', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(12, 'Process: Expense Report Approval', 'Process', 'Review and approve expense reports', 'expenses', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(13, 'Self-Service: Submit Expense', 'Self-Service', 'Submit expense reports and receipts', 'expenses', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(14, 'Integration: System Admin', 'Integration', 'System-level administrative access', 'system', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(15, 'Process: Supplier Invoicing', 'Process', 'Process and manage supplier invoicing', 'supplier_invoices', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(16, 'Document Management: Documents Securable', 'Document_Management', 'Manage and secure business documents', 'documents', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(17, 'Self-Service: Leave of Absence Entitlements', 'Self-Service', 'View own leave of absence entitlements and balances', 'absence', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(18, 'Self-Service: Time Off Balances', 'Self-Service', 'View own time off balances', 'absence', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(19, 'Worker Data: Leave of Absence', 'Worker_Data', 'View and manage worker leave of absence data', 'absence', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(20, 'Worker Data: Time Off (Time Off Balances Manager View)', 'Worker_Data', 'View time off balances for managed workers', 'absence', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(21, 'Worker Data: Time Off (Time Off Balances)', 'Worker_Data', 'View and manage time off balances', 'absence', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(22, 'Self-Service: Leave of Absence', 'Self-Service', 'View and request leave of absence', 'absence', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(23, 'Self-Service: Time Off', 'Self-Service', 'View and request time off', 'absence', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(24, 'Worker Data: Time Off (Time Off Manager View)', 'Worker_Data', 'Manager view of worker time off data', 'absence', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(25, 'Worker Data: Time Off (Time Off)', 'Worker_Data', 'View and manage time off data', 'absence', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(26, 'FLW Service', 'Service', 'Full Lifecycle Workforce service access', 'workers', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(27, 'Self-Service: Current Staffing Information', 'Self-Service', 'View current staffing and organizational information', 'workers', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(28, 'Worker Data: Public Worker Reports', 'Worker_Data', 'Access public worker reports and directory', 'workers', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(29, 'Core Navigation', 'Navigation', 'Core navigation and access to business processes', 'navigation', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(30, 'Public Business Processes', 'Business_Process', 'Access to view and interact with public business processes', 'business_processes', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(31, 'Set Up: Merit and Bonus', 'Set_Up', 'Configure and manage merit increases and bonus compensation', 'compensation', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(32, 'Self-Service: Expense Report', 'Self-Service', 'Create and manage own expense reports and entries', 'expenses', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(33, 'Submit Expense Report (REST API)', 'API', 'Submit expense reports via REST API', 'expenses', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(34, 'Worker Position: View', 'Worker_Data', 'View worker position information and job details', 'payroll', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(35, 'Set Up: Payroll - Pay Group Specific', 'Set_Up', 'Configure and manage pay group specific settings', 'payroll', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(36, 'Set Up: Payroll (Minimum Wages View) - CAN', 'Set_Up', 'View minimum wage settings for Canada', 'payroll', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(37, 'Set Up: Payroll (Minimum Wages View) - USA', 'Set_Up', 'View minimum wage settings for United States', 'payroll', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(38, 'Set Up: Payroll Authority Minimum Wages View (Compensation functional area)', 'Set_Up', 'View payroll authority minimum wage data in compensation area', 'payroll', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(39, 'svc-paycomply-tool Service', 'Service', 'Service access for payroll compliance tools', 'payroll', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(40, 'Self-Service: Role Requested Feedback', 'Self-Service', 'Request and provide role-based feedback', 'feedback', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(41, 'Self-Service: Self Requested Feedback', 'Self-Service', 'Request feedback for self-assessment', 'feedback', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(42, 'REST API Public', 'API', 'Public REST API access for general data retrieval', 'public_api', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(43, 'Change Home Contact Information (REST Service)', 'API', 'Update home contact information via REST API', 'person_data', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(44, 'Person Data: Home Contact Information', 'Person_Data', 'View and manage worker home contact information', 'person_data', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(45, 'Self-Service: Home Contact Information', 'Self-Service', 'View and update own home contact information', 'person_data', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(46, 'Prism: Tables Manage domain in the Prism Analytics functional area', 'Prism', 'Manage Prism Analytics tables and buckets', 'prism_analytics', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(47, 'Prism: Tables Owner Manage domain in the Prism Analytics functional area', 'Prism', 'Manage owned Prism Analytics tables', 'prism_analytics', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(48, 'Prism: Delete Table Data domain in the Prism Analytics functional area', 'Prism', 'Delete data from Prism Analytics tables', 'prism_analytics', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(49, 'Prism: Insert Table Data domain in the Prism Analytics functional area', 'Prism', 'Insert data into Prism Analytics tables', 'prism_analytics', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(50, 'Prism: Truncate Table Data domain in the Prism Analytics functional area', 'Prism', 'Truncate Prism Analytics table data', 'prism_analytics', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(51, 'Prism: Update Table Data domain in the Prism Analytics functional area', 'Prism', 'Update data in Prism Analytics tables', 'prism_analytics', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(52, 'Process: Purchase Order - View', 'Process', 'View purchase orders and related data', 'procurement', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(53, 'Process: Supplier Invoice (OLD)', 'Process', 'Legacy supplier invoice processing', 'procurement', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(54, 'Process: Supplier Invoice - View', 'Process', 'View supplier invoice data', 'procurement', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(55, 'Self-Service: Purchase Order', 'Self-Service', 'Create and manage own purchase orders', 'procurement', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(56, 'Self-Service: Supplier Contact Tasks', 'Self-Service', 'Manage supplier contact related tasks', 'procurement', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(57, 'View: Organization Purchase Order', 'View', 'View organization-level purchase orders', 'procurement', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(58, 'Checkout (REST)', 'API', 'Checkout operations via REST API', 'procurement', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(59, 'Process: Requisition - Reporting', 'Process', 'Generate and view requisition reports', 'procurement', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(60, 'Process: Requisition - View', 'Process', 'View requisition data', 'procurement', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(61, 'Self-Service: Requisition', 'Self-Service', 'Create and manage own requisitions', 'procurement', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(62, 'View: Organization Requisition', 'View', 'View organization-level requisitions', 'procurement', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(63, 'Process: Requisition - Create/Edit', 'Process', 'Create and edit requisitions', 'procurement', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(64, 'Manage: Ad Hoc Project Costing', 'Manage', 'Manage ad hoc project costing and time transactions', 'projects', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(65, 'Process: Project Billing - Ad Hoc Project Transactions', 'Process', 'Process ad hoc project billing transactions', 'projects', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(66, 'Manage: Project Plan', 'Manage', 'Manage project plans, phases, and tasks', 'projects', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(67, 'Post ~Project~ (REST Service)', 'API', 'Create projects via REST API service', 'projects', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(68, 'Interview Feedback Public API', 'API', 'Access interview and feedback data via public REST API', 'recruiting', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(69, 'Change Job (Mass Action)', 'Process', 'Mass action to change jobs for multiple workers', 'staffing', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(70, 'Change Job (REST Service)', 'API', 'Change job via REST API service', 'staffing', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(71, 'Staffing Actions', 'Staffing', 'General staffing actions and job change operations', 'staffing', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(72, 'Staffing Actions: Academic Pay', 'Staffing', 'Manage academic pay related staffing actions', 'staffing', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(73, 'Staffing Actions: Additional Job Classifications', 'Staffing', 'Manage additional job classifications', 'staffing', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(74, 'Staffing Actions: Administrator', 'Staffing', 'Administrative options for job changes', 'staffing', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(75, 'Staffing Actions: Attachments', 'Staffing', 'Manage attachments for staffing actions', 'staffing', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(76, 'Staffing Actions: Business Title', 'Staffing', 'Manage business titles for positions', 'staffing', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(77, 'Staffing Actions: Change Job Date and Reason', 'Staffing', 'Manage job change dates and reasons', 'staffing', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(78, 'Staffing Actions: Compensation for All Job Profiles', 'Staffing', 'Manage compensation across all job profiles', 'staffing', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(79, 'Staffing Actions: Contract Details', 'Staffing', 'Manage contract details for staffing', 'staffing', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(80, 'Staffing Actions: Hire Student', 'Staffing', 'Hire student workers and interns', 'staffing', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(81, 'Staffing Actions: Job Profile', 'Staffing', 'Manage job profiles in staffing actions', 'staffing', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(82, 'Staffing Actions: View ~Worker~ Start Date Correction', 'Staffing', 'View and correct worker start dates', 'staffing', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(83, 'Change Organization Assignment (REST)', 'API', 'Change organization assignment via REST API', 'staffing', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(84, 'Add a ~Mentor~', 'Self-Service', 'Add a mentor for self', 'talent_management', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(85, 'Add a ~Mentor~ for ~Worker~', 'Process', 'Add a mentor for another worker', 'talent_management', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(86, 'Self-Service: Mentoring', 'Self-Service', 'View and manage own mentoring relationships', 'talent_management', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(87, 'Worker Data: Mentoring', 'Worker_Data', 'View and manage worker mentoring data', 'talent_management', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(88, 'Close ~Mentorship~ with', 'Process', 'Close mentorship relationships', 'talent_management', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(89, 'Process: Time Clock Event REST API''s', 'Process', 'Access time clock events and attestation prompts via REST API', 'time_tracking', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- User Security Policies (user_security_policies)
INSERT INTO user_security_policies (user_policy_id, user_id, policy_id, granted_at, granted_by, expires_at, created_at, updated_at) VALUES
-- John Smith (Admin) - All policies
(1, 1, 1, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(2, 1, 2, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(3, 1, 3, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(4, 1, 4, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(5, 1, 5, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(6, 1, 6, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(7, 1, 7, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(8, 1, 8, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(9, 1, 9, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(10, 1, 10, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(11, 1, 11, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(12, 1, 12, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(13, 1, 13, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(14, 1, 14, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(15, 1, 15, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(16, 1, 16, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(17, 1, 17, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(18, 1, 18, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(19, 1, 19, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(20, 1, 20, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(21, 1, 21, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(22, 1, 22, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(23, 1, 23, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(24, 1, 24, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(25, 1, 25, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(26, 1, 26, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(27, 1, 27, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(28, 1, 28, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(29, 1, 29, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(30, 1, 30, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(31, 1, 31, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(32, 1, 32, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(33, 1, 33, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(34, 1, 34, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(35, 1, 35, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(36, 1, 36, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(37, 1, 37, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(38, 1, 38, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(39, 1, 39, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
-- Sarah Johnson (HR Manager) - Worker management and recruiting
(40, 2, 6, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(41, 2, 10, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(42, 2, 4, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(43, 2, 17, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(44, 2, 18, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(45, 2, 19, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(46, 2, 20, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(47, 2, 21, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(48, 2, 24, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(49, 2, 25, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(50, 2, 26, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(51, 2, 27, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(52, 2, 28, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(53, 2, 29, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(54, 2, 30, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(55, 2, 31, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(56, 2, 34, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(57, 2, 35, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(58, 2, 36, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(59, 2, 37, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(60, 2, 38, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(61, 2, 39, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
-- Robert Williams (Manager) - Time entry review and self-service
(62, 3, 8, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(63, 3, 9, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(64, 3, 7, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(65, 3, 17, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(66, 3, 18, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(67, 3, 22, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(68, 3, 23, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(69, 3, 24, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(70, 3, 25, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(71, 3, 26, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(72, 3, 27, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(73, 3, 28, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(74, 3, 29, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(75, 3, 30, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
-- Lisa Chen (Acme Admin) - Limited access for Acme Corp
(76, 4, 1, datetime('2023-04-01 00:00:00'), 7, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(77, 4, 2, datetime('2023-04-01 00:00:00'), 7, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(78, 4, 3, datetime('2023-04-01 00:00:00'), 7, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(79, 4, 11, datetime('2023-04-01 00:00:00'), 7, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(80, 4, 12, datetime('2023-04-01 00:00:00'), 7, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(81, 4, 15, datetime('2023-04-01 00:00:00'), 7, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(82, 4, 16, datetime('2023-04-01 00:00:00'), 7, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(83, 4, 19, datetime('2023-04-01 00:00:00'), 7, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(84, 4, 20, datetime('2023-04-01 00:00:00'), 7, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(85, 4, 21, datetime('2023-04-01 00:00:00'), 7, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(86, 4, 26, datetime('2023-04-01 00:00:00'), 7, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(87, 4, 27, datetime('2023-04-01 00:00:00'), 7, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(88, 4, 28, datetime('2023-04-01 00:00:00'), 7, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(89, 4, 29, datetime('2023-04-01 00:00:00'), 7, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(90, 4, 30, datetime('2023-04-01 00:00:00'), 7, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
-- Michael Brown (Employee) - Self-service only
(91, 5, 7, datetime('2023-02-01 00:00:00'), 7, NULL, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
(92, 5, 9, datetime('2023-02-01 00:00:00'), 7, NULL, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
(93, 5, 13, datetime('2023-02-01 00:00:00'), 7, NULL, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
(94, 5, 17, datetime('2023-02-01 00:00:00'), 7, NULL, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
(95, 5, 18, datetime('2023-02-01 00:00:00'), 7, NULL, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
(96, 5, 22, datetime('2023-02-01 00:00:00'), 7, NULL, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
(97, 5, 23, datetime('2023-02-01 00:00:00'), 7, NULL, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
(98, 5, 32, datetime('2023-02-01 00:00:00'), 7, NULL, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
(99, 5, 33, datetime('2023-02-01 00:00:00'), 7, NULL, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
-- Jennifer Davis (Contractor - expired)
(100, 6, 2, datetime('2023-01-15 00:00:00'), 7, datetime('2023-06-30 00:00:00'), datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
(101, 6, 9, datetime('2023-01-15 00:00:00'), 7, datetime('2023-06-30 00:00:00'), datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
(102, 6, 5, datetime('2023-01-15 00:00:00'), 7, datetime('2023-06-30 00:00:00'), datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
-- System Administrator - All policies
(103, 7, 1, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(104, 7, 2, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(105, 7, 3, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(106, 7, 4, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(107, 7, 5, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(108, 7, 6, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(109, 7, 7, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(110, 7, 8, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(111, 7, 9, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(112, 7, 10, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(113, 7, 11, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(114, 7, 12, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(115, 7, 13, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(116, 7, 14, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(117, 7, 15, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(118, 7, 16, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(119, 7, 17, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(120, 7, 18, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(121, 7, 19, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(122, 7, 20, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(123, 7, 21, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(124, 7, 22, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(125, 7, 23, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(126, 7, 24, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(127, 7, 25, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(128, 7, 26, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(129, 7, 27, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(130, 7, 28, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(131, 7, 29, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(132, 7, 30, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(133, 7, 31, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(134, 7, 32, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(135, 7, 33, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(136, 7, 34, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(137, 7, 35, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(138, 7, 36, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(139, 7, 37, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(140, 7, 38, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(141, 7, 39, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Add feedback policies to User 1 (Admin)
(142, 1, 40, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(143, 1, 41, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
-- Add feedback policies to User 2 (HR Manager)
(144, 2, 40, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(145, 2, 41, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
-- Add feedback policies to User 3 (Manager)
(146, 3, 40, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(147, 3, 41, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
-- Add feedback policies to User 5 (Employee)
(148, 5, 40, datetime('2023-02-01 00:00:00'), 7, NULL, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
(149, 5, 41, datetime('2023-02-01 00:00:00'), 7, NULL, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
-- Add feedback policies to System Administrator
(150, 7, 40, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(151, 7, 41, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Add person data policies to User 1 (Admin)
(152, 1, 42, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(153, 1, 43, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(154, 1, 44, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(155, 1, 45, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
-- Add person data policies to User 2 (HR Manager)
(156, 2, 42, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(157, 2, 43, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(158, 2, 44, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(159, 2, 45, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
-- Add person data policies to User 3 (Manager)
(160, 3, 42, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(161, 3, 43, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(162, 3, 44, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(163, 3, 45, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
-- Add person data policies to User 4 (Lisa Chen - Acme Admin)
(164, 4, 42, datetime('2023-04-01 00:00:00'), 7, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(165, 4, 43, datetime('2023-04-01 00:00:00'), 7, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(166, 4, 44, datetime('2023-04-01 00:00:00'), 7, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
(167, 4, 45, datetime('2023-04-01 00:00:00'), 7, NULL, datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
-- Add person data policies to User 5 (Employee)
(168, 5, 42, datetime('2023-02-01 00:00:00'), 7, NULL, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
(169, 5, 45, datetime('2023-02-01 00:00:00'), 7, NULL, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
-- Add person data policies to System Administrator
(170, 7, 42, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(171, 7, 43, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(172, 7, 44, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(173, 7, 45, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Add Prism Analytics policies to User 1 (Admin)
(174, 1, 46, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(175, 1, 47, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(176, 1, 48, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(177, 1, 49, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(178, 1, 50, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(179, 1, 51, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
-- Add Prism Analytics policies to User 2 (HR Manager)
(180, 2, 46, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(181, 2, 47, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(182, 2, 48, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(183, 2, 49, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(184, 2, 50, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(185, 2, 51, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
-- Add Prism Analytics policies to System Administrator
(186, 7, 46, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(187, 7, 47, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(188, 7, 48, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(189, 7, 49, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(190, 7, 50, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(191, 7, 51, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Add procurement policies to User 1 (Admin)
(192, 1, 52, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(193, 1, 53, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(194, 1, 54, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(195, 1, 55, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(196, 1, 56, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(197, 1, 57, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(198, 1, 58, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(199, 1, 59, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(200, 1, 60, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(201, 1, 61, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(202, 1, 62, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(203, 1, 63, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
-- Add procurement policies to User 2 (HR Manager)
(204, 2, 52, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(205, 2, 55, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(206, 2, 56, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(207, 2, 58, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(208, 2, 61, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(209, 2, 63, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
-- Add procurement policies to User 5 (Employee)
(210, 5, 55, datetime('2023-02-01 00:00:00'), 7, NULL, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
(211, 5, 58, datetime('2023-02-01 00:00:00'), 7, NULL, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
(212, 5, 61, datetime('2023-02-01 00:00:00'), 7, NULL, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
-- Add procurement policies to System Administrator
(213, 7, 52, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(214, 7, 53, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(215, 7, 54, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(216, 7, 55, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(217, 7, 56, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(218, 7, 57, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(219, 7, 58, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(220, 7, 59, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(221, 7, 60, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(222, 7, 61, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(223, 7, 62, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(224, 7, 63, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Add project policies to User 1 (Admin)
(225, 1, 64, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(226, 1, 65, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(227, 1, 66, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(228, 1, 67, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
-- Add project policies to User 2 (HR Manager)
(229, 2, 64, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(230, 2, 65, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(231, 2, 66, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(232, 2, 67, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
-- Add project policies to User 3 (Manager)
(233, 3, 64, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(234, 3, 65, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
(235, 3, 66, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
-- Add project policies to System Administrator
(236, 7, 64, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(237, 7, 65, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(238, 7, 66, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(239, 7, 67, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Add recruiting/interview policies to User 1 (Admin)
(240, 1, 68, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
-- Add recruiting/interview policies to User 2 (HR Manager)
(241, 2, 68, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
-- Add recruiting/interview policies to System Administrator
(242, 7, 68, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Add staffing policies to User 1 (Admin)
(243, 1, 69, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(244, 1, 70, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(245, 1, 71, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(246, 1, 72, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(247, 1, 73, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(248, 1, 74, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(249, 1, 75, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(250, 1, 76, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(251, 1, 77, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(252, 1, 78, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(253, 1, 79, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(254, 1, 80, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(255, 1, 81, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(256, 1, 82, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(257, 1, 83, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
-- Add staffing policies to User 2 (HR Manager)
(258, 2, 69, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(259, 2, 70, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(260, 2, 71, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(261, 2, 74, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(262, 2, 76, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(263, 2, 78, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(264, 2, 81, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(265, 2, 83, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
-- Add staffing policies to System Administrator
(266, 7, 69, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(267, 7, 70, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(268, 7, 71, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(269, 7, 72, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(270, 7, 73, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(271, 7, 74, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(272, 7, 75, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(273, 7, 76, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(274, 7, 77, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(275, 7, 78, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(276, 7, 79, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(277, 7, 80, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(278, 7, 81, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(279, 7, 82, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(280, 7, 83, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Add talent management/mentorship policies to User 1 (Admin)
(281, 1, 84, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(282, 1, 85, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(283, 1, 86, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(284, 1, 87, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
(285, 1, 88, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
-- Add talent management/mentorship policies to User 2 (HR Manager)
(286, 2, 84, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(287, 2, 85, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(288, 2, 86, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(289, 2, 87, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
(290, 2, 88, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
-- Add talent management/mentorship self-service policies to User 5 (Employee)
(291, 5, 84, datetime('2023-02-01 00:00:00'), 7, NULL, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
(292, 5, 86, datetime('2023-02-01 00:00:00'), 7, NULL, datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00')),
-- Add talent management/mentorship policies to System Administrator
(293, 7, 84, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(294, 7, 85, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(295, 7, 86, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(296, 7, 87, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(297, 7, 88, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Add time tracking policy to User 1 (Admin)
(298, 1, 89, datetime('2023-02-15 00:00:00'), 7, NULL, datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
-- Add time tracking policy to User 2 (HR Manager)
(299, 2, 89, datetime('2023-03-01 00:00:00'), 7, NULL, datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
-- Add time tracking policy to User 3 (Manager)
(300, 3, 89, datetime('2023-03-15 00:00:00'), 7, NULL, datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
-- Add time tracking policy to System Administrator
(301, 7, 89, datetime('2023-01-01 00:00:00'), NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Absence Plans (absence_plans)
INSERT INTO absence_plans (plan_id, plan_name, plan_type, organization_id, description, is_active, created_at, updated_at) VALUES
('cb44b33aff31480b6e830903bbd34cf2', 'TechCorp Standard PTO', 'PTO', 'b00bc992ef25f1a9a8d63291e20efc8d', 'Standard PTO plan for TechCorp employees', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5a5bc4f135f694831e69cfce58d395b7', 'TechCorp Sick Leave', 'Sick_Leave', 'b00bc992ef25f1a9a8d63291e20efc8d', 'Sick leave plan for TechCorp employees', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4c86fa9f4e5236d6f968a9e45c01d0a4', 'TechCorp Parental Leave', 'Parental_Leave', 'b00bc992ef25f1a9a8d63291e20efc8d', 'Parental leave plan for TechCorp employees', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b59ac0306ba417fefe36b7a617df3563', 'Acme Corp Unlimited PTO', 'PTO', 'f110c2ad94b69b230064a186c23327d2', 'Unlimited PTO plan for Acme Corp employees', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5556a0de2cfe1d01d1fff69c816c8527', 'Acme Corp Sick Leave', 'Sick_Leave', 'f110c2ad94b69b230064a186c23327d2', 'Sick leave plan for Acme Corp employees', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Leave Types (leave_types)
INSERT INTO leave_types (leave_type_id, leave_type_name, absence_plan_id, description, created_at, updated_at) VALUES
('dc1b1a20880b391a5599f085c86018f1', 'Vacation', 'cb44b33aff31480b6e830903bbd34cf2', 'Paid vacation time', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f00657601741c13dd2d0f20dae1ff525', 'Personal Days', 'cb44b33aff31480b6e830903bbd34cf2', 'Paid personal days', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c437409aeb66abb0b3bc006322bf6a09', 'Sick Days', '5a5bc4f135f694831e69cfce58d395b7', 'Paid sick days', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('132500b129f125677e969164bbfcb3d1', 'Maternity Leave', '4c86fa9f4e5236d6f968a9e45c01d0a4', 'Paid maternity leave', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('34bc8be5784b2708850e96d4d5570552', 'Paternity Leave', '4c86fa9f4e5236d6f968a9e45c01d0a4', 'Paid paternity leave', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9c34f8aed81ee8e8771a242960011290', 'Acme PTO', 'b59ac0306ba417fefe36b7a617df3563', 'Paid time off - unlimited', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('68055167868ca3cc50d14e8b7d11af8e', 'Acme Sick Days', '5556a0de2cfe1d01d1fff69c816c8527', 'Paid sick days', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Time Units (time_units) - New table for better unit management
INSERT INTO time_units (unit_id, unit_name, unit_type, description, conversion_factor, created_at, updated_at) VALUES
('UNIT_HOURS', 'Hours', 'Time', 'Time measured in hours', 1.0, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('UNIT_DAYS', 'Days', 'Time', 'Time measured in days', 8.0, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('UNIT_WEEKS', 'Weeks', 'Time', 'Time measured in weeks', 40.0, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Absence Categories (absence_categories) - New table for better category management
INSERT INTO absence_categories (category_id, category_name, category_type, description, is_paid, created_at, updated_at) VALUES
('CAT_VACATION', 'Vacation Time', 'PTO', 'Paid vacation and personal time off', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CAT_SICK', 'Sick Leave', 'Medical', 'Paid sick leave for illness or medical appointments', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CAT_PERSONAL', 'Personal Days', 'PTO', 'Personal days for individual use', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CAT_PARENTAL', 'Parental Leave', 'Family', 'Maternity and paternity leave', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CAT_BEREAVEMENT', 'Bereavement Leave', 'Family', 'Time off for family bereavement', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Absence Tables (absence_tables) - New table for absence table definitions
INSERT INTO absence_tables (table_id, table_name, organization_id, description, is_active, created_at, updated_at) VALUES
('39422aeba3664a56bb881e5214e39aaf', 'TechCorp Standard Absence Table', 'b00bc992ef25f1a9a8d63291e20efc8d', 'Standard absence tracking table for TechCorp employees', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8067ea0e652a1d3e06daf648b0191540', 'TechCorp Executive Absence Table', 'b00bc992ef25f1a9a8d63291e20efc8d', 'Executive absence tracking table with enhanced benefits', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2fba61585f6cf242a408da8963c60dd5', 'Acme Corp Absence Table', 'f110c2ad94b69b230064a186c23327d2', 'Standard absence tracking table for Acme Corp employees', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Absence Balances (absence_balances)
INSERT INTO absence_balances (balance_id, worker_id, absence_plan_id, leave_type_id, balance_amount, effective_date, expiration_date, created_at, updated_at) VALUES
('58fdcc91c2c2c9cf234f24a15a5b0a88', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'cb44b33aff31480b6e830903bbd34cf2', 'dc1b1a20880b391a5599f085c86018f1', 80.0, datetime('2023-01-01 00:00:00'), datetime('2023-12-31 23:59:59'), datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('267e49f9a253131b4ed7b13e0f6a542d', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', '5a5bc4f135f694831e69cfce58d395b7', 'c437409aeb66abb0b3bc006322bf6a09', 40.0, datetime('2023-01-01 00:00:00'), datetime('2023-12-31 23:59:59'), datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('69e533cc3c85385e6674674f8f14593c', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', 'cb44b33aff31480b6e830903bbd34cf2', 'dc1b1a20880b391a5599f085c86018f1', 80.0, datetime('2023-01-01 00:00:00'), datetime('2023-12-31 23:59:59'), datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('35c6044ec60a3f5cad8a61e66f8b7a79', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', 'cb44b33aff31480b6e830903bbd34cf2', 'dc1b1a20880b391a5599f085c86018f1', 80.0, datetime('2023-01-01 00:00:00'), datetime('2023-12-31 23:59:59'), datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5e177631fc31f5c36a7e3709ba78dcc1', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a004', 'b59ac0306ba417fefe36b7a617df3563', '9c34f8aed81ee8e8771a242960011290', 999.0, datetime('2023-01-01 00:00:00'), datetime('2023-12-31 23:59:59'), datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0681d9570c059c35f2adad973afae659', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a005', 'b59ac0306ba417fefe36b7a617df3563', '9c34f8aed81ee8e8771a242960011290', 999.0, datetime('2023-01-01 00:00:00'), datetime('2023-12-31 23:59:59'), datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Time Off Requests (time_off_requests)
INSERT INTO time_off_requests (request_id, worker_id, leave_type_id, start_date, end_date, status, approved_by, rejected_by, requested_at, approved_at, rejection_reason, comments, created_at, updated_at) VALUES
('463ff3847421a134f882e9ee77fdeff8', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'dc1b1a20880b391a5599f085c86018f1', datetime('2023-07-10 00:00:00'), datetime('2023-07-14 23:59:59'), 'Approved', 2, NULL, datetime('2023-06-15 10:00:00'), datetime('2023-06-16 14:30:00'), NULL, 'Vacation to Hawaii', datetime('2023-06-15 10:00:00'), datetime('2023-06-16 14:30:00')),
('8d8ddc61679a75d68188498a9ca7075d', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', 'dc1b1a20880b391a5599f085c86018f1', datetime('2023-08-21 00:00:00'), datetime('2023-08-25 23:59:59'), 'Requested', NULL, NULL, datetime('2023-07-21 09:15:00'), NULL, NULL, 'Family vacation', datetime('2023-07-21 09:15:00'), datetime('2023-07-21 09:15:00')),
('1e8b574ccb30005d95c2114e831a9629', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', 'c437409aeb66abb0b3bc006322bf6a09', datetime('2023-06-05 00:00:00'), datetime('2023-06-07 23:59:59'), 'Approved', 2, NULL, datetime('2023-06-04 18:30:00'), datetime('2023-06-05 08:45:00'), NULL, 'Not feeling well', datetime('2023-06-04 18:30:00'), datetime('2023-06-05 08:45:00')),
('fda87b46e55f8ba6736b256b959e9673', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a004', '9c34f8aed81ee8e8771a242960011290', datetime('2023-09-11 00:00:00'), datetime('2023-09-15 23:59:59'), 'Approved', 4, NULL, datetime('2023-08-01 11:20:00'), datetime('2023-08-02 10:15:00'), NULL, 'Wedding anniversary trip', datetime('2023-08-01 11:20:00'), datetime('2023-08-02 10:15:00')),
('9db68d6286d455ecacb06836e2850e5f', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a005', '68055167868ca3cc50d14e8b7d11af8e', datetime('2023-05-08 00:00:00'), datetime('2023-06-02 23:59:59'), 'Approved', 4, NULL, datetime('2023-05-01 09:00:00'), datetime('2023-05-02 13:45:00'), NULL, 'Medical procedure requiring extended recovery', datetime('2023-05-01 09:00:00'), datetime('2023-05-02 13:45:00'));

-- Suppliers (suppliers)
INSERT INTO suppliers (supplier_id, supplier_name, supplier_code, tax_id, contact_name, contact_email, contact_phone, address_line1, address_line2, city, state, postal_code, country, is_active, created_at, updated_at) VALUES
('10aac6645f5569c389ece2355b74aa22', 'Office Supply Co', 'OSC', '12-3456789', 'David Wilson', 'david@officesupply.com', '555-111-2222', '100 Commerce St', 'Suite 500', 'Chicago', 'IL', '60601', 'USA', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('efdaed5738c5eb9291df6e8ab86b86ae', 'Tech Innovations Inc', 'TII', '98-7654321', 'Maria Gonzalez', 'maria@techinnovations.com', '555-222-3333', '200 Technology Pkwy', NULL, 'San Jose', 'CA', '95110', 'USA', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2e0399905a48e5618e393c863d5148b3', 'Global Shipping LLC', 'GSL', '56-7890123', 'James Taylor', 'james@globalshipping.com', '555-333-4444', '300 Logistics Ave', 'Building B', 'Memphis', 'TN', '38120', 'USA', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('34086be7ecfb2efd2eca326931295ae9', 'Corporate Catering Services', 'CCS', '34-5678901', 'Amanda Lee', 'amanda@corpcatering.com', '555-444-5555', '400 Food Blvd', 'Unit 10', 'New York', 'NY', '10001', 'USA', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8a3cea6f3265ab893da58dc7cea08bd8', 'Professional Training Group', 'PTG', '23-4567890', 'Michael Rodriguez', 'michael@protraining.com', '555-555-6666', '500 Education Ln', NULL, 'Boston', 'MA', '02110', 'USA', 0, datetime('2023-01-01 00:00:00'), datetime('2023-05-15 00:00:00'));

-- Supplier Invoices (supplier_invoices)
INSERT INTO supplier_invoices (invoice_id, supplier_id, invoice_number, invoice_date, due_date, amount, currency_code, status, approved_by, paid_date, payment_reference, notes, created_at, updated_at) VALUES
('42c6557415d67da11cc06778ff0b5236', '10aac6645f5569c389ece2355b74aa22', 'OSC-10042', datetime('2023-03-15 00:00:00'), datetime('2023-04-14 00:00:00'), 2540.75, 'USD', 'Paid', 1, datetime('2023-04-10 00:00:00'), 'PMT-2023-041001', 'Office supplies for Q1', datetime('2023-03-16 09:00:00'), datetime('2023-04-10 15:30:00')),
('ea76f80315712a4244ea1ea2decb5e30', 'efdaed5738c5eb9291df6e8ab86b86ae', 'TII-5789', datetime('2023-04-02 00:00:00'), datetime('2023-05-02 00:00:00'), 15750.00, 'USD', 'Approved', 1, NULL, NULL, 'New developer workstations', datetime('2023-04-03 10:15:00'), datetime('2023-04-05 14:00:00')),
('f54ee0ea83123680626dabda0b547150', '2e0399905a48e5618e393c863d5148b3', 'GSL-2023-144', datetime('2023-05-20 00:00:00'), datetime('2023-06-19 00:00:00'), 875.50, 'USD', 'Submitted', NULL, NULL, NULL, 'Shipping for marketing materials', datetime('2023-05-21 11:30:00'), datetime('2023-05-21 11:30:00')),
('3a59e1e7c6f98877a15c3e98518c536f', '34086be7ecfb2efd2eca326931295ae9', 'CCS-4562', datetime('2023-06-05 00:00:00'), datetime('2023-07-05 00:00:00'), 3250.00, 'USD', 'Draft', NULL, NULL, NULL, 'Catering for company event', datetime('2023-06-05 16:45:00'), datetime('2023-06-05 16:45:00')),
('ca9434af2268eb141a7a903badbf2cad', '10aac6645f5569c389ece2355b74aa22', 'OSC-10198', datetime('2023-06-15 00:00:00'), datetime('2023-07-15 00:00:00'), 1875.25, 'USD', 'Submitted', NULL, NULL, NULL, 'Office supplies for Q2', datetime('2023-06-16 09:30:00'), datetime('2023-06-16 09:30:00'));

-- Supplier Invoice Lines (supplier_invoice_lines)
INSERT INTO supplier_invoice_lines (line_id, invoice_id, item_description, quantity, unit_price, line_amount, line_order, created_at, updated_at) VALUES
('433a34497094671439f6fdf2dc36a736', '42c6557415d67da11cc06778ff0b5236', 'Paper - Letter Size (Cartons)', 15, 45.50, 682.50, 1, datetime('2023-03-16 09:00:00'), datetime('2023-03-16 09:00:00')),
('4008d518e09e6f944c6ee009e3baa914', '42c6557415d67da11cc06778ff0b5236', 'Toner Cartridges - Black', 10, 85.75, 857.50, 2, datetime('2023-03-16 09:00:00'), datetime('2023-03-16 09:00:00')),
('c50d073bb5cb0ddd2cf54672abd034d6', '42c6557415d67da11cc06778ff0b5236', 'Toner Cartridges - Color', 5, 120.25, 601.25, 3, datetime('2023-03-16 09:00:00'), datetime('2023-03-16 09:00:00')),
('4b39e90d740d63623404af6339735f03', '42c6557415d67da11cc06778ff0b5236', 'Office Supplies - Miscellaneous', 1, 399.50, 399.50, 4, datetime('2023-03-16 09:00:00'), datetime('2023-03-16 09:00:00')),
('a6a5d5ab223cc350947e9a92f6d63cf5', 'ea76f80315712a4244ea1ea2decb5e30', 'Developer Workstation - High Performance', 5, 3150.00, 15750.00, 1, datetime('2023-04-03 10:15:00'), datetime('2023-04-03 10:15:00')),
('9a663ea0aa85b09a5aa6506019ec9899', 'f54ee0ea83123680626dabda0b547150', 'Overnight Shipping - Marketing Materials', 25, 35.02, 875.50, 1, datetime('2023-05-21 11:30:00'), datetime('2023-05-21 11:30:00')),
('8c9418ab147e64f2c902c9c031e59c94', '3a59e1e7c6f98877a15c3e98518c536f', 'Catering Services - 100 person event', 1, 3250.00, 3250.00, 1, datetime('2023-06-05 16:45:00'), datetime('2023-06-05 16:45:00')),
('189ec98e9b4ea3df839628b332759153', 'ca9434af2268eb141a7a903badbf2cad', 'Paper - Letter Size (Cartons)', 10, 45.50, 455.00, 1, datetime('2023-06-16 09:30:00'), datetime('2023-06-16 09:30:00')),
('1b1dcc034821d223b69502a77b8d9fbc', 'ca9434af2268eb141a7a903badbf2cad', 'Pens and Markers', 50, 12.75, 637.50, 2, datetime('2023-06-16 09:30:00'), datetime('2023-06-16 09:30:00')),
('f7b590b028de906bb8d040cbdfafd2a1', 'ca9434af2268eb141a7a903badbf2cad', 'Notebooks and Notepads', 100, 7.83, 783.00, 3, datetime('2023-06-16 09:30:00'), datetime('2023-06-16 09:30:00'));

-- Supplier Invoice Attachments (supplier_invoice_attachments)
INSERT INTO supplier_invoice_attachments (attachment_id, invoice_id, file_name, file_path, file_size, file_type, uploaded_at, created_at, updated_at) VALUES
('0b8f4f3908d5613b3f2efb5772007fbf', '42c6557415d67da11cc06778ff0b5236', 'OSC-10042.pdf', '/invoices/2023/03/OSC-10042.pdf', 1254678, 'application/pdf', datetime('2023-03-16 09:05:00'), datetime('2023-03-16 09:05:00'), datetime('2023-03-16 09:05:00')),
('327f63ef587de3494e56867b3836a171', 'ea76f80315712a4244ea1ea2decb5e30', 'TII-5789.pdf', '/invoices/2023/04/TII-5789.pdf', 987542, 'application/pdf', datetime('2023-04-03 10:20:00'), datetime('2023-04-03 10:20:00'), datetime('2023-04-03 10:20:00')),
('8dce537fd243340157798f76acbfcd3c', 'ea76f80315712a4244ea1ea2decb5e30', 'workstation_specs.xlsx', '/invoices/2023/04/workstation_specs.xlsx', 45872, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', datetime('2023-04-03 10:25:00'), datetime('2023-04-03 10:25:00'), datetime('2023-04-03 10:25:00')),
('cc3d5c14525a2bf4f4e9234d3826dd67', 'f54ee0ea83123680626dabda0b547150', 'GSL-2023-144.pdf', '/invoices/2023/05/GSL-2023-144.pdf', 654321, 'application/pdf', datetime('2023-05-21 11:35:00'), datetime('2023-05-21 11:35:00'), datetime('2023-05-21 11:35:00')),
('7a55a2d5ec29bd4201d56ea372ce0be6', 'ca9434af2268eb141a7a903badbf2cad', 'OSC-10198.pdf', '/invoices/2023/06/OSC-10198.pdf', 1123456, 'application/pdf', datetime('2023-06-16 09:35:00'), datetime('2023-06-16 09:35:00'), datetime('2023-06-16 09:35:00'));

-- Supplier Invoice Requests (supplier_invoice_requests)
INSERT INTO supplier_invoice_requests (request_id, request_number, company_id, supplier_id, currency_id, requester_id, invoice_date, due_date, invoice_received_date, suppliers_invoice_number, reference_number, control_total_amount, tax_amount, freight_amount, memo, internal_memo, status, payment_terms_id, reference_type_id, statutory_invoice_type_id, handling_code_id, ship_to_address_id, remit_to_connection_id, created_at, updated_at) VALUES
('SUPINV680f30e66906050a69bb311ce5a13e9e', 'REQ-2023-0001', 'b00bc992ef25f1a9a8d63291e20efc8d', '10aac6645f5569c389ece2355b74aa22', 'USD', '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-07-15 00:00:00'), datetime('2023-08-15 00:00:00'), datetime('2023-07-10 00:00:00'), 'INV-SUPPLIER-12345', 'REF-2023-001', 2540.75, 203.26, 50.00, 'Q3 Office supplies invoice', 'Internal note: Fast-track approval needed', 'DRAFT', 'NET_30', 'PO_REF', 'STANDARD', 'URGENT', 'SHIP_MAIN', 'REMIT_PRIMARY', datetime('2023-07-15 09:00:00'), datetime('2023-07-15 09:00:00')),
('SUPINV0e72dabc1b848cfc13175d15d2126b23', 'REQ-2023-0002', 'b00bc992ef25f1a9a8d63291e20efc8d', 'efdaed5738c5eb9291df6e8ab86b86ae', 'USD', 'e2728b1e35a3f520714fb45ea4de8dea', datetime('2023-07-20 00:00:00'), datetime('2023-08-20 00:00:00'), datetime('2023-07-18 00:00:00'), 'INV-TECH-9876', 'REF-2023-002', 5250.00, 420.00, 100.00, 'Hardware equipment purchase', 'Approved by IT department', 'PENDING', 'NET_60', 'INVOICE_NUM', 'STANDARD', 'NORMAL', 'SHIP_WAREHOUSE', 'REMIT_PRIMARY', datetime('2023-07-20 10:30:00'), datetime('2023-07-20 10:30:00')),
('SUPINVacc4627a395148b8cfd96dd120573467', 'REQ-2023-0003', 'f110c2ad94b69b230064a186c23327d2', '2e0399905a48e5618e393c863d5148b3', 'USD', '892100a3e3d72004c13969a74929b46d', datetime('2023-07-25 00:00:00'), datetime('2023-08-25 00:00:00'), datetime('2023-07-23 00:00:00'), 'INV-SHIP-4321', 'REF-2023-003', 1200.00, 96.00, 0.00, 'Shipping services for July', NULL, 'APPROVED', 'NET_30', 'TRACKING', 'FREIGHT', 'NORMAL', 'SHIP_DIRECT', 'REMIT_ALTERNATE', datetime('2023-07-25 14:15:00'), datetime('2023-07-26 11:00:00')),
('SUPINV1f9443af1bd5ea139d2fc6e77755f081', 'REQ-2023-0004', 'f110c2ad94b69b230064a186c23327d2', '34086be7ecfb2efd2eca326931295ae9', 'USD', 'a73daa424458ce9edd13fc3e589e111b', datetime('2023-07-30 00:00:00'), datetime('2023-08-30 00:00:00'), datetime('2023-07-28 00:00:00'), 'INV-CATER-7788', NULL, 3500.00, 280.00, 0.00, 'Corporate event catering', 'Company event Q3', 'DRAFT', 'DUE_ON_RECEIPT', 'INVOICE_NUM', 'SERVICE', 'URGENT', 'SHIP_MAIN', 'REMIT_PRIMARY', datetime('2023-07-30 08:45:00'), datetime('2023-07-30 08:45:00')),
('SUPINVc35426d9334a7f7c76401bd5a6af4dee', 'REQ-2023-0005', 'b00bc992ef25f1a9a8d63291e20efc8d', '10aac6645f5569c389ece2355b74aa22', 'USD', 'f820089da69e7b340950a0b19dfdae71', datetime('2023-08-05 00:00:00'), datetime('2023-09-05 00:00:00'), datetime('2023-08-02 00:00:00'), 'INV-OFFICE-5544', 'REF-2023-005', 875.50, 70.04, 25.00, 'Monthly office supplies', NULL, 'SUBMITTED', 'NET_30', 'PO_REF', 'STANDARD', 'NORMAL', 'SHIP_MAIN', 'REMIT_PRIMARY', datetime('2023-08-05 11:20:00'), datetime('2023-08-05 11:20:00'));

-- Supplier Invoice Request Lines (supplier_invoice_request_lines)
-- Note: Updated schema - split_by_id, spend_category_id, unit_of_measure_id, item_id are now REQUIRED
-- Note: quantity changed from Float to Integer, extended_amount is now OPTIONAL
-- Note: 'order' renamed to 'line_order_text' to avoid SQL reserved keyword conflict
INSERT INTO supplier_invoice_request_lines (line_id, request_id, split_by_id, spend_category_id, unit_of_measure_id, item_id, line_order, line_order_text, memo, internal_memo, item_description, quantity, unit_cost, extended_amount, tax_amount, billable, service_line, created_at, updated_at) VALUES
('REQ433a34497094671439f6fdf2dc36a736', 'SUPINV680f30e66906050a69bb311ce5a13e9e', 'AMOUNT', 'ad927061549481138e9d2b9a5d016baa', 'EA', '9d3799d11ae33cec178a73fdbfab94b9', 1, '1', 'Office supplies - pens and paper', NULL, 'Premium ballpoint pens', 10, 25.50, 255.00, 20.40, 1, 0, datetime('2023-07-15 09:00:00'), datetime('2023-07-15 09:00:00')),
('REQ4008d518e09e6f944c6ee009e3baa914', 'SUPINV680f30e66906050a69bb311ce5a13e9e', 'AMOUNT', 'ad927061549481138e9d2b9a5d016baa', 'EA', '2570e8e709ee4ea5e1bb29318e691584', 2, '2', 'Printer toner cartridges', NULL, 'Black toner HP compatible', 8, 95.75, 766.00, 61.28, 1, 0, datetime('2023-07-15 09:00:00'), datetime('2023-07-15 09:00:00')),
('REQc50d073bb5cb0ddd2cf54672abd034d6', 'SUPINV680f30e66906050a69bb311ce5a13e9e', 'AMOUNT', 'ad927061549481138e9d2b9a5d016baa', 'EA', '0c6b31770def1c501f6c4f8d074ebeb0', 3, '3', 'Desk organizers', NULL, 'Multi-compartment desk organizer', 15, 24.50, 367.50, 29.40, 0, 0, datetime('2023-07-15 09:00:00'), datetime('2023-07-15 09:00:00')),
('REQ4b39e90d740d63623404af6339735f03', 'SUPINV0e72dabc1b848cfc13175d15d2126b23', 'PROJECT', 'f0ef54c9760d5f280c3abefbbb360f3d', 'EA', '292c03d8cd5f1bb6adbf5b813fb974be', 1, '1', 'Laptop computers - Developer grade', NULL, 'High-performance laptop i7 32GB RAM', 5, 1050.00, 5250.00, 420.00, 1, 1, datetime('2023-07-20 10:30:00'), datetime('2023-07-20 10:30:00')),
('REQa6a5d5ab223cc350947e9a92f6d63cf5', 'SUPINVacc4627a395148b8cfd96dd120573467', 'AMOUNT', '49343994c1de52e53b556e0d38151459', 'PKG', 'bdb88e76868d081d76148afb1c6bfd3e', 1, '1', 'Express shipping services', NULL, 'Overnight delivery service', 30, 40.00, 1200.00, 96.00, 1, 1, datetime('2023-07-25 14:15:00'), datetime('2023-07-25 14:15:00')),
('REQ9a663ea0aa85b09a5aa6506019ec9899', 'SUPINV1f9443af1bd5ea139d2fc6e77755f081', 'AMOUNT', '3d4dac7ce385fb512a532989b5d73d7a', 'EVENT', '73851527941dbb0f2b34fd5ff930f0bb', 1, '1', 'Corporate event catering for 100 people', NULL, 'Full catering service', 1, 3500.00, 3500.00, 280.00, 0, 1, datetime('2023-07-30 08:45:00'), datetime('2023-07-30 08:45:00')),
('REQ8c9418ab147e64f2c902c9c031e59c94', 'SUPINVc35426d9334a7f7c76401bd5a6af4dee', 'AMOUNT', 'ad927061549481138e9d2b9a5d016baa', 'BOX', '55e3d91ff02fb2c950e002c2ccaf796e', 1, '1', 'Paper and envelopes', NULL, 'Letter size paper and envelopes', 20, 22.50, 450.00, 36.00, 1, 0, datetime('2023-08-05 11:20:00'), datetime('2023-08-05 11:20:00')),
('REQ189ec98e9b4ea3df839628b332759153', 'SUPINVc35426d9334a7f7c76401bd5a6af4dee', 'AMOUNT', 'ad927061549481138e9d2b9a5d016baa', 'SET', '2b13049f8da7df47d07e7e0d7799c07a', 2, '2', 'Filing supplies', NULL, 'File folders and labels', 12, 18.75, 225.00, 18.00, 1, 0, datetime('2023-08-05 11:20:00'), datetime('2023-08-05 11:20:00'));

-- Supplier Invoice Request Attachments (supplier_invoice_request_attachments)
INSERT INTO supplier_invoice_request_attachments (attachment_id, request_id, file_name, file_path, file_size, file_type, uploaded_at, created_at, updated_at) VALUES
('REQ0b8f4f3908d5613b3f2efb5772007fbf', 'SUPINV680f30e66906050a69bb311ce5a13e9e', 'invoice_scan.pdf', '/invoice_requests/2023/07/invoice_scan.pdf', 524288, 'application/pdf', datetime('2023-07-15 09:10:00'), datetime('2023-07-15 09:10:00'), datetime('2023-07-15 09:10:00')),
('REQ327f63ef587de3494e56867b3836a171', 'SUPINV680f30e66906050a69bb311ce5a13e9e', 'receipt.jpg', '/invoice_requests/2023/07/receipt.jpg', 204800, 'image/jpeg', datetime('2023-07-15 09:15:00'), datetime('2023-07-15 09:15:00'), datetime('2023-07-15 09:15:00')),
('REQ8dce537fd243340157798f76acbfcd3c', 'SUPINV0e72dabc1b848cfc13175d15d2126b23', 'hardware_invoice.pdf', '/invoice_requests/2023/07/hardware_invoice.pdf', 892345, 'application/pdf', datetime('2023-07-20 10:35:00'), datetime('2023-07-20 10:35:00'), datetime('2023-07-20 10:35:00')),
('REQcc3d5c14525a2bf4f4e9234d3826dd67', 'SUPINVacc4627a395148b8cfd96dd120573467', 'shipping_invoice.pdf', '/invoice_requests/2023/07/shipping_invoice.pdf', 432156, 'application/pdf', datetime('2023-07-25 14:20:00'), datetime('2023-07-25 14:20:00'), datetime('2023-07-25 14:20:00')),
('REQ7a55a2d5ec29bd4201d56ea372ce0be6', 'SUPINV1f9443af1bd5ea139d2fc6e77755f081', 'catering_quote.pdf', '/invoice_requests/2023/07/catering_quote.pdf', 678234, 'application/pdf', datetime('2023-07-30 08:50:00'), datetime('2023-07-30 08:50:00'), datetime('2023-07-30 08:50:00')),
('REQ5917f81db88984384c0335152eaab2c7', 'SUPINVc35426d9334a7f7c76401bd5a6af4dee', 'supplies_invoice.pdf', '/invoice_requests/2023/08/supplies_invoice.pdf', 345678, 'application/pdf', datetime('2023-08-05 11:25:00'), datetime('2023-08-05 11:25:00'), datetime('2023-08-05 11:25:00'));

-- Business Process Events (business_process_events)
INSERT INTO business_process_events (event_id, process_type, status, initiated_by, initiated_at, completed_at, created_at, updated_at) VALUES
('4b3f8ca9806c71ff53bcf99583a8433e', 'Onboarding', 'Completed', '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-02-10 09:00:00'), datetime('2023-02-15 16:30:00'), datetime('2023-02-10 09:00:00'), datetime('2023-02-15 16:30:00')),
('b12e225db66eb7a2903184e9392a7938', 'Time_Off_Request', 'Completed', '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-06-15 10:00:00'), datetime('2023-06-16 14:30:00'), datetime('2023-06-15 10:00:00'), datetime('2023-06-16 14:30:00')),
('f890bffb461158bf2cf58c58623ad196', 'Invoice_Approval', 'Completed', '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-04-03 10:15:00'), datetime('2023-04-05 14:00:00'), datetime('2023-04-03 10:15:00'), datetime('2023-04-05 14:00:00')),
('dce2b5c18fb41617c1d3bd0fc3ef4cba', 'Offboarding', 'Completed', 'f820089da69e7b340950a0b19dfdae71', datetime('2023-06-15 11:45:00'), datetime('2023-06-30 17:00:00'), datetime('2023-06-15 11:45:00'), datetime('2023-06-30 17:00:00')),
('2c26a24d7aa520e67678d88d8f840eb9', 'Time_Off_Request', 'In_Progress', 'e2728b1e35a3f520714fb45ea4de8dea', datetime('2023-07-21 09:15:00'), NULL, datetime('2023-07-21 09:15:00'), datetime('2023-07-21 09:15:00')),
('d671eaa37c0d9b1f3e634864c09e6b74', 'Performance_Review', 'In_Progress', 'f820089da69e7b340950a0b19dfdae71', datetime('2023-07-01 08:00:00'), NULL, datetime('2023-07-01 08:00:00'), datetime('2023-07-01 08:00:00')),
('c976370c611cbf74ef31f2bdaf32c348', 'Expense_Approval', 'Pending', '892100a3e3d72004c13969a74929b46d', datetime('2023-07-25 14:30:00'), NULL, datetime('2023-07-25 14:30:00'), datetime('2023-07-25 14:30:00')),
('5a52b451bd8a92eedfc69658c8bd8414', 'Change_Management', 'In_Progress', '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-07-20 10:15:00'), NULL, datetime('2023-07-20 10:15:00'), datetime('2023-07-20 10:15:00'));

-- Event Steps (event_steps)
INSERT INTO event_steps (step_id, event_id, step_type, step_order, status, assigned_to, due_date, completed_at, delayed_date, comments, created_at, updated_at) VALUES
('68efe7f5669da96fe2013842c12c4350', '4b3f8ca9806c71ff53bcf99583a8433e', 'Approval', 1, 'Approved', 'f820089da69e7b340950a0b19dfdae71', datetime('2023-02-11 17:00:00'), datetime('2023-02-12 10:30:00'), NULL, '[]', datetime('2023-02-10 09:00:00'), datetime('2023-02-12 10:30:00')),
('6082427d2e5557d32762b0afcc998727', '4b3f8ca9806c71ff53bcf99583a8433e', 'Questionnaire', 2, 'Completed', '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-02-13 17:00:00'), datetime('2023-02-14 11:15:00'), NULL, '[{"id": "COMMENT_001", "text": "Questionnaire completed successfully", "author": "54e9a7bd77269efeb66fbedbb60274fe", "timestamp": "2023-02-14T11:15:00.000Z"}]', datetime('2023-02-12 10:30:00'), datetime('2023-02-14 11:15:00')),
('6f06928d6e50e6b66e0009bc6b62750e', '4b3f8ca9806c71ff53bcf99583a8433e', 'Notification', 3, 'Completed', '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-02-15 17:00:00'), datetime('2023-02-15 16:30:00'), NULL, '[]', datetime('2023-02-14 11:15:00'), datetime('2023-02-15 16:30:00')),
('1f68c608897b6a7246e0ddc6491b6003', 'b12e225db66eb7a2903184e9392a7938', 'Approval', 1, 'Approved', 'e2728b1e35a3f520714fb45ea4de8dea', datetime('2023-06-16 17:00:00'), datetime('2023-06-16 14:30:00'), NULL, '[{"id": "COMMENT_002", "text": "Approved with minor conditions", "author": "e2728b1e35a3f520714fb45ea4de8dea", "timestamp": "2023-06-16T14:30:00.000Z"}]', datetime('2023-06-15 10:00:00'), datetime('2023-06-16 14:30:00')),
('09c5237d82c16cc9f53668edc302272d', 'f890bffb461158bf2cf58c58623ad196', 'Approval', 1, 'Approved', '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-04-04 17:00:00'), datetime('2023-04-05 14:00:00'), NULL, '[]', datetime('2023-04-03 10:15:00'), datetime('2023-04-05 14:00:00')),
('088497da96f2bbbafb76e7c1d57e3e54', 'dce2b5c18fb41617c1d3bd0fc3ef4cba', 'Approval', 1, 'Approved', 'f820089da69e7b340950a0b19dfdae71', datetime('2023-06-19 17:00:00'), datetime('2023-06-20 09:45:00'), NULL, '[]', datetime('2023-06-15 11:45:00'), datetime('2023-06-20 09:45:00')),
('f1e75d4aeb56cbaecf6d741cf152b287', 'dce2b5c18fb41617c1d3bd0fc3ef4cba', 'Questionnaire', 2, 'Completed', 'd8c8d3538ced724f39f7b741baadb8de', datetime('2023-06-24 17:00:00'), datetime('2023-06-25 15:30:00'), NULL, '[{"id": "COMMENT_003", "text": "All questions answered thoroughly", "author": "d8c8d3538ced724f39f7b741baadb8de", "timestamp": "2023-06-25T15:30:00.000Z"}]', datetime('2023-06-20 09:45:00'), datetime('2023-06-25 15:30:00')),
('d8758df6725247949edcd15a20220ab5', 'dce2b5c18fb41617c1d3bd0fc3ef4cba', 'Notification', 3, 'Completed', 'f820089da69e7b340950a0b19dfdae71', datetime('2023-06-29 17:00:00'), datetime('2023-06-30 17:00:00'), NULL, '[]', datetime('2023-06-25 15:30:00'), datetime('2023-06-30 17:00:00')),
('9f568510c80746acda3c308ff1989eec', '2c26a24d7aa520e67678d88d8f840eb9', 'Approval', 1, 'Pending', 'f820089da69e7b340950a0b19dfdae71', datetime('2023-07-23 17:00:00'), NULL, datetime('2023-07-25 17:00:00'), '[{"id": "COMMENT_004", "text": "Delayed due to additional review required", "author": "SYSTEM", "timestamp": "2023-07-24T09:00:00.000Z"}]', datetime('2023-07-21 09:15:00'), datetime('2023-07-21 09:15:00')),
('ed1bdd33446e6ca2e9857895a5943ea1', 'd671eaa37c0d9b1f3e634864c09e6b74', 'Questionnaire', 1, 'Pending', '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-07-03 17:00:00'), NULL, NULL, '[]', datetime('2023-07-01 08:00:00'), datetime('2023-07-01 08:00:00')),
('a95c33e1d0df7a7e99227548acfe2a2d', 'd671eaa37c0d9b1f3e634864c09e6b74', 'Approval', 2, 'Pending', 'e2728b1e35a3f520714fb45ea4de8dea', datetime('2023-07-05 17:00:00'), NULL, NULL, '[]', datetime('2023-07-01 08:00:00'), datetime('2023-07-01 08:00:00')),
('8ad3ee41944427e29c2de069b694eef3', 'c976370c611cbf74ef31f2bdaf32c348', 'Approval', 1, 'Pending', '892100a3e3d72004c13969a74929b46d', datetime('2023-07-27 17:00:00'), NULL, datetime('2023-07-30 17:00:00'), '[{"id": "COMMENT_005", "text": "Waiting for manager approval", "author": "892100a3e3d72004c13969a74929b46d", "timestamp": "2023-07-26T14:30:00.000Z"}]', datetime('2023-07-25 14:30:00'), datetime('2023-07-25 14:30:00')),
('c4fc941b51a0b5a74a6f06cac035e3a5', '5a52b451bd8a92eedfc69658c8bd8414', 'Approval', 1, 'Pending', 'e2728b1e35a3f520714fb45ea4de8dea', datetime('2023-07-22 17:00:00'), NULL, NULL, '[]', datetime('2023-07-20 10:15:00'), datetime('2023-07-20 10:15:00')),
('d95bbd846be6aa1002e4e2732ff3b834', '5a52b451bd8a92eedfc69658c8bd8414', 'Questionnaire', 2, 'Pending', 'f820089da69e7b340950a0b19dfdae71', datetime('2023-07-24 17:00:00'), NULL, NULL, '[]', datetime('2023-07-20 10:15:00'), datetime('2023-07-20 10:15:00'));

-- Business Process Event Step Response Ids (reference_id_mappings)
INSERT INTO reference_id_mappings (wid, reference_code, descriptor, entity_type, created_at, updated_at) VALUES
('b5d85edc75d14f0890e8fb00f2a1a001', 'businessProcessStep=68efe7f5669da96fe2013842c12c4350', 'Approval - Step 1', 'business_process_step', datetime('2023-02-10 09:00:00'), datetime('2023-02-10 09:00:00')),
('b5d85edc75d14f0890e8fb00f2a1a002', 'task=68efe7f5669da96fe2013842c12c4350', 'Approval - Step 1', 'business_process_task', datetime('2023-02-10 09:00:00'), datetime('2023-02-10 09:00:00')),
('b5d85edc75d14f0890e8fb00f2a1a003', 'overallProcess=4b3f8ca9806c71ff53bcf99583a8433e', 'Onboarding - 4b3f8ca9806c71ff53bcf99583a8433e', 'business_process_overall_process', datetime('2023-02-10 09:00:00'), datetime('2023-02-10 09:00:00')),
('b5d85edc75d14f0890e8fb00f2a1a004', 'businessProcessStep=6082427d2e5557d32762b0afcc998727', 'Questionnaire - Step 2', 'business_process_step', datetime('2023-02-12 10:30:00'), datetime('2023-02-12 10:30:00')),
('b5d85edc75d14f0890e8fb00f2a1a005', 'task=6082427d2e5557d32762b0afcc998727', 'Questionnaire - Step 2', 'business_process_task', datetime('2023-02-12 10:30:00'), datetime('2023-02-12 10:30:00')),
('b5d85edc75d14f0890e8fb00f2a1a006', 'questionnaire=6082427d2e5557d32762b0afcc998727', 'Questionnaire - Step 2', 'business_process_questionnaire', datetime('2023-02-12 10:30:00'), datetime('2023-02-12 10:30:00')),
('b5d85edc75d14f0890e8fb00f2a1a007', 'businessProcessStep=6f06928d6e50e6b66e0009bc6b62750e', 'Notification - Step 3', 'business_process_step', datetime('2023-02-14 11:15:00'), datetime('2023-02-14 11:15:00')),
('b5d85edc75d14f0890e8fb00f2a1a008', 'task=6f06928d6e50e6b66e0009bc6b62750e', 'Notification - Step 3', 'business_process_task', datetime('2023-02-14 11:15:00'), datetime('2023-02-14 11:15:00')),
('b5d85edc75d14f0890e8fb00f2a1a009', 'overallProcess=b12e225db66eb7a2903184e9392a7938', 'Time Off Request - b12e225db66eb7a2903184e9392a7938', 'business_process_overall_process', datetime('2023-06-15 10:00:00'), datetime('2023-06-15 10:00:00')),
('b5d85edc75d14f0890e8fb00f2a1a00a', 'businessProcessStep=1f68c608897b6a7246e0ddc6491b6003', 'Approval - Step 1', 'business_process_step', datetime('2023-06-15 10:00:00'), datetime('2023-06-15 10:00:00')),
('b5d85edc75d14f0890e8fb00f2a1a00b', 'task=1f68c608897b6a7246e0ddc6491b6003', 'Approval - Step 1', 'business_process_task', datetime('2023-06-15 10:00:00'), datetime('2023-06-15 10:00:00')),
('b5d85edc75d14f0890e8fb00f2a1a00c', 'overallProcess=f890bffb461158bf2cf58c58623ad196', 'Invoice Approval - f890bffb461158bf2cf58c58623ad196', 'business_process_overall_process', datetime('2023-04-03 10:15:00'), datetime('2023-04-03 10:15:00')),
('b5d85edc75d14f0890e8fb00f2a1a00d', 'businessProcessStep=09c5237d82c16cc9f53668edc302272d', 'Approval - Step 1', 'business_process_step', datetime('2023-04-03 10:15:00'), datetime('2023-04-03 10:15:00')),
('b5d85edc75d14f0890e8fb00f2a1a00e', 'task=09c5237d82c16cc9f53668edc302272d', 'Approval - Step 1', 'business_process_task', datetime('2023-04-03 10:15:00'), datetime('2023-04-03 10:15:00')),
('b5d85edc75d14f0890e8fb00f2a1a00f', 'overallProcess=dce2b5c18fb41617c1d3bd0fc3ef4cba', 'Offboarding - dce2b5c18fb41617c1d3bd0fc3ef4cba', 'business_process_overall_process', datetime('2023-06-15 11:45:00'), datetime('2023-06-15 11:45:00')),
('b5d85edc75d14f0890e8fb00f2a1a010', 'businessProcessStep=088497da96f2bbbafb76e7c1d57e3e54', 'Approval - Step 1', 'business_process_step', datetime('2023-06-15 11:45:00'), datetime('2023-06-15 11:45:00')),
('b5d85edc75d14f0890e8fb00f2a1a011', 'task=088497da96f2bbbafb76e7c1d57e3e54', 'Approval - Step 1', 'business_process_task', datetime('2023-06-15 11:45:00'), datetime('2023-06-15 11:45:00')),
('b5d85edc75d14f0890e8fb00f2a1a012', 'businessProcessStep=f1e75d4aeb56cbaecf6d741cf152b287', 'Questionnaire - Step 2', 'business_process_step', datetime('2023-06-20 09:45:00'), datetime('2023-06-20 09:45:00')),
('b5d85edc75d14f0890e8fb00f2a1a013', 'task=f1e75d4aeb56cbaecf6d741cf152b287', 'Questionnaire - Step 2', 'business_process_task', datetime('2023-06-20 09:45:00'), datetime('2023-06-20 09:45:00')),
('b5d85edc75d14f0890e8fb00f2a1a014', 'questionnaire=f1e75d4aeb56cbaecf6d741cf152b287', 'Questionnaire - Step 2', 'business_process_questionnaire', datetime('2023-06-20 09:45:00'), datetime('2023-06-20 09:45:00')),
('b5d85edc75d14f0890e8fb00f2a1a015', 'businessProcessStep=d8758df6725247949edcd15a20220ab5', 'Notification - Step 3', 'business_process_step', datetime('2023-06-25 15:30:00'), datetime('2023-06-25 15:30:00')),
('b5d85edc75d14f0890e8fb00f2a1a016', 'task=d8758df6725247949edcd15a20220ab5', 'Notification - Step 3', 'business_process_task', datetime('2023-06-25 15:30:00'), datetime('2023-06-25 15:30:00')),
('b5d85edc75d14f0890e8fb00f2a1a017', 'overallProcess=2c26a24d7aa520e67678d88d8f840eb9', 'Time Off Request - 2c26a24d7aa520e67678d88d8f840eb9', 'business_process_overall_process', datetime('2023-07-21 09:15:00'), datetime('2023-07-21 09:15:00')),
('b5d85edc75d14f0890e8fb00f2a1a018', 'businessProcessStep=9f568510c80746acda3c308ff1989eec', 'Approval - Step 1', 'business_process_step', datetime('2023-07-21 09:15:00'), datetime('2023-07-21 09:15:00')),
('b5d85edc75d14f0890e8fb00f2a1a019', 'task=9f568510c80746acda3c308ff1989eec', 'Approval - Step 1', 'business_process_task', datetime('2023-07-21 09:15:00'), datetime('2023-07-21 09:15:00')),
('b5d85edc75d14f0890e8fb00f2a1a01a', 'overallProcess=d671eaa37c0d9b1f3e634864c09e6b74', 'Performance Review - d671eaa37c0d9b1f3e634864c09e6b74', 'business_process_overall_process', datetime('2023-07-01 08:00:00'), datetime('2023-07-01 08:00:00')),
('b5d85edc75d14f0890e8fb00f2a1a01b', 'businessProcessStep=ed1bdd33446e6ca2e9857895a5943ea1', 'Questionnaire - Step 1', 'business_process_step', datetime('2023-07-01 08:00:00'), datetime('2023-07-01 08:00:00')),
('b5d85edc75d14f0890e8fb00f2a1a01c', 'task=ed1bdd33446e6ca2e9857895a5943ea1', 'Questionnaire - Step 1', 'business_process_task', datetime('2023-07-01 08:00:00'), datetime('2023-07-01 08:00:00')),
('b5d85edc75d14f0890e8fb00f2a1a01d', 'questionnaire=ed1bdd33446e6ca2e9857895a5943ea1', 'Questionnaire - Step 1', 'business_process_questionnaire', datetime('2023-07-01 08:00:00'), datetime('2023-07-01 08:00:00')),
('b5d85edc75d14f0890e8fb00f2a1a01e', 'businessProcessStep=a95c33e1d0df7a7e99227548acfe2a2d', 'Approval - Step 2', 'business_process_step', datetime('2023-07-01 08:00:00'), datetime('2023-07-01 08:00:00')),
('b5d85edc75d14f0890e8fb00f2a1a01f', 'task=a95c33e1d0df7a7e99227548acfe2a2d', 'Approval - Step 2', 'business_process_task', datetime('2023-07-01 08:00:00'), datetime('2023-07-01 08:00:00')),
('b5d85edc75d14f0890e8fb00f2a1a020', 'overallProcess=c976370c611cbf74ef31f2bdaf32c348', 'Expense Approval - c976370c611cbf74ef31f2bdaf32c348', 'business_process_overall_process', datetime('2023-07-25 14:30:00'), datetime('2023-07-25 14:30:00')),
('b5d85edc75d14f0890e8fb00f2a1a021', 'businessProcessStep=8ad3ee41944427e29c2de069b694eef3', 'Approval - Step 1', 'business_process_step', datetime('2023-07-25 14:30:00'), datetime('2023-07-25 14:30:00')),
('b5d85edc75d14f0890e8fb00f2a1a022', 'task=8ad3ee41944427e29c2de069b694eef3', 'Approval - Step 1', 'business_process_task', datetime('2023-07-25 14:30:00'), datetime('2023-07-25 14:30:00')),
('b5d85edc75d14f0890e8fb00f2a1a023', 'overallProcess=5a52b451bd8a92eedfc69658c8bd8414', 'Change Management - 5a52b451bd8a92eedfc69658c8bd8414', 'business_process_overall_process', datetime('2023-07-20 10:15:00'), datetime('2023-07-20 10:15:00')),
('b5d85edc75d14f0890e8fb00f2a1a024', 'businessProcessStep=c4fc941b51a0b5a74a6f06cac035e3a5', 'Approval - Step 1', 'business_process_step', datetime('2023-07-20 10:15:00'), datetime('2023-07-20 10:15:00')),
('b5d85edc75d14f0890e8fb00f2a1a025', 'task=c4fc941b51a0b5a74a6f06cac035e3a5', 'Approval - Step 1', 'business_process_task', datetime('2023-07-20 10:15:00'), datetime('2023-07-20 10:15:00')),
('b5d85edc75d14f0890e8fb00f2a1a026', 'businessProcessStep=d95bbd846be6aa1002e4e2732ff3b834', 'Questionnaire - Step 2', 'business_process_step', datetime('2023-07-20 10:15:00'), datetime('2023-07-20 10:15:00')),
('b5d85edc75d14f0890e8fb00f2a1a027', 'task=d95bbd846be6aa1002e4e2732ff3b834', 'Questionnaire - Step 2', 'business_process_task', datetime('2023-07-20 10:15:00'), datetime('2023-07-20 10:15:00')),
('b5d85edc75d14f0890e8fb00f2a1a028', 'questionnaire=d95bbd846be6aa1002e4e2732ff3b834', 'Questionnaire - Step 2', 'business_process_questionnaire', datetime('2023-07-20 10:15:00'), datetime('2023-07-20 10:15:00')),
('e3817b2758d95f9f45b64857c903f88d', 'person=SYS_001', 'Workday System', 'person', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f0e1d2c3b4a5968778695a4b3c2d1e0f', 'person=UNASSIGNED', 'Unassigned', 'person', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Step Types (step_types) - Separate entities for step types
INSERT INTO step_types (step_type_id, step_type_name, description, created_at, updated_at) VALUES
('8a1b2c3d4e5f6789abcdef0123456789', 'Approval', 'Requires approval from designated approver', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9b2c3d4e5f6a7b8c9def0123456789ab', 'Questionnaire', 'Requires completion of questions or forms', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ac3d4e5f6a7b8c9d0ef123456789abcd', 'Notification', 'Automated notification sent to relevant parties', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('bd4e5f6a7b8c9d0e1f2345678abcdef0', 'Review', 'Document or data review by designated reviewer', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ce5f6a7b8c9d0e1f2a345678abcdef01', 'Documentation', 'Requires creation or update of documentation', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Step Statuses (step_statuses) - Separate entities for step statuses  
INSERT INTO step_statuses (status_id, status_name, description, created_at, updated_at) VALUES
('1a2b3c4d5e6f7890abcdef1234567890', 'Pending', 'Step is pending completion', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2b3c4d5e6f7890abdef1234567890abc', 'In_Progress', 'Step is currently in progress', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('3c4d5e6f7890abcdef1234567890abcd', 'Completed', 'Step has been completed', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4d5e6f7890abcdef1234567890abcde1', 'Approved', 'Step has been approved', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5e6f7890abcdef1234567890abcdef12', 'Denied', 'Step has been denied', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('6f7890abcdef1234567890abcdef1234', 'Delayed', 'Step has been delayed', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Business Process Types (business_process_types) - Separate entities for business processes
INSERT INTO business_process_types (process_type_id, process_type_name, description, created_at, updated_at) VALUES
('7a8b9c0d1e2f3a4b5cdef67890abcdef', 'Time_Off_Request', 'Request for time off or leave', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8b9c0d1e2f3a4b5c6def7890abcdef12', 'Onboarding', 'New employee onboarding process', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9c0d1e2f3a4b5c6d7ef890abcdef1234', 'Change_Management', 'Change management approval process', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ad1e2f3a4b5c6d7e8f90abcdef123456', 'Expense_Report', 'Expense report approval process', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('be2f3a4b5c6d7e8f90abcdef12345678', 'Performance_Review', 'Performance review process', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c0f8a1b2c3d4e5f60718293a4b5c6d70', 'Invoice_Approval', 'Supplier invoice review and approval workflow', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d1f9b2c3d4e5f60718293a4b5c6d7e81', 'Offboarding', 'Employee offboarding process', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e2a0c3d4e5f60718293a4b5c6d7e8f92', 'Expense_Approval', 'Expense approval workflow', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Process Type Definitions (process_type_definitions) - New table for better process descriptions
INSERT INTO process_type_definitions (process_type, display_name, description, typical_duration_days, created_at, updated_at) VALUES
('Onboarding', 'Employee Onboarding', 'Complete onboarding process for new employees including approvals, documentation, and system setup', 5, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('Time_Off_Request', 'Time Off Request', 'Employee time off request approval process', 2, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('Invoice_Approval', 'Invoice Approval', 'Supplier invoice review and approval workflow', 7, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('Offboarding', 'Employee Offboarding', 'Complete offboarding process for departing employees including equipment return and exit procedures', 10, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('Performance_Review', 'Performance Review', 'Annual or periodic employee performance evaluation process', 14, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('Expense_Approval', 'Expense Report Approval', 'Employee expense report review and approval process', 3, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('Change_Management', 'Change Management', 'Organizational or process change approval and implementation', 21, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Step Type Definitions (step_type_definitions) - New table for better step descriptions
INSERT INTO step_type_definitions (step_type, display_name, description, typical_duration_hours, requires_input, created_at, updated_at) VALUES
('Approval', 'Approval Step', 'Requires manager or designated approver to review and approve', 24, 0, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('Questionnaire', 'Questionnaire Step', 'Requires completion of questions or forms', 48, 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('Notification', 'Notification Step', 'Automated notification sent to relevant parties', 1, 0, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('Review', 'Review Step', 'Document or data review by designated reviewer', 72, 0, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('Documentation', 'Documentation Step', 'Requires creation or update of documentation', 96, 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- System Users (system_users) - New table for system-level operations
INSERT INTO system_users (user_id, user_name, user_type, description, created_at, updated_at) VALUES
('e3817b2758d95f9f45b64857c903f88d', 'Workday System', 'System', 'Automated system operations and notifications', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ba22815a9227fee684ac1b02485762f0', 'Workflow Engine', 'System', 'Business process workflow automation', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ac9335e4fdebd08c2b9529ee85b47c82', 'Integration Service', 'System', 'External system integrations and data sync', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('UNASSIGNED', 'Unassigned', 'Placeholder', 'Placeholder for unassigned workflow steps', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Questionnaires (questionnaires)
INSERT INTO questionnaires (questionnaire_id, step_id, question_text, response_text, responded_at, created_at, updated_at) VALUES
('a35cdf3b8e8ca6d1dc28b13c37b76a73', '6082427d2e5557d32762b0afcc998727', 'Have you completed all required new hire paperwork?', 'Yes, all paperwork has been completed and submitted.', datetime('2023-02-14 11:00:00'), datetime('2023-02-12 10:30:00'), datetime('2023-02-14 11:00:00')),
('e3e7096363798956f83b213ff26b6e74', '6082427d2e5557d32762b0afcc998727', 'Have you received all necessary equipment?', 'Yes, I have received my laptop, monitor, and peripherals.', datetime('2023-02-14 11:05:00'), datetime('2023-02-12 10:30:00'), datetime('2023-02-14 11:05:00')),
('cf1d95b16ccefb249ee72b00dc2147ca', '6082427d2e5557d32762b0afcc998727', 'Do you have access to all required systems?', 'Yes, I have access to email, VPN, and development environments.', datetime('2023-02-14 11:10:00'), datetime('2023-02-12 10:30:00'), datetime('2023-02-14 11:10:00')),
('928ef4495cd4229737fd5979410d8247', 'f1e75d4aeb56cbaecf6d741cf152b287', 'Have you returned all company equipment?', 'Yes, I have returned my laptop, monitor, and access badge.', datetime('2023-06-25 15:10:00'), datetime('2023-06-20 09:45:00'), datetime('2023-06-25 15:10:00')),
('7b81aa9b9d329526770cecc290a99322', 'f1e75d4aeb56cbaecf6d741cf152b287', 'Have you completed the exit interview?', 'Yes, I completed the exit interview with HR on June 24th.', datetime('2023-06-25 15:15:00'), datetime('2023-06-20 09:45:00'), datetime('2023-06-25 15:15:00')),
('463df72722a974c91eacf011b95a8f63', 'f1e75d4aeb56cbaecf6d741cf152b287', 'Have you documented all ongoing projects and handed them off?', 'Yes, all projects have been documented and handed off to Sarah Johnson.', datetime('2023-06-25 15:20:00'), datetime('2023-06-20 09:45:00'), datetime('2023-06-25 15:20:00')),
('b1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e6', 'ed1bdd33446e6ca2e9857895a5943ea1', 'Are you familiar with the company safety protocols?', NULL, NULL, datetime('2023-07-01 08:00:00'), datetime('2023-07-01 08:00:00')),
('f6e7d8c9e0f1a2b3c4d5e6f7a8b9c0d1', 'ed1bdd33446e6ca2e9857895a5943ea1', 'Have you completed the mandatory compliance training?', NULL, NULL, datetime('2023-07-01 08:00:00'), datetime('2023-07-01 08:00:00')),
('a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7', 'ed1bdd33446e6ca2e9857895a5943ea1', 'Do you understand the project timeline and deliverables?', NULL, NULL, datetime('2023-07-01 08:00:00'), datetime('2023-07-01 08:00:00')),
('c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8', 'd95bbd846be6aa1002e4e2732ff3b834', 'What is your preferred working schedule?', NULL, NULL, datetime('2023-07-20 10:15:00'), datetime('2023-07-20 10:15:00')),
('d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9', 'd95bbd846be6aa1002e4e2732ff3b834', 'Do you have any dietary restrictions for team events?', NULL, NULL, datetime('2023-07-20 10:15:00'), datetime('2023-07-20 10:15:00')),
('e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0', 'd95bbd846be6aa1002e4e2732ff3b834', 'Are you comfortable with the assigned project responsibilities?', NULL, NULL, datetime('2023-07-20 10:15:00'), datetime('2023-07-20 10:15:00'));

-- Academic Units (academic_units)
INSERT INTO academic_units (academic_unit_id, academic_unit_name, academic_unit_type, parent_academic_unit_id, organization_id, academic_unit_code, effective_start_date, effective_end_date, created_at, updated_at) VALUES
('e0bdbb4a5e9336ac68954da1227b9b81', 'School of Engineering', 'School', NULL, 'b00bc992ef25f1a9a8d63291e20efc8d', 'SOE', datetime('2023-01-01 00:00:00'), NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b88b8d728bf93f3484d038c6ba764eff', 'Department of Computer Science', 'Department', 'e0bdbb4a5e9336ac68954da1227b9b81', '72ca36d6192d02defdd7eb7c510b2ec7', 'CS', datetime('2023-01-01 00:00:00'), NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d5eac8d73d334895189b71a97b27d440', 'Department of Electrical Engineering', 'Department', 'e0bdbb4a5e9336ac68954da1227b9b81', '72ca36d6192d02defdd7eb7c510b2ec7', 'EE', datetime('2023-01-01 00:00:00'), NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0662c6bb031e7ffb0435b7ac161d28c4', 'School of Business', 'School', NULL, 'f110c2ad94b69b230064a186c23327d2', 'SOB', datetime('2023-01-01 00:00:00'), NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c75a70e8ee46d1422695c0aa4c57545f', 'Department of Finance', 'Department', '0662c6bb031e7ffb0435b7ac161d28c4', 'e0a5bce39e8a40306b4ffca8cb2a8396', 'FIN', datetime('2023-01-01 00:00:00'), NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Academic Appointments (academic_appointments)
INSERT INTO academic_appointments (appointment_id, worker_id, academic_unit_id, appointment_type, appointment_start_date, appointment_end_date, primary_appointment, fte, salary_amount, currency_code, funding_source, created_at, updated_at) VALUES
('ff8240129eeec1d43693880834026663', '54e9a7bd77269efeb66fbedbb60274fe', 'b88b8d728bf93f3484d038c6ba764eff', 'Faculty', datetime('2023-02-15 00:00:00'), NULL, 1, 1.0, 160000.0, 'USD', 'Department Budget', datetime('2023-02-15 00:00:00'), datetime('2023-02-15 00:00:00')),
('947c011e9973316e3260584729cdc07d', 'e2728b1e35a3f520714fb45ea4de8dea', 'b88b8d728bf93f3484d038c6ba764eff', 'Faculty', datetime('2023-03-01 00:00:00'), NULL, 1, 1.0, 120000.0, 'USD', 'Department Budget', datetime('2023-03-01 00:00:00'), datetime('2023-03-01 00:00:00')),
('3e76d1057380a8b892c52af45b7b3102', 'f820089da69e7b340950a0b19dfdae71', 'd5eac8d73d334895189b71a97b27d440', 'Research', datetime('2023-03-15 00:00:00'), datetime('2024-03-14 00:00:00'), 1, 0.5, 70000.0, 'USD', 'Research Grant ABC-123', datetime('2023-03-15 00:00:00'), datetime('2023-03-15 00:00:00')),
('f5b1c28bb306ad57b9857f2a14873d2b', '892100a3e3d72004c13969a74929b46d', 'c75a70e8ee46d1422695c0aa4c57545f', 'Adjunct', datetime('2023-04-01 00:00:00'), datetime('2023-12-31 00:00:00'), 0, 0.3, 40000.0, 'USD', 'Department Budget', datetime('2023-04-01 00:00:00'), datetime('2023-04-01 00:00:00')),
('f37ef25bb99d5c857c2573d0731ded8d', 'a73daa424458ce9edd13fc3e589e111b', '0662c6bb031e7ffb0435b7ac161d28c4', 'Visiting', datetime('2023-02-01 00:00:00'), datetime('2023-08-31 00:00:00'), 1, 1.0, 90000.0, 'USD', 'Exchange Program', datetime('2023-02-01 00:00:00'), datetime('2023-02-01 00:00:00'));

-- Compensation Plans (compensation_plans)
INSERT INTO compensation_plans (plan_id, plan_name, plan_type, effective_date, description, created_at, updated_at) VALUES
('d2980718fbc48960258e8fc4822ac25d', 'Engineering Salary Plan', 'Salary', datetime('2023-01-01 00:00:00'), 'Base salary plan for engineering roles', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('09d88f95eb9b77b4dd4ffd477322523a', 'Engineering Bonus Plan', 'Bonus', datetime('2023-01-01 00:00:00'), 'Annual performance bonus for engineering', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('266b68a11fe129238c8ad4b454f6a9c4', 'Executive Compensation', 'Salary', datetime('2023-01-01 00:00:00'), 'Base salary for executive positions', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0778eccb981bbbb49e9ccb3ddb9d3bab', 'Sales Commission Plan', 'Commission', datetime('2023-01-01 00:00:00'), 'Commission structure for sales roles', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4efa60d2c455e31b2f4ca637621b607d', 'Hourly Worker Plan', 'Hourly', datetime('2023-01-01 00:00:00'), 'Hourly wages for contract positions', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Scorecard Results (scorecard_results)
INSERT INTO scorecard_results (scorecard_id, worker_id, template_scorecard_id, period_start_date, period_end_date, total_score, status, reviewer_id, approver_id, approved_at, created_at, updated_at) VALUES
('eb97ce2c78c4cdb6aed09642d159067f', '54e9a7bd77269efeb66fbedbb60274fe', 'TPL_001', datetime('2023-01-01 00:00:00'), datetime('2023-06-30 23:59:59'), 4.2, 'Approved', 3, 2, datetime('2023-07-15 14:30:00'), datetime('2023-07-10 09:00:00'), datetime('2023-07-15 14:30:00')),
('e5e4553bd2e43a17020d8be2dbef4f32', 'e2728b1e35a3f520714fb45ea4de8dea', 'TPL_001', datetime('2023-01-01 00:00:00'), datetime('2023-06-30 23:59:59'), 3.8, 'Approved', 3, 1, datetime('2023-07-16 10:45:00'), datetime('2023-07-11 11:15:00'), datetime('2023-07-16 10:45:00')),
('aa46dae84e1b2763451a2bf401c4fb9e', 'f820089da69e7b340950a0b19dfdae71', 'TPL_001', datetime('2023-01-01 00:00:00'), datetime('2023-06-30 23:59:59'), 4.5, 'Approved', 2, 1, datetime('2023-07-14 16:20:00'), datetime('2023-07-10 13:30:00'), datetime('2023-07-14 16:20:00')),
('c5c678a4c0ea2b33a0d4d9f031936f19', '892100a3e3d72004c13969a74929b46d', 'TPL_001', datetime('2023-01-01 00:00:00'), datetime('2023-06-30 23:59:59'), 3.9, 'Submitted', 4, NULL, NULL, datetime('2023-07-12 15:45:00'), datetime('2023-07-12 15:45:00')),
('49d5e1a517e5bb3c28b4bae1e059e10a', 'a73daa424458ce9edd13fc3e589e111b', 'TPL_001', datetime('2023-01-01 00:00:00'), datetime('2023-06-30 23:59:59'), NULL, 'Draft', 4, NULL, NULL, datetime('2023-07-10 10:00:00'), datetime('2023-07-10 10:00:00')),
('b8f3d4e5c6a7b8c9d0e1f2a3b4c5d6e7', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'TPL_001', datetime('2023-07-01 00:00:00'), datetime('2023-12-31 23:59:59'), 4.1, 'Approved', 2, 1, datetime('2024-01-10 11:30:00'), datetime('2024-01-05 09:15:00'), datetime('2024-01-10 11:30:00')),
('f1e2d3c4b5a6978869504132e6f7a8b9', 'a1b2c3d4e5f6789012345678901234ab', 'TPL_001', datetime('2023-07-01 00:00:00'), datetime('2023-12-31 23:59:59'), 3.7, 'Approved', 3, 2, datetime('2024-01-12 14:45:00'), datetime('2024-01-08 10:30:00'), datetime('2024-01-12 14:45:00')),
('d7c8b9a0e1f2345678901234567890cd', 'b2c3d4e5f6a7890123456789012345bc', 'TPL_001', datetime('2024-01-01 00:00:00'), datetime('2024-06-30 23:59:59'), 4.3, 'Submitted', 4, NULL, NULL, datetime('2024-07-05 16:20:00'), datetime('2024-07-05 16:20:00')),
('a9b8c7d6e5f4321098765432109876ef', 'c3d4e5f6a7b8901234567890123456cd', 'TPL_001', datetime('2024-01-01 00:00:00'), datetime('2024-06-30 23:59:59'), NULL, 'Draft', 2, NULL, NULL, datetime('2024-07-01 08:00:00'), datetime('2024-07-01 08:00:00')),
('e6f5d4c3b2a1098765432109876543de', 'd4e5f6a7b8c9012345678901234567de', 'TPL_001', datetime('2024-01-01 00:00:00'), datetime('2024-06-30 23:59:59'), 4.6, 'Approved', 1, 2, datetime('2024-07-20 13:15:00'), datetime('2024-07-15 11:45:00'), datetime('2024-07-20 13:15:00'));

-- Scorecard Scores (scorecard_scores)
INSERT INTO scorecard_scores (score_id, scorecard_id, metric_name, score_value, max_score, weight, comments, created_at, updated_at) VALUES
('25fa4030ff1a018cecc480985d48ef62', 'eb97ce2c78c4cdb6aed09642d159067f', 'Technical Skills', 4.5, 5.0, 0.4, 'Exceptional technical knowledge and problem-solving', datetime('2023-07-10 09:00:00'), datetime('2023-07-10 09:00:00')),
('0b9d8465156e48b58fabc5d403f105ad', 'eb97ce2c78c4cdb6aed09642d159067f', 'Communication', 4.0, 5.0, 0.3, 'Effective communication with team and stakeholders', datetime('2023-07-10 09:00:00'), datetime('2023-07-10 09:00:00')),
('6fbf2930b122740508b3feadef0764a2', 'eb97ce2c78c4cdb6aed09642d159067f', 'Leadership', 3.8, 5.0, 0.3, 'Good mentorship of junior team members', datetime('2023-07-10 09:00:00'), datetime('2023-07-10 09:00:00')),
('dbe110f51174c3fa72861fb3d86374bf', 'e5e4553bd2e43a17020d8be2dbef4f32', 'Technical Skills', 4.2, 5.0, 0.4, 'Strong technical foundation and quick learner', datetime('2023-07-11 11:15:00'), datetime('2023-07-11 11:15:00')),
('6d7818c097e348f270aa0ef44b4f47fd', 'e5e4553bd2e43a17020d8be2dbef4f32', 'Communication', 3.5, 5.0, 0.3, 'Needs improvement in documentation and clarity', datetime('2023-07-11 11:15:00'), datetime('2023-07-11 11:15:00')),
('2cf010d7ed60285efe8d6741edf28d52', 'e5e4553bd2e43a17020d8be2dbef4f32', 'Teamwork', 3.6, 5.0, 0.3, 'Collaborates well with immediate team', datetime('2023-07-11 11:15:00'), datetime('2023-07-11 11:15:00')),
('fd3cb86a7dd8db0a9236e749d8dc86e9', 'aa46dae84e1b2763451a2bf401c4fb9e', 'Client Management', 4.8, 5.0, 0.5, 'Outstanding client relationship building', datetime('2023-07-10 13:30:00'), datetime('2023-07-10 13:30:00')),
('e4294e8a0ac37c9c8a976a1640202d89', 'aa46dae84e1b2763451a2bf401c4fb9e', 'Campaign Effectiveness', 4.2, 5.0, 0.5, 'Campaigns consistently exceed targets', datetime('2023-07-10 13:30:00'), datetime('2023-07-10 13:30:00')),
('a1b2c3d4e5f6789012345678901234a1', 'c5c678a4c0ea2b33a0d4d9f031936f19', 'Project Management', 4.1, 5.0, 0.4, 'Excellent project planning and execution', datetime('2023-07-12 15:45:00'), datetime('2023-07-12 15:45:00')),
('b2c3d4e5f6a7890123456789012345b2', 'c5c678a4c0ea2b33a0d4d9f031936f19', 'Innovation', 3.8, 5.0, 0.3, 'Creative solutions to complex problems', datetime('2023-07-12 15:45:00'), datetime('2023-07-12 15:45:00')),
('c3d4e5f6a7b8901234567890123456c3', 'c5c678a4c0ea2b33a0d4d9f031936f19', 'Quality Assurance', 3.7, 5.0, 0.3, 'Maintains high standards in deliverables', datetime('2023-07-12 15:45:00'), datetime('2023-07-12 15:45:00')),
('d4e5f6a7b8c9012345678901234567d4', '49d5e1a517e5bb3c28b4bae1e059e10a', 'Financial Analysis', 0.0, 5.0, 0.4, 'Draft - not yet evaluated', datetime('2023-07-10 10:00:00'), datetime('2023-07-10 10:00:00')),
('e5f6a7b8c9d0123456789012345678e5', '49d5e1a517e5bb3c28b4bae1e059e10a', 'Risk Assessment', 0.0, 5.0, 0.3, 'Draft - not yet evaluated', datetime('2023-07-10 10:00:00'), datetime('2023-07-10 10:00:00')),
('f6a7b8c9d0e1234567890123456789f6', '49d5e1a517e5bb3c28b4bae1e059e10a', 'Compliance', 0.0, 5.0, 0.3, 'Draft - not yet evaluated', datetime('2023-07-10 10:00:00'), datetime('2023-07-10 10:00:00')),
('a7b8c9d0e1f2345678901234567890a7', 'b8f3d4e5c6a7b8c9d0e1f2a3b4c5d6e7', 'Technical Skills', 4.3, 5.0, 0.4, 'Advanced programming and system design', datetime('2024-01-05 09:15:00'), datetime('2024-01-05 09:15:00')),
('b8c9d0e1f2a3456789012345678901b8', 'b8f3d4e5c6a7b8c9d0e1f2a3b4c5d6e7', 'Leadership', 3.9, 5.0, 0.3, 'Growing leadership capabilities', datetime('2024-01-05 09:15:00'), datetime('2024-01-05 09:15:00')),
('c9d0e1f2a3b4567890123456789012c9', 'b8f3d4e5c6a7b8c9d0e1f2a3b4c5d6e7', 'Problem Solving', 4.1, 5.0, 0.3, 'Innovative approach to technical challenges', datetime('2024-01-05 09:15:00'), datetime('2024-01-05 09:15:00')),
('d0e1f2a3b4c5678901234567890123d0', 'f1e2d3c4b5a6978869504132e6f7a8b9', 'Software Development', 3.8, 5.0, 0.4, 'Solid coding skills with room for growth', datetime('2024-01-08 10:30:00'), datetime('2024-01-08 10:30:00')),
('e1f2a3b4c5d6789012345678901234e1', 'f1e2d3c4b5a6978869504132e6f7a8b9', 'Code Review', 3.6, 5.0, 0.3, 'Thorough code reviews and feedback', datetime('2024-01-08 10:30:00'), datetime('2024-01-08 10:30:00')),
('f2a3b4c5d6e7890123456789012345f2', 'f1e2d3c4b5a6978869504132e6f7a8b9', 'Documentation', 3.7, 5.0, 0.3, 'Good documentation practices', datetime('2024-01-08 10:30:00'), datetime('2024-01-08 10:30:00')),
('a3b4c5d6e7f8901234567890123456a3', 'd7c8b9a0e1f2345678901234567890cd', 'Product Strategy', 4.5, 5.0, 0.4, 'Excellent strategic thinking and planning', datetime('2024-07-05 16:20:00'), datetime('2024-07-05 16:20:00')),
('b4c5d6e7f8a9012345678901234567b4', 'd7c8b9a0e1f2345678901234567890cd', 'Market Analysis', 4.2, 5.0, 0.3, 'Strong market research and insights', datetime('2024-07-05 16:20:00'), datetime('2024-07-05 16:20:00')),
('c5d6e7f8a9b0123456789012345678c5', 'd7c8b9a0e1f2345678901234567890cd', 'Stakeholder Management', 4.1, 5.0, 0.3, 'Effective stakeholder communication', datetime('2024-07-05 16:20:00'), datetime('2024-07-05 16:20:00')),
('d6e7f8a9b0c1234567890123456789d6', 'a9b8c7d6e5f4321098765432109876ef', 'Financial Modeling', 0.0, 5.0, 0.4, 'Draft - evaluation in progress', datetime('2024-07-01 08:00:00'), datetime('2024-07-01 08:00:00')),
('e7f8a9b0c1d2345678901234567890e7', 'a9b8c7d6e5f4321098765432109876ef', 'Budget Planning', 0.0, 5.0, 0.3, 'Draft - evaluation in progress', datetime('2024-07-01 08:00:00'), datetime('2024-07-01 08:00:00')),
('f8a9b0c1d2e3456789012345678901f8', 'a9b8c7d6e5f4321098765432109876ef', 'Cost Analysis', 0.0, 5.0, 0.3, 'Draft - evaluation in progress', datetime('2024-07-01 08:00:00'), datetime('2024-07-01 08:00:00')),
('a9b0c1d2e3f4567890123456789012a9', 'e6f5d4c3b2a1098765432109876543de', 'Strategic Planning', 4.8, 5.0, 0.4, 'Outstanding strategic vision and execution', datetime('2024-07-15 11:45:00'), datetime('2024-07-15 11:45:00')),
('b0c1d2e3f4a5678901234567890123b0', 'e6f5d4c3b2a1098765432109876543de', 'Team Leadership', 4.5, 5.0, 0.3, 'Exceptional team management skills', datetime('2024-07-15 11:45:00'), datetime('2024-07-15 11:45:00')),
('c1d2e3f4a5b6789012345678901234c1', 'e6f5d4c3b2a1098765432109876543de', 'Business Development', 4.5, 5.0, 0.3, 'Strong business growth initiatives', datetime('2024-07-15 11:45:00'), datetime('2024-07-15 11:45:00'));

-- Goals (goals)
INSERT INTO goals (goal_id, goal_name, description, created_at, updated_at) VALUES
('0a033e2b6d35a2170b94ee064af0f315', 'Technical Skills', 'Technical competency and execution', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('6af198280d23dc38b94a0f412192664e', 'Communication', 'Communication and collaboration', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('84732e9e31542291e464a72783d15ae4', 'Leadership', 'Leadership and mentorship', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Eligibility Rules (eligibility_rules)
INSERT INTO eligibility_rules (eligibility_rule_id, worker_id, rule_type, rule_name, description, created_at, updated_at) VALUES
('37d505de284506d90f856245e8452e16', '54e9a7bd77269efeb66fbedbb60274fe', 'default', 'Eligibility Rule', 'Eligibility Rule for 54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('fdbd81a5910322291f11e12fcb3dcd7e', '54e9a7bd77269efeb66fbedbb60274fe', 'profile', 'Profile Eligibility Rule', 'Profile Eligibility Rule for 54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Scorecard Goals Results (scorecard_goals_results)
INSERT INTO scorecard_goals_results (goals_result_id, scorecard_id, result_type, weighted_funding_percent, eligibility_rule_id, created_at, updated_at) VALUES
('f80315cde165653d5ba4db2000595723', 'eb97ce2c78c4cdb6aed09642d159067f', 'default', 84.0, '37d505de284506d90f856245e8452e16', datetime('2023-07-10 09:00:00'), datetime('2023-07-10 09:00:00')),
('1d39abfd9ca407f0337ce71881f343dc', 'eb97ce2c78c4cdb6aed09642d159067f', 'profile', 84.0, 'fdbd81a5910322291f11e12fcb3dcd7e', datetime('2023-07-10 09:00:00'), datetime('2023-07-10 09:00:00'));

-- Scorecard Goal Scores (scorecard_goal_scores)
INSERT INTO scorecard_goal_scores (perf_score_id, goals_result_id, goal_id, achievement, goal_weight, created_at, updated_at) VALUES
('f046ae48d20f070abc701f422cdf3c4d', 'f80315cde165653d5ba4db2000595723', '0a033e2b6d35a2170b94ee064af0f315', 4.5, 0.4, datetime('2023-07-10 09:00:00'), datetime('2023-07-10 09:00:00')),
('98a6f48fe96c81fe85dd63ec4183b2ac', 'f80315cde165653d5ba4db2000595723', '6af198280d23dc38b94a0f412192664e', 4.0, 0.3, datetime('2023-07-10 09:00:00'), datetime('2023-07-10 09:00:00')),
('c8e6054c00870d89b9fe709a8c0bfcea', 'f80315cde165653d5ba4db2000595723', '84732e9e31542291e464a72783d15ae4', 3.8, 0.3, datetime('2023-07-10 09:00:00'), datetime('2023-07-10 09:00:00')),
('d046ae48d20f070abc701f422cdf3c4d', '1d39abfd9ca407f0337ce71881f343dc', '0a033e2b6d35a2170b94ee064af0f315', 4.5, 0.4, datetime('2023-07-10 09:00:00'), datetime('2023-07-10 09:00:00')),
('88a6f48fe96c81fe85dd63ec4183b2ac', '1d39abfd9ca407f0337ce71881f343dc', '6af198280d23dc38b94a0f412192664e', 4.0, 0.3, datetime('2023-07-10 09:00:00'), datetime('2023-07-10 09:00:00')),
('b8e6054c00870d89b9fe709a8c0bfcea', '1d39abfd9ca407f0337ce71881f343dc', '84732e9e31542291e464a72783d15ae4', 3.8, 0.3, datetime('2023-07-10 09:00:00'), datetime('2023-07-10 09:00:00'));

-- Countries (countries)
INSERT INTO countries (country_id, country_code, alpha3_code, country_name, enabled_for_address_lookup, created_at, updated_at) VALUES
('4f9c2a1e7b8d44e2a1c0b7e6d5f4a301', 'US', 'USA', 'United States of America', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('7a1d3c5e9b0f4a2d8c6e1f3a5b7d9c02', 'CA', 'CAN', 'Canada', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e03', 'GB', 'GBR', 'United Kingdom', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a1b2c3d4e5f60718293a4b5c6d7e8f04', 'DE', 'DEU', 'Germany', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b2c3d4e5f60718293a4b5c6d7e8f9a05', 'FR', 'FRA', 'France', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c3d4e5f60718293a4b5c6d7e8f9a0b06', 'JP', 'JPN', 'Japan', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d4e5f60718293a4b5c6d7e8f9a0b1c07', 'AU', 'AUS', 'Australia', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e5f60718293a4b5c6d7e8f9a0b1c2d08', 'IT', 'ITA', 'Italy', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f60718293a4b5c6d7e8f9a0b1c2d3e09', 'ES', 'ESP', 'Spain', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0718293a4b5c6d7e8f9a0b1c2d3e4f0a', 'NL', 'NLD', 'Netherlands', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('18293a4b5c6d7e8f9a0b1c2d3e4f5070', 'CH', 'CHE', 'Switzerland', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('293a4b5c6d7e8f9a0b1c2d3e4f507180', 'SE', 'SWE', 'Sweden', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('3a4b5c6d7e8f9a0b1c2d3e4f50718290', 'NO', 'NOR', 'Norway', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4b5c6d7e8f9a0b1c2d3e4f50718293a0', 'DK', 'DNK', 'Denmark', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5c6d7e8f9a0b1c2d3e4f50718293a4b0', 'BR', 'BRA', 'Brazil', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('6d7e8f9a0b1c2d3e4f50718293a4b5c1', 'MX', 'MEX', 'Mexico', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('7e8f9a0b1c2d3e4f50718293a4b5c6d1', 'IN', 'IND', 'India', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8f9a0b1c2d3e4f50718293a4b5c6d7e1', 'CN', 'CHN', 'China', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9a0b1c2d3e4f50718293a4b5c6d7e8f1', 'KR', 'KOR', 'South Korea', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a0b1c2d3e4f50718293a4b5c6d7e8f91', 'SG', 'SGP', 'Singapore', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Address Component Types (address_component_types)
INSERT INTO address_component_types (type_id, type_code, descriptor, created_at, updated_at) VALUES
('a6c9b2e4f1d34a7c9e205b8d6f3a1c10', 'ADDR_LINE_1', 'Address Line 1', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b7d1c3f5a2e64b8d9f316c9e7a4b2d11', 'ADDR_LINE_2', 'Address Line 2', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c8e2d406b3f75c9ea0427d0f8b5c3e12', 'CITY', 'City', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d9f3e517c4086d0fb1538e10c96d4f13', 'STATE', 'State', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e0a4f628d5197e10c2649f21da7e5a14', 'PROVINCE', 'Province', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f1b5a739e62a8f21d375a032eb8f6b15', 'POSTAL_CODE', 'Postal Code', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0a6c9b2e4f1d34a7c9e205b8d6f3a116', 'COUNTY', 'County', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('1b7d1c3f5a2e64b8d9f316c9e7a4b217', 'PREFECTURE', 'Prefecture', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Address Components (address_components)
INSERT INTO address_components (component_id, country_id, component_name, component_type, address_configuration_format, web_service_alias, is_required, component_order, component_data_type, created_at, updated_at) VALUES
-- USA Address Components
('ADDRCOMP_USA_001', '4f9c2a1e7b8d44e2a1c0b7e6d5f4a301', 'Address Line 1', 'ADDR_LINE_1', 'DEFAULT_AREAS', 'ADDRESS_LINE_1', 1, 1, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_USA_002', '4f9c2a1e7b8d44e2a1c0b7e6d5f4a301', 'Address Line 2', 'ADDR_LINE_2', 'DEFAULT_AREAS', 'ADDRESS_LINE_2', 0, 2, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_USA_003', '4f9c2a1e7b8d44e2a1c0b7e6d5f4a301', 'City', 'CITY', 'DEFAULT_AREAS', 'CITY', 1, 3, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_USA_004', '4f9c2a1e7b8d44e2a1c0b7e6d5f4a301', 'State', 'STATE', 'DEFAULT_AREAS', 'STATE', 1, 4, 'DROPDOWN', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_USA_005', '4f9c2a1e7b8d44e2a1c0b7e6d5f4a301', 'ZIP Code', 'POSTAL_CODE', 'DEFAULT_AREAS', 'POSTAL_CODE', 1, 5, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_USA_REC_001', '4f9c2a1e7b8d44e2a1c0b7e6d5f4a301', 'Address Line 1', 'ADDR_LINE_1', 'RECRUITING_FORMAT', 'ADDRESS_LINE_1', 1, 1, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_USA_REC_002', '4f9c2a1e7b8d44e2a1c0b7e6d5f4a301', 'City', 'CITY', 'RECRUITING_FORMAT', 'CITY', 1, 2, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Canada Address Components
('ADDRCOMP_CAN_001', '7a1d3c5e9b0f4a2d8c6e1f3a5b7d9c02', 'Address Line 1', 'ADDR_LINE_1', 'DEFAULT_AREAS', 'ADDRESS_LINE_1', 1, 1, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_CAN_002', '7a1d3c5e9b0f4a2d8c6e1f3a5b7d9c02', 'Address Line 2', 'ADDR_LINE_2', 'DEFAULT_AREAS', 'ADDRESS_LINE_2', 0, 2, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_CAN_003', '7a1d3c5e9b0f4a2d8c6e1f3a5b7d9c02', 'City', 'CITY', 'DEFAULT_AREAS', 'CITY', 1, 3, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_CAN_004', '7a1d3c5e9b0f4a2d8c6e1f3a5b7d9c02', 'Province', 'PROVINCE', 'DEFAULT_AREAS', 'PROVINCE', 1, 4, 'DROPDOWN', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_CAN_005', '7a1d3c5e9b0f4a2d8c6e1f3a5b7d9c02', 'Postal Code', 'POSTAL_CODE', 'DEFAULT_AREAS', 'POSTAL_CODE', 1, 5, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_CAN_REC_001', '7a1d3c5e9b0f4a2d8c6e1f3a5b7d9c02', 'Address Line 1', 'ADDR_LINE_1', 'RECRUITING_FORMAT', 'ADDRESS_LINE_1', 1, 1, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_CAN_REC_002', '7a1d3c5e9b0f4a2d8c6e1f3a5b7d9c02', 'Postal Code', 'POSTAL_CODE', 'RECRUITING_FORMAT', 'POSTAL_CODE', 1, 2, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- UK Address Components
('ADDRCOMP_GBR_001', '1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e03', 'Address Line 1', 'ADDR_LINE_1', 'DEFAULT_AREAS', 'ADDRESS_LINE_1', 1, 1, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_GBR_002', '1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e03', 'Address Line 2', 'ADDR_LINE_2', 'DEFAULT_AREAS', 'ADDRESS_LINE_2', 0, 2, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_GBR_003', '1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e03', 'City', 'CITY', 'DEFAULT_AREAS', 'CITY', 1, 3, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_GBR_004', '1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e03', 'County', 'COUNTY', 'DEFAULT_AREAS', 'COUNTY', 0, 4, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_GBR_005', '1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e03', 'Postal Code', 'POSTAL_CODE', 'DEFAULT_AREAS', 'POSTAL_CODE', 1, 5, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Germany Address Components
('ADDRCOMP_DEU_001', 'a1b2c3d4e5f60718293a4b5c6d7e8f04', 'Address Line 1', 'ADDR_LINE_1', 'DEFAULT_AREAS', 'ADDRESS_LINE_1', 1, 1, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_DEU_002', 'a1b2c3d4e5f60718293a4b5c6d7e8f04', 'Address Line 2', 'ADDR_LINE_2', 'DEFAULT_AREAS', 'ADDRESS_LINE_2', 0, 2, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_DEU_003', 'a1b2c3d4e5f60718293a4b5c6d7e8f04', 'Postal Code', 'POSTAL_CODE', 'DEFAULT_AREAS', 'POSTAL_CODE', 1, 3, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_DEU_004', 'a1b2c3d4e5f60718293a4b5c6d7e8f04', 'City', 'CITY', 'DEFAULT_AREAS', 'CITY', 1, 4, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- France Address Components
('ADDRCOMP_FRA_001', 'b2c3d4e5f60718293a4b5c6d7e8f9a05', 'Address Line 1', 'ADDR_LINE_1', 'DEFAULT_AREAS', 'ADDRESS_LINE_1', 1, 1, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_FRA_002', 'b2c3d4e5f60718293a4b5c6d7e8f9a05', 'Address Line 2', 'ADDR_LINE_2', 'DEFAULT_AREAS', 'ADDRESS_LINE_2', 0, 2, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_FRA_003', 'b2c3d4e5f60718293a4b5c6d7e8f9a05', 'Postal Code', 'POSTAL_CODE', 'DEFAULT_AREAS', 'POSTAL_CODE', 1, 3, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_FRA_004', 'b2c3d4e5f60718293a4b5c6d7e8f9a05', 'City', 'CITY', 'DEFAULT_AREAS', 'CITY', 1, 4, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Japan Address Components
('ADDRCOMP_JPN_001', 'c3d4e5f60718293a4b5c6d7e8f9a0b06', 'Postal Code', 'POSTAL_CODE', 'DEFAULT_AREAS', 'POSTAL_CODE', 1, 1, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_JPN_002', 'c3d4e5f60718293a4b5c6d7e8f9a0b06', 'Prefecture', 'PREFECTURE', 'DEFAULT_AREAS', 'PREFECTURE', 1, 2, 'DROPDOWN', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_JPN_003', 'c3d4e5f60718293a4b5c6d7e8f9a0b06', 'City', 'CITY', 'DEFAULT_AREAS', 'CITY', 1, 3, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ADDRCOMP_JPN_004', 'c3d4e5f60718293a4b5c6d7e8f9a0b06', 'Street/Address', 'ADDR_LINE_1', 'DEFAULT_AREAS', 'ADDRESS_LINE_1', 1, 4, 'TEXT', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Name Component Types (name_component_types)
INSERT INTO name_component_types (type_id, type_code, descriptor, created_at, updated_at) VALUES
('0c9a52e8b5af4a0b9ffcb6a6d774a001', 'FIRST_NAME', 'First Name', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('1d7b6f6e1d1b4d2b8b7ab1a7c2c3b002', 'MIDDLE_NAME', 'Middle Name', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2e1c8c1a3a2d4f7c8a2f5f2d0d4a9003', 'LAST_NAME', 'Last Name', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('3f2d9d2b4b3e40ad9b3a6a3e1e5ba004', 'SECONDARY', 'Secondary', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Name Components (name_components)
INSERT INTO name_components (component_id, country_id, component_name, component_type, name_configuration_format, web_service_alias, component_order, is_required, show_display_only_on_preferred, label, max_length, created_at, updated_at) VALUES
-- USA Name Components
('NAMECOMP_USA_001', '4f9c2a1e7b8d44e2a1c0b7e6d5f4a301', 'First Name', 'FIRST_NAME', 'OTHER_FUNCTIONAL_AREAS', 'FIRST_NAME', 1, 1, 0, NULL, 50, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('NAMECOMP_USA_002', '4f9c2a1e7b8d44e2a1c0b7e6d5f4a301', 'Middle Name', 'MIDDLE_NAME', 'OTHER_FUNCTIONAL_AREAS', 'MIDDLE_NAME', 2, 0, 0, NULL, 50, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('NAMECOMP_USA_003', '4f9c2a1e7b8d44e2a1c0b7e6d5f4a301', 'Last Name', 'LAST_NAME', 'OTHER_FUNCTIONAL_AREAS', 'LAST_NAME', 3, 1, 0, NULL, 50, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('NAMECOMP_USA_REC_001', '4f9c2a1e7b8d44e2a1c0b7e6d5f4a301', 'First Name', 'FIRST_NAME', 'RECRUITING_FORMAT', 'FIRST_NAME', 1, 1, 0, NULL, 50, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('NAMECOMP_USA_REC_003', '4f9c2a1e7b8d44e2a1c0b7e6d5f4a301', 'Last Name', 'LAST_NAME', 'RECRUITING_FORMAT', 'LAST_NAME', 2, 1, 0, NULL, 50, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Canada Name Components
('NAMECOMP_CAN_001', '7a1d3c5e9b0f4a2d8c6e1f3a5b7d9c02', 'First Name', 'FIRST_NAME', 'OTHER_FUNCTIONAL_AREAS', 'FIRST_NAME', 1, 1, 0, NULL, 50, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('NAMECOMP_CAN_002', '7a1d3c5e9b0f4a2d8c6e1f3a5b7d9c02', 'Middle Name', 'MIDDLE_NAME', 'OTHER_FUNCTIONAL_AREAS', 'MIDDLE_NAME', 2, 0, 0, NULL, 50, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('NAMECOMP_CAN_003', '7a1d3c5e9b0f4a2d8c6e1f3a5b7d9c02', 'Last Name', 'LAST_NAME', 'OTHER_FUNCTIONAL_AREAS', 'LAST_NAME', 3, 1, 0, NULL, 50, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- UK Name Components
('NAMECOMP_GBR_001', '1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e03', 'First Name', 'FIRST_NAME', 'OTHER_FUNCTIONAL_AREAS', 'FIRST_NAME', 1, 1, 0, NULL, 50, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('NAMECOMP_GBR_002', '1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e03', 'Middle Name', 'MIDDLE_NAME', 'OTHER_FUNCTIONAL_AREAS', 'MIDDLE_NAME', 2, 0, 0, NULL, 50, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('NAMECOMP_GBR_003', '1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e03', 'Last Name', 'LAST_NAME', 'OTHER_FUNCTIONAL_AREAS', 'LAST_NAME', 3, 1, 0, NULL, 50, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Germany Name Components
('NAMECOMP_DEU_001', 'a1b2c3d4e5f60718293a4b5c6d7e8f04', 'First Name', 'FIRST_NAME', 'OTHER_FUNCTIONAL_AREAS', 'FIRST_NAME', 1, 1, 0, NULL, 50, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('NAMECOMP_DEU_002', 'a1b2c3d4e5f60718293a4b5c6d7e8f04', 'Last Name', 'LAST_NAME', 'OTHER_FUNCTIONAL_AREAS', 'LAST_NAME', 2, 1, 0, NULL, 50, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- France Name Components
('NAMECOMP_FRA_001', 'b2c3d4e5f60718293a4b5c6d7e8f9a05', 'First Name', 'FIRST_NAME', 'OTHER_FUNCTIONAL_AREAS', 'FIRST_NAME', 1, 1, 0, NULL, 50, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('NAMECOMP_FRA_002', 'b2c3d4e5f60718293a4b5c6d7e8f9a05', 'Middle Name', 'MIDDLE_NAME', 'OTHER_FUNCTIONAL_AREAS', 'MIDDLE_NAME', 2, 0, 0, NULL, 50, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('NAMECOMP_FRA_003', 'b2c3d4e5f60718293a4b5c6d7e8f9a05', 'Last Name', 'LAST_NAME', 'OTHER_FUNCTIONAL_AREAS', 'LAST_NAME', 3, 1, 0, NULL, 50, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Japan Name Components (Last name first)
('NAMECOMP_JPN_001', 'c3d4e5f60718293a4b5c6d7e8f9a0b06', 'Last Name', 'LAST_NAME', 'OTHER_FUNCTIONAL_AREAS', 'LAST_NAME', 1, 1, 0, NULL, 50, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('NAMECOMP_JPN_002', 'c3d4e5f60718293a4b5c6d7e8f9a0b06', 'First Name', 'FIRST_NAME', 'OTHER_FUNCTIONAL_AREAS', 'FIRST_NAME', 2, 1, 0, NULL, 50, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Expense entries (expense_entries)
INSERT INTO expense_entries (entry_id, worker_id, transaction_date, amount, currency_code, expense_type, description, status, created_at, updated_at)
VALUES
-- Worker 1 expenses
('f3070a341d7ad2adce3b800876d17f5a', '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-05-15 10:00:00'), 150.75, 'USD', 'Meals', 'Business lunch with clients - Steakhouse Downtown', 'Approved', datetime('2023-05-15 15:30:00'), datetime('2023-05-16 09:15:00')),
('5c0d438106031e2a57f5156cd9cec86f', '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-05-20 14:30:00'), 450.00, 'USD', 'Accommodation', 'Marriott Hotel - Conference stay for 2 nights', 'Approved', datetime('2023-05-21 08:45:00'), datetime('2023-05-22 11:20:00')),
('d44f1f9d7585c4c63548d098be2ccebb', '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-07-01 09:15:00'), 65.25, 'USD', 'Transportation', 'Uber - Taxi fare to client meeting', 'Pending', datetime('2023-07-01 18:30:00'), datetime('2023-07-01 18:30:00')),
('e81ce618ffdf6f51f077c7fb2d2abcd0', '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-08-15 12:00:00'), 89.50, 'USD', 'Meals', 'Olive Garden - Team dinner after project completion', 'Draft', datetime('2023-08-15 20:30:00'), datetime('2023-08-15 20:30:00')),
('e92084aff39a89b2eab5769d710ed7a7', '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-09-10 08:30:00'), 275.00, 'USD', 'Transportation', 'Delta Airlines - Flight to Boston office', 'Submitted', datetime('2023-09-10 18:45:00'), datetime('2023-09-10 18:45:00')),
-- Worker 2 expenses
('17ec837caad52a2bac4a58730d3802d0', 'e2728b1e35a3f520714fb45ea4de8dea', datetime('2023-06-10 08:00:00'), 899.99, 'USD', 'Equipment', 'Apple Store - MacBook Pro for development work', 'Approved', datetime('2023-06-10 16:45:00'), datetime('2023-06-12 14:20:00')),
('1c7ea2b087b72192f8def7b981bd5365', 'e2728b1e35a3f520714fb45ea4de8dea', datetime('2023-06-28 12:30:00'), 125.50, 'USD', 'Office Supplies', 'Staples - Paper, pens, notebooks for office', 'Draft', datetime('2023-06-28 17:00:00'), datetime('2023-06-28 17:00:00')),
('899e73c1ce4094e43092104b70634841', 'e2728b1e35a3f520714fb45ea4de8dea', datetime('2023-07-20 14:15:00'), 45.75, 'USD', 'Meals', 'Subway - Quick lunch during overtime', 'Approved', datetime('2023-07-20 19:30:00'), datetime('2023-07-21 10:15:00')),
('5d0d67ad6c61be5c07bc52906d7af10c', 'e2728b1e35a3f520714fb45ea4de8dea', datetime('2023-08-05 10:45:00'), 320.00, 'USD', 'Training', 'Udemy - Advanced React Development Course', 'Submitted', datetime('2023-08-05 16:20:00'), datetime('2023-08-05 16:20:00')),
-- Worker 3 expenses
('715fcf5c1258dad0dc199866f33e0381', 'f820089da69e7b340950a0b19dfdae71', datetime('2023-05-05 11:45:00'), 350.00, 'USD', 'Training', 'Coursera - Project Management Certification', 'Approved', datetime('2023-05-05 18:15:00'), datetime('2023-05-06 10:30:00')),
('da48fb86ebeca6b2ec61f6b4fed4518f', 'f820089da69e7b340950a0b19dfdae71', datetime('2023-06-19 13:30:00'), 85.75, 'USD', 'Meals', 'Red Lobster - Team lunch celebration', 'Rejected', datetime('2023-06-19 16:45:00'), datetime('2023-06-20 09:15:00')),
('065411eacf2b5f42f1097d22f7073c09', 'f820089da69e7b340950a0b19dfdae71', datetime('2023-07-02 10:00:00'), 225.50, 'USD', 'Transportation', 'American Airlines - Flight to regional office', 'Pending', datetime('2023-07-02 19:30:00'), datetime('2023-07-02 19:30:00')),
('99606340a2b73285b0f334d20eb35340', 'f820089da69e7b340950a0b19dfdae71', datetime('2023-08-12 16:30:00'), 156.25, 'USD', 'Accommodation', 'Holiday Inn - Overnight stay for client meeting', 'Draft', datetime('2023-08-12 22:15:00'), datetime('2023-08-12 22:15:00')),
-- Worker 4 expenses
('8c2cf28d1c73823c3f59ff896bc05b48', '892100a3e3d72004c13969a74929b46d', datetime('2023-06-12 09:30:00'), 72.99, 'USD', 'Meals', 'The Capital Grille - Client dinner meeting', 'Approved', datetime('2023-06-12 22:15:00'), datetime('2023-06-13 10:45:00')),
('24dd3ae15f1ba2f82261fc5e60235865', '892100a3e3d72004c13969a74929b46d', datetime('2023-06-26 15:45:00'), 499.95, 'USD', 'Equipment', 'Best Buy - 27-inch 4K Monitor for design work', 'Draft', datetime('2023-06-26 17:30:00'), datetime('2023-06-26 17:30:00')),
('78bcecf0ef0d9547305109c765b05b5a', '892100a3e3d72004c13969a74929b46d', datetime('2023-07-18 11:20:00'), 38.50, 'USD', 'Transportation', 'Lyft - Ride to airport for business trip', 'Approved', datetime('2023-07-18 15:45:00'), datetime('2023-07-19 09:30:00')),
('b9949660f251ca2e4d22ee60c8ff5892', '892100a3e3d72004c13969a74929b46d', datetime('2023-08-22 13:45:00'), 195.00, 'USD', 'Training', 'LinkedIn Learning - Advanced Analytics Course', 'Submitted', datetime('2023-08-22 18:20:00'), datetime('2023-08-22 18:20:00')),
-- Worker 5 expenses
('3a8c98f8f7200f53aded768c5fa3c06b', 'a73daa424458ce9edd13fc3e589e111b', datetime('2023-06-08 10:15:00'), 180.25, 'EUR', 'Accommodation', 'Hotel Adlon - Business trip to Berlin office', 'Approved', datetime('2023-06-09 09:30:00'), datetime('2023-06-10 11:15:00')),
('bafca39196821dead5130555737f65cf', 'a73daa424458ce9edd13fc3e589e111b', datetime('2023-06-09 12:30:00'), 45.50, 'EUR', 'Meals', 'Zur Letzten Instanz - Traditional German lunch', 'Approved', datetime('2023-06-09 19:45:00'), datetime('2023-06-10 11:15:00')),
('7c6bdfa833b5cf9bd8a54ab853e22762', 'a73daa424458ce9edd13fc3e589e111b', datetime('2023-06-10 08:00:00'), 120.75, 'EUR', 'Transportation', 'Berlin Taxi - Airport to hotel transfer', 'Approved', datetime('2023-06-10 09:30:00'), datetime('2023-06-10 11:15:00')),
('70fda0407bdbade0b8d089301db936dc', 'a73daa424458ce9edd13fc3e589e111b', datetime('2023-07-25 14:20:00'), 67.80, 'EUR', 'Meals', 'Café Einstein - Business breakfast meeting', 'Draft', datetime('2023-07-25 17:45:00'), datetime('2023-07-25 17:45:00')),
('69bf7251f65f02afe97ee6a8faadceb1', 'a73daa424458ce9edd13fc3e589e111b', datetime('2023-08-30 09:10:00'), 245.00, 'EUR', 'Equipment', 'MediaMarkt - Wireless presentation remote', 'Submitted', datetime('2023-08-30 14:30:00'), datetime('2023-08-30 14:30:00'));

-- Expense attachments (expense_attachments)
INSERT INTO expense_attachments (attachment_id, entry_id, file_name, file_path, file_size, file_type, uploaded_at, created_at, updated_at)
VALUES
('0b8f4f3908d5613b3f2efb5772007fbf', 'f3070a341d7ad2adce3b800876d17f5a', 'steakhouse_receipt.pdf', '/attachments/0b8f4f3908d5613b3f2efb5772007fbf_steakhouse_receipt.pdf', 245678, 'application/pdf', datetime('2023-05-15 15:25:00'), datetime('2023-05-15 15:25:00'), datetime('2023-05-15 15:25:00')),
('327f63ef587de3494e56867b3836a171', '5c0d438106031e2a57f5156cd9cec86f', 'marriott_invoice.pdf', '/attachments/327f63ef587de3494e56867b3836a171_marriott_invoice.pdf', 567890, 'application/pdf', datetime('2023-05-21 08:30:00'), datetime('2023-05-21 08:30:00'), datetime('2023-05-21 08:30:00')),
('8dce537fd243340157798f76acbfcd3c', '17ec837caad52a2bac4a58730d3802d0', 'macbook_receipt.pdf', '/attachments/8dce537fd243340157798f76acbfcd3c_macbook_receipt.pdf', 789012, 'application/pdf', datetime('2023-06-10 16:30:00'), datetime('2023-06-10 16:30:00'), datetime('2023-06-10 16:30:00')),
('cc3d5c14525a2bf4f4e9234d3826dd67', '715fcf5c1258dad0dc199866f33e0381', 'coursera_invoice.pdf', '/attachments/cc3d5c14525a2bf4f4e9234d3826dd67_coursera_invoice.pdf', 345678, 'application/pdf', datetime('2023-05-05 18:00:00'), datetime('2023-05-05 18:00:00'), datetime('2023-05-05 18:00:00')),
('7a55a2d5ec29bd4201d56ea372ce0be6', '8c2cf28d1c73823c3f59ff896bc05b48', 'capital_grille_receipt.jpg', '/attachments/7a55a2d5ec29bd4201d56ea372ce0be6_capital_grille_receipt.jpg', 156789, 'image/jpeg', datetime('2023-06-12 22:30:00'), datetime('2023-06-12 22:30:00'), datetime('2023-06-12 22:30:00')),
('5917f81db88984384c0335152eaab2c7', '3a8c98f8f7200f53aded768c5fa3c06b', 'hotel_adlon_invoice.pdf', '/attachments/5917f81db88984384c0335152eaab2c7_hotel_adlon_invoice.pdf', 423567, 'application/pdf', datetime('2023-06-09 10:15:00'), datetime('2023-06-09 10:15:00'), datetime('2023-06-09 10:15:00')),
('82e594871ca9c1cf039b602bc548aad1', 'e81ce618ffdf6f51f077c7fb2d2abcd0', 'olive_garden_receipt.jpg', '/attachments/82e594871ca9c1cf039b602bc548aad1_olive_garden_receipt.jpg', 198765, 'image/jpeg', datetime('2023-08-15 21:00:00'), datetime('2023-08-15 21:00:00'), datetime('2023-08-15 21:00:00')),
('d6477cafd7b51f3e1e1b14edaef93b75', 'e92084aff39a89b2eab5769d710ed7a7', 'delta_boarding_pass.pdf', '/attachments/d6477cafd7b51f3e1e1b14edaef93b75_delta_boarding_pass.pdf', 87654, 'application/pdf', datetime('2023-09-10 19:15:00'), datetime('2023-09-10 19:15:00'), datetime('2023-09-10 19:15:00')),
('83da99b7f489243fe8f6a24aac2a9450', '899e73c1ce4094e43092104b70634841', 'subway_receipt.jpg', '/attachments/83da99b7f489243fe8f6a24aac2a9450_subway_receipt.jpg', 45321, 'image/jpeg', datetime('2023-07-20 19:45:00'), datetime('2023-07-20 19:45:00'), datetime('2023-07-20 19:45:00')),
('aafd638194808814aa43d5ce2cb4ed24', '78bcecf0ef0d9547305109c765b05b5a', 'lyft_receipt.png', '/attachments/aafd638194808814aa43d5ce2cb4ed24_lyft_receipt.png', 123456, 'image/png', datetime('2023-07-18 16:00:00'), datetime('2023-07-18 16:00:00'), datetime('2023-07-18 16:00:00'));

-- Expense reports (expense_reports)
INSERT INTO expense_reports (report_id, worker_id, report_name, total_amount, currency_code, status, approver_id, submitted_at, approved_at, created_at, updated_at)
VALUES
('c5c9e3cc48e529ba4e092c73ccaca891', '54e9a7bd77269efeb66fbedbb60274fe', 'May Client Meeting Expenses', 600.75, 'USD', 'Approved', 1, datetime('2023-05-22 09:00:00'), datetime('2023-05-23 14:30:00'), datetime('2023-05-22 09:00:00'), datetime('2023-05-23 14:30:00')),
('78180f8e20c95246bd07a2dcf6a56a22', 'a73daa424458ce9edd13fc3e589e111b', 'Berlin Business Trip', 346.50, 'EUR', 'Approved', 4, datetime('2023-06-10 10:30:00'), datetime('2023-06-11 09:15:00'), datetime('2023-06-10 10:30:00'), datetime('2023-06-11 09:15:00')),
('0d00dadb8cd90b792bc022df5b1eee00', 'f820089da69e7b340950a0b19dfdae71', 'May Training & Team Lunch', 435.75, 'USD', 'Partially_Approved', 2, datetime('2023-06-20 11:15:00'), datetime('2023-06-21 16:45:00'), datetime('2023-06-20 11:15:00'), datetime('2023-06-21 16:45:00')),
('953ea744451bfda34938c0b1a3b3f73e', 'e2728b1e35a3f520714fb45ea4de8dea', 'Q2 Equipment & Training', 1365.49, 'USD', 'Submitted', NULL, datetime('2023-08-05 16:30:00'), NULL, datetime('2023-08-05 16:30:00'), datetime('2023-08-05 16:30:00')),
('afbc7bb069b3f30e7ecf541331783de1', '892100a3e3d72004c13969a74929b46d', 'July Business Development', 306.49, 'USD', 'Draft', NULL, NULL, NULL, datetime('2023-08-22 18:45:00'), datetime('2023-08-22 18:45:00')),
('7617cd230efd6e28531dabb9340824ac', '54e9a7bd77269efeb66fbedbb60274fe', 'Q3 Travel & Meals', 364.50, 'USD', 'Pending', NULL, datetime('2023-09-10 19:00:00'), NULL, datetime('2023-09-10 19:00:00'), datetime('2023-09-10 19:00:00'));

-- Expense report lines (expense_report_lines)
INSERT INTO expense_report_lines (line_id, report_id, entry_id, line_amount, line_order, created_at, updated_at)
VALUES
('a73724dba9405f7d8130793a316da01c', 'c5c9e3cc48e529ba4e092c73ccaca891', 'f3070a341d7ad2adce3b800876d17f5a', 150.75, 1, datetime('2023-05-22 09:00:00'), datetime('2023-05-22 09:00:00')),
('145d832ae069b12dcaa859b3a9c79864', 'c5c9e3cc48e529ba4e092c73ccaca891', '5c0d438106031e2a57f5156cd9cec86f', 450.00, 2, datetime('2023-05-22 09:00:00'), datetime('2023-05-22 09:00:00')),
('4b3a3346ce408624f218dbd4a46d1c0d', '78180f8e20c95246bd07a2dcf6a56a22', '3a8c98f8f7200f53aded768c5fa3c06b', 180.25, 1, datetime('2023-06-10 10:30:00'), datetime('2023-06-10 10:30:00')),
('bbe5f6e9082793775cc228f0442e019e', '78180f8e20c95246bd07a2dcf6a56a22', 'bafca39196821dead5130555737f65cf', 45.50, 2, datetime('2023-06-10 10:30:00'), datetime('2023-06-10 10:30:00')),
('36e62fe553d71122f50186ea61e09b62', '78180f8e20c95246bd07a2dcf6a56a22', '7c6bdfa833b5cf9bd8a54ab853e22762', 120.75, 3, datetime('2023-06-10 10:30:00'), datetime('2023-06-10 10:30:00')),
('af90b73df0081d4e01c2b518608c1b50', '0d00dadb8cd90b792bc022df5b1eee00', '715fcf5c1258dad0dc199866f33e0381', 350.00, 1, datetime('2023-06-20 11:15:00'), datetime('2023-06-20 11:15:00')),
('d7b5da1c7093cb3e8c98290bfb3e022b', '0d00dadb8cd90b792bc022df5b1eee00', 'da48fb86ebeca6b2ec61f6b4fed4518f', 85.75, 2, datetime('2023-06-20 11:15:00'), datetime('2023-06-20 11:15:00')),
('6ebaba77baed8badbe9f35e63c8e6ad7', '953ea744451bfda34938c0b1a3b3f73e', '17ec837caad52a2bac4a58730d3802d0', 899.99, 1, datetime('2023-08-05 16:30:00'), datetime('2023-08-05 16:30:00')),
('aed53233b1a5c309f3db85260eae505f', '953ea744451bfda34938c0b1a3b3f73e', '899e73c1ce4094e43092104b70634841', 45.75, 2, datetime('2023-08-05 16:30:00'), datetime('2023-08-05 16:30:00')),
('4521b1250f0c3a17c69529e7a7580484', '953ea744451bfda34938c0b1a3b3f73e', '5d0d67ad6c61be5c07bc52906d7af10c', 320.00, 3, datetime('2023-08-05 16:30:00'), datetime('2023-08-05 16:30:00')),
('a4c37f851a976d347f6f873f59fca61a', 'afbc7bb069b3f30e7ecf541331783de1', '8c2cf28d1c73823c3f59ff896bc05b48', 72.99, 1, datetime('2023-08-22 18:45:00'), datetime('2023-08-22 18:45:00')),
('0de8ed14c3b0e6e77351b3e5cb6672eb', 'afbc7bb069b3f30e7ecf541331783de1', '78bcecf0ef0d9547305109c765b05b5a', 38.50, 2, datetime('2023-08-22 18:45:00'), datetime('2023-08-22 18:45:00')),
('76d7a2d7e067513c796909e70a6a18f4', 'afbc7bb069b3f30e7ecf541331783de1', 'b9949660f251ca2e4d22ee60c8ff5892', 195.00, 3, datetime('2023-08-22 18:45:00'), datetime('2023-08-22 18:45:00')),
('8165824c7bc8f2ad87d3a72cf1c83084', '7617cd230efd6e28531dabb9340824ac', 'e81ce618ffdf6f51f077c7fb2d2abcd0', 89.50, 1, datetime('2023-09-10 19:00:00'), datetime('2023-09-10 19:00:00')),
('38aa9083d70f5c9dc39b6384e0923b08', '7617cd230efd6e28531dabb9340824ac', 'e92084aff39a89b2eab5769d710ed7a7', 275.00, 2, datetime('2023-09-10 19:00:00'), datetime('2023-09-10 19:00:00'));

-- Home Contact Information Changes (home_contact_information_changes)
INSERT INTO home_contact_information_changes (change_id, worker_id, change_type, old_value, new_value, effective_date, status, approver_id, approved_at, created_at, updated_at) VALUES
('a7db27605665db53c5f83962f508a8ee', '54e9a7bd77269efeb66fbedbb60274fe', 'Address', '123 Main St, Apt 4B, San Francisco, CA 94105', '789 Market St, Apt 12C, San Francisco, CA 94103', datetime('2023-08-01 00:00:00'), 'In Progress', NULL, NULL, datetime('2023-07-10 10:15:00'), datetime('2023-07-15 14:30:00')),
('feaf22d96e316c51b401498c515ff7d3', 'e2728b1e35a3f520714fb45ea4de8dea', 'Phone', '555-234-5678', '555-987-6543', datetime('2023-07-15 00:00:00'), 'Approved', 2, datetime('2023-07-10 11:45:00'), datetime('2023-07-05 13:20:00'), datetime('2023-07-10 11:45:00')),
('aa0c2a0908b2f6fb50ce08c4b11537a7', 'f820089da69e7b340950a0b19dfdae71', 'Email', 'robert.williams@techcorp.com', 'rob.williams@techcorp.com', datetime('2023-08-01 00:00:00'), 'Pending', NULL, NULL, datetime('2023-07-20 09:30:00'), datetime('2023-07-20 09:30:00')),
('8665c2feb59cfb9c0dd8c4ad473d1510', 'a73daa424458ce9edd13fc3e589e111b', 'Address', '202 Maple Ave, Chicago, IL 60601', '555 Lake Shore Dr, Chicago, IL 60611', datetime('2023-09-01 00:00:00'), 'Pending', NULL, NULL, datetime('2023-07-18 15:45:00'), datetime('2023-07-18 15:45:00')),
('5b2c739c7e285f51f9925c4ea009eb57', '892100a3e3d72004c13969a74929b46d', 'Phone', '555-456-7890', '555-456-0987', datetime('2023-07-25 00:00:00'), 'Rejected', 4, datetime('2023-07-22 16:30:00'), datetime('2023-07-20 14:15:00'), datetime('2023-07-22 16:30:00')),
('963f40931649aee540f7bbfbc693a187', '54e9a7bd77269efeb66fbedbb60274fe', 'Emergency Contact', 'Jane Smith - 555-123-9999', 'Jane Smith - 555-123-8888', datetime('2023-08-15 00:00:00'), 'Approved', 2, datetime('2023-08-10 09:15:00'), datetime('2023-08-05 14:20:00'), datetime('2023-08-10 09:15:00')),
('31b6bd005d0403ff4aecaceef5f7836e', 'e2728b1e35a3f520714fb45ea4de8dea', 'Address', '456 Market St, San Francisco, CA 94103', '789 Pine St, San Francisco, CA 94108', datetime('2023-09-01 00:00:00'), 'In Progress', NULL, NULL, datetime('2023-08-25 11:30:00'), datetime('2023-08-25 11:30:00')),
('fa5e90874dd5479b3b596c479b80ac55', 'f820089da69e7b340950a0b19dfdae71', 'Phone', '555-345-6789', '555-345-9876', datetime('2023-08-20 00:00:00'), 'Completed', 3, datetime('2023-08-18 16:45:00'), datetime('2023-08-15 10:00:00'), datetime('2023-08-18 16:45:00'));

-- Projects (projects)
INSERT INTO projects (project_id, project_name, project_status, start_date, end_date, project_manager_id, organization_id, description, created_at, updated_at) VALUES
('bf0ac930a0ebc6e4144d8b41edf12e2e', 'Website Redesign', 'Active', datetime('2023-03-01 00:00:00'), datetime('2023-08-31 00:00:00'), '54e9a7bd77269efeb66fbedbb60274fe', '72ca36d6192d02defdd7eb7c510b2ec7', 'Complete redesign of company website for better user experience', datetime('2023-02-15 09:30:00'), datetime('2023-02-15 09:30:00')),
('c6eca480ef581aa13a1bb5cc175f4a22', 'Mobile App Development', 'Active', datetime('2023-04-15 00:00:00'), datetime('2023-10-15 00:00:00'), '54e9a7bd77269efeb66fbedbb60274fe', '72ca36d6192d02defdd7eb7c510b2ec7', 'Develop mobile application for customer self-service', datetime('2023-04-01 14:00:00'), datetime('2023-04-01 14:00:00')),
('d0f1562be338d06f8fc98e6378ca42dd', 'Marketing Campaign Q2', 'Completed', datetime('2023-04-01 00:00:00'), datetime('2023-06-30 00:00:00'), 'f820089da69e7b340950a0b19dfdae71', '7fdf03ea0380e34565d7b179ef00995d', 'Q2 digital marketing campaign for new product launch', datetime('2023-03-15 10:45:00'), datetime('2023-07-05 15:30:00')),
('21966201187c3859c775133c1b71086c', 'Financial System Upgrade', 'Planning', datetime('2023-09-01 00:00:00'), datetime('2023-12-15 00:00:00'), 'a73daa424458ce9edd13fc3e589e111b', 'e0a5bce39e8a40306b4ffca8cb2a8396', 'Upgrade financial reporting system to latest version', datetime('2023-07-01 09:00:00'), datetime('2023-07-01 09:00:00')),
('b705fb86333d5e9aa3b7f8198b2a78a3', 'Product Roadmap 2024', 'Active', datetime('2023-07-01 00:00:00'), datetime('2023-11-30 00:00:00'), '892100a3e3d72004c13969a74929b46d', '0acbea14be08b33a92fed63bd57752e1', 'Strategic product planning for 2024 releases', datetime('2023-06-15 11:00:00'), datetime('2023-06-15 11:00:00'));

-- Project Roles (project_roles)
INSERT INTO project_roles (role_id, role_name, role_description, is_active, created_at, updated_at) VALUES
('e2e0b95210b7c04d9a24441951d221c2', 'Developer', 'Software developer working on project implementation', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8a032fa387aca94a53fc5856f84aa58b', 'Project Manager', 'Project manager responsible for project coordination and delivery', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('28e11b83516f331b3d3772a757d94095', 'Designer', 'UI/UX designer responsible for project design and user experience', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('62122e638b2e2261ab41b8d3fe3f7570', 'Business Analyst', 'Business analyst responsible for requirements gathering and analysis', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('7295570118b5fbec7e9e27132824768b', 'Quality Assurance', 'QA engineer responsible for testing and quality assurance', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('dac0e09ad97152abf41da0a7587d2b7f', 'Technical Lead', 'Technical lead responsible for technical architecture and guidance', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b6a50cf57b0f4ea9b629ba4b24e1c209', 'Consultant', 'External consultant providing specialized expertise', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Billing Statuses (billing_statuses)
INSERT INTO billing_statuses (status_id, status_name, status_description, is_billable, is_active, created_at, updated_at) VALUES
('dc84c8602669dba64d85eb6913139b09', 'Billable', 'Time that can be billed to client or project budget', 1, 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('643fceb96f70e6ee8db037bcc10597f3', 'Non-Billable', 'Time that cannot be billed to client (internal work, training, etc.)', 0, 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f386844e5f1a672cfd089f3dcb3695e1', 'Administrative', 'Administrative time (meetings, planning, documentation)', 0, 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('33cfa75064eec40aef69997d79eefc52', 'Training', 'Time spent on training and professional development', 0, 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('163677010d88a1c7caf044ef3786b5de', 'Research', 'Research and investigation time', 1, 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8ce51940cf8624701d5c311fb994b11f', 'Support', 'Customer support and maintenance activities', 1, 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Project Phases (project_phases)
INSERT INTO project_phases (phase_id, project_id, phase_name, phase_order, start_date, end_date, status, created_at, updated_at) VALUES
('03d74e89c2c73442ac5c1e557e08c3d7', 'bf0ac930a0ebc6e4144d8b41edf12e2e', 'Requirements Gathering', 1, datetime('2023-03-01 00:00:00'), datetime('2023-03-31 00:00:00'), 'Completed', datetime('2023-02-15 09:30:00'), datetime('2023-04-01 09:00:00')),
('f67a5c012458219c7ecb2a7359aa7c77', 'bf0ac930a0ebc6e4144d8b41edf12e2e', 'Design', 2, datetime('2023-04-01 00:00:00'), datetime('2023-05-15 00:00:00'), 'Completed', datetime('2023-02-15 09:30:00'), datetime('2023-05-16 10:15:00')),
('1b4ecdcf975d2c2da4f1eecf69f7f0dc', 'bf0ac930a0ebc6e4144d8b41edf12e2e', 'Development', 3, datetime('2023-05-16 00:00:00'), datetime('2023-07-31 00:00:00'), 'In_Progress', datetime('2023-02-15 09:30:00'), datetime('2023-05-16 10:15:00')),
('f9e3d015c8ac525649ab3e560cff091e', 'bf0ac930a0ebc6e4144d8b41edf12e2e', 'Testing', 4, datetime('2023-08-01 00:00:00'), datetime('2023-08-31 00:00:00'), 'Not_Started', datetime('2023-02-15 09:30:00'), datetime('2023-02-15 09:30:00')),
('fbcc230186ff86c8ebce05b35245ba9f', 'c6eca480ef581aa13a1bb5cc175f4a22', 'Planning', 1, datetime('2023-04-15 00:00:00'), datetime('2023-05-15 00:00:00'), 'Completed', datetime('2023-04-01 14:00:00'), datetime('2023-05-16 09:00:00')),
('e160cb2302a8d066b48a799b854e4e03', 'c6eca480ef581aa13a1bb5cc175f4a22', 'Development', 2, datetime('2023-05-16 00:00:00'), datetime('2023-09-15 00:00:00'), 'In_Progress', datetime('2023-04-01 14:00:00'), datetime('2023-05-16 09:00:00')),
('8b9a61b946a1b0a925532d34f24f324d', 'c6eca480ef581aa13a1bb5cc175f4a22', 'Testing and Launch', 3, datetime('2023-09-16 00:00:00'), datetime('2023-10-15 00:00:00'), 'Not_Started', datetime('2023-04-01 14:00:00'), datetime('2023-04-01 14:00:00'));

-- Project Tasks (project_tasks)
INSERT INTO project_tasks (task_id, project_id, phase_id, task_name, assigned_to, status, due_date, description, created_at, updated_at) VALUES
('ba65f27622c5124700cd2dfac21b62b9', 'bf0ac930a0ebc6e4144d8b41edf12e2e', '03d74e89c2c73442ac5c1e557e08c3d7', 'Stakeholder Interviews', 'f820089da69e7b340950a0b19dfdae71', 'Completed', datetime('2023-03-15 00:00:00'), 'Conduct interviews with key stakeholders to gather requirements', datetime('2023-02-15 09:30:00'), datetime('2023-03-16 14:00:00')),
('49ffe36d5f435b49d8ccc6774ee51235', 'bf0ac930a0ebc6e4144d8b41edf12e2e', '03d74e89c2c73442ac5c1e557e08c3d7', 'Competitor Analysis', 'e2728b1e35a3f520714fb45ea4de8dea', 'Completed', datetime('2023-03-25 00:00:00'), 'Research and document competitor websites', datetime('2023-02-15 09:30:00'), datetime('2023-03-23 16:30:00')),
('c071cd9739e8fc17475ebf0cd2f37ec3', 'bf0ac930a0ebc6e4144d8b41edf12e2e', 'f67a5c012458219c7ecb2a7359aa7c77', 'Create Wireframes', 'e2728b1e35a3f520714fb45ea4de8dea', 'Completed', datetime('2023-04-30 00:00:00'), 'Develop wireframes for key pages', datetime('2023-04-01 09:00:00'), datetime('2023-04-28 15:45:00')),
('fb8041e4703a827b4cdf44b59df8f8c0', 'bf0ac930a0ebc6e4144d8b41edf12e2e', '1b4ecdcf975d2c2da4f1eecf69f7f0dc', 'Frontend Development', 'e2728b1e35a3f520714fb45ea4de8dea', 'In_Progress', datetime('2023-06-30 00:00:00'), 'Implement frontend components and responsive design', datetime('2023-05-16 10:15:00'), datetime('2023-05-16 10:15:00')),
('4a8345e181efcb0d7404070f7309fa86', 'bf0ac930a0ebc6e4144d8b41edf12e2e', '1b4ecdcf975d2c2da4f1eecf69f7f0dc', 'Backend Development', '54e9a7bd77269efeb66fbedbb60274fe', 'Not_Started', datetime('2023-07-31 00:00:00'), 'Implement backend APIs and database integration', datetime('2023-05-16 10:15:00'), datetime('2023-05-16 10:15:00')),
('c734d38944b9d0c270ea6477ff331ff3', 'c6eca480ef581aa13a1bb5cc175f4a22', 'fbcc230186ff86c8ebce05b35245ba9f', 'Define App Requirements', '892100a3e3d72004c13969a74929b46d', 'Completed', datetime('2023-04-30 00:00:00'), 'Document app requirements and user stories', datetime('2023-04-01 14:00:00'), datetime('2023-04-29 17:00:00')),
('12756b07e2cac30746495bf89aa21a05', 'c6eca480ef581aa13a1bb5cc175f4a22', 'e160cb2302a8d066b48a799b854e4e03', 'UI Design', 'f820089da69e7b340950a0b19dfdae71', 'Completed', datetime('2023-06-15 00:00:00'), 'Design UI for mobile app screens', datetime('2023-05-16 09:00:00'), datetime('2023-06-14 16:45:00')),
('882c4f2244ad0c2a4d50be17da4f3829', 'c6eca480ef581aa13a1bb5cc175f4a22', 'e160cb2302a8d066b48a799b854e4e03', 'iOS Development', '54e9a7bd77269efeb66fbedbb60274fe', 'In_Progress', datetime('2023-08-15 00:00:00'), 'Develop app for iOS platform', datetime('2023-06-16 09:00:00'), datetime('2023-06-16 09:00:00')),
('589952822e6ecc003c2de81af14703fd', 'c6eca480ef581aa13a1bb5cc175f4a22', 'e160cb2302a8d066b48a799b854e4e03', 'Android Development', 'e2728b1e35a3f520714fb45ea4de8dea', 'In_Progress', datetime('2023-08-15 00:00:00'), 'Develop app for Android platform', datetime('2023-06-16 09:00:00'), datetime('2023-06-16 09:00:00'));

-- Time Tracking Entries (time_entries)
INSERT INTO time_entries (entry_id, worker_id, date, hours_worked, project_id, description, clock_event_id, time_transaction_id, created_at, updated_at) VALUES
('3795d6e315dab31d4d7af793c5e705a4', '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-07-03 00:00:00'), 6.5, 'bf0ac930a0ebc6e4144d8b41edf12e2e', 'Backend development and API integration', NULL, NULL, datetime('2023-07-03 17:00:00'), datetime('2023-07-03 17:00:00')),
('f82e7a0d2ec0d94d3c050580e430a7c0', '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-07-03 00:00:00'), 1.5, 'c6eca480ef581aa13a1bb5cc175f4a22', 'iOS development planning', NULL, NULL, datetime('2023-07-03 17:00:00'), datetime('2023-07-03 17:00:00')),
('801baaf86e02c055fd9eed161927a80d', 'e2728b1e35a3f520714fb45ea4de8dea', datetime('2023-07-03 00:00:00'), 8.0, 'bf0ac930a0ebc6e4144d8b41edf12e2e', 'Frontend development - responsive layouts', NULL, NULL, datetime('2023-07-03 16:45:00'), datetime('2023-07-03 16:45:00')),
('9ba651e3a6f0622190ae962e1a42d2cf', 'f820089da69e7b340950a0b19dfdae71', datetime('2023-07-03 00:00:00'), 4.0, 'c6eca480ef581aa13a1bb5cc175f4a22', 'UI design refinements', NULL, NULL, datetime('2023-07-03 16:30:00'), datetime('2023-07-03 16:30:00')),
('61ab068f099f9d64ef613aaf8912a3df', 'f820089da69e7b340950a0b19dfdae71', datetime('2023-07-03 00:00:00'), 4.0, 'd0f1562be338d06f8fc98e6378ca42dd', 'Campaign performance analysis', NULL, NULL, datetime('2023-07-03 16:30:00'), datetime('2023-07-03 16:30:00')),
('e04cbb22eec6c3e9a9b06c618195a36c', '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-07-04 00:00:00'), 7.5, 'bf0ac930a0ebc6e4144d8b41edf12e2e', 'Backend API implementation', NULL, NULL, datetime('2023-07-04 17:15:00'), datetime('2023-07-04 17:15:00')),
('1b29e2d34f562d6e665c33b787c49ab0', 'e2728b1e35a3f520714fb45ea4de8dea', datetime('2023-07-04 00:00:00'), 6.0, 'bf0ac930a0ebc6e4144d8b41edf12e2e', 'Frontend component development', NULL, '2107d9f0872a7e680ed37132d5c90c9d', datetime('2023-07-04 16:00:00'), datetime('2023-07-04 16:00:00')),
('fce36e0cc6e971cdd2f0e19f72623272', 'e2728b1e35a3f520714fb45ea4de8dea', datetime('2023-07-04 00:00:00'), 2.0, 'c6eca480ef581aa13a1bb5cc175f4a22', 'Android development planning', NULL, 'e367b648c42e09df4da4fec79f402212', datetime('2023-07-04 16:00:00'), datetime('2023-07-04 16:00:00'));

-- Project Time Transactions (project_time_transactions)
INSERT INTO project_time_transactions (transaction_id, project_id, worker_id, task_id, transaction_date, hours_worked, description, project_role_id, billing_status_id, standard_cost_rate, rate_to_bill, include_cost, created_at, updated_at) VALUES
('2107d9f0872a7e680ed37132d5c90c9d', 'bf0ac930a0ebc6e4144d8b41edf12e2e', 'e2728b1e35a3f520714fb45ea4de8dea', 'fb8041e4703a827b4cdf44b59df8f8c0', datetime('2023-07-04 00:00:00'), 6.0, 'Frontend component development work', 'e2e0b95210b7c04d9a24441951d221c2', 'dc84c8602669dba64d85eb6913139b09', 75.00, 100.00, 1, datetime('2023-07-04 16:00:00'), datetime('2023-07-04 16:00:00')),
('6a5eec3b7bc28b3a9dce187140fd00f0', 'bf0ac930a0ebc6e4144d8b41edf12e2e', '54e9a7bd77269efeb66fbedbb60274fe', '4a8345e181efcb0d7404070f7309fa86', datetime('2023-07-04 00:00:00'), 7.5, 'Backend API implementation work', 'e2e0b95210b7c04d9a24441951d221c2', 'dc84c8602669dba64d85eb6913139b09', 85.00, 120.00, 1, datetime('2023-07-04 17:15:00'), datetime('2023-07-04 17:15:00')),
('a3106e170f8126a8da662ea82c207c19', 'bf0ac930a0ebc6e4144d8b41edf12e2e', 'e2728b1e35a3f520714fb45ea4de8dea', 'fb8041e4703a827b4cdf44b59df8f8c0', datetime('2023-07-03 00:00:00'), 8.0, 'Responsive layouts implementation', 'e2e0b95210b7c04d9a24441951d221c2', 'dc84c8602669dba64d85eb6913139b09', 75.00, 100.00, 1, datetime('2023-07-03 16:45:00'), datetime('2023-07-03 16:45:00')),
('e367b648c42e09df4da4fec79f402212', 'c6eca480ef581aa13a1bb5cc175f4a22', 'e2728b1e35a3f520714fb45ea4de8dea', '589952822e6ecc003c2de81af14703fd', datetime('2023-07-04 00:00:00'), 2.0, 'Initial Android implementation planning', 'e2e0b95210b7c04d9a24441951d221c2', '643fceb96f70e6ee8db037bcc10597f3', 75.00, 0.00, 0, datetime('2023-07-04 16:00:00'), datetime('2023-07-04 16:00:00')),
('b903452cfdf335e8123f7ab639038486', 'c6eca480ef581aa13a1bb5cc175f4a22', '54e9a7bd77269efeb66fbedbb60274fe', '882c4f2244ad0c2a4d50be17da4f3829', datetime('2023-07-03 00:00:00'), 1.5, 'iOS development planning meeting', '8a032fa387aca94a53fc5856f84aa58b', 'f386844e5f1a672cfd089f3dcb3695e1', 95.00, 0.00, 0, datetime('2023-07-03 17:00:00'), datetime('2023-07-03 17:00:00')),
('d1b440abc5e268ea4a2613b0bd0634b9', 'c6eca480ef581aa13a1bb5cc175f4a22', 'f820089da69e7b340950a0b19dfdae71', '12756b07e2cac30746495bf89aa21a05', datetime('2023-07-03 00:00:00'), 4.0, 'UI design refinements for mobile app', '28e11b83516f331b3d3772a757d94095', 'dc84c8602669dba64d85eb6913139b09', 80.00, 110.00, 1, datetime('2023-07-03 16:30:00'), datetime('2023-07-03 16:30:00'));

-- Candidates (candidates)
INSERT INTO candidates (candidate_id, first_name, last_name, email, phone, status, applied_position_id, applied_date, created_at, updated_at) VALUES
('9f5de29863f7a6b36deeac6a508be736', 'David', 'Lee', 'david.lee@example.com', '555-111-3333', 'Applied', 'cb2f80bf1be2008af759e47c893f45f5', datetime('2023-07-01 00:00:00'), datetime('2023-07-01 00:00:00'), datetime('2023-07-01 00:00:00')),
('1916c9cf4064ad9321e070d059dc83e1', 'Maria', 'Garcia', 'maria.garcia@example.com', '555-222-3333', 'Screening', '09b210049c3ea6a419089ac6f8aeee44', datetime('2023-06-15 00:00:00'), datetime('2023-06-15 00:00:00'), datetime('2023-06-18 09:30:00')),
('0501f47f59c654030f1221ba297d96b9', 'James', 'Wilson', 'james.wilson@example.com', '555-333-3333', 'Interviewing', '13c6e10ea3b15c146c757f1901ed807a', datetime('2023-06-10 00:00:00'), datetime('2023-06-10 00:00:00'), datetime('2023-06-25 14:00:00')),
('65e5b3397c92b76be81f8662930cc656', 'Fatima', 'Ahmed', 'fatima.ahmed@example.com', '555-444-3333', 'Offer', '9e4b67e127e5e5153d962767d7e99378', datetime('2023-05-20 00:00:00'), datetime('2023-05-20 00:00:00'), datetime('2023-07-01 10:30:00')),
('b9f8a6a38307666b409ce7d7ffa6767c', 'Wei', 'Zhang', 'wei.zhang@example.com', '555-555-3333', 'Rejected', 'fa9fd18db3bd8e2d24680e020f7af964', datetime('2023-06-01 00:00:00'), datetime('2023-06-01 00:00:00'), datetime('2023-06-28 16:45:00'));

-- Interviews (interviews) - Workday Recruiting v4 API format
-- Note: JSON fields stored as TEXT, using properly escaped JSON strings
INSERT INTO interviews (interview_id, candidate_id, position_id, interviewer_id, interview_date, interview_type, status, location, notes, job_application_id, job_application_data, job_requisition_id, job_requisition_data, interview_statuses, overall_comment, overall_rating, has_competencies_questionnaires, workers_pending_feedback, interviewers_data, give_interview_feedback_link, created_at, updated_at) VALUES
('eda5c7ec2e3bb747d6661083d7773b5e', '0501f47f59c654030f1221ba297d96b9', '13c6e10ea3b15c146c757f1901ed807a', '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-06-20 14:00:00'), 'Video', 'Completed', 'Zoom Meeting', 'Technical interview for senior engineering role', 'f2cb2c15d00d8d84e164be018225f2bc', '{"id":"f2cb2c15d00d8d84e164be018225f2bc","descriptor":"Job Application for James Wilson","numberOfJobs":"1","yearsInCurrentJob":"3","totalYearsExperience":"7"}', '680f30e66906050a69bb311ce5a13e9e', '{"id":"680f30e66906050a69bb311ce5a13e9e","descriptor":"Senior Software Engineer, TechCorp","hiringManager":{"id":"54e9a7bd77269efeb66fbedbb60274fe","descriptor":"John Smith"}}', '[{"id":"COMPLETED","descriptor":"Completed","href":null}]', 'Strong technical skills, especially in system design. Could improve communication of complex concepts.', '4', 1, NULL, '[{"id":"54e9a7bd77269efeb66fbedbb60274fe","descriptor":"John Smith"}]', '/recruiting/v4/interviews/eda5c7ec2e3bb747d6661083d7773b5e/feedback', datetime('2023-06-15 10:00:00'), datetime('2023-06-20 15:15:00')),
('d94bb43ddaea3ac943c3b9bf7592096c', '0501f47f59c654030f1221ba297d96b9', '13c6e10ea3b15c146c757f1901ed807a', 'e2728b1e35a3f520714fb45ea4de8dea', datetime('2023-06-25 11:00:00'), 'Video', 'Completed', 'Zoom Meeting', 'Follow-up technical assessment', 'f2cb2c15d00d8d84e164be018225f2bc', '{"id":"f2cb2c15d00d8d84e164be018225f2bc","descriptor":"Job Application for James Wilson","numberOfJobs":"1","yearsInCurrentJob":"3","totalYearsExperience":"7"}', '680f30e66906050a69bb311ce5a13e9e', '{"id":"680f30e66906050a69bb311ce5a13e9e","descriptor":"Senior Software Engineer, TechCorp","hiringManager":{"id":"54e9a7bd77269efeb66fbedbb60274fe","descriptor":"John Smith"}}', '[{"id":"COMPLETED","descriptor":"Completed","href":null}]', 'Good coding skills but struggled with some algorithm questions. Cultural fit seems positive.', '3', 1, NULL, '[{"id":"e2728b1e35a3f520714fb45ea4de8dea","descriptor":"Sarah Johnson"}]', '/recruiting/v4/interviews/d94bb43ddaea3ac943c3b9bf7592096c/feedback', datetime('2023-06-20 15:30:00'), datetime('2023-06-25 12:15:00')),
('811c3e312dd5eefb0a6680c37622fb47', '1916c9cf4064ad9321e070d059dc83e1', '09b210049c3ea6a419089ac6f8aeee44', 'f820089da69e7b340950a0b19dfdae71', datetime('2023-06-18 09:00:00'), 'Phone', 'Completed', NULL, 'Initial screening call with marketing candidate', 'ecf45c82f3510640be7826780d7f837c', '{"id":"ecf45c82f3510640be7826780d7f837c","descriptor":"Job Application for Maria Garcia","numberOfJobs":"2","yearsInCurrentJob":"2","totalYearsExperience":"5"}', '0e72dabc1b848cfc13175d15d2126b23', '{"id":"0e72dabc1b848cfc13175d15d2126b23","descriptor":"Marketing Manager, TechCorp","hiringManager":{"id":"f820089da69e7b340950a0b19dfdae71","descriptor":"Robert Williams"}}', '[{"id":"COMPLETED","descriptor":"Completed","href":null}]', 'Excellent communication skills and relevant marketing experience. Good cultural fit.', '4', 0, NULL, '[{"id":"f820089da69e7b340950a0b19dfdae71","descriptor":"Robert Williams"}]', '/recruiting/v4/interviews/811c3e312dd5eefb0a6680c37622fb47/feedback', datetime('2023-06-16 11:00:00'), datetime('2023-06-18 09:45:00')),
('90c271b1c739003ad8919ed17e056dcd', '65e5b3397c92b76be81f8662930cc656', '9e4b67e127e5e5153d962767d7e99378', '892100a3e3d72004c13969a74929b46d', datetime('2023-06-05 15:30:00'), 'In_Person', 'Completed', 'New York Office, Room 300', 'Final interview with product team', '7f350962396dc106a803a9c24e8c8841', '{"id":"7f350962396dc106a803a9c24e8c8841","descriptor":"Job Application for Fatima Ahmed","numberOfJobs":"1","yearsInCurrentJob":"4","totalYearsExperience":"8"}', 'acc4627a395148b8cfd96dd120573467', '{"id":"acc4627a395148b8cfd96dd120573467","descriptor":"Product Manager, Acme Corp","hiringManager":{"id":"892100a3e3d72004c13969a74929b46d","descriptor":"Lisa Chen"}}', '[{"id":"COMPLETED","descriptor":"Completed","href":null}]', 'Exceptional product management experience and vision. Excellent cultural fit.', '5', 1, NULL, '[{"id":"892100a3e3d72004c13969a74929b46d","descriptor":"Lisa Chen"}]', '/recruiting/v4/interviews/90c271b1c739003ad8919ed17e056dcd/feedback', datetime('2023-05-25 14:00:00'), datetime('2023-06-05 16:45:00')),
('00d1741e8d3fefadca76a1f16db4046f', 'b9f8a6a38307666b409ce7d7ffa6767c', 'fa9fd18db3bd8e2d24680e020f7af964', '892100a3e3d72004c13969a74929b46d', datetime('2023-06-15 10:00:00'), 'Video', 'No_Show', 'Google Meet', 'Candidate did not attend the scheduled interview', '68ee4b55f91f4ec433820ffd0de1e65e', '{"id":"68ee4b55f91f4ec433820ffd0de1e65e","descriptor":"Job Application for Wei Zhang","numberOfJobs":"1","yearsInCurrentJob":"1","totalYearsExperience":"3"}', '1f9443af1bd5ea139d2fc6e77755f081', '{"id":"1f9443af1bd5ea139d2fc6e77755f081","descriptor":"Software Engineer, Acme Corp","hiringManager":{"id":"892100a3e3d72004c13969a74929b46d","descriptor":"Lisa Chen"}}', '[{"id":"NOT_SCHEDULED","descriptor":"No_Show","href":null}]', 'Candidate did not attend the scheduled interview', NULL, 0, NULL, '[{"id":"892100a3e3d72004c13969a74929b46d","descriptor":"Lisa Chen"}]', '/recruiting/v4/interviews/00d1741e8d3fefadca76a1f16db4046f/feedback', datetime('2023-06-10 09:00:00'), datetime('2023-06-15 10:30:00')),
('e7d373042f9fc23083af965f2df4c5db', '9f5de29863f7a6b36deeac6a508be736', 'cb2f80bf1be2008af759e47c893f45f5', '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-07-05 14:00:00'), 'Video', 'Scheduled', 'Zoom Meeting', 'Upcoming technical interview', 'c48b2d04870957c81fc0793e94c540d8', '{"id":"c48b2d04870957c81fc0793e94c540d8","descriptor":"Job Application for David Lee","numberOfJobs":"1","yearsInCurrentJob":"2","totalYearsExperience":"4"}', 'c35426d9334a7f7c76401bd5a6af4dee', '{"id":"c35426d9334a7f7c76401bd5a6af4dee","descriptor":"Software Engineer, TechCorp","hiringManager":{"id":"54e9a7bd77269efeb66fbedbb60274fe","descriptor":"John Smith"}}', '[{"id":"SCHEDULED","descriptor":"Scheduled","href":null}]', NULL, NULL, 0, '[{"id":"54e9a7bd77269efeb66fbedbb60274fe","descriptor":"John Smith"}]', '[{"id":"54e9a7bd77269efeb66fbedbb60274fe","descriptor":"John Smith"}]', '/recruiting/v4/interviews/e7d373042f9fc23083af965f2df4c5db/feedback', datetime('2023-07-01 10:00:00'), datetime('2023-07-01 10:00:00')),
('a7d2f7ca514a9cef70f668ad3d40863b', '1916c9cf4064ad9321e070d059dc83e1', '09b210049c3ea6a419089ac6f8aeee44', 'f820089da69e7b340950a0b19dfdae71', datetime('2023-07-10 10:00:00'), 'Video', 'Pending', 'Zoom Meeting', 'Awaiting feedback submission', 'ecf45c82f3510640be7826780d7f837c', '{"id":"ecf45c82f3510640be7826780d7f837c","descriptor":"Job Application for Maria Garcia","numberOfJobs":"2","yearsInCurrentJob":"2","totalYearsExperience":"5"}', '0e72dabc1b848cfc13175d15d2126b23', '{"id":"0e72dabc1b848cfc13175d15d2126b23","descriptor":"Marketing Manager, TechCorp","hiringManager":{"id":"f820089da69e7b340950a0b19dfdae71","descriptor":"Robert Williams"}}', '[{"id":"PENDING_FEEDBACK","descriptor":"Pending","href":null}]', NULL, NULL, 0, '[{"id":"f820089da69e7b340950a0b19dfdae71","descriptor":"Robert Williams"}]', '[{"id":"f820089da69e7b340950a0b19dfdae71","descriptor":"Robert Williams"}]', '/recruiting/v4/interviews/a7d2f7ca514a9cef70f668ad3d40863b/feedback', datetime('2023-07-08 09:00:00'), datetime('2023-07-08 09:00:00'));

-- Reference ID Mappings (reference_id_mappings)
-- Complete Reference ID Mappings using entityType=REFERENCE_CODE convention
-- Maps reference IDs to Workday IDs for lookup support
INSERT INTO reference_id_mappings (wid, reference_code, descriptor, entity_type, created_at, updated_at) VALUES
('3b6121e8f9804d6ab0065ebe212fc0fe', 'eventType=Check_In', 'Check In', 'time_clock_event_type', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a5b65f69843a456f800ae8277d1b95a1', 'eventType=Check_Out', 'Check Out', 'time_clock_event_type', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f9a26196497a4ebb9899b6af9b79eb57', 'eventType=Meal', 'Meal', 'time_clock_event_type', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('cc5c9953e04047ada67fc848db5365ee', 'eventType=Break', 'Break', 'time_clock_event_type', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Academic Item Items
-- Address Item Items
-- Appointment Item Items
-- Attendance Item Items
-- Badge Item Items
-- Balance Item Items
-- Billing Item Items
-- Bucket Item Items
-- Business Process Items
-- Candidate Items
-- Certification Item Items
-- Change Item Items
-- Clock Item Items
-- Compensation Item Items
-- Connection Item Items
-- Contact Item Items
-- Contract Item Items
-- Custom Object Item Items
-- Earnings Item Items
-- Event Step Items
-- Expatriate Item Items
-- Expense Item Items
-- Feedback Item Items
-- Fulfillment Item Items
-- General Item Items
-- Icon Item Items
-- Identity Item Items
-- Interview Items
-- Interview Feedback Items
-- Invoice Item Items
-- Job Application Items
-- Job Classification Item Items
-- Job Profile Items
-- Learning Item Items
-- Leave Type Item Items
-- Line Item Items
-- Location Item Items
-- Mentor Item Items
-- Organization Items
-- Organization Assignment Item Items
-- Pay Item Items
-- Payroll Tax Item Items
-- Person Item Items
-- Phase Item Items
-- Plan Item Items
-- Policy Detail Item Items
-- Policy Item Items
-- Policy Weight Item Items
-- Position Items
-- Project Item Items
-- Project Skill Item Items
-- Prompt Item Items
-- Purchase Order Item Items
-- Questionnaire Item Items
-- Rating Group Item Items
-- Rating Scale Item Items
-- Remote Item Items
-- Report Item Items
-- Report Line Item Items
-- Requisition Attachment Item Items
-- Requisition Item Items
-- Requisition Line Item Items
-- Requisition Template Item Items
-- Response Item Items
-- Role Item Items
-- Scorecard Item Items
-- Scorecard Section Item Items
-- Spending Item Items
-- Status Item Items
-- Step Action Items
-- Supplier Invoice Request Item Items
-- Supplier Item Items
-- System Item Items
-- Table Item Items
-- Task Item Items
-- Tax Item Items
-- Time Item Items
-- Time Off Request Item Items
-- Wage Item Items
-- Work Order Item Items
-- Worker Items
('e0bdbb4a5e9336ac68954da1227b9b81', 'academicItem=ACAD_001', 'Academic Item ACAD_001', 'academic_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b88b8d728bf93f3484d038c6ba764eff', 'academicItem=ACAD_002', 'Academic Item ACAD_002', 'academic_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d5eac8d73d334895189b71a97b27d440', 'academicItem=ACAD_003', 'Academic Item ACAD_003', 'academic_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0662c6bb031e7ffb0435b7ac161d28c4', 'academicItem=ACAD_004', 'Academic Item ACAD_004', 'academic_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c75a70e8ee46d1422695c0aa4c57545f', 'academicItem=ACAD_005', 'Academic Item ACAD_005', 'academic_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('40745c3f1959795ea4f4e8db81d71dbb', 'addressItem=ADDR_001', 'Address Item ADDR_001', 'address_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4082d9bcc634f97d56201ba2ef24c42e', 'addressItem=ADDR_002', 'Address Item ADDR_002', 'address_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4ddbf030b889f316a14011abb7f866f9', 'addressItem=ADDR_003', 'Address Item ADDR_003', 'address_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('17bd88f2e0dacb8188f8c07a400e0e43', 'addressItem=ADDR_004', 'Address Item ADDR_004', 'address_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8d84a2a7588d04932a573ce8380b8663', 'addressItem=ADDR_005', 'Address Item ADDR_005', 'address_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ff8240129eeec1d43693880834026663', 'appointmentItem=APPT_001', 'Appointment Item APPT_001', 'appointment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('947c011e9973316e3260584729cdc07d', 'appointmentItem=APPT_002', 'Appointment Item APPT_002', 'appointment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('3e76d1057380a8b892c52af45b7b3102', 'appointmentItem=APPT_003', 'Appointment Item APPT_003', 'appointment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f5b1c28bb306ad57b9857f2a14873d2b', 'appointmentItem=APPT_004', 'Appointment Item APPT_004', 'appointment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f37ef25bb99d5c857c2573d0731ded8d', 'appointmentItem=APPT_005', 'Appointment Item APPT_005', 'appointment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0b8f4f3908d5613b3f2efb5772007fbf', 'attendanceItem=ATT_001', 'Attendance Item ATT_001', 'attendance_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('327f63ef587de3494e56867b3836a171', 'attendanceItem=ATT_002', 'Attendance Item ATT_002', 'attendance_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8dce537fd243340157798f76acbfcd3c', 'attendanceItem=ATT_003', 'Attendance Item ATT_003', 'attendance_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('cc3d5c14525a2bf4f4e9234d3826dd67', 'attendanceItem=ATT_004', 'Attendance Item ATT_004', 'attendance_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('7a55a2d5ec29bd4201d56ea372ce0be6', 'attendanceItem=ATT_005', 'Attendance Item ATT_005', 'attendance_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5917f81db88984384c0335152eaab2c7', 'attendanceItem=ATT_006', 'Attendance Item ATT_006', 'attendance_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('82e594871ca9c1cf039b602bc548aad1', 'attendanceItem=ATT_007', 'Attendance Item ATT_007', 'attendance_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d6477cafd7b51f3e1e1b14edaef93b75', 'attendanceItem=ATT_008', 'Attendance Item ATT_008', 'attendance_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('83da99b7f489243fe8f6a24aac2a9450', 'attendanceItem=ATT_009', 'Attendance Item ATT_009', 'attendance_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('aafd638194808814aa43d5ce2cb4ed24', 'attendanceItem=ATT_010', 'Attendance Item ATT_010', 'attendance_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d613894f74f07abd34dcc8080c21cc89', 'badgeItem=BADGE_001', 'Badge Item BADGE_001', 'badge_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('65fdff1722e36394eeecd536bfdf9cf8', 'badgeItem=BADGE_002', 'Badge Item BADGE_002', 'badge_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e7687acb2ffe4ef682497d697364daf1', 'badgeItem=BADGE_003', 'Badge Item BADGE_003', 'badge_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ec656e790cde8465284498ddad0b1e25', 'badgeItem=BADGE_004', 'Badge Item BADGE_004', 'badge_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2c490596e04c40e474af1a8d9153666d', 'badgeItem=BADGE_005', 'Badge Item BADGE_005', 'badge_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('58fdcc91c2c2c9cf234f24a15a5b0a88', 'balanceItem=BAL_001', 'Balance Item BAL_001', 'balance_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('267e49f9a253131b4ed7b13e0f6a542d', 'balanceItem=BAL_002', 'Balance Item BAL_002', 'balance_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('69e533cc3c85385e6674674f8f14593c', 'balanceItem=BAL_003', 'Balance Item BAL_003', 'balance_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('35c6044ec60a3f5cad8a61e66f8b7a79', 'balanceItem=BAL_004', 'Balance Item BAL_004', 'balance_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5e177631fc31f5c36a7e3709ba78dcc1', 'balanceItem=BAL_005', 'Balance Item BAL_005', 'balance_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0681d9570c059c35f2adad973afae659', 'balanceItem=BAL_006', 'Balance Item BAL_006', 'balance_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('dc84c8602669dba64d85eb6913139b09', 'billingItem=BILL_001', 'Billing Item BILL_001', 'billing_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('643fceb96f70e6ee8db037bcc10597f3', 'billingItem=BILL_002', 'Billing Item BILL_002', 'billing_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f386844e5f1a672cfd089f3dcb3695e1', 'billingItem=BILL_003', 'Billing Item BILL_003', 'billing_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('33cfa75064eec40aef69997d79eefc52', 'billingItem=BILL_004', 'Billing Item BILL_004', 'billing_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('163677010d88a1c7caf044ef3786b5de', 'billingItem=BILL_005', 'Billing Item BILL_005', 'billing_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8ce51940cf8624701d5c311fb994b11f', 'billingItem=BILL_006', 'Billing Item BILL_006', 'billing_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8c7aa0ffde1d8916d97e3e29f007cfc8', 'bucketItem=BUCKET_001', 'Bucket Item BUCKET_001', 'bucket_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4ebc183f20d4b6aef8058f312f55a01d', 'bucketItem=BUCKET_002', 'Bucket Item BUCKET_002', 'bucket_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('dad256db28b1618e9f37f5b3e0bcf4cf', 'bucketItem=BUCKET_003', 'Bucket Item BUCKET_003', 'bucket_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d89b16521a476f4cd19955e6dfd4d4ac', 'bucketItem=BUCKET_004', 'Bucket Item BUCKET_004', 'bucket_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9b4366dbaff27d92c25a754139f122bd', 'bucketItem=BUCKET_005', 'Bucket Item BUCKET_005', 'bucket_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e4097fb928b2e2b69a125bff81602da2', 'bucketItem=BUCKET_006', 'Bucket Item BUCKET_006', 'bucket_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4b3f8ca9806c71ff53bcf99583a8433e', 'businessProcess=BPE_001', 'Business Process Event BPE_001', 'business_process', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b12e225db66eb7a2903184e9392a7938', 'businessProcess=BPE_002', 'Business Process Event BPE_002', 'business_process', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f890bffb461158bf2cf58c58623ad196', 'businessProcess=BPE_003', 'Business Process Event BPE_003', 'business_process', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('dce2b5c18fb41617c1d3bd0fc3ef4cba', 'businessProcess=BPE_004', 'Business Process Event BPE_004', 'business_process', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2c26a24d7aa520e67678d88d8f840eb9', 'businessProcess=BPE_005', 'Business Process Event BPE_005', 'business_process', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d671eaa37c0d9b1f3e634864c09e6b74', 'businessProcess=BPE_006', 'Business Process Event BPE_006', 'business_process', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c976370c611cbf74ef31f2bdaf32c348', 'businessProcess=BPE_007', 'Business Process Event BPE_007', 'business_process', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5a52b451bd8a92eedfc69658c8bd8414', 'businessProcess=BPE_008', 'Business Process Event BPE_008', 'business_process', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9f5de29863f7a6b36deeac6a508be736', 'candidate=CAND_001', 'Candidate CAND_001', 'candidate', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('1916c9cf4064ad9321e070d059dc83e1', 'candidate=CAND_002', 'Candidate CAND_002', 'candidate', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0501f47f59c654030f1221ba297d96b9', 'candidate=CAND_003', 'Candidate CAND_003', 'candidate', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('65e5b3397c92b76be81f8662930cc656', 'candidate=CAND_004', 'Candidate CAND_004', 'candidate', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b9f8a6a38307666b409ce7d7ffa6767c', 'candidate=CAND_005', 'Candidate CAND_005', 'candidate', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4fba275384b9a3df81e82715a4d85f3b', 'certificationItem=CERT_001', 'Certification Item CERT_001', 'certification_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('265d9f6a93612f739f4f3bd29077c32a', 'certificationItem=CERT_002', 'Certification Item CERT_002', 'certification_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a7db27605665db53c5f83962f508a8ee', 'changeItem=CHANGE_001', 'Change Item CHANGE_001', 'change_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('feaf22d96e316c51b401498c515ff7d3', 'changeItem=CHANGE_002', 'Change Item CHANGE_002', 'change_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('aa0c2a0908b2f6fb50ce08c4b11537a7', 'changeItem=CHANGE_003', 'Change Item CHANGE_003', 'change_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8665c2feb59cfb9c0dd8c4ad473d1510', 'changeItem=CHANGE_004', 'Change Item CHANGE_004', 'change_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5b2c739c7e285f51f9925c4ea009eb57', 'changeItem=CHANGE_005', 'Change Item CHANGE_005', 'change_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('963f40931649aee540f7bbfbc693a187', 'changeItem=CHANGE_006', 'Change Item CHANGE_006', 'change_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('31b6bd005d0403ff4aecaceef5f7836e', 'changeItem=CHANGE_007', 'Change Item CHANGE_007', 'change_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('fa5e90874dd5479b3b596c479b80ac55', 'changeItem=CHANGE_008', 'Change Item CHANGE_008', 'change_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('53b01e78967ddb8fd167d323480fc1ee', 'clockItem=CLOCK_001', 'Clock Item CLOCK_001', 'clock_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4a7b4dfdea455a64cbf7f12e980c558d', 'clockItem=CLOCK_002', 'Clock Item CLOCK_002', 'clock_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2b6b4824dac1a86cf9a4146cb09e0239', 'clockItem=CLOCK_003', 'Clock Item CLOCK_003', 'clock_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('709ce40be71e0eaf76482b432d82bb1f', 'clockItem=CLOCK_004', 'Clock Item CLOCK_004', 'clock_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('faa2340808564d21734e130e6c8ef0e5', 'clockItem=CLOCK_005', 'Clock Item CLOCK_005', 'clock_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e9646eb75e5a26c6263411439510682d', 'clockItem=CLOCK_006', 'Clock Item CLOCK_006', 'clock_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d2980718fbc48960258e8fc4822ac25d', 'compensationItem=COMP_001', 'Compensation Item COMP_001', 'compensation_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('09d88f95eb9b77b4dd4ffd477322523a', 'compensationItem=COMP_002', 'Compensation Item COMP_002', 'compensation_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('266b68a11fe129238c8ad4b454f6a9c4', 'compensationItem=COMP_003', 'Compensation Item COMP_003', 'compensation_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0778eccb981bbbb49e9ccb3ddb9d3bab', 'compensationItem=COMP_004', 'Compensation Item COMP_004', 'compensation_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4efa60d2c455e31b2f4ca637621b607d', 'compensationItem=COMP_005', 'Compensation Item COMP_005', 'compensation_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a5d1b231be3fbbbc61a124bd3e91ae01', 'connectionItem=CONN_001', 'Connection Item CONN_001', 'connection_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('3ec44fcf64dd22b2a0f0274e8926d503', 'connectionItem=CONN_002', 'Connection Item CONN_002', 'connection_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('866af6039836dd8c5a4f0ae71d50ce0d', 'connectionItem=CONN_003', 'Connection Item CONN_003', 'connection_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a1b0928d4acbcdd9aa938f008f20c5a9', 'connectionItem=CONN_004', 'Connection Item CONN_004', 'connection_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('1f3ca753b44d81eb600c1ccd171134e2', 'connectionItem=CONN_005', 'Connection Item CONN_005', 'connection_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a44bcc5131860a5b553a1abbe805ac89', 'connectionItem=CONN_006', 'Connection Item CONN_006', 'connection_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c7d332863cbcc53f7b6b0c6abde975fe', 'contactItem=CONTACT_001', 'Contact Item CONTACT_001', 'contact_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4143490fb021fca782ec007c57752ec0', 'contactItem=CONTACT_002', 'Contact Item CONTACT_002', 'contact_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('70dc5f1c92e47ccd32ab8e5431ee4ddd', 'contactItem=CONTACT_003', 'Contact Item CONTACT_003', 'contact_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('91a9cc76c3dde9f7f4b6c71c16db943f', 'contactItem=CONTACT_004', 'Contact Item CONTACT_004', 'contact_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('6390d4d9cac07868011caae36a45e9da', 'contactItem=CONTACT_005', 'Contact Item CONTACT_005', 'contact_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('73600664ca88f3e97f58df50e1076115', 'contractItem=CONTRACT_001', 'Contract Item CONTRACT_001', 'contract_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2ed8444c1edcf0d85063d528743eec53', 'contractItem=CONTRACT_002', 'Contract Item CONTRACT_002', 'contract_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('1ce246f03eee382d83e173b9394bb896', 'contractItem=CONTRACT_003', 'Contract Item CONTRACT_003', 'contract_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4ef783442bf5606ff8c48591c79c3249', 'contractItem=CONTRACT_004', 'Contract Item CONTRACT_004', 'contract_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('254c4e2fc8711a7db753e51f08e1e2d8', 'contractItem=CONTRACT_005', 'Contract Item CONTRACT_005', 'contract_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ed4d0cad8322f5c6b19063f938662155', 'contractItem=CONTRACT_006', 'Contract Item CONTRACT_006', 'contract_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e1bc0f8b42fbfdad013f6a4d6008006c', 'customObjectItem=CUSTOBJ_001', 'Custom Object Item CUSTOBJ_001', 'custom_object_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('08d97bc009db7b97617f3efa3df6069f', 'customObjectItem=CUSTOBJ_002', 'Custom Object Item CUSTOBJ_002', 'custom_object_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('6b65754eebc28b595aa2868ee4bc3f38', 'customObjectItem=CUSTOBJ_003', 'Custom Object Item CUSTOBJ_003', 'custom_object_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a73724dba9405f7d8130793a316da01c', 'earningsItem=ERL_001', 'Earnings Item ERL_001', 'earnings_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('145d832ae069b12dcaa859b3a9c79864', 'earningsItem=ERL_002', 'Earnings Item ERL_002', 'earnings_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4b3a3346ce408624f218dbd4a46d1c0d', 'earningsItem=ERL_003', 'Earnings Item ERL_003', 'earnings_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('bbe5f6e9082793775cc228f0442e019e', 'earningsItem=ERL_004', 'Earnings Item ERL_004', 'earnings_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('36e62fe553d71122f50186ea61e09b62', 'earningsItem=ERL_005', 'Earnings Item ERL_005', 'earnings_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('af90b73df0081d4e01c2b518608c1b50', 'earningsItem=ERL_006', 'Earnings Item ERL_006', 'earnings_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d7b5da1c7093cb3e8c98290bfb3e022b', 'earningsItem=ERL_007', 'Earnings Item ERL_007', 'earnings_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('6ebaba77baed8badbe9f35e63c8e6ad7', 'earningsItem=ERL_008', 'Earnings Item ERL_008', 'earnings_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('aed53233b1a5c309f3db85260eae505f', 'earningsItem=ERL_009', 'Earnings Item ERL_009', 'earnings_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4521b1250f0c3a17c69529e7a7580484', 'earningsItem=ERL_010', 'Earnings Item ERL_010', 'earnings_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a4c37f851a976d347f6f873f59fca61a', 'earningsItem=ERL_011', 'Earnings Item ERL_011', 'earnings_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0de8ed14c3b0e6e77351b3e5cb6672eb', 'earningsItem=ERL_012', 'Earnings Item ERL_012', 'earnings_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('76d7a2d7e067513c796909e70a6a18f4', 'earningsItem=ERL_013', 'Earnings Item ERL_013', 'earnings_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8165824c7bc8f2ad87d3a72cf1c83084', 'earningsItem=ERL_014', 'Earnings Item ERL_014', 'earnings_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('38aa9083d70f5c9dc39b6384e0923b08', 'earningsItem=ERL_015', 'Earnings Item ERL_015', 'earnings_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('68efe7f5669da96fe2013842c12c4350', 'eventStep=STEP_001', 'Event Step STEP_001', 'event_step', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('6082427d2e5557d32762b0afcc998727', 'eventStep=STEP_002', 'Event Step STEP_002', 'event_step', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('6f06928d6e50e6b66e0009bc6b62750e', 'eventStep=STEP_003', 'Event Step STEP_003', 'event_step', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('1f68c608897b6a7246e0ddc6491b6003', 'eventStep=STEP_004', 'Event Step STEP_004', 'event_step', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('09c5237d82c16cc9f53668edc302272d', 'eventStep=STEP_005', 'Event Step STEP_005', 'event_step', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('088497da96f2bbbafb76e7c1d57e3e54', 'eventStep=STEP_006', 'Event Step STEP_006', 'event_step', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f1e75d4aeb56cbaecf6d741cf152b287', 'eventStep=STEP_007', 'Event Step STEP_007', 'event_step', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d8758df6725247949edcd15a20220ab5', 'eventStep=STEP_008', 'Event Step STEP_008', 'event_step', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9f568510c80746acda3c308ff1989eec', 'eventStep=STEP_009', 'Event Step STEP_009', 'event_step', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ed1bdd33446e6ca2e9857895a5943ea1', 'eventStep=STEP_010', 'Event Step STEP_010', 'event_step', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a95c33e1d0df7a7e99227548acfe2a2d', 'eventStep=STEP_011', 'Event Step STEP_011', 'event_step', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8ad3ee41944427e29c2de069b694eef3', 'eventStep=STEP_012', 'Event Step STEP_012', 'event_step', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c4fc941b51a0b5a74a6f06cac035e3a5', 'eventStep=STEP_013', 'Event Step STEP_013', 'event_step', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d95bbd846be6aa1002e4e2732ff3b834', 'eventStep=STEP_014', 'Event Step STEP_014', 'event_step', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e8a9282f26e1c6d064a0def17ddc3f57', 'expatriateItem=EXPATT_001', 'Expatriate Item EXPATT_001', 'expatriate_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('3a050790abcc4174ca4e5f2026d179ca', 'expatriateItem=EXPATT_002', 'Expatriate Item EXPATT_002', 'expatriate_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('eea1ad6703aea74abbb5fba6c88a8042', 'expatriateItem=EXPATT_003', 'Expatriate Item EXPATT_003', 'expatriate_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f3070a341d7ad2adce3b800876d17f5a', 'expenseItem=EXP_001', 'Expense Item EXP_001', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5c0d438106031e2a57f5156cd9cec86f', 'expenseItem=EXP_002', 'Expense Item EXP_002', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d44f1f9d7585c4c63548d098be2ccebb', 'expenseItem=EXP_003', 'Expense Item EXP_003', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('17ec837caad52a2bac4a58730d3802d0', 'expenseItem=EXP_004', 'Expense Item EXP_004', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('1c7ea2b087b72192f8def7b981bd5365', 'expenseItem=EXP_005', 'Expense Item EXP_005', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('715fcf5c1258dad0dc199866f33e0381', 'expenseItem=EXP_006', 'Expense Item EXP_006', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('da48fb86ebeca6b2ec61f6b4fed4518f', 'expenseItem=EXP_007', 'Expense Item EXP_007', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('065411eacf2b5f42f1097d22f7073c09', 'expenseItem=EXP_008', 'Expense Item EXP_008', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8c2cf28d1c73823c3f59ff896bc05b48', 'expenseItem=EXP_009', 'Expense Item EXP_009', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('24dd3ae15f1ba2f82261fc5e60235865', 'expenseItem=EXP_010', 'Expense Item EXP_010', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('3a8c98f8f7200f53aded768c5fa3c06b', 'expenseItem=EXP_011', 'Expense Item EXP_011', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('bafca39196821dead5130555737f65cf', 'expenseItem=EXP_012', 'Expense Item EXP_012', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('7c6bdfa833b5cf9bd8a54ab853e22762', 'expenseItem=EXP_013', 'Expense Item EXP_013', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e81ce618ffdf6f51f077c7fb2d2abcd0', 'expenseItem=EXP_014', 'Expense Item EXP_014', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e92084aff39a89b2eab5769d710ed7a7', 'expenseItem=EXP_015', 'Expense Item EXP_015', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('899e73c1ce4094e43092104b70634841', 'expenseItem=EXP_016', 'Expense Item EXP_016', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5d0d67ad6c61be5c07bc52906d7af10c', 'expenseItem=EXP_017', 'Expense Item EXP_017', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('99606340a2b73285b0f334d20eb35340', 'expenseItem=EXP_018', 'Expense Item EXP_018', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('78bcecf0ef0d9547305109c765b05b5a', 'expenseItem=EXP_019', 'Expense Item EXP_019', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b9949660f251ca2e4d22ee60c8ff5892', 'expenseItem=EXP_020', 'Expense Item EXP_020', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('70fda0407bdbade0b8d089301db936dc', 'expenseItem=EXP_021', 'Expense Item EXP_021', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('69bf7251f65f02afe97ee6a8faadceb1', 'expenseItem=EXP_022', 'Expense Item EXP_022', 'expense_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f81d3764a1baa593a62999fa44f4df42', 'feedbackItem=FEED_001', 'Feedback Item FEED_001', 'feedback_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b456592f01a46f776b19c22e739b5b6b', 'feedbackItem=FEED_002', 'Feedback Item FEED_002', 'feedback_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('cba95ad4a98b55c9f87aea3e5c8d7a68', 'feedbackItem=FEED_003', 'Feedback Item FEED_003', 'feedback_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c708c46e7970899dcf688eb6d806495c', 'feedbackItem=FEED_004', 'Feedback Item FEED_004', 'feedback_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2936cc4c87f476dc1c94664aa30052ef', 'feedbackItem=FEED_005', 'Feedback Item FEED_005', 'feedback_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('564dfd8a8d32b540b93d8422d64b1b8d', 'fulfillmentItem=FULFILL_001', 'Fulfillment Item FULFILL_001', 'fulfillment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9f374a14df04f301494b641d1043386f', 'fulfillmentItem=FULFILL_002', 'Fulfillment Item FULFILL_002', 'fulfillment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b1a333f834b6e371221ac15f2070dd7b', 'fulfillmentItem=FULFILL_003', 'Fulfillment Item FULFILL_003', 'fulfillment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('94cb916703ddd2220afc78b138f1c2e6', 'fulfillmentItem=FULFILL_004', 'Fulfillment Item FULFILL_004', 'fulfillment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9d3799d11ae33cec178a73fdbfab94b9', 'generalItem=ITEM_001', 'General Item ITEM_001', 'general_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2570e8e709ee4ea5e1bb29318e691584', 'generalItem=ITEM_002', 'General Item ITEM_002', 'general_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0c6b31770def1c501f6c4f8d074ebeb0', 'generalItem=ITEM_003', 'General Item ITEM_003', 'general_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('292c03d8cd5f1bb6adbf5b813fb974be', 'generalItem=ITEM_004', 'General Item ITEM_004', 'general_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('55e3d91ff02fb2c950e002c2ccaf796e', 'generalItem=ITEM_005', 'General Item ITEM_005', 'general_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2b13049f8da7df47d07e7e0d7799c07a', 'generalItem=ITEM_006', 'General Item ITEM_006', 'general_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('bdb88e76868d081d76148afb1c6bfd3e', 'generalItem=ITEM_007', 'General Item ITEM_007', 'general_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('73851527941dbb0f2b34fd5ff930f0bb', 'generalItem=ITEM_008', 'General Item ITEM_008', 'general_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('51dab9fe0ea026ce30261c29c639d002', 'iconItem=ICON_001', 'Icon Item ICON_001', 'icon_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c0e25718113a453046c52041c17ba8a0', 'iconItem=ICON_002', 'Icon Item ICON_002', 'icon_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f9d355d77b1f8dca5223074fc94e221e', 'iconItem=ICON_003', 'Icon Item ICON_003', 'icon_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('421d17b637ab2c0674471f8edec5c9af', 'iconItem=ICON_004', 'Icon Item ICON_004', 'icon_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d760e79bdeae1887471687e52d61cbee', 'iconItem=ICON_005', 'Icon Item ICON_005', 'icon_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('40f359452f6911d78112495348fd6c98', 'identityItem=IDENT_001', 'Identity Item IDENT_001', 'identity_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('18ceeb1393f0955c0b1b317456863ca1', 'identityItem=IDENT_002', 'Identity Item IDENT_002', 'identity_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f3c792678fe58b9d792b41cc6ca873f2', 'identityItem=IDENT_003', 'Identity Item IDENT_003', 'identity_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a676359fecf400d14a85885fee258e84', 'identityItem=IDENT_004', 'Identity Item IDENT_004', 'identity_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('aefa41606d875c52ee18d9f4b34c5e5e', 'identityItem=IDENT_005', 'Identity Item IDENT_005', 'identity_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('eda5c7ec2e3bb747d6661083d7773b5e', 'interview=INT_001', 'Interview INT_001', 'interview', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d94bb43ddaea3ac943c3b9bf7592096c', 'interview=INT_002', 'Interview INT_002', 'interview', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('811c3e312dd5eefb0a6680c37622fb47', 'interview=INT_003', 'Interview INT_003', 'interview', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('90c271b1c739003ad8919ed17e056dcd', 'interview=INT_004', 'Interview INT_004', 'interview', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('00d1741e8d3fefadca76a1f16db4046f', 'interview=INT_005', 'Interview INT_005', 'interview', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e7d373042f9fc23083af965f2df4c5db', 'interview=INT_006', 'Interview INT_006', 'interview', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a7d2f7ca514a9cef70f668ad3d40863b', 'interview=INT_007', 'Interview INT_007', 'interview', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('dfa6641e178e737420ae5e61ea4b0c14', 'interviewFeedback=INTFB_001', 'Interview Feedback INTFB_001', 'interview_feedback', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('332eaeca362237399860fbac20daf913', 'interviewFeedback=INTFB_002', 'Interview Feedback INTFB_002', 'interview_feedback', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e10d525d4127d4060a0f4a9035ca7d0c', 'interviewFeedback=INTFB_003', 'Interview Feedback INTFB_003', 'interview_feedback', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('02ee225b9fcb4bfa8a7496f6f798ddce', 'interviewFeedback=INTFB_004', 'Interview Feedback INTFB_004', 'interview_feedback', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('42c6557415d67da11cc06778ff0b5236', 'invoiceItem=INV_001', 'Invoice Item INV_001', 'invoice_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ea76f80315712a4244ea1ea2decb5e30', 'invoiceItem=INV_002', 'Invoice Item INV_002', 'invoice_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f54ee0ea83123680626dabda0b547150', 'invoiceItem=INV_003', 'Invoice Item INV_003', 'invoice_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('3a59e1e7c6f98877a15c3e98518c536f', 'invoiceItem=INV_004', 'Invoice Item INV_004', 'invoice_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ca9434af2268eb141a7a903badbf2cad', 'invoiceItem=INV_005', 'Invoice Item INV_005', 'invoice_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f2cb2c15d00d8d84e164be018225f2bc', 'jobApplication=JOBAPP_001', 'Job Application JOBAPP_001', 'job_application', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ecf45c82f3510640be7826780d7f837c', 'jobApplication=JOBAPP_002', 'Job Application JOBAPP_002', 'job_application', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('7f350962396dc106a803a9c24e8c8841', 'jobApplication=JOBAPP_003', 'Job Application JOBAPP_003', 'job_application', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('68ee4b55f91f4ec433820ffd0de1e65e', 'jobApplication=JOBAPP_004', 'Job Application JOBAPP_004', 'job_application', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c48b2d04870957c81fc0793e94c540d8', 'jobApplication=JOBAPP_005', 'Job Application JOBAPP_005', 'job_application', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2df3cfef78d5bb0c2a43fff6aefe313d', 'jobClassificationItem=JC_001', 'Job Classification Item JC_001', 'job_classification_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('19817ed71db8aadf37d3e31f346db0c2', 'jobClassificationItem=JC_002', 'Job Classification Item JC_002', 'job_classification_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('799cd9be4ddd401b5f7e4c0fafee114a', 'jobClassificationItem=JC_003', 'Job Classification Item JC_003', 'job_classification_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2ec5b53f814e88e614ed5631cf90799a', 'jobProfile=JOB_001', 'Job Profile JOB_001', 'job_profile', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('6d84fd5ede0dc3ba5c588319961fd283', 'jobProfile=JOB_002', 'Job Profile JOB_002', 'job_profile', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0192854b3d77d9a01f521ce8331f5e8b', 'jobProfile=JOB_003', 'Job Profile JOB_003', 'job_profile', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5e0a0b5b060ef79e0506cef95921893b', 'jobProfile=JOB_004', 'Job Profile JOB_004', 'job_profile', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0dc7c97b926e4d897ae8c010576c1f60', 'jobProfile=JOB_005', 'Job Profile JOB_005', 'job_profile', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('03f80af21fcaacb056925fbf0c312073', 'learningItem=LSI_001', 'Learning Item LSI_001', 'learning_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e8c69f0d7a78b576a75d1837ff82069c', 'learningItem=LSI_002', 'Learning Item LSI_002', 'learning_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('29c9b3b758728cfbdf48c78857c5a2ba', 'learningItem=LSI_003', 'Learning Item LSI_003', 'learning_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('dc1b1a20880b391a5599f085c86018f1', 'leaveTypeItem=LT_001', 'Leave Type Item LT_001', 'leave_type_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f00657601741c13dd2d0f20dae1ff525', 'leaveTypeItem=LT_002', 'Leave Type Item LT_002', 'leave_type_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c437409aeb66abb0b3bc006322bf6a09', 'leaveTypeItem=LT_003', 'Leave Type Item LT_003', 'leave_type_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('132500b129f125677e969164bbfcb3d1', 'leaveTypeItem=LT_004', 'Leave Type Item LT_004', 'leave_type_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('34bc8be5784b2708850e96d4d5570552', 'leaveTypeItem=LT_005', 'Leave Type Item LT_005', 'leave_type_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9c34f8aed81ee8e8771a242960011290', 'leaveTypeItem=LT_006', 'Leave Type Item LT_006', 'leave_type_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('68055167868ca3cc50d14e8b7d11af8e', 'leaveTypeItem=LT_007', 'Leave Type Item LT_007', 'leave_type_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('433a34497094671439f6fdf2dc36a736', 'lineItem=LINE_001', 'Line Item LINE_001', 'line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4008d518e09e6f944c6ee009e3baa914', 'lineItem=LINE_002', 'Line Item LINE_002', 'line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c50d073bb5cb0ddd2cf54672abd034d6', 'lineItem=LINE_003', 'Line Item LINE_003', 'line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4b39e90d740d63623404af6339735f03', 'lineItem=LINE_004', 'Line Item LINE_004', 'line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a6a5d5ab223cc350947e9a92f6d63cf5', 'lineItem=LINE_005', 'Line Item LINE_005', 'line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9a663ea0aa85b09a5aa6506019ec9899', 'lineItem=LINE_006', 'Line Item LINE_006', 'line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8c9418ab147e64f2c902c9c031e59c94', 'lineItem=LINE_007', 'Line Item LINE_007', 'line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('189ec98e9b4ea3df839628b332759153', 'lineItem=LINE_008', 'Line Item LINE_008', 'line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('1b1dcc034821d223b69502a77b8d9fbc', 'lineItem=LINE_009', 'Line Item LINE_009', 'line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f7b590b028de906bb8d040cbdfafd2a1', 'lineItem=LINE_010', 'Line Item LINE_010', 'line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8fdbdb93cddff2879aa8c24d9ee50983', 'locationItem=LOC_001', 'Location Item LOC_001', 'location_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('013e9f65787c92f0059ffc3d80f65520', 'locationItem=LOC_002', 'Location Item LOC_002', 'location_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('1a2d70f5e0fb5abdd43d35c7559f9a2d', 'locationItem=LOC_003', 'Location Item LOC_003', 'location_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('37ceedf5dc6a0ae349cd21f0cb73d225', 'locationItem=LOC_004', 'Location Item LOC_004', 'location_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('cf26c17049f26f8b08d20d4edc6fc65a', 'locationItem=LOC_005', 'Location Item LOC_005', 'location_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('da65e9ad0bae740c144b18a85fa12a09', 'mentorItem=MENTOR_001', 'Mentor Item MENTOR_001', 'mentor_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('edb34ed136f0e127e0fd54cb4b7c2d0c', 'mentorItem=MENTOR_002', 'Mentor Item MENTOR_002', 'mentor_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d79ec170a04c17aa38eb614ac62940ca', 'mentorItem=MENTOR_003', 'Mentor Item MENTOR_003', 'mentor_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b00bc992ef25f1a9a8d63291e20efc8d', 'organization=ORG_001', 'Organization ORG_001', 'organization', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f110c2ad94b69b230064a186c23327d2', 'organization=ORG_002', 'Organization ORG_002', 'organization', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('72ca36d6192d02defdd7eb7c510b2ec7', 'organization=ORG_003', 'Organization ORG_003', 'organization', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('7fdf03ea0380e34565d7b179ef00995d', 'organization=ORG_004', 'Organization ORG_004', 'organization', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0acbea14be08b33a92fed63bd57752e1', 'organization=ORG_005', 'Organization ORG_005', 'organization', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e0a5bce39e8a40306b4ffca8cb2a8396', 'organization=ORG_006', 'Organization ORG_006', 'organization', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9a8d27d0cd8cc80a4090ca4dc4057c5b', 'organizationAssignmentItem=OAC_001', 'Organization Assignment Item OAC_001', 'organization_assignment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('dd62a2582d6ce9b1efb638486f9575a2', 'organizationAssignmentItem=OAC_002', 'Organization Assignment Item OAC_002', 'organization_assignment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2bdd9fcb9f3cc3c796b26d545a8703bf', 'organizationAssignmentItem=OAC_003', 'Organization Assignment Item OAC_003', 'organization_assignment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('dffb4f112c62a2ab3f98168131d4772f', 'organizationAssignmentItem=OAC_004', 'Organization Assignment Item OAC_004', 'organization_assignment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('dc82be3f029cffa3316208df59913b0a', 'organizationAssignmentItem=OAC_005', 'Organization Assignment Item OAC_005', 'organization_assignment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('05b90e8472b6515078c98bec529b1af4', 'organizationAssignmentItem=OAC_006', 'Organization Assignment Item OAC_006', 'organization_assignment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('6dbd05a6bef5b06e0d8a4c9e31478779', 'organizationAssignmentItem=OAC_007', 'Organization Assignment Item OAC_007', 'organization_assignment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2b751c173af24cf24dd1e9026e6a1515', 'organizationAssignmentItem=OAC_008', 'Organization Assignment Item OAC_008', 'organization_assignment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('619323c324f526de8c0db7c4482d7023', 'organizationAssignmentItem=OAC_009', 'Organization Assignment Item OAC_009', 'organization_assignment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b27ed7af08016d445bbffd4ff286795c', 'organizationAssignmentItem=OAC_010', 'Organization Assignment Item OAC_010', 'organization_assignment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0b325e6aa622b14bd47ebb5fdc2fac9b', 'payItem=PAY_001', 'Pay Item PAY_001', 'pay_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5bb66471fea83a39720468f7f0cce5a5', 'payItem=PAY_002', 'Pay Item PAY_002', 'pay_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d71f18e16c8238095068f52dc4a6e081', 'payItem=PAY_003', 'Pay Item PAY_003', 'pay_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2107d9f0872a7e680ed37132d5c90c9d', 'payrollTaxItem=PTT_001', 'Payroll Tax Item PTT_001', 'payroll_tax_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('6a5eec3b7bc28b3a9dce187140fd00f0', 'payrollTaxItem=PTT_002', 'Payroll Tax Item PTT_002', 'payroll_tax_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a3106e170f8126a8da662ea82c207c19', 'payrollTaxItem=PTT_003', 'Payroll Tax Item PTT_003', 'payroll_tax_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e367b648c42e09df4da4fec79f402212', 'payrollTaxItem=PTT_004', 'Payroll Tax Item PTT_004', 'payroll_tax_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b903452cfdf335e8123f7ab639038486', 'payrollTaxItem=PTT_005', 'Payroll Tax Item PTT_005', 'payroll_tax_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d1b440abc5e268ea4a2613b0bd0634b9', 'payrollTaxItem=PTT_006', 'Payroll Tax Item PTT_006', 'payroll_tax_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d1c8d7c75293f04d4960ea512e7f1235', 'personItem=PER_001', 'Person Item PER_001', 'person_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b7e0abd0593e9df870dd392f777eb16a', 'personItem=PER_002', 'Person Item PER_002', 'person_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c96eeab0cdf2f03b27447035ba1134ee', 'personItem=PER_003', 'Person Item PER_003', 'person_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('62af75366fbf13cd9ea999e5ade40306', 'personItem=PER_004', 'Person Item PER_004', 'person_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a74daf798c7e28adf60c637a5c8f2f0b', 'personItem=PER_005', 'Person Item PER_005', 'person_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0c63c9915bed112e8d09bdc57d8cba1c', 'personItem=PER_006', 'Person Item PER_006', 'person_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('03d74e89c2c73442ac5c1e557e08c3d7', 'phaseItem=PHASE_001', 'Phase Item PHASE_001', 'phase_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f67a5c012458219c7ecb2a7359aa7c77', 'phaseItem=PHASE_002', 'Phase Item PHASE_002', 'phase_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('1b4ecdcf975d2c2da4f1eecf69f7f0dc', 'phaseItem=PHASE_003', 'Phase Item PHASE_003', 'phase_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f9e3d015c8ac525649ab3e560cff091e', 'phaseItem=PHASE_004', 'Phase Item PHASE_004', 'phase_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('fbcc230186ff86c8ebce05b35245ba9f', 'phaseItem=PHASE_005', 'Phase Item PHASE_005', 'phase_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e160cb2302a8d066b48a799b854e4e03', 'phaseItem=PHASE_006', 'Phase Item PHASE_006', 'phase_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8b9a61b946a1b0a925532d34f24f324d', 'phaseItem=PHASE_007', 'Phase Item PHASE_007', 'phase_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('cb44b33aff31480b6e830903bbd34cf2', 'planItem=PLAN_001', 'Plan Item PLAN_001', 'plan_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5a5bc4f135f694831e69cfce58d395b7', 'planItem=PLAN_002', 'Plan Item PLAN_002', 'plan_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4c86fa9f4e5236d6f968a9e45c01d0a4', 'planItem=PLAN_003', 'Plan Item PLAN_003', 'plan_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b59ac0306ba417fefe36b7a617df3563', 'planItem=PLAN_004', 'Plan Item PLAN_004', 'plan_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5556a0de2cfe1d01d1fff69c816c8527', 'planItem=PLAN_005', 'Plan Item PLAN_005', 'plan_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('6d6d62599d39545e1ff9744527a1a21b', 'policyDetailItem=POLDET_001', 'Policy Detail Item POLDET_001', 'policy_detail_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c7439c1d38a21115d286108e79561c45', 'policyDetailItem=POLDET_002', 'Policy Detail Item POLDET_002', 'policy_detail_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('54a81cfb146c0fae8ec21142abdf68af', 'policyDetailItem=POLDET_003', 'Policy Detail Item POLDET_003', 'policy_detail_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('20e4361f58f4c5f7875979678b5839ce', 'policyDetailItem=POLDET_004', 'Policy Detail Item POLDET_004', 'policy_detail_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('15326023b4feaf580c1140df27cf1095', 'policyDetailItem=POLDET_005', 'Policy Detail Item POLDET_005', 'policy_detail_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('7b5c9db64f45378b75c33267d6466ec1', 'policyItem=POL_001', 'Policy Item POL_001', 'policy_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('137ed51135ecc1727195ca7944f5cc31', 'policyItem=POL_002', 'Policy Item POL_002', 'policy_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('08bea0044501dbdec913ef0050a4d81c', 'policyItem=POL_003', 'Policy Item POL_003', 'policy_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9d23451a8907596462a705d6c19876c6', 'policyItem=POL_004', 'Policy Item POL_004', 'policy_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('41536b3796c12d43ffa418262c077b79', 'policyItem=POL_005', 'Policy Item POL_005', 'policy_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('bb21a82315ada3c4342f9ed653daf132', 'policyWeightItem=POLWT_001', 'Policy Weight Item POLWT_001', 'policy_weight_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('59f81fd75db5f002a8d8a7558e79be68', 'policyWeightItem=POLWT_002', 'Policy Weight Item POLWT_002', 'policy_weight_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('37f9bf919242de2d0f4dbcea8f344cef', 'policyWeightItem=POLWT_003', 'Policy Weight Item POLWT_003', 'policy_weight_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('868ec000ac8776bdd0e443ba69f4a9af', 'policyWeightItem=POLWT_004', 'Policy Weight Item POLWT_004', 'policy_weight_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('597d7c57329f556217aa69f440874209', 'policyWeightItem=POLWT_005', 'Policy Weight Item POLWT_005', 'policy_weight_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c9e432459e55ea1e58cee2516668847e', 'policyWeightItem=POLWT_006', 'Policy Weight Item POLWT_006', 'policy_weight_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('13c6e10ea3b15c146c757f1901ed807a', 'position=POS_001', 'Position POS_001', 'position', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('cb2f80bf1be2008af759e47c893f45f5', 'position=POS_002', 'Position POS_002', 'position', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('09b210049c3ea6a419089ac6f8aeee44', 'position=POS_003', 'Position POS_003', 'position', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9e4b67e127e5e5153d962767d7e99378', 'position=POS_004', 'Position POS_004', 'position', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b28467398f9822c83b73574561c36fee', 'position=POS_005', 'Position POS_005', 'position', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('fa9fd18db3bd8e2d24680e020f7af964', 'position=POS_006', 'Position POS_006', 'position', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('bf0ac930a0ebc6e4144d8b41edf12e2e', 'projectItem=PROJ_001', 'Project Item PROJ_001', 'project_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c6eca480ef581aa13a1bb5cc175f4a22', 'projectItem=PROJ_002', 'Project Item PROJ_002', 'project_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d0f1562be338d06f8fc98e6378ca42dd', 'projectItem=PROJ_003', 'Project Item PROJ_003', 'project_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('21966201187c3859c775133c1b71086c', 'projectItem=PROJ_004', 'Project Item PROJ_004', 'project_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b705fb86333d5e9aa3b7f8198b2a78a3', 'projectItem=PROJ_005', 'Project Item PROJ_005', 'project_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('365fd2b0a1db558abd5ba50a8b65513f', 'projectSkillItem=PRJSKILL_001', 'Project Skill Item PRJSKILL_001', 'project_skill_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('94c85026fb0876973b33d3158a859661', 'projectSkillItem=PRJSKILL_002', 'Project Skill Item PRJSKILL_002', 'project_skill_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('345919ff4a26efe61e09686b9e905283', 'promptItem=PROMPT_001', 'Prompt Item PROMPT_001', 'prompt_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('088207d9fa475dd924e309e9755a35c9', 'promptItem=PROMPT_002', 'Prompt Item PROMPT_002', 'prompt_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('078df8fb2b002a832524361b483b1ad5', 'promptItem=PROMPT_003', 'Prompt Item PROMPT_003', 'prompt_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('3b0410b2e655c5ffa22c934545c2949f', 'promptItem=PROMPT_004', 'Prompt Item PROMPT_004', 'prompt_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('316907a43567b37bbbd0bfa7702a2cca', 'promptItem=PROMPT_005', 'Prompt Item PROMPT_005', 'prompt_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('bfc157879665d613e714eda67df5a9cd', 'promptItem=PROMPT_006', 'Prompt Item PROMPT_006', 'prompt_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('012dc6ef6cbc05fc208336fa67af070a', 'promptItem=PROMPT_007', 'Prompt Item PROMPT_007', 'prompt_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a4da79eea2335f04ae36d292e3ecd138', 'promptItem=PROMPT_008', 'Prompt Item PROMPT_008', 'prompt_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('83f3e5449c8ee183f3ef65219466b31a', 'promptItem=PROMPT_009', 'Prompt Item PROMPT_009', 'prompt_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('cd32240af3c1b42119ceb61a8cad7f7a', 'promptItem=PROMPT_010', 'Prompt Item PROMPT_010', 'prompt_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ad39238ae839deacc01ef2d1a141856e', 'purchaseOrderItem=PO_001', 'Purchase Order Item PO_001', 'purchase_order_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('3cdc63557993514741fa37245d9ff157', 'purchaseOrderItem=PO_002', 'Purchase Order Item PO_002', 'purchase_order_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a88c0af4382cb4404320adfd48681f64', 'purchaseOrderItem=PO_003', 'Purchase Order Item PO_003', 'purchase_order_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('052db9fb9ce54c3357fcb3d86ca723da', 'purchaseOrderItem=PO_004', 'Purchase Order Item PO_004', 'purchase_order_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a35cdf3b8e8ca6d1dc28b13c37b76a73', 'questionnaireItem=QUEST_001', 'Questionnaire Item QUEST_001', 'questionnaire_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e3e7096363798956f83b213ff26b6e74', 'questionnaireItem=QUEST_002', 'Questionnaire Item QUEST_002', 'questionnaire_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('cf1d95b16ccefb249ee72b00dc2147ca', 'questionnaireItem=QUEST_003', 'Questionnaire Item QUEST_003', 'questionnaire_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('928ef4495cd4229737fd5979410d8247', 'questionnaireItem=QUEST_004', 'Questionnaire Item QUEST_004', 'questionnaire_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('7b81aa9b9d329526770cecc290a99322', 'questionnaireItem=QUEST_005', 'Questionnaire Item QUEST_005', 'questionnaire_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('463df72722a974c91eacf011b95a8f63', 'questionnaireItem=QUEST_006', 'Questionnaire Item QUEST_006', 'questionnaire_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e6', 'questionnaireItem=QUEST_007', 'Questionnaire Item QUEST_007', 'questionnaire_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f6e7d8c9e0f1a2b3c4d5e6f7a8b9c0d1', 'questionnaireItem=QUEST_008', 'Questionnaire Item QUEST_008', 'questionnaire_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7', 'questionnaireItem=QUEST_009', 'Questionnaire Item QUEST_009', 'questionnaire_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8', 'questionnaireItem=QUEST_010', 'Questionnaire Item QUEST_010', 'questionnaire_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9', 'questionnaireItem=QUEST_011', 'Questionnaire Item QUEST_011', 'questionnaire_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0', 'questionnaireItem=QUEST_012', 'Questionnaire Item QUEST_012', 'questionnaire_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e0cdd85071efcdc78240135f49807181', 'ratingGroupItem=RTGL_001', 'Rating Group Item RTGL_001', 'rating_group_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4c78f1ec8755c157f770a469282e609e', 'ratingGroupItem=RTGL_002', 'Rating Group Item RTGL_002', 'rating_group_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('3bc5ca2bbb44fa424ded690ff4c28dec', 'ratingGroupItem=RTGL_003', 'Rating Group Item RTGL_003', 'rating_group_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('376c6a4323e269b514c48b55702968a5', 'ratingGroupItem=RTGL_004', 'Rating Group Item RTGL_004', 'rating_group_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f500c42fa09dd709b5faaec45ba74331', 'ratingScaleItem=RTSL_001', 'Rating Scale Item RTSL_001', 'rating_scale_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ebf7416d42f29fb9e0a70dc4282ac776', 'ratingScaleItem=RTSL_002', 'Rating Scale Item RTSL_002', 'rating_scale_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d6ca736e735fea44d7094dcec77b54d1', 'remoteItem=REMOTE_001', 'Remote Item REMOTE_001', 'remote_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c5c9e3cc48e529ba4e092c73ccaca891', 'reportItem=REP_001', 'Report Item REP_001', 'report_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('78180f8e20c95246bd07a2dcf6a56a22', 'reportItem=REP_002', 'Report Item REP_002', 'report_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0d00dadb8cd90b792bc022df5b1eee00', 'reportItem=REP_003', 'Report Item REP_003', 'report_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('953ea744451bfda34938c0b1a3b3f73e', 'reportItem=REP_004', 'Report Item REP_004', 'report_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('afbc7bb069b3f30e7ecf541331783de1', 'reportItem=REP_005', 'Report Item REP_005', 'report_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('7617cd230efd6e28531dabb9340824ac', 'reportItem=REP_006', 'Report Item REP_006', 'report_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('88e5b732d2d3c4d4483a47a4ce6f00b8', 'reportLineItem=REPLINE_001', 'Report Line Item REPLINE_001', 'report_line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('54ce9698e63946b16a0497bfa3b68a5d', 'reportLineItem=REPLINE_002', 'Report Line Item REPLINE_002', 'report_line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('03db49dbbddf9dc263fa34c76e32ce30', 'reportLineItem=REPLINE_003', 'Report Line Item REPLINE_003', 'report_line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e5cf52992dde43a551cbec7bfe9e3604', 'requisitionAttachmentItem=REQATT_001', 'Requisition Attachment Item REQATT_001', 'requisition_attachment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('674d30340e1b5d2f57ad0688d66f4b51', 'requisitionAttachmentItem=REQATT_002', 'Requisition Attachment Item REQATT_002', 'requisition_attachment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5c95aa312cc47846108d902308a72826', 'requisitionAttachmentItem=REQATT_003', 'Requisition Attachment Item REQATT_003', 'requisition_attachment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('69348fa014393b13e14f41b3d636d3dc', 'requisitionAttachmentItem=REQATT_004', 'Requisition Attachment Item REQATT_004', 'requisition_attachment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('365ed18cc19ca08e1905d163fe450526', 'requisitionAttachmentItem=REQATT_005', 'Requisition Attachment Item REQATT_005', 'requisition_attachment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('cf4a0e5712c8d0f55ad1ddb9199b4df7', 'requisitionAttachmentItem=REQATT_006', 'Requisition Attachment Item REQATT_006', 'requisition_attachment_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('680f30e66906050a69bb311ce5a13e9e', 'requisitionItem=REQ_001', 'Requisition Item REQ_001', 'requisition_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0e72dabc1b848cfc13175d15d2126b23', 'requisitionItem=REQ_002', 'Requisition Item REQ_002', 'requisition_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('acc4627a395148b8cfd96dd120573467', 'requisitionItem=REQ_003', 'Requisition Item REQ_003', 'requisition_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('1f9443af1bd5ea139d2fc6e77755f081', 'requisitionItem=REQ_004', 'Requisition Item REQ_004', 'requisition_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c35426d9334a7f7c76401bd5a6af4dee', 'requisitionItem=REQ_005', 'Requisition Item REQ_005', 'requisition_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9cbf7c0cf3d92513fbc725d3ec074845', 'requisitionItem=REQ_006', 'Requisition Item REQ_006', 'requisition_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ed08f975e340d32e190b2108de5fd101', 'requisitionLineItem=REQLINE_001', 'Requisition Line Item REQLINE_001', 'requisition_line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('3caeb67ad31e8fce934b333c0b2a3bba', 'requisitionLineItem=REQLINE_002', 'Requisition Line Item REQLINE_002', 'requisition_line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4d85d27da2c21a961e6f91b53c95cba1', 'requisitionLineItem=REQLINE_003', 'Requisition Line Item REQLINE_003', 'requisition_line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4d0cc6c79a60e7bec3227fd46292fe3e', 'requisitionLineItem=REQLINE_004', 'Requisition Line Item REQLINE_004', 'requisition_line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e9fb68acb2aee15cfb1f3863770dcb84', 'requisitionLineItem=REQLINE_005', 'Requisition Line Item REQLINE_005', 'requisition_line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e812f264164ab07c0e49dd31477c48a1', 'requisitionLineItem=REQLINE_006', 'Requisition Line Item REQLINE_006', 'requisition_line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('14aed263fa9bd11a62c1e399c10721dd', 'requisitionLineItem=REQLINE_007', 'Requisition Line Item REQLINE_007', 'requisition_line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('829a9998e26f80e169bf4a5c35739160', 'requisitionLineItem=REQLINE_008', 'Requisition Line Item REQLINE_008', 'requisition_line_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c55922d0ce2e74528d817f4179bb3f9a', 'requisitionTemplateItem=REQTEMP_001', 'Requisition Template Item REQTEMP_001', 'requisition_template_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e009f2df49f3ff2e11b6a0ec9c7387af', 'requisitionTemplateItem=REQTEMP_002', 'Requisition Template Item REQTEMP_002', 'requisition_template_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('34d082c86f748573c79c107784e7fe25', 'requisitionTemplateItem=REQTEMP_003', 'Requisition Template Item REQTEMP_003', 'requisition_template_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('42f3af63b8a4fecd19c647f88e453161', 'responseItem=RESP_001', 'Response Item RESP_001', 'response_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('7d8c03e882d70eb64004e2c2a5e6e8f8', 'responseItem=RESP_002', 'Response Item RESP_002', 'response_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('547bdc6fa5985373c59c0445a89c1e2d', 'responseItem=RESP_003', 'Response Item RESP_003', 'response_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e2e0b95210b7c04d9a24441951d221c2', 'roleItem=ROLE_001', 'Role Item ROLE_001', 'role_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8a032fa387aca94a53fc5856f84aa58b', 'roleItem=ROLE_002', 'Role Item ROLE_002', 'role_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('28e11b83516f331b3d3772a757d94095', 'roleItem=ROLE_003', 'Role Item ROLE_003', 'role_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('62122e638b2e2261ab41b8d3fe3f7570', 'roleItem=ROLE_004', 'Role Item ROLE_004', 'role_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('7295570118b5fbec7e9e27132824768b', 'roleItem=ROLE_005', 'Role Item ROLE_005', 'role_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('dac0e09ad97152abf41da0a7587d2b7f', 'roleItem=ROLE_006', 'Role Item ROLE_006', 'role_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b6a50cf57b0f4ea9b629ba4b24e1c209', 'roleItem=ROLE_007', 'Role Item ROLE_007', 'role_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('eb97ce2c78c4cdb6aed09642d159067f', 'scorecardItem=SC_001', 'Scorecard Item SC_001', 'scorecard_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e5e4553bd2e43a17020d8be2dbef4f32', 'scorecardItem=SC_002', 'Scorecard Item SC_002', 'scorecard_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('aa46dae84e1b2763451a2bf401c4fb9e', 'scorecardItem=SC_003', 'Scorecard Item SC_003', 'scorecard_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c5c678a4c0ea2b33a0d4d9f031936f19', 'scorecardItem=SC_004', 'Scorecard Item SC_004', 'scorecard_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('49d5e1a517e5bb3c28b4bae1e059e10a', 'scorecardItem=SC_005', 'Scorecard Item SC_005', 'scorecard_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('25fa4030ff1a018cecc480985d48ef62', 'scorecardSectionItem=SCS_001', 'Scorecard Section Item SCS_001', 'scorecard_section_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0b9d8465156e48b58fabc5d403f105ad', 'scorecardSectionItem=SCS_002', 'Scorecard Section Item SCS_002', 'scorecard_section_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('6fbf2930b122740508b3feadef0764a2', 'scorecardSectionItem=SCS_003', 'Scorecard Section Item SCS_003', 'scorecard_section_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('dbe110f51174c3fa72861fb3d86374bf', 'scorecardSectionItem=SCS_004', 'Scorecard Section Item SCS_004', 'scorecard_section_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('6d7818c097e348f270aa0ef44b4f47fd', 'scorecardSectionItem=SCS_005', 'Scorecard Section Item SCS_005', 'scorecard_section_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2cf010d7ed60285efe8d6741edf28d52', 'scorecardSectionItem=SCS_006', 'Scorecard Section Item SCS_006', 'scorecard_section_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('fd3cb86a7dd8db0a9236e749d8dc86e9', 'scorecardSectionItem=SCS_007', 'Scorecard Section Item SCS_007', 'scorecard_section_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e4294e8a0ac37c9c8a976a1640202d89', 'scorecardSectionItem=SCS_008', 'Scorecard Section Item SCS_008', 'scorecard_section_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ad927061549481138e9d2b9a5d016baa', 'spendingItem=SPEND_001', 'Spending Item SPEND_001', 'spending_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f0ef54c9760d5f280c3abefbbb360f3d', 'spendingItem=SPEND_002', 'Spending Item SPEND_002', 'spending_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('49343994c1de52e53b556e0d38151459', 'spendingItem=SPEND_003', 'Spending Item SPEND_003', 'spending_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('3d4dac7ce385fb512a532989b5d73d7a', 'spendingItem=SPEND_004', 'Spending Item SPEND_004', 'spending_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('35208e3facd3a9d6360b7d82233770e1', 'statusItem=STATUS_001', 'Status Item STATUS_001', 'status_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d1b8ade16495ea17f1de36f848ab8666', 'statusItem=STATUS_002', 'Status Item STATUS_002', 'status_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('985e330782bda83514c791b676c170ab', 'statusItem=STATUS_003', 'Status Item STATUS_003', 'status_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e0787ee123344bc4f5d5cdddf3fb67fb', 'stepAction=ACTION_001', 'Step Action ACTION_001', 'step_action', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('66d447b3150f459e2a6be17029652678', 'stepAction=ACTION_002', 'Step Action ACTION_002', 'step_action', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a23930d0018b85901b124f2545290572', 'stepAction=ACTION_003', 'Step Action ACTION_003', 'step_action', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f4545e725216903bf5f609589e2dfb37', 'stepAction=ACTION_004', 'Step Action ACTION_004', 'step_action', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('321bd5596e2dac3ca6c9e471a100168b', 'stepAction=ACTION_005', 'Step Action ACTION_005', 'step_action', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5e5af06eba5dacecb0ea0f43d377a2e8', 'stepAction=ACTION_006', 'Step Action ACTION_006', 'step_action', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('76c922302ed8af4191403f6489df497a', 'stepAction=ACTION_007', 'Step Action ACTION_007', 'step_action', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('94960ae4fa87fd23838feec9f121c169', 'stepAction=ACTION_008', 'Step Action ACTION_008', 'step_action', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d201a30d4617151f272b236c0a3230aa', 'stepAction=ACTION_009', 'Step Action ACTION_009', 'step_action', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('fa90248fd988e983a92c787d0a7f758b', 'stepAction=ACTION_010', 'Step Action ACTION_010', 'step_action', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5e5aa25d649450de911ef9d8cbe42081', 'stepAction=ACTION_011', 'Step Action ACTION_011', 'step_action', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('dda50190d5be58af833d3bc9fed41664', 'stepAction=ACTION_012', 'Step Action ACTION_012', 'step_action', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('7cd7c196e399b7188d724171e6c45578', 'stepAction=ACTION_013', 'Step Action ACTION_013', 'step_action', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('133d5c88baa64136aab041c1d2e9ed53', 'stepAction=SUBMIT', 'Step Action Reference', 'step_action', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d9e41a8c446c11de98360015c5e6daf6', 'stepAction=SAVE_FOR_LATER', 'Step Action Reference', 'step_action', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d9e4231a446c11de98360015c5e6daf6', 'stepAction=SKIP', 'Step Action Reference', 'step_action', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e868767af5693cd8e29510d3fc568c94', 'supplierInvoiceRequestItem=SUPINVREQ_001', 'Supplier Invoice Request Item SUPINVREQ_001', 'supplier_invoice_request_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5c7f5981e1d3a7125d26ecf2f039beaa', 'supplierInvoiceRequestItem=SUPINVREQ_002', 'Supplier Invoice Request Item SUPINVREQ_002', 'supplier_invoice_request_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0c1d3bcb244d06cd04c86f8bc00e0757', 'supplierInvoiceRequestItem=SUPINVREQ_003', 'Supplier Invoice Request Item SUPINVREQ_003', 'supplier_invoice_request_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('7c52f063b0cd2c9074ce08509f08e801', 'supplierInvoiceRequestItem=SUPINVREQ_004', 'Supplier Invoice Request Item SUPINVREQ_004', 'supplier_invoice_request_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c32ec7e1cbeb4965e55e9cdf8943380d', 'supplierInvoiceRequestItem=SUPINVREQ_005', 'Supplier Invoice Request Item SUPINVREQ_005', 'supplier_invoice_request_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('10aac6645f5569c389ece2355b74aa22', 'supplierItem=SUP_001', 'Supplier Item SUP_001', 'supplier_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('efdaed5738c5eb9291df6e8ab86b86ae', 'supplierItem=SUP_002', 'Supplier Item SUP_002', 'supplier_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2e0399905a48e5618e393c863d5148b3', 'supplierItem=SUP_003', 'Supplier Item SUP_003', 'supplier_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('34086be7ecfb2efd2eca326931295ae9', 'supplierItem=SUP_004', 'Supplier Item SUP_004', 'supplier_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8a3cea6f3265ab893da58dc7cea08bd8', 'supplierItem=SUP_005', 'Supplier Item SUP_005', 'supplier_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('08954e418e3367c15965d074772a03c0', 'supplierItem=SUP_006', 'Supplier Item SUP_006', 'supplier_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e3817b2758d95f9f45b64857c903f88d', 'systemItem=SYS_001', 'System Item SYS_001', 'system_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ba22815a9227fee684ac1b02485762f0', 'systemItem=SYS_002', 'System Item SYS_002', 'system_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ac9335e4fdebd08c2b9529ee85b47c82', 'systemItem=SYS_003', 'System Item SYS_003', 'system_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('39422aeba3664a56bb881e5214e39aaf', 'tableItem=TBL_001', 'Table Item TBL_001', 'table_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8067ea0e652a1d3e06daf648b0191540', 'tableItem=TBL_002', 'Table Item TBL_002', 'table_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2fba61585f6cf242a408da8963c60dd5', 'tableItem=TBL_003', 'Table Item TBL_003', 'table_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ba65f27622c5124700cd2dfac21b62b9', 'taskItem=TASK_001', 'Task Item TASK_001', 'task_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('49ffe36d5f435b49d8ccc6774ee51235', 'taskItem=TASK_002', 'Task Item TASK_002', 'task_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c071cd9739e8fc17475ebf0cd2f37ec3', 'taskItem=TASK_003', 'Task Item TASK_003', 'task_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('fb8041e4703a827b4cdf44b59df8f8c0', 'taskItem=TASK_004', 'Task Item TASK_004', 'task_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4a8345e181efcb0d7404070f7309fa86', 'taskItem=TASK_005', 'Task Item TASK_005', 'task_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c734d38944b9d0c270ea6477ff331ff3', 'taskItem=TASK_006', 'Task Item TASK_006', 'task_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('12756b07e2cac30746495bf89aa21a05', 'taskItem=TASK_007', 'Task Item TASK_007', 'task_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('882c4f2244ad0c2a4d50be17da4f3829', 'taskItem=TASK_008', 'Task Item TASK_008', 'task_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('589952822e6ecc003c2de81af14703fd', 'taskItem=TASK_009', 'Task Item TASK_009', 'task_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('94a33faaf1dba0aa7d8f5714658d6004', 'taxItem=TAX_001', 'Tax Item TAX_001', 'tax_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('03a9ab180167d687f70d7866dcf61b0f', 'taxItem=TAX_002', 'Tax Item TAX_002', 'tax_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5d8f292afd8c78bfa0b6a57f6570a69b', 'taxItem=TAX_003', 'Tax Item TAX_003', 'tax_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('3795d6e315dab31d4d7af793c5e705a4', 'timeItem=TIME_001', 'Time Item TIME_001', 'time_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f82e7a0d2ec0d94d3c050580e430a7c0', 'timeItem=TIME_002', 'Time Item TIME_002', 'time_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('801baaf86e02c055fd9eed161927a80d', 'timeItem=TIME_003', 'Time Item TIME_003', 'time_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9ba651e3a6f0622190ae962e1a42d2cf', 'timeItem=TIME_004', 'Time Item TIME_004', 'time_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('61ab068f099f9d64ef613aaf8912a3df', 'timeItem=TIME_005', 'Time Item TIME_005', 'time_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e04cbb22eec6c3e9a9b06c618195a36c', 'timeItem=TIME_006', 'Time Item TIME_006', 'time_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('1b29e2d34f562d6e665c33b787c49ab0', 'timeItem=TIME_007', 'Time Item TIME_007', 'time_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('fce36e0cc6e971cdd2f0e19f72623272', 'timeItem=TIME_008', 'Time Item TIME_008', 'time_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('463ff3847421a134f882e9ee77fdeff8', 'timeOffRequestItem=TOR_001', 'Time Off Request Item TOR_001', 'time_off_request_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8d8ddc61679a75d68188498a9ca7075d', 'timeOffRequestItem=TOR_002', 'Time Off Request Item TOR_002', 'time_off_request_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('1e8b574ccb30005d95c2114e831a9629', 'timeOffRequestItem=TOR_003', 'Time Off Request Item TOR_003', 'time_off_request_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('fda87b46e55f8ba6736b256b959e9673', 'timeOffRequestItem=TOR_004', 'Time Off Request Item TOR_004', 'time_off_request_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9db68d6286d455ecacb06836e2850e5f', 'timeOffRequestItem=TOR_005', 'Time Off Request Item TOR_005', 'time_off_request_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('77421059040683e16af1565502468496', 'wageItem=WAGE_001', 'Wage Item WAGE_001', 'wage_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ab25e902341f0ba0701232d5cbe4cdb0', 'wageItem=WAGE_002', 'Wage Item WAGE_002', 'wage_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ffde6833d7f2f99ee0a648c441928829', 'wageItem=WAGE_003', 'Wage Item WAGE_003', 'wage_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ac8efcab5d67dfa18ce331d493394e09', 'wageItem=WAGE_004', 'Wage Item WAGE_004', 'wage_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('1f32b54e2f283c71d516ffebddc0021e', 'workOrderItem=WO_001', 'Work Order Item WO_001', 'work_order_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('742ecfa05bd284c43acd38c49065d08d', 'workOrderItem=WO_002', 'Work Order Item WO_002', 'work_order_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('cd8403c59b55c184df8327d78ada6352', 'workOrderItem=WO_003', 'Work Order Item WO_003', 'work_order_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ed6f714a68137ed74977b884f3818d0d', 'workOrderItem=WO_004', 'Work Order Item WO_004', 'work_order_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('acb82c03aca8bd69faed0436b4534d93', 'workOrderItem=WO_005', 'Work Order Item WO_005', 'work_order_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d5d0e3a3fd42e3435762cee4ad2d9e6c', 'workOrderItem=WO_006', 'Work Order Item WO_006', 'work_order_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('54e9a7bd77269efeb66fbedbb60274fe', 'worker=WRK_001', 'Worker WRK_001', 'worker', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e2728b1e35a3f520714fb45ea4de8dea', 'worker=WRK_002', 'Worker WRK_002', 'worker', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f820089da69e7b340950a0b19dfdae71', 'worker=WRK_003', 'Worker WRK_003', 'worker', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('892100a3e3d72004c13969a74929b46d', 'worker=WRK_004', 'Worker WRK_004', 'worker', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a73daa424458ce9edd13fc3e589e111b', 'worker=WRK_005', 'Worker WRK_005', 'worker', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d8c8d3538ced724f39f7b741baadb8de', 'worker=WRK_006', 'Worker WRK_006', 'worker', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Worker Item references for MCP API compatibility (maps to actual worker IDs in workers table)
('9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'workerItem=WRK_001', 'Worker Item WRK_001 (John Smith)', 'worker_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', 'workerItem=WRK_002', 'Worker Item WRK_002 (Sarah Johnson)', 'worker_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', 'workerItem=WRK_003', 'Worker Item WRK_003 (Robert Williams)', 'worker_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9f2c1a4e7b8d44e2a1c0b7e6d5f4a004', 'workerItem=WRK_004', 'Worker Item WRK_004', 'worker_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9f2c1a4e7b8d44e2a1c0b7e6d5f4a005', 'workerItem=WRK_005', 'Worker Item WRK_005', 'worker_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9f2c1a4e7b8d44e2a1c0b7e6d5f4a006', 'workerItem=WRK_006', 'Worker Item WRK_006', 'worker_item', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Event Type references for time tracking API
('a1b2c3d4e5f6789012345678901234a1', 'eventType=CLOCK_IN', 'Clock In Event Type', 'event_type', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a1b2c3d4e5f6789012345678901234a2', 'eventType=CLOCK_OUT', 'Clock Out Event Type', 'event_type', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a1b2c3d4e5f6789012345678901234a3', 'eventType=CHECK_IN', 'Check In Event Type', 'event_type', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a1b2c3d4e5f6789012345678901234a4', 'eventType=CHECK_OUT', 'Check Out Event Type', 'event_type', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Time Entry Code references
('b1c2d3e4f5a6789012345678901234b1', 'timeEntryCode=REGULAR_TIME', 'Regular Time Entry Code', 'time_entry_code', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b1c2d3e4f5a6789012345678901234b2', 'timeEntryCode=OVERTIME', 'Overtime Entry Code', 'time_entry_code', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b1c2d3e4f5a6789012345678901234b3', 'timeEntryCode=BREAK_TIME', 'Break Time Entry Code', 'time_entry_code', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Location references
('c1d2e3f4a5b6789012345678901234c1', 'location=MAIN_OFFICE', 'Main Office Location', 'location', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c1d2e3f4a5b6789012345678901234c2', 'location=REMOTE', 'Remote Work Location', 'location', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c1d2e3f4a5b6789012345678901234c3', 'location=BRANCH_OFFICE', 'Branch Office Location', 'location', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Business Unit references
('d1e2f3a4b5c6789012345678901234d1', 'businessUnit=ENGINEERING', 'Engineering Business Unit', 'business_unit', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d1e2f3a4b5c6789012345678901234d2', 'businessUnit=MARKETING', 'Marketing Business Unit', 'business_unit', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('d1e2f3a4b5c6789012345678901234d3', 'businessUnit=SALES', 'Sales Business Unit', 'business_unit', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Cost Center references
('e1f2a3b4c5d6789012345678901234e1', 'costCenter=DEVELOPMENT', 'Development Cost Center', 'cost_center', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e1f2a3b4c5d6789012345678901234e2', 'costCenter=OPERATIONS', 'Operations Cost Center', 'cost_center', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e1f2a3b4c5d6789012345678901234e3', 'costCenter=RESEARCH', 'Research Cost Center', 'cost_center', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Time Zone references
('f1a2b3c4d5e6789012345678901234f1', 'timeZone=AMERICA_LOS_ANGELES', 'America/Los_Angeles Time Zone', 'time_zone', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f1a2b3c4d5e6789012345678901234f2', 'timeZone=AMERICA_NEW_YORK', 'America/New_York Time Zone', 'time_zone', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f1a2b3c4d5e6789012345678901234f3', 'timeZone=UTC', 'UTC Time Zone', 'time_zone', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Worker Time Attestation references
('a2b3c4d5e6f789012345678901234aa1', 'attestation=OVERTIME_CONFIRM', 'Overtime Confirmation Attestation', 'attestation', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a2b3c4d5e6f789012345678901234aa2', 'attestation=BREAK_CONFIRM', 'Break Time Confirmation Attestation', 'attestation', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a2b3c4d5e6f789012345678901234aa3', 'attestation=SAFETY_CHECK', 'Safety Check Attestation', 'attestation', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Currency references
('c1e2a3b4c5d6789012345678901234c1', 'currency=USD', 'US Dollar Currency', 'currency', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c1e2a3b4c5d6789012345678901234c2', 'currency=EUR', 'Euro Currency', 'currency', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('c1e2a3b4c5d6789012345678901234c3', 'currency=GBP', 'British Pound Currency', 'currency', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));
-- Interview Feedback (interview_feedback)
INSERT INTO interview_feedback (feedback_id, interview_id, interviewer_id, rating, comments, recommendation, submitted_at, created_at, updated_at) VALUES
('dfa6641e178e737420ae5e61ea4b0c14', 'eda5c7ec2e3bb747d6661083d7773b5e', '54e9a7bd77269efeb66fbedbb60274fe', 4, 'Strong technical skills, especially in system design. Could improve communication of complex concepts.', 'Yes', datetime('2023-06-20 15:15:00'), datetime('2023-06-20 15:15:00'), datetime('2023-06-20 15:15:00')),
('332eaeca362237399860fbac20daf913', 'd94bb43ddaea3ac943c3b9bf7592096c', 'e2728b1e35a3f520714fb45ea4de8dea', 3, 'Good coding skills but struggled with some algorithm questions. Cultural fit seems positive.', 'Maybe', datetime('2023-06-25 12:15:00'), datetime('2023-06-25 12:15:00'), datetime('2023-06-25 12:15:00')),
('e10d525d4127d4060a0f4a9035ca7d0c', '811c3e312dd5eefb0a6680c37622fb47', 'f820089da69e7b340950a0b19dfdae71', 4, 'Excellent communication skills and relevant marketing experience. Good cultural fit.', 'Yes', datetime('2023-06-18 09:45:00'), datetime('2023-06-18 09:45:00'), datetime('2023-06-18 09:45:00')),
('02ee225b9fcb4bfa8a7496f6f798ddce', '90c271b1c739003ad8919ed17e056dcd', '892100a3e3d72004c13969a74929b46d', 5, 'Exceptional product management experience and vision. Excellent cultural fit.', 'Strong_Yes', datetime('2023-06-05 16:45:00'), datetime('2023-06-05 16:45:00'), datetime('2023-06-05 16:45:00'));

-- Job Changes (job_changes)
INSERT INTO job_changes (change_id, worker_id, old_position_id, new_position_id, old_organization_id, new_organization_id, change_type, status, effective_date, requested_at, approver_id, approved_at, created_at, updated_at) VALUES
('2df3cfef78d5bb0c2a43fff6aefe313d', 'e2728b1e35a3f520714fb45ea4de8dea', 'cb2f80bf1be2008af759e47c893f45f5', '13c6e10ea3b15c146c757f1901ed807a', '72ca36d6192d02defdd7eb7c510b2ec7', '72ca36d6192d02defdd7eb7c510b2ec7', 'Promotion', 'Approved', datetime('2023-08-01 00:00:00'), datetime('2023-07-05 10:00:00'), 1, datetime('2023-07-10 14:30:00'), datetime('2023-07-05 10:00:00'), datetime('2023-07-10 14:30:00')),
('19817ed71db8aadf37d3e31f346db0c2', 'f820089da69e7b340950a0b19dfdae71', '09b210049c3ea6a419089ac6f8aeee44', '9e4b67e127e5e5153d962767d7e99378', '7fdf03ea0380e34565d7b179ef00995d', '0acbea14be08b33a92fed63bd57752e1', 'Transfer', 'Pending', datetime('2023-09-01 00:00:00'), datetime('2023-07-15 11:30:00'), NULL, NULL, datetime('2023-07-15 11:30:00'), datetime('2023-07-15 11:30:00')),
('799cd9be4ddd401b5f7e4c0fafee114a', '892100a3e3d72004c13969a74929b46d', '9e4b67e127e5e5153d962767d7e99378', '09b210049c3ea6a419089ac6f8aeee44', '0acbea14be08b33a92fed63bd57752e1', '7fdf03ea0380e34565d7b179ef00995d', 'Demotion', 'Rejected', datetime('2023-08-01 00:00:00'), datetime('2023-07-01 09:15:00'), 4, datetime('2023-07-05 15:00:00'), datetime('2023-07-01 09:15:00'), datetime('2023-07-05 15:00:00'));

-- Administrative Options (administrative_options)
INSERT INTO administrative_options (option_id, job_change_id, pay_rate_type_id, pay_rate_type_descriptor, workers_comp_code_id, workers_comp_code_descriptor, fte, working_fte, paid_fte, default_weekly_hours, specify_working_fte, specify_paid_fte, position_worker_type_id, position_worker_type_descriptor, time_type_id, time_type_descriptor, assignment_type_id, assignment_type_descriptor, work_study_id, work_study_descriptor, first_day_of_work, notify_by, end_employment_date, expected_assignment_end_date, company_insider_types, created_at, updated_at) VALUES
('ADMIN_2df3cfef78d5bb0c2a43fff6aefe313d', '2df3cfef78d5bb0c2a43fff6aefe313d', 'PAYRATE_SALARY', 'Salary', 'WC_STANDARD', 'Standard Workers Compensation', 1.0, 1.0, 1.0, 40.0, 1, 1, 'WORKER_REGULAR', 'Regular Employee', 'TIME_FULLTIME', 'Full Time', 'ASSIGN_PRIMARY', 'Primary Job', NULL, NULL, datetime('2023-08-01 00:00:00'), datetime('2023-07-25 00:00:00'), NULL, NULL, '[]', datetime('2023-07-05 10:00:00'), datetime('2023-07-05 10:00:00')),
('ADMIN_19817ed71db8aadf37d3e31f346db0c2', '19817ed71db8aadf37d3e31f346db0c2', 'PAYRATE_SALARY', 'Salary', 'WC_STANDARD', 'Standard Workers Compensation', 1.0, 1.0, 1.0, 40.0, 1, 1, 'WORKER_REGULAR', 'Regular Employee', 'TIME_FULLTIME', 'Full Time', 'ASSIGN_PRIMARY', 'Primary Job', NULL, NULL, datetime('2023-09-01 00:00:00'), datetime('2023-08-15 00:00:00'), NULL, NULL, '[]', datetime('2023-07-15 11:30:00'), datetime('2023-07-15 11:30:00')),
('ADMIN_799cd9be4ddd401b5f7e4c0fafee114a', '799cd9be4ddd401b5f7e4c0fafee114a', 'PAYRATE_HOURLY', 'Hourly', 'WC_STANDARD', 'Standard Workers Compensation', 0.8, 0.8, 0.8, 32.0, 1, 1, 'WORKER_REGULAR', 'Regular Employee', 'TIME_PARTTIME', 'Part Time', 'ASSIGN_PRIMARY', 'Primary Job', NULL, NULL, datetime('2023-08-01 00:00:00'), datetime('2023-07-20 00:00:00'), NULL, NULL, '[]', datetime('2023-07-01 09:15:00'), datetime('2023-07-01 09:15:00'));

-- Organization Assignment Changes (organization_assignment_changes)
INSERT INTO organization_assignment_changes (change_id, worker_id, old_organization_id, new_organization_id, status, effective_date, requested_at, approver_id, approved_at, comments, created_at, updated_at) VALUES
-- Valid scenarios
('9a8d27d0cd8cc80a4090ca4dc4057c5b', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a005', 'e0a5bce39e8a40306b4ffca8cb2a8396', '0acbea14be08b33a92fed63bd57752e1', 'Approved', datetime('2023-08-15 00:00:00'), datetime('2023-07-10 10:45:00'), 4, datetime('2023-07-15 13:30:00'), 'Initial organization transfer approved by manager', datetime('2023-07-10 10:45:00'), datetime('2023-07-15 13:30:00')),
('dd62a2582d6ce9b1efb638486f9575a2', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', '72ca36d6192d02defdd7eb7c510b2ec7', '7fdf03ea0380e34565d7b179ef00995d', 'Pending', datetime('2023-09-01 00:00:00'), datetime('2023-07-20 09:30:00'), NULL, NULL, 'Pending manager review for department transfer', datetime('2023-07-20 09:30:00'), datetime('2023-07-20 09:30:00')),
-- Additional test data for negative scenarios
('2bdd9fcb9f3cc3c796b26d545a8703bf', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', '72ca36d6192d02defdd7eb7c510b2ec7', '0acbea14be08b33a92fed63bd57752e1', 'Rejected', datetime('2023-08-01 00:00:00'), datetime('2023-07-15 14:20:00'), 3, datetime('2023-07-18 16:45:00'), 'Transfer rejected due to budget constraints', datetime('2023-07-15 14:20:00'), datetime('2023-07-18 16:45:00')),
('dffb4f112c62a2ab3f98168131d4772f', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', '7fdf03ea0380e34565d7b179ef00995d', 'e0a5bce39e8a40306b4ffca8cb2a8396', 'Cancelled', datetime('2023-09-15 00:00:00'), datetime('2023-08-01 11:30:00'), NULL, NULL, 'Request cancelled by employee before approval', datetime('2023-08-01 11:30:00'), datetime('2023-08-05 09:15:00')),
('dc82be3f029cffa3316208df59913b0a', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a004', '0acbea14be08b33a92fed63bd57752e1', '72ca36d6192d02defdd7eb7c510b2ec7', 'Pending', datetime('2023-10-01 00:00:00'), datetime('2023-08-10 13:45:00'), NULL, NULL, 'Cross-company transfer pending executive approval', datetime('2023-08-10 13:45:00'), datetime('2023-08-10 13:45:00')),
('05b90e8472b6515078c98bec529b1af4', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a006', '72ca36d6192d02defdd7eb7c510b2ec7', 'b00bc992ef25f1a9a8d63291e20efc8d', 'Expired', datetime('2023-07-01 00:00:00'), datetime('2023-06-01 10:00:00'), NULL, NULL, 'Request expired due to no action within 30 days', datetime('2023-06-01 10:00:00'), datetime('2023-07-01 10:00:00')),
('6dbd05a6bef5b06e0d8a4c9e31478779', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', '7fdf03ea0380e34565d7b179ef00995d', 'f110c2ad94b69b230064a186c23327d2', 'Draft', datetime('2023-11-01 00:00:00'), datetime('2023-08-20 15:30:00'), NULL, NULL, 'Draft request not yet submitted', datetime('2023-08-20 15:30:00'), datetime('2023-08-20 15:30:00')),
('2b751c173af24cf24dd1e9026e6a1515', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', '0acbea14be08b33a92fed63bd57752e1', 'b00bc992ef25f1a9a8d63291e20efc8d', 'Approved', datetime('2023-08-30 00:00:00'), datetime('2023-08-05 12:15:00'), 1, datetime('2023-08-08 14:20:00'), 'Approved for department restructuring', datetime('2023-08-05 12:15:00'), datetime('2023-08-08 14:20:00')),
('619323c324f526de8c0db7c4482d7023', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', 'e0a5bce39e8a40306b4ffca8cb2a8396', '7fdf03ea0380e34565d7b179ef00995d', 'Under_Review', datetime('2023-09-20 00:00:00'), datetime('2023-08-25 16:00:00'), NULL, NULL, 'Currently under HR review for compliance', datetime('2023-08-25 16:00:00'), datetime('2023-08-25 16:00:00')),
('b27ed7af08016d445bbffd4ff286795c', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a005', 'f110c2ad94b69b230064a186c23327d2', 'e0a5bce39e8a40306b4ffca8cb2a8396', 'Pending_Approval', datetime('2023-10-15 00:00:00'), datetime('2023-09-01 09:45:00'), NULL, NULL, 'Waiting for final manager approval', datetime('2023-09-01 09:45:00'), datetime('2023-09-01 09:45:00'));

-- Business Process Instances (business_process_instances)
INSERT INTO business_process_instances (process_id, change_id, process_type, overall_status, initiated_by, initiated_at, completed_at, created_at, updated_at) VALUES
('BP_9a8d27d0cd8cc80a4090ca4dc4057c5b', '9a8d27d0cd8cc80a4090ca4dc4057c5b', 'Change Organization Assignment', 'Completed', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a005', datetime('2023-07-10 10:45:00'), datetime('2023-07-15 13:30:00'), datetime('2023-07-10 10:45:00'), datetime('2023-07-15 13:30:00')),
('BP_dd62a2582d6ce9b1efb638486f9575a2', 'dd62a2582d6ce9b1efb638486f9575a2', 'Change Organization Assignment', 'In Progress', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', datetime('2023-07-20 09:30:00'), NULL, datetime('2023-07-20 09:30:00'), datetime('2023-07-20 09:30:00')),
('BP_2bdd9fcb9f3cc3c796b26d545a8703bf', '2bdd9fcb9f3cc3c796b26d545a8703bf', 'Change Organization Assignment', 'Completed', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', datetime('2023-07-15 14:20:00'), datetime('2023-07-18 16:45:00'), datetime('2023-07-15 14:20:00'), datetime('2023-07-18 16:45:00')),
('BP_dffb4f112c62a2ab3f98168131d4772f', 'dffb4f112c62a2ab3f98168131d4772f', 'Change Organization Assignment', 'Cancelled', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', datetime('2023-08-01 11:30:00'), datetime('2023-08-05 09:15:00'), datetime('2023-08-01 11:30:00'), datetime('2023-08-05 09:15:00')),
('BP_dc82be3f029cffa3316208df59913b0a', 'dc82be3f029cffa3316208df59913b0a', 'Change Organization Assignment', 'In Progress', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a004', datetime('2023-08-10 13:45:00'), NULL, datetime('2023-08-10 13:45:00'), datetime('2023-08-10 13:45:00')),
('BP_05b90e8472b6515078c98bec529b1af4', '05b90e8472b6515078c98bec529b1af4', 'Change Organization Assignment', 'Expired', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a006', datetime('2023-06-01 10:00:00'), datetime('2023-07-01 10:00:00'), datetime('2023-06-01 10:00:00'), datetime('2023-07-01 10:00:00')),
('BP_6dbd05a6bef5b06e0d8a4c9e31478779', '6dbd05a6bef5b06e0d8a4c9e31478779', 'Change Organization Assignment', 'Draft', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', datetime('2023-08-20 15:30:00'), NULL, datetime('2023-08-20 15:30:00'), datetime('2023-08-20 15:30:00')),
('BP_2b751c173af24cf24dd1e9026e6a1515', '2b751c173af24cf24dd1e9026e6a1515', 'Change Organization Assignment', 'Completed', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', datetime('2023-08-05 12:15:00'), datetime('2023-08-08 14:20:00'), datetime('2023-08-05 12:15:00'), datetime('2023-08-08 14:20:00')),
('BP_619323c324f526de8c0db7c4482d7023', '619323c324f526de8c0db7c4482d7023', 'Change Organization Assignment', 'In Progress', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', datetime('2023-08-25 16:00:00'), NULL, datetime('2023-08-25 16:00:00'), datetime('2023-08-25 16:00:00')),
('BP_b27ed7af08016d445bbffd4ff286795c', 'b27ed7af08016d445bbffd4ff286795c', 'Change Organization Assignment', 'In Progress', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a005', datetime('2023-09-01 09:45:00'), NULL, datetime('2023-09-01 09:45:00'), datetime('2023-09-01 09:45:00'));

-- Business Process Actions (business_process_actions)
INSERT INTO business_process_actions (action_id, process_id, action_type_id, action_descriptor, performed_by, performed_at, comment, created_at, updated_at) VALUES
('e0787ee123344bc4f5d5cdddf3fb67fb', 'BP_9a8d27d0cd8cc80a4090ca4dc4057c5b', 'submit_action_001', 'Submit Organization Assignment Change', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a005', datetime('2023-07-10 10:45:00'), 'Initial submission for organization transfer', datetime('2023-07-10 10:45:00'), datetime('2023-07-10 10:45:00')),
('66d447b3150f459e2a6be17029652678', 'BP_9a8d27d0cd8cc80a4090ca4dc4057c5b', 'approve_action_001', 'Approve Organization Assignment Change', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a004', datetime('2023-07-15 13:30:00'), 'Approved after review', datetime('2023-07-15 13:30:00'), datetime('2023-07-15 13:30:00')),
('a23930d0018b85901b124f2545290572', 'BP_dd62a2582d6ce9b1efb638486f9575a2', 'submit_action_001', 'Submit Organization Assignment Change', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', datetime('2023-07-20 09:30:00'), 'Pending manager review for department transfer', datetime('2023-07-20 09:30:00'), datetime('2023-07-20 09:30:00')),
('f4545e725216903bf5f609589e2dfb37', 'BP_2bdd9fcb9f3cc3c796b26d545a8703bf', 'submit_action_001', 'Submit Organization Assignment Change', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', datetime('2023-07-15 14:20:00'), 'Request for cross-department transfer', datetime('2023-07-15 14:20:00'), datetime('2023-07-15 14:20:00')),
('321bd5596e2dac3ca6c9e471a100168b', 'BP_2bdd9fcb9f3cc3c796b26d545a8703bf', 'reject_action_001', 'Reject Organization Assignment Change', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', datetime('2023-07-18 16:45:00'), 'Rejected due to budget constraints', datetime('2023-07-18 16:45:00'), datetime('2023-07-18 16:45:00')),
('5e5af06eba5dacecb0ea0f43d377a2e8', 'BP_dffb4f112c62a2ab3f98168131d4772f', 'submit_action_001', 'Submit Organization Assignment Change', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', datetime('2023-08-01 11:30:00'), 'Request for organization change', datetime('2023-08-01 11:30:00'), datetime('2023-08-01 11:30:00')),
('76c922302ed8af4191403f6489df497a', 'BP_dffb4f112c62a2ab3f98168131d4772f', 'cancel_action_001', 'Cancel Organization Assignment Change', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', datetime('2023-08-05 09:15:00'), 'Employee cancelled request', datetime('2023-08-05 09:15:00'), datetime('2023-08-05 09:15:00')),
('94960ae4fa87fd23838feec9f121c169', 'BP_dc82be3f029cffa3316208df59913b0a', 'submit_action_001', 'Submit Organization Assignment Change', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a004', datetime('2023-08-10 13:45:00'), 'Cross-company transfer request', datetime('2023-08-10 13:45:00'), datetime('2023-08-10 13:45:00')),
('d201a30d4617151f272b236c0a3230aa', 'BP_05b90e8472b6515078c98bec529b1af4', 'submit_action_001', 'Submit Organization Assignment Change', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a006', datetime('2023-06-01 10:00:00'), 'Request expired without action', datetime('2023-06-01 10:00:00'), datetime('2023-06-01 10:00:00')),
('fa90248fd988e983a92c787d0a7f758b', 'BP_2b751c173af24cf24dd1e9026e6a1515', 'submit_action_001', 'Submit Organization Assignment Change', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', datetime('2023-08-05 12:15:00'), 'Department restructuring request', datetime('2023-08-05 12:15:00'), datetime('2023-08-05 12:15:00')),
('5e5aa25d649450de911ef9d8cbe42081', 'BP_2b751c173af24cf24dd1e9026e6a1515', 'approve_action_001', 'Approve Organization Assignment Change', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', datetime('2023-08-08 14:20:00'), 'Approved for restructuring', datetime('2023-08-08 14:20:00'), datetime('2023-08-08 14:20:00')),
('dda50190d5be58af833d3bc9fed41664', 'BP_619323c324f526de8c0db7c4482d7023', 'submit_action_001', 'Submit Organization Assignment Change', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', datetime('2023-08-25 16:00:00'), 'Under HR compliance review', datetime('2023-08-25 16:00:00'), datetime('2023-08-25 16:00:00')),
('7cd7c196e399b7188d724171e6c45578', 'BP_b27ed7af08016d445bbffd4ff286795c', 'submit_action_001', 'Submit Organization Assignment Change', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a005', datetime('2023-09-01 09:45:00'), 'Awaiting final approval', datetime('2023-09-01 09:45:00'), datetime('2023-09-01 09:45:00'));

-- Business Process Statuses (business_process_statuses)
INSERT INTO business_process_statuses (status_id, process_id, status_type_id, status_descriptor, set_at, set_by, created_at, updated_at) VALUES
('35208e3facd3a9d6360b7d82233770e1', 'BP_9a8d27d0cd8cc80a4090ca4dc4057c5b', 'submitted_status_001', 'Submitted', datetime('2023-07-10 10:45:00'), 'a73daa424458ce9edd13fc3e589e111b', datetime('2023-07-10 10:45:00'), datetime('2023-07-10 10:45:00')),
('d1b8ade16495ea17f1de36f848ab8666', 'BP_9a8d27d0cd8cc80a4090ca4dc4057c5b', 'approved_status_001', 'Approved', datetime('2023-07-15 13:30:00'), '892100a3e3d72004c13969a74929b46d', datetime('2023-07-15 13:30:00'), datetime('2023-07-15 13:30:00')),
('985e330782bda83514c791b676c170ab', 'BP_dd62a2582d6ce9b1efb638486f9575a2', 'submitted_status_001', 'Submitted', datetime('2023-07-20 09:30:00'), '54e9a7bd77269efeb66fbedbb60274fe', datetime('2023-07-20 09:30:00'), datetime('2023-07-20 09:30:00'));

-- Mentorships (mentorships)
INSERT INTO mentorships (mentorship_id, mentor_id, mentee_id, status, start_date, end_date, description, comment, mentor_type_id, event_id, created_at, updated_at) VALUES
('da65e9ad0bae740c144b18a85fa12a09', '54e9a7bd77269efeb66fbedbb60274fe', 'e2728b1e35a3f520714fb45ea4de8dea', 'Active', datetime('2023-03-01 00:00:00'), datetime('2023-12-31 00:00:00'), 'Senior engineering mentorship program', 'Looking forward to technical growth', 'TECH_da65e9ad0bae740c144b18a85fa12a09', 'MENTOR_EVENT_001', datetime('2023-02-25 14:00:00'), datetime('2023-02-25 14:00:00')),
('edb34ed136f0e127e0fd54cb4b7c2d0c', 'f820089da69e7b340950a0b19dfdae71', 'd8c8d3538ced724f39f7b741baadb8de', 'Closed', datetime('2023-02-01 00:00:00'), datetime('2023-06-30 00:00:00'), 'Marketing skills development program', 'Great experience learning marketing strategies', 'MARKETING_da65e9ad0bae740c144b18a85fa12a09', 'MENTOR_EVENT_002', datetime('2023-01-25 10:30:00'), datetime('2023-06-30 16:00:00')),
('d79ec170a04c17aa38eb614ac62940ca', '892100a3e3d72004c13969a74929b46d', 'a73daa424458ce9edd13fc3e589e111b', 'Pending', datetime('2023-08-01 00:00:00'), datetime('2024-02-01 00:00:00'), 'Cross-departmental leadership development', 'Excited about leadership development opportunity', 'LEADERSHIP_da65e9ad0bae740c144b18a85fa12a09', 'MENTOR_EVENT_003', datetime('2023-07-15 09:45:00'), datetime('2023-07-15 09:45:00'));

-- Time Clock Events (time_clock_events)
INSERT INTO time_clock_events (
    event_id, worker_id, event_type, event_type_id, event_timestamp, location,
    time_zone, time_entry_code, project, project_plan_task, position,
    business_unit, cost_center, job_profile, currency, override_rate,
    fund, grant, gift, program, region, allocation_pool, appropriation,
    custom_organization_01, custom_organization_02, custom_organization_03, custom_organization_04, custom_organization_05,
    custom_organization_06, custom_organization_07, custom_organization_08, custom_organization_09, custom_organization_10,
    custom_worktag_01, custom_worktag_02, custom_worktag_03, custom_worktag_04, custom_worktag_05,
    custom_worktag_06, custom_worktag_07, custom_worktag_08, custom_worktag_09, custom_worktag_10,
    custom_worktag_11, custom_worktag_12, custom_worktag_13, custom_worktag_14, custom_worktag_15,
    comment, reference_id
) VALUES
-- Events for 9f2c1a4e7b8d44e2a1c0b7e6d5f4a001 (John Smith) - January 2024
('tce_001_20240115_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-15 09:00:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_001', 'TASK_001', '13c6e10ea3b15c146c757f1901ed807a',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', NULL,
 'GENERAL_FUND', 'RESEARCH_GRANT', 'DONATION_001', 'DEV_PROGRAM', 'NORTH_AMERICA', 'DEFAULT_POOL', 'BUDGET_001',
 'ENG_DIVISION', 'PRODUCT_TEAM', 'DEV_UNIT', 'QA_TEAM', 'DEVOPS_TEAM',
 'SECURITY_TEAM', 'ARCH_GROUP', 'DATA_TEAM', 'PLATFORM_TEAM', 'INFRA_TEAM',
 'PRIORITY_HIGH', 'SPRINT_PLANNING', 'CODE_REVIEW', 'TESTING_PHASE', 'DOCUMENTATION',
 'BUG_FIXING', 'FEATURE_DEV', 'PERFORMANCE_OPT', 'SECURITY_AUDIT', 'DB_MIGRATION',
 'API_DEV', 'UI_UX_DESIGN', 'INTEGRATION_TEST', 'DEPLOYMENT', 'MONITORING_SETUP',
 'Clock in for regular work day', 'REF_tce_001_20240115_in'),
('tce_001_20240115_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-15 17:30:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_001', 'TASK_001', '13c6e10ea3b15c146c757f1901ed807a',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', NULL,
 'GENERAL_FUND', 'RESEARCH_GRANT', 'DONATION_001', 'DEV_PROGRAM', 'NORTH_AMERICA', 'DEFAULT_POOL', 'BUDGET_001',
 'ENG_DIVISION', 'PRODUCT_TEAM', 'DEV_UNIT', 'QA_TEAM', 'DEVOPS_TEAM',
 'SECURITY_TEAM', 'ARCH_GROUP', 'DATA_TEAM', 'PLATFORM_TEAM', 'INFRA_TEAM',
 'PRIORITY_HIGH', 'SPRINT_PLANNING', 'CODE_REVIEW', 'TESTING_PHASE', 'DOCUMENTATION',
 'BUG_FIXING', 'FEATURE_DEV', 'PERFORMANCE_OPT', 'SECURITY_AUDIT', 'DB_MIGRATION',
 'API_DEV', 'UI_UX_DESIGN', 'INTEGRATION_TEST', 'DEPLOYMENT', 'MONITORING_SETUP',
 'Clock out after regular work day', 'REF_tce_001_20240115_out'),
('tce_001_20240116_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-16 08:45:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', NULL, NULL, '13c6e10ea3b15c146c757f1901ed807a',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', NULL,
 NULL, NULL, NULL, NULL, NULL, NULL, NULL,
 NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL,
 NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL,
 NULL, NULL, NULL, NULL, NULL,
 'Regular clock in', 'REF_tce_001_20240116_in'),
('tce_001_20240116_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-16 17:15:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_001', 'TASK_001', '13c6e10ea3b15c146c757f1901ed807a',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', NULL,
 'GENERAL_FUND', 'RESEARCH_GRANT', 'DONATION_001', 'DEV_PROGRAM', 'NORTH_AMERICA', 'DEFAULT_POOL', 'BUDGET_001',
 'ENG_DIVISION', 'PRODUCT_TEAM', 'DEV_UNIT', 'QA_TEAM', 'DEVOPS_TEAM',
 'SECURITY_TEAM', 'ARCH_GROUP', 'DATA_TEAM', 'PLATFORM_TEAM', 'INFRA_TEAM',
 'PRIORITY_HIGH', 'SPRINT_PLANNING', 'CODE_REVIEW', 'TESTING_PHASE', 'DOCUMENTATION',
 'BUG_FIXING', 'FEATURE_DEV', 'PERFORMANCE_OPT', 'SECURITY_AUDIT', 'DB_MIGRATION',
 'API_DEV', 'UI_UX_DESIGN', 'INTEGRATION_TEST', 'DEPLOYMENT', 'MONITORING_SETUP',
 'Clock out after regular work day', 'REF_tce_001_20240116_out'),
('tce_001_20240117_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-17 09:15:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_002', 'TASK_002', '13c6e10ea3b15c146c757f1901ed807a',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', NULL,
 'GENERAL_FUND', 'RESEARCH_GRANT', 'DONATION_002', 'DEV_PROGRAM', 'NORTH_AMERICA', 'DEFAULT_POOL', 'BUDGET_002',
 'ENG_DIVISION', 'PRODUCT_TEAM', 'DEV_UNIT', 'QA_TEAM', 'DEVOPS_TEAM',
 'SECURITY_TEAM', 'ARCH_GROUP', 'DATA_TEAM', 'PLATFORM_TEAM', 'INFRA_TEAM',
 'PRIORITY_MEDIUM', 'BACKLOG_GROOMING', 'CODE_REVIEW', 'TESTING_PHASE', 'DOCUMENTATION',
 'BUG_FIXING', 'FEATURE_DEV', 'PERFORMANCE_OPT', 'SECURITY_AUDIT', 'DB_MIGRATION',
 'API_DEV', 'UI_UX_DESIGN', 'INTEGRATION_TEST', 'DEPLOYMENT', 'MONITORING_SETUP',
 'Clock in for project work', 'REF_tce_001_20240117_in'),
('tce_001_20240117_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-17 18:00:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'OVERTIME', 'PROJ_002', 'TASK_002', '13c6e10ea3b15c146c757f1901ed807a',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', 1.5,
 'GENERAL_FUND', 'RESEARCH_GRANT', 'DONATION_002', 'DEV_PROGRAM', 'NORTH_AMERICA', 'DEFAULT_POOL', 'BUDGET_002',
 'ENG_DIVISION', 'PRODUCT_TEAM', 'DEV_UNIT', 'QA_TEAM', 'DEVOPS_TEAM',
 'SECURITY_TEAM', 'ARCH_GROUP', 'DATA_TEAM', 'PLATFORM_TEAM', 'INFRA_TEAM',
 'PRIORITY_MEDIUM', 'BACKLOG_GROOMING', 'CODE_REVIEW', 'TESTING_PHASE', 'DOCUMENTATION',
 'BUG_FIXING', 'FEATURE_DEV', 'PERFORMANCE_OPT', 'SECURITY_AUDIT', 'DB_MIGRATION',
 'API_DEV', 'UI_UX_DESIGN', 'INTEGRATION_TEST', 'DEPLOYMENT', 'MONITORING_SETUP',
 'Clock out after overtime work', 'REF_tce_001_20240117_out'),
('tce_001_20240118_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-18 08:30:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_003', 'TASK_003', '13c6e10ea3b15c146c757f1901ed807a',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', NULL,
 'GENERAL_FUND', 'INNOVATION_GRANT', 'DONATION_003', 'INNOVATION_PROGRAM', 'NORTH_AMERICA', 'INNOVATION_POOL', 'BUDGET_003',
 'ENG_DIVISION', 'INNOVATION_TEAM', 'DEV_UNIT', 'QA_TEAM', 'DEVOPS_TEAM',
 'SECURITY_TEAM', 'ARCH_GROUP', 'DATA_TEAM', 'PLATFORM_TEAM', 'INFRA_TEAM',
 'PRIORITY_HIGH', 'INNOVATION_SPRINT', 'PROTOTYPE_DEV', 'TESTING_PHASE', 'DOCUMENTATION',
 'BUG_FIXING', 'FEATURE_DEV', 'PERFORMANCE_OPT', 'SECURITY_AUDIT', 'DB_MIGRATION',
 'API_DEV', 'UI_UX_DESIGN', 'INTEGRATION_TEST', 'DEPLOYMENT', 'MONITORING_SETUP',
 'Clock in for innovation project', 'REF_tce_001_20240118_in'),
('tce_001_20240118_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-18 17:45:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_003', 'TASK_003', '13c6e10ea3b15c146c757f1901ed807a',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', NULL,
 'GENERAL_FUND', 'INNOVATION_GRANT', 'DONATION_003', 'INNOVATION_PROGRAM', 'NORTH_AMERICA', 'INNOVATION_POOL', 'BUDGET_003',
 'ENG_DIVISION', 'INNOVATION_TEAM', 'DEV_UNIT', 'QA_TEAM', 'DEVOPS_TEAM',
 'SECURITY_TEAM', 'ARCH_GROUP', 'DATA_TEAM', 'PLATFORM_TEAM', 'INFRA_TEAM',
 'PRIORITY_HIGH', 'INNOVATION_SPRINT', 'PROTOTYPE_DEV', 'TESTING_PHASE', 'DOCUMENTATION',
 'BUG_FIXING', 'FEATURE_DEV', 'PERFORMANCE_OPT', 'SECURITY_AUDIT', 'DB_MIGRATION',
 'API_DEV', 'UI_UX_DESIGN', 'INTEGRATION_TEST', 'DEPLOYMENT', 'MONITORING_SETUP',
 'Clock out after innovation work', 'REF_tce_001_20240118_out'),
('tce_001_20240119_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-19 09:00:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_001', 'TASK_001', '13c6e10ea3b15c146c757f1901ed807a',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', NULL,
 'GENERAL_FUND', 'RESEARCH_GRANT', 'DONATION_001', 'DEV_PROGRAM', 'NORTH_AMERICA', 'DEFAULT_POOL', 'BUDGET_001',
 'ENG_DIVISION', 'PRODUCT_TEAM', 'DEV_UNIT', 'QA_TEAM', 'DEVOPS_TEAM',
 'SECURITY_TEAM', 'ARCH_GROUP', 'DATA_TEAM', 'PLATFORM_TEAM', 'INFRA_TEAM',
 'PRIORITY_HIGH', 'SPRINT_PLANNING', 'CODE_REVIEW', 'TESTING_PHASE', 'DOCUMENTATION',
 'BUG_FIXING', 'FEATURE_DEV', 'PERFORMANCE_OPT', 'SECURITY_AUDIT', 'DB_MIGRATION',
 'API_DEV', 'UI_UX_DESIGN', 'INTEGRATION_TEST', 'DEPLOYMENT', 'MONITORING_SETUP',
 'Clock in for regular work day', 'REF_tce_001_20240119_in'),
('tce_001_20240119_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-19 17:00:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_001', 'TASK_001', '13c6e10ea3b15c146c757f1901ed807a',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', NULL,
 'GENERAL_FUND', 'RESEARCH_GRANT', 'DONATION_001', 'DEV_PROGRAM', 'NORTH_AMERICA', 'DEFAULT_POOL', 'BUDGET_001',
 'ENG_DIVISION', 'PRODUCT_TEAM', 'DEV_UNIT', 'QA_TEAM', 'DEVOPS_TEAM',
 'SECURITY_TEAM', 'ARCH_GROUP', 'DATA_TEAM', 'PLATFORM_TEAM', 'INFRA_TEAM',
 'PRIORITY_HIGH', 'SPRINT_PLANNING', 'CODE_REVIEW', 'TESTING_PHASE', 'DOCUMENTATION',
 'BUG_FIXING', 'FEATURE_DEV', 'PERFORMANCE_OPT', 'SECURITY_AUDIT', 'DB_MIGRATION',
 'API_DEV', 'UI_UX_DESIGN', 'INTEGRATION_TEST', 'DEPLOYMENT', 'MONITORING_SETUP',
 'Clock out after regular work day', 'REF_tce_001_20240119_out'),
-- Events for 9f2c1a4e7b8d44e2a1c0b7e6d5f4a002 (Sarah Johnson) - January 2024
('tce_002_20240115_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-15 08:30:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_004', 'TASK_004', 'cb2f80bf1be2008af759e47c893f45f5',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', NULL,
 'MARKETING_FUND', 'BRAND_GRANT', 'DONATION_004', 'MARKETING_PROGRAM', 'NORTH_AMERICA', 'MARKETING_POOL', 'BUDGET_004',
 'MARKETING_DIVISION', 'BRAND_TEAM', 'CAMPAIGN_UNIT', 'CREATIVE_TEAM', 'DIGITAL_TEAM',
 'ANALYTICS_TEAM', 'CONTENT_GROUP', 'SOCIAL_TEAM', 'EMAIL_TEAM', 'SEO_TEAM',
 'PRIORITY_HIGH', 'CAMPAIGN_LAUNCH', 'CONTENT_CREATION', 'REVIEW_PHASE', 'DOCUMENTATION',
 'BRAND_GUIDELINES', 'CREATIVE_DEV', 'PERFORMANCE_TRACKING', 'COMPLIANCE_CHECK', 'BUDGET_REVIEW',
 'SOCIAL_MEDIA', 'EMAIL_MARKETING', 'SEO_OPTIMIZATION', 'CAMPAIGN_DEPLOY', 'ANALYTICS_SETUP',
 'Clock in for marketing campaign work', 'REF_tce_002_20240115_in'),
('tce_002_20240115_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-15 17:00:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_004', 'TASK_004', 'cb2f80bf1be2008af759e47c893f45f5',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', NULL,
 'MARKETING_FUND', 'BRAND_GRANT', 'DONATION_004', 'MARKETING_PROGRAM', 'NORTH_AMERICA', 'MARKETING_POOL', 'BUDGET_004',
 'MARKETING_DIVISION', 'BRAND_TEAM', 'CAMPAIGN_UNIT', 'CREATIVE_TEAM', 'DIGITAL_TEAM',
 'ANALYTICS_TEAM', 'CONTENT_GROUP', 'SOCIAL_TEAM', 'EMAIL_TEAM', 'SEO_TEAM',
 'PRIORITY_HIGH', 'CAMPAIGN_LAUNCH', 'CONTENT_CREATION', 'REVIEW_PHASE', 'DOCUMENTATION',
 'BRAND_GUIDELINES', 'CREATIVE_DEV', 'PERFORMANCE_TRACKING', 'COMPLIANCE_CHECK', 'BUDGET_REVIEW',
 'SOCIAL_MEDIA', 'EMAIL_MARKETING', 'SEO_OPTIMIZATION', 'CAMPAIGN_DEPLOY', 'ANALYTICS_SETUP',
 'Clock out after marketing campaign work', 'REF_tce_002_20240115_out'),
('tce_002_20240116_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-16 08:45:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_005', 'TASK_005', 'cb2f80bf1be2008af759e47c893f45f5',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', NULL,
 'MARKETING_FUND', 'DIGITAL_GRANT', 'DONATION_005', 'DIGITAL_PROGRAM', 'NORTH_AMERICA', 'DIGITAL_POOL', 'BUDGET_005',
 'MARKETING_DIVISION', 'DIGITAL_TEAM', 'CAMPAIGN_UNIT', 'CREATIVE_TEAM', 'DIGITAL_TEAM',
 'ANALYTICS_TEAM', 'CONTENT_GROUP', 'SOCIAL_TEAM', 'EMAIL_TEAM', 'SEO_TEAM',
 'PRIORITY_MEDIUM', 'DIGITAL_STRATEGY', 'CONTENT_PLANNING', 'REVIEW_PHASE', 'DOCUMENTATION',
 'BRAND_GUIDELINES', 'CREATIVE_DEV', 'PERFORMANCE_TRACKING', 'COMPLIANCE_CHECK', 'BUDGET_REVIEW',
 'SOCIAL_MEDIA', 'EMAIL_MARKETING', 'SEO_OPTIMIZATION', 'CAMPAIGN_DEPLOY', 'ANALYTICS_SETUP',
 'Clock in for digital strategy work', 'REF_tce_002_20240116_in'),
('tce_002_20240116_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-16 16:45:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_005', 'TASK_005', 'cb2f80bf1be2008af759e47c893f45f5',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', NULL,
 'MARKETING_FUND', 'DIGITAL_GRANT', 'DONATION_005', 'DIGITAL_PROGRAM', 'NORTH_AMERICA', 'DIGITAL_POOL', 'BUDGET_005',
 'MARKETING_DIVISION', 'DIGITAL_TEAM', 'CAMPAIGN_UNIT', 'CREATIVE_TEAM', 'DIGITAL_TEAM',
 'ANALYTICS_TEAM', 'CONTENT_GROUP', 'SOCIAL_TEAM', 'EMAIL_TEAM', 'SEO_TEAM',
 'PRIORITY_MEDIUM', 'DIGITAL_STRATEGY', 'CONTENT_PLANNING', 'REVIEW_PHASE', 'DOCUMENTATION',
 'BRAND_GUIDELINES', 'CREATIVE_DEV', 'PERFORMANCE_TRACKING', 'COMPLIANCE_CHECK', 'BUDGET_REVIEW',
 'SOCIAL_MEDIA', 'EMAIL_MARKETING', 'SEO_OPTIMIZATION', 'CAMPAIGN_DEPLOY', 'ANALYTICS_SETUP',
 'Clock out after digital strategy work', 'REF_tce_002_20240116_out'),
('tce_002_20240117_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-17 09:00:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_006', 'TASK_006', 'cb2f80bf1be2008af759e47c893f45f5',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', NULL,
 'MARKETING_FUND', 'ANALYTICS_GRANT', 'DONATION_006', 'ANALYTICS_PROGRAM', 'NORTH_AMERICA', 'ANALYTICS_POOL', 'BUDGET_006',
 'MARKETING_DIVISION', 'ANALYTICS_TEAM', 'CAMPAIGN_UNIT', 'CREATIVE_TEAM', 'DIGITAL_TEAM',
 'ANALYTICS_TEAM', 'CONTENT_GROUP', 'SOCIAL_TEAM', 'EMAIL_TEAM', 'SEO_TEAM',
 'PRIORITY_HIGH', 'DATA_ANALYSIS', 'REPORTING', 'REVIEW_PHASE', 'DOCUMENTATION',
 'BRAND_GUIDELINES', 'CREATIVE_DEV', 'PERFORMANCE_TRACKING', 'COMPLIANCE_CHECK', 'BUDGET_REVIEW',
 'SOCIAL_MEDIA', 'EMAIL_MARKETING', 'SEO_OPTIMIZATION', 'CAMPAIGN_DEPLOY', 'ANALYTICS_SETUP',
 'Clock in for analytics work', 'REF_tce_002_20240117_in'),
('tce_002_20240117_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-17 17:30:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_006', 'TASK_006', 'cb2f80bf1be2008af759e47c893f45f5',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', NULL,
 'MARKETING_FUND', 'ANALYTICS_GRANT', 'DONATION_006', 'ANALYTICS_PROGRAM', 'NORTH_AMERICA', 'ANALYTICS_POOL', 'BUDGET_006',
 'MARKETING_DIVISION', 'ANALYTICS_TEAM', 'CAMPAIGN_UNIT', 'CREATIVE_TEAM', 'DIGITAL_TEAM',
 'ANALYTICS_TEAM', 'CONTENT_GROUP', 'SOCIAL_TEAM', 'EMAIL_TEAM', 'SEO_TEAM',
 'PRIORITY_HIGH', 'DATA_ANALYSIS', 'REPORTING', 'REVIEW_PHASE', 'DOCUMENTATION',
 'BRAND_GUIDELINES', 'CREATIVE_DEV', 'PERFORMANCE_TRACKING', 'COMPLIANCE_CHECK', 'BUDGET_REVIEW',
 'SOCIAL_MEDIA', 'EMAIL_MARKETING', 'SEO_OPTIMIZATION', 'CAMPAIGN_DEPLOY', 'ANALYTICS_SETUP',
 'Clock out after analytics work', 'REF_tce_002_20240117_out'),
('tce_002_20240118_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-18 08:15:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_004', 'TASK_004', 'cb2f80bf1be2008af759e47c893f45f5',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', NULL,
 'MARKETING_FUND', 'BRAND_GRANT', 'DONATION_004', 'MARKETING_PROGRAM', 'NORTH_AMERICA', 'MARKETING_POOL', 'BUDGET_004',
 'MARKETING_DIVISION', 'BRAND_TEAM', 'CAMPAIGN_UNIT', 'CREATIVE_TEAM', 'DIGITAL_TEAM',
 'ANALYTICS_TEAM', 'CONTENT_GROUP', 'SOCIAL_TEAM', 'EMAIL_TEAM', 'SEO_TEAM',
 'PRIORITY_HIGH', 'CAMPAIGN_LAUNCH', 'CONTENT_CREATION', 'REVIEW_PHASE', 'DOCUMENTATION',
 'BRAND_GUIDELINES', 'CREATIVE_DEV', 'PERFORMANCE_TRACKING', 'COMPLIANCE_CHECK', 'BUDGET_REVIEW',
 'SOCIAL_MEDIA', 'EMAIL_MARKETING', 'SEO_OPTIMIZATION', 'CAMPAIGN_DEPLOY', 'ANALYTICS_SETUP',
 'Clock in for campaign finalization', 'REF_tce_002_20240118_in'),
('tce_002_20240118_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-18 16:30:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_004', 'TASK_004', 'cb2f80bf1be2008af759e47c893f45f5',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', NULL,
 'MARKETING_FUND', 'BRAND_GRANT', 'DONATION_004', 'MARKETING_PROGRAM', 'NORTH_AMERICA', 'MARKETING_POOL', 'BUDGET_004',
 'MARKETING_DIVISION', 'BRAND_TEAM', 'CAMPAIGN_UNIT', 'CREATIVE_TEAM', 'DIGITAL_TEAM',
 'ANALYTICS_TEAM', 'CONTENT_GROUP', 'SOCIAL_TEAM', 'EMAIL_TEAM', 'SEO_TEAM',
 'PRIORITY_HIGH', 'CAMPAIGN_LAUNCH', 'CONTENT_CREATION', 'REVIEW_PHASE', 'DOCUMENTATION',
 'BRAND_GUIDELINES', 'CREATIVE_DEV', 'PERFORMANCE_TRACKING', 'COMPLIANCE_CHECK', 'BUDGET_REVIEW',
 'SOCIAL_MEDIA', 'EMAIL_MARKETING', 'SEO_OPTIMIZATION', 'CAMPAIGN_DEPLOY', 'ANALYTICS_SETUP',
 'Clock out after campaign finalization', 'REF_tce_002_20240118_out'),
('tce_002_20240119_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-19 08:45:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_007', 'TASK_007', 'cb2f80bf1be2008af759e47c893f45f5',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', NULL,
 'MARKETING_FUND', 'CONTENT_GRANT', 'DONATION_007', 'CONTENT_PROGRAM', 'NORTH_AMERICA', 'CONTENT_POOL', 'BUDGET_007',
 'MARKETING_DIVISION', 'CONTENT_GROUP', 'CAMPAIGN_UNIT', 'CREATIVE_TEAM', 'DIGITAL_TEAM',
 'ANALYTICS_TEAM', 'CONTENT_GROUP', 'SOCIAL_TEAM', 'EMAIL_TEAM', 'SEO_TEAM',
 'PRIORITY_MEDIUM', 'CONTENT_STRATEGY', 'CONTENT_CREATION', 'REVIEW_PHASE', 'DOCUMENTATION',
 'BRAND_GUIDELINES', 'CREATIVE_DEV', 'PERFORMANCE_TRACKING', 'COMPLIANCE_CHECK', 'BUDGET_REVIEW',
 'SOCIAL_MEDIA', 'EMAIL_MARKETING', 'SEO_OPTIMIZATION', 'CAMPAIGN_DEPLOY', 'ANALYTICS_SETUP',
 'Clock in for content strategy work', 'REF_tce_002_20240119_in'),
('tce_002_20240119_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a002', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-19 17:15:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_007', 'TASK_007', 'cb2f80bf1be2008af759e47c893f45f5',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', NULL,
 'MARKETING_FUND', 'CONTENT_GRANT', 'DONATION_007', 'CONTENT_PROGRAM', 'NORTH_AMERICA', 'CONTENT_POOL', 'BUDGET_007',
 'MARKETING_DIVISION', 'CONTENT_GROUP', 'CAMPAIGN_UNIT', 'CREATIVE_TEAM', 'DIGITAL_TEAM',
 'ANALYTICS_TEAM', 'CONTENT_GROUP', 'SOCIAL_TEAM', 'EMAIL_TEAM', 'SEO_TEAM',
 'PRIORITY_MEDIUM', 'CONTENT_STRATEGY', 'CONTENT_CREATION', 'REVIEW_PHASE', 'DOCUMENTATION',
 'BRAND_GUIDELINES', 'CREATIVE_DEV', 'PERFORMANCE_TRACKING', 'COMPLIANCE_CHECK', 'BUDGET_REVIEW',
 'SOCIAL_MEDIA', 'EMAIL_MARKETING', 'SEO_OPTIMIZATION', 'CAMPAIGN_DEPLOY', 'ANALYTICS_SETUP',
 'Clock out after content strategy work', 'REF_tce_002_20240119_out'),
-- Events for 9f2c1a4e7b8d44e2a1c0b7e6d5f4a003 (Robert Williams) - January 2024
('tce_003_20240115_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-15 09:30:00'), 'Remote',
 'AMERICA_NEW_YORK', 'REMOTE_TIME', 'PROJ_008', 'TASK_008', '09b210049c3ea6a419089ac6f8aeee44',
 'SALES', 'SALES_OPS', 'SALES_MANAGER', 'USD', NULL,
 'SALES_FUND', 'TERRITORY_GRANT', 'DONATION_008', 'SALES_PROGRAM', 'EAST_COAST', 'SALES_POOL', 'BUDGET_008',
 'SALES_DIVISION', 'TERRITORY_TEAM', 'ACCOUNT_UNIT', 'LEAD_TEAM', 'SUPPORT_TEAM',
 'TRAINING_TEAM', 'STRATEGY_GROUP', 'CRM_TEAM', 'FORECAST_TEAM', 'PARTNER_TEAM',
 'PRIORITY_HIGH', 'TERRITORY_MGMT', 'CLIENT_MEETINGS', 'PROPOSAL_PHASE', 'DOCUMENTATION',
 'LEAD_QUALIFICATION', 'DEAL_CLOSING', 'PIPELINE_REVIEW', 'COMPLIANCE_CHECK', 'FORECAST_UPDATE',
 'CRM_UPDATE', 'PARTNER_OUTREACH', 'TRAINING_SESSION', 'STRATEGY_PLANNING', 'REPORTING',
 'Remote clock in for territory management', 'REF_tce_003_20240115_in'),
('tce_003_20240115_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-15 18:00:00'), 'Remote',
 'AMERICA_NEW_YORK', 'REMOTE_TIME', 'PROJ_008', 'TASK_008', '09b210049c3ea6a419089ac6f8aeee44',
 'SALES', 'SALES_OPS', 'SALES_MANAGER', 'USD', NULL,
 'SALES_FUND', 'TERRITORY_GRANT', 'DONATION_008', 'SALES_PROGRAM', 'EAST_COAST', 'SALES_POOL', 'BUDGET_008',
 'SALES_DIVISION', 'TERRITORY_TEAM', 'ACCOUNT_UNIT', 'LEAD_TEAM', 'SUPPORT_TEAM',
 'TRAINING_TEAM', 'STRATEGY_GROUP', 'CRM_TEAM', 'FORECAST_TEAM', 'PARTNER_TEAM',
 'PRIORITY_HIGH', 'TERRITORY_MGMT', 'CLIENT_MEETINGS', 'PROPOSAL_PHASE', 'DOCUMENTATION',
 'LEAD_QUALIFICATION', 'DEAL_CLOSING', 'PIPELINE_REVIEW', 'COMPLIANCE_CHECK', 'FORECAST_UPDATE',
 'CRM_UPDATE', 'PARTNER_OUTREACH', 'TRAINING_SESSION', 'STRATEGY_PLANNING', 'REPORTING',
 'Remote clock out after territory management', 'REF_tce_003_20240115_out'),
('tce_003_20240116_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-16 09:00:00'), 'Remote',
 'AMERICA_NEW_YORK', 'REMOTE_TIME', 'PROJ_009', 'TASK_009', '09b210049c3ea6a419089ac6f8aeee44',
 'SALES', 'SALES_OPS', 'SALES_MANAGER', 'USD', NULL,
 'SALES_FUND', 'ENTERPRISE_GRANT', 'DONATION_009', 'ENTERPRISE_PROGRAM', 'EAST_COAST', 'ENTERPRISE_POOL', 'BUDGET_009',
 'SALES_DIVISION', 'ENTERPRISE_TEAM', 'ACCOUNT_UNIT', 'LEAD_TEAM', 'SUPPORT_TEAM',
 'TRAINING_TEAM', 'STRATEGY_GROUP', 'CRM_TEAM', 'FORECAST_TEAM', 'PARTNER_TEAM',
 'PRIORITY_HIGH', 'ENTERPRISE_SALES', 'CLIENT_MEETINGS', 'PROPOSAL_PHASE', 'DOCUMENTATION',
 'LEAD_QUALIFICATION', 'DEAL_CLOSING', 'PIPELINE_REVIEW', 'COMPLIANCE_CHECK', 'FORECAST_UPDATE',
 'CRM_UPDATE', 'PARTNER_OUTREACH', 'TRAINING_SESSION', 'STRATEGY_PLANNING', 'REPORTING',
 'Remote clock in for enterprise sales', 'REF_tce_003_20240116_in'),
('tce_003_20240116_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-16 17:45:00'), 'Remote',
 'AMERICA_NEW_YORK', 'REMOTE_TIME', 'PROJ_009', 'TASK_009', '09b210049c3ea6a419089ac6f8aeee44',
 'SALES', 'SALES_OPS', 'SALES_MANAGER', 'USD', NULL,
 'SALES_FUND', 'ENTERPRISE_GRANT', 'DONATION_009', 'ENTERPRISE_PROGRAM', 'EAST_COAST', 'ENTERPRISE_POOL', 'BUDGET_009',
 'SALES_DIVISION', 'ENTERPRISE_TEAM', 'ACCOUNT_UNIT', 'LEAD_TEAM', 'SUPPORT_TEAM',
 'TRAINING_TEAM', 'STRATEGY_GROUP', 'CRM_TEAM', 'FORECAST_TEAM', 'PARTNER_TEAM',
 'PRIORITY_HIGH', 'ENTERPRISE_SALES', 'CLIENT_MEETINGS', 'PROPOSAL_PHASE', 'DOCUMENTATION',
 'LEAD_QUALIFICATION', 'DEAL_CLOSING', 'PIPELINE_REVIEW', 'COMPLIANCE_CHECK', 'FORECAST_UPDATE',
 'CRM_UPDATE', 'PARTNER_OUTREACH', 'TRAINING_SESSION', 'STRATEGY_PLANNING', 'REPORTING',
 'Remote clock out after enterprise sales', 'REF_tce_003_20240116_out'),
('tce_003_20240117_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-17 09:15:00'), 'Remote',
 'AMERICA_NEW_YORK', 'REMOTE_TIME', 'PROJ_010', 'TASK_010', '09b210049c3ea6a419089ac6f8aeee44',
 'SALES', 'SALES_OPS', 'SALES_MANAGER', 'USD', NULL,
 'SALES_FUND', 'PARTNER_GRANT', 'DONATION_010', 'PARTNER_PROGRAM', 'EAST_COAST', 'PARTNER_POOL', 'BUDGET_010',
 'SALES_DIVISION', 'PARTNER_TEAM', 'ACCOUNT_UNIT', 'LEAD_TEAM', 'SUPPORT_TEAM',
 'TRAINING_TEAM', 'STRATEGY_GROUP', 'CRM_TEAM', 'FORECAST_TEAM', 'PARTNER_TEAM',
 'PRIORITY_MEDIUM', 'PARTNER_MGMT', 'CHANNEL_MEETINGS', 'PROPOSAL_PHASE', 'DOCUMENTATION',
 'LEAD_QUALIFICATION', 'DEAL_CLOSING', 'PIPELINE_REVIEW', 'COMPLIANCE_CHECK', 'FORECAST_UPDATE',
 'CRM_UPDATE', 'PARTNER_OUTREACH', 'TRAINING_SESSION', 'STRATEGY_PLANNING', 'REPORTING',
 'Remote clock in for partner management', 'REF_tce_003_20240117_in'),
('tce_003_20240117_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-17 18:30:00'), 'Remote',
 'AMERICA_NEW_YORK', 'REMOTE_TIME', 'PROJ_010', 'TASK_010', '09b210049c3ea6a419089ac6f8aeee44',
 'SALES', 'SALES_OPS', 'SALES_MANAGER', 'USD', 1.5,
 'SALES_FUND', 'PARTNER_GRANT', 'DONATION_010', 'PARTNER_PROGRAM', 'EAST_COAST', 'PARTNER_POOL', 'BUDGET_010',
 'SALES_DIVISION', 'PARTNER_TEAM', 'ACCOUNT_UNIT', 'LEAD_TEAM', 'SUPPORT_TEAM',
 'TRAINING_TEAM', 'STRATEGY_GROUP', 'CRM_TEAM', 'FORECAST_TEAM', 'PARTNER_TEAM',
 'PRIORITY_MEDIUM', 'PARTNER_MGMT', 'CHANNEL_MEETINGS', 'PROPOSAL_PHASE', 'DOCUMENTATION',
 'LEAD_QUALIFICATION', 'DEAL_CLOSING', 'PIPELINE_REVIEW', 'COMPLIANCE_CHECK', 'FORECAST_UPDATE',
 'CRM_UPDATE', 'PARTNER_OUTREACH', 'TRAINING_SESSION', 'STRATEGY_PLANNING', 'REPORTING',
 'Remote clock out after overtime partner work', 'REF_tce_003_20240117_out'),
('tce_003_20240118_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-18 09:00:00'), 'Remote',
 'AMERICA_NEW_YORK', 'REMOTE_TIME', 'PROJ_008', 'TASK_008', '09b210049c3ea6a419089ac6f8aeee44',
 'SALES', 'SALES_OPS', 'SALES_MANAGER', 'USD', NULL,
 'SALES_FUND', 'TERRITORY_GRANT', 'DONATION_008', 'SALES_PROGRAM', 'EAST_COAST', 'SALES_POOL', 'BUDGET_008',
 'SALES_DIVISION', 'TERRITORY_TEAM', 'ACCOUNT_UNIT', 'LEAD_TEAM', 'SUPPORT_TEAM',
 'TRAINING_TEAM', 'STRATEGY_GROUP', 'CRM_TEAM', 'FORECAST_TEAM', 'PARTNER_TEAM',
 'PRIORITY_HIGH', 'TERRITORY_MGMT', 'CLIENT_MEETINGS', 'PROPOSAL_PHASE', 'DOCUMENTATION',
 'LEAD_QUALIFICATION', 'DEAL_CLOSING', 'PIPELINE_REVIEW', 'COMPLIANCE_CHECK', 'FORECAST_UPDATE',
 'CRM_UPDATE', 'PARTNER_OUTREACH', 'TRAINING_SESSION', 'STRATEGY_PLANNING', 'REPORTING',
 'Remote clock in for territory review', 'REF_tce_003_20240118_in'),
('tce_003_20240118_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-18 17:30:00'), 'Remote',
 'AMERICA_NEW_YORK', 'REMOTE_TIME', 'PROJ_008', 'TASK_008', '09b210049c3ea6a419089ac6f8aeee44',
 'SALES', 'SALES_OPS', 'SALES_MANAGER', 'USD', NULL,
 'SALES_FUND', 'TERRITORY_GRANT', 'DONATION_008', 'SALES_PROGRAM', 'EAST_COAST', 'SALES_POOL', 'BUDGET_008',
 'SALES_DIVISION', 'TERRITORY_TEAM', 'ACCOUNT_UNIT', 'LEAD_TEAM', 'SUPPORT_TEAM',
 'TRAINING_TEAM', 'STRATEGY_GROUP', 'CRM_TEAM', 'FORECAST_TEAM', 'PARTNER_TEAM',
 'PRIORITY_HIGH', 'TERRITORY_MGMT', 'CLIENT_MEETINGS', 'PROPOSAL_PHASE', 'DOCUMENTATION',
 'LEAD_QUALIFICATION', 'DEAL_CLOSING', 'PIPELINE_REVIEW', 'COMPLIANCE_CHECK', 'FORECAST_UPDATE',
 'CRM_UPDATE', 'PARTNER_OUTREACH', 'TRAINING_SESSION', 'STRATEGY_PLANNING', 'REPORTING',
 'Remote clock out after territory review', 'REF_tce_003_20240118_out'),
('tce_003_20240119_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-19 09:30:00'), 'Remote',
 'AMERICA_NEW_YORK', 'REMOTE_TIME', 'PROJ_011', 'TASK_011', '09b210049c3ea6a419089ac6f8aeee44',
 'SALES', 'SALES_OPS', 'SALES_MANAGER', 'USD', NULL,
 'SALES_FUND', 'TRAINING_GRANT', 'DONATION_011', 'TRAINING_PROGRAM', 'EAST_COAST', 'TRAINING_POOL', 'BUDGET_011',
 'SALES_DIVISION', 'TRAINING_TEAM', 'ACCOUNT_UNIT', 'LEAD_TEAM', 'SUPPORT_TEAM',
 'TRAINING_TEAM', 'STRATEGY_GROUP', 'CRM_TEAM', 'FORECAST_TEAM', 'PARTNER_TEAM',
 'PRIORITY_LOW', 'SALES_TRAINING', 'SKILL_DEVELOPMENT', 'LEARNING_PHASE', 'DOCUMENTATION',
 'LEAD_QUALIFICATION', 'DEAL_CLOSING', 'PIPELINE_REVIEW', 'COMPLIANCE_CHECK', 'FORECAST_UPDATE',
 'CRM_UPDATE', 'PARTNER_OUTREACH', 'TRAINING_SESSION', 'STRATEGY_PLANNING', 'REPORTING',
 'Remote clock in for sales training', 'REF_tce_003_20240119_in'),
('tce_003_20240119_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a003', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-19 18:00:00'), 'Remote',
 'AMERICA_NEW_YORK', 'REMOTE_TIME', 'PROJ_011', 'TASK_011', '09b210049c3ea6a419089ac6f8aeee44',
 'SALES', 'SALES_OPS', 'SALES_MANAGER', 'USD', NULL,
 'SALES_FUND', 'TRAINING_GRANT', 'DONATION_011', 'TRAINING_PROGRAM', 'EAST_COAST', 'TRAINING_POOL', 'BUDGET_011',
 'SALES_DIVISION', 'TRAINING_TEAM', 'ACCOUNT_UNIT', 'LEAD_TEAM', 'SUPPORT_TEAM',
 'TRAINING_TEAM', 'STRATEGY_GROUP', 'CRM_TEAM', 'FORECAST_TEAM', 'PARTNER_TEAM',
 'PRIORITY_LOW', 'SALES_TRAINING', 'SKILL_DEVELOPMENT', 'LEARNING_PHASE', 'DOCUMENTATION',
 'LEAD_QUALIFICATION', 'DEAL_CLOSING', 'PIPELINE_REVIEW', 'COMPLIANCE_CHECK', 'FORECAST_UPDATE',
 'CRM_UPDATE', 'PARTNER_OUTREACH', 'TRAINING_SESSION', 'STRATEGY_PLANNING', 'REPORTING',
 'Remote clock out after sales training', 'REF_tce_003_20240119_out'),
-- Events for 9f2c1a4e7b8d44e2a1c0b7e6d5f4a004 (Worker 4) - January 2024
('tce_004_20240115_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a004', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-15 08:00:00'), 'Branch Office',
 'AMERICA_CHICAGO', 'REGULAR_TIME', 'PROJ_012', 'TASK_012', '9e4b67e127e5e5153d962767d7e99378',
 'OPERATIONS', 'OPERATIONS_CENTER', 'OPERATIONS_MANAGER', 'USD', NULL,
 'OPERATIONS_FUND', 'EFFICIENCY_GRANT', 'DONATION_012', 'OPERATIONS_PROGRAM', 'MIDWEST', 'OPERATIONS_POOL', 'BUDGET_012',
 'OPERATIONS_DIVISION', 'PROCESS_TEAM', 'EFFICIENCY_UNIT', 'QUALITY_TEAM', 'LOGISTICS_TEAM',
 'SUPPLY_TEAM', 'WAREHOUSE_GROUP', 'SHIPPING_TEAM', 'INVENTORY_TEAM', 'VENDOR_TEAM',
 'PRIORITY_HIGH', 'PROCESS_IMPROVEMENT', 'QUALITY_CONTROL', 'EFFICIENCY_REVIEW', 'DOCUMENTATION',
 'VENDOR_MGMT', 'INVENTORY_CONTROL', 'LOGISTICS_PLANNING', 'COMPLIANCE_CHECK', 'COST_REDUCTION',
 'SUPPLY_CHAIN', 'WAREHOUSE_OPS', 'SHIPPING_COORD', 'PROCESS_AUDIT', 'PERFORMANCE_METRICS',
 'Clock in for operations management', 'REF_tce_004_20240115_in'),
('tce_004_20240115_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a004', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-15 16:30:00'), 'Branch Office',
 'AMERICA_CHICAGO', 'REGULAR_TIME', 'PROJ_012', 'TASK_012', '9e4b67e127e5e5153d962767d7e99378',
 'OPERATIONS', 'OPERATIONS_CENTER', 'OPERATIONS_MANAGER', 'USD', NULL,
 'OPERATIONS_FUND', 'EFFICIENCY_GRANT', 'DONATION_012', 'OPERATIONS_PROGRAM', 'MIDWEST', 'OPERATIONS_POOL', 'BUDGET_012',
 'OPERATIONS_DIVISION', 'PROCESS_TEAM', 'EFFICIENCY_UNIT', 'QUALITY_TEAM', 'LOGISTICS_TEAM',
 'SUPPLY_TEAM', 'WAREHOUSE_GROUP', 'SHIPPING_TEAM', 'INVENTORY_TEAM', 'VENDOR_TEAM',
 'PRIORITY_HIGH', 'PROCESS_IMPROVEMENT', 'QUALITY_CONTROL', 'EFFICIENCY_REVIEW', 'DOCUMENTATION',
 'VENDOR_MGMT', 'INVENTORY_CONTROL', 'LOGISTICS_PLANNING', 'COMPLIANCE_CHECK', 'COST_REDUCTION',
 'SUPPLY_CHAIN', 'WAREHOUSE_OPS', 'SHIPPING_COORD', 'PROCESS_AUDIT', 'PERFORMANCE_METRICS',
 'Clock out after operations management', 'REF_tce_004_20240115_out'),
('tce_004_20240116_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a004', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-16 08:15:00'), 'Branch Office',
 'AMERICA_CHICAGO', 'REGULAR_TIME', 'PROJ_013', 'TASK_013', '9e4b67e127e5e5153d962767d7e99378',
 'OPERATIONS', 'OPERATIONS_CENTER', 'OPERATIONS_MANAGER', 'USD', NULL,
 'OPERATIONS_FUND', 'QUALITY_GRANT', 'DONATION_013', 'QUALITY_PROGRAM', 'MIDWEST', 'QUALITY_POOL', 'BUDGET_013',
 'OPERATIONS_DIVISION', 'QUALITY_TEAM', 'EFFICIENCY_UNIT', 'QUALITY_TEAM', 'LOGISTICS_TEAM',
 'SUPPLY_TEAM', 'WAREHOUSE_GROUP', 'SHIPPING_TEAM', 'INVENTORY_TEAM', 'VENDOR_TEAM',
 'PRIORITY_MEDIUM', 'QUALITY_ASSURANCE', 'QUALITY_CONTROL', 'AUDIT_PHASE', 'DOCUMENTATION',
 'VENDOR_MGMT', 'INVENTORY_CONTROL', 'LOGISTICS_PLANNING', 'COMPLIANCE_CHECK', 'COST_REDUCTION',
 'SUPPLY_CHAIN', 'WAREHOUSE_OPS', 'SHIPPING_COORD', 'PROCESS_AUDIT', 'PERFORMANCE_METRICS',
 'Clock in for quality assurance work', 'REF_tce_004_20240116_in'),
('tce_004_20240116_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a004', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-16 16:45:00'), 'Branch Office',
 'AMERICA_CHICAGO', 'REGULAR_TIME', 'PROJ_013', 'TASK_013', '9e4b67e127e5e5153d962767d7e99378',
 'OPERATIONS', 'OPERATIONS_CENTER', 'OPERATIONS_MANAGER', 'USD', NULL,
 'OPERATIONS_FUND', 'QUALITY_GRANT', 'DONATION_013', 'QUALITY_PROGRAM', 'MIDWEST', 'QUALITY_POOL', 'BUDGET_013',
 'OPERATIONS_DIVISION', 'QUALITY_TEAM', 'EFFICIENCY_UNIT', 'QUALITY_TEAM', 'LOGISTICS_TEAM',
 'SUPPLY_TEAM', 'WAREHOUSE_GROUP', 'SHIPPING_TEAM', 'INVENTORY_TEAM', 'VENDOR_TEAM',
 'PRIORITY_MEDIUM', 'QUALITY_ASSURANCE', 'QUALITY_CONTROL', 'AUDIT_PHASE', 'DOCUMENTATION',
 'VENDOR_MGMT', 'INVENTORY_CONTROL', 'LOGISTICS_PLANNING', 'COMPLIANCE_CHECK', 'COST_REDUCTION',
 'SUPPLY_CHAIN', 'WAREHOUSE_OPS', 'SHIPPING_COORD', 'PROCESS_AUDIT', 'PERFORMANCE_METRICS',
 'Clock out after quality assurance work', 'REF_tce_004_20240116_out'),
('tce_004_20240117_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a004', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-17 08:30:00'), 'Branch Office',
 'AMERICA_CHICAGO', 'REGULAR_TIME', 'PROJ_014', 'TASK_014', '9e4b67e127e5e5153d962767d7e99378',
 'OPERATIONS', 'OPERATIONS_CENTER', 'OPERATIONS_MANAGER', 'USD', NULL,
 'OPERATIONS_FUND', 'LOGISTICS_GRANT', 'DONATION_014', 'LOGISTICS_PROGRAM', 'MIDWEST', 'LOGISTICS_POOL', 'BUDGET_014',
 'OPERATIONS_DIVISION', 'LOGISTICS_TEAM', 'EFFICIENCY_UNIT', 'QUALITY_TEAM', 'LOGISTICS_TEAM',
 'SUPPLY_TEAM', 'WAREHOUSE_GROUP', 'SHIPPING_TEAM', 'INVENTORY_TEAM', 'VENDOR_TEAM',
 'PRIORITY_HIGH', 'LOGISTICS_COORD', 'SUPPLY_CHAIN', 'PLANNING_PHASE', 'DOCUMENTATION',
 'VENDOR_MGMT', 'INVENTORY_CONTROL', 'LOGISTICS_PLANNING', 'COMPLIANCE_CHECK', 'COST_REDUCTION',
 'SUPPLY_CHAIN', 'WAREHOUSE_OPS', 'SHIPPING_COORD', 'PROCESS_AUDIT', 'PERFORMANCE_METRICS',
 'Clock in for logistics coordination', 'REF_tce_004_20240117_in'),
('tce_004_20240117_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a004', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-17 17:00:00'), 'Branch Office',
 'AMERICA_CHICAGO', 'REGULAR_TIME', 'PROJ_014', 'TASK_014', '9e4b67e127e5e5153d962767d7e99378',
 'OPERATIONS', 'OPERATIONS_CENTER', 'OPERATIONS_MANAGER', 'USD', NULL,
 'OPERATIONS_FUND', 'LOGISTICS_GRANT', 'DONATION_014', 'LOGISTICS_PROGRAM', 'MIDWEST', 'LOGISTICS_POOL', 'BUDGET_014',
 'OPERATIONS_DIVISION', 'LOGISTICS_TEAM', 'EFFICIENCY_UNIT', 'QUALITY_TEAM', 'LOGISTICS_TEAM',
 'SUPPLY_TEAM', 'WAREHOUSE_GROUP', 'SHIPPING_TEAM', 'INVENTORY_TEAM', 'VENDOR_TEAM',
 'PRIORITY_HIGH', 'LOGISTICS_COORD', 'SUPPLY_CHAIN', 'PLANNING_PHASE', 'DOCUMENTATION',
 'VENDOR_MGMT', 'INVENTORY_CONTROL', 'LOGISTICS_PLANNING', 'COMPLIANCE_CHECK', 'COST_REDUCTION',
 'SUPPLY_CHAIN', 'WAREHOUSE_OPS', 'SHIPPING_COORD', 'PROCESS_AUDIT', 'PERFORMANCE_METRICS',
 'Clock out after logistics coordination', 'REF_tce_004_20240117_out'),
-- Events for 9f2c1a4e7b8d44e2a1c0b7e6d5f4a005 (Worker 5) - January 2024
('tce_005_20240115_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a005', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-15 10:00:00'), 'Remote',
 'AMERICA_DENVER', 'PART_TIME', 'PROJ_015', 'TASK_015', 'b28467398f9822c83b73574561c36fee',
 'CONSULTING', 'CONSULTING_OPS', 'CONSULTANT', 'USD', NULL,
 'CONSULTING_FUND', 'PROJECT_GRANT', 'DONATION_015', 'CONSULTING_PROGRAM', 'MOUNTAIN', 'CONSULTING_POOL', 'BUDGET_015',
 'CONSULTING_DIVISION', 'PROJECT_TEAM', 'CLIENT_UNIT', 'STRATEGY_TEAM', 'ANALYSIS_TEAM',
 'RESEARCH_TEAM', 'ADVISORY_GROUP', 'DELIVERY_TEAM', 'SOLUTION_TEAM', 'ENGAGEMENT_TEAM',
 'PRIORITY_MEDIUM', 'CLIENT_ENGAGEMENT', 'STRATEGY_DEV', 'ANALYSIS_PHASE', 'DOCUMENTATION',
 'RESEARCH_WORK', 'SOLUTION_DESIGN', 'CLIENT_PRESENTATION', 'COMPLIANCE_CHECK', 'DELIVERABLE_PREP',
 'STAKEHOLDER_MGMT', 'PROJECT_PLANNING', 'RISK_ASSESSMENT', 'IMPLEMENTATION', 'KNOWLEDGE_TRANSFER',
 'Remote clock in for consulting project', 'REF_tce_005_20240115_in'),
('tce_005_20240115_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a005', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-15 14:00:00'), 'Remote',
 'AMERICA_DENVER', 'PART_TIME', 'PROJ_015', 'TASK_015', 'b28467398f9822c83b73574561c36fee',
 'CONSULTING', 'CONSULTING_OPS', 'CONSULTANT', 'USD', NULL,
 'CONSULTING_FUND', 'PROJECT_GRANT', 'DONATION_015', 'CONSULTING_PROGRAM', 'MOUNTAIN', 'CONSULTING_POOL', 'BUDGET_015',
 'CONSULTING_DIVISION', 'PROJECT_TEAM', 'CLIENT_UNIT', 'STRATEGY_TEAM', 'ANALYSIS_TEAM',
 'RESEARCH_TEAM', 'ADVISORY_GROUP', 'DELIVERY_TEAM', 'SOLUTION_TEAM', 'ENGAGEMENT_TEAM',
 'PRIORITY_MEDIUM', 'CLIENT_ENGAGEMENT', 'STRATEGY_DEV', 'ANALYSIS_PHASE', 'DOCUMENTATION',
 'RESEARCH_WORK', 'SOLUTION_DESIGN', 'CLIENT_PRESENTATION', 'COMPLIANCE_CHECK', 'DELIVERABLE_PREP',
 'STAKEHOLDER_MGMT', 'PROJECT_PLANNING', 'RISK_ASSESSMENT', 'IMPLEMENTATION', 'KNOWLEDGE_TRANSFER',
 'Remote clock out after consulting project', 'REF_tce_005_20240115_out'),
('tce_005_20240116_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a005', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-16 10:30:00'), 'Remote',
 'AMERICA_DENVER', 'PART_TIME', 'PROJ_016', 'TASK_016', 'b28467398f9822c83b73574561c36fee',
 'CONSULTING', 'CONSULTING_OPS', 'CONSULTANT', 'USD', NULL,
 'CONSULTING_FUND', 'STRATEGY_GRANT', 'DONATION_016', 'STRATEGY_PROGRAM', 'MOUNTAIN', 'STRATEGY_POOL', 'BUDGET_016',
 'CONSULTING_DIVISION', 'STRATEGY_TEAM', 'CLIENT_UNIT', 'STRATEGY_TEAM', 'ANALYSIS_TEAM',
 'RESEARCH_TEAM', 'ADVISORY_GROUP', 'DELIVERY_TEAM', 'SOLUTION_TEAM', 'ENGAGEMENT_TEAM',
 'PRIORITY_HIGH', 'STRATEGIC_PLANNING', 'STRATEGY_DEV', 'PLANNING_PHASE', 'DOCUMENTATION',
 'RESEARCH_WORK', 'SOLUTION_DESIGN', 'CLIENT_PRESENTATION', 'COMPLIANCE_CHECK', 'DELIVERABLE_PREP',
 'STAKEHOLDER_MGMT', 'PROJECT_PLANNING', 'RISK_ASSESSMENT', 'IMPLEMENTATION', 'KNOWLEDGE_TRANSFER',
 'Remote clock in for strategic planning', 'REF_tce_005_20240116_in'),
('tce_005_20240116_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a005', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-16 14:30:00'), 'Remote',
 'AMERICA_DENVER', 'PART_TIME', 'PROJ_016', 'TASK_016', 'b28467398f9822c83b73574561c36fee',
 'CONSULTING', 'CONSULTING_OPS', 'CONSULTANT', 'USD', NULL,
 'CONSULTING_FUND', 'STRATEGY_GRANT', 'DONATION_016', 'STRATEGY_PROGRAM', 'MOUNTAIN', 'STRATEGY_POOL', 'BUDGET_016',
 'CONSULTING_DIVISION', 'STRATEGY_TEAM', 'CLIENT_UNIT', 'STRATEGY_TEAM', 'ANALYSIS_TEAM',
 'RESEARCH_TEAM', 'ADVISORY_GROUP', 'DELIVERY_TEAM', 'SOLUTION_TEAM', 'ENGAGEMENT_TEAM',
 'PRIORITY_HIGH', 'STRATEGIC_PLANNING', 'STRATEGY_DEV', 'PLANNING_PHASE', 'DOCUMENTATION',
 'RESEARCH_WORK', 'SOLUTION_DESIGN', 'CLIENT_PRESENTATION', 'COMPLIANCE_CHECK', 'DELIVERABLE_PREP',
 'STAKEHOLDER_MGMT', 'PROJECT_PLANNING', 'RISK_ASSESSMENT', 'IMPLEMENTATION', 'KNOWLEDGE_TRANSFER',
 'Remote clock out after strategic planning', 'REF_tce_005_20240116_out'),
-- Events for 9f2c1a4e7b8d44e2a1c0b7e6d5f4a006 (Worker 6) - January 2024
('tce_006_20240115_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a006', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-15 07:30:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'EARLY_SHIFT', 'PROJ_017', 'TASK_017', 'cb2f80bf1be2008af759e47c893f45f5',
 'FINANCE', 'FINANCE_OPS', 'FINANCIAL_ANALYST', 'USD', NULL,
 'FINANCE_FUND', 'ANALYSIS_GRANT', 'DONATION_017', 'FINANCE_PROGRAM', 'WEST_COAST', 'FINANCE_POOL', 'BUDGET_017',
 'FINANCE_DIVISION', 'ANALYSIS_TEAM', 'REPORTING_UNIT', 'BUDGET_TEAM', 'AUDIT_TEAM',
 'PLANNING_TEAM', 'TREASURY_GROUP', 'ACCOUNTING_TEAM', 'TAX_TEAM', 'COMPLIANCE_TEAM',
 'PRIORITY_HIGH', 'FINANCIAL_ANALYSIS', 'BUDGET_REVIEW', 'REPORTING_PHASE', 'DOCUMENTATION',
 'VARIANCE_ANALYSIS', 'FORECAST_PREP', 'MONTH_END_CLOSE', 'COMPLIANCE_CHECK', 'AUDIT_PREP',
 'CASH_FLOW', 'COST_ANALYSIS', 'FINANCIAL_MODELING', 'BUDGET_PLANNING', 'PERFORMANCE_METRICS',
 'Early clock in for financial analysis', 'REF_tce_006_20240115_in'),
('tce_006_20240115_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a006', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-15 15:30:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'EARLY_SHIFT', 'PROJ_017', ' TASK_017', 'cb2f80bf1be2008af759e47c893f45f5',
 'FINANCE', 'FINANCE_OPS', 'FINANCIAL_ANALYST', 'USD', NULL,
 'FINANCE_FUND', 'ANALYSIS_GRANT', 'DONATION_017', 'FINANCE_PROGRAM', 'WEST_COAST', 'FINANCE_POOL', 'BUDGET_017',
 'FINANCE_DIVISION', 'ANALYSIS_TEAM', 'REPORTING_UNIT', 'BUDGET_TEAM', 'AUDIT_TEAM',
 'PLANNING_TEAM', 'TREASURY_GROUP', 'ACCOUNTING_TEAM', 'TAX_TEAM', 'COMPLIANCE_TEAM',
 'PRIORITY_HIGH', 'FINANCIAL_ANALYSIS', 'BUDGET_REVIEW', 'REPORTING_PHASE', 'DOCUMENTATION',
 'VARIANCE_ANALYSIS', 'FORECAST_PREP', 'MONTH_END_CLOSE', 'COMPLIANCE_CHECK', 'AUDIT_PREP',
 'CASH_FLOW', 'COST_ANALYSIS', 'FINANCIAL_MODELING', 'BUDGET_PLANNING', 'PERFORMANCE_METRICS',
 'Early clock out after financial analysis', 'REF_tce_006_20240115_out'),
('tce_006_20240116_in', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a006', 'Clock In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2024-01-16 07:45:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'EARLY_SHIFT', 'PROJ_018', ' TASK_018', 'cb2f80bf1be2008af759e47c893f45f5',
 'FINANCE', 'FINANCE_OPS', 'FINANCIAL_ANALYST', 'USD', NULL,
 'FINANCE_FUND', 'BUDGET_GRANT', 'DONATION_018', 'BUDGET_PROGRAM', 'WEST_COAST', 'BUDGET_POOL', 'BUDGET_018',
 'FINANCE_DIVISION', 'BUDGET_TEAM', 'REPORTING_UNIT', 'BUDGET_TEAM', 'AUDIT_TEAM',
 'PLANNING_TEAM', 'TREASURY_GROUP', 'ACCOUNTING_TEAM', 'TAX_TEAM', 'COMPLIANCE_TEAM',
 'PRIORITY_MEDIUM', 'BUDGET_PLANNING', 'BUDGET_REVIEW', 'PLANNING_PHASE', 'DOCUMENTATION',
 'VARIANCE_ANALYSIS', 'FORECAST_PREP', 'MONTH_END_CLOSE', 'COMPLIANCE_CHECK', 'AUDIT_PREP',
 'CASH_FLOW', 'COST_ANALYSIS', 'FINANCIAL_MODELING', 'BUDGET_PLANNING', 'PERFORMANCE_METRICS',
 'Early clock in for budget planning', 'REF_tce_006_20240116_in'),
('tce_006_20240116_out', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a006', 'Clock Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2024-01-16 15:45:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'EARLY_SHIFT', 'PROJ_018', ' TASK_018', 'cb2f80bf1be2008af759e47c893f45f5',
 'FINANCE', 'FINANCE_OPS', 'FINANCIAL_ANALYST', 'USD', NULL,
 'FINANCE_FUND', 'BUDGET_GRANT', 'DONATION_018', 'BUDGET_PROGRAM', 'WEST_COAST', 'BUDGET_POOL', 'BUDGET_018',
 'FINANCE_DIVISION', 'BUDGET_TEAM', 'REPORTING_UNIT', 'BUDGET_TEAM', 'AUDIT_TEAM',
 'PLANNING_TEAM', 'TREASURY_GROUP', 'ACCOUNTING_TEAM', 'TAX_TEAM', 'COMPLIANCE_TEAM',
 'PRIORITY_MEDIUM', 'BUDGET_PLANNING', 'BUDGET_REVIEW', 'PLANNING_PHASE', 'DOCUMENTATION',
 'VARIANCE_ANALYSIS', 'FORECAST_PREP', 'MONTH_END_CLOSE', 'COMPLIANCE_CHECK', 'AUDIT_PREP',
 'CASH_FLOW', 'COST_ANALYSIS', 'FINANCIAL_MODELING', 'BUDGET_PLANNING', 'PERFORMANCE_METRICS',
 'Early clock out after budget planning', 'REF_tce_006_20240116_out'),
-- Legacy events (keeping existing data for compatibility)
('53b01e78967ddb8fd167d323480fc1ee', 'e2728b1e35a3f520714fb45ea4de8dea', 'Check_In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2023-07-03 08:50:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_LEGACY_001', 'TASK_LEGACY_001', '13c6e10ea3b15c146c757f1901ed807a',
 'LEGACY_UNIT', 'LEGACY_CENTER', 'LEGACY_WORKER', 'USD', NULL,
 'LEGACY_FUND', 'LEGACY_GRANT', 'LEGACY_DONATION', 'LEGACY_PROGRAM', 'LEGACY_REGION', 'LEGACY_POOL', 'LEGACY_BUDGET',
 'LEGACY_ORG01', 'LEGACY_ORG02', 'LEGACY_ORG03', 'LEGACY_ORG04', 'LEGACY_ORG05',
 'LEGACY_ORG06', 'LEGACY_ORG07', 'LEGACY_ORG08', 'LEGACY_ORG09', 'LEGACY_ORG10',
 'LEGACY_TAG01', 'LEGACY_TAG02', 'LEGACY_TAG03', 'LEGACY_TAG04', 'LEGACY_TAG05',
 'LEGACY_TAG06', 'LEGACY_TAG07', 'LEGACY_TAG08', 'LEGACY_TAG09', 'LEGACY_TAG10',
 'LEGACY_TAG11', 'LEGACY_TAG12', 'LEGACY_TAG13', 'LEGACY_TAG14', 'LEGACY_TAG15',
 'Legacy check in event', 'REF_legacy_checkin_001'),
('4a7b4dfdea455a64cbf7f12e980c558d', 'e2728b1e35a3f520714fb45ea4de8dea', 'Check_Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2023-07-03 17:05:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_LEGACY_001', ' TASK_LEGACY_001', '13c6e10ea3b15c146c757f1901ed807a',
 'LEGACY_UNIT', 'LEGACY_CENTER', 'LEGACY_WORKER', 'USD', NULL,
 'LEGACY_FUND', 'LEGACY_GRANT', 'LEGACY_DONATION', 'LEGACY_PROGRAM', 'LEGACY_REGION', 'LEGACY_POOL', 'LEGACY_BUDGET',
 'LEGACY_ORG01', 'LEGACY_ORG02', 'LEGACY_ORG03', 'LEGACY_ORG04', 'LEGACY_ORG05',
 'LEGACY_ORG06', 'LEGACY_ORG07', 'LEGACY_ORG08', 'LEGACY_ORG09', 'LEGACY_ORG10',
 'LEGACY_TAG01', 'LEGACY_TAG02', 'LEGACY_TAG03', 'LEGACY_TAG04', 'LEGACY_TAG05',
 'LEGACY_TAG06', 'LEGACY_TAG07', 'LEGACY_TAG08', 'LEGACY_TAG09', 'LEGACY_TAG10',
 'LEGACY_TAG11', 'LEGACY_TAG12', 'LEGACY_TAG13', 'LEGACY_TAG14', 'LEGACY_TAG15',
 'Legacy check out event', 'REF_legacy_checkout_001'),
('2b6b4824dac1a86cf9a4146cb09e0239', 'f820089da69e7b340950a0b19dfdae71', 'Check_In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2023-07-03 09:02:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_LEGACY_002', 'TASK_LEGACY_002', 'cb2f80bf1be2008af759e47c893f45f5',
 'LEGACY_UNIT', 'LEGACY_CENTER', 'LEGACY_WORKER', 'USD', NULL,
 'LEGACY_FUND', 'LEGACY_GRANT', 'LEGACY_DONATION', 'LEGACY_PROGRAM', 'LEGACY_REGION', 'LEGACY_POOL', 'LEGACY_BUDGET',
 'LEGACY_ORG01', 'LEGACY_ORG02', 'LEGACY_ORG03', 'LEGACY_ORG04', 'LEGACY_ORG05',
 'LEGACY_ORG06', 'LEGACY_ORG07', 'LEGACY_ORG08', 'LEGACY_ORG09', 'LEGACY_ORG10',
 'LEGACY_TAG01', 'LEGACY_TAG02', 'LEGACY_TAG03', 'LEGACY_TAG04', 'LEGACY_TAG05',
 'LEGACY_TAG06', 'LEGACY_TAG07', 'LEGACY_TAG08', 'LEGACY_TAG09', 'LEGACY_TAG10',
 'LEGACY_TAG11', 'LEGACY_TAG12', 'LEGACY_TAG13', 'LEGACY_TAG14', 'LEGACY_TAG15',
 'Legacy check in event', 'REF_legacy_checkin_002'),
('709ce40be71e0eaf76482b432d82bb1f', 'f820089da69e7b340950a0b19dfdae71', 'Check_Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2023-07-03 16:58:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_LEGACY_002', 'TASK_LEGACY_002', 'cb2f80bf1be2008af759e47c893f45f5',
 'LEGACY_UNIT', 'LEGACY_CENTER', 'LEGACY_WORKER', 'USD', NULL,
 'LEGACY_FUND', 'LEGACY_GRANT', 'LEGACY_DONATION', 'LEGACY_PROGRAM', 'LEGACY_REGION', 'LEGACY_POOL', 'LEGACY_BUDGET',
 'LEGACY_ORG01', 'LEGACY_ORG02', 'LEGACY_ORG03', 'LEGACY_ORG04', 'LEGACY_ORG05',
 'LEGACY_ORG06', 'LEGACY_ORG07', 'LEGACY_ORG08', 'LEGACY_ORG09', 'LEGACY_ORG10',
 'LEGACY_TAG01', 'LEGACY_TAG02', 'LEGACY_TAG03', 'LEGACY_TAG04', 'LEGACY_TAG05',
 'LEGACY_TAG06', 'LEGACY_TAG07', 'LEGACY_TAG08', 'LEGACY_TAG09', 'LEGACY_TAG10',
 'LEGACY_TAG11', 'LEGACY_TAG12', 'LEGACY_TAG13', 'LEGACY_TAG14', 'LEGACY_TAG15',
 'Legacy check out event', 'REF_legacy_checkout_002'),
('faa2340808564d21734e130e6c8ef0e5', 'e2728b1e35a3f520714fb45ea4de8dea', 'Check_In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2023-07-04 08:45:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_LEGACY_003', 'TASK_LEGACY_003', '13c6e10ea3b15c146c757f1901ed807a',
 'LEGACY_UNIT', 'LEGACY_CENTER', 'LEGACY_WORKER', 'USD', NULL,
 'LEGACY_FUND', 'LEGACY_GRANT', 'LEGACY_DONATION', 'LEGACY_PROGRAM', 'LEGACY_REGION', 'LEGACY_POOL', 'LEGACY_BUDGET',
 'LEGACY_ORG01', 'LEGACY_ORG02', 'LEGACY_ORG03', 'LEGACY_ORG04', 'LEGACY_ORG05',
 'LEGACY_ORG06', 'LEGACY_ORG07', 'LEGACY_ORG08', 'LEGACY_ORG09', 'LEGACY_ORG10',
 'LEGACY_TAG01', 'LEGACY_TAG02', 'LEGACY_TAG03', 'LEGACY_TAG04', 'LEGACY_TAG05',
 'LEGACY_TAG06', 'LEGACY_TAG07', 'LEGACY_TAG08', 'LEGACY_TAG09', 'LEGACY_TAG10',
 'LEGACY_TAG11', 'LEGACY_TAG12', 'LEGACY_TAG13', 'LEGACY_TAG14', 'LEGACY_TAG15',
 'Legacy check in event', 'REF_legacy_checkin_003'),
('e9646eb75e5a26c6263411439510682d', 'e2728b1e35a3f520714fb45ea4de8dea', 'Check_Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2023-07-04 17:10:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_LEGACY_003', 'TASK_LEGACY_003', '13c6e10ea3b15c146c757f1901ed807a',
 'LEGACY_UNIT', 'LEGACY_CENTER', 'LEGACY_WORKER', 'USD', NULL,
 'LEGACY_FUND', 'LEGACY_GRANT', 'LEGACY_DONATION', 'LEGACY_PROGRAM', 'LEGACY_REGION', 'LEGACY_POOL', 'LEGACY_BUDGET',
 'LEGACY_ORG01', 'LEGACY_ORG02', 'LEGACY_ORG03', 'LEGACY_ORG04', 'LEGACY_ORG05',
 'LEGACY_ORG06', 'LEGACY_ORG07', 'LEGACY_ORG08', 'LEGACY_ORG09', 'LEGACY_ORG10',
 'LEGACY_TAG01', 'LEGACY_TAG02', 'LEGACY_TAG03', 'LEGACY_TAG04', 'LEGACY_TAG05',
 'LEGACY_TAG06', 'LEGACY_TAG07', 'LEGACY_TAG08', 'LEGACY_TAG09', 'LEGACY_TAG10',
 'LEGACY_TAG11', 'LEGACY_TAG12', 'LEGACY_TAG13', 'LEGACY_TAG14', 'LEGACY_TAG15',
 'Legacy check out event', 'REF_legacy_checkout_003'),
-- Additional events (use real 32-char worker WID, not placeholder strings)
('a1b2c3d4e5f6789012345678901234ab', 'e2728b1e35a3f520714fb45ea4de8dea', 'Check_In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2026-01-15 09:30:00'), 'Remote Office',
 'AMERICA_NEW_YORK', 'REMOTE_TIME', 'PROJ_SPECIAL_001', 'TASK_SPECIAL_001', '13c6e10ea3b15c146c757f1901ed807a',
 'SPECIAL_UNIT', 'SPECIAL_CENTER', 'SPECIAL_WORKER', 'USD', NULL,
 'SPECIAL_FUND', 'SPECIAL_GRANT', 'SPECIAL_DONATION', 'SPECIAL_PROGRAM', 'SPECIAL_REGION', 'SPECIAL_POOL', 'SPECIAL_BUDGET',
 'SPECIAL_ORG01', 'SPECIAL_ORG02', 'SPECIAL_ORG03', 'SPECIAL_ORG04', 'SPECIAL_ORG05',
 'SPECIAL_ORG06', 'SPECIAL_ORG07', 'SPECIAL_ORG08', 'SPECIAL_ORG09', 'SPECIAL_ORG10',
 'SPECIAL_TAG01', 'SPECIAL_TAG02', 'SPECIAL_TAG03', 'SPECIAL_TAG04', 'SPECIAL_TAG05',
 'SPECIAL_TAG06', 'SPECIAL_TAG07', 'SPECIAL_TAG08', 'SPECIAL_TAG09', 'SPECIAL_TAG10',
 'SPECIAL_TAG11', 'SPECIAL_TAG12', 'SPECIAL_TAG13', 'SPECIAL_TAG14', 'SPECIAL_TAG15',
 'Special worker check in', 'REF_special_checkin_001'),
('b2c3d4e5f6789012345678901234abcd', 'e2728b1e35a3f520714fb45ea4de8dea', 'Check_Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2026-01-15 17:30:00'), 'Remote Office',
 'AMERICA_NEW_YORK', 'REMOTE_TIME', 'PROJ_SPECIAL_001', 'TASK_SPECIAL_001', '13c6e10ea3b15c146c757f1901ed807a',
 'SPECIAL_UNIT', 'SPECIAL_CENTER', 'SPECIAL_WORKER', 'USD', NULL,
 'SPECIAL_FUND', 'SPECIAL_GRANT', 'SPECIAL_DONATION', 'SPECIAL_PROGRAM', 'SPECIAL_REGION', 'SPECIAL_POOL', 'SPECIAL_BUDGET',
 'SPECIAL_ORG01', 'SPECIAL_ORG02', 'SPECIAL_ORG03', 'SPECIAL_ORG04', 'SPECIAL_ORG05',
 'SPECIAL_ORG06', 'SPECIAL_ORG07', 'SPECIAL_ORG08', 'SPECIAL_ORG09', 'SPECIAL_ORG10',
 'SPECIAL_TAG01', 'SPECIAL_TAG02', 'SPECIAL_TAG03', 'SPECIAL_TAG04', 'SPECIAL_TAG05',
 'SPECIAL_TAG06', 'SPECIAL_TAG07', 'SPECIAL_TAG08', 'SPECIAL_TAG09', 'SPECIAL_TAG10',
 'SPECIAL_TAG11', 'SPECIAL_TAG12', 'SPECIAL_TAG13', 'SPECIAL_TAG14', 'SPECIAL_TAG15',
 'Special worker check out', 'REF_special_checkout_001'),
-- Additional events for proper Workday format worker ID
('c3d4e5f6789012345678901234abcdef', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'Check_In', '3b6121e8f9804d6ab0065ebe212fc0fe', datetime('2026-01-15 09:30:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_CURRENT_001', 'TASK_CURRENT_001', '13c6e10ea3b15c146c757f1901ed807a',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', 45.5,
 'GENERAL_FUND', 'RESEARCH_GRANT', 'DONATION_CURRENT', 'DEV_PROGRAM', 'NORTH_AMERICA', 'DEFAULT_POOL', 'BUDGET_CURRENT',
 'ENG_DIVISION', 'PRODUCT_TEAM', 'DEV_UNIT', 'QA_TEAM', 'DEVOPS_TEAM',
 'SECURITY_TEAM', 'ARCH_GROUP', 'DATA_TEAM', 'PLATFORM_TEAM', 'INFRA_TEAM',
 'PRIORITY_HIGH', 'CURRENT_SPRINT', 'CODE_REVIEW', 'TESTING_PHASE', 'DOCUMENTATION',
 'BUG_FIXING', 'FEATURE_DEV', 'PERFORMANCE_OPT', 'SECURITY_AUDIT', 'DB_MIGRATION',
 'API_DEV', 'UI_UX_DESIGN', 'INTEGRATION_TEST', 'DEPLOYMENT', 'MONITORING_SETUP',
 'Current check in for John Smith', 'REF_current_checkin_001'),
('d4e5f6789012345678901234abcdef01', '9f2c1a4e7b8d44e2a1c0b7e6d5f4a001', 'Check_Out', 'a5b65f69843a456f800ae8277d1b95a1', datetime('2026-01-15 17:30:00'), 'Main Office',
 'AMERICA_LOS_ANGELES', 'REGULAR_TIME', 'PROJ_CURRENT_001', 'TASK_CURRENT_001', '13c6e10ea3b15c146c757f1901ed807a',
 'ENGINEERING', 'DEVELOPMENT', 'SOFTWARE_ENGINEER', 'USD', 45.5,
 'GENERAL_FUND', 'RESEARCH_GRANT', 'DONATION_CURRENT', 'DEV_PROGRAM', 'NORTH_AMERICA', 'DEFAULT_POOL', 'BUDGET_CURRENT',
 'ENG_DIVISION', 'PRODUCT_TEAM', 'DEV_UNIT', 'QA_TEAM', 'DEVOPS_TEAM',
 'SECURITY_TEAM', 'ARCH_GROUP', 'DATA_TEAM', 'PLATFORM_TEAM', 'INFRA_TEAM',
 'PRIORITY_HIGH', 'CURRENT_SPRINT', 'CODE_REVIEW', 'TESTING_PHASE', 'DOCUMENTATION',
 'BUG_FIXING', 'FEATURE_DEV', 'PERFORMANCE_OPT', 'SECURITY_AUDIT', 'DB_MIGRATION',
 'API_DEV', 'UI_UX_DESIGN', 'INTEGRATION_TEST', 'DEPLOYMENT', 'MONITORING_SETUP',
 'Current check out for John Smith', 'REF_current_checkout_001');


-- Time Attestation Prompts (time_attestation_prompts)
INSERT INTO time_attestation_prompts (prompt_id, event_id, "order", prompt_text, response_required, response_text, responded_at, blocking, time_remaining, requires_comment, created_at, updated_at) VALUES
('345919ff4a26efe61e09686b9e905283', '4a7b4dfdea455a64cbf7f12e980c558d', '1', 'Did you take all required breaks today?', 1, 'Yes', datetime('2023-07-03 17:05:00'), 0, '12:00:00', 1, datetime('2023-07-03 17:05:00'), datetime('2023-07-03 17:05:00')),
('088207d9fa475dd924e309e9755a35c9', '4a7b4dfdea455a64cbf7f12e980c558d', '2', 'Any safety concerns to report?', 1, 'No', datetime('2023-07-03 17:05:00'), 0, '12:00:00', 1, datetime('2023-07-03 17:05:00'), datetime('2023-07-03 17:05:00')),
('078df8fb2b002a832524361b483b1ad5', '709ce40be71e0eaf76482b432d82bb1f', '1', 'Did you take all required breaks today?', 1, 'Yes', datetime('2023-07-03 16:58:00'), 0, '12:00:00', 1, datetime('2023-07-03 16:58:00'), datetime('2023-07-03 16:58:00')),
('0c9a66a6f2964ea3aa0dbe2b8c8f3a11', 'c3d4e5f6789012345678901234abcdef', '1', 'Did you take all required breaks today?', 1, 'Yes', datetime('2026-01-15 09:35:00'), 0, '12:00:00', 1, datetime('2026-01-15 09:35:00'), datetime('2026-01-15 09:35:00')),
('4df9a4c07b0b4e8a8e807f6e86e4c0f2', 'c3d4e5f6789012345678901234abcdef', '2', 'Any safety concerns to report?', 1, 'No', datetime('2026-01-15 09:35:00'), 0, '12:00:00', 1, datetime('2026-01-15 09:35:00'), datetime('2026-01-15 09:35:00')),
('6bf3f9a0c2a6456a9a7e3f74f6a1d9ef', 'd4e5f6789012345678901234abcdef01', '1', 'Did you take all required breaks today?', 1, 'Yes', datetime('2026-01-15 17:35:00'), 0, '12:00:00', 1, datetime('2026-01-15 17:35:00'), datetime('2026-01-15 17:35:00')),
('c3c0f4b0ad19473b9d8bf9f0f0e1a2b3', 'd4e5f6789012345678901234abcdef01', '2', 'Any safety concerns to report?', 1, 'No', datetime('2026-01-15 17:35:00'), 0, '12:00:00', 1, datetime('2026-01-15 17:35:00'), datetime('2026-01-15 17:35:00')),
('3b0410b2e655c5ffa22c934545c2949f', 'e9646eb75e5a26c6263411439510682d', '1', 'Did you take all required breaks today?', 1, 'Yes', datetime('2023-07-04 17:10:00'), 0, '12:00:00', 1, datetime('2023-07-04 17:10:00'), datetime('2023-07-04 17:10:00')),
('316907a43567b37bbbd0bfa7702a2cca', 'e9646eb75e5a26c6263411439510682d', '2', 'Any safety concerns to report?', 1, 'No', datetime('2023-07-04 17:10:00'), 0, '12:00:00', 1, datetime('2023-07-04 17:10:00'), datetime('2023-07-04 17:10:00')),
('bfc157879665d613e714eda67df5a9cd', '53b01e78967ddb8fd167d323480fc1ee', '1', 'Confirm your scheduled start time', 1, 'Confirmed', datetime('2023-07-03 08:50:00'), 0, '12:00:00', 0, datetime('2023-07-03 08:50:00'), datetime('2023-07-03 08:50:00')),
('012dc6ef6cbc05fc208336fa67af070a', '2b6b4824dac1a86cf9a4146cb09e0239', '1', 'Confirm your scheduled start time', 1, 'Confirmed', datetime('2023-07-03 08:45:00'), 0, '12:00:00', 0, datetime('2023-07-03 08:45:00'), datetime('2023-07-03 08:45:00')),
('a4da79eea2335f04ae36d292e3ecd138', 'faa2340808564d21734e130e6c8ef0e5', '1', 'Confirm your scheduled start time', 1, 'Confirmed', datetime('2023-07-04 09:00:00'), 0, '12:00:00', 0, datetime('2023-07-04 09:00:00'), datetime('2023-07-04 09:00:00')),
('83f3e5449c8ee183f3ef65219466b31a', '4a7b4dfdea455a64cbf7f12e980c558d', '3', 'Did you work overtime today?', 1, 'No', datetime('2023-07-03 17:05:00'), 1, '24:00:00', 1, datetime('2023-07-03 17:05:00'), datetime('2023-07-03 17:05:00')),
('cd32240af3c1b42119ceb61a8cad7f7a', '709ce40be71e0eaf76482b432d82bb1f', '3', 'Did you work overtime today?', 1, 'Yes', datetime('2023-07-03 16:58:00'), 1, '24:00:00', 1, datetime('2023-07-03 16:58:00'), datetime('2023-07-03 16:58:00')),
-- Prompts for  events
('e1f2a3b4c5d6789012345678901234ef', 'a1b2c3d4e5f6789012345678901234ab', '1', 'Confirm your scheduled start time', 1, NULL, NULL, 0, '12:00:00', 0, datetime('2026-01-15 09:30:00'), datetime('2026-01-15 09:30:00')),
('f2a3b4c5d6789012345678901234ef01', 'a1b2c3d4e5f6789012345678901234ab', '1', 'Did you take all required breaks today?', 1, NULL, NULL, 0, '12:00:00', 1, datetime('2026-01-15 09:30:00'), datetime('2026-01-15 09:30:00')),
('a3b4c5d6789012345678901234ef0123', 'b2c3d4e5f6789012345678901234abcd', '2', 'Any safety concerns to report?', 1, NULL, NULL, 1, '24:00:00', 1, datetime('2026-01-15 17:30:00'), datetime('2026-01-15 17:30:00')),
('b4c5d6789012345678901234ef012345', 'b2c3d4e5f6789012345678901234abcd', '3', 'Did you work overtime today?', 1, NULL, NULL, 1, '24:00:00', 1, datetime('2026-01-15 17:30:00'), datetime('2026-01-15 17:30:00')),
-- Prompts for proper Workday format worker ID
('c5d6789012345678901234ef01234567', 'c3d4e5f6789012345678901234abcdef', '1', 'Confirm your scheduled start time', 1, NULL, NULL, 0, '12:00:00', 0, datetime('2026-01-15 09:30:00'), datetime('2026-01-15 09:30:00')),
('d6789012345678901234ef0123456789', 'c3d4e5f6789012345678901234abcdef', '1', 'Did you take all required breaks today?', 1, NULL, NULL, 0, '12:00:00', 1, datetime('2026-01-15 09:30:00'), datetime('2026-01-15 09:30:00')),
('e789012345678901234ef012345678901', 'd4e5f6789012345678901234abcdef01', '2', 'Any safety concerns to report?', 1, NULL, NULL, 1, '24:00:00', 1, datetime('2026-01-15 17:30:00'), datetime('2026-01-15 17:30:00')),
('f89012345678901234ef0123456789012', 'd4e5f6789012345678901234abcdef01', '3', 'Did you work overtime today?', 1, NULL, NULL, 1, '24:00:00', 1, datetime('2026-01-15 17:30:00'), datetime('2026-01-15 17:30:00'));

-- Time Attestation Prompt Response Options (time_attestation_prompt_response_options)
INSERT INTO time_attestation_prompt_response_options (response_option_id, prompt_id, "order", has_followup_prompt, requires_comment, descriptor) VALUES
-- Response options for 'Did you take all required breaks today?' prompts
('ed5b66d5e98048ca99538c4d72ea25fd', '345919ff4a26efe61e09686b9e905283', '1', 0, 0, 'Yes, I took all required breaks'),
('363dd04ece99497a9608bd98c5888fbc', '345919ff4a26efe61e09686b9e905283', '2', 1, 1, 'No, I did not take all breaks'),
('ed5b66d5e98048ca99538c4d72ea25fe', '078df8fb2b002a832524361b483b1ad5', '1', 0, 0, 'Yes, I took all required breaks'),
('363dd04ece99497a9608bd98c5888fbd', '078df8fb2b002a832524361b483b1ad5', '2', 1, 1, 'No, I did not take all breaks'),
('ed5b66d5e98048ca99538c4d72ea25ff', '0c9a66a6f2964ea3aa0dbe2b8c8f3a11', '1', 0, 0, 'Yes, I took all required breaks'),
('363dd04ece99497a9608bd98c5888fbe', '0c9a66a6f2964ea3aa0dbe2b8c8f3a11', '2', 1, 1, 'No, I did not take all breaks'),
('ed5b66d5e98048ca99538c4d72ea25fg', '6bf3f9a0c2a6456a9a7e3f74f6a1d9ef', '1', 0, 0, 'Yes, I took all required breaks'),
('363dd04ece99497a9608bd98c5888fbf', '6bf3f9a0c2a6456a9a7e3f74f6a1d9ef', '2', 1, 1, 'No, I did not take all breaks'),
('ed5b66d5e98048ca99538c4d72ea25fh', '3b0410b2e655c5ffa22c934545c2949f', '1', 0, 0, 'Yes, I took all required breaks'),
('363dd04ece99497a9608bd98c5888fbg', '3b0410b2e655c5ffa22c934545c2949f', '2', 1, 1, 'No, I did not take all breaks'),
('ed5b66d5e98048ca99538c4d72ea25fi', 'd6789012345678901234ef0123456789', '1', 0, 0, 'Yes, I took all required breaks'),
('363dd04ece99497a9608bd98c5888fbh', 'd6789012345678901234ef0123456789', '2', 1, 1, 'No, I did not take all breaks'),
('ed5b66d5e98048ca99538c4d72ea25fj', 'f2a3b4c5d6789012345678901234ef01', '1', 0, 0, 'Yes, I took all required breaks'),
('363dd04ece99497a9608bd98c5888fbi', 'f2a3b4c5d6789012345678901234ef01', '2', 1, 1, 'No, I did not take all breaks'),

-- Response options for 'Any safety concerns to report?' prompts
('ed5b66d5e98048ca99538c4d72ea25fk', '088207d9fa475dd924e309e9755a35c9', '1', 0, 0, 'No safety concerns'),
('363dd04ece99497a9608bd98c5888fbj', '088207d9fa475dd924e309e9755a35c9', '2', 1, 1, 'Yes, I have safety concerns'),
('ed5b66d5e98048ca99538c4d72ea25fl', '4df9a4c07b0b4e8a8e807f6e86e4c0f2', '1', 0, 0, 'No safety concerns'),
('363dd04ece99497a9608bd98c5888fbk', '4df9a4c07b0b4e8a8e807f6e86e4c0f2', '2', 1, 1, 'Yes, I have safety concerns'),
('ed5b66d5e98048ca99538c4d72ea25fm', 'c3c0f4b0ad19473b9d8bf9f0f0e1a2b3', '1', 0, 0, 'No safety concerns'),
('363dd04ece99497a9608bd98c5888fbl', 'c3c0f4b0ad19473b9d8bf9f0f0e1a2b3', '2', 1, 1, 'Yes, I have safety concerns'),
('ed5b66d5e98048ca99538c4d72ea25fn', '316907a43567b37bbbd0bfa7702a2cca', '1', 0, 0, 'No safety concerns'),
('363dd04ece99497a9608bd98c5888fbm', '316907a43567b37bbbd0bfa7702a2cca', '2', 1, 1, 'Yes, I have safety concerns'),
('ed5b66d5e98048ca99538c4d72ea25fo', 'e789012345678901234ef012345678901', '1', 0, 0, 'No safety concerns'),
('363dd04ece99497a9608bd98c5888fbn', 'e789012345678901234ef012345678901', '2', 1, 1, 'Yes, I have safety concerns'),
('ed5b66d5e98048ca99538c4d72ea25fp', 'a3b4c5d6789012345678901234ef0123', '1', 0, 0, 'No safety concerns'),
('363dd04ece99497a9608bd98c5888fbo', 'a3b4c5d6789012345678901234ef0123', '2', 1, 1, 'Yes, I have safety concerns'),

-- Response options for 'Confirm your scheduled start time' prompts
('ed5b66d5e98048ca99538c4d72ea25fq', 'bfc157879665d613e714eda67df5a9cd', '1', 0, 0, 'Confirmed'),
('363dd04ece99497a9608bd98c5888fbp', 'bfc157879665d613e714eda67df5a9cd', '2', 0, 1, 'Need to clarify'),
('ed5b66d5e98048ca99538c4d72ea25fr', '012dc6ef6cbc05fc208336fa67af070a', '1', 0, 0, 'Confirmed'),
('363dd04ece99497a9608bd98c5888fbq', '012dc6ef6cbc05fc208336fa67af070a', '2', 0, 1, 'Need to clarify'),
('ed5b66d5e98048ca99538c4d72ea25fs', 'a4da79eea2335f04ae36d292e3ecd138', '1', 0, 0, 'Confirmed'),
('363dd04ece99497a9608bd98c5888fbr', 'a4da79eea2335f04ae36d292e3ecd138', '2', 0, 1, 'Need to clarify'),
('ed5b66d5e98048ca99538c4d72ea25ft', 'e1f2a3b4c5d6789012345678901234ef', '1', 0, 0, 'Confirmed'),
('363dd04ece99497a9608bd98c5888fbs', 'e1f2a3b4c5d6789012345678901234ef', '2', 0, 1, 'Need to clarify'),
('ed5b66d5e98048ca99538c4d72ea25fu', 'c5d6789012345678901234ef01234567', '1', 0, 0, 'Confirmed'),
('363dd04ece99497a9608bd98c5888fbt', 'c5d6789012345678901234ef01234567', '2', 0, 1, 'Need to clarify'),

-- Response options for 'Did you work overtime today?' prompts
('ed5b66d5e98048ca99538c4d72ea25fv', '83f3e5449c8ee183f3ef65219466b31a', '1', 0, 0, 'Yes, I worked overtime'),
('363dd04ece99497a9608bd98c5888fbu', '83f3e5449c8ee183f3ef65219466b31a', '2', 0, 1, 'No, this was regular time'),
('ed5b66d5e98048ca99538c4d72ea25fw', 'cd32240af3c1b42119ceb61a8cad7f7a', '1', 0, 0, 'Yes, I worked overtime'),
('363dd04ece99497a9608bd98c5888fbv', 'cd32240af3c1b42119ceb61a8cad7f7a', '2', 0, 1, 'No, this was regular time'),
('ed5b66d5e98048ca99538c4d72ea25fx', 'b4c5d6789012345678901234ef012345', '1', 0, 0, 'Yes, I worked overtime'),
('363dd04ece99497a9608bd98c5888fbw', 'b4c5d6789012345678901234ef012345', '2', 0, 1, 'No, this was regular time'),
('ed5b66d5e98048ca99538c4d72ea25fy', 'f89012345678901234ef0123456789012', '1', 0, 0, 'Yes, I worked overtime'),
('363dd04ece99497a9608bd98c5888fbx', 'f89012345678901234ef0123456789012', '2', 0, 1, 'No, this was regular time');

-- Analytics Buckets (analytics_buckets)
-- Note: JSON fields stored as TEXT, using properly escaped JSON strings
-- In SQL strings, backslashes must be doubled: \ becomes \ when stored
INSERT INTO analytics_buckets (bucket_id, bucket_name, table_name, dataset_name, status, owner_id, creator_id, description, operation_id, operation_descriptor, schema_data, stats_data, files_data, created_at, updated_at) VALUES
('8c7aa0ffde1d8916d97e3e29f007cfc8', 'Employee_Turnover_Analysis', 'employee_turnover', 'HR_Analytics', 'Completed', 1, 2, 'Analysis of employee turnover patterns and causes', 'OP_INSERT', 'Insert Data', '{"fields":[{"id":"employee_id","name":"Employee ID","ordinal":0,"description":"Unique employee identifier","type":{"name":"String","id":"Schema_Field_Type=String"}},{"id":"termination_date","name":"Termination Date","ordinal":1,"description":"Date of employee termination","parseFormat":"yyyy-MM-dd","type":{"name":"Date","id":"Schema_Field_Type=Date"}},{"id":"turnover_reason","name":"Turnover Reason","ordinal":2,"description":"Reason for employee turnover","type":{"name":"String","id":"Schema_Field_Type=String"}}],"parseOptions":{"type":"CSV","charset":"UTF-8","fieldsDelimitedBy":",","headerLinesToIgnore":1,"fieldsEnclosedBy":"\"","ignoreTrailingExtraFields":false,"ignoreTrailingMissingFields":false,"recordsDelimitedBy":"\n","ignoreTrailingWhitespaces":true,"ignoreLeadingWhitespaces":true}}', '{"processsedFiles":3,"wBucketSize":5242880,"totalRowCount":1250,"errorRowCount":5,"producedEncodedFilesSize":4194304}', '[{"id":"file_001","descriptor":"turnover_data_2023_q1.csv"},{"id":"file_002","descriptor":"turnover_data_2023_q2.csv"},{"id":"file_003","descriptor":"turnover_data_2023_q3.csv"}]', datetime('2023-06-01 10:00:00'), datetime('2023-06-15 14:30:00')),
('4ebc183f20d4b6aef8058f312f55a01d', 'Compensation_Benchmarking', 'compensation_data', 'HR_Analytics', 'Success', 2, 2, 'Industry compensation benchmarking analysis', 'OP_UPDATE', 'Update Data', '{"fields":[{"id":"job_title","name":"Job Title","ordinal":0,"description":"Employee job title","type":{"name":"String","id":"Schema_Field_Type=String"}},{"id":"salary","name":"Salary","ordinal":1,"description":"Annual salary amount","type":{"name":"Decimal","id":"Schema_Field_Type=Decimal"},"precision":10,"scale":2},{"id":"market_percentile","name":"Market Percentile","ordinal":2,"description":"Salary percentile in market","type":{"name":"Decimal","id":"Schema_Field_Type=Decimal"},"precision":5,"scale":2}],"parseOptions":{"type":"CSV","charset":"UTF-8","fieldsDelimitedBy":",","headerLinesToIgnore":1,"fieldsEnclosedBy":"\"","ignoreTrailingExtraFields":false,"ignoreTrailingMissingFields":false,"recordsDelimitedBy":"\n","ignoreTrailingWhitespaces":true,"ignoreLeadingWhitespaces":true}}', '{"processsedFiles":1,"wBucketSize":2097152,"totalRowCount":450,"errorRowCount":0,"producedEncodedFilesSize":1572864}', '[{"id":"file_004","descriptor":"compensation_benchmark_2023.csv"}]', datetime('2023-05-15 09:30:00'), datetime('2023-05-30 16:45:00')),
('dad256db28b1618e9f37f5b3e0bcf4cf', 'Recruiting_Effectiveness', 'recruiting_metrics', 'Talent_Analytics', 'New', 4, 4, 'Analysis of recruiting channel effectiveness', 'OP_INSERT', 'Insert Data', '{"fields":[{"id":"channel","name":"Recruiting Channel","ordinal":0,"description":"Source of candidate","type":{"name":"String","id":"Schema_Field_Type=String"}},{"id":"candidates","name":"Candidates","ordinal":1,"description":"Number of candidates","type":{"name":"Integer","id":"Schema_Field_Type=Integer"}},{"id":"hires","name":"Hires","ordinal":2,"description":"Number of hires","type":{"name":"Integer","id":"Schema_Field_Type=Integer"}}],"parseOptions":{"type":"CSV","charset":"UTF-8","fieldsDelimitedBy":",","headerLinesToIgnore":1,"fieldsEnclosedBy":"\"","ignoreTrailingExtraFields":false,"ignoreTrailingMissingFields":false,"recordsDelimitedBy":"\n","ignoreTrailingWhitespaces":true,"ignoreLeadingWhitespaces":true}}', '{"processsedFiles":0,"wBucketSize":0,"totalRowCount":0,"errorRowCount":0,"producedEncodedFilesSize":0}', '[]', datetime('2023-07-01 11:00:00'), datetime('2023-07-01 11:00:00')),
('d89b16521a476f4cd19955e6dfd4d4ac', 'Performance_Analytics', 'performance_data', 'Performance_Analytics', 'Processing', 3, 3, 'Employee performance metrics and trends', 'OP_INSERT', 'Insert Data', '{"fields":[{"id":"worker_id","name":"Worker ID","ordinal":0,"description":"Worker identifier","type":{"name":"String","id":"Schema_Field_Type=String"}},{"id":"score","name":"Performance Score","ordinal":1,"description":"Performance rating score","type":{"name":"Decimal","id":"Schema_Field_Type=Decimal"},"precision":3,"scale":1},{"id":"review_date","name":"Review Date","ordinal":2,"description":"Date of performance review","parseFormat":"yyyy-MM-dd","type":{"name":"Date","id":"Schema_Field_Type=Date"}}],"parseOptions":{"type":"CSV","charset":"UTF-8","fieldsDelimitedBy":",","headerLinesToIgnore":1,"fieldsEnclosedBy":"\"","ignoreTrailingExtraFields":false,"ignoreTrailingMissingFields":false,"recordsDelimitedBy":"\n","ignoreTrailingWhitespaces":true,"ignoreLeadingWhitespaces":true}}', '{"processsedFiles":2,"wBucketSize":3145728,"totalRowCount":800,"errorRowCount":12,"producedEncodedFilesSize":2516582}', '[{"id":"file_005","descriptor":"performance_q1_2023.csv"},{"id":"file_006","descriptor":"performance_q2_2023.csv"}]', datetime('2023-07-10 08:15:00'), datetime('2023-07-10 08:15:00')),
('9b4366dbaff27d92c25a754139f122bd', 'Payroll_Analysis', 'payroll_summary', 'Finance_Analytics', 'Warning', 1, 1, 'Payroll cost analysis and forecasting', 'OP_INSERT', 'Insert Data', '{"fields":[{"id":"pay_period","name":"Pay Period","ordinal":0,"description":"Pay period identifier","type":{"name":"String","id":"Schema_Field_Type=String"}},{"id":"total_cost","name":"Total Cost","ordinal":1,"description":"Total payroll cost","type":{"name":"Decimal","id":"Schema_Field_Type=Decimal"},"precision":12,"scale":2},{"id":"employee_count","name":"Employee Count","ordinal":2,"description":"Number of employees","type":{"name":"Integer","id":"Schema_Field_Type=Integer"}}],"parseOptions":{"type":"CSV","charset":"UTF-8","fieldsDelimitedBy":",","headerLinesToIgnore":1,"fieldsEnclosedBy":"\"","ignoreTrailingExtraFields":false,"ignoreTrailingMissingFields":false,"recordsDelimitedBy":"\n","ignoreTrailingWhitespaces":true,"ignoreLeadingWhitespaces":true}}', '{"processsedFiles":1,"wBucketSize":1048576,"totalRowCount":24,"errorRowCount":2,"producedEncodedFilesSize":786432}', '[{"id":"file_007","descriptor":"payroll_2023_summary.csv"}]', datetime('2023-06-20 14:00:00'), datetime('2023-06-25 10:30:00')),
('e4097fb928b2e2b69a125bff81602da2', 'Training_Effectiveness', 'training_metrics', 'Learning_Analytics', 'Failed', 2, 4, 'Training program effectiveness analysis', 'OP_INSERT', 'Insert Data', '{"fields":[{"id":"training_id","name":"Training ID","ordinal":0,"description":"Training program identifier","type":{"name":"String","id":"Schema_Field_Type=String"}},{"id":"completion_rate","name":"Completion Rate","ordinal":1,"description":"Training completion percentage","type":{"name":"Decimal","id":"Schema_Field_Type=Decimal"},"precision":5,"scale":2},{"id":"satisfaction_score","name":"Satisfaction Score","ordinal":2,"description":"Participant satisfaction rating","type":{"name":"Decimal","id":"Schema_Field_Type=Decimal"},"precision":3,"scale":1}],"parseOptions":{"type":"CSV","charset":"UTF-8","fieldsDelimitedBy":",","headerLinesToIgnore":1,"fieldsEnclosedBy":"\"","ignoreTrailingExtraFields":false,"ignoreTrailingMissingFields":false,"recordsDelimitedBy":"\n","ignoreTrailingWhitespaces":true,"ignoreLeadingWhitespaces":true}}', '{"processsedFiles":0,"wBucketSize":0,"totalRowCount":0,"errorRowCount":150,"producedEncodedFilesSize":0}', '[]', datetime('2023-07-05 16:45:00'), datetime('2023-07-06 09:20:00'));

-- Purchase Orders (purchase_orders)
INSERT INTO purchase_orders (po_id, po_number, supplier_id, requester_id, total_amount, currency_code, status, order_date, expected_delivery_date, approver_id, approved_at, receiver_id, received_at, tax_amount, freight_amount, other_charges, created_at, updated_at) VALUES
('ad39238ae839deacc01ef2d1a141856e', 'PO-2023-001', '10aac6645f5569c389ece2355b74aa22', 'e2728b1e35a3f520714fb45ea4de8dea', 3500.00, 'USD', 'Received', datetime('2023-04-15 00:00:00'), datetime('2023-04-30 00:00:00'), 1, datetime('2023-04-16 10:30:00'), 2, datetime('2023-04-29 14:00:00'), 280.00, 75.50, 25.00, datetime('2023-04-15 09:30:00'), datetime('2023-04-29 14:00:00')),
('3cdc63557993514741fa37245d9ff157', 'PO-2023-002', 'efdaed5738c5eb9291df6e8ab86b86ae', '54e9a7bd77269efeb66fbedbb60274fe', 12500.00, 'USD', 'Approved', datetime('2023-05-10 00:00:00'), datetime('2023-06-10 00:00:00'), 1, datetime('2023-05-11 14:45:00'), NULL, NULL, 1000.00, 150.00, 50.00, datetime('2023-05-10 11:15:00'), datetime('2023-05-11 14:45:00')),
('a88c0af4382cb4404320adfd48681f64', 'PO-2023-003', '2e0399905a48e5618e393c863d5148b3', 'f820089da69e7b340950a0b19dfdae71', 750.00, 'USD', 'Submitted', datetime('2023-07-01 00:00:00'), datetime('2023-07-15 00:00:00'), NULL, NULL, NULL, NULL, 60.00, 125.00, 15.00, datetime('2023-07-01 09:45:00'), datetime('2023-07-01 09:45:00')),
('052db9fb9ce54c3357fcb3d86ca723da', 'PO-2023-004', '34086be7ecfb2efd2eca326931295ae9', 'e2728b1e35a3f520714fb45ea4de8dea', 5000.00, 'USD', 'Draft', datetime('2023-07-05 00:00:00'), datetime('2023-07-20 00:00:00'), NULL, NULL, NULL, NULL, 400.00, 0.00, 100.00, datetime('2023-07-05 10:30:00'), datetime('2023-07-05 10:30:00'));

-- Purchase Order Lines (purchase_order_lines)
INSERT INTO purchase_order_lines (line_id, po_id, item_description, quantity, unit_price, line_amount, line_order, created_at, updated_at) VALUES
('7b5c9db64f45378b75c33267d6466ec1', 'ad39238ae839deacc01ef2d1a141856e', 'Office Chairs - Ergonomic Model', 10, 250.00, 2500.00, 1, datetime('2023-04-15 09:30:00'), datetime('2023-04-15 09:30:00')),
('137ed51135ecc1727195ca7944f5cc31', 'ad39238ae839deacc01ef2d1a141856e', 'Monitor Stands - Adjustable', 20, 50.00, 1000.00, 2, datetime('2023-04-15 09:30:00'), datetime('2023-04-15 09:30:00')),
('08bea0044501dbdec913ef0050a4d81c', '3cdc63557993514741fa37245d9ff157', 'Developer Workstations - High End', 5, 2500.00, 12500.00, 1, datetime('2023-05-10 11:15:00'), datetime('2023-05-10 11:15:00')),
('9d23451a8907596462a705d6c19876c6', 'a88c0af4382cb4404320adfd48681f64', 'Shipping - Overnight', 3, 250.00, 750.00, 1, datetime('2023-07-01 09:45:00'), datetime('2023-07-01 09:45:00')),
('41536b3796c12d43ffa418262c077b79', '052db9fb9ce54c3357fcb3d86ca723da', 'Conference Room A/V Setup', 1, 5000.00, 5000.00, 1, datetime('2023-07-05 10:30:00'), datetime('2023-07-05 10:30:00'));

-- Spend Categories (spend_categories)
INSERT INTO spend_categories (category_id, category_name, category_description, created_at, updated_at) VALUES
('SPEND_OFFICE', 'Office Supplies', 'General office supplies and furniture', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('SPEND_IT', 'Information Technology', 'IT equipment and software', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('SPEND_SHIPPING', 'Shipping & Logistics', 'Shipping and delivery services', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('SPEND_FACILITIES', 'Facilities & Equipment', 'Facility improvements and equipment', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Units of Measure (units_of_measure)
INSERT INTO units_of_measure (unit_id, unit_name, unit_abbreviation, unit_type, created_at, updated_at) VALUES
('UNIT_EACH', 'Each', 'EA', 'Count', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('UNIT_SET', 'Set', 'SET', 'Count', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('UNIT_SERVICE', 'Service', 'SVC', 'Service', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('UNIT_INSTALLATION', 'Installation', 'INST', 'Service', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Tax Codes (tax_codes)
INSERT INTO tax_codes (tax_code_id, tax_code_name, tax_rate, tax_description, created_at, updated_at) VALUES
('TAX_STANDARD', 'Standard Sales Tax', 8.00, 'Standard sales tax rate', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('TAX_EXEMPT', 'Tax Exempt', 0.00, 'Tax exempt items', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('TAX_REDUCED', 'Reduced Tax Rate', 4.00, 'Reduced tax rate for specific items', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Locations (locations)
INSERT INTO locations (location_id, location_name, address_line1, address_line2, city, state, postal_code, country, created_at, updated_at) VALUES
('LOC_SF_MAIN', 'San Francisco Main Office', '123 Market Street', 'Floor 15', 'San Francisco', 'CA', '94105', 'USA', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('LOC_NY_OFFICE', 'New York Office', '456 Broadway', 'Suite 2000', 'New York', 'NY', '10013', 'USA', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('LOC_WAREHOUSE', 'Central Warehouse', '789 Industrial Blvd', NULL, 'Oakland', 'CA', '94607', 'USA', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Purchase Order Line Details (purchase_order_line_details)
INSERT INTO purchase_order_line_details (detail_id, line_id, spend_category_id, unit_of_measure_id, tax_code_id, location_id, lead_time_days, supplier_item_id, item_name, memo, delivery_type, tax_applicability, created_at, updated_at) VALUES
('6d6d62599d39545e1ff9744527a1a21b', '7b5c9db64f45378b75c33267d6466ec1', 'SPEND_OFFICE', 'UNIT_EACH', 'TAX_STANDARD', 'LOC_SF_MAIN', 14, 'CHAIR-ERG-001', 'Ergonomic Office Chair Model X200', 'High-quality ergonomic chairs for engineering team', 'Standard Delivery', 'Taxable', datetime('2023-04-15 09:30:00'), datetime('2023-04-15 09:30:00')),
('c7439c1d38a21115d286108e79561c45', '137ed51135ecc1727195ca7944f5cc31', 'SPEND_OFFICE', 'UNIT_EACH', 'TAX_STANDARD', 'LOC_SF_MAIN', 7, 'STAND-ADJ-001', 'Adjustable Monitor Stand Pro', 'Adjustable monitor stands for dual monitor setups', 'Standard Delivery', 'Taxable', datetime('2023-04-15 09:30:00'), datetime('2023-04-15 09:30:00')),
('54a81cfb146c0fae8ec21142abdf68af', '08bea0044501dbdec913ef0050a4d81c', 'SPEND_IT', 'UNIT_SET', 'TAX_STANDARD', 'LOC_SF_MAIN', 21, 'WORKSTATION-DEV-001', 'Developer Workstation Complete', 'High-end development workstations with monitors', 'White Glove Delivery', 'Taxable', datetime('2023-05-10 11:15:00'), datetime('2023-05-10 11:15:00')),
('20e4361f58f4c5f7875979678b5839ce', '9d23451a8907596462a705d6c19876c6', 'SPEND_SHIPPING', 'UNIT_SERVICE', 'TAX_EXEMPT', NULL, 1, 'SHIP-OVERNIGHT', 'Overnight Shipping Service', 'Express overnight shipping for urgent delivery', 'Overnight', 'Non-Taxable', datetime('2023-07-01 09:45:00'), datetime('2023-07-01 09:45:00')),
('15326023b4feaf580c1140df27cf1095', '41536b3796c12d43ffa418262c077b79', 'SPEND_FACILITIES', 'UNIT_INSTALLATION', 'TAX_STANDARD', 'LOC_SF_MAIN', 30, 'AV-SETUP-CONF', 'Conference Room A/V System', 'Complete audio/visual setup for main conference room', 'Installation Service', 'Taxable', datetime('2023-07-05 10:30:00'), datetime('2023-07-05 10:30:00'));

-- Enhanced Worktags with comprehensive categories
INSERT INTO worktags (worktag_id, worktag_type, worktag_name, worktag_description, created_at, updated_at) VALUES
('WT_bf0ac930a0ebc6e4144d8b41edf12e2e', 'Project', 'Website Redesign', 'Website redesign project worktag', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('WT_DEPT_ENG', 'Department', 'Engineering', 'Engineering department worktag', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('WT_COST_OFFICE', 'Cost Center', 'Office Setup', 'Office setup and furniture cost center', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('WT_COST_IT', 'Cost Center', 'IT Equipment', 'IT equipment and infrastructure cost center', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('WT_DEPT_HR', 'Department', 'Human Resources', 'Human Resources department worktag', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('WT_DEPT_SALES', 'Department', 'Sales', 'Sales department worktag', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('WT_DEPT_FACILITIES', 'Department', 'Facilities', 'Facilities management department worktag', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('WT_DEPT_MEDICAL', 'Department', 'Medical', 'Medical department worktag', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('WT_COST_SHIPPING', 'Cost Center', 'Shipping Costs', 'Shipping and logistics cost center', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('WT_COST_EVENTS', 'Cost Center', 'Events & Training', 'Events and training cost center', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('WT_COST_MEDICAL', 'Cost Center', 'Medical Expenses', 'Medical and health-related expenses', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('WT_REGION_WEST', 'Region', 'West Coast', 'West Coast regional worktag', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('WT_REGION_EAST', 'Region', 'East Coast', 'East Coast regional worktag', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('WT_FUND_CAPEX', 'Fund', 'Capital Expenditure', 'Capital expenditure funding source', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('WT_FUND_OPEX', 'Fund', 'Operating Expenditure', 'Operating expenditure funding source', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Purchase Order Line Worktags (purchase_order_line_worktags)
INSERT INTO purchase_order_line_worktags (line_worktag_id, line_id, worktag_id, created_at, updated_at) VALUES
('bb21a82315ada3c4342f9ed653daf132', '7b5c9db64f45378b75c33267d6466ec1', 'WT_COST_OFFICE', datetime('2023-04-15 09:30:00'), datetime('2023-04-15 09:30:00')),
('59f81fd75db5f002a8d8a7558e79be68', '7b5c9db64f45378b75c33267d6466ec1', 'WT_DEPT_ENG', datetime('2023-04-15 09:30:00'), datetime('2023-04-15 09:30:00')),
('37f9bf919242de2d0f4dbcea8f344cef', '137ed51135ecc1727195ca7944f5cc31', 'WT_COST_OFFICE', datetime('2023-04-15 09:30:00'), datetime('2023-04-15 09:30:00')),
('868ec000ac8776bdd0e443ba69f4a9af', '08bea0044501dbdec913ef0050a4d81c', 'WT_COST_IT', datetime('2023-05-10 11:15:00'), datetime('2023-05-10 11:15:00')),
('597d7c57329f556217aa69f440874209', '08bea0044501dbdec913ef0050a4d81c', 'WT_bf0ac930a0ebc6e4144d8b41edf12e2e', datetime('2023-05-10 11:15:00'), datetime('2023-05-10 11:15:00')),
('c9e432459e55ea1e58cee2516668847e', '41536b3796c12d43ffa418262c077b79', 'WT_COST_OFFICE', datetime('2023-07-05 10:30:00'), datetime('2023-07-05 10:30:00'));

-- Requisitions (requisitions) - Enhanced with additional fields
INSERT INTO requisitions (requisition_id, requisition_number, requester_id, total_amount, currency_code, status, approver_id, approved_at, converted_to_po_id, created_at, updated_at) VALUES
('680f30e66906050a69bb311ce5a13e9e', 'REQ-2023-001', 'e2728b1e35a3f520714fb45ea4de8dea', 3500.00, 'USD', 'Approved', 1, datetime('2023-04-14 15:30:00'), 'ad39238ae839deacc01ef2d1a141856e', datetime('2023-04-10 10:00:00'), datetime('2023-04-14 15:30:00')),
('0e72dabc1b848cfc13175d15d2126b23', 'REQ-2023-002', '54e9a7bd77269efeb66fbedbb60274fe', 12500.00, 'USD', 'Approved', 1, datetime('2023-05-09 16:30:00'), '3cdc63557993514741fa37245d9ff157', datetime('2023-05-08 14:15:00'), datetime('2023-05-09 16:30:00')),
('acc4627a395148b8cfd96dd120573467', 'REQ-2023-003', 'f820089da69e7b340950a0b19dfdae71', 750.00, 'USD', 'Approved', 3, datetime('2023-06-30 14:00:00'), 'a88c0af4382cb4404320adfd48681f64', datetime('2023-06-29 11:30:00'), datetime('2023-06-30 14:00:00')),
('1f9443af1bd5ea139d2fc6e77755f081', 'REQ-2023-004', 'e2728b1e35a3f520714fb45ea4de8dea', 5000.00, 'USD', 'Draft', NULL, NULL, NULL, datetime('2023-07-03 09:15:00'), datetime('2023-07-03 09:15:00')),
('c35426d9334a7f7c76401bd5a6af4dee', 'REQ-2023-005', 'a73daa424458ce9edd13fc3e589e111b', 2000.00, 'USD', 'Submitted', NULL, NULL, NULL, datetime('2023-07-02 10:45:00'), datetime('2023-07-02 10:45:00')),
('9cbf7c0cf3d92513fbc725d3ec074845', 'REQ-2023-006', '892100a3e3d72004c13969a74929b46d', 8500.00, 'USD', 'Approved', 2, datetime('2023-08-15 11:00:00'), '052db9fb9ce54c3357fcb3d86ca723da', datetime('2023-08-10 14:30:00'), datetime('2023-08-15 11:00:00'));

-- Commodity Codes (commodity_codes)
INSERT INTO commodity_codes (code_id, code_name, code_description, created_at, updated_at) VALUES
('COMM_OFFICE', 'Office Furniture', 'Office furniture and equipment', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('COMM_IT', 'Information Technology', 'IT equipment and software', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('COMM_SHIPPING', 'Shipping Services', 'Shipping and logistics services', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('COMM_AV', 'Audio Visual', 'Audio visual equipment and services', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('COMM_CATERING', 'Catering Services', 'Food and catering services', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('COMM_MEDICAL', 'Medical Equipment', 'Medical devices and equipment', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Reason Codes (reason_codes)
INSERT INTO reason_codes (reason_id, reason_name, reason_description, created_at, updated_at) VALUES
('REASON_REPLACE', 'Equipment Replacement', 'Replacing old or broken equipment', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('REASON_EXPAND', 'Business Expansion', 'Supporting business growth and expansion', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('REASON_URGENT', 'Urgent Need', 'Urgent business requirement', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('REASON_PLANNED', 'Planned Purchase', 'Planned procurement activity', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('REASON_MEDICAL', 'Medical Procedure', 'Medical procedure or treatment', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Requisition Types (requisition_types)
INSERT INTO requisition_types (type_id, type_name, type_description, bill_only, par_replenishment, inactive, just_in_time, consignment, inventory_replenishment, procedure_information, has_service, supplier_contract_request, created_at, updated_at) VALUES
('REQTYPE_STANDARD', 'Standard Requisition', 'Standard procurement requisition', 0, 0, 0, 0, 0, 0, 0, 0, 0, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('REQTYPE_SERVICE', 'Service Requisition', 'Service-based requisition', 0, 0, 0, 0, 0, 0, 0, 1, 0, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('REQTYPE_MEDICAL', 'Medical Requisition', 'Medical procedure requisition', 0, 0, 0, 0, 0, 0, 1, 1, 0, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('REQTYPE_URGENT', 'Urgent Requisition', 'High priority urgent requisition', 0, 0, 0, 1, 0, 0, 0, 0, 0, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('REQTYPE_CONTRACT', 'Contract Requisition', 'Supplier contract request', 0, 0, 0, 0, 0, 0, 0, 1, 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Contacts (contacts)
INSERT INTO contacts (contact_id, contact_name, contact_email, contact_phone, contact_title, organization_id, created_at, updated_at) VALUES
('c7d332863cbcc53f7b6b0c6abde975fe', 'John Smith', 'john.smith@techcorp.com', '+1-555-0101', 'Facilities Manager', 'b00bc992ef25f1a9a8d63291e20efc8d', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4143490fb021fca782ec007c57752ec0', 'Mary Johnson', 'mary.johnson@techcorp.com', '+1-555-0102', 'Procurement Specialist', 'b00bc992ef25f1a9a8d63291e20efc8d', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('70dc5f1c92e47ccd32ab8e5431ee4ddd', 'David Wilson', 'david.wilson@techcorp.com', '+1-555-0103', 'IT Manager', '72ca36d6192d02defdd7eb7c510b2ec7', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('91a9cc76c3dde9f7f4b6c71c16db943f', 'Lisa Brown', 'lisa.brown@techcorp.com', '+1-555-0104', 'Office Manager', 'b00bc992ef25f1a9a8d63291e20efc8d', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('6390d4d9cac07868011caae36a45e9da', 'Robert Davis', 'robert.davis@techcorp.com', '+1-555-0105', 'Shipping Coordinator', 'b00bc992ef25f1a9a8d63291e20efc8d', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Addresses (addresses)
INSERT INTO addresses (address_id, address_line1, address_line2, city, state, postal_code, country, address_type, organization_id, created_at, updated_at) VALUES
('40745c3f1959795ea4f4e8db81d71dbb', '123 Main Street', 'Suite 100', 'San Francisco', 'CA', '94105', 'USA', 'Office', 'b00bc992ef25f1a9a8d63291e20efc8d', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4082d9bcc634f97d56201ba2ef24c42e', '456 Tech Boulevard', 'Floor 5', 'San Francisco', 'CA', '94107', 'USA', 'Warehouse', 'b00bc992ef25f1a9a8d63291e20efc8d', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4ddbf030b889f316a14011abb7f866f9', '789 Innovation Drive', NULL, 'Palo Alto', 'CA', '94301', 'USA', 'Office', '72ca36d6192d02defdd7eb7c510b2ec7', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('17bd88f2e0dacb8188f8c07a400e0e43', '321 Business Center', 'Building A', 'San Jose', 'CA', '95110', 'USA', 'Distribution', 'b00bc992ef25f1a9a8d63291e20efc8d', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('8d84a2a7588d04932a573ce8380b8663', '654 Corporate Plaza', 'Suite 200', 'Mountain View', 'CA', '94041', 'USA', 'Office', '7fdf03ea0380e34565d7b179ef00995d', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Supplier Contracts (supplier_contracts)
INSERT INTO supplier_contracts (contract_id, supplier_id, contract_name, contract_number, start_date, end_date, contract_value, currency_code, contract_status, created_at, updated_at) VALUES
('73600664ca88f3e97f58df50e1076115', '10aac6645f5569c389ece2355b74aa22', 'Office Furniture Agreement', 'CNT-2023-001', datetime('2023-01-01 00:00:00'), datetime('2024-12-31 23:59:59'), 500000.00, 'USD', 'Active', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2ed8444c1edcf0d85063d528743eec53', 'efdaed5738c5eb9291df6e8ab86b86ae', 'IT Equipment Contract', 'CNT-2023-002', datetime('2023-01-01 00:00:00'), datetime('2024-12-31 23:59:59'), 1000000.00, 'USD', 'Active', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('1ce246f03eee382d83e173b9394bb896', '2e0399905a48e5618e393c863d5148b3', 'Shipping Services Agreement', 'CNT-2023-003', datetime('2023-01-01 00:00:00'), datetime('2024-12-31 23:59:59'), 250000.00, 'USD', 'Active', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('4ef783442bf5606ff8c48591c79c3249', '34086be7ecfb2efd2eca326931295ae9', 'AV Equipment Contract', 'CNT-2023-004', datetime('2023-01-01 00:00:00'), datetime('2024-12-31 23:59:59'), 300000.00, 'USD', 'Active', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('254c4e2fc8711a7db753e51f08e1e2d8', '8a3cea6f3265ab893da58dc7cea08bd8', 'Catering Services Agreement', 'CNT-2023-005', datetime('2023-01-01 00:00:00'), datetime('2024-12-31 23:59:59'), 150000.00, 'USD', 'Active', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Order From Connections (order_from_connections)
INSERT INTO order_from_connections (connection_id, supplier_id, connection_name, connection_type, is_active, created_at, updated_at) VALUES
('a5d1b231be3fbbbc61a124bd3e91ae01', '10aac6645f5569c389ece2355b74aa22', 'Office Furniture Direct', 'Direct', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('3ec44fcf64dd22b2a0f0274e8926d503', 'efdaed5738c5eb9291df6e8ab86b86ae', 'IT Equipment Portal', 'Portal', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('866af6039836dd8c5a4f0ae71d50ce0d', '2e0399905a48e5618e393c863d5148b3', 'Express Shipping API', 'API', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a1b0928d4acbcdd9aa938f008f20c5a9', '34086be7ecfb2efd2eca326931295ae9', 'AV Solutions Direct', 'Direct', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('1f3ca753b44d81eb600c1ccd171134e2', '8a3cea6f3265ab893da58dc7cea08bd8', 'Catering Connect', 'Portal', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Items (items)
INSERT INTO items (item_id, item_name, item_description, item_category, supplier_id, unit_of_measure_id, unit_cost, is_catalog_item, is_web_item, item_url, image_url, created_at, updated_at) VALUES
('9d3799d11ae33cec178a73fdbfab94b9', 'Ergonomic Office Chair', 'High-quality ergonomic office chair with lumbar support', 'Furniture', '10aac6645f5569c389ece2355b74aa22', 'UNIT_EACH', 250.00, 1, 1, 'https://catalog.supplier1.com/chairs/ergonomic-001', 'https://images.supplier1.com/chair-001.jpg', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2570e8e709ee4ea5e1bb29318e691584', 'Adjustable Monitor Stand', 'Height-adjustable monitor stand with cable management', 'Accessories', '10aac6645f5569c389ece2355b74aa22', 'UNIT_EACH', 50.00, 1, 1, 'https://catalog.supplier1.com/stands/monitor-001', 'https://images.supplier1.com/stand-001.jpg', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0c6b31770def1c501f6c4f8d074ebeb0', 'Developer Workstation', 'High-performance workstation for software development', 'Computers', 'efdaed5738c5eb9291df6e8ab86b86ae', 'UNIT_EACH', 2500.00, 1, 0, NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('292c03d8cd5f1bb6adbf5b813fb974be', 'Overnight Shipping', 'Express overnight shipping service', 'Services', '2e0399905a48e5618e393c863d5148b3', 'UNIT_EACH', 250.00, 0, 0, NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('55e3d91ff02fb2c950e002c2ccaf796e', 'Conference Room AV Setup', 'Complete audio-visual setup for conference rooms', 'Equipment', '34086be7ecfb2efd2eca326931295ae9', 'UNIT_EACH', 5000.00, 0, 0, NULL, NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2b13049f8da7df47d07e7e0d7799c07a', 'Team Building Catering', 'Full catering service for team events', 'Services', '8a3cea6f3265ab893da58dc7cea08bd8', 'UNIT_EACH', 2000.00, 0, 1, 'https://catering.supplier5.com/team-events', NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Item Identifiers (item_identifiers)
INSERT INTO item_identifiers (identifier_id, item_id, identifier_type, identifier_value, created_at, updated_at) VALUES
('40f359452f6911d78112495348fd6c98', '9d3799d11ae33cec178a73fdbfab94b9', 'SKU', 'CHAIR-ERG-001', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('18ceeb1393f0955c0b1b317456863ca1', '9d3799d11ae33cec178a73fdbfab94b9', 'UPC', '123456789012', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('f3c792678fe58b9d792b41cc6ca873f2', '2570e8e709ee4ea5e1bb29318e691584', 'SKU', 'STAND-MON-001', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('a676359fecf400d14a85885fee258e84', '0c6b31770def1c501f6c4f8d074ebeb0', 'Model', 'WS-DEV-2023', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('aefa41606d875c52ee18d9f4b34c5e5e', '55e3d91ff02fb2c950e002c2ccaf796e', 'Model', 'AV-CONF-PRO', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Item Tags (item_tags)
INSERT INTO item_tags (tag_id, tag_name, tag_description, created_at, updated_at) VALUES
('TAG_ERGONOMIC', 'Ergonomic', 'Ergonomically designed products', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('TAG_ADJUSTABLE', 'Adjustable', 'Height or position adjustable items', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('TAG_HIGH_PERFORMANCE', 'High Performance', 'High-performance equipment', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('TAG_EXPRESS', 'Express', 'Express or expedited services', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('TAG_PROFESSIONAL', 'Professional', 'Professional-grade equipment', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Item Tag Associations (item_tag_associations)
INSERT INTO item_tag_associations (item_id, tag_id, created_at, updated_at) VALUES
('9d3799d11ae33cec178a73fdbfab94b9', 'TAG_ERGONOMIC', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9d3799d11ae33cec178a73fdbfab94b9', 'TAG_ADJUSTABLE', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2570e8e709ee4ea5e1bb29318e691584', 'TAG_ADJUSTABLE', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0c6b31770def1c501f6c4f8d074ebeb0', 'TAG_HIGH_PERFORMANCE', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('0c6b31770def1c501f6c4f8d074ebeb0', 'TAG_PROFESSIONAL', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('292c03d8cd5f1bb6adbf5b813fb974be', 'TAG_EXPRESS', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('55e3d91ff02fb2c950e002c2ccaf796e', 'TAG_PROFESSIONAL', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Lot Serial Information (lot_serial_info)
INSERT INTO lot_serial_info (info_id, item_id, lot_number, serial_number, expiry_date, created_at, updated_at) VALUES
('03f80af21fcaacb056925fbf0c312073', '9d3799d11ae33cec178a73fdbfab94b9', 'LOT-2023-001', 'SN-CHAIR-001234', NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e8c69f0d7a78b576a75d1837ff82069c', '2570e8e709ee4ea5e1bb29318e691584', 'LOT-2023-002', 'SN-STAND-005678', NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('29c9b3b758728cfbdf48c78857c5a2ba', '0c6b31770def1c501f6c4f8d074ebeb0', 'LOT-2023-003', 'SN-WS-009876', datetime('2026-01-01 00:00:00'), datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Fulfillment Sources (fulfillment_sources)
INSERT INTO fulfillment_sources (source_id, source_name, source_type, location_id, is_active, created_at, updated_at) VALUES
('564dfd8a8d32b540b93d8422d64b1b8d', 'Main Warehouse', 'Warehouse', '013e9f65787c92f0059ffc3d80f65520', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('9f374a14df04f301494b641d1043386f', 'Supplier Direct', 'Direct Ship', NULL, 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('b1a333f834b6e371221ac15f2070dd7b', 'Regional Distribution', 'Distribution Center', '37ceedf5dc6a0ae349cd21f0cb73d225', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('94cb916703ddd2220afc78b138f1c2e6', 'Express Center', 'Express', '8fdbdb93cddff2879aa8c24d9ee50983', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Inventory Sites (inventory_sites)
INSERT INTO inventory_sites (site_id, site_name, location_id, site_type, is_active, created_at, updated_at) VALUES
('INV_SITE_001', 'Main Inventory', '013e9f65787c92f0059ffc3d80f65520', 'Primary', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('INV_SITE_002', 'Backup Inventory', '37ceedf5dc6a0ae349cd21f0cb73d225', 'Secondary', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('INV_SITE_003', 'Express Inventory', '8fdbdb93cddff2879aa8c24d9ee50983', 'Express', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- External Systems (external_systems)
INSERT INTO external_systems (system_id, system_name, system_type, system_url, is_active, created_at, updated_at) VALUES
('EXT_e3817b2758d95f9f45b64857c903f88d', 'Legacy ERP System', 'ERP', 'https://erp.legacy.com', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('EXT_ba22815a9227fee684ac1b02485762f0', 'Supplier Portal', 'Portal', 'https://portal.suppliers.com', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('EXT_ac9335e4fdebd08c2b9529ee85b47c82', 'Medical Records System', 'Medical', 'https://medical.records.com', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Enhanced Requisitions with additional fields
INSERT INTO requisition_details (requisition_id, requisition_type_id, reason_code_id, deliver_to_location_id, ship_to_address_id, ship_to_contact_id, sourcing_buyer_id, high_priority, supplier_representative, verified_by, additional_information, comments, internal_memo, freight_amount, other_charges, supplier_sales_order_number, external_system_id, external_sourceable_id, procedure_date, procedure_number, physician_id, patient_id, medical_record_number, par_location_id, inventory_site_id, created_at, updated_at) VALUES
('680f30e66906050a69bb311ce5a13e9e', 'REQTYPE_STANDARD', 'REASON_REPLACE', '8fdbdb93cddff2879aa8c24d9ee50983', '40745c3f1959795ea4f4e8db81d71dbb', 'c7d332863cbcc53f7b6b0c6abde975fe', 'f820089da69e7b340950a0b19dfdae71', 0, 'Jane Smith - Account Manager', 'John Doe - Procurement', 'Ergonomic chairs needed for new employees', 'Urgent need for Q2 expansion', 'Approved by facilities committee', 25.50, 15.75, 'SO-2023-001', 'EXT_e3817b2758d95f9f45b64857c903f88d', 'EXT-REQ-001', NULL, NULL, NULL, NULL, NULL, NULL, 'INV_SITE_001', datetime('2023-04-10 10:00:00'), datetime('2023-04-10 10:00:00')),
('0e72dabc1b848cfc13175d15d2126b23', 'REQTYPE_STANDARD', 'REASON_EXPAND', '1a2d70f5e0fb5abdd43d35c7559f9a2d', '4ddbf030b889f316a14011abb7f866f9', '70dc5f1c92e47ccd32ab8e5431ee4ddd', '54e9a7bd77269efeb66fbedbb60274fe', 1, 'Mike Johnson - Sales Rep', 'Sarah Wilson - IT Manager', 'High-performance workstations for development team', 'Critical for new project launch', 'Pre-approved by CTO', 150.00, 75.25, 'SO-2023-002', 'EXT_e3817b2758d95f9f45b64857c903f88d', 'EXT-REQ-002', NULL, NULL, NULL, NULL, NULL, NULL, 'INV_SITE_002', datetime('2023-05-08 14:15:00'), datetime('2023-05-08 14:15:00')),
('acc4627a395148b8cfd96dd120573467', 'REQTYPE_SERVICE', 'REASON_URGENT', '37ceedf5dc6a0ae349cd21f0cb73d225', '17bd88f2e0dacb8188f8c07a400e0e43', '6390d4d9cac07868011caae36a45e9da', 'e2728b1e35a3f520714fb45ea4de8dea', 1, 'Express Shipping Team', 'Robert Davis - Logistics', 'Urgent shipment for client delivery', 'Client deadline cannot be missed', 'Expedited processing approved', 0.00, 25.00, 'SO-2023-003', 'EXT_ba22815a9227fee684ac1b02485762f0', 'EXT-REQ-003', NULL, NULL, NULL, NULL, NULL, NULL, NULL, datetime('2023-06-29 11:30:00'), datetime('2023-06-29 11:30:00')),
('1f9443af1bd5ea139d2fc6e77755f081', 'REQTYPE_STANDARD', 'REASON_PLANNED', '8fdbdb93cddff2879aa8c24d9ee50983', '40745c3f1959795ea4f4e8db81d71dbb', 'c7d332863cbcc53f7b6b0c6abde975fe', 'f820089da69e7b340950a0b19dfdae71', 0, 'AV Solutions Rep', 'Lisa Brown - Office Manager', 'Conference room upgrade for better presentations', 'Part of office modernization plan', 'Pending final approval', 200.00, 100.50, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 'INV_SITE_001', datetime('2023-07-03 09:15:00'), datetime('2023-07-03 09:15:00')),
('c35426d9334a7f7c76401bd5a6af4dee', 'REQTYPE_SERVICE', 'REASON_PLANNED', 'cf26c17049f26f8b08d20d4edc6fc65a', '8d84a2a7588d04932a573ce8380b8663', '91a9cc76c3dde9f7f4b6c71c16db943f', '892100a3e3d72004c13969a74929b46d', 0, 'Catering Manager', 'Mary Johnson - HR', 'Team building event catering', 'Quarterly team building activity', 'HR approved event', 0.00, 50.00, 'SO-2023-005', 'EXT_ba22815a9227fee684ac1b02485762f0', 'EXT-REQ-005', NULL, NULL, NULL, NULL, NULL, NULL, NULL, datetime('2023-07-02 10:45:00'), datetime('2023-07-02 10:45:00')),
('9cbf7c0cf3d92513fbc725d3ec074845', 'REQTYPE_MEDICAL', 'REASON_MEDICAL', '8fdbdb93cddff2879aa8c24d9ee50983', '40745c3f1959795ea4f4e8db81d71dbb', '4143490fb021fca782ec007c57752ec0', 'a73daa424458ce9edd13fc3e589e111b', 1, 'Medical Equipment Rep', 'Dr. Smith - Chief Medical Officer', 'Medical equipment for employee health screening', 'Annual health screening program', 'Medical department approved', 75.00, 25.00, 'SO-2023-006', 'EXT_ac9335e4fdebd08c2b9529ee85b47c82', 'EXT-REQ-006', datetime('2023-08-20 09:00:00'), 'PROC-2023-001', 'DOC-001', 'PAT-001', 'MRN-123456', '8fdbdb93cddff2879aa8c24d9ee50983', 'INV_SITE_003', datetime('2023-08-10 14:30:00'), datetime('2023-08-10 14:30:00'));

-- Requisition Templates (requisition_templates)
INSERT INTO requisition_templates (template_id, template_name, description, creator_id, created_at, updated_at) VALUES
('c55922d0ce2e74528d817f4179bb3f9a', 'Office Supplies', 'Standard office supplies requisition template', 1, datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('e009f2df49f3ff2e11b6a0ec9c7387af', 'Developer Equipment', 'Standard developer workstation and peripherals', 2, datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('34d082c86f748573c79c107784e7fe25', 'Marketing Materials', 'Standard marketing collateral materials', 3, datetime('2023-02-10 00:00:00'), datetime('2023-02-10 00:00:00'));

-- Requisition Template Goods Lines (requisition_template_goods_lines)
INSERT INTO requisition_template_goods_lines (line_id, template_id, item_description, quantity, unit_cost, extended_amount, line_order, spend_category_id, unit_of_measure_id, item_name, memo, supplier_item_identifier, created_at, updated_at) VALUES
('e0cdd85071efcdc78240135f49807181', 'c55922d0ce2e74528d817f4179bb3f9a', 'Premium Ballpoint Pens', '50', '2.50', '125.00', 1, 'SPEND_OFFICE', 'UNIT_EACH', 'Office Pens - Blue Ink', 'High-quality ballpoint pens for office use', 'PEN-BLUE-001', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('4c78f1ec8755c157f770a469282e609e', 'c55922d0ce2e74528d817f4179bb3f9a', 'Legal Pads - Letter Size', '25', '3.75', '93.75', 2, 'SPEND_OFFICE', 'UNIT_EACH', 'Legal Writing Pads', 'Standard legal pads for note-taking', 'PAD-LEGAL-001', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('3bc5ca2bbb44fa424ded690ff4c28dec', 'e009f2df49f3ff2e11b6a0ec9c7387af', 'Wireless Mouse', '10', '45.00', '450.00', 1, 'SPEND_IT', 'UNIT_EACH', 'Ergonomic Wireless Mouse', 'Wireless optical mouse for developers', 'MOUSE-WIRELESS-001', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('376c6a4323e269b514c48b55702968a5', 'e009f2df49f3ff2e11b6a0ec9c7387af', 'Mechanical Keyboard', '10', '125.00', '1250.00', 2, 'SPEND_IT', 'UNIT_EACH', 'Mechanical Gaming Keyboard', 'High-quality mechanical keyboard for coding', 'KEYBOARD-MECH-001', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00'));

-- Requisition Template Service Lines (requisition_template_service_lines)
INSERT INTO requisition_template_service_lines (line_id, template_id, item_description, extended_amount, line_order, spend_category_id, item_name, memo, start_date, end_date, created_at, updated_at) VALUES
('f500c42fa09dd709b5faaec45ba74331', '34d082c86f748573c79c107784e7fe25', 'Graphic Design Services', '2500.00', 1, 'SPEND_FACILITIES', 'Professional Design Services', 'Logo and branding design for marketing campaign', datetime('2023-03-01 00:00:00'), datetime('2023-03-31 00:00:00'), datetime('2023-02-10 00:00:00'), datetime('2023-02-10 00:00:00')),
('ebf7416d42f29fb9e0a70dc4282ac776', '34d082c86f748573c79c107784e7fe25', 'Printing Services', '1500.00', 2, 'SPEND_FACILITIES', 'Commercial Printing', 'High-quality brochure and flyer printing', datetime('2023-03-15 00:00:00'), datetime('2023-04-15 00:00:00'), datetime('2023-02-10 00:00:00'), datetime('2023-02-10 00:00:00'));

-- Enhanced Requisition Lines with comprehensive data
INSERT INTO requisition_lines (line_id, requisition_id, item_description, quantity, unit_price, line_amount, line_order, created_at, updated_at) VALUES
('REQ433a34497094671439f6fdf2dc36a736', '680f30e66906050a69bb311ce5a13e9e', 'Office Chairs - Ergonomic Model', 10, 250.00, 2500.00, 1, datetime('2023-04-10 10:00:00'), datetime('2023-04-10 10:00:00')),
('REQ4008d518e09e6f944c6ee009e3baa914', '680f30e66906050a69bb311ce5a13e9e', 'Monitor Stands - Adjustable', 20, 50.00, 1000.00, 2, datetime('2023-04-10 10:00:00'), datetime('2023-04-10 10:00:00')),
('REQc50d073bb5cb0ddd2cf54672abd034d6', '0e72dabc1b848cfc13175d15d2126b23', 'Developer Workstations - High End', 5, 2500.00, 12500.00, 1, datetime('2023-05-08 14:15:00'), datetime('2023-05-08 14:15:00')),
('REQ4b39e90d740d63623404af6339735f03', 'acc4627a395148b8cfd96dd120573467', 'Shipping - Overnight', 3, 250.00, 750.00, 1, datetime('2023-06-29 11:30:00'), datetime('2023-06-29 11:30:00')),
('REQa6a5d5ab223cc350947e9a92f6d63cf5', '1f9443af1bd5ea139d2fc6e77755f081', 'Conference Room A/V Setup', 1, 5000.00, 5000.00, 1, datetime('2023-07-03 09:15:00'), datetime('2023-07-03 09:15:00')),
('REQ9a663ea0aa85b09a5aa6506019ec9899', 'c35426d9334a7f7c76401bd5a6af4dee', 'Team Building Event - Catering', 1, 2000.00, 2000.00, 1, datetime('2023-07-02 10:45:00'), datetime('2023-07-02 10:45:00')),
('REQ8c9418ab147e64f2c902c9c031e59c94', '9cbf7c0cf3d92513fbc725d3ec074845', 'Medical Equipment - Health Screening', 1, 8500.00, 8500.00, 1, datetime('2023-08-10 14:30:00'), datetime('2023-08-10 14:30:00'));

-- Requisition Line Details with comprehensive information
INSERT INTO requisition_line_details (line_id, item_id, supplier_id, spend_category_id, unit_of_measure_id, commodity_code_id, ship_to_address_id, ship_to_contact_id, deliver_to_location_id, supplier_contract_id, order_from_connection_id, fulfillment_source_id, inventory_site_id, supplier_item_identifier, memo, requested_delivery_date, start_date, end_date, catalog_item, web_item, write_in_goods, write_in_service, no_charge, rfq_required, service_requisition_line, item_url, web_item_image_url, lot_serial_info_id, warning_custom_validations, critical_custom_validations, created_at, updated_at) VALUES
('REQ433a34497094671439f6fdf2dc36a736', '9d3799d11ae33cec178a73fdbfab94b9', '10aac6645f5569c389ece2355b74aa22', 'SPEND_OFFICE', 'UNIT_EACH', 'COMM_OFFICE', '40745c3f1959795ea4f4e8db81d71dbb', 'c7d332863cbcc53f7b6b0c6abde975fe', '8fdbdb93cddff2879aa8c24d9ee50983', '73600664ca88f3e97f58df50e1076115', 'a5d1b231be3fbbbc61a124bd3e91ae01', '564dfd8a8d32b540b93d8422d64b1b8d', 'INV_SITE_001', 'CHAIR-ERG-001', 'High-quality ergonomic chairs for new hires', datetime('2023-04-20 00:00:00'), NULL, NULL, 1, 1, 1, 0, 0, 0, 0, 'https://catalog.supplier1.com/chairs/ergonomic-001', 'https://images.supplier1.com/chair-001.jpg', '03f80af21fcaacb056925fbf0c312073', NULL, NULL, datetime('2023-04-10 10:00:00'), datetime('2023-04-10 10:00:00')),
('REQ4008d518e09e6f944c6ee009e3baa914', '2570e8e709ee4ea5e1bb29318e691584', '10aac6645f5569c389ece2355b74aa22', 'SPEND_OFFICE', 'UNIT_EACH', 'COMM_OFFICE', '40745c3f1959795ea4f4e8db81d71dbb', 'c7d332863cbcc53f7b6b0c6abde975fe', '8fdbdb93cddff2879aa8c24d9ee50983', '73600664ca88f3e97f58df50e1076115', 'a5d1b231be3fbbbc61a124bd3e91ae01', '564dfd8a8d32b540b93d8422d64b1b8d', 'INV_SITE_001', 'STAND-MON-001', 'Adjustable monitor stands for workstations', datetime('2023-04-20 00:00:00'), NULL, NULL, 1, 1, 1, 0, 0, 0, 0, 'https://catalog.supplier1.com/stands/monitor-001', 'https://images.supplier1.com/stand-001.jpg', 'e8c69f0d7a78b576a75d1837ff82069c', NULL, NULL, datetime('2023-04-10 10:00:00'), datetime('2023-04-10 10:00:00')),
('REQc50d073bb5cb0ddd2cf54672abd034d6', '0c6b31770def1c501f6c4f8d074ebeb0', 'efdaed5738c5eb9291df6e8ab86b86ae', 'SPEND_IT', 'UNIT_EACH', 'COMM_IT', '4ddbf030b889f316a14011abb7f866f9', '70dc5f1c92e47ccd32ab8e5431ee4ddd', '1a2d70f5e0fb5abdd43d35c7559f9a2d', '2ed8444c1edcf0d85063d528743eec53', '3ec44fcf64dd22b2a0f0274e8926d503', '9f374a14df04f301494b641d1043386f', 'INV_SITE_002', 'WS-DEV-2023', 'High-performance workstations for development team', datetime('2023-05-15 00:00:00'), NULL, NULL, 1, 0, 1, 0, 0, 1, 0, NULL, NULL, '29c9b3b758728cfbdf48c78857c5a2ba', 'Requires IT security approval', NULL, datetime('2023-05-08 14:15:00'), datetime('2023-05-08 14:15:00')),
('REQ4b39e90d740d63623404af6339735f03', '292c03d8cd5f1bb6adbf5b813fb974be', '2e0399905a48e5618e393c863d5148b3', 'SPEND_FACILITIES', 'UNIT_EACH', 'COMM_SHIPPING', '17bd88f2e0dacb8188f8c07a400e0e43', '6390d4d9cac07868011caae36a45e9da', '37ceedf5dc6a0ae349cd21f0cb73d225', '1ce246f03eee382d83e173b9394bb896', '866af6039836dd8c5a4f0ae71d50ce0d', '94cb916703ddd2220afc78b138f1c2e6', NULL, 'EXPRESS-001', 'Urgent overnight shipping for client delivery', datetime('2023-06-30 00:00:00'), NULL, NULL, 0, 0, 0, 1, 0, 0, 1, NULL, NULL, NULL, NULL, 'Critical delivery deadline', datetime('2023-06-29 11:30:00'), datetime('2023-06-29 11:30:00')),
('REQa6a5d5ab223cc350947e9a92f6d63cf5', '55e3d91ff02fb2c950e002c2ccaf796e', '34086be7ecfb2efd2eca326931295ae9', 'SPEND_IT', 'UNIT_EACH', 'COMM_AV', '40745c3f1959795ea4f4e8db81d71dbb', 'c7d332863cbcc53f7b6b0c6abde975fe', '8fdbdb93cddff2879aa8c24d9ee50983', '4ef783442bf5606ff8c48591c79c3249', 'a1b0928d4acbcdd9aa938f008f20c5a9', '9f374a14df04f301494b641d1043386f', 'INV_SITE_001', 'AV-CONF-PRO', 'Complete AV setup for main conference room', datetime('2023-07-15 00:00:00'), datetime('2023-07-10 00:00:00'), datetime('2023-07-20 00:00:00'), 0, 0, 1, 1, 0, 1, 1, NULL, NULL, NULL, 'Requires facilities coordination', NULL, datetime('2023-07-03 09:15:00'), datetime('2023-07-03 09:15:00')),
('REQ9a663ea0aa85b09a5aa6506019ec9899', '2b13049f8da7df47d07e7e0d7799c07a', '8a3cea6f3265ab893da58dc7cea08bd8', 'SPEND_FACILITIES', 'UNIT_EACH', 'COMM_CATERING', '8d84a2a7588d04932a573ce8380b8663', '91a9cc76c3dde9f7f4b6c71c16db943f', 'cf26c17049f26f8b08d20d4edc6fc65a', '254c4e2fc8711a7db753e51f08e1e2d8', '1f3ca753b44d81eb600c1ccd171134e2', '9f374a14df04f301494b641d1043386f', NULL, 'CATERING-001', 'Full catering service for quarterly team event', datetime('2023-07-10 00:00:00'), datetime('2023-07-10 09:00:00'), datetime('2023-07-10 17:00:00'), 0, 1, 0, 1, 0, 0, 1, 'https://catering.supplier5.com/team-events', NULL, NULL, NULL, NULL, datetime('2023-07-02 10:45:00'), datetime('2023-07-02 10:45:00')),
('REQ8c9418ab147e64f2c902c9c031e59c94', 'bdb88e76868d081d76148afb1c6bfd3e', '08954e418e3367c15965d074772a03c0', 'SPEND_MEDICAL', 'UNIT_EACH', 'COMM_MEDICAL', '40745c3f1959795ea4f4e8db81d71dbb', '4143490fb021fca782ec007c57752ec0', '8fdbdb93cddff2879aa8c24d9ee50983', 'ed4d0cad8322f5c6b19063f938662155', 'a44bcc5131860a5b553a1abbe805ac89', '9f374a14df04f301494b641d1043386f', 'INV_SITE_003', 'MED-SCREEN-001', 'Medical screening equipment for employee health program', datetime('2023-08-25 00:00:00'), datetime('2023-08-20 09:00:00'), datetime('2023-08-20 17:00:00'), 0, 0, 1, 1, 0, 1, 1, NULL, NULL, NULL, 'Medical certification required', 'FDA approval needed', datetime('2023-08-10 14:30:00'), datetime('2023-08-10 14:30:00'));

-- Requisition Line Worktags
INSERT INTO requisition_line_worktags (line_id, worktag_id, created_at, updated_at) VALUES
('REQ433a34497094671439f6fdf2dc36a736', 'WT_DEPT_HR', datetime('2023-04-10 10:00:00'), datetime('2023-04-10 10:00:00')),
('REQ433a34497094671439f6fdf2dc36a736', 'WT_COST_OFFICE', datetime('2023-04-10 10:00:00'), datetime('2023-04-10 10:00:00')),
('REQ4008d518e09e6f944c6ee009e3baa914', 'WT_DEPT_HR', datetime('2023-04-10 10:00:00'), datetime('2023-04-10 10:00:00')),
('REQ4008d518e09e6f944c6ee009e3baa914', 'WT_COST_OFFICE', datetime('2023-04-10 10:00:00'), datetime('2023-04-10 10:00:00')),
('REQc50d073bb5cb0ddd2cf54672abd034d6', 'WT_DEPT_ENG', datetime('2023-05-08 14:15:00'), datetime('2023-05-08 14:15:00')),
('REQc50d073bb5cb0ddd2cf54672abd034d6', 'WT_bf0ac930a0ebc6e4144d8b41edf12e2e', datetime('2023-05-08 14:15:00'), datetime('2023-05-08 14:15:00')),
('REQ4b39e90d740d63623404af6339735f03', 'WT_DEPT_SALES', datetime('2023-06-29 11:30:00'), datetime('2023-06-29 11:30:00')),
('REQ4b39e90d740d63623404af6339735f03', 'WT_COST_SHIPPING', datetime('2023-06-29 11:30:00'), datetime('2023-06-29 11:30:00')),
('REQa6a5d5ab223cc350947e9a92f6d63cf5', 'WT_DEPT_FACILITIES', datetime('2023-07-03 09:15:00'), datetime('2023-07-03 09:15:00')),
('REQa6a5d5ab223cc350947e9a92f6d63cf5', 'WT_COST_OFFICE', datetime('2023-07-03 09:15:00'), datetime('2023-07-03 09:15:00')),
('REQ9a663ea0aa85b09a5aa6506019ec9899', 'WT_DEPT_HR', datetime('2023-07-02 10:45:00'), datetime('2023-07-02 10:45:00')),
('REQ9a663ea0aa85b09a5aa6506019ec9899', 'WT_COST_EVENTS', datetime('2023-07-02 10:45:00'), datetime('2023-07-02 10:45:00')),
('REQ8c9418ab147e64f2c902c9c031e59c94', 'WT_DEPT_MEDICAL', datetime('2023-08-10 14:30:00'), datetime('2023-08-10 14:30:00')),
('REQ8c9418ab147e64f2c902c9c031e59c94', 'WT_COST_MEDICAL', datetime('2023-08-10 14:30:00'), datetime('2023-08-10 14:30:00'));

-- Requisition Worktags (requisition-level)
INSERT INTO requisition_worktags (requisition_id, worktag_id, created_at, updated_at) VALUES
('680f30e66906050a69bb311ce5a13e9e', 'WT_DEPT_HR', datetime('2023-04-10 10:00:00'), datetime('2023-04-10 10:00:00')),
('680f30e66906050a69bb311ce5a13e9e', 'WT_COST_OFFICE', datetime('2023-04-10 10:00:00'), datetime('2023-04-10 10:00:00')),
('0e72dabc1b848cfc13175d15d2126b23', 'WT_DEPT_ENG', datetime('2023-05-08 14:15:00'), datetime('2023-05-08 14:15:00')),
('0e72dabc1b848cfc13175d15d2126b23', 'WT_bf0ac930a0ebc6e4144d8b41edf12e2e', datetime('2023-05-08 14:15:00'), datetime('2023-05-08 14:15:00')),
('acc4627a395148b8cfd96dd120573467', 'WT_DEPT_SALES', datetime('2023-06-29 11:30:00'), datetime('2023-06-29 11:30:00')),
('acc4627a395148b8cfd96dd120573467', 'WT_COST_SHIPPING', datetime('2023-06-29 11:30:00'), datetime('2023-06-29 11:30:00')),
('1f9443af1bd5ea139d2fc6e77755f081', 'WT_DEPT_FACILITIES', datetime('2023-07-03 09:15:00'), datetime('2023-07-03 09:15:00')),
('1f9443af1bd5ea139d2fc6e77755f081', 'WT_COST_OFFICE', datetime('2023-07-03 09:15:00'), datetime('2023-07-03 09:15:00')),
('c35426d9334a7f7c76401bd5a6af4dee', 'WT_DEPT_HR', datetime('2023-07-02 10:45:00'), datetime('2023-07-02 10:45:00')),
('c35426d9334a7f7c76401bd5a6af4dee', 'WT_COST_EVENTS', datetime('2023-07-02 10:45:00'), datetime('2023-07-02 10:45:00')),
('9cbf7c0cf3d92513fbc725d3ec074845', 'WT_DEPT_MEDICAL', datetime('2023-08-10 14:30:00'), datetime('2023-08-10 14:30:00')),
('9cbf7c0cf3d92513fbc725d3ec074845', 'WT_COST_MEDICAL', datetime('2023-08-10 14:30:00'), datetime('2023-08-10 14:30:00'));

-- Requisition Attachments (requisition_attachments)
INSERT INTO requisition_attachments (attachment_id, requisition_id, file_name, file_path, file_size, file_type, uploaded_at, created_at, updated_at) VALUES
('REQ0b8f4f3908d5613b3f2efb5772007fbf', '680f30e66906050a69bb311ce5a13e9e', 'chairs_specs.pdf', '/requisitions/2023/04/chairs_specs.pdf', 524288, 'application/pdf', datetime('2023-04-10 10:15:00'), datetime('2023-04-10 10:15:00'), datetime('2023-04-10 10:15:00')),
('REQ327f63ef587de3494e56867b3836a171', '0e72dabc1b848cfc13175d15d2126b23', 'workstation_requirements.pdf', '/requisitions/2023/05/workstation_requirements.pdf', 654321, 'application/pdf', datetime('2023-05-08 14:30:00'), datetime('2023-05-08 14:30:00'), datetime('2023-05-08 14:30:00')),
('REQ8dce537fd243340157798f76acbfcd3c', '0e72dabc1b848cfc13175d15d2126b23', 'cost_comparison.xlsx', '/requisitions/2023/05/cost_comparison.xlsx', 45678, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', datetime('2023-05-08 14:35:00'), datetime('2023-05-08 14:35:00'), datetime('2023-05-08 14:35:00')),
('REQcc3d5c14525a2bf4f4e9234d3826dd67', '1f9443af1bd5ea139d2fc6e77755f081', 'av_quote.pdf', '/requisitions/2023/07/av_quote.pdf', 789123, 'application/pdf', datetime('2023-07-03 09:30:00'), datetime('2023-07-03 09:30:00'), datetime('2023-07-03 09:30:00')),
('REQ7a55a2d5ec29bd4201d56ea372ce0be6', 'c35426d9334a7f7c76401bd5a6af4dee', 'catering_menu.pdf', '/requisitions/2023/07/catering_menu.pdf', 123456, 'application/pdf', datetime('2023-07-02 11:00:00'), datetime('2023-07-02 11:00:00'), datetime('2023-07-02 11:00:00'));

-- Employee Daily History (employee_daily_history)
INSERT INTO employee_daily_history (history_id, worker_id, position_id, organization_id, history_date, worker_status, position_title, organization_name, salary_amount, currency_code, fte, is_active, created_at, updated_at) VALUES
(1, '54e9a7bd77269efeb66fbedbb60274fe', '13c6e10ea3b15c146c757f1901ed807a', '72ca36d6192d02defdd7eb7c510b2ec7', datetime('2023-07-01 00:00:00'), 'Active', 'Senior Software Engineer, TechCorp', 'Engineering', 150000.0, 'USD', 1.0, 1, datetime('2023-07-02 01:00:00'), datetime('2023-07-02 01:00:00')),
(2, 'e2728b1e35a3f520714fb45ea4de8dea', 'cb2f80bf1be2008af759e47c893f45f5', '72ca36d6192d02defdd7eb7c510b2ec7', datetime('2023-07-01 00:00:00'), 'Active', 'Software Engineer, TechCorp', 'Engineering', 110000.0, 'USD', 1.0, 1, datetime('2023-07-02 01:00:00'), datetime('2023-07-02 01:00:00')),
(3, 'f820089da69e7b340950a0b19dfdae71', '09b210049c3ea6a419089ac6f8aeee44', '7fdf03ea0380e34565d7b179ef00995d', datetime('2023-07-01 00:00:00'), 'Active', 'Marketing Manager, TechCorp', 'Marketing', 125000.0, 'USD', 1.0, 1, datetime('2023-07-02 01:00:00'), datetime('2023-07-02 01:00:00')),
(4, '892100a3e3d72004c13969a74929b46d', '9e4b67e127e5e5153d962767d7e99378', '0acbea14be08b33a92fed63bd57752e1', datetime('2023-07-01 00:00:00'), 'Active', 'Product Manager, Acme Corp', 'Product Development', 130000.0, 'USD', 1.0, 1, datetime('2023-07-02 01:00:00'), datetime('2023-07-02 01:00:00')),
(5, 'a73daa424458ce9edd13fc3e589e111b', 'b28467398f9822c83b73574561c36fee', 'e0a5bce39e8a40306b4ffca8cb2a8396', datetime('2023-07-01 00:00:00'), 'On_Leave', 'Financial Analyst, Acme Corp', 'Finance', 85000.0, 'USD', 0.8, 1, datetime('2023-07-02 01:00:00'), datetime('2023-07-02 01:00:00'));

-- Monthly Summary (monthly_summary)
INSERT INTO monthly_summary (summary_id, worker_id, summary_year, summary_month, month_end_date, total_compensation, total_months_employed, position_changes_count, organization_changes_count, status_changes_count, created_at, updated_at) VALUES
(1, '54e9a7bd77269efeb66fbedbb60274fe', 2023, 6, datetime('2023-06-30 23:59:59'), 12500.0, 4, 0, 0, 0, datetime('2023-07-03 01:00:00'), datetime('2023-07-03 01:00:00')),
(2, 'e2728b1e35a3f520714fb45ea4de8dea', 2023, 6, datetime('2023-06-30 23:59:59'), 9166.67, 3, 0, 0, 0, datetime('2023-07-03 01:00:00'), datetime('2023-07-03 01:00:00')),
(3, 'f820089da69e7b340950a0b19dfdae71', 2023, 6, datetime('2023-06-30 23:59:59'), 10416.67, 3, 0, 0, 0, datetime('2023-07-03 01:00:00'), datetime('2023-07-03 01:00:00')),
(4, '892100a3e3d72004c13969a74929b46d', 2023, 6, datetime('2023-06-30 23:59:59'), 10833.33, 2, 0, 0, 0, datetime('2023-07-03 01:00:00'), datetime('2023-07-03 01:00:00')),
(5, 'a73daa424458ce9edd13fc3e589e111b', 2023, 6, datetime('2023-06-30 23:59:59'), 5666.67, 4, 0, 0, 1, datetime('2023-07-03 01:00:00'), datetime('2023-07-03 01:00:00'));

-- Custom Object Definitions (custom_object_definitions)
INSERT INTO custom_object_definitions (custom_object_id, object_name, object_type, parent_object_name, custom_object_description, effective_date, created_at, updated_at) VALUES
('e1bc0f8b42fbfdad013f6a4d6008006c', 'Certifications', 'Multi_Instance', 'Worker', 'Worker professional certifications and licenses', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('08d97bc009db7b97617f3efa3df6069f', 'Project Skills', 'Multi_Instance', 'Project', 'Skills required for project assignments', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('6b65754eebc28b595aa2868ee4bc3f38', 'Remote Work Status', 'Single_Instance', 'Worker', 'Worker remote work eligibility and status', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Custom Object Data (custom_object_data)
INSERT INTO custom_object_data (custom_data_id, custom_object_id, instance_id, parent_object_id, parent_object_type, custom_field_name, custom_field_value, data_type, effective_start_date, effective_end_date, created_at, updated_at) VALUES
(1, 'e1bc0f8b42fbfdad013f6a4d6008006c', '4fba275384b9a3df81e82715a4d85f3b', '54e9a7bd77269efeb66fbedbb60274fe', 'Worker', 'Certification Name', 'AWS Certified Solutions Architect', 'String', datetime('2023-01-15 00:00:00'), datetime('2025-01-14 23:59:59'), datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
(2, 'e1bc0f8b42fbfdad013f6a4d6008006c', '4fba275384b9a3df81e82715a4d85f3b', '54e9a7bd77269efeb66fbedbb60274fe', 'Worker', 'Certification Date', '2023-01-15', 'Date', datetime('2023-01-15 00:00:00'), datetime('2025-01-14 23:59:59'), datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
(3, 'e1bc0f8b42fbfdad013f6a4d6008006c', '4fba275384b9a3df81e82715a4d85f3b', '54e9a7bd77269efeb66fbedbb60274fe', 'Worker', 'Issuing Authority', 'Amazon Web Services', 'String', datetime('2023-01-15 00:00:00'), datetime('2025-01-14 23:59:59'), datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
(4, 'e1bc0f8b42fbfdad013f6a4d6008006c', '265d9f6a93612f739f4f3bd29077c32a', 'e2728b1e35a3f520714fb45ea4de8dea', 'Worker', 'Certification Name', 'Certified Scrum Master', 'String', datetime('2022-11-01 00:00:00'), datetime('2024-10-31 23:59:59'), datetime('2022-11-01 00:00:00'), datetime('2022-11-01 00:00:00')),
(5, '08d97bc009db7b97617f3efa3df6069f', '365fd2b0a1db558abd5ba50a8b65513f', 'bf0ac930a0ebc6e4144d8b41edf12e2e', 'Project', 'Skill Name', 'React.js', 'String', datetime('2023-02-15 00:00:00'), NULL, datetime('2023-02-15 09:30:00'), datetime('2023-02-15 09:30:00')),
(6, '08d97bc009db7b97617f3efa3df6069f', '94c85026fb0876973b33d3158a859661', 'bf0ac930a0ebc6e4144d8b41edf12e2e', 'Project', 'Skill Name', 'Node.js', 'String', datetime('2023-02-15 00:00:00'), NULL, datetime('2023-02-15 09:30:00'), datetime('2023-02-15 09:30:00')),
(7, '6b65754eebc28b595aa2868ee4bc3f38', 'd6ca736e735fea44d7094dcec77b54d1', '54e9a7bd77269efeb66fbedbb60274fe', 'Worker', 'Remote Eligible', '1', 'Boolean', datetime('2023-01-01 00:00:00'), NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(8, '6b65754eebc28b595aa2868ee4bc3f38', 'd6ca736e735fea44d7094dcec77b54d1', '54e9a7bd77269efeb66fbedbb60274fe', 'Worker', 'Remote Status', 'Hybrid', 'String', datetime('2023-01-01 00:00:00'), NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
(9, '6b65754eebc28b595aa2868ee4bc3f38', 'd6ca736e735fea44d7094dcec77b54d1', '54e9a7bd77269efeb66fbedbb60274fe', 'Worker', 'Office Days Required', '2', 'Number', datetime('2023-01-01 00:00:00'), NULL, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Expense Report Lines (expense_report_lines)
INSERT INTO expense_report_lines (line_id, report_id, entry_id, line_amount, line_order, created_at, updated_at) VALUES
('REP433a34497094671439f6fdf2dc36a736', 'c5c9e3cc48e529ba4e092c73ccaca891', 'f3070a341d7ad2adce3b800876d17f5a', 125.50, 1, datetime('2023-07-11 09:00:00'), datetime('2023-07-11 09:00:00')),
('REP4008d518e09e6f944c6ee009e3baa914', '78180f8e20c95246bd07a2dcf6a56a22', '5c0d438106031e2a57f5156cd9cec86f', 450.00, 1, datetime('2023-07-13 10:15:00'), datetime('2023-07-13 10:15:00')),
('REPc50d073bb5cb0ddd2cf54672abd034d6', '0d00dadb8cd90b792bc022df5b1eee00', 'd44f1f9d7585c4c63548d098be2ccebb', 75.25, 1, datetime('2023-07-06 08:45:00'), datetime('2023-07-06 08:45:00'));

-- Expense Attachments (expense_attachments)
INSERT INTO expense_attachments (attachment_id, entry_id, file_name, file_path, file_size, file_type, uploaded_at, created_at, updated_at) VALUES
('EXP0b8f4f3908d5613b3f2efb5772007fbf', 'f3070a341d7ad2adce3b800876d17f5a', 'dinner_receipt.jpg', '/expenses/2023/07/dinner_receipt.jpg', 234567, 'image/jpeg', datetime('2023-07-11 09:05:00'), datetime('2023-07-11 09:05:00'), datetime('2023-07-11 09:05:00')),
('EXP327f63ef587de3494e56867b3836a171', '5c0d438106031e2a57f5156cd9cec86f', 'flight_confirmation.pdf', '/expenses/2023/07/flight_confirmation.pdf', 156789, 'application/pdf', datetime('2023-07-13 10:20:00'), datetime('2023-07-13 10:20:00'), datetime('2023-07-13 10:20:00')),
('EXP8dce537fd243340157798f76acbfcd3c', 'd44f1f9d7585c4c63548d098be2ccebb', 'lunch_receipt.pdf', '/expenses/2023/07/lunch_receipt.pdf', 98765, 'application/pdf', datetime('2023-07-06 08:50:00'), datetime('2023-07-06 08:50:00'), datetime('2023-07-06 08:50:00'));

-- Minimum Wage Rates (minimum_wage_rates)
INSERT INTO minimum_wage_rates (rate_id, country_code, effective_date, minimum_wage, currency_code, created_at, updated_at) VALUES
('77421059040683e16af1565502468496', 'US', datetime('2023-01-01 00:00:00'), 15.00, 'USD', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ab25e902341f0ba0701232d5cbe4cdb0', 'GB', datetime('2023-01-01 00:00:00'), 10.42, 'GBP', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ffde6833d7f2f99ee0a648c441928829', 'CA', datetime('2023-01-01 00:00:00'), 16.00, 'CAD', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ac8efcab5d67dfa18ce331d493394e09', 'DE', datetime('2023-01-01 00:00:00'), 12.00, 'EUR', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Feedback Badges (feedback_badges)
INSERT INTO feedback_badges (badge_id, badge_name, badge_description, icon_id, icon_descriptor, workday_id, is_active, created_at, updated_at) VALUES
('d613894f74f07abd34dcc8080c21cc89', 'Exceptional Performer', 'Awarded for outstanding work performance', '51dab9fe0ea026ce30261c29c639d002', 'Star Icon', 'd613894f74f07abd34dcc8080c21cc89', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('65fdff1722e36394eeecd536bfdf9cf8', 'Team Player', 'Awarded for excellent collaboration and teamwork', 'c0e25718113a453046c52041c17ba8a0', 'Team Icon', '65fdff1722e36394eeecd536bfdf9cf8', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('e7687acb2ffe4ef682497d697364daf1', 'Innovation Champion', 'Awarded for innovative solutions and ideas', 'f9d355d77b1f8dca5223074fc94e221e', 'Lightbulb Icon', 'e7687acb2ffe4ef682497d697364daf1', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('ec656e790cde8465284498ddad0b1e25', 'Customer Focus', 'Awarded for exceptional customer service and focus', '421d17b637ab2c0674471f8edec5c9af', 'Customer Icon', 'ec656e790cde8465284498ddad0b1e25', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('2c490596e04c40e474af1a8d9153666d', 'Leadership Excellence', 'Awarded for outstanding leadership qualities', 'd760e79bdeae1887471687e52d61cbee', 'Crown Icon', '2c490596e04c40e474af1a8d9153666d', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Feedback Events (feedback_events)
INSERT INTO feedback_events (event_id, requester_id, responder_id, feedback_type, status, requested_at, responded_at, feedback_text, due_date, feedback_given_date, feedback_creation_date, expiration_date, display_name_of_responder, feedback_private, feedback_confidential, overall_status, business_process_comment, created_at, updated_at) VALUES
('f81d3764a1baa593a62999fa44f4df42', '54e9a7bd77269efeb66fbedbb60274fe', 'e2728b1e35a3f520714fb45ea4de8dea', 'Performance', 'Completed', datetime('2025-12-15 09:00:00'), datetime('2025-12-20 10:30:00'), 'Excellent technical skills and great collaboration on project tasks', datetime('2025-01-15 08:00:00'), datetime('2025-12-20 10:30:00'), datetime('2025-12-15 09:00:00'), datetime('2025-01-30 23:59:59'), 1, 0, 1, 'Completed', 'Feedback provided for quarterly review', datetime('2025-12-15 09:00:00'), datetime('2025-12-20 10:30:00')),
('b456592f01a46f776b19c22e739b5b6b', 'f820089da69e7b340950a0b19dfdae71', '54e9a7bd77269efeb66fbedbb60274fe', '360_Feedback', 'Requested', datetime('2025-12-18 14:00:00'), NULL, NULL, datetime('2025-01-20 08:00:00'), NULL, datetime('2025-12-18 14:00:00'), datetime('2025-02-05 23:59:59'), 1, 1, 1, 'In Progress', '360 degree feedback request for leadership assessment', datetime('2025-12-18 14:00:00'), datetime('2025-12-18 14:00:00')),
('cba95ad4a98b55c9f87aea3e5c8d7a68', 'e2728b1e35a3f520714fb45ea4de8dea', 'f820089da69e7b340950a0b19dfdae71', 'Technical_Skills', 'Completed', datetime('2025-12-10 11:00:00'), datetime('2025-12-15 16:45:00'), 'Strong problem-solving abilities and excellent code quality', datetime('2025-01-10 08:00:00'), datetime('2025-12-15 16:45:00'), datetime('2025-12-10 11:00:00'), datetime('2025-01-25 23:59:59'), 1, 0, 0, 'Completed', 'Technical skills assessment for promotion consideration', datetime('2025-12-10 11:00:00'), datetime('2025-12-15 16:45:00')),
('c708c46e7970899dcf688eb6d806495c', '892100a3e3d72004c13969a74929b46d', 'a73daa424458ce9edd13fc3e589e111b', 'Leadership', 'Requested', datetime('2025-12-22 10:00:00'), NULL, NULL, datetime('2025-01-25 08:00:00'), NULL, datetime('2025-12-22 10:00:00'), datetime('2025-02-10 23:59:59'), 1, 1, 1, 'Requested', 'Leadership feedback for annual performance review', datetime('2025-12-22 10:00:00'), datetime('2025-12-22 10:00:00')),
('2936cc4c87f476dc1c94664aa30052ef', 'a73daa424458ce9edd13fc3e589e111b', '892100a3e3d72004c13969a74929b46d', 'Communication', 'Completed', datetime('2025-12-05 13:30:00'), datetime('2025-12-12 09:15:00'), 'Excellent communication skills, clear and concise in meetings and documentation', datetime('2025-01-05 08:00:00'), datetime('2025-12-12 09:15:00'), datetime('2025-12-05 13:30:00'), datetime('2025-01-20 23:59:59'), 1, 0, 0, 'Completed', 'Communication skills feedback for team collaboration assessment', datetime('2025-12-05 13:30:00'), datetime('2025-12-12 09:15:00'));

-- Feedback Question Types (feedback_question_types)
INSERT INTO feedback_question_types (type_id, type_name, type_description, created_at, updated_at) VALUES
('QTYPE_RATING', 'Rating Scale', 'Numeric rating scale questions (1-5)', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('QTYPE_MULTIPLE_CHOICE', 'Multiple Choice', 'Multiple choice questions with predefined options', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('QTYPE_TEXT', 'Free Text', 'Open-ended text response questions', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('QTYPE_YES_NO', 'Yes/No', 'Binary yes/no questions', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Feedback Questions (feedback_questions)
INSERT INTO feedback_questions (question_id, question_text, question_type_id, feedback_type, is_active, created_at, updated_at) VALUES
('QUESTION_PERFORMANCE_RATING', 'How would you rate this person''s overall performance?', 'QTYPE_RATING', 'Performance', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('QUESTION_TECHNICAL_RATING', 'How would you rate this person''s technical skills?', 'QTYPE_RATING', 'Technical_Skills', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('QUESTION_LEADERSHIP_RATING', 'How would you rate this person''s leadership abilities?', 'QTYPE_RATING', 'Leadership', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('QUESTION_COMMUNICATION_RATING', 'How would you rate this person''s communication skills?', 'QTYPE_RATING', 'Communication', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('QUESTION_360_OVERALL', 'What is your overall assessment of this person?', 'QTYPE_MULTIPLE_CHOICE', '360_Feedback', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Feedback Question Choices (feedback_question_choices)
INSERT INTO feedback_question_choices (choice_id, question_id, choice_text, choice_value, choice_order, created_at, updated_at) VALUES
-- Performance Rating Choices
('CHOICE_PERF_1', 'QUESTION_PERFORMANCE_RATING', 'Poor', 1.0, 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CHOICE_PERF_2', 'QUESTION_PERFORMANCE_RATING', 'Fair', 2.0, 2, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CHOICE_PERF_3', 'QUESTION_PERFORMANCE_RATING', 'Good', 3.0, 3, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CHOICE_PERF_4', 'QUESTION_PERFORMANCE_RATING', 'Very Good', 4.0, 4, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CHOICE_PERF_5', 'QUESTION_PERFORMANCE_RATING', 'Excellent', 5.0, 5, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Technical Skills Rating Choices
('CHOICE_TECH_1', 'QUESTION_TECHNICAL_RATING', 'Poor', 1.0, 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CHOICE_TECH_2', 'QUESTION_TECHNICAL_RATING', 'Fair', 2.0, 2, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CHOICE_TECH_3', 'QUESTION_TECHNICAL_RATING', 'Good', 3.0, 3, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CHOICE_TECH_4', 'QUESTION_TECHNICAL_RATING', 'Very Good', 4.0, 4, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CHOICE_TECH_5', 'QUESTION_TECHNICAL_RATING', 'Excellent', 5.0, 5, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Leadership Rating Choices
('CHOICE_LEAD_1', 'QUESTION_LEADERSHIP_RATING', 'Poor', 1.0, 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CHOICE_LEAD_2', 'QUESTION_LEADERSHIP_RATING', 'Fair', 2.0, 2, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CHOICE_LEAD_3', 'QUESTION_LEADERSHIP_RATING', 'Good', 3.0, 3, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CHOICE_LEAD_4', 'QUESTION_LEADERSHIP_RATING', 'Very Good', 4.0, 4, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CHOICE_LEAD_5', 'QUESTION_LEADERSHIP_RATING', 'Excellent', 5.0, 5, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- Communication Rating Choices
('CHOICE_COMM_1', 'QUESTION_COMMUNICATION_RATING', 'Poor', 1.0, 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CHOICE_COMM_2', 'QUESTION_COMMUNICATION_RATING', 'Fair', 2.0, 2, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CHOICE_COMM_3', 'QUESTION_COMMUNICATION_RATING', 'Good', 3.0, 3, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CHOICE_COMM_4', 'QUESTION_COMMUNICATION_RATING', 'Very Good', 4.0, 4, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CHOICE_COMM_5', 'QUESTION_COMMUNICATION_RATING', 'Excellent', 5.0, 5, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
-- 360 Feedback Multiple Choice
('CHOICE_360_1', 'QUESTION_360_OVERALL', 'Needs Improvement', 1.0, 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CHOICE_360_2', 'QUESTION_360_OVERALL', 'Meets Expectations', 3.0, 2, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('CHOICE_360_3', 'QUESTION_360_OVERALL', 'Exceeds Expectations', 5.0, 3, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Feedback Skill Competencies (feedback_skill_competencies)
INSERT INTO feedback_skill_competencies (skill_id, skill_name, skill_category, skill_description, is_active, created_at, updated_at) VALUES
('SKILL_PERFORMANCE', 'Overall Performance', 'General', 'Overall job performance and effectiveness', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('SKILL_TECHNICAL', 'Technical Skills', 'Technical', 'Technical expertise and problem-solving abilities', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('SKILL_LEADERSHIP', 'Leadership', 'Leadership', 'Leadership abilities and team management skills', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('SKILL_COMMUNICATION', 'Communication', 'Interpersonal', 'Verbal and written communication effectiveness', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('SKILL_COLLABORATION', 'Collaboration', 'Interpersonal', 'Teamwork and collaborative working abilities', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('SKILL_INNOVATION', 'Innovation', 'Creative', 'Creative thinking and innovative problem solving', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('SKILL_CUSTOMER_FOCUS', 'Customer Focus', 'Service', 'Customer service orientation and satisfaction focus', 1, datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Feedback Responses (feedback_responses)
INSERT INTO feedback_responses (response_id, event_id, question_id, choice_id, numeric_answer, text_response, date_answer, is_declined, decline_reason, created_at, updated_at) VALUES
('42f3af63b8a4fecd19c647f88e453161', 'f81d3764a1baa593a62999fa44f4df42', 'QUESTION_PERFORMANCE_RATING', 'CHOICE_PERF_5', 5.0, 'Excellent technical skills and great collaboration on project tasks', NULL, 0, NULL, datetime('2025-12-20 10:30:00'), datetime('2025-12-20 10:30:00')),
('7d8c03e882d70eb64004e2c2a5e6e8f8', 'cba95ad4a98b55c9f87aea3e5c8d7a68', 'QUESTION_TECHNICAL_RATING', 'CHOICE_TECH_5', 5.0, 'Strong problem-solving abilities and excellent code quality', NULL, 0, NULL, datetime('2025-12-15 16:45:00'), datetime('2025-12-15 16:45:00')),
('547bdc6fa5985373c59c0445a89c1e2d', '2936cc4c87f476dc1c94664aa30052ef', 'QUESTION_COMMUNICATION_RATING', 'CHOICE_COMM_5', 5.0, 'Excellent communication skills, clear and concise in meetings and documentation', NULL, 0, NULL, datetime('2025-12-12 09:15:00'), datetime('2025-12-12 09:15:00'));

-- Additional data for requisition templates to populate null values

-- Template Currency Assignments (template_currencies) - New table for template currency preferences
INSERT INTO template_currencies (template_id, currency_code, is_default, created_at, updated_at) VALUES
('c55922d0ce2e74528d817f4179bb3f9a', 'USD', 1, datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('e009f2df49f3ff2e11b6a0ec9c7387af', 'USD', 1, datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('34d082c86f748573c79c107784e7fe25', 'USD', 1, datetime('2023-02-10 00:00:00'), datetime('2023-02-10 00:00:00'));

-- Template Types (template_types) - New table for template categorization
INSERT INTO template_types (type_id, type_name, type_description, created_at, updated_at) VALUES
('TMPL_TYPE_OFFICE', 'Office Supplies', 'Templates for office supply requisitions', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('TMPL_TYPE_IT', 'IT Equipment', 'Templates for IT equipment requisitions', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('TMPL_TYPE_MARKETING', 'Marketing Materials', 'Templates for marketing material requisitions', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Template Type Assignments (template_type_assignments) - New table linking templates to types
INSERT INTO template_type_assignments (template_id, type_id, created_at, updated_at) VALUES
('c55922d0ce2e74528d817f4179bb3f9a', 'TMPL_TYPE_OFFICE', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('e009f2df49f3ff2e11b6a0ec9c7387af', 'TMPL_TYPE_IT', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('34d082c86f748573c79c107784e7fe25', 'TMPL_TYPE_MARKETING', datetime('2023-02-10 00:00:00'), datetime('2023-02-10 00:00:00'));

-- Template Location Restrictions (template_locations) - New table for template location restrictions
INSERT INTO template_locations (template_id, location_id, created_at, updated_at) VALUES
('c55922d0ce2e74528d817f4179bb3f9a', '8fdbdb93cddff2879aa8c24d9ee50983', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('c55922d0ce2e74528d817f4179bb3f9a', '013e9f65787c92f0059ffc3d80f65520', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('e009f2df49f3ff2e11b6a0ec9c7387af', '1a2d70f5e0fb5abdd43d35c7559f9a2d', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('34d082c86f748573c79c107784e7fe25', '37ceedf5dc6a0ae349cd21f0cb73d225', datetime('2023-02-10 00:00:00'), datetime('2023-02-10 00:00:00'));

-- Template Worktags (template_worktags) - New table for template worktag assignments
INSERT INTO template_worktags (template_id, worktag_id, created_at, updated_at) VALUES
('c55922d0ce2e74528d817f4179bb3f9a', 'WT_DEPT_ADMIN', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('c55922d0ce2e74528d817f4179bb3f9a', 'WT_COST_OFFICE', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('e009f2df49f3ff2e11b6a0ec9c7387af', 'WT_DEPT_ENG', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('e009f2df49f3ff2e11b6a0ec9c7387af', 'WT_COST_IT', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('34d082c86f748573c79c107784e7fe25', 'WT_DEPT_MARKETING', datetime('2023-02-10 00:00:00'), datetime('2023-02-10 00:00:00')),
('34d082c86f748573c79c107784e7fe25', 'WT_COST_MARKETING', datetime('2023-02-10 00:00:00'), datetime('2023-02-10 00:00:00'));

-- Template Goods Line Additional Data (template_goods_line_details) - New table for additional goods line data
INSERT INTO template_goods_line_details (line_id, supplier_id, location_id, delivery_type, tax_code_id, tax_applicability, lead_time_days, fulfillment_source_id, inventory_site_id, order_from_connection_id, created_at, updated_at) VALUES
('e0cdd85071efcdc78240135f49807181', '10aac6645f5569c389ece2355b74aa22', '8fdbdb93cddff2879aa8c24d9ee50983', 'Standard Delivery', '94a33faaf1dba0aa7d8f5714658d6004', 'Taxable', 5, '564dfd8a8d32b540b93d8422d64b1b8d', 'INV_SITE_001', 'a5d1b231be3fbbbc61a124bd3e91ae01', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('4c78f1ec8755c157f770a469282e609e', '10aac6645f5569c389ece2355b74aa22', '8fdbdb93cddff2879aa8c24d9ee50983', 'Standard Delivery', '94a33faaf1dba0aa7d8f5714658d6004', 'Taxable', 3, '564dfd8a8d32b540b93d8422d64b1b8d', 'INV_SITE_001', 'a5d1b231be3fbbbc61a124bd3e91ae01', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('3bc5ca2bbb44fa424ded690ff4c28dec', 'efdaed5738c5eb9291df6e8ab86b86ae', '1a2d70f5e0fb5abdd43d35c7559f9a2d', 'Express Delivery', '03a9ab180167d687f70d7866dcf61b0f', 'Taxable', 7, '9f374a14df04f301494b641d1043386f', 'INV_SITE_002', '3ec44fcf64dd22b2a0f0274e8926d503', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('376c6a4323e269b514c48b55702968a5', 'efdaed5738c5eb9291df6e8ab86b86ae', '1a2d70f5e0fb5abdd43d35c7559f9a2d', 'Express Delivery', '03a9ab180167d687f70d7866dcf61b0f', 'Taxable', 10, '9f374a14df04f301494b641d1043386f', 'INV_SITE_002', '3ec44fcf64dd22b2a0f0274e8926d503', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00'));

-- Template Goods Line Worktags (template_goods_line_worktags) - New table for goods line worktag assignments
INSERT INTO template_goods_line_worktags (line_id, worktag_id, created_at, updated_at) VALUES
('e0cdd85071efcdc78240135f49807181', 'WT_DEPT_ADMIN', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('e0cdd85071efcdc78240135f49807181', 'WT_COST_OFFICE', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('4c78f1ec8755c157f770a469282e609e', 'WT_DEPT_ADMIN', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('4c78f1ec8755c157f770a469282e609e', 'WT_COST_OFFICE', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('3bc5ca2bbb44fa424ded690ff4c28dec', 'WT_DEPT_ENG', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('3bc5ca2bbb44fa424ded690ff4c28dec', 'WT_COST_IT', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('376c6a4323e269b514c48b55702968a5', 'WT_DEPT_ENG', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00')),
('376c6a4323e269b514c48b55702968a5', 'WT_COST_IT', datetime('2023-01-15 00:00:00'), datetime('2023-01-15 00:00:00'));

-- Additional Tax Codes for templates
INSERT INTO tax_codes (tax_code_id, tax_code_name, tax_rate, tax_description, created_at, updated_at) VALUES
('94a33faaf1dba0aa7d8f5714658d6004', 'Standard Sales Tax', 8.25, 'Standard sales tax for office supplies', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('03a9ab180167d687f70d7866dcf61b0f', 'IT Equipment Tax', 7.50, 'Tax rate for IT equipment purchases', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('5d8f292afd8c78bfa0b6a57f6570a69b', 'Service Tax', 6.00, 'Tax rate for service purchases', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Template Service Line Additional Data (template_service_line_details) - New table for service line data
INSERT INTO template_service_line_details (line_id, supplier_id, location_id, tax_code_id, tax_applicability, fulfillment_source_id, order_from_connection_id, created_at, updated_at) VALUES
('f500c42fa09dd709b5faaec45ba74331', '34086be7ecfb2efd2eca326931295ae9', '37ceedf5dc6a0ae349cd21f0cb73d225', '5d8f292afd8c78bfa0b6a57f6570a69b', 'Taxable', '9f374a14df04f301494b641d1043386f', 'a1b0928d4acbcdd9aa938f008f20c5a9', datetime('2023-02-10 00:00:00'), datetime('2023-02-10 00:00:00')),
('ebf7416d42f29fb9e0a70dc4282ac776', '8a3cea6f3265ab893da58dc7cea08bd8', 'cf26c17049f26f8b08d20d4edc6fc65a', '5d8f292afd8c78bfa0b6a57f6570a69b', 'Taxable', '9f374a14df04f301494b641d1043386f', '1f3ca753b44d81eb600c1ccd171134e2', datetime('2023-02-10 00:00:00'), datetime('2023-02-10 00:00:00'));

-- Template Service Line Worktags (template_service_line_worktags) - New table for service line worktag assignments
INSERT INTO template_service_line_worktags (line_id, worktag_id, created_at, updated_at) VALUES
('f500c42fa09dd709b5faaec45ba74331', 'WT_DEPT_MARKETING', datetime('2023-02-10 00:00:00'), datetime('2023-02-10 00:00:00')),
('f500c42fa09dd709b5faaec45ba74331', 'WT_COST_MARKETING', datetime('2023-02-10 00:00:00'), datetime('2023-02-10 00:00:00')),
('ebf7416d42f29fb9e0a70dc4282ac776', 'WT_DEPT_MARKETING', datetime('2023-02-10 00:00:00'), datetime('2023-02-10 00:00:00')),
('ebf7416d42f29fb9e0a70dc4282ac776', 'WT_COST_MARKETING', datetime('2023-02-10 00:00:00'), datetime('2023-02-10 00:00:00'));

-- Basic data needed for templates to work (missing from comprehensive data)
-- Note: Workers, worker_personal_info, users, and organizations are already inserted in the main section above
-- Only adding additional data that doesn't conflict with existing records

-- Note: Suppliers 10aac6645f5569c389ece2355b74aa22 through 8a3cea6f3265ab893da58dc7cea08bd8 are already inserted in the main section above

-- Spend Categories (spend_categories) - Additional spend categories (only new ones not in main section)
INSERT INTO spend_categories (category_id, category_name, category_description, created_at, updated_at) VALUES
('SPEND_MARKETING', 'Marketing & Advertising', 'Marketing materials and advertising services', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('SPEND_MEDICAL', 'Medical Equipment', 'Medical devices and healthcare equipment', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));
-- Note: SPEND_OFFICE, SPEND_IT, SPEND_FACILITIES are already in main section

-- Units of Measure (units_of_measure) - Additional units (only new ones not in main section)
INSERT INTO units_of_measure (unit_id, unit_name, unit_abbreviation, unit_type, created_at, updated_at) VALUES
('UNIT_HOUR', 'Hour', 'HR', 'Time', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('UNIT_DAY', 'Day', 'DAY', 'Time', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('UNIT_PACKAGE', 'Package', 'PKG', 'Count', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));
-- Note: UNIT_EACH and UNIT_SET are already in main section

-- Locations (locations) - Basic locations for template restrictions
INSERT INTO locations (location_id, location_name, address_line1, address_line2, city, state, postal_code, country, created_at, updated_at) VALUES
('8fdbdb93cddff2879aa8c24d9ee50983', 'TechCorp Main Office', '123 Main Street', 'Suite 100', 'San Francisco', 'CA', '94105', 'USA', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('013e9f65787c92f0059ffc3d80f65520', 'TechCorp Warehouse', '456 Tech Boulevard', 'Floor 5', 'San Francisco', 'CA', '94107', 'USA', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('1a2d70f5e0fb5abdd43d35c7559f9a2d', 'Engineering Office', '789 Innovation Drive', NULL, 'Palo Alto', 'CA', '94301', 'USA', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('37ceedf5dc6a0ae349cd21f0cb73d225', 'Marketing Office', '654 Corporate Plaza', 'Suite 200', 'Mountain View', 'CA', '94041', 'USA', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('cf26c17049f26f8b08d20d4edc6fc65a', 'Distribution Center', '321 Business Center', 'Building A', 'San Jose', 'CA', '95110', 'USA', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));

-- Worktags (worktags) - Additional worktags (only new ones not in main section)
INSERT INTO worktags (worktag_id, worktag_type, worktag_name, worktag_description, created_at, updated_at) VALUES
('WT_DEPT_ADMIN', 'Department', 'Administration', 'Administrative department worktag', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('WT_DEPT_MARKETING', 'Department', 'Marketing', 'Marketing department worktag', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00')),
('WT_COST_MARKETING', 'Cost Center', 'Marketing', 'Marketing cost center', datetime('2023-01-01 00:00:00'), datetime('2023-01-01 00:00:00'));
-- Note: WT_DEPT_ENG, WT_DEPT_HR, WT_COST_OFFICE, WT_COST_IT, WT_bf0ac930a0ebc6e4144d8b41edf12e2e are already in main section


-- ============================================
-- End of Seed Data
-- ============================================
