# Import report — hibob

Written by `gymctl import-mcp`. It records what was read, what was decided automatically and what a person
decided in `import.json` / `tools/handlers.py`. Re-running the import rewrites this file.

## Summary

- Tools: **129**
- Tables: **46**
- Seed databases: **1** (`db_1774019950537_38xksj42f`)
- Bound handler: **129**
- Unresolved: **0**
- Tool tests on the default database: **580 passed, 0 failed, 0 skipped** (580 cases)

## Corrected parameter rules

From `import.json` → `input_corrections`. Everything else about the tools' parameters is as published.

| Tool | Parameter | Published rule | Rule in this gym | Why |
|---|---|---|---|---|
| `update_key_results_progress` | `keyResults[].currentValue` | type: `"string"`; enum: `["number", "boolean", "string"]` | type: `["number", "string", "boolean"]`; no enum | The published rule accepts only the three words "number", "boolean" and "string" - the names of the kinds of value - so no real progress value could be sent. A number, a text or true/false is accepted instead. |
| `read_job_ads_by_id` | `id` | format: `"uuid"` | no format | The published rule asks for a UUID, while the description's own example is "job-123". Job ad IDs here have that second form (job-<position ID>), so the UUID rule is removed. |

## Seed databases

| Id | Name | Exported | Latest record | Rows | Tables |
|---|---|---|---|---:|---:|
| `db_1774019950537_38xksj42f` | safa-hibob-03-20 | 2026-03-20 15:19:24 | 2026-03-12 10:30:22 | 798 | 46 |

## Table layout (inferred)

`i` whole number, `n` number, `b` true/false, `ts` time stamp, `d` date, `j` JSON, `→` reference, `!` unique, `++` numbered automatically.

```
service_users [8] pk=id :: id:i, token, name, description
permission_groups [4] pk=id :: id:i, name, description, access_for_everyone:i, access_condition:j
permissions [37] pk=id :: id:i, category, can_view:b, can_edit:b, can_view_history:b
group_permissions [63] pk=group_id,permission_id :: group_id:i→permission_groups, permission_id:i→permissions
group_service_users [8] pk=group_id,service_user_id :: group_id:i→permission_groups, service_user_id:i→service_users
sites [3] pk=id :: id:i, name, address, city, country, timezone, created_at:ts, updated_at:ts
people [41] pk=id :: id:i, first_name, surname, email!, display_name, lifecycle:j, created_at:ts, updated_at:ts
cost_centers [6] pk=id :: id:i, name, code, description, manager_id:i→people, parent_id, created_at:ts, updated_at:ts
roots [41] pk=id :: id:i, person_id:i→people, display_name, avatar_url, company_id:i, data
abouts [41] pk=id :: id:i, person_id:i→people, about, avatar, superpowers:j, hobbies:j, food_preferences, social_data:j
personal [41] pk=id :: id:i, person_id:i→people, honorific, short_birth_date, nationality:j, pronouns
access_names [6] pk=id :: id:i, person_id:i→people, group_id:i→permission_groups
job_family_groups [2] pk=id :: id:i, name, description, created_at:ts, updated_at:ts
job_families [4] pk=id :: id:i, name, description, created_at:ts, updated_at:ts, group_id:i→job_family_groups
job_roles [6] pk=id :: id:i, name, description, created_at:ts, updated_at:ts, family_id:i→job_families
job_profiles [10] pk=id :: id:i, title, description, code, status, created_at:ts, updated_at:ts, role_id:i→job_roles, family_id:i→job_families, family_group_id:i→job_family_groups
jobs [6] pk=id :: id:i, name, description, family, level, createdAt:ts, modificationDate:ts
works [60] pk=id :: id:i, person_id:i→people, job_profile_id:i→job_profiles, is_current:b, soft_delete:i, title, department, site, site_id:i→sites, start_date:d, effective_date:d, end_effective_date:d, is_manager:b, reports_to_id_in_company:i, reports_to:j, employee_id_in_company:i, direct_reports:i, created_at:ts, updated_at:ts
position_budgets [5] pk=id :: id:i, cost_center_id:i→cost_centers, expectedBaseSalaryCurrencyValue:n, totalPositionCostCurrencyValue:n, salaryPayPeriod, currency, created_at:ts, updated_at:ts
positions [10] pk=id :: id:i, name, description, job:i→jobs, jobProfile:i→job_profiles, department:i→works, site:i→sites, employmentType, status, effectiveDate:d, expectedStartDate:d, positionType, reason, recruitmentStatus, filledBy:i→people, hasOpenRequests:b, fte:n, isActive:b, createdAt:ts, modificationDate:ts, budget:i→position_budgets
position_openings [5] pk=id :: id:i, positionId:i→positions, filledBy:i→people, positionOpeningName, status, expectedStartDate:d, actualStartDate:d, recruitmentStatus, createdAt:ts, updatedAt:ts
employment_history [50] pk=id :: id:i, employee_id:i→people, is_current:b, can_be_deleted:b, employment_type, contract_type, employment_status, contract, salary_pay_type, flsa_code, weekly_hours:n, fte:n, effective_date:d, creation_date:ts, soft_delete:i, created_at:ts, updated_at:ts
lifecycle_history [30] pk=id :: id:i, employee_id:i→people, lifecycle_status, employee_status, lifecycle_reason_type, work_change_type, is_current:b, effective_date:d, creation_date:ts
salary_history [50] pk=id :: id:i, employee_id:i→people, is_current:b, can_be_deleted:b, base_salary:i, currency, pay_frequency, pay_period, effective_date:d, creation_date:ts, soft_delete:i
bank_accounts [41] pk=id :: id:i, employee_id:i→people, bank_name, account_number, branch_address, routing_number, bank_account_type, account_holder_name, account_nick_name, amount:n, allocation, soft_delete:i
actual_payments [10] pk=id :: id:i, employee_id:i→people, payment_amount:n, currency, payment_type, payment_method, payment_date:d, pay_period_start:d, pay_period_end:d, payment_reference, status, created_at:ts, updated_at:ts
policy_types [4] pk=id :: id:i, name, description, unit, visibility, custom_name, created_date:ts, updated_date:ts
policies [4] pk=id :: id:i, name, policy_type_id:i→policy_types, description, accrual_rate:n, accrual_period, max_balance:n, carryover_limit:n, yos_increase:j, is_active:b, created_date:ts, updated_date:ts
reason_codes [4] pk=id :: id:i, policy_type_id:i→policy_types, code, description, is_active:b, created_date:ts
timeoff_requests [6] pk=id :: id:i, person_id:i→people, policy_type_id:i→policy_types, request_range_type, start_date:ts, end_date:ts, days_requested:n, portion, status, reason, reason_code_id:i→reason_codes, approved_by, approved_date:ts, created_date:ts, updated_date:ts, submitted_date:ts
timeoff_balances [82] pk=id :: id:i, person_id:i→people, policy_type_id:i→policy_types, year:i, accrued:n, used:n, adjusted:n, balance:n, created_date:ts, updated_date:ts
training_records [10] pk=id :: id:i, employee_id:i→people, training_name, training_description, training_value:n, training_currency, training_frequency, status, start_date:d, end_date:d, soft_delete:i
goal_types [3] pk=id :: id:i, name, category, order:i, hierarchyLevel:i, createdAt:ts, updatedAt:ts
goals [8] pk=id :: id:i, title, description, typeId:i→goal_types, owner:i→people, status, isPrivate:b, isActive:b, startDate:ts, dueDate:ts, createdAt:ts, updatedAt:ts
goal_key_results [12] pk=id :: id:i, goalId:i→goals, title, description, unit, target:n, measureType, currentValue:n, created_at:ts, updated_at:ts
onboarding_wizards [2] pk=id :: id:i, name, description, category, is_active:b, is_default:b, tasks:j, config:j, created_by, created_at:ts, updated_at:ts, usage_count:i
employee_tasks [10] pk=id :: id:i, employee_id:i→people, task_name, description, task_type, status, priority, due_date:d, assigned_by, assigned_by_id, created_at:ts, updated_at:ts
categories [5] pk=id :: id:i, category_id, display_name, description
field_metadata [15] pk=id :: id, field_id, category_id:i→categories, name, description, json_path, type, type_data:j, historical:b
named_lists [6] pk=id :: id:i, list_id, name, description
named_list_items [20] pk=id :: id, item_id, list_id:i→named_lists, parent_id→named_list_items, value, archived:b, sort_order:i
folders [3] pk=id :: id, name, folderType, employeeId, createdAt:ts, updatedAt:ts
documents [5] pk=id :: id:i, fileId:i, folderId→folders, documentName, fileName, mimeType, sizeBytes:i, storageUrl, employeeId, uploadedById, status, tags:j, ownerId:i→people, createdAt:ts, updatedAt:ts
custom_tables [2] pk=id :: id:i, category, name, description, created_at:ts, updated_at:ts
custom_table_columns [6] pk=id :: id:i, table_id:i→custom_tables, name, description, mandatory:i, type, type_data:j, created_at:ts, updated_at:ts
workspace_types [3] pk=id :: id:i, name, work_type, created_at:ts, updated_at:ts
```

Overrides from `import.json` → `schema`:

```json
{
  "extra_sql": "CREATE TABLE entry_details (\n  table_name TEXT NOT NULL,\n  entry_id TEXT NOT NULL,\n  details JSON,\n  updated_at TIMESTAMP,\n  PRIMARY KEY (table_name, entry_id)\n);\nCREATE TABLE timeoff_adjustments (\n  id INTEGER PRIMARY KEY,\n  person_id INTEGER NOT NULL REFERENCES people(id),\n  policy_type_id INTEGER NOT NULL REFERENCES policy_types(id),\n  adjustment_type TEXT NOT NULL,\n  amount REAL NOT NULL,\n  effective_date DATE,\n  reason TEXT,\n  created_by TEXT,\n  created_date TIMESTAMP\n);\nCREATE TABLE attendance_entries (\n  id INTEGER PRIMARY KEY,\n  employee_id INTEGER NOT NULL REFERENCES people(id),\n  clock_in TIMESTAMP,\n  clock_out TIMESTAMP,\n  entry_type TEXT,\n  import_method TEXT,\n  status TEXT,\n  imported_by TEXT,\n  created_at TIMESTAMP\n);\nCREATE TABLE report_runs (\n  id INTEGER PRIMARY KEY,\n  report_id INTEGER NOT NULL,\n  report_name TEXT,\n  file_name TEXT,\n  format TEXT,\n  status TEXT,\n  include_info BOOLEAN,\n  locale TEXT,\n  human_readable TEXT,\n  row_count INTEGER,\n  content JSON,\n  requested_by TEXT,\n  created_at TIMESTAMP,\n  completed_at TIMESTAMP\n);\nINSERT INTO folders (id, name, folderType, employeeId, createdAt, updatedAt) VALUES ('c3d4e5f6-a7b8-9012-cdef-123456789012', 'Custom Documents', 'custom', NULL, '2025-06-01T10:15:00', '2025-06-01T10:15:00');\nCREATE TABLE equity_grants (\n  id INTEGER PRIMARY KEY,\n  employee_id INTEGER NOT NULL REFERENCES people(id),\n  effective_date DATE,\n  quantity REAL,\n  equity_type TEXT,\n  grant_type TEXT,\n  grant_number TEXT,\n  grant_date DATE,\n  grant_status TEXT,\n  exercise_price_value REAL,\n  exercise_price_currency TEXT,\n  vesting_commencement_date DATE,\n  vesting_term TEXT,\n  vesting_schedule INTEGER,\n  vested_quantity REAL,\n  option_expiration DATE,\n  reason TEXT,\n  consent_number TEXT,\n  custom_columns JSON,\n  can_be_deleted BOOLEAN,\n  soft_delete INTEGER,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\nCREATE TABLE variable_payments (\n  id INTEGER PRIMARY KEY,\n  employee_id INTEGER NOT NULL REFERENCES people(id),\n  effective_date DATE,\n  amount_value REAL,\n  amount_currency TEXT,\n  variable_type TEXT,\n  payment_period TEXT,\n  company_percent REAL,\n  department_percent REAL,\n  individual_percent REAL,\n  reason TEXT,\n  can_be_deleted BOOLEAN,\n  soft_delete INTEGER,\n  changed_by TEXT,\n  created_at TIMESTAMP\n);\nCREATE TABLE custom_table_entries (\n  id INTEGER PRIMARY KEY,\n  table_id INTEGER NOT NULL REFERENCES custom_tables(id),\n  employee_id INTEGER NOT NULL REFERENCES people(id),\n  column_data JSON,\n  changed_by TEXT,\n  soft_delete INTEGER,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\nCREATE TABLE bank_account_details (\n  bank_account_id INTEGER PRIMARY KEY REFERENCES bank_accounts(id),\n  bic_or_swift TEXT,\n  iban TEXT,\n  use_for_bonus BOOLEAN,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n",
  "no_fk": [
    "field_metadata.field_id",
    "field_metadata.json_path"
  ],
  "fks": {
    "job_families.group_id": "job_family_groups.id",
    "job_profiles.family_group_id": "job_family_groups.id",
    "goals.typeId": "goal_types.id",
    "positions.department": "works.id",
    "named_list_items.parent_id": "named_list_items.id"
  },
  "tables": {
    "bank_accounts": {
      "columns": {
        "amount": {
          "type": "REAL"
        }
      }
    }
  }
}
```

## Tools

| Tool | How | What it does |
|---|---|---|
| `add_item_to_list` | handler | handler add_item_to_list |
| `add_reason_codes` | handler | handler add_reason_codes |
| `cancel_position` | handler | handler cancel_position |
| `cancel_timeoff_request` | handler | handler cancel_timeoff_request |
| `complete_task` | handler | handler complete_task |
| `create_balance_adjustment` | handler | handler create_balance_adjustment |
| `create_custom_table_entry` | handler | handler create_custom_table_entry |
| `create_employee_bank_account` | handler | handler create_employee_bank_account |
| `create_employee_employment_entry` | handler | handler create_employee_employment_entry |
| `create_employee_equity_grant` | handler | handler create_employee_equity_grant |
| `create_employee_salary_entry` | handler | handler create_employee_salary_entry |
| `create_employee_training_record` | handler | handler create_employee_training_record |
| `create_employee_variable_payment` | handler | handler create_employee_variable_payment |
| `create_employee_work_entry` | handler | handler create_employee_work_entry |
| `create_goals` | handler | handler create_goals |
| `create_key_results` | handler | handler create_key_results |
| `create_new_field` | handler | handler create_new_field |
| `create_person` | handler | handler create_person |
| `create_position_budget` | handler | handler create_position_budget |
| `create_position_openings` | handler | handler create_position_openings |
| `create_positions` | handler | handler create_positions |
| `delete_confidential_document` | handler | handler delete_confidential_document |
| `delete_custom_document` | handler | handler delete_custom_document |
| `delete_custom_table_entry` | handler | handler delete_custom_table_entry |
| `delete_employee_bank_account` | handler | handler delete_employee_bank_account |
| `delete_employee_employment_entry` | handler | handler delete_employee_employment_entry |
| `delete_employee_equity_grant` | handler | handler delete_employee_equity_grant |
| `delete_employee_salary_entry` | handler | handler delete_employee_salary_entry |
| `delete_employee_training_record` | handler | handler delete_employee_training_record |
| `delete_employee_variable_payment` | handler | handler delete_employee_variable_payment |
| `delete_employee_work_entry` | handler | handler delete_employee_work_entry |
| `delete_existing_field` | handler | handler delete_existing_field |
| `delete_goal` | handler | handler delete_goal |
| `delete_key_result` | handler | handler delete_key_result |
| `delete_list_item` | handler | handler delete_list_item |
| `delete_position_opening` | handler | handler delete_position_opening |
| `delete_shared_document` | handler | handler delete_shared_document |
| `download_report_by_id` | handler | handler download_report_by_id |
| `download_report_by_name` | handler | handler download_report_by_name |
| `generate_company_report_async` | handler | handler generate_company_report_async |
| `get_all_company_fields` | handler | handler get_all_company_fields |
| `get_all_company_lists` | handler | handler get_all_company_lists |
| `get_all_job_families` | handler | handler get_all_job_families |
| `get_all_job_family_groups` | handler | handler get_all_job_family_groups |
| `get_all_job_roles` | handler | handler get_all_job_roles |
| `get_all_position_budget_fields` | handler | handler get_all_position_budget_fields |
| `get_all_position_openings_fields` | handler | handler get_all_position_openings_fields |
| `get_all_positions_fields` | handler | handler get_all_positions_fields |
| `get_avatar_by_email` | handler | handler get_avatar_by_email |
| `get_avatar_by_id` | handler | handler get_avatar_by_id |
| `get_balance` | handler | handler get_balance |
| `get_bulk_employment_history` | handler | handler get_bulk_employment_history |
| `get_bulk_lifecycle_history` | handler | handler get_bulk_lifecycle_history |
| `get_bulk_payroll_history` | handler | handler get_bulk_payroll_history |
| `get_bulk_people_work` | handler | handler get_bulk_people_work |
| `get_company_list_by_name` | handler | handler get_company_list_by_name |
| `get_custom_table_metadata` | handler | handler get_custom_table_metadata |
| `get_custom_tables_metadata` | handler | handler get_custom_tables_metadata |
| `get_docs_folders_metadata` | handler | handler get_docs_folders_metadata |
| `get_docs_for_employee` | handler | handler get_docs_for_employee |
| `get_employee_bank_accounts` | handler | handler get_employee_bank_accounts |
| `get_employee_custom_table_entries` | handler | handler get_employee_custom_table_entries |
| `get_employee_employment_history` | handler | handler get_employee_employment_history |
| `get_employee_equity_grants` | handler | handler get_employee_equity_grants |
| `get_employee_lifecycle_history` | handler | handler get_employee_lifecycle_history |
| `get_employee_payroll_history` | handler | handler get_employee_payroll_history |
| `get_employee_training_records` | handler | handler get_employee_training_records |
| `get_employee_variable_payments` | handler | handler get_employee_variable_payments |
| `get_employee_work_history` | handler | handler get_employee_work_history |
| `get_goal_type_metadata` | handler | handler get_goal_type_metadata |
| `get_goals_metadata` | handler | handler get_goals_metadata |
| `get_job_families_metadata` | handler | handler get_job_families_metadata |
| `get_job_family_groups_metadata` | handler | handler get_job_family_groups_metadata |
| `get_job_profiles_metadata` | handler | handler get_job_profiles_metadata |
| `get_job_roles_metadata` | handler | handler get_job_roles_metadata |
| `get_key_results_metadata` | handler | handler get_key_results_metadata |
| `get_onboarding_wizards` | handler | handler get_onboarding_wizards |
| `get_out_today` | handler | handler get_out_today |
| `get_payroll_history` | handler | handler get_payroll_history |
| `get_policies` | handler | handler get_policies |
| `get_policy_names` | handler | handler get_policy_names |
| `get_policy_type_details` | handler | handler get_policy_type_details |
| `get_policy_type_names` | handler | handler get_policy_type_names |
| `get_profiles` | handler | handler get_profiles |
| `get_reason_codes` | handler | handler get_reason_codes |
| `get_request_changes` | handler | handler get_request_changes |
| `get_timeoff_request` | handler | handler get_timeoff_request |
| `get_whosout` | handler | handler get_whosout |
| `import_attendance_data` | handler | handler import_attendance_data |
| `invite_employee` | handler | handler invite_employee |
| `people_search` | handler | handler people_search |
| `read_all_active_job_ads` | handler | handler read_all_active_job_ads |
| `read_all_open_tasks` | handler | handler read_all_open_tasks |
| `read_by_identifier` | handler | handler read_by_identifier |
| `read_company_job_profiles` | handler | handler read_company_job_profiles |
| `read_company_positions` | handler | handler read_company_positions |
| `read_company_reports` | handler | handler read_company_reports |
| `read_job_ads_by_id` | handler | handler read_job_ads_by_id |
| `read_position_budgets` | handler | handler read_position_budgets |
| `read_position_openings` | handler | handler read_position_openings |
| `read_tasks_for_employee` | handler | handler read_tasks_for_employee |
| `search_actual_payments` | handler | handler search_actual_payments |
| `search_goal_types` | handler | handler search_goal_types |
| `search_goals` | handler | handler search_goals |
| `search_key_results` | handler | handler search_key_results |
| `set_start_date` | handler | handler set_start_date |
| `submit_timeoff_request` | handler | handler submit_timeoff_request |
| `terminate_employee` | handler | handler terminate_employee |
| `uninvite_employee` | handler | handler uninvite_employee |
| `update_by_identifier` | handler | handler update_by_identifier |
| `update_custom_table_entry` | handler | handler update_custom_table_entry |
| `update_employee_bank_account` | handler | handler update_employee_bank_account |
| `update_employee_email` | handler | handler update_employee_email |
| `update_employee_employment_entry` | handler | handler update_employee_employment_entry |
| `update_employee_equity_grant` | handler | handler update_employee_equity_grant |
| `update_employee_work_entry` | handler | handler update_employee_work_entry |
| `update_existing_field` | handler | handler update_existing_field |
| `update_goal` | handler | handler update_goal |
| `update_goal_status` | handler | handler update_goal_status |
| `update_key_results_details` | handler | handler update_key_results_details |
| `update_key_results_progress` | handler | handler update_key_results_progress |
| `update_list_item` | handler | handler update_list_item |
| `update_position` | handler | handler update_position |
| `update_position_budget` | handler | handler update_position_budget |
| `update_position_opening` | handler | handler update_position_opening |
| `upload_avatar_by_url` | handler | handler upload_avatar_by_url |
| `upload_confidential_document` | handler | handler upload_confidential_document |
| `upload_custom_document` | handler | handler upload_custom_document |
| `upload_shared_document` | handler | handler upload_shared_document |
