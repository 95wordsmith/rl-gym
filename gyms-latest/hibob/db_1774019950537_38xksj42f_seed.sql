-- Database Seed Data for: safa-hibob-03-20
-- Database ID: db_1774019950537_38xksj42f
-- MCP Server: hibob-internal-prod
-- Created: 2026-03-20 15:19:24.893442+00:00
-- Description: No description provided
-- NOTE: This is the stored seed SQL (deterministic starting state).

-- ============================================
-- SEED DATA (SQL Statements)
-- ============================================

-- Database Seed Data for: hr-scenarios_1-15_hibob
-- Database ID: db_1773922368189_dhgbdizyg
-- MCP Server: hibob-internal-prod
-- Created: 2026-03-19 12:12:59.112662+00:00
-- Description: No description provided
-- NOTE: This is seed data fallback (export-sql API was unavailable)

-- ============================================
-- SEED DATA (SQL Statements)
-- ============================================

-- NovaTech, Inc. HiBob HRIS Seed Data
-- MCP Server: hibob-internal-prod
-- Company: NovaTech, Inc.
-- Generated: 2026-03-19
-- Total employees: 41
-- Scenarios supported: S1, S2, S3, S4, S5, S6, S7, S8, S9, S10, S11, S14

PRAGMA foreign_keys=OFF;
BEGIN TRANSACTION;

-- ========================================
-- SERVICE_USERS (8 records)
-- ========================================

INSERT INTO "service_users" ("id", "token", "name", "description") VALUES
  (1, 'ZlOjm6UsPUZrTowZgyeuSMi0g2bbIavZjJfOHUMxyb', 'HiBob Admin Service', 'Full admin service account with view and edit access to all categories'),
  (2, '4M7nHRP1qzex111QJWLwcowaNsuMjX_hVTj9Ag6hA_', 'HR Operations Service', 'HR operations service account for employee lifecycle management'),
  (3, 'dQijwyK775Ptk3hB7I8kStiEXhc7wCFn_3y094eif-', 'Payroll Integration', 'Payroll service account for salary and compensation data'),
  (4, '8aqZH3wwGLqiKrGLo69p3Q7l1p5NmKoXLobq8jJQy9', 'Recruiting Integration', 'ATS integration service for hiring workflows'),
  (5, 'tieNii_s0Y9qD-fbZJpxdKDdN2DXZzlu7iAhHIgRTh', 'Analytics Service', 'Read-only analytics and reporting service account'),
  (6, 'ZuykGkytPLBW8VqRQ5hSSWPmeqnFCfDhmhsTWKi8uV', 'Onboarding Service', 'Onboarding workflow automation service'),
  (7, 'ZlOjm6UsPUZrTowZgyeuSMi0g2bbIavZjJfOHUMxyb_full', 'Full Platform Admin', 'Full admin service account with unrestricted platform access'),
  (8, 'pFAngbZqGJfAY2qhJOG7MqHkevZ7m-oIl8zX4zc9Sb', 'Time-Off Service', 'Time-off and attendance tracking service');

-- End service_users

-- ========================================
-- PERMISSION_GROUPS (4 records)
-- ========================================

INSERT INTO "permission_groups" ("id", "name", "description", "access_for_everyone", "access_condition") VALUES
  (1, 'Full Admin', 'Full administrative access to all employee data and settings', 1, NULL),
  (2, 'HR Manager', 'HR manager access with view and edit on people, work, and personal categories', 1, NULL),
  (3, 'Manager', 'People manager access with view on direct reports', 0, '{"scope": "directReports"}'),
  (4, 'Read Only', 'Read-only access to basic employee information', 1, NULL);

-- End permission_groups

-- ========================================
-- PERMISSIONS (37 records)
-- Full Admin (ids 1-5): view+edit+history on root, about, work, personal, financial
-- Full Admin (ids 13-37): view+edit+history on all operational categories
-- HR Manager (ids 6-9): view+edit on root, about, work, personal
-- Manager (ids 10-12): view-only on root, work, about
-- ========================================

INSERT INTO "permissions" ("id", "category", "can_view", "can_edit", "can_view_history") VALUES
  (1, 'root', 1, 1, 1),
  (2, 'about', 1, 1, 1),
  (3, 'work', 1, 1, 1),
  (4, 'personal', 1, 1, 1),
  (5, 'financial', 1, 1, 1),
  (6, 'root', 1, 1, 0),
  (7, 'about', 1, 1, 0),
  (8, 'work', 1, 1, 0),
  (9, 'personal', 1, 0, 0),
  (10, 'root', 1, 0, 0),
  (11, 'work', 1, 0, 0),
  (12, 'about', 1, 0, 0),
  (13, 'timeoff', 1, 1, 1),
  (14, 'timeoff_private', 1, 1, 0),
  (15, 'people_data_work', 1, 1, 1),
  (16, 'people_data_payroll', 1, 1, 1),
  (17, 'people_data_lifecycle', 1, 1, 1),
  (18, 'people_data_employment', 1, 1, 1),
  (19, 'people_data_training', 1, 1, 1),
  (20, 'people_data_equity', 1, 1, 1),
  (21, 'people_data_bank_accounts', 1, 1, 1),
  (22, 'people_data_tasks', 1, 1, 1),
  (23, 'positions', 1, 1, 0),
  (24, 'position_openings', 1, 1, 0),
  (25, 'position_budgets', 1, 1, 0),
  (26, 'goals', 1, 1, 0),
  (27, 'goal_types', 1, 1, 0),
  (28, 'goal_key_results', 1, 1, 0),
  (29, 'goal_cycles', 1, 1, 0),
  (30, 'documents', 1, 1, 0),
  (31, 'job_profiles', 1, 1, 0),
  (32, 'job_content_library', 1, 1, 0),
  (33, 'report', 1, 1, 0),
  (34, 'attendance', 1, 1, 0),
  (35, 'metadata_fields', 1, 1, 0),
  (36, 'metadata_lists', 1, 1, 0),
  (37, 'timeoff', 1, 0, 0);

-- End permissions

-- ========================================
-- GROUP_PERMISSIONS (mapping)
-- ========================================

INSERT INTO "group_permissions" ("group_id", "permission_id") VALUES
  -- Group 1 (Full Admin): all 37 permissions — full view+edit on every category
  (1, 1), (1, 2), (1, 3), (1, 4), (1, 5),
  (1, 13), (1, 14), (1, 15), (1, 16), (1, 17), (1, 18),
  (1, 19), (1, 20), (1, 21), (1, 22),
  (1, 23), (1, 24), (1, 25),
  (1, 26), (1, 27), (1, 28), (1, 29),
  (1, 30), (1, 31), (1, 32), (1, 33), (1, 34),
  (1, 35), (1, 36),
  -- Group 2 (HR Manager): original + all operational categories for scenario coverage
  (2, 6), (2, 7), (2, 8), (2, 9),
  (2, 13), (2, 14), (2, 15), (2, 16), (2, 17), (2, 18),
  (2, 19), (2, 20), (2, 21), (2, 22),
  (2, 23), (2, 24), (2, 25),
  (2, 26), (2, 27), (2, 28), (2, 29),
  (2, 30), (2, 31), (2, 32), (2, 33), (2, 34),
  (2, 35), (2, 36),
  -- Group 3 (Manager): view-only on core + read-only timeoff
  (3, 10), (3, 11), (3, 12), (3, 37),
  -- Group 4 (Read Only): basic read access
  (4, 10), (4, 12);

-- End group_permissions

-- ========================================
-- GROUP_SERVICE_USERS (mapping)
-- ========================================

INSERT INTO "group_service_users" ("group_id", "service_user_id") VALUES
  (1, 1), (1, 7),
  (2, 2), (2, 6),
  (2, 3), (2, 4),
  (4, 5),
  (2, 8);

-- End group_service_users

-- ========================================
-- SITES (3 records)
-- ========================================

INSERT INTO "sites" ("id", "name", "address", "city", "country", "timezone", "created_at", "updated_at") VALUES
  (1, 'San Francisco HQ', '100 Market Street, Suite 300', 'San Francisco', 'US', 'America/Los_Angeles', '2025-06-01T09:15:22.384521', '2025-06-01T09:15:22.384521'),
  (2, 'New York Office', '350 Fifth Avenue, Floor 21', 'New York', 'US', 'America/New_York', '2025-06-01T09:18:44.193847', '2025-06-01T09:18:44.193847'),
  (3, 'Austin Office', '200 Congress Avenue, Suite 400', 'Austin', 'US', 'America/Chicago', '2025-06-01T09:22:11.654913', '2025-06-01T09:22:11.654913');

-- End sites

-- ========================================
-- PEOPLE (41 records)
-- ========================================

INSERT INTO "people" ("id", "first_name", "surname", "email", "display_name", "lifecycle", "created_at", "updated_at") VALUES
  (1, 'Angela', 'Martinez', 'angela.martinez@novatech.io', 'Angela Martinez', '{"status": "active", "hiredDate": "2025-06-15"}', '2025-06-15T08:30:12.471823', '2026-02-10T14:22:33.891204'),
  (2, 'Brian', 'O''Sullivan', 'brian.osullivan@novatech.io', 'Brian O''Sullivan', '{"status": "active", "hiredDate": "2025-06-16"}', '2025-06-16T09:12:44.328156', '2026-01-15T11:45:09.663281'),
  (3, 'Meera', 'Kapoor', 'meera.kapoor@novatech.io', 'Meera Kapoor', '{"status": "active", "hiredDate": "2025-06-17"}', '2025-06-17T10:05:33.582914', '2026-02-01T16:30:21.447892'),
  (4, 'Jason', 'Clarke', 'jason.clarke@novatech.io', 'Jason Clarke', '{"status": "active", "hiredDate": "2025-06-18"}', '2025-06-18T08:48:22.194736', '2026-01-20T09:15:44.882103'),
  (5, 'Tina', 'Nguyen', 'tina.nguyen@novatech.io', 'Tina Nguyen', '{"status": "active", "hiredDate": "2025-06-19"}', '2025-06-19T11:22:08.659318', '2026-02-05T13:40:55.219847'),
  (6, 'Mark', 'Robinson', 'mark.robinson@novatech.io', 'Mark Robinson', '{"status": "active", "hiredDate": "2025-06-20"}', '2025-06-20T07:55:41.873425', '2026-01-28T10:20:18.564293'),
  (7, 'John', 'Davis', 'john.davis@novatech.io', 'John Davis', '{"status": "active", "hiredDate": "2025-07-01"}', '2025-07-01T09:00:15.247831', '2026-03-01T08:45:22.183947'),
  (8, 'Maria', 'Lopez', 'maria.lopez@novatech.io', 'Maria Lopez', '{"status": "active", "hiredDate": "2025-07-10"}', '2025-07-10T10:30:22.591648', '2026-03-02T09:12:44.726183'),
  (9, 'Nina', 'Patel', 'nina.patel@novatech.io', 'Nina Patel', '{"status": "active", "hiredDate": "2025-06-20"}', '2025-06-20T08:15:33.482917', '2026-02-15T14:30:11.893472'),
  (10, 'Carlos', 'Mendez', 'carlos.mendez@novatech.io', 'Carlos Mendez', '{"status": "active", "hiredDate": "2025-06-22"}', '2025-06-22T09:45:18.374926', '2026-01-22T11:55:38.642781'),
  (11, 'Rachael', 'Adams', 'rachael.adams@novatech.io', 'Rachael Adams', '{"status": "active", "hiredDate": "2025-07-01"}', '2025-07-01T08:20:44.518293', '2026-02-08T15:10:27.384916'),
  (12, 'Thomas', 'Wright', 'thomas.wright@novatech.io', 'Thomas Wright', '{"status": "active", "hiredDate": "2025-07-05"}', '2025-07-05T10:15:33.672841', '2026-01-30T09:25:16.493827'),
  (13, 'David', 'Park', 'david.park@novatech.io', 'David Park', '{"status": "active", "hiredDate": "2025-06-15"}', '2025-06-15T07:45:28.193847', '2026-02-20T16:40:33.817264'),
  (14, 'Jennifer', 'Liu', 'jennifer.liu@novatech.io', 'Jennifer Liu', '{"status": "active", "hiredDate": "2025-07-01"}', '2025-07-01T09:30:15.847293', '2026-01-25T14:55:42.693184'),
  (15, 'Alex', 'Rivera', 'alex.rivera@novatech.io', 'Alex Rivera', '{"status": "active", "hiredDate": "2025-06-20"}', '2025-06-20T08:10:44.392718', '2026-02-12T11:30:28.571943'),
  (16, 'Jordan', 'Kim', 'jordan.kim@novatech.io', 'Jordan Kim', '{"status": "active", "hiredDate": "2025-06-22"}', '2025-06-22T07:55:33.281946', '2026-01-18T13:20:15.894723'),
  (17, 'Sarah', 'Kim', 'sarah.kim@novatech.io', 'Sarah Kim', '{"status": "active", "hiredDate": "2025-06-25"}', '2025-06-25T09:15:22.647183', '2026-03-05T10:45:38.219487'),
  (18, 'Robert', 'Chen', 'robert.chen@novatech.io', 'Robert Chen', '{"status": "active", "hiredDate": "2025-06-28"}', '2025-06-28T08:40:11.894327', '2026-02-22T15:10:44.382916'),
  (19, 'Kevin', 'Brooks', 'kevin.brooks@novatech.io', 'Kevin Brooks', '{"status": "active", "hiredDate": "2025-07-01"}', '2025-07-01T10:20:33.571842', '2026-03-10T08:30:22.194738'),
  (20, 'Beth', 'Johnson', 'beth.johnson@novatech.io', 'Beth Johnson', '{"status": "active", "hiredDate": "2025-07-15"}', '2025-07-15T09:10:22.483916', '2026-03-08T14:20:11.847293'),
  (21, 'Ben', 'Harris', 'ben.harris@novatech.io', 'Ben Harris', '{"status": "active", "hiredDate": "2025-06-25"}', '2025-06-25T08:30:44.219384', '2026-02-18T11:55:33.694827'),
  (22, 'Amy', 'Chen', 'amy.chen@novatech.io', 'Amy Chen', '{"status": "active", "hiredDate": "2025-07-05"}', '2025-07-05T10:45:18.382941', '2026-01-12T09:40:22.571839'),
  (23, 'Sandra', 'Kim', 'sandra.kim@novatech.io', 'Sandra Kim', '{"status": "active", "hiredDate": "2025-07-15"}', '2025-07-15T08:20:33.194827', '2026-02-25T13:15:44.893274'),
  (24, 'Peter', 'Walsh', 'peter.walsh@novatech.io', 'Peter Walsh', '{"status": "active", "hiredDate": "2025-07-20"}', '2025-07-20T09:30:11.482936', '2026-01-28T10:50:22.374918'),
  (25, 'Tom', 'Wilson', 'tom.wilson@novatech.io', 'Tom Wilson', '{"status": "active", "hiredDate": "2025-08-01"}', '2025-08-01T08:15:44.293847', '2026-02-14T15:30:11.694283'),
  (26, 'Nina', 'Roberts', 'nina.roberts@novatech.io', 'Nina Roberts', '{"status": "active", "hiredDate": "2025-08-01"}', '2025-08-01T09:40:22.184739', '2026-01-20T11:25:33.847291'),
  (27, 'Robert', 'Kim', 'robert.kim@novatech.io', 'Robert Kim', '{"status": "active", "hiredDate": "2025-06-15"}', '2025-06-15T07:30:15.394827', '2026-03-01T16:45:44.219384'),
  (28, 'Jeff', 'Turner', 'jeff.turner@novatech.io', 'Jeff Turner', '{"status": "active", "hiredDate": "2025-07-15"}', '2025-07-15T10:25:33.481927', '2026-03-05T09:20:11.694283'),
  (29, 'Aisha', 'Khan', 'aisha.khan@novatech.io', 'Aisha Khan', '{"status": "active", "hiredDate": "2025-08-01"}', '2025-08-01T08:55:44.293817', '2026-03-06T14:15:22.847391'),
  (30, 'Emily', 'Zhang', 'emily.zhang@novatech.io', 'Emily Zhang', '{"status": "active", "hiredDate": "2025-08-15"}', '2025-08-15T09:10:22.194738', '2026-01-30T10:40:33.571842'),
  (31, 'David', 'Okafor', 'david.okafor@novatech.io', 'David Okafor', '{"status": "active", "hiredDate": "2025-08-20"}', '2025-08-20T08:30:11.482936', '2026-02-05T14:55:22.893471'),
  (32, 'Grace', 'Kim', 'grace.kim@novatech.io', 'Grace Kim', '{"status": "active", "hiredDate": "2025-08-15"}', '2025-08-15T10:20:44.374918', '2026-02-28T11:35:33.194827'),
  (33, 'Frank', 'Zhao', 'frank.zhao@novatech.io', 'Frank Zhao', '{"status": "active", "hiredDate": "2025-09-01"}', '2025-09-01T09:15:33.281946', '2026-01-15T15:20:11.694283'),
  (34, 'George', 'Thompson', 'george.thompson@novatech.io', 'George Thompson', '{"status": "active", "hiredDate": "2025-08-25"}', '2025-08-25T08:45:22.194738', '2026-02-10T13:30:44.847291'),
  (35, 'Priya', 'Sharma', 'priya.sharma@novatech.io', 'Priya Sharma', '{"status": "active", "hiredDate": "2026-02-03"}', '2026-02-03T09:00:15.384721', '2026-03-12T10:30:22.591648'),
  (36, 'Alan', 'Cooper', 'alan.cooper@novatech.io', 'Alan Cooper', '{"status": "active", "hiredDate": "2026-02-10"}', '2026-02-10T08:45:33.274918', '2026-03-11T14:20:44.693184'),
  (37, 'Helen', 'Park', 'helen.park@novatech.io', 'Helen Park', '{"status": "active", "hiredDate": "2025-09-01"}', '2025-09-01T10:30:22.184739', '2026-01-25T09:15:33.482917'),
  (38, 'Chris', 'Walker', 'chris.walker@novatech.io', 'Chris Walker', '{"status": "active", "hiredDate": "2025-09-15"}', '2025-09-15T08:20:11.394827', '2026-02-08T14:40:22.571839'),
  (39, 'Sophia', 'Lee', 'sophia.lee@novatech.io', 'Sophia Lee', '{"status": "active", "hiredDate": "2025-10-01"}', '2025-10-01T09:55:44.281946', '2026-01-18T11:25:33.694283'),
  (40, 'David', 'Chen', 'david.chen@novatech.io', 'David Chen', '{"status": "active", "hiredDate": "2025-06-20"}', '2025-06-20T07:40:33.194827', '2026-02-25T16:10:22.847391'),
  (41, 'Samantha', 'Ross', 'samantha.ross@novatech.io', 'Samantha Ross', '{"status": "active", "hiredDate": "2025-07-01"}', '2025-07-01T08:55:15.374918', '2026-03-03T10:35:44.219384');

-- End people

-- ========================================
-- COST_CENTERS (6 records)
-- ========================================

INSERT INTO "cost_centers" ("id", "name", "code", "description", "manager_id", "parent_id", "created_at", "updated_at") VALUES
  (1, 'Engineering', 'CC-ENG', 'Engineering department cost center', 27, NULL, '2025-06-01T10:00:15.384721', '2025-06-01T10:00:15.384721'),
  (2, 'Product', 'CC-PROD', 'Product department cost center', 13, NULL, '2025-06-01T10:05:22.194738', '2025-06-01T10:05:22.194738'),
  (3, 'Human Resources', 'CC-HR', 'Human Resources department cost center', 1, NULL, '2025-06-01T10:10:33.482917', '2025-06-01T10:10:33.482917'),
  (4, 'Finance', 'CC-FIN', 'Finance department cost center', 9, NULL, '2025-06-01T10:15:44.571839', '2025-06-01T10:15:44.571839'),
  (5, 'IT', 'CC-IT', 'Information Technology cost center', 21, NULL, '2025-06-01T10:20:11.694283', '2025-06-01T10:20:11.694283'),
  (6, 'Sales', 'CC-SALES', 'Sales department cost center', NULL, NULL, '2025-06-01T10:25:22.847391', '2025-06-01T10:25:22.847391');

-- End cost_centers

-- ========================================
-- ROOTS (41 records)
-- ========================================

INSERT INTO "roots" ("id", "person_id", "display_name", "avatar_url", "company_id", "data") VALUES
  (1, 1, 'Angela Martinez', NULL, 1, NULL),
  (2, 2, 'Brian O''Sullivan', NULL, 1, NULL),
  (3, 3, 'Meera Kapoor', NULL, 1, NULL),
  (4, 4, 'Jason Clarke', NULL, 1, NULL),
  (5, 5, 'Tina Nguyen', NULL, 1, NULL),
  (6, 6, 'Mark Robinson', NULL, 1, NULL),
  (7, 7, 'John Davis', NULL, 1, NULL),
  (8, 8, 'Maria Lopez', NULL, 1, NULL),
  (9, 9, 'Nina Patel', NULL, 1, NULL),
  (10, 10, 'Carlos Mendez', NULL, 1, NULL),
  (11, 11, 'Rachael Adams', NULL, 1, NULL),
  (12, 12, 'Thomas Wright', NULL, 1, NULL),
  (13, 13, 'David Park', NULL, 1, NULL),
  (14, 14, 'Jennifer Liu', NULL, 1, NULL),
  (15, 15, 'Alex Rivera', NULL, 1, NULL),
  (16, 16, 'Jordan Kim', NULL, 1, NULL),
  (17, 17, 'Sarah Kim', NULL, 1, NULL),
  (18, 18, 'Robert Chen', NULL, 1, NULL),
  (19, 19, 'Kevin Brooks', NULL, 1, NULL),
  (20, 20, 'Beth Johnson', NULL, 1, NULL),
  (21, 21, 'Ben Harris', NULL, 1, NULL),
  (22, 22, 'Amy Chen', NULL, 1, NULL),
  (23, 23, 'Sandra Kim', NULL, 1, NULL),
  (24, 24, 'Peter Walsh', NULL, 1, NULL),
  (25, 25, 'Tom Wilson', NULL, 1, NULL),
  (26, 26, 'Nina Roberts', NULL, 1, NULL),
  (27, 27, 'Robert Kim', NULL, 1, NULL),
  (28, 28, 'Jeff Turner', NULL, 1, NULL),
  (29, 29, 'Aisha Khan', NULL, 1, NULL),
  (30, 30, 'Emily Zhang', NULL, 1, NULL),
  (31, 31, 'David Okafor', NULL, 1, NULL),
  (32, 32, 'Grace Kim', NULL, 1, NULL),
  (33, 33, 'Frank Zhao', NULL, 1, NULL),
  (34, 34, 'George Thompson', NULL, 1, NULL),
  (35, 35, 'Priya Sharma', NULL, 1, NULL),
  (36, 36, 'Alan Cooper', NULL, 1, NULL),
  (37, 37, 'Helen Park', NULL, 1, NULL),
  (38, 38, 'Chris Walker', NULL, 1, NULL),
  (39, 39, 'Sophia Lee', NULL, 1, NULL),
  (40, 40, 'David Chen', NULL, 1, NULL),
  (41, 41, 'Samantha Ross', NULL, 1, NULL);

-- End roots

-- ========================================
-- ABOUTS (41 records)
-- ========================================

INSERT INTO "abouts" ("id", "person_id", "about", "avatar", "superpowers", "hobbies", "food_preferences", "social_data") VALUES
  (1, 1, 'HR operations lead with 12 years experience in HRIS management and process optimization.', NULL, '["Process Automation", "Employee Relations", "HRIS Administration"]', '["Yoga", "Cooking"]', NULL, '{"linkedin": "linkedin.com/in/angelamartinez"}'),
  (2, 2, 'HR operations specialist focused on compliance and data integrity across people systems.', NULL, '["Data Analysis", "Compliance", "Documentation"]', '["Hiking", "Photography"]', NULL, '{"linkedin": "linkedin.com/in/brianosullivan"}'),
  (3, 3, 'Technical recruiter specializing in engineering and product talent acquisition.', NULL, '["Sourcing", "Technical Assessment", "Candidate Experience"]', '["Reading", "Travel"]', NULL, '{"linkedin": "linkedin.com/in/meerakapoor"}'),
  (4, 4, 'Senior recruiter with a track record of scaling engineering teams rapidly.', NULL, '["Interview Design", "Employer Branding", "Pipeline Management"]', '["Basketball", "Podcasts"]', NULL, '{"linkedin": "linkedin.com/in/jasonclarke"}'),
  (5, 5, 'Onboarding specialist ensuring every new hire has an exceptional first-week experience.', NULL, '["Onboarding Design", "Training Facilitation", "Employee Engagement"]', '["Painting", "Gardening"]', NULL, '{"linkedin": "linkedin.com/in/tinangyuen"}'),
  (6, 6, 'Onboarding specialist managing IT provisioning and cross-functional new hire readiness.', NULL, '["IT Coordination", "Process Design", "Stakeholder Management"]', '["Gaming", "Running"]', NULL, '{"linkedin": "linkedin.com/in/markrobinson"}'),
  (7, 7, 'Full-stack software engineer with expertise in React, Python, and distributed systems.', NULL, '["Full-Stack Development", "System Design", "Code Review"]', '["Chess", "Mountain Biking"]', NULL, '{"linkedin": "linkedin.com/in/johndavis", "github": "github.com/johndavis"}'),
  (8, 8, 'Backend engineer passionate about building scalable APIs and data pipelines.', NULL, '["Backend Engineering", "API Design", "Database Optimization"]', '["Salsa Dancing", "Photography"]', NULL, '{"linkedin": "linkedin.com/in/marialopez", "github": "github.com/marialopez"}'),
  (9, 9, 'Payroll manager overseeing compensation processing for all NovaTech employees.', NULL, '["Payroll Administration", "Tax Compliance", "Benefits Management"]', '["Tennis", "Baking"]', NULL, '{"linkedin": "linkedin.com/in/ninapatel"}'),
  (10, 10, 'Payroll specialist handling multi-state payroll processing and reporting.', NULL, '["Payroll Processing", "Reporting", "Audit Support"]', '["Soccer", "Cooking"]', NULL, '{"linkedin": "linkedin.com/in/carlosmendez"}'),
  (11, 11, 'HR business partner supporting Engineering and Product teams.', NULL, '["Strategic HR", "Org Design", "Performance Management"]', '["Yoga", "Reading"]', NULL, '{"linkedin": "linkedin.com/in/rachaeladams"}'),
  (12, 12, 'HR business partner supporting IT, Finance, and Sales teams.', NULL, '["Talent Strategy", "Change Management", "Employee Relations"]', '["Golf", "Woodworking"]', NULL, '{"linkedin": "linkedin.com/in/thomaswright"}'),
  (13, 13, 'VP of Product driving NovaTech product strategy and roadmap execution.', NULL, '["Product Strategy", "Market Analysis", "Cross-Functional Leadership"]', '["Sailing", "Wine Tasting"]', NULL, '{"linkedin": "linkedin.com/in/davidpark"}'),
  (14, 14, 'Product director managing the core platform team and feature prioritization.', NULL, '["Product Management", "UX Strategy", "Agile Methodologies"]', '["Cycling", "Board Games"]', NULL, '{"linkedin": "linkedin.com/in/jenniferliu"}'),
  (15, 15, 'Engineering manager leading the Platform Infrastructure team in San Francisco.', NULL, '["Cloud Architecture", "Team Building", "Agile Coaching"]', '["Surfing", "Guitar"]', NULL, '{"linkedin": "linkedin.com/in/alexrivera"}'),
  (16, 16, 'Engineering manager leading the Data Engineering team in New York.', NULL, '["Data Engineering", "ML Infrastructure", "Technical Mentorship"]', '["Rock Climbing", "Cooking"]', NULL, '{"linkedin": "linkedin.com/in/jordankim"}'),
  (17, 17, 'Engineering manager leading the Core Services team. Manages John Davis and Maria Lopez.', NULL, '["Microservices", "Team Leadership", "Technical Strategy"]', '["Running", "Piano"]', NULL, '{"linkedin": "linkedin.com/in/sarahkim"}'),
  (18, 18, 'Engineering manager overseeing the Frontend Platform team.', NULL, '["Frontend Architecture", "Design Systems", "Performance Optimization"]', '["Photography", "Hiking"]', NULL, '{"linkedin": "linkedin.com/in/robertchen"}'),
  (19, 19, 'Software engineer on the Core Services team. Strong contributor preparing for next role.', NULL, '["Backend Development", "Kubernetes", "CI/CD"]', '["Gaming", "Cycling"]', NULL, '{"linkedin": "linkedin.com/in/kevinbrooks", "github": "github.com/kevinbrooks"}'),
  (20, 20, 'Software engineer focused on API development and integration testing.', NULL, '["API Development", "Integration Testing", "Python"]', '["Swimming", "Painting"]', NULL, '{"linkedin": "linkedin.com/in/bethjohnson", "github": "github.com/bethjohnson"}'),
  (21, 21, 'IT director managing all technology infrastructure and security at NovaTech.', NULL, '["IT Strategy", "Cybersecurity", "Vendor Management"]', '["Fishing", "Astronomy"]', NULL, '{"linkedin": "linkedin.com/in/benharris"}'),
  (22, 22, 'IT administrator handling employee provisioning, access control, and helpdesk.', NULL, '["Systems Administration", "Identity Management", "Technical Support"]', '["Knitting", "Podcasts"]', NULL, '{"linkedin": "linkedin.com/in/amychen"}'),
  (23, 23, 'L&D manager designing and delivering professional development programs.', NULL, '["Instructional Design", "Leadership Development", "LMS Management"]', '["Book Club", "Yoga"]', NULL, '{"linkedin": "linkedin.com/in/sandrakim"}'),
  (24, 24, 'L&D specialist creating technical training content for engineering teams.', NULL, '["Technical Writing", "E-Learning", "Facilitation"]', '["Brewing", "Hiking"]', NULL, '{"linkedin": "linkedin.com/in/peterwalsh"}'),
  (25, 25, 'Team lead for the Backend Services pod within Platform Infrastructure.', NULL, '["Technical Leadership", "Code Architecture", "Mentoring"]', '["Basketball", "Woodworking"]', NULL, '{"linkedin": "linkedin.com/in/tomwilson"}'),
  (26, 26, 'Team lead for the Frontend Applications pod within Data Engineering.', NULL, '["React", "TypeScript", "Team Leadership"]', '["Dance", "Travel"]', NULL, '{"linkedin": "linkedin.com/in/ninaroberts"}'),
  (27, 27, 'VP of Engineering overseeing all engineering teams and technical direction.', NULL, '["Engineering Leadership", "Scalability", "Organizational Design"]', '["Sailing", "Chess"]', NULL, '{"linkedin": "linkedin.com/in/robertkim"}'),
  (28, 28, 'Software engineer on the Platform Infrastructure team working on cloud services.', NULL, '["AWS", "Terraform", "Go"]', '["Skateboarding", "Music Production"]', NULL, '{"linkedin": "linkedin.com/in/jeffturner", "github": "github.com/jeffturner"}'),
  (29, 29, 'Software engineer on the Data Engineering team specializing in real-time pipelines.', NULL, '["Apache Kafka", "Spark", "Python"]', '["Calligraphy", "Martial Arts"]', NULL, '{"linkedin": "linkedin.com/in/aishakhan", "github": "github.com/aishakhan"}'),
  (30, 30, 'HR knowledge management specialist maintaining internal HR documentation and policies.', NULL, '["Knowledge Management", "Technical Writing", "SharePoint"]', '["Journaling", "Cooking"]', NULL, '{"linkedin": "linkedin.com/in/emilyzhang"}'),
  (31, 31, 'HR knowledge management specialist focused on training materials and SOPs.', NULL, '["Content Strategy", "Process Documentation", "LMS"]', '["Soccer", "Reading"]', NULL, '{"linkedin": "linkedin.com/in/davidokafor"}'),
  (32, 32, 'Talent acquisition manager overseeing full-cycle recruiting operations.', NULL, '["Recruiting Strategy", "DEI Hiring", "ATS Management"]', '["Hiking", "Photography"]', NULL, '{"linkedin": "linkedin.com/in/gracekim"}'),
  (33, 33, 'TA specialist supporting engineering and product hiring pipelines.', NULL, '["Technical Recruiting", "Sourcing", "Offer Management"]', '["Table Tennis", "Movies"]', NULL, '{"linkedin": "linkedin.com/in/frankzhao"}'),
  (34, 34, 'HR service delivery lead managing employee support operations.', NULL, '["Service Delivery", "Case Management", "Process Improvement"]', '["Gardening", "Cycling"]', NULL, '{"linkedin": "linkedin.com/in/georgethompson"}'),
  (35, 35, 'Newly joined software engineer on the Core Services team. Currently onboarding.', NULL, '["Java", "Spring Boot", "Docker"]', '["Badminton", "Cooking"]', NULL, '{"linkedin": "linkedin.com/in/priyasharma", "github": "github.com/priyasharma"}'),
  (36, 36, 'Newly joined software engineer on the Core Services team. Currently onboarding.', NULL, '["Python", "FastAPI", "PostgreSQL"]', '["Rock Climbing", "Board Games"]', NULL, '{"linkedin": "linkedin.com/in/alancooper", "github": "github.com/alancooper"}'),
  (37, 37, 'HR service delivery specialist handling tier-1 employee inquiries.', NULL, '["Customer Service", "Ticketing Systems", "HR Policy"]', '["Baking", "Yoga"]', NULL, '{"linkedin": "linkedin.com/in/helenpark"}'),
  (38, 38, 'HR case agent resolving complex employee relations and compliance cases.', NULL, '["Case Resolution", "Employee Relations", "Investigations"]', '["Running", "Podcasts"]', NULL, '{"linkedin": "linkedin.com/in/chriswalker"}'),
  (39, 39, 'HR case agent specializing in benefits inquiries and leave management.', NULL, '["Benefits Administration", "Leave Management", "FMLA"]', '["Pilates", "Art"]', NULL, '{"linkedin": "linkedin.com/in/sophialee"}'),
  (40, 40, 'Director of Engineering leading architecture and technical excellence programs.', NULL, '["Software Architecture", "Engineering Excellence", "Strategic Planning"]', '["Tennis", "Wine Collecting"]', NULL, '{"linkedin": "linkedin.com/in/davidchen"}'),
  (41, 41, 'Senior Engineering Manager overseeing Core Services and Frontend Platform pods.', NULL, '["Engineering Management", "Cross-Team Collaboration", "Technical Roadmapping"]', '["Marathons", "Cooking"]', NULL, '{"linkedin": "linkedin.com/in/samanthaross"}');

-- End abouts

-- ========================================
-- PERSONAL (41 records)
-- ========================================

INSERT INTO "personal" ("id", "person_id", "honorific", "short_birth_date", "nationality", "pronouns") VALUES
  (1, 1, 'Ms.', '03-22', '["American"]', 'she/her'),
  (2, 2, 'Mr.', '11-08', '["Irish-American"]', 'he/him'),
  (3, 3, 'Ms.', '07-14', '["Indian-American"]', 'she/her'),
  (4, 4, 'Mr.', '02-28', '["American"]', 'he/him'),
  (5, 5, 'Ms.', '09-05', '["Vietnamese-American"]', 'she/her'),
  (6, 6, 'Mr.', '12-19', '["American"]', 'he/him'),
  (7, 7, 'Mr.', '04-11', '["American"]', 'he/him'),
  (8, 8, 'Ms.', '08-30', '["Mexican-American"]', 'she/her'),
  (9, 9, 'Ms.', '01-17', '["Indian-American"]', 'she/her'),
  (10, 10, 'Mr.', '06-23', '["Mexican-American"]', 'he/him'),
  (11, 11, 'Ms.', '10-02', '["American"]', 'she/her'),
  (12, 12, 'Mr.', '05-15', '["American"]', 'he/him'),
  (13, 13, 'Mr.', '03-08', '["Korean-American"]', 'he/him'),
  (14, 14, 'Ms.', '11-22', '["Chinese-American"]', 'she/her'),
  (15, 15, 'Mr.', '07-04', '["American"]', 'he/him'),
  (16, 16, 'Mr.', '09-18', '["Korean-American"]', 'they/them'),
  (17, 17, 'Ms.', '01-29', '["Korean-American"]', 'she/her'),
  (18, 18, 'Mr.', '04-07', '["Chinese-American"]', 'he/him'),
  (19, 19, 'Mr.', '12-03', '["American"]', 'he/him'),
  (20, 20, 'Ms.', '02-14', '["American"]', 'she/her'),
  (21, 21, 'Mr.', '08-21', '["American"]', 'he/him'),
  (22, 22, 'Ms.', '06-10', '["Chinese-American"]', 'she/her'),
  (23, 23, 'Ms.', '10-25', '["Korean-American"]', 'she/her'),
  (24, 24, 'Mr.', '03-16', '["Irish-American"]', 'he/him'),
  (25, 25, 'Mr.', '07-30', '["American"]', 'he/him'),
  (26, 26, 'Ms.', '11-12', '["American"]', 'she/her'),
  (27, 27, 'Mr.', '05-20', '["Korean-American"]', 'he/him'),
  (28, 28, 'Mr.', '09-01', '["American"]', 'he/him'),
  (29, 29, 'Ms.', '04-18', '["Pakistani-American"]', 'she/her'),
  (30, 30, 'Ms.', '12-07', '["Chinese-American"]', 'she/her'),
  (31, 31, 'Mr.', '02-25', '["Nigerian-American"]', 'he/him'),
  (32, 32, 'Ms.', '08-14', '["Korean-American"]', 'she/her'),
  (33, 33, 'Mr.', '06-28', '["Chinese-American"]', 'he/him'),
  (34, 34, 'Mr.', '10-09', '["American"]', 'he/him'),
  (35, 35, 'Ms.', '01-05', '["Indian"]', 'she/her'),
  (36, 36, 'Mr.', '03-31', '["American"]', 'he/him'),
  (37, 37, 'Ms.', '07-22', '["Korean-American"]', 'she/her'),
  (38, 38, 'Mr.', '11-28', '["American"]', 'he/him'),
  (39, 39, 'Ms.', '05-09', '["Korean-American"]', 'she/her'),
  (40, 40, 'Mr.', '09-14', '["Chinese-American"]', 'he/him'),
  (41, 41, 'Ms.', '04-26', '["American"]', 'she/her');

-- End personal

-- ========================================
-- ACCESS_NAMES (6 records)
-- ========================================

INSERT INTO "access_names" ("id", "person_id", "group_id") VALUES
  (1, 1, 1),
  (2, 2, 2),
  (3, 9, 2),
  (4, 27, 1),
  (5, 13, 3),
  (6, 21, 3);

-- End access_names

-- ========================================
-- JOB_FAMILY_GROUPS (2 records)
-- ========================================

INSERT INTO "job_family_groups" ("id", "name", "description", "created_at", "updated_at") VALUES
  (1, 'Technical', 'Engineering and IT job families', '2025-06-01T08:00:11.294738', '2025-06-01T08:00:11.294738'),
  (2, 'Business', 'Product, HR, Finance, and Sales job families', '2025-06-01T08:05:22.384721', '2025-06-01T08:05:22.384721');

-- End job_family_groups

-- ========================================
-- JOB_FAMILIES (4 records)
-- ========================================

INSERT INTO "job_families" ("id", "name", "description", "created_at", "updated_at", "group_id") VALUES
  (1, 'Software Engineering', 'All software engineering roles from IC to management', '2025-06-01T08:10:33.482917', '2025-06-01T08:10:33.482917', 1),
  (2, 'Engineering Management', 'Engineering leadership and management roles', '2025-06-01T08:15:44.571839', '2025-06-01T08:15:44.571839', 1),
  (3, 'Product Management', 'Product strategy and management roles', '2025-06-01T08:20:11.694283', '2025-06-01T08:20:11.694283', 2),
  (4, 'Human Resources', 'HR, recruiting, and people operations roles', '2025-06-01T08:25:22.847391', '2025-06-01T08:25:22.847391', 2);

-- End job_families

-- ========================================
-- JOB_ROLES (6 records)
-- ========================================

INSERT INTO "job_roles" ("id", "name", "description", "created_at", "updated_at", "family_id") VALUES
  (1, 'Individual Contributor', 'IC-level engineering role', '2025-06-01T08:30:15.194738', '2025-06-01T08:30:15.194738', 1),
  (2, 'Manager', 'People management role', '2025-06-01T08:35:22.384721', '2025-06-01T08:35:22.384721', 2),
  (3, 'Senior Manager', 'Senior leadership role', '2025-06-01T08:40:33.482917', '2025-06-01T08:40:33.482917', 2),
  (4, 'Director', 'Director-level role', '2025-06-01T08:45:44.571839', '2025-06-01T08:45:44.571839', 2),
  (5, 'VP', 'Vice president level', '2025-06-01T08:50:11.694283', '2025-06-01T08:50:11.694283', 2),
  (6, 'Team Lead', 'Technical team lead role', '2025-06-01T08:55:22.847391', '2025-06-01T08:55:22.847391', 1);

-- End job_roles

-- ========================================
-- JOB_PROFILES (10 records)
-- ========================================

INSERT INTO "job_profiles" ("id", "title", "description", "code", "status", "created_at", "updated_at", "role_id", "family_id", "family_group_id") VALUES
  (1, 'Software Engineer', 'Mid-level software engineer building core platform services', 'SWE-IC', 'active', '2025-06-01T09:00:11.294738', '2025-06-01T09:00:11.294738', 1, 1, 1),
  (2, 'Senior Software Engineer', 'Senior IC driving technical design and mentorship', 'SR-SWE-IC', 'active', '2025-06-01T09:05:22.384721', '2025-06-01T09:05:22.384721', 1, 1, 1),
  (3, 'Engineering Manager', 'Manages a team of engineers and owns delivery', 'EM', 'active', '2025-06-01T09:10:33.482917', '2025-06-01T09:10:33.482917', 2, 2, 1),
  (4, 'Product Manager', 'Owns product roadmap and works with engineering', 'PM', 'active', '2025-06-01T09:15:44.571839', '2025-06-01T09:15:44.571839', 2, 3, 2),
  (5, 'HR Business Partner', 'Strategic HR advisor to business units', 'HRBP', 'active', '2025-06-01T09:20:11.694283', '2025-06-01T09:20:11.694283', 2, 4, 2),
  (6, 'IT Administrator', 'Manages IT infrastructure and employee provisioning', 'IT-ADMIN', 'active', '2025-06-01T09:25:22.847391', '2025-06-01T09:25:22.847391', 1, 1, 1),
  (7, 'Team Lead', 'Technical lead responsible for a pod of engineers', 'TL', 'active', '2025-06-01T09:30:15.194738', '2025-06-01T09:30:15.194738', 6, 1, 1),
  (8, 'VP Engineering', 'Vice President of Engineering overseeing all engineering', 'VP-ENG', 'active', '2025-06-01T09:35:22.384721', '2025-06-01T09:35:22.384721', 5, 2, 1),
  (9, 'Director of Engineering', 'Engineering director overseeing multiple teams', 'DIR-ENG', 'active', '2025-06-01T09:40:33.482917', '2025-06-01T09:40:33.482917', 4, 2, 1),
  (10, 'Senior Engineering Manager', 'Senior manager overseeing multiple engineering pods', 'SR-EM', 'active', '2025-06-01T09:45:44.571839', '2025-06-01T09:45:44.571839', 3, 2, 1);

-- End job_profiles

-- ========================================
-- JOBS (6 records)
-- ========================================

INSERT INTO "jobs" ("id", "name", "description", "family", "level", "createdAt", "modificationDate") VALUES
  (1, 'Software Engineer', 'Mid-level software engineering role', 'Engineering', 'IC', '2025-06-01T10:00:15.384721', '2025-06-01T10:00:15.384721'),
  (2, 'Senior Software Engineer', 'Senior IC engineering role', 'Engineering', 'Senior IC', '2025-06-01T10:05:22.194738', '2025-06-01T10:05:22.194738'),
  (3, 'Engineering Manager', 'Engineering people management role', 'Engineering', 'Manager', '2025-06-01T10:10:33.482917', '2025-06-01T10:10:33.482917'),
  (4, 'Product Manager', 'Product management role', 'Product', 'Manager', '2025-06-01T10:15:44.571839', '2025-06-01T10:15:44.571839'),
  (5, 'VP of Engineering', 'VP-level engineering leadership', 'Engineering', 'VP', '2025-06-01T10:20:11.694283', '2025-06-01T10:20:11.694283'),
  (6, 'Director of Engineering', 'Director-level engineering leadership', 'Engineering', 'Director', '2025-06-01T10:25:22.847391', '2025-06-01T10:25:22.847391');

-- End jobs

-- ========================================
-- WORKS (60 records)
-- Current entries: IDs 1-41 (one per person)
-- Historical entries: IDs 42-60
-- ========================================

INSERT INTO "works" ("id", "person_id", "job_profile_id", "is_current", "soft_delete", "title", "department", "site", "site_id", "start_date", "effective_date", "end_effective_date", "is_manager", "reports_to_id_in_company", "reports_to", "employee_id_in_company", "direct_reports", "created_at", "updated_at") VALUES
  -- Current work entries (is_current=1)
  (1, 1, 5, 1, 0, 'HR Operations Lead', 'Human Resources', 'San Francisco HQ', 1, '2025-06-15', '2025-09-01', NULL, 1, NULL, NULL, 1, 8, '2025-06-15T08:30:12.471823', '2026-02-10T14:22:33.891204'),
  (2, 2, 5, 1, 0, 'HR Operations Specialist', 'Human Resources', 'San Francisco HQ', 1, '2025-06-16', '2025-06-16', NULL, 0, 1, '{"id": "1", "firstName": "Angela", "surname": "Martinez", "email": "angela.martinez@novatech.io", "displayName": "Angela Martinez"}', 2, 0, '2025-06-16T09:12:44.328156', '2026-01-15T11:45:09.663281'),
  (3, 3, 5, 1, 0, 'HR Recruiter', 'Human Resources', 'San Francisco HQ', 1, '2025-06-17', '2025-06-17', NULL, 0, 32, '{"id": "32", "firstName": "Grace", "surname": "Kim", "email": "grace.kim@novatech.io", "displayName": "Grace Kim"}', 3, 0, '2025-06-17T10:05:33.582914', '2026-02-01T16:30:21.447892'),
  (4, 4, 5, 1, 0, 'HR Recruiter', 'Human Resources', 'New York Office', 2, '2025-06-18', '2025-06-18', NULL, 0, 32, '{"id": "32", "firstName": "Grace", "surname": "Kim", "email": "grace.kim@novatech.io", "displayName": "Grace Kim"}', 4, 0, '2025-06-18T08:48:22.194736', '2026-01-20T09:15:44.882103'),
  (5, 5, 5, 1, 0, 'HR Onboarding Specialist', 'Human Resources', 'San Francisco HQ', 1, '2025-06-19', '2025-06-19', NULL, 0, 1, '{"id": "1", "firstName": "Angela", "surname": "Martinez", "email": "angela.martinez@novatech.io", "displayName": "Angela Martinez"}', 5, 0, '2025-06-19T11:22:08.659318', '2026-02-05T13:40:55.219847'),
  (6, 6, 5, 1, 0, 'HR Onboarding Specialist', 'Human Resources', 'San Francisco HQ', 1, '2025-06-20', '2025-06-20', NULL, 0, 1, '{"id": "1", "firstName": "Angela", "surname": "Martinez", "email": "angela.martinez@novatech.io", "displayName": "Angela Martinez"}', 6, 0, '2025-06-20T07:55:41.873425', '2026-01-28T10:20:18.564293'),
  (7, 7, 1, 1, 0, 'Software Engineer', 'Engineering', 'San Francisco HQ', 1, '2025-07-01', '2025-11-15', NULL, 0, 17, '{"id": "17", "firstName": "Sarah", "surname": "Kim", "email": "sarah.kim@novatech.io", "displayName": "Sarah Kim"}', 7, 0, '2025-07-01T09:00:15.247831', '2026-03-01T08:45:22.183947'),
  (8, 8, 1, 1, 0, 'Software Engineer', 'Engineering', 'San Francisco HQ', 1, '2025-07-10', '2025-11-15', NULL, 0, 17, '{"id": "17", "firstName": "Sarah", "surname": "Kim", "email": "sarah.kim@novatech.io", "displayName": "Sarah Kim"}', 8, 0, '2025-07-10T10:30:22.591648', '2026-03-02T09:12:44.726183'),
  (9, 9, 5, 1, 0, 'Payroll Manager', 'Finance', 'New York Office', 2, '2025-06-20', '2025-10-01', NULL, 1, NULL, NULL, 9, 1, '2025-06-20T08:15:33.482917', '2026-02-15T14:30:11.893472'),
  (10, 10, 5, 1, 0, 'Payroll Specialist', 'Finance', 'New York Office', 2, '2025-06-22', '2025-06-22', NULL, 0, 9, '{"id": "9", "firstName": "Nina", "surname": "Patel", "email": "nina.patel@novatech.io", "displayName": "Nina Patel"}', 10, 0, '2025-06-22T09:45:18.374926', '2026-01-22T11:55:38.642781'),
  (11, 11, 5, 1, 0, 'HR Business Partner', 'Human Resources', 'San Francisco HQ', 1, '2025-07-01', '2025-11-01', NULL, 0, 1, '{"id": "1", "firstName": "Angela", "surname": "Martinez", "email": "angela.martinez@novatech.io", "displayName": "Angela Martinez"}', 11, 0, '2025-07-01T08:20:44.518293', '2026-02-08T15:10:27.384916'),
  (12, 12, 5, 1, 0, 'HR Business Partner', 'Human Resources', 'New York Office', 2, '2025-07-05', '2025-07-05', NULL, 0, 1, '{"id": "1", "firstName": "Angela", "surname": "Martinez", "email": "angela.martinez@novatech.io", "displayName": "Angela Martinez"}', 12, 0, '2025-07-05T10:15:33.672841', '2026-01-30T09:25:16.493827'),
  (13, 13, 4, 1, 0, 'VP Product', 'Product', 'San Francisco HQ', 1, '2025-06-15', '2025-10-01', NULL, 1, NULL, NULL, 13, 1, '2025-06-15T07:45:28.193847', '2026-02-20T16:40:33.817264'),
  (14, 14, 4, 1, 0, 'Product Director', 'Product', 'San Francisco HQ', 1, '2025-07-01', '2025-10-01', NULL, 1, 13, '{"id": "13", "firstName": "David", "surname": "Park", "email": "david.park@novatech.io", "displayName": "David Park"}', 14, 0, '2025-07-01T09:30:15.847293', '2026-01-25T14:55:42.693184'),
  (15, 15, 3, 1, 0, 'Engineering Manager', 'Engineering', 'San Francisco HQ', 1, '2025-06-20', '2025-10-01', NULL, 1, 40, '{"id": "40", "firstName": "David", "surname": "Chen", "email": "david.chen@novatech.io", "displayName": "David Chen"}', 15, 2, '2025-06-20T08:10:44.392718', '2026-02-12T11:30:28.571943'),
  (16, 16, 3, 1, 0, 'Engineering Manager', 'Engineering', 'New York Office', 2, '2025-06-22', '2025-09-01', NULL, 1, 40, '{"id": "40", "firstName": "David", "surname": "Chen", "email": "david.chen@novatech.io", "displayName": "David Chen"}', 16, 2, '2025-06-22T07:55:33.281946', '2026-01-18T13:20:15.894723'),
  (17, 17, 3, 1, 0, 'Engineering Manager', 'Engineering', 'San Francisco HQ', 1, '2025-06-25', '2025-09-01', NULL, 1, 41, '{"id": "41", "firstName": "Samantha", "surname": "Ross", "email": "samantha.ross@novatech.io", "displayName": "Samantha Ross"}', 17, 4, '2025-06-25T09:15:22.647183', '2026-03-05T10:45:38.219487'),
  (18, 18, 3, 1, 0, 'Engineering Manager', 'Engineering', 'Austin Office', 3, '2025-06-28', '2025-06-28', NULL, 1, 41, '{"id": "41", "firstName": "Samantha", "surname": "Ross", "email": "samantha.ross@novatech.io", "displayName": "Samantha Ross"}', 18, 2, '2025-06-28T08:40:11.894327', '2026-02-22T15:10:44.382916'),
  (19, 19, 1, 1, 0, 'Software Engineer', 'Engineering', 'Austin Office', 3, '2025-07-01', '2025-10-01', NULL, 0, 18, '{"id": "18", "firstName": "Robert", "surname": "Chen", "email": "robert.chen@novatech.io", "displayName": "Robert Chen"}', 19, 0, '2025-07-01T10:20:33.571842', '2026-03-10T08:30:22.194738'),
  (20, 20, 1, 1, 0, 'Software Engineer', 'Engineering', 'Austin Office', 3, '2025-07-15', '2025-12-01', NULL, 0, 18, '{"id": "18", "firstName": "Robert", "surname": "Chen", "email": "robert.chen@novatech.io", "displayName": "Robert Chen"}', 20, 0, '2025-07-15T09:10:22.483916', '2026-03-08T14:20:11.847293'),
  (21, 21, 6, 1, 0, 'IT Director', 'IT', 'San Francisco HQ', 1, '2025-06-25', '2025-09-01', NULL, 1, NULL, NULL, 21, 1, '2025-06-25T08:30:44.219384', '2026-02-18T11:55:33.694827'),
  (22, 22, 6, 1, 0, 'IT Administrator', 'IT', 'San Francisco HQ', 1, '2025-07-05', '2025-07-05', NULL, 0, 21, '{"id": "21", "firstName": "Ben", "surname": "Harris", "email": "ben.harris@novatech.io", "displayName": "Ben Harris"}', 22, 0, '2025-07-05T10:45:18.382941', '2026-01-12T09:40:22.571839'),
  (23, 23, 5, 1, 0, 'L&D Manager', 'Human Resources', 'San Francisco HQ', 1, '2025-07-15', '2025-07-15', NULL, 1, 1, '{"id": "1", "firstName": "Angela", "surname": "Martinez", "email": "angela.martinez@novatech.io", "displayName": "Angela Martinez"}', 23, 1, '2025-07-15T08:20:33.194827', '2026-02-25T13:15:44.893274'),
  (24, 24, 5, 1, 0, 'L&D Specialist', 'Human Resources', 'San Francisco HQ', 1, '2025-07-20', '2025-07-20', NULL, 0, 23, '{"id": "23", "firstName": "Sandra", "surname": "Kim", "email": "sandra.kim@novatech.io", "displayName": "Sandra Kim"}', 24, 0, '2025-07-20T09:30:11.482936', '2026-01-28T10:50:22.374918'),
  (25, 25, 7, 1, 0, 'Team Lead', 'Engineering', 'San Francisco HQ', 1, '2025-08-01', '2025-12-01', NULL, 1, 15, '{"id": "15", "firstName": "Alex", "surname": "Rivera", "email": "alex.rivera@novatech.io", "displayName": "Alex Rivera"}', 25, 1, '2025-08-01T08:15:44.293847', '2026-02-14T15:30:11.694283'),
  (26, 26, 7, 1, 0, 'Team Lead', 'Engineering', 'New York Office', 2, '2025-08-01', '2025-12-01', NULL, 1, 16, '{"id": "16", "firstName": "Jordan", "surname": "Kim", "email": "jordan.kim@novatech.io", "displayName": "Jordan Kim"}', 26, 1, '2025-08-01T09:40:22.184739', '2026-01-20T11:25:33.847291'),
  (27, 27, 8, 1, 0, 'VP Engineering', 'Engineering', 'San Francisco HQ', 1, '2025-06-15', '2025-10-01', NULL, 1, NULL, NULL, 27, 1, '2025-06-15T07:30:15.394827', '2026-03-01T16:45:44.219384'),
  (28, 28, 1, 1, 0, 'Software Engineer', 'Engineering', 'San Francisco HQ', 1, '2025-07-15', '2025-07-15', NULL, 0, 15, '{"id": "15", "firstName": "Alex", "surname": "Rivera", "email": "alex.rivera@novatech.io", "displayName": "Alex Rivera"}', 28, 0, '2025-07-15T10:25:33.481927', '2026-03-05T09:20:11.694283'),
  (29, 29, 1, 1, 0, 'Software Engineer', 'Engineering', 'New York Office', 2, '2025-08-01', '2025-08-01', NULL, 0, 16, '{"id": "16", "firstName": "Jordan", "surname": "Kim", "email": "jordan.kim@novatech.io", "displayName": "Jordan Kim"}', 29, 0, '2025-08-01T08:55:44.293817', '2026-03-06T14:15:22.847391'),
  (30, 30, 5, 1, 0, 'HR Knowledge Management Specialist', 'Human Resources', 'San Francisco HQ', 1, '2025-08-15', '2025-08-15', NULL, 0, 34, '{"id": "34", "firstName": "George", "surname": "Thompson", "email": "george.thompson@novatech.io", "displayName": "George Thompson"}', 30, 0, '2025-08-15T09:10:22.194738', '2026-01-30T10:40:33.571842'),
  (31, 31, 5, 1, 0, 'HR Knowledge Management Specialist', 'Human Resources', 'New York Office', 2, '2025-08-20', '2025-08-20', NULL, 0, 34, '{"id": "34", "firstName": "George", "surname": "Thompson", "email": "george.thompson@novatech.io", "displayName": "George Thompson"}', 31, 0, '2025-08-20T08:30:11.482936', '2026-02-05T14:55:22.893471'),
  (32, 32, 5, 1, 0, 'TA Manager', 'Human Resources', 'San Francisco HQ', 1, '2025-08-15', '2025-12-01', NULL, 1, 1, '{"id": "1", "firstName": "Angela", "surname": "Martinez", "email": "angela.martinez@novatech.io", "displayName": "Angela Martinez"}', 32, 2, '2025-08-15T10:20:44.374918', '2026-02-28T11:35:33.194827'),
  (33, 33, 5, 1, 0, 'TA Specialist', 'Human Resources', 'San Francisco HQ', 1, '2025-09-01', '2025-09-01', NULL, 0, 32, '{"id": "32", "firstName": "Grace", "surname": "Kim", "email": "grace.kim@novatech.io", "displayName": "Grace Kim"}', 33, 0, '2025-09-01T09:15:33.281946', '2026-01-15T15:20:11.694283'),
  (34, 34, 5, 1, 0, 'HR Service Delivery Lead', 'Human Resources', 'San Francisco HQ', 1, '2025-08-25', '2025-08-25', NULL, 1, 1, '{"id": "1", "firstName": "Angela", "surname": "Martinez", "email": "angela.martinez@novatech.io", "displayName": "Angela Martinez"}', 34, 3, '2025-08-25T08:45:22.194738', '2026-02-10T13:30:44.847291'),
  (35, 35, 1, 1, 0, 'Software Engineer', 'Engineering', 'San Francisco HQ', 1, '2026-02-03', '2026-02-03', NULL, 0, 17, '{"id": "17", "firstName": "Sarah", "surname": "Kim", "email": "sarah.kim@novatech.io", "displayName": "Sarah Kim"}', 35, 0, '2026-02-03T09:00:15.384721', '2026-03-12T10:30:22.591648'),
  (36, 36, 1, 1, 0, 'Software Engineer', 'Engineering', 'San Francisco HQ', 1, '2026-02-10', '2026-02-10', NULL, 0, 17, '{"id": "17", "firstName": "Sarah", "surname": "Kim", "email": "sarah.kim@novatech.io", "displayName": "Sarah Kim"}', 36, 0, '2026-02-10T08:45:33.274918', '2026-03-11T14:20:44.693184'),
  (37, 37, 5, 1, 0, 'HR Service Delivery Specialist', 'Human Resources', 'New York Office', 2, '2025-09-01', '2025-09-01', NULL, 0, 34, '{"id": "34", "firstName": "George", "surname": "Thompson", "email": "george.thompson@novatech.io", "displayName": "George Thompson"}', 37, 0, '2025-09-01T10:30:22.184739', '2026-01-25T09:15:33.482917'),
  (38, 38, 5, 1, 0, 'HR Case Agent', 'Human Resources', 'San Francisco HQ', 1, '2025-09-15', '2025-09-15', NULL, 0, 34, '{"id": "34", "firstName": "George", "surname": "Thompson", "email": "george.thompson@novatech.io", "displayName": "George Thompson"}', 38, 0, '2025-09-15T08:20:11.394827', '2026-02-08T14:40:22.571839'),
  (39, 39, 5, 1, 0, 'HR Case Agent', 'Human Resources', 'New York Office', 2, '2025-10-01', '2025-10-01', NULL, 0, 34, '{"id": "34", "firstName": "George", "surname": "Thompson", "email": "george.thompson@novatech.io", "displayName": "George Thompson"}', 39, 0, '2025-10-01T09:55:44.281946', '2026-01-18T11:25:33.694283'),
  (40, 40, 9, 1, 0, 'Director of Engineering', 'Engineering', 'San Francisco HQ', 1, '2025-06-20', '2025-11-01', NULL, 1, 27, '{"id": "27", "firstName": "Robert", "surname": "Kim", "email": "robert.kim@novatech.io", "displayName": "Robert Kim"}', 40, 4, '2025-06-20T07:40:33.194827', '2026-02-25T16:10:22.847391'),
  (41, 41, 10, 1, 0, 'Senior Engineering Manager', 'Engineering', 'San Francisco HQ', 1, '2025-07-01', '2025-12-01', NULL, 1, 40, '{"id": "40", "firstName": "David", "surname": "Chen", "email": "david.chen@novatech.io", "displayName": "David Chen"}', 41, 2, '2025-07-01T08:55:15.374918', '2026-03-03T10:35:44.219384'),
  -- Historical work entries (is_current=0)
  (42, 7, 1, 0, 0, 'Junior Software Engineer', 'Engineering', 'San Francisco HQ', 1, '2025-07-01', '2025-07-01', '2025-11-14', 0, 17, '{"id": "17", "firstName": "Sarah", "surname": "Kim", "email": "sarah.kim@novatech.io", "displayName": "Sarah Kim"}', 7, 0, '2025-07-01T09:00:15.247831', '2025-11-15T10:30:22.591648'),
  (43, 8, 1, 0, 0, 'Junior Software Engineer', 'Engineering', 'San Francisco HQ', 1, '2025-07-10', '2025-07-10', '2025-11-14', 0, 17, '{"id": "17", "firstName": "Sarah", "surname": "Kim", "email": "sarah.kim@novatech.io", "displayName": "Sarah Kim"}', 8, 0, '2025-07-10T10:30:22.591648', '2025-11-15T09:00:15.247831'),
  (44, 19, 1, 0, 0, 'Junior Software Engineer', 'Engineering', 'Austin Office', 3, '2025-07-01', '2025-07-01', '2025-09-30', 0, 18, NULL, 19, 0, '2025-07-01T10:20:33.571842', '2025-10-01T08:30:22.194738'),
  (45, 20, 1, 0, 0, 'Junior Software Engineer', 'Engineering', 'Austin Office', 3, '2025-07-15', '2025-07-15', '2025-11-30', 0, 18, NULL, 20, 0, '2025-07-15T09:10:22.483916', '2025-12-01T14:20:11.847293'),
  (46, 15, 2, 0, 0, 'Senior Software Engineer', 'Engineering', 'San Francisco HQ', 1, '2025-06-20', '2025-06-20', '2025-09-30', 0, 40, NULL, 15, 0, '2025-06-20T08:10:44.392718', '2025-10-01T11:30:28.571943'),
  (47, 25, 1, 0, 0, 'Software Engineer', 'Engineering', 'San Francisco HQ', 1, '2025-08-01', '2025-08-01', '2025-11-30', 0, 15, NULL, 25, 0, '2025-08-01T08:15:44.293847', '2025-12-01T15:30:11.694283'),
  (48, 26, 1, 0, 0, 'Software Engineer', 'Engineering', 'New York Office', 2, '2025-08-01', '2025-08-01', '2025-11-30', 0, 16, NULL, 26, 0, '2025-08-01T09:40:22.184739', '2025-12-01T11:25:33.847291'),
  (49, 40, 10, 0, 0, 'Senior Engineering Manager', 'Engineering', 'San Francisco HQ', 1, '2025-06-20', '2025-06-20', '2025-10-31', 0, 27, NULL, 40, 2, '2025-06-20T07:40:33.194827', '2025-11-01T16:10:22.847391'),
  (50, 41, 3, 0, 0, 'Engineering Manager', 'Engineering', 'San Francisco HQ', 1, '2025-07-01', '2025-07-01', '2025-11-30', 0, 40, NULL, 41, 0, '2025-07-01T08:55:15.374918', '2025-12-01T10:35:44.219384'),
  (51, 1, 5, 0, 0, 'HR Specialist', 'Human Resources', 'San Francisco HQ', 1, '2025-06-15', '2025-06-15', '2025-08-31', 0, NULL, NULL, 1, 0, '2025-06-15T08:30:12.471823', '2025-09-01T14:22:33.891204'),
  (52, 27, 9, 0, 0, 'Director of Engineering', 'Engineering', 'San Francisco HQ', 1, '2025-06-15', '2025-06-15', '2025-09-30', 0, NULL, NULL, 27, 2, '2025-06-15T07:30:15.394827', '2025-10-01T16:45:44.219384'),
  (53, 17, 2, 0, 0, 'Senior Software Engineer', 'Engineering', 'San Francisco HQ', 1, '2025-06-25', '2025-06-25', '2025-08-31', 0, 40, NULL, 17, 0, '2025-06-25T09:15:22.647183', '2025-09-01T10:45:38.219487'),
  (54, 14, 4, 0, 0, 'Senior Product Manager', 'Product', 'San Francisco HQ', 1, '2025-07-01', '2025-07-01', '2025-09-30', 0, 13, NULL, 14, 0, '2025-07-01T09:30:15.847293', '2025-10-01T14:55:42.693184'),
  (55, 21, 6, 0, 0, 'Senior IT Engineer', 'IT', 'San Francisco HQ', 1, '2025-06-25', '2025-06-25', '2025-08-31', 0, NULL, NULL, 21, 0, '2025-06-25T08:30:44.219384', '2025-09-01T11:55:33.694827'),
  (56, 32, 5, 0, 0, 'HR Recruiter', 'Human Resources', 'San Francisco HQ', 1, '2025-08-15', '2025-08-15', '2025-11-30', 0, 1, NULL, 32, 0, '2025-08-15T10:20:44.374918', '2025-12-01T11:35:33.194827'),
  (57, 13, 4, 0, 0, 'Product Director', 'Product', 'San Francisco HQ', 1, '2025-06-15', '2025-06-15', '2025-09-30', 0, NULL, NULL, 13, 0, '2025-06-15T07:45:28.193847', '2025-10-01T16:40:33.817264'),
  (58, 9, 5, 0, 0, 'Payroll Specialist', 'Finance', 'New York Office', 2, '2025-06-20', '2025-06-20', '2025-09-30', 0, NULL, NULL, 9, 0, '2025-06-20T08:15:33.482917', '2025-10-01T14:30:11.893472'),
  (59, 11, 5, 0, 0, 'HR Coordinator', 'Human Resources', 'San Francisco HQ', 1, '2025-07-01', '2025-07-01', '2025-10-31', 0, 1, NULL, 11, 0, '2025-07-01T08:20:44.518293', '2025-11-01T15:10:27.384916'),
  (60, 16, 2, 0, 0, 'Senior Software Engineer', 'Engineering', 'New York Office', 2, '2025-06-22', '2025-06-22', '2025-08-31', 0, 40, NULL, 16, 0, '2025-06-22T07:55:33.281946', '2025-09-01T13:20:15.894723');

-- End works

-- ========================================
-- POSITION_BUDGETS (5 records)
-- ========================================

INSERT INTO "position_budgets" ("id", "cost_center_id", "expectedBaseSalaryCurrencyValue", "totalPositionCostCurrencyValue", "salaryPayPeriod", "currency", "created_at", "updated_at") VALUES
  (1, 1, 140000.00, 182000.00, 'Annual', 'USD', '2025-06-15T10:00:11.294738', '2025-06-15T10:00:11.294738'),
  (2, 1, 165000.00, 214500.00, 'Annual', 'USD', '2025-06-15T10:05:22.384721', '2025-06-15T10:05:22.384721'),
  (3, 1, 185000.00, 240500.00, 'Annual', 'USD', '2025-06-15T10:10:33.482917', '2025-06-15T10:10:33.482917'),
  (4, 2, 160000.00, 208000.00, 'Annual', 'USD', '2025-06-15T10:15:44.571839', '2025-06-15T10:15:44.571839'),
  (5, 1, 135000.00, 175500.00, 'Annual', 'USD', '2025-06-15T10:20:11.694283', '2025-06-15T10:20:11.694283');

-- End position_budgets

-- ========================================
-- POSITIONS (10 records)
-- ========================================

INSERT INTO "positions" ("id", "name", "description", "job", "jobProfile", "department", "site", "employmentType", "status", "effectiveDate", "expectedStartDate", "positionType", "reason", "recruitmentStatus", "filledBy", "hasOpenRequests", "fte", "isActive", "createdAt", "modificationDate", "budget") VALUES
  (1, 'Software Engineer - Core Services', 'Mid-level SWE on Core Services team', 1, 1, 7, 1, 'Permanent', 'filled', '2025-07-01', '2025-07-01', 'growth', 'Team expansion', 'closed', 35, 0, 1.0, 1, '2025-06-20T09:00:11.294738', '2026-02-03T10:30:22.591648', 1),
  (2, 'Software Engineer - Core Services', 'Mid-level SWE on Core Services team', 1, 1, 8, 1, 'Permanent', 'filled', '2025-07-10', '2025-07-10', 'growth', 'Team expansion', 'closed', 36, 0, 1.0, 1, '2025-06-20T09:05:22.384721', '2026-02-10T08:45:33.274918', 1),
  (3, 'Senior Software Engineer - Platform', 'Senior SWE for Platform Infrastructure', 2, 2, 15, 1, 'Permanent', 'vacant', '2026-01-15', '2026-04-01', 'growth', 'Scaling platform team', 'open', NULL, 1, 1.0, 1, '2026-01-15T10:10:33.482917', '2026-01-15T10:10:33.482917', 2),
  (4, 'Engineering Manager - Data', 'EM for the Data Engineering team', 3, 3, 16, 2, 'Permanent', 'vacant', '2026-02-01', '2026-05-01', 'growth', 'New team formation', 'open', NULL, 1, 1.0, 1, '2026-02-01T10:15:44.571839', '2026-02-01T10:15:44.571839', 3),
  (5, 'Product Manager - Growth', 'PM for growth initiatives', 4, 4, 13, 1, 'Permanent', 'filled', '2025-07-01', '2025-07-01', 'growth', 'New product line', 'closed', 14, 0, 1.0, 1, '2025-06-20T10:20:11.694283', '2025-07-01T09:30:15.847293', 4),
  (6, 'HR Business Partner', 'HRBP supporting Engineering', NULL, 5, 1, 1, 'Permanent', 'filled', '2025-07-01', '2025-07-01', 'replacement', 'Backfill', 'closed', 11, 0, 1.0, 1, '2025-06-25T09:00:11.294738', '2025-07-01T08:20:44.518293', NULL),
  (7, 'IT Administrator', 'IT admin for SF office', NULL, 6, 21, 1, 'Permanent', 'filled', '2025-07-05', '2025-07-05', 'growth', 'IT expansion', 'closed', 22, 0, 1.0, 1, '2025-06-30T09:05:22.384721', '2025-07-05T10:45:18.382941', NULL),
  (8, 'Software Engineer - Frontend', 'SWE for Frontend Platform team', 1, 1, 18, 3, 'Permanent', 'vacant', '2026-02-15', '2026-04-15', 'growth', 'Austin office expansion', 'open', NULL, 0, 1.0, 1, '2026-02-15T10:10:33.482917', '2026-02-15T10:10:33.482917', 5),
  (9, 'Senior Software Engineer - Core', 'Senior SWE on Core Services', 2, 2, 17, 1, 'Permanent', 'filled', '2025-08-01', '2025-08-01', 'promotion', 'Internal promotion path', 'closed', 25, 0, 1.0, 1, '2025-07-15T09:00:11.294738', '2025-12-01T08:15:44.293847', 2),
  (10, 'Team Lead - Data', 'Technical lead for Data pod', NULL, 7, 16, 2, 'Permanent', 'filled', '2025-08-01', '2025-08-01', 'growth', 'Team structure change', 'closed', 26, 0, 1.0, 1, '2025-07-15T09:05:22.384721', '2025-12-01T09:40:22.184739', NULL);

-- End positions

-- ========================================
-- POSITION_OPENINGS (5 records)
-- ========================================

INSERT INTO "position_openings" ("id", "positionId", "filledBy", "positionOpeningName", "status", "expectedStartDate", "actualStartDate", "recruitmentStatus", "createdAt", "updatedAt") VALUES
  (1, 1, 35, 'SWE-Core-Opening-001', 'filled', '2026-02-03', '2026-02-03', 'closed', '2025-06-20T09:00:11.294738', '2026-02-03T09:00:15.384721'),
  (2, 2, 36, 'SWE-Core-Opening-002', 'filled', '2026-02-10', '2026-02-10', 'closed', '2025-06-20T09:05:22.384721', '2026-02-10T08:45:33.274918'),
  (3, 3, NULL, 'SR-SWE-Platform-001', 'vacant', '2026-04-01', NULL, 'open', '2026-01-15T10:10:33.482917', '2026-01-15T10:10:33.482917'),
  (4, 4, NULL, 'EM-Data-001', 'vacant', '2026-05-01', NULL, 'open', '2026-02-01T10:15:44.571839', '2026-02-01T10:15:44.571839'),
  (5, 8, NULL, 'SWE-Frontend-Austin-001', 'vacant', '2026-04-15', NULL, 'open', '2026-02-15T10:10:33.482917', '2026-02-15T10:10:33.482917');

-- End position_openings

-- ========================================
-- EMPLOYMENT_HISTORY (50 records)
-- ========================================

INSERT INTO "employment_history" ("id", "employee_id", "is_current", "can_be_deleted", "employment_type", "contract_type", "employment_status", "contract", "salary_pay_type", "flsa_code", "weekly_hours", "fte", "effective_date", "creation_date", "soft_delete", "created_at", "updated_at") VALUES
  (1, 1, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-06-15', '2025-06-15T08:30:12.471823', 0, '2025-06-15T08:30:12.471823', '2026-02-10T14:22:33.891204'),
  (2, 2, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-06-16', '2025-06-16T09:12:44.328156', 0, '2025-06-16T09:12:44.328156', '2026-01-15T11:45:09.663281'),
  (3, 3, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-06-17', '2025-06-17T10:05:33.582914', 0, '2025-06-17T10:05:33.582914', '2026-02-01T16:30:21.447892'),
  (4, 4, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-06-18', '2025-06-18T08:48:22.194736', 0, '2025-06-18T08:48:22.194736', '2026-01-20T09:15:44.882103'),
  (5, 5, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Non-Exempt', 40.00, 1.0000, '2025-06-19', '2025-06-19T11:22:08.659318', 0, '2025-06-19T11:22:08.659318', '2026-02-05T13:40:55.219847'),
  (6, 6, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Non-Exempt', 40.00, 1.0000, '2025-06-20', '2025-06-20T07:55:41.873425', 0, '2025-06-20T07:55:41.873425', '2026-01-28T10:20:18.564293'),
  (7, 7, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-07-01', '2025-07-01T09:00:15.247831', 0, '2025-07-01T09:00:15.247831', '2026-03-01T08:45:22.183947'),
  (8, 8, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-07-10', '2025-07-10T10:30:22.591648', 0, '2025-07-10T10:30:22.591648', '2026-03-02T09:12:44.726183'),
  (9, 9, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-06-20', '2025-06-20T08:15:33.482917', 0, '2025-06-20T08:15:33.482917', '2026-02-15T14:30:11.893472'),
  (10, 10, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Non-Exempt', 40.00, 1.0000, '2025-06-22', '2025-06-22T09:45:18.374926', 0, '2025-06-22T09:45:18.374926', '2026-01-22T11:55:38.642781'),
  (11, 11, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-07-01', '2025-07-01T08:20:44.518293', 0, '2025-07-01T08:20:44.518293', '2026-02-08T15:10:27.384916'),
  (12, 12, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-07-05', '2025-07-05T10:15:33.672841', 0, '2025-07-05T10:15:33.672841', '2026-01-30T09:25:16.493827'),
  (13, 13, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-06-15', '2025-06-15T07:45:28.193847', 0, '2025-06-15T07:45:28.193847', '2026-02-20T16:40:33.817264'),
  (14, 14, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-07-01', '2025-07-01T09:30:15.847293', 0, '2025-07-01T09:30:15.847293', '2026-01-25T14:55:42.693184'),
  (15, 15, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-06-20', '2025-06-20T08:10:44.392718', 0, '2025-06-20T08:10:44.392718', '2026-02-12T11:30:28.571943'),
  (16, 16, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-06-22', '2025-06-22T07:55:33.281946', 0, '2025-06-22T07:55:33.281946', '2026-01-18T13:20:15.894723'),
  (17, 17, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-06-25', '2025-06-25T09:15:22.647183', 0, '2025-06-25T09:15:22.647183', '2026-03-05T10:45:38.219487'),
  (18, 18, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-06-28', '2025-06-28T08:40:11.894327', 0, '2025-06-28T08:40:11.894327', '2026-02-22T15:10:44.382916'),
  (19, 19, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-07-01', '2025-07-01T10:20:33.571842', 0, '2025-07-01T10:20:33.571842', '2026-03-10T08:30:22.194738'),
  (20, 20, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-07-15', '2025-07-15T09:10:22.483916', 0, '2025-07-15T09:10:22.483916', '2026-03-08T14:20:11.847293'),
  (21, 21, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-06-25', '2025-06-25T08:30:44.219384', 0, '2025-06-25T08:30:44.219384', '2026-02-18T11:55:33.694827'),
  (22, 22, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Non-Exempt', 40.00, 1.0000, '2025-07-05', '2025-07-05T10:45:18.382941', 0, '2025-07-05T10:45:18.382941', '2026-01-12T09:40:22.571839'),
  (23, 23, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-07-15', '2025-07-15T08:20:33.194827', 0, '2025-07-15T08:20:33.194827', '2026-02-25T13:15:44.893274'),
  (24, 24, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Non-Exempt', 40.00, 1.0000, '2025-07-20', '2025-07-20T09:30:11.482936', 0, '2025-07-20T09:30:11.482936', '2026-01-28T10:50:22.374918'),
  (25, 25, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-08-01', '2025-08-01T08:15:44.293847', 0, '2025-08-01T08:15:44.293847', '2026-02-14T15:30:11.694283'),
  (26, 26, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-08-01', '2025-08-01T09:40:22.184739', 0, '2025-08-01T09:40:22.184739', '2026-01-20T11:25:33.847291'),
  (27, 27, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-06-15', '2025-06-15T07:30:15.394827', 0, '2025-06-15T07:30:15.394827', '2026-03-01T16:45:44.219384'),
  (28, 28, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-07-15', '2025-07-15T10:25:33.481927', 0, '2025-07-15T10:25:33.481927', '2026-03-05T09:20:11.694283'),
  (29, 29, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-08-01', '2025-08-01T08:55:44.293817', 0, '2025-08-01T08:55:44.293817', '2026-03-06T14:15:22.847391'),
  (30, 30, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Non-Exempt', 40.00, 1.0000, '2025-08-15', '2025-08-15T09:10:22.194738', 0, '2025-08-15T09:10:22.194738', '2026-01-30T10:40:33.571842'),
  (31, 31, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Non-Exempt', 40.00, 1.0000, '2025-08-20', '2025-08-20T08:30:11.482936', 0, '2025-08-20T08:30:11.482936', '2026-02-05T14:55:22.893471'),
  (32, 32, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-08-15', '2025-08-15T10:20:44.374918', 0, '2025-08-15T10:20:44.374918', '2026-02-28T11:35:33.194827'),
  (33, 33, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-09-01', '2025-09-01T09:15:33.281946', 0, '2025-09-01T09:15:33.281946', '2026-01-15T15:20:11.694283'),
  (34, 34, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-08-25', '2025-08-25T08:45:22.194738', 0, '2025-08-25T08:45:22.194738', '2026-02-10T13:30:44.847291'),
  (35, 35, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2026-02-03', '2026-02-03T09:00:15.384721', 0, '2026-02-03T09:00:15.384721', '2026-03-12T10:30:22.591648'),
  (36, 36, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2026-02-10', '2026-02-10T08:45:33.274918', 0, '2026-02-10T08:45:33.274918', '2026-03-11T14:20:44.693184'),
  (37, 37, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Non-Exempt', 40.00, 1.0000, '2025-09-01', '2025-09-01T10:30:22.184739', 0, '2025-09-01T10:30:22.184739', '2026-01-25T09:15:33.482917'),
  (38, 38, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Non-Exempt', 40.00, 1.0000, '2025-09-15', '2025-09-15T08:20:11.394827', 0, '2025-09-15T08:20:11.394827', '2026-02-08T14:40:22.571839'),
  (39, 39, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Non-Exempt', 40.00, 1.0000, '2025-10-01', '2025-10-01T09:55:44.281946', 0, '2025-10-01T09:55:44.281946', '2026-01-18T11:25:33.694283'),
  (40, 40, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-06-20', '2025-06-20T07:40:33.194827', 0, '2025-06-20T07:40:33.194827', '2026-02-25T16:10:22.847391'),
  (41, 41, 1, 0, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-07-01', '2025-07-01T08:55:15.374918', 0, '2025-07-01T08:55:15.374918', '2026-03-03T10:35:44.219384'),
  -- Historical employment entries
  (42, 7, 0, 1, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-07-01', '2025-07-01T09:00:15.247831', 0, '2025-07-01T09:00:15.247831', '2025-11-15T10:30:22.591648'),
  (43, 8, 0, 1, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-07-10', '2025-07-10T10:30:22.591648', 0, '2025-07-10T10:30:22.591648', '2025-11-15T09:00:15.247831'),
  (44, 15, 0, 1, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-06-20', '2025-06-20T08:10:44.392718', 0, '2025-06-20T08:10:44.392718', '2025-10-01T11:30:28.571943'),
  (45, 17, 0, 1, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-06-25', '2025-06-25T09:15:22.647183', 0, '2025-06-25T09:15:22.647183', '2025-09-01T10:45:38.219487'),
  (46, 25, 0, 1, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-08-01', '2025-08-01T08:15:44.293847', 0, '2025-08-01T08:15:44.293847', '2025-12-01T15:30:11.694283'),
  (47, 27, 0, 1, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-06-15', '2025-06-15T07:30:15.394827', 0, '2025-06-15T07:30:15.394827', '2025-10-01T16:45:44.219384'),
  (48, 40, 0, 1, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-06-20', '2025-06-20T07:40:33.194827', 0, '2025-06-20T07:40:33.194827', '2025-11-01T16:10:22.847391'),
  (49, 41, 0, 1, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-07-01', '2025-07-01T08:55:15.374918', 0, '2025-07-01T08:55:15.374918', '2025-12-01T10:35:44.219384'),
  (50, 13, 0, 1, 'Full-time', 'Permanent', 'Active', 'Full-Time', 'Salaries', 'Exempt', 40.00, 1.0000, '2025-06-15', '2025-06-15T07:45:28.193847', 0, '2025-06-15T07:45:28.193847', '2025-10-01T16:40:33.817264');

-- End employment_history

-- ========================================
-- LIFECYCLE_HISTORY (30 records)
-- ========================================

INSERT INTO "lifecycle_history" ("id", "employee_id", "lifecycle_status", "employee_status", "lifecycle_reason_type", "work_change_type", "is_current", "effective_date", "creation_date") VALUES
  (1, 1, 'Hired', 'Active', NULL, NULL, 1, '2025-06-15', '2025-06-15T08:30:12.471823'),
  (2, 2, 'Hired', 'Active', NULL, NULL, 1, '2025-06-16', '2025-06-16T09:12:44.328156'),
  (3, 3, 'Hired', 'Active', NULL, NULL, 1, '2025-06-17', '2025-06-17T10:05:33.582914'),
  (4, 7, 'Hired', 'Active', NULL, NULL, 0, '2025-07-01', '2025-07-01T09:00:15.247831'),
  (5, 7, 'Employed', 'Active', 'Promotion', 'promotion', 1, '2025-11-15', '2025-11-15T10:30:22.591648'),
  (6, 8, 'Hired', 'Active', NULL, NULL, 0, '2025-07-10', '2025-07-10T10:30:22.591648'),
  (7, 8, 'Employed', 'Active', 'Promotion', 'promotion', 1, '2025-11-15', '2025-11-15T09:00:15.247831'),
  (8, 9, 'Hired', 'Active', NULL, NULL, 1, '2025-06-20', '2025-06-20T08:15:33.482917'),
  (9, 13, 'Hired', 'Active', NULL, NULL, 1, '2025-06-15', '2025-06-15T07:45:28.193847'),
  (10, 15, 'Hired', 'Active', NULL, NULL, 0, '2025-06-20', '2025-06-20T08:10:44.392718'),
  (11, 15, 'Employed', 'Active', 'Promotion', 'promotion', 1, '2025-10-01', '2025-10-01T11:30:28.571943'),
  (12, 17, 'Hired', 'Active', NULL, NULL, 0, '2025-06-25', '2025-06-25T09:15:22.647183'),
  (13, 17, 'Employed', 'Active', 'Promotion', 'promotion', 1, '2025-09-01', '2025-09-01T10:45:38.219487'),
  (14, 19, 'Hired', 'Active', NULL, NULL, 1, '2025-07-01', '2025-07-01T10:20:33.571842'),
  (15, 20, 'Hired', 'Active', NULL, NULL, 1, '2025-07-15', '2025-07-15T09:10:22.483916'),
  (16, 21, 'Hired', 'Active', NULL, NULL, 1, '2025-06-25', '2025-06-25T08:30:44.219384'),
  (17, 25, 'Hired', 'Active', NULL, NULL, 0, '2025-08-01', '2025-08-01T08:15:44.293847'),
  (18, 25, 'Employed', 'Active', 'Promotion', 'promotion', 1, '2025-12-01', '2025-12-01T15:30:11.694283'),
  (19, 27, 'Hired', 'Active', NULL, NULL, 1, '2025-06-15', '2025-06-15T07:30:15.394827'),
  (20, 28, 'Hired', 'Active', NULL, NULL, 1, '2025-07-15', '2025-07-15T10:25:33.481927'),
  (21, 29, 'Hired', 'Active', NULL, NULL, 1, '2025-08-01', '2025-08-01T08:55:44.293817'),
  (22, 35, 'Hired', 'Active', NULL, NULL, 1, '2026-02-03', '2026-02-03T09:00:15.384721'),
  (23, 36, 'Hired', 'Active', NULL, NULL, 1, '2026-02-10', '2026-02-10T08:45:33.274918'),
  (24, 40, 'Hired', 'Active', NULL, NULL, 0, '2025-06-20', '2025-06-20T07:40:33.194827'),
  (25, 40, 'Employed', 'Active', 'Promotion', 'promotion', 1, '2025-11-01', '2025-11-01T16:10:22.847391'),
  (26, 41, 'Hired', 'Active', NULL, NULL, 0, '2025-07-01', '2025-07-01T08:55:15.374918'),
  (27, 41, 'Employed', 'Active', 'Promotion', 'promotion', 1, '2025-12-01', '2025-12-01T10:35:44.219384'),
  (28, 10, 'Hired', 'Active', NULL, NULL, 1, '2025-06-22', '2025-06-22T09:45:18.374926'),
  (29, 14, 'Hired', 'Active', NULL, NULL, 1, '2025-07-01', '2025-07-01T09:30:15.847293'),
  (30, 34, 'Hired', 'Active', NULL, NULL, 1, '2025-08-25', '2025-08-25T08:45:22.194738');

-- End lifecycle_history

-- ========================================
-- SALARY_HISTORY (50 records)
-- Current entries: IDs 1-41, Historical: 42-50
-- ========================================

INSERT INTO "salary_history" ("id", "employee_id", "is_current", "can_be_deleted", "base_salary", "currency", "pay_frequency", "pay_period", "effective_date", "creation_date", "soft_delete") VALUES
  (1, 1, 1, 0, 130000, 'USD', 'Annual', 'Annual', '2025-09-01', '2025-09-01T14:22:33.891204', 0),
  (2, 2, 1, 0, 95000, 'USD', 'Annual', 'Annual', '2025-06-16', '2025-06-16T09:12:44.328156', 0),
  (3, 3, 1, 0, 105000, 'USD', 'Annual', 'Annual', '2025-06-17', '2025-06-17T10:05:33.582914', 0),
  (4, 4, 1, 0, 100000, 'USD', 'Annual', 'Annual', '2025-06-18', '2025-06-18T08:48:22.194736', 0),
  (5, 5, 1, 0, 90000, 'USD', 'Annual', 'Annual', '2025-06-19', '2025-06-19T11:22:08.659318', 0),
  (6, 6, 1, 0, 88000, 'USD', 'Annual', 'Annual', '2025-06-20', '2025-06-20T07:55:41.873425', 0),
  (7, 7, 1, 0, 140000, 'USD', 'Annual', 'Annual', '2025-11-15', '2025-11-15T10:30:22.591648', 0),
  (8, 8, 1, 0, 138000, 'USD', 'Annual', 'Annual', '2025-11-15', '2025-11-15T09:00:15.247831', 0),
  (9, 9, 1, 0, 125000, 'USD', 'Annual', 'Annual', '2025-10-01', '2025-10-01T14:30:11.893472', 0),
  (10, 10, 1, 0, 95000, 'USD', 'Annual', 'Annual', '2025-06-22', '2025-06-22T09:45:18.374926', 0),
  (11, 11, 1, 0, 120000, 'USD', 'Annual', 'Annual', '2025-11-01', '2025-11-01T15:10:27.384916', 0),
  (12, 12, 1, 0, 118000, 'USD', 'Annual', 'Annual', '2025-07-05', '2025-07-05T10:15:33.672841', 0),
  (13, 13, 1, 0, 250000, 'USD', 'Annual', 'Annual', '2025-10-01', '2025-10-01T16:40:33.817264', 0),
  (14, 14, 1, 0, 210000, 'USD', 'Annual', 'Annual', '2025-10-01', '2025-10-01T14:55:42.693184', 0),
  (15, 15, 1, 0, 185000, 'USD', 'Annual', 'Annual', '2025-10-01', '2025-10-01T11:30:28.571943', 0),
  (16, 16, 1, 0, 180000, 'USD', 'Annual', 'Annual', '2025-09-01', '2025-09-01T13:20:15.894723', 0),
  (17, 17, 1, 0, 180000, 'USD', 'Annual', 'Annual', '2025-09-01', '2025-09-01T10:45:38.219487', 0),
  (18, 18, 1, 0, 175000, 'USD', 'Annual', 'Annual', '2025-06-28', '2025-06-28T08:40:11.894327', 0),
  (19, 19, 1, 0, 145000, 'USD', 'Annual', 'Annual', '2025-10-01', '2025-10-01T08:30:22.194738', 0),
  (20, 20, 1, 0, 142000, 'USD', 'Annual', 'Annual', '2025-12-01', '2025-12-01T14:20:11.847293', 0),
  (21, 21, 1, 0, 200000, 'USD', 'Annual', 'Annual', '2025-09-01', '2025-09-01T11:55:33.694827', 0),
  (22, 22, 1, 0, 105000, 'USD', 'Annual', 'Annual', '2025-07-05', '2025-07-05T10:45:18.382941', 0),
  (23, 23, 1, 0, 130000, 'USD', 'Annual', 'Annual', '2025-07-15', '2025-07-15T08:20:33.194827', 0),
  (24, 24, 1, 0, 100000, 'USD', 'Annual', 'Annual', '2025-07-20', '2025-07-20T09:30:11.482936', 0),
  (25, 25, 1, 0, 155000, 'USD', 'Annual', 'Annual', '2025-12-01', '2025-12-01T15:30:11.694283', 0),
  (26, 26, 1, 0, 152000, 'USD', 'Annual', 'Annual', '2025-12-01', '2025-12-01T11:25:33.847291', 0),
  (27, 27, 1, 0, 260000, 'USD', 'Annual', 'Annual', '2025-10-01', '2025-10-01T16:45:44.219384', 0),
  (28, 28, 1, 0, 135000, 'USD', 'Annual', 'Annual', '2025-07-15', '2025-07-15T10:25:33.481927', 0),
  (29, 29, 1, 0, 132000, 'USD', 'Annual', 'Annual', '2025-08-01', '2025-08-01T08:55:44.293817', 0),
  (30, 30, 1, 0, 95000, 'USD', 'Annual', 'Annual', '2025-08-15', '2025-08-15T09:10:22.194738', 0),
  (31, 31, 1, 0, 92000, 'USD', 'Annual', 'Annual', '2025-08-20', '2025-08-20T08:30:11.482936', 0),
  (32, 32, 1, 0, 140000, 'USD', 'Annual', 'Annual', '2025-12-01', '2025-12-01T11:35:33.194827', 0),
  (33, 33, 1, 0, 110000, 'USD', 'Annual', 'Annual', '2025-09-01', '2025-09-01T09:15:33.281946', 0),
  (34, 34, 1, 0, 130000, 'USD', 'Annual', 'Annual', '2025-08-25', '2025-08-25T08:45:22.194738', 0),
  (35, 35, 1, 0, 125000, 'USD', 'Annual', 'Annual', '2026-02-03', '2026-02-03T09:00:15.384721', 0),
  (36, 36, 1, 0, 128000, 'USD', 'Annual', 'Annual', '2026-02-10', '2026-02-10T08:45:33.274918', 0),
  (37, 37, 1, 0, 90000, 'USD', 'Annual', 'Annual', '2025-09-01', '2025-09-01T10:30:22.184739', 0),
  (38, 38, 1, 0, 85000, 'USD', 'Annual', 'Annual', '2025-09-15', '2025-09-15T08:20:11.394827', 0),
  (39, 39, 1, 0, 87000, 'USD', 'Annual', 'Annual', '2025-10-01', '2025-10-01T09:55:44.281946', 0),
  (40, 40, 1, 0, 230000, 'USD', 'Annual', 'Annual', '2025-11-01', '2025-11-01T16:10:22.847391', 0),
  (41, 41, 1, 0, 190000, 'USD', 'Annual', 'Annual', '2025-12-01', '2025-12-01T10:35:44.219384', 0),
  -- Historical salary entries
  (42, 7, 0, 1, 120000, 'USD', 'Annual', 'Annual', '2025-07-01', '2025-07-01T09:00:15.247831', 0),
  (43, 8, 0, 1, 118000, 'USD', 'Annual', 'Annual', '2025-07-10', '2025-07-10T10:30:22.591648', 0),
  (44, 15, 0, 1, 165000, 'USD', 'Annual', 'Annual', '2025-06-20', '2025-06-20T08:10:44.392718', 0),
  (45, 17, 0, 1, 160000, 'USD', 'Annual', 'Annual', '2025-06-25', '2025-06-25T09:15:22.647183', 0),
  (46, 27, 0, 1, 240000, 'USD', 'Annual', 'Annual', '2025-06-15', '2025-06-15T07:30:15.394827', 0),
  (47, 40, 0, 1, 210000, 'USD', 'Annual', 'Annual', '2025-06-20', '2025-06-20T07:40:33.194827', 0),
  (48, 25, 0, 1, 140000, 'USD', 'Annual', 'Annual', '2025-08-01', '2025-08-01T08:15:44.293847', 0),
  (49, 13, 0, 1, 230000, 'USD', 'Annual', 'Annual', '2025-06-15', '2025-06-15T07:45:28.193847', 0),
  (50, 9, 0, 1, 110000, 'USD', 'Annual', 'Annual', '2025-06-20', '2025-06-20T08:15:33.482917', 0);

-- End salary_history

-- ========================================
-- BANK_ACCOUNTS (41 records)
-- ========================================

INSERT INTO "bank_accounts" ("id", "employee_id", "bank_name", "account_number", "branch_address", "routing_number", "bank_account_type", "account_holder_name", "account_nick_name", "amount", "allocation", "soft_delete") VALUES
  (1, 1, 'Chase', '4829103756', '100 Market St, San Francisco, CA 94105', '021000021', 'CHECKING', 'Angela Martinez', 'Primary Checking', NULL, 'amount', 0),
  (2, 2, 'Bank of America', '7391028456', '315 Montgomery St, San Francisco, CA 94104', '026009593', 'CHECKING', 'Brian O''Sullivan', 'Main Account', NULL, 'amount', 0),
  (3, 3, 'Wells Fargo', '5618204937', '420 Montgomery St, San Francisco, CA 94163', '121000248', 'SAVINGS', 'Meera Kapoor', 'Savings', NULL, 'amount', 0),
  (4, 4, 'Chase', '8924710365', '270 Park Ave, New York, NY 10017', '021000021', 'CHECKING', 'Jason Clarke', 'Payroll', NULL, 'amount', 0),
  (5, 5, 'Citibank', '3047189265', '388 Greenwich St, New York, NY 10013', '021000089', 'CHECKING', 'Tina Nguyen', 'Direct Deposit', NULL, 'amount', 0),
  (6, 6, 'US Bank', '6183920475', '800 Nicollet Mall, Minneapolis, MN 55402', '091000019', 'CHECKING', 'Mark Robinson', 'Primary', NULL, 'amount', 0),
  (7, 7, 'Chase', '2957401836', '100 Market St, San Francisco, CA 94105', '021000021', 'CHECKING', 'John Davis', 'Primary Checking', NULL, 'amount', 0),
  (8, 8, 'Bank of America', '8163049572', '315 Montgomery St, San Francisco, CA 94104', '026009593', 'CHECKING', 'Maria Lopez', 'Salary Account', NULL, 'amount', 0),
  (9, 9, 'Wells Fargo', '4702918365', '30 Hudson Yards, New York, NY 10001', '121000248', 'CHECKING', 'Nina Patel', 'Payroll Account', NULL, 'amount', 0),
  (10, 10, 'Chase', '9381027465', '270 Park Ave, New York, NY 10017', '021000021', 'CHECKING', 'Carlos Mendez', 'Direct Deposit', NULL, 'amount', 0),
  (11, 11, 'Bank of America', '5028173946', '100 Market St, San Francisco, CA 94105', '026009593', 'CHECKING', 'Rachael Adams', 'Primary', NULL, 'amount', 0),
  (12, 12, 'Citibank', '7419028356', '388 Greenwich St, New York, NY 10013', '021000089', 'CHECKING', 'Thomas Wright', 'Main Checking', NULL, 'amount', 0),
  (13, 13, 'Chase', '8205931748', '100 Market St, San Francisco, CA 94105', '021000021', 'CHECKING', 'David Park', 'Executive Account', NULL, 'amount', 0),
  (14, 14, 'Wells Fargo', '3691047285', '420 Montgomery St, San Francisco, CA 94163', '121000248', 'CHECKING', 'Jennifer Liu', 'Salary', NULL, 'amount', 0),
  (15, 15, 'Chase', '6472910385', '100 Market St, San Francisco, CA 94105', '021000021', 'CHECKING', 'Alex Rivera', 'Primary Checking', NULL, 'amount', 0),
  (16, 16, 'Bank of America', '1938204756', '1114 Avenue of Americas, New York, NY 10036', '026009593', 'CHECKING', 'Jordan Kim', 'Direct Deposit', NULL, 'amount', 0),
  (17, 17, 'Chase', '5820419376', '100 Market St, San Francisco, CA 94105', '021000021', 'CHECKING', 'Sarah Kim', 'Payroll', NULL, 'amount', 0),
  (18, 18, 'US Bank', '4017293856', '200 Congress Ave, Austin, TX 78701', '091000019', 'CHECKING', 'Robert Chen', 'Primary', NULL, 'amount', 0),
  (19, 19, 'Wells Fargo', '7294018365', '200 Congress Ave, Austin, TX 78701', '121000248', 'CHECKING', 'Kevin Brooks', 'Main Account', NULL, 'amount', 0),
  (20, 20, 'Chase', '3850291746', '200 Congress Ave, Austin, TX 78701', '021000021', 'CHECKING', 'Beth Johnson', 'Salary Account', NULL, 'amount', 0),
  (21, 21, 'Bank of America', '9174028356', '100 Market St, San Francisco, CA 94105', '026009593', 'CHECKING', 'Ben Harris', 'Executive', NULL, 'amount', 0),
  (22, 22, 'Chase', '2638194075', '100 Market St, San Francisco, CA 94105', '021000021', 'SAVINGS', 'Amy Chen', 'Savings', NULL, 'amount', 0),
  (23, 23, 'Wells Fargo', '8041729356', '420 Montgomery St, San Francisco, CA 94163', '121000248', 'CHECKING', 'Sandra Kim', 'Primary Checking', NULL, 'amount', 0),
  (24, 24, 'Citibank', '5193028746', '388 Greenwich St, New York, NY 10013', '021000089', 'CHECKING', 'Peter Walsh', 'Direct Deposit', NULL, 'amount', 0),
  (25, 25, 'Chase', '7428019365', '100 Market St, San Francisco, CA 94105', '021000021', 'CHECKING', 'Tom Wilson', 'Payroll', NULL, 'amount', 0),
  (26, 26, 'Bank of America', '3961048275', '1114 Avenue of Americas, New York, NY 10036', '026009593', 'CHECKING', 'Nina Roberts', 'Main', NULL, 'amount', 0),
  (27, 27, 'Chase', '8502917436', '100 Market St, San Francisco, CA 94105', '021000021', 'CHECKING', 'Robert Kim', 'Executive Account', NULL, 'amount', 0),
  (28, 28, 'Wells Fargo', '4173920856', '420 Montgomery St, San Francisco, CA 94163', '121000248', 'CHECKING', 'Jeff Turner', 'Primary', NULL, 'amount', 0),
  (29, 29, 'Chase', '6920418375', '270 Park Ave, New York, NY 10017', '021000021', 'CHECKING', 'Aisha Khan', 'Salary Account', NULL, 'amount', 0),
  (30, 30, 'Bank of America', '2847019365', '100 Market St, San Francisco, CA 94105', '026009593', 'SAVINGS', 'Emily Zhang', 'Savings', NULL, 'amount', 0),
  (31, 31, 'Citibank', '5739204186', '388 Greenwich St, New York, NY 10013', '021000089', 'CHECKING', 'David Okafor', 'Direct Deposit', NULL, 'amount', 0),
  (32, 32, 'Chase', '9184027356', '100 Market St, San Francisco, CA 94105', '021000021', 'CHECKING', 'Grace Kim', 'Primary Checking', NULL, 'amount', 0),
  (33, 33, 'Wells Fargo', '3620491875', '420 Montgomery St, San Francisco, CA 94163', '121000248', 'CHECKING', 'Frank Zhao', 'Payroll', NULL, 'amount', 0),
  (34, 34, 'Chase', '7491028365', '100 Market St, San Francisco, CA 94105', '021000021', 'CHECKING', 'George Thompson', 'Main Account', NULL, 'amount', 0),
  (35, 35, 'Bank of America', '5028194736', '315 Montgomery St, San Francisco, CA 94104', '026009593', 'CHECKING', 'Priya Sharma', 'Primary', NULL, 'amount', 0),
  (36, 36, 'Chase', '8361920475', '100 Market St, San Francisco, CA 94105', '021000021', 'CHECKING', 'Alan Cooper', 'Payroll Account', NULL, 'amount', 0),
  (37, 37, 'Citibank', '4718029356', '388 Greenwich St, New York, NY 10013', '021000089', 'CHECKING', 'Helen Park', 'Direct Deposit', NULL, 'amount', 0),
  (38, 38, 'Chase', '2940718365', '100 Market St, San Francisco, CA 94105', '021000021', 'CHECKING', 'Chris Walker', 'Primary Checking', NULL, 'amount', 0),
  (39, 39, 'Bank of America', '6183029475', '1114 Avenue of Americas, New York, NY 10036', '026009593', 'CHECKING', 'Sophia Lee', 'Salary', NULL, 'amount', 0),
  (40, 40, 'Chase', '8502741936', '100 Market St, San Francisco, CA 94105', '021000021', 'CHECKING', 'David Chen', 'Executive Account', NULL, 'amount', 0),
  (41, 41, 'Wells Fargo', '3917204856', '420 Montgomery St, San Francisco, CA 94163', '121000248', 'CHECKING', 'Samantha Ross', 'Primary', NULL, 'amount', 0);

-- End bank_accounts

-- ========================================
-- ACTUAL_PAYMENTS (10 records) - for S4
-- ========================================

INSERT INTO "actual_payments" ("id", "employee_id", "payment_amount", "currency", "payment_type", "payment_method", "payment_date", "pay_period_start", "pay_period_end", "payment_reference", "status", "created_at", "updated_at") VALUES
  (1, 7, 11666.67, 'USD', 'Salary', 'Direct Deposit', '2025-12-31', '2025-12-01', '2025-12-31', 'PAY-2025-12-007', 'Processed', '2025-12-31T16:00:11.294738', '2025-12-31T16:00:11.294738'),
  (2, 7, 11666.67, 'USD', 'Salary', 'Direct Deposit', '2026-01-31', '2026-01-01', '2026-01-31', 'PAY-2026-01-007', 'Processed', '2026-01-31T16:05:22.384721', '2026-01-31T16:05:22.384721'),
  (3, 7, 11666.67, 'USD', 'Salary', 'Direct Deposit', '2026-02-28', '2026-02-01', '2026-02-28', 'PAY-2026-02-007', 'Processed', '2026-02-28T16:10:33.482917', '2026-02-28T16:10:33.482917'),
  (4, 8, 11500.00, 'USD', 'Salary', 'Direct Deposit', '2025-12-31', '2025-12-01', '2025-12-31', 'PAY-2025-12-008', 'Processed', '2025-12-31T16:15:44.571839', '2025-12-31T16:15:44.571839'),
  (5, 8, 11500.00, 'USD', 'Salary', 'Direct Deposit', '2026-01-31', '2026-01-01', '2026-01-31', 'PAY-2026-01-008', 'Processed', '2026-01-31T16:20:11.694283', '2026-01-31T16:20:11.694283'),
  (6, 8, 11500.00, 'USD', 'Salary', 'Direct Deposit', '2026-02-28', '2026-02-01', '2026-02-28', 'PAY-2026-02-008', 'Processed', '2026-02-28T16:25:22.847391', '2026-02-28T16:25:22.847391'),
  (7, 9, 10416.67, 'USD', 'Salary', 'Direct Deposit', '2026-01-31', '2026-01-01', '2026-01-31', 'PAY-2026-01-009', 'Processed', '2026-01-31T16:30:15.194738', '2026-01-31T16:30:15.194738'),
  (8, 9, 10416.67, 'USD', 'Salary', 'Direct Deposit', '2026-02-28', '2026-02-01', '2026-02-28', 'PAY-2026-02-009', 'Processed', '2026-02-28T16:35:22.384721', '2026-02-28T16:35:22.384721'),
  (9, 19, 12083.33, 'USD', 'Salary', 'Direct Deposit', '2026-02-28', '2026-02-01', '2026-02-28', 'PAY-2026-02-019', 'Processed', '2026-02-28T16:40:33.482917', '2026-02-28T16:40:33.482917'),
  (10, 20, 11833.33, 'USD', 'Salary', 'Direct Deposit', '2026-02-28', '2026-02-01', '2026-02-28', 'PAY-2026-02-020', 'Processed', '2026-02-28T16:45:44.571839', '2026-02-28T16:45:44.571839');

-- End actual_payments

-- ========================================
-- POLICY_TYPES (4 records)
-- ========================================

INSERT INTO "policy_types" ("id", "name", "description", "unit", "visibility", "custom_name", "created_date", "updated_date") VALUES
  (1, 'Vacation', 'Annual vacation leave policy', 'days', 'public', NULL, '2025-06-01T09:00:11.294738', '2025-06-01T09:00:11.294738'),
  (2, 'Sick Leave', 'Sick leave and medical appointments', 'days', 'public', NULL, '2025-06-01T09:05:22.384721', '2025-06-01T09:05:22.384721'),
  (3, 'Personal Day', 'Personal time off for non-vacation needs', 'days', 'public', NULL, '2025-06-01T09:10:33.482917', '2025-06-01T09:10:33.482917'),
  (4, 'Parental Leave', 'Parental leave for new parents', 'days', 'public', NULL, '2025-06-01T09:15:44.571839', '2025-06-01T09:15:44.571839');

-- End policy_types

-- ========================================
-- POLICIES (4 records)
-- ========================================

INSERT INTO "policies" ("id", "name", "policy_type_id", "description", "accrual_rate", "accrual_period", "max_balance", "carryover_limit", "yos_increase", "is_active", "created_date", "updated_date") VALUES
  (1, 'Standard Vacation Policy', 1, 'All employees accrue 1.25 days per month (15 days/year)', 1.25, 'monthly', 30.0, 5.0, '[{"yearsOfService": 3, "extraDays": 2}, {"yearsOfService": 5, "extraDays": 5}]', 1, '2025-06-01T09:20:11.694283', '2025-06-01T09:20:11.694283'),
  (2, 'Standard Sick Leave Policy', 2, 'All employees accrue 0.83 days per month (10 days/year)', 0.83, 'monthly', 20.0, 5.0, NULL, 1, '2025-06-01T09:25:22.847391', '2025-06-01T09:25:22.847391'),
  (3, 'Personal Day Policy', 3, 'All employees receive 3 personal days per year', 0.25, 'monthly', 5.0, 0.0, NULL, 1, '2025-06-01T09:30:15.194738', '2025-06-01T09:30:15.194738'),
  (4, 'Parental Leave Policy', 4, 'Up to 12 weeks fully paid parental leave', 0.0, 'yearly', 60.0, 0.0, NULL, 1, '2025-06-01T09:35:22.384721', '2025-06-01T09:35:22.384721');

-- End policies

-- ========================================
-- REASON_CODES (4 records)
-- ========================================

INSERT INTO "reason_codes" ("id", "policy_type_id", "code", "description", "is_active", "created_date") VALUES
  (1, 1, 'Vacation', 'Planned vacation time', 1, '2025-06-01T09:40:33.482917'),
  (2, 2, 'Doctor appointment', 'Medical or dental appointment', 1, '2025-06-01T09:45:44.571839'),
  (3, 3, 'Personal matter', 'Personal errands or appointments', 1, '2025-06-01T09:50:11.694283'),
  (4, 1, 'Family emergency', 'Urgent family situation requiring time off', 1, '2025-06-01T09:55:22.847391');

-- End reason_codes

-- ========================================
-- TIMEOFF_REQUESTS (6 records)
-- S11: Jeff Turner (28) and Aisha Khan (29) out on 2026-03-10
-- ========================================

INSERT INTO "timeoff_requests" ("id", "person_id", "policy_type_id", "request_range_type", "start_date", "end_date", "days_requested", "portion", "status", "reason", "reason_code_id", "approved_by", "approved_date", "created_date", "updated_date", "submitted_date") VALUES
  (1, 28, 1, 'days', '2026-03-09T12:11:15.305549', '2026-03-13T17:34:44.255506', 5.0, 'all_day', 'approved', 'Spring break family trip', 1, 'alex.rivera@novatech.io', '2026-02-28T10:15:33.482917', '2026-02-25T09:00:15.384721', '2026-02-28T10:15:33.482917', '2026-02-25T09:00:15.384721'),
  (2, 29, 1, 'days', '2026-03-10T12:23:57.562129', '2026-03-12T17:45:29.663247', 3.0, 'all_day', 'approved', 'Personal travel', 1, 'jordan.kim@novatech.io', '2026-03-01T14:30:22.591648', '2026-02-27T11:20:33.274918', '2026-03-01T14:30:22.591648', '2026-02-27T11:20:33.274918'),
  (3, 13, 1, 'days', '2026-01-20T13:03:24.001695', '2026-01-24T17:42:27.077915', 5.0, 'all_day', 'approved', 'Ski trip with family', 1, NULL, '2026-01-10T09:45:18.374926', '2026-01-08T14:30:11.893472', '2026-01-10T09:45:18.374926', '2026-01-08T14:30:11.893472'),
  (4, 17, 2, 'days', '2026-02-05T09:01:53.185222', '2026-02-06T18:52:10.358546', 2.0, 'all_day', 'approved', 'Not feeling well', 2, NULL, '2026-02-04T16:00:44.571839', '2026-02-04T15:30:22.184739', '2026-02-04T16:00:44.571839', '2026-02-04T15:30:22.184739'),
  (5, 25, 3, 'days', '2026-02-14T08:16:17.840017', '2026-02-14T18:38:53.194982', 1.0, 'all_day', 'approved', 'Valentine Day plans', 3, 'alex.rivera@novatech.io', '2026-02-10T11:20:33.482917', '2026-02-07T09:15:22.647183', '2026-02-10T11:20:33.482917', '2026-02-07T09:15:22.647183'),
  (6, 14, 1, 'days', '2026-03-24T08:43:59.247688', '2026-03-28T18:34:20.172779', 5.0, 'all_day', 'pending', 'End of quarter vacation', 1, NULL, NULL, '2026-03-10T08:45:33.274918', '2026-03-10T08:45:33.274918', '2026-03-10T08:45:33.274918');

-- End timeoff_requests

-- ========================================
-- TIMEOFF_BALANCES (82 records)
-- 41 Vacation + 41 Sick Leave balances
-- ========================================

INSERT INTO "timeoff_balances" ("id", "person_id", "policy_type_id", "year", "accrued", "used", "adjusted", "balance", "created_date", "updated_date") VALUES
  -- Vacation balances (policy_type_id=1)
  (1, 1, 1, 2026, 18.0, 3.0, 0.0, 15.0, '2026-01-01T09:12:02.282966', '2026-03-01T16:03:25.760084'),
  (2, 2, 1, 2026, 16.0, 2.0, 0.0, 14.0, '2026-01-01T12:26:54.353747', '2026-03-01T08:00:41.355993'),
  (3, 3, 1, 2026, 15.0, 1.0, 0.0, 14.0, '2026-01-01T08:19:09.410564', '2026-03-01T13:20:43.636158'),
  (4, 4, 1, 2026, 15.0, 2.0, 0.0, 13.0, '2026-01-01T17:12:29.988450', '2026-03-01T08:44:30.810046'),
  (5, 5, 1, 2026, 15.0, 0.0, 0.0, 15.0, '2026-01-01T10:59:23.469526', '2026-03-01T16:12:41.311640'),
  (6, 6, 1, 2026, 15.0, 1.0, 0.0, 14.0, '2026-01-01T08:48:53.154068', '2026-03-01T08:52:24.251333'),
  (7, 7, 1, 2026, 15.0, 2.0, 0.0, 13.0, '2026-01-01T12:03:25.425562', '2026-03-01T17:48:46.055301'),
  (8, 8, 1, 2026, 15.0, 3.0, 0.0, 12.0, '2026-01-01T13:01:08.997807', '2026-03-01T17:34:19.708977'),
  (9, 9, 1, 2026, 17.0, 4.0, 0.0, 13.0, '2026-01-01T09:20:43.514606', '2026-03-01T15:18:07.319581'),
  (10, 10, 1, 2026, 15.0, 1.0, 0.0, 14.0, '2026-01-01T14:58:15.613981', '2026-03-01T12:11:48.128700'),
  (11, 11, 1, 2026, 15.0, 2.0, 0.0, 13.0, '2026-01-01T15:57:04.297829', '2026-03-01T14:50:11.464019'),
  (12, 12, 1, 2026, 15.0, 3.0, 0.0, 12.0, '2026-01-01T08:05:56.058989', '2026-03-01T11:51:09.830007'),
  (13, 13, 1, 2026, 20.0, 5.0, 0.0, 15.0, '2026-01-01T08:54:35.888277', '2026-03-01T08:17:20.633329'),
  (14, 14, 1, 2026, 18.0, 2.0, 0.0, 16.0, '2026-01-01T08:00:28.966243', '2026-03-01T16:45:44.762672'),
  (15, 15, 1, 2026, 17.0, 3.0, 0.0, 14.0, '2026-01-01T13:15:10.971165', '2026-03-01T11:07:39.698383'),
  (16, 16, 1, 2026, 17.0, 2.0, 0.0, 15.0, '2026-01-01T15:28:15.696778', '2026-03-01T08:00:07.562897'),
  (17, 17, 1, 2026, 17.0, 1.0, 0.0, 16.0, '2026-01-01T13:11:01.687304', '2026-03-01T11:37:08.006535'),
  (18, 18, 1, 2026, 17.0, 4.0, 0.0, 13.0, '2026-01-01T09:18:38.513658', '2026-03-01T12:38:14.990310'),
  (19, 19, 1, 2026, 15.0, 2.0, 0.0, 13.0, '2026-01-01T15:47:09.281418', '2026-03-01T11:23:36.881221'),
  (20, 20, 1, 2026, 15.0, 1.0, 0.0, 14.0, '2026-01-01T12:38:06.915408', '2026-03-01T09:26:26.083812'),
  (21, 21, 1, 2026, 20.0, 5.0, 0.0, 15.0, '2026-01-01T15:21:19.648518', '2026-03-01T09:58:39.637256'),
  (22, 22, 1, 2026, 15.0, 0.0, 0.0, 15.0, '2026-01-01T09:07:23.323716', '2026-03-01T16:40:07.970704'),
  (23, 23, 1, 2026, 16.0, 3.0, 0.0, 13.0, '2026-01-01T09:22:34.810449', '2026-03-01T12:01:39.967184'),
  (24, 24, 1, 2026, 15.0, 2.0, 0.0, 13.0, '2026-01-01T13:02:32.514961', '2026-03-01T08:21:34.662179'),
  (25, 25, 1, 2026, 15.0, 1.0, 0.0, 14.0, '2026-01-01T08:41:27.902560', '2026-03-01T11:04:52.679900'),
  (26, 26, 1, 2026, 15.0, 2.0, 0.0, 13.0, '2026-01-01T13:04:49.630084', '2026-03-01T09:34:00.798849'),
  (27, 27, 1, 2026, 22.0, 4.0, 0.0, 18.0, '2026-01-01T13:45:21.168102', '2026-03-01T13:12:42.297598'),
  (28, 28, 1, 2026, 15.0, 5.0, 0.0, 10.0, '2026-01-01T15:44:09.622294', '2026-03-08T11:23:48.130597'),
  (29, 29, 1, 2026, 15.0, 3.0, 0.0, 12.0, '2026-01-01T12:56:41.785868', '2026-03-08T17:57:11.337694'),
  (30, 30, 1, 2026, 15.0, 1.0, 0.0, 14.0, '2026-01-01T13:08:48.283098', '2026-03-01T09:28:20.300495'),
  (31, 31, 1, 2026, 15.0, 0.0, 0.0, 15.0, '2026-01-01T09:09:05.326616', '2026-03-01T09:30:02.870352'),
  (32, 32, 1, 2026, 16.0, 2.0, 0.0, 14.0, '2026-01-01T12:41:00.806204', '2026-03-01T09:04:28.589172'),
  (33, 33, 1, 2026, 15.0, 3.0, 0.0, 12.0, '2026-01-01T09:49:28.840771', '2026-03-01T12:07:35.252797'),
  (34, 34, 1, 2026, 16.0, 1.0, 0.0, 15.0, '2026-01-01T16:54:53.304801', '2026-03-01T12:52:20.349022'),
  (35, 35, 1, 2026, 3.0, 0.0, 0.0, 3.0, '2026-02-03T15:11:12.137272', '2026-03-01T09:53:31.300647'),
  (36, 36, 1, 2026, 2.0, 0.0, 0.0, 2.0, '2026-02-10T14:07:42.847283', '2026-03-01T17:52:55.583925'),
  (37, 37, 1, 2026, 15.0, 2.0, 0.0, 13.0, '2026-01-01T14:37:10.332729', '2026-03-01T12:29:29.242214'),
  (38, 38, 1, 2026, 15.0, 1.0, 0.0, 14.0, '2026-01-01T13:13:44.599575', '2026-03-01T13:38:33.240028'),
  (39, 39, 1, 2026, 15.0, 0.0, 0.0, 15.0, '2026-01-01T16:49:57.500832', '2026-03-01T11:30:09.104112'),
  (40, 40, 1, 2026, 20.0, 3.0, 0.0, 17.0, '2026-01-01T12:19:00.689025', '2026-03-01T15:08:13.808619'),
  (41, 41, 1, 2026, 17.0, 2.0, 0.0, 15.0, '2026-01-01T10:12:24.284271', '2026-03-01T13:02:08.864616'),
  -- Sick Leave balances (policy_type_id=2)
  (42, 1, 2, 2026, 12.0, 1.0, 0.0, 11.0, '2026-01-01T08:55:45.683015', '2026-03-01T14:33:43.040067'),
  (43, 2, 2, 2026, 10.0, 0.0, 0.0, 10.0, '2026-01-01T10:00:05.469727', '2026-03-01T11:12:30.454939'),
  (44, 3, 2, 2026, 10.0, 2.0, 0.0, 8.0, '2026-01-01T11:09:47.786508', '2026-03-01T09:49:46.148657'),
  (45, 4, 2, 2026, 10.0, 1.0, 0.0, 9.0, '2026-01-01T13:29:53.549309', '2026-03-01T09:18:48.309541'),
  (46, 5, 2, 2026, 10.0, 0.0, 0.0, 10.0, '2026-01-01T08:38:32.495260', '2026-03-01T15:48:26.040762'),
  (47, 6, 2, 2026, 10.0, 1.0, 0.0, 9.0, '2026-01-01T17:02:52.990716', '2026-03-01T08:57:56.371247'),
  (48, 7, 2, 2026, 10.0, 0.0, 0.0, 10.0, '2026-01-01T09:57:51.325055', '2026-03-01T09:54:53.918039'),
  (49, 8, 2, 2026, 10.0, 1.0, 0.0, 9.0, '2026-01-01T11:33:47.456422', '2026-03-01T09:22:42.831850'),
  (50, 9, 2, 2026, 12.0, 2.0, 0.0, 10.0, '2026-01-01T16:58:34.419407', '2026-03-01T14:46:06.617989'),
  (51, 10, 2, 2026, 10.0, 0.0, 0.0, 10.0, '2026-01-01T17:04:55.443747', '2026-03-01T14:25:23.182192'),
  (52, 11, 2, 2026, 10.0, 1.0, 0.0, 9.0, '2026-01-01T13:01:36.826574', '2026-03-01T09:47:15.991766'),
  (53, 12, 2, 2026, 10.0, 0.0, 0.0, 10.0, '2026-01-01T12:23:33.573269', '2026-03-01T09:23:20.460724'),
  (54, 13, 2, 2026, 15.0, 1.0, 0.0, 14.0, '2026-01-01T13:50:18.352066', '2026-03-01T15:26:04.432402'),
  (55, 14, 2, 2026, 12.0, 0.0, 0.0, 12.0, '2026-01-01T14:13:21.618264', '2026-03-01T08:27:43.422116'),
  (56, 15, 2, 2026, 12.0, 2.0, 0.0, 10.0, '2026-01-01T08:46:59.829560', '2026-03-01T11:24:12.390802'),
  (57, 16, 2, 2026, 12.0, 1.0, 0.0, 11.0, '2026-01-01T10:37:20.748257', '2026-03-01T13:15:10.513564'),
  (58, 17, 2, 2026, 12.0, 2.0, 0.0, 10.0, '2026-01-01T11:27:54.927173', '2026-03-01T09:31:41.295026'),
  (59, 18, 2, 2026, 12.0, 0.0, 0.0, 12.0, '2026-01-01T08:41:14.953323', '2026-03-01T10:03:45.234563'),
  (60, 19, 2, 2026, 10.0, 3.0, 0.0, 7.0, '2026-01-01T13:28:59.119548', '2026-03-01T17:29:57.098512'),
  (61, 20, 2, 2026, 10.0, 1.0, 0.0, 9.0, '2026-01-01T11:39:19.635689', '2026-03-01T13:35:39.713117'),
  (62, 21, 2, 2026, 15.0, 0.0, 0.0, 15.0, '2026-01-01T16:22:30.408216', '2026-03-01T12:58:36.831464'),
  (63, 22, 2, 2026, 10.0, 2.0, 0.0, 8.0, '2026-01-01T13:16:00.446486', '2026-03-01T12:44:02.714011'),
  (64, 23, 2, 2026, 10.0, 1.0, 0.0, 9.0, '2026-01-01T08:06:39.717242', '2026-03-01T10:36:27.553426'),
  (65, 24, 2, 2026, 10.0, 0.0, 0.0, 10.0, '2026-01-01T09:27:31.057562', '2026-03-01T14:08:25.236269'),
  (66, 25, 2, 2026, 10.0, 1.0, 0.0, 9.0, '2026-01-01T08:22:54.604427', '2026-03-01T12:09:56.245315'),
  (67, 26, 2, 2026, 10.0, 0.0, 0.0, 10.0, '2026-01-01T10:57:02.187651', '2026-03-01T16:25:33.472256'),
  (68, 27, 2, 2026, 15.0, 1.0, 0.0, 14.0, '2026-01-01T11:42:11.348814', '2026-03-01T11:38:10.331368'),
  (69, 28, 2, 2026, 10.0, 0.0, 0.0, 10.0, '2026-01-01T15:45:34.656836', '2026-03-01T10:30:13.749589'),
  (70, 29, 2, 2026, 10.0, 1.0, 0.0, 9.0, '2026-01-01T10:16:59.104596', '2026-03-01T17:24:23.768815'),
  (71, 30, 2, 2026, 10.0, 0.0, 0.0, 10.0, '2026-01-01T16:32:44.614323', '2026-03-01T17:55:22.837443'),
  (72, 31, 2, 2026, 10.0, 1.0, 0.0, 9.0, '2026-01-01T09:56:42.917056', '2026-03-01T08:44:13.442142'),
  (73, 32, 2, 2026, 10.0, 0.0, 0.0, 10.0, '2026-01-01T08:38:01.589561', '2026-03-01T11:46:30.437362'),
  (74, 33, 2, 2026, 10.0, 2.0, 0.0, 8.0, '2026-01-01T12:15:00.640361', '2026-03-01T09:12:07.622038'),
  (75, 34, 2, 2026, 10.0, 1.0, 0.0, 9.0, '2026-01-01T10:15:36.749550', '2026-03-01T10:36:20.494385'),
  (76, 35, 2, 2026, 2.0, 0.0, 0.0, 2.0, '2026-02-03T12:11:06.675605', '2026-03-01T11:45:12.486106'),
  (77, 36, 2, 2026, 1.0, 0.0, 0.0, 1.0, '2026-02-10T08:35:21.850577', '2026-03-01T09:31:08.192575'),
  (78, 37, 2, 2026, 10.0, 0.0, 0.0, 10.0, '2026-01-01T12:56:59.536188', '2026-03-01T15:12:10.815092'),
  (79, 38, 2, 2026, 10.0, 1.0, 0.0, 9.0, '2026-01-01T11:08:55.395583', '2026-03-01T15:33:13.286949'),
  (80, 39, 2, 2026, 10.0, 0.0, 0.0, 10.0, '2026-01-01T17:12:47.114381', '2026-03-01T16:10:57.801987'),
  (81, 40, 2, 2026, 15.0, 2.0, 0.0, 13.0, '2026-01-01T12:59:08.223560', '2026-03-01T17:18:41.046012'),
  (82, 41, 2, 2026, 12.0, 1.0, 0.0, 11.0, '2026-01-01T12:00:03.182179', '2026-03-01T15:20:46.786640');

-- End timeoff_balances

-- ========================================
-- TRAINING_RECORDS (10 records) - for S8
-- ========================================

INSERT INTO "training_records" ("id", "employee_id", "training_name", "training_description", "training_value", "training_currency", "training_frequency", "status", "start_date", "end_date", "soft_delete") VALUES
  (1, 7, 'Advanced Python Programming', 'Deep dive into Python async, metaclasses, and optimization', 2500.00, 'USD', 'Once', 'Completed', '2025-09-01', '2025-09-15', 0),
  (2, 8, 'AWS Solutions Architect', 'AWS certification prep course for cloud architecture', 3500.00, 'USD', 'Once', 'Completed', '2025-10-01', '2025-11-30', 0),
  (3, 19, 'Kubernetes Administration', 'CKA certification training course', 3000.00, 'USD', 'Once', 'Completed', '2025-08-15', '2025-10-15', 0),
  (4, 28, 'Terraform Infrastructure as Code', 'HashiCorp Terraform certification prep', 2000.00, 'USD', 'Once', 'In Progress', '2026-01-15', '2026-03-15', 0),
  (5, 29, 'Apache Kafka Streams', 'Real-time data streaming with Kafka', 2800.00, 'USD', 'Once', 'In Progress', '2026-02-01', '2026-04-01', 0),
  (6, 25, 'Engineering Leadership Workshop', 'Leadership skills for technical team leads', 4000.00, 'USD', 'Once', 'Completed', '2025-11-01', '2025-11-05', 0),
  (7, 15, 'Manager Effectiveness Program', 'People management and coaching skills', 5000.00, 'USD', 'Yearly', 'Completed', '2025-10-15', '2025-10-20', 0),
  (8, 35, 'NovaTech Engineering Bootcamp', 'Internal onboarding bootcamp for new engineers', 0.00, 'USD', 'Once', 'In Progress', '2026-02-10', '2026-03-10', 0),
  (9, 36, 'NovaTech Engineering Bootcamp', 'Internal onboarding bootcamp for new engineers', 0.00, 'USD', 'Once', 'In Progress', '2026-02-17', '2026-03-17', 0),
  (10, 20, 'React Performance Optimization', 'Advanced React patterns and performance tuning', 1800.00, 'USD', 'Once', 'Completed', '2025-09-15', '2025-10-15', 0);

-- End training_records

-- ========================================
-- GOAL_TYPES (3 records)
-- ========================================

INSERT INTO "goal_types" ("id", "name", "category", "order", "hierarchyLevel", "createdAt", "updatedAt") VALUES
  (1, 'Company Goals', 'company', 0, 0, '2025-06-01T08:00:11.294738', '2025-06-01T08:00:11.294738'),
  (2, 'Department Goals', 'department', 1, 1, '2025-06-01T08:05:22.384721', '2025-06-01T08:05:22.384721'),
  (3, 'Individual Goals', 'individual', 2, 2, '2025-06-01T08:10:33.482917', '2025-06-01T08:10:33.482917');

-- End goal_types

-- ========================================
-- GOALS (8 records) - for S9
-- ========================================

INSERT INTO "goals" ("id", "title", "description", "typeId", "owner", "status", "isPrivate", "isActive", "startDate", "dueDate", "createdAt", "updatedAt") VALUES
  (1, 'Achieve 99.9% Platform Uptime', 'Maintain platform reliability at 99.9% or better throughout Q1', 1, 27, 'onTrack', 0, 1, '2026-01-01T13:03:48.894929', '2026-03-31T18:36:58.634012', '2026-01-05T09:30:22.194738', '2026-03-01T14:20:33.571842'),
  (2, 'Reduce Mean Time to Recovery to Under 15 Minutes', 'Improve incident response to achieve MTTR < 15 min', 2, 15, 'onTrack', 0, 1, '2026-01-01T11:41:21.009955', '2026-03-31T18:48:49.673548', '2026-01-06T10:15:33.482917', '2026-02-28T16:45:22.847391'),
  (3, 'Ship V2 API by End of Q1', 'Deliver the v2 REST API with full backward compatibility', 2, 17, 'onTrack', 0, 1, '2026-01-01T17:38:44.681715', '2026-03-31T17:40:03.373624', '2026-01-07T08:45:44.571839', '2026-03-05T11:30:15.694283'),
  (4, 'Complete AWS Migration for Core Services', 'Migrate remaining on-prem services to AWS EKS', 3, 7, 'onTrack', 0, 1, '2026-01-01T08:07:54.316956', '2026-03-31T17:39:35.732119', '2026-01-08T11:20:11.194738', '2026-02-20T09:15:33.384721'),
  (5, 'Implement Real-Time Data Pipeline', 'Build Kafka-based event streaming for analytics', 3, 29, 'onTrack', 0, 1, '2026-01-01T09:08:17.714506', '2026-03-31T17:59:44.930790', '2026-01-09T09:40:22.847391', '2026-03-01T10:25:44.482917'),
  (6, 'Hire 5 Engineers by End of Q1', 'Fill open engineering positions for platform scaling', 2, 32, 'offTrack', 0, 1, '2026-01-01T16:57:09.593742', '2026-03-31T17:31:03.291221', '2026-01-10T14:30:33.194738', '2026-03-10T08:55:22.571839'),
  (7, 'Launch Product Analytics Dashboard', 'Ship self-serve analytics dashboard for product team', 2, 13, 'onTrack', 0, 1, '2026-01-01T10:01:30.292337', '2026-03-31T17:42:08.228457', '2026-01-11T10:50:44.384721', '2026-02-25T15:40:11.693184'),
  (8, 'Complete Security Audit Remediation', 'Address all P1 and P2 findings from Q4 security audit', 3, 21, 'completed', 0, 1, '2026-01-01T14:19:18.106199', '2026-02-28T18:44:45.887338', '2026-01-12T08:20:15.571839', '2026-02-28T16:30:22.847391');

-- End goals

-- ========================================
-- GOAL_KEY_RESULTS (12 records)
-- ========================================

INSERT INTO "goal_key_results" ("id", "goalId", "title", "description", "unit", "target", "measureType", "currentValue", "created_at", "updated_at") VALUES
  (1, 1, 'Monthly uptime percentage', 'Track platform uptime each month', 'percentage', 99.9, 'percentage', 99.95, '2026-01-05T09:35:22.194738', '2026-03-01T14:25:33.571842'),
  (2, 1, 'Zero P0 incidents lasting over 30 minutes', 'Keep all P0 incidents resolved within 30 min', 'numeric', 0.0, 'numeric', 1.0, '2026-01-05T09:40:22.384721', '2026-03-01T14:30:33.482917'),
  (3, 2, 'Average MTTR in minutes', 'Track average mean time to recovery', 'numeric', 15.0, 'numeric', 18.0, '2026-01-06T10:20:33.482917', '2026-02-28T16:50:22.847391'),
  (4, 3, 'API endpoints migrated to v2', 'Number of endpoints fully migrated', 'numeric', 45.0, 'numeric', 32.0, '2026-01-07T08:50:44.571839', '2026-03-05T11:35:15.694283'),
  (5, 3, 'Integration test coverage', 'Test coverage for v2 API endpoints', 'percentage', 95.0, 'percentage', 82.0, '2026-01-07T08:55:44.571839', '2026-03-05T11:40:15.694283'),
  (6, 4, 'Services migrated to EKS', 'Number of microservices running on AWS EKS', 'numeric', 12.0, 'numeric', 8.0, '2026-01-08T11:25:11.194738', '2026-02-20T09:20:33.384721'),
  (7, 5, 'Events processed per second', 'Kafka pipeline throughput target', 'numeric', 50000.0, 'numeric', 35000.0, '2026-01-09T09:45:22.847391', '2026-03-01T10:30:44.482917'),
  (8, 5, 'End-to-end latency in ms', 'Pipeline latency from ingestion to dashboard', 'numeric', 500.0, 'numeric', 650.0, '2026-01-09T09:50:22.847391', '2026-03-01T10:35:44.482917'),
  (9, 6, 'Engineering hires made', 'Total number of engineering offers accepted', 'numeric', 5.0, 'numeric', 2.0, '2026-01-10T14:35:33.194738', '2026-03-10T09:00:22.571839'),
  (10, 7, 'Dashboard features shipped', 'Number of analytics features live in production', 'numeric', 8.0, 'numeric', 5.0, '2026-01-11T10:55:44.384721', '2026-02-25T15:45:11.693184'),
  (11, 8, 'P1 findings remediated', 'Critical security findings addressed', 'numeric', 6.0, 'numeric', 6.0, '2026-01-12T08:25:15.571839', '2026-02-28T16:35:22.847391'),
  (12, 8, 'P2 findings remediated', 'High security findings addressed', 'numeric', 14.0, 'numeric', 14.0, '2026-01-12T08:30:15.571839', '2026-02-28T16:40:22.847391');

-- End goal_key_results

-- ========================================
-- ONBOARDING_WIZARDS (2 records) - for S2/S6
-- ========================================

INSERT INTO "onboarding_wizards" ("id", "name", "description", "category", "is_active", "is_default", "tasks", "config", "created_by", "created_at", "updated_at", "usage_count") VALUES
  (1, 'Engineering Onboarding', 'Complete onboarding workflow for engineering new hires including dev environment setup, security training, and team introductions', 'welcome', 1, 0, '[{"id": 1, "name": "Complete I-9 Verification", "description": "Verify identity and employment eligibility documents", "taskType": "document", "required": true}, {"id": 2, "name": "Set Up Development Environment", "description": "Install required tools, configure IDE, and clone repositories", "taskType": "setup", "required": true}, {"id": 3, "name": "Review Engineering Handbook", "description": "Read through the engineering team handbook and coding standards", "taskType": "reading", "required": true}, {"id": 4, "name": "Complete Security Training", "description": "Mandatory information security awareness training module", "taskType": "training", "required": true}, {"id": 5, "name": "Schedule Meet-and-Greet with Team", "description": "Set up introductory 1:1 meetings with all team members", "taskType": "social", "required": false}]', '{"department": "Engineering", "durationDays": 30, "assignedWizardOwner": "tina.nguyen@novatech.io"}', 'angela.martinez@novatech.io', '2025-06-15T10:00:11.294738', '2026-02-03T09:00:15.384721', 12),
  (2, 'General Onboarding', 'Standard onboarding workflow for all non-engineering new hires', 'welcome', 1, 1, '[{"id": 1, "name": "Complete I-9 Verification", "description": "Verify identity and employment eligibility documents", "taskType": "document", "required": true}, {"id": 2, "name": "Review Employee Handbook", "description": "Read through the company employee handbook", "taskType": "reading", "required": true}, {"id": 3, "name": "Complete Security Training", "description": "Mandatory information security awareness training module", "taskType": "training", "required": true}, {"id": 4, "name": "Set Up Benefits", "description": "Enroll in health, dental, and vision benefits", "taskType": "setup", "required": true}, {"id": 5, "name": "Meet Your Manager", "description": "Schedule initial 1:1 with your direct manager", "taskType": "social", "required": false}]', '{"department": "General", "durationDays": 14, "assignedWizardOwner": "mark.robinson@novatech.io"}', 'angela.martinez@novatech.io', '2025-06-15T10:05:22.384721', '2025-12-01T14:30:33.571842', 28);

-- End onboarding_wizards

-- ========================================
-- EMPLOYEE_TASKS (10 records) - for S6
-- Priya Sharma (35) and Alan Cooper (36) pending tasks
-- ========================================

INSERT INTO "employee_tasks" ("id", "employee_id", "task_name", "description", "task_type", "status", "priority", "due_date", "assigned_by", "assigned_by_id", "created_at", "updated_at") VALUES
  (1, 35, 'Complete I-9 Verification', 'Verify identity and employment eligibility documents', 'Onboarding', 'open', 'High', '2026-02-10', 'Tina Nguyen', '5', '2026-02-03T09:05:22.384721', '2026-02-03T09:05:22.384721'),
  (2, 35, 'Set Up Development Environment', 'Install required tools, configure IDE, and clone repositories', 'Onboarding', 'open', 'High', '2026-02-07', 'Tina Nguyen', '5', '2026-02-03T09:10:33.482917', '2026-02-03T09:10:33.482917'),
  (3, 35, 'Review Engineering Handbook', 'Read through the engineering team handbook and coding standards', 'Onboarding', 'open', 'Medium', '2026-02-14', 'Tina Nguyen', '5', '2026-02-03T09:15:44.571839', '2026-02-03T09:15:44.571839'),
  (4, 35, 'Complete Security Training', 'Mandatory information security awareness training', 'Onboarding', 'open', 'High', '2026-02-17', 'Tina Nguyen', '5', '2026-02-03T09:20:11.694283', '2026-02-03T09:20:11.694283'),
  (5, 35, 'Schedule Meet-and-Greet with Team', 'Set up introductory 1:1 meetings with all Core Services team members', 'Onboarding', 'open', 'Medium', '2026-02-14', 'Tina Nguyen', '5', '2026-02-03T09:25:22.847391', '2026-02-03T09:25:22.847391'),
  (6, 36, 'Complete I-9 Verification', 'Verify identity and employment eligibility documents', 'Onboarding', 'open', 'High', '2026-02-17', 'Mark Robinson', '6', '2026-02-10T09:05:22.384721', '2026-02-10T09:05:22.384721'),
  (7, 36, 'Set Up Development Environment', 'Install required tools, configure IDE, and clone repositories', 'Onboarding', 'open', 'High', '2026-02-14', 'Mark Robinson', '6', '2026-02-10T09:10:33.482917', '2026-02-10T09:10:33.482917'),
  (8, 36, 'Review Engineering Handbook', 'Read through the engineering team handbook and coding standards', 'Onboarding', 'open', 'Medium', '2026-02-21', 'Mark Robinson', '6', '2026-02-10T09:15:44.571839', '2026-02-10T09:15:44.571839'),
  (9, 36, 'Complete Security Training', 'Mandatory information security awareness training', 'Onboarding', 'open', 'High', '2026-02-24', 'Mark Robinson', '6', '2026-02-10T09:20:11.694283', '2026-02-10T09:20:11.694283'),
  (10, 36, 'Schedule Meet-and-Greet with Team', 'Set up introductory 1:1 meetings with all Core Services team members', 'Onboarding', 'open', 'Medium', '2026-02-21', 'Mark Robinson', '6', '2026-02-10T09:25:22.847391', '2026-02-10T09:25:22.847391');

-- End employee_tasks

-- ========================================
-- CATEGORIES (5 records)
-- ========================================

INSERT INTO "categories" ("id", "category_id", "display_name", "description") VALUES
  (1, 'root', 'Basic Information', 'Core employee identification fields'),
  (2, 'about', 'About', 'Employee bio, superpowers, and social data'),
  (3, 'work', 'Work', 'Job title, department, site, and reporting structure'),
  (4, 'personal', 'Personal', 'Personal details including nationality and pronouns'),
  (5, 'financial', 'Financial', 'Compensation and banking information');

-- End categories

-- ========================================
-- FIELD_METADATA (15 records)
-- ========================================

INSERT INTO "field_metadata" ("id", "field_id", "category_id", "name", "description", "json_path", "type", "type_data", "historical") VALUES
  ('root.firstName', 'root.firstName', 1, 'First Name', 'Employee first name', 'root.firstName', 'text', NULL, 0),
  ('root.surname', 'root.surname', 1, 'Last Name', 'Employee last name', 'root.surname', 'text', NULL, 0),
  ('root.email', 'root.email', 1, 'Email', 'Employee email address', 'root.email', 'text', NULL, 0),
  ('root.displayName', 'root.displayName', 1, 'Display Name', 'Employee display name', 'root.displayName', 'text', NULL, 0),
  ('work.title', 'work.title', 3, 'Job Title', 'Current job title', 'work.title', 'text', NULL, 1),
  ('work.department', 'work.department', 3, 'Department', 'Department name', 'work.department', 'list', '{"listId": "departments"}', 1),
  ('work.site', 'work.site', 3, 'Site', 'Work location', 'work.site', 'list', '{"listId": "sites"}', 1),
  ('work.reportsTo', 'work.reportsTo', 3, 'Reports To', 'Direct manager', 'work.reportsTo', 'employee-reference', NULL, 1),
  ('work.startDate', 'work.startDate', 3, 'Start Date', 'Employment start date', 'work.startDate', 'date', NULL, 0),
  ('about.about', 'about.about', 2, 'About', 'Short biography', 'about.about', 'textarea', NULL, 0),
  ('about.superpowers', 'about.superpowers', 2, 'Superpowers', 'Key skills and strengths', 'about.superpowers', 'tag-list', NULL, 0),
  ('about.hobbies', 'about.hobbies', 2, 'Hobbies', 'Personal hobbies and interests', 'about.hobbies', 'tag-list', NULL, 0),
  ('personal.shortBirthDate', 'personal.shortBirthDate', 4, 'Birth Date', 'Month and day of birth', 'personal.shortBirthDate', 'date', NULL, 0),
  ('personal.nationality', 'personal.nationality', 4, 'Nationality', 'Employee nationality', 'personal.nationality', 'multi-list', '{"listId": "nationalities"}', 0),
  ('personal.pronouns', 'personal.pronouns', 4, 'Pronouns', 'Preferred pronouns', 'personal.pronouns', 'text', NULL, 0);

-- End field_metadata

-- ========================================
-- NAMED_LISTS (6 records)
-- ========================================

INSERT INTO "named_lists" ("id", "list_id", "name", "description") VALUES
  (1, 'departments', 'Departments', 'Company departments'),
  (2, 'sites', 'Sites', 'Office locations'),
  (3, 'employment_types', 'Employment Types', 'Types of employment'),
  (4, 'job_titles', 'Job Titles', 'Standard job titles'),
  (5, 'nationalities', 'Nationalities', 'Employee nationalities'),
  (6, 'currencies', 'Currencies', 'Supported currencies');

-- End named_lists

-- ========================================
-- NAMED_LIST_ITEMS (20 records)
-- ========================================

INSERT INTO "named_list_items" ("id", "item_id", "list_id", "parent_id", "value", "archived", "sort_order") VALUES
  ('dept_001', 'engineering', 1, NULL, 'Engineering', 0, 0),
  ('dept_002', 'product', 1, NULL, 'Product', 0, 1),
  ('dept_003', 'human_resources', 1, NULL, 'Human Resources', 0, 2),
  ('dept_004', 'finance', 1, NULL, 'Finance', 0, 3),
  ('dept_005', 'it', 1, NULL, 'IT', 0, 4),
  ('dept_006', 'sales', 1, NULL, 'Sales', 0, 5),
  ('site_001', 'san_francisco_hq', 2, NULL, 'San Francisco HQ', 0, 0),
  ('site_002', 'new_york_office', 2, NULL, 'New York Office', 0, 1),
  ('site_003', 'austin_office', 2, NULL, 'Austin Office', 0, 2),
  ('empl_001', 'full_time', 3, NULL, 'Full-time', 0, 0),
  ('empl_002', 'part_time', 3, NULL, 'Part-time', 0, 1),
  ('empl_003', 'contract', 3, NULL, 'Contract', 0, 2),
  ('empl_004', 'temporary', 3, NULL, 'Temporary', 0, 3),
  ('title_001', 'software_engineer', 4, NULL, 'Software Engineer', 0, 0),
  ('title_002', 'senior_software_engineer', 4, NULL, 'Senior Software Engineer', 0, 1),
  ('title_003', 'engineering_manager', 4, NULL, 'Engineering Manager', 0, 2),
  ('title_004', 'product_manager', 4, NULL, 'Product Manager', 0, 3),
  ('nat_001', 'american', 5, NULL, 'American', 0, 0),
  ('nat_002', 'indian', 5, NULL, 'Indian', 0, 1),
  ('curr_001', 'usd', 6, NULL, 'USD', 0, 0);

-- End named_list_items

-- ========================================
-- FOLDERS (3 records)
-- ========================================

INSERT INTO "folders" ("id", "name", "folderType", "employeeId", "createdAt", "updatedAt") VALUES
  ('f47ac10b-58cc-4372-a567-0e02b2c3d479', 'HR Documents', 'shared', NULL, '2025-06-01T10:00:11.294738', '2025-06-01T10:00:11.294738'),
  ('a1b2c3d4-e5f6-7890-abcd-ef1234567890', 'Policies', 'shared', NULL, '2025-06-01T10:05:22.384721', '2025-06-01T10:05:22.384721'),
  ('b2c3d4e5-f6a7-8901-bcde-f12345678901', 'Templates', 'shared', NULL, '2025-06-01T10:10:33.482917', '2025-06-01T10:10:33.482917');

-- End folders

-- ========================================
-- DOCUMENTS (5 records)
-- ========================================

INSERT INTO "documents" ("id", "fileId", "folderId", "documentName", "fileName", "mimeType", "sizeBytes", "storageUrl", "employeeId", "uploadedById", "status", "tags", "ownerId", "createdAt", "updatedAt") VALUES
  (1, 1001, 'f47ac10b-58cc-4372-a567-0e02b2c3d479', 'Employee Handbook 2026', 'employee_handbook_2026.pdf', 'application/pdf', 2458624, '/storage/docs/employee_handbook_2026.pdf', NULL, '1', 'active', '["handbook", "policies", "2026"]', 1, '2025-12-15T10:00:11.294738', '2026-01-05T09:30:22.194738'),
  (2, 1002, 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', 'IT Security Policy', 'it_security_policy_v3.pdf', 'application/pdf', 1245184, '/storage/docs/it_security_policy_v3.pdf', NULL, '21', 'active', '["security", "IT", "policy"]', 21, '2025-08-01T10:05:22.384721', '2025-12-01T14:30:33.571842'),
  (3, 1003, 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', 'Benefits Guide 2026', 'benefits_guide_2026.pdf', 'application/pdf', 3145728, '/storage/docs/benefits_guide_2026.pdf', NULL, '1', 'active', '["benefits", "insurance", "2026"]', 1, '2025-12-20T10:10:33.482917', '2026-01-10T08:45:22.847391'),
  (4, 1004, 'b2c3d4e5-f6a7-8901-bcde-f12345678901', 'Onboarding Checklist Template', 'onboarding_checklist_template.docx', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', 524288, '/storage/docs/onboarding_checklist_template.docx', NULL, '5', 'active', '["onboarding", "template", "checklist"]', 5, '2025-07-01T10:15:44.571839', '2025-11-15T11:20:33.694283'),
  (5, 1005, 'a1b2c3d4-e5f6-7890-abcd-ef1234567890', 'Expense Reimbursement Policy', 'expense_policy.pdf', 'application/pdf', 819200, '/storage/docs/expense_policy.pdf', NULL, '9', 'active', '["expense", "finance", "policy"]', 9, '2025-09-01T10:20:11.694283', '2025-12-01T09:40:22.571839');

-- End documents

-- ========================================
-- CUSTOM_TABLES (2 records)
-- ========================================

INSERT INTO "custom_tables" ("id", "category", "name", "description", "created_at", "updated_at") VALUES
  (1, 'custom', 'Emergency Contacts', 'Employee emergency contact information', '2025-06-01T10:00:11.294738', '2025-06-01T10:00:11.294738'),
  (2, 'custom', 'Equipment Assignments', 'Tracking of company equipment assigned to employees', '2025-06-01T10:05:22.384721', '2025-06-01T10:05:22.384721');

-- End custom_tables

-- ========================================
-- CUSTOM_TABLE_COLUMNS (6 records)
-- ========================================

INSERT INTO "custom_table_columns" ("id", "table_id", "name", "description", "mandatory", "type", "type_data", "created_at", "updated_at") VALUES
  (1, 1, 'Contact Name', 'Name of emergency contact', 1, 'text', NULL, '2025-06-01T10:10:33.482917', '2025-06-01T10:10:33.482917'),
  (2, 1, 'Relationship', 'Relationship to employee', 1, 'text', NULL, '2025-06-01T10:15:44.571839', '2025-06-01T10:15:44.571839'),
  (3, 1, 'Phone Number', 'Emergency contact phone number', 1, 'text', NULL, '2025-06-01T10:20:11.694283', '2025-06-01T10:20:11.694283'),
  (4, 2, 'Equipment Type', 'Type of equipment assigned', 1, 'list', '{"options": ["Laptop", "Monitor", "Phone", "Keyboard", "Mouse", "Headset"]}', '2025-06-01T10:25:22.847391', '2025-06-01T10:25:22.847391'),
  (5, 2, 'Serial Number', 'Equipment serial number', 0, 'text', NULL, '2025-06-01T10:30:15.194738', '2025-06-01T10:30:15.194738'),
  (6, 2, 'Date Assigned', 'Date equipment was assigned', 1, 'date', NULL, '2025-06-01T10:35:22.384721', '2025-06-01T10:35:22.384721');

-- End custom_table_columns

-- ========================================
-- WORKSPACE_TYPES (3 records)
-- ========================================

INSERT INTO "workspace_types" ("id", "name", "work_type", "created_at", "updated_at") VALUES
  (1, 'In Office', 'on_site', '2025-06-01T08:00:11.294738', '2025-06-01T08:00:11.294738'),
  (2, 'Remote', 'remote', '2025-06-01T08:05:22.384721', '2025-06-01T08:05:22.384721'),
  (3, 'Hybrid', 'hybrid', '2025-06-01T08:10:33.482917', '2025-06-01T08:10:33.482917');

-- End workspace_types

COMMIT;


-- ============================================
-- End of Seed Data
-- ============================================


-- ============================================
-- End of Seed Data
-- ============================================
