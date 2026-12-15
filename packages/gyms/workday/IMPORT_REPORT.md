# Import report — workday

Written by `gymctl import-mcp`. It records what was read, what was decided automatically and what a person
decided in `import.json` / `tools/handlers.py`. Re-running the import rewrites this file.

## Summary

- Tools: **85**
- Tables: **135**
- Seed databases: **1** (`db_1772163273743_6w9st8dgs`)
- Bound handler: **85**
- Unresolved: **0**
- Tool tests on the default database: **303 passed, 0 failed, 0 skipped** (303 cases)

## Corrected parameter rules

From `import.json` → `input_corrections`. Everything else about the tools' parameters is as published.

| Tool | Parameter | Published rule | Rule in this gym | Why |
|---|---|---|---|---|
| `get_time_clock_event_by_id` | `ID` | pattern: `"^[0-9a-f]{32}$"` | pattern: `"^\\S+$"` | Most time clock events in the data have IDs such as tce_001_20240115_in, which the published 32-hex pattern rejects, so they could not be read. Any ID without spaces is accepted, as update_time_clock_event already does. |

## Seed databases

| Id | Name | Exported | Latest record | Rows | Tables |
|---|---|---|---|---:|---:|
| `db_1772163273743_6w9st8dgs` | nafees-workday-internal-26-2 | 2026-02-27 03:34:40 | 2026-01-15 17:35:00 | 1,947 | 135 |

## Table layout (inferred)

`i` whole number, `n` number, `b` true/false, `ts` time stamp, `d` date, `j` JSON, `→` reference, `!` unique, `++` numbered automatically.

```
organizations [6] pk=organization_id :: organization_id, organization_name, organization_type, parent_organization_id→organizations, organization_code, organization_status, organization_manager_id, effective_start_date:ts, effective_end_date, deleted_at:ts, created_at:ts, updated_at:ts
job_profiles [5] pk=job_profile_id :: job_profile_id, job_family, job_level, job_title, job_description, minimum_requirements, preferred_qualifications, career_stream, created_at:ts, updated_at:ts
pay_groups [3] pk=pay_group_id :: pay_group_id, pay_group_name, pay_frequency, organization_id→organizations, description, created_at:ts, updated_at:ts
minimum_wage_country_regions [6] pk=id :: id, descriptor, country_code, created_at:ts, updated_at:ts
minimum_wage_tax_authorities [6] pk=id :: id, descriptor, tax_authority_type, payroll_authority_tax_code, country_region_id→minimum_wage_country_regions, created_at:ts, updated_at:ts
minimum_wage_instances [6] pk=id :: id, tax_authority_id→minimum_wage_tax_authorities, effective_date:ts, rate:n, jira_id, created_at:ts, updated_at:ts
minimum_wage_countries [2] pk=id :: id, descriptor, country_code, created_at:ts, updated_at:ts
positions [6] pk=position_id :: position_id, position_title, job_profile_id→job_profiles, position_status, organization_id→organizations, fte:n, scheduled_hours_per_week:n, pay_group_id→pay_groups, created_at:ts, updated_at:ts
workers [12] pk=worker_id :: worker_id, person_id, worker_status, worker_type, hire_date:ts, termination_date:ts, deleted_at:ts, active:b, created_at:ts, updated_at:ts
worker_personal_info [6] pk=personal_info_id :: personal_info_id:i, worker_id→workers, first_name, middle_name, last_name, preferred_name, date_of_birth:ts, email_address, phone_number, address_line1, address_line2, city, state, postal_code, country, emergency_contact_name, emergency_contact_phone, created_at:ts, updated_at:ts
worker_work_contact_info [5] pk=work_contact_info_id :: work_contact_info_id:i, worker_id→workers, work_email, work_phone, work_address_text, work_location_id→locations, created_at:ts, updated_at:ts
worker_position_assignments [8] pk=assignment_id :: assignment_id:i, worker_id→workers, position_id→positions, organization_id→organizations, assignment_type, assignment_status, start_date:ts, end_date:ts, percent_of_position:n, salary_amount:n, currency_code, created_at:ts, updated_at:ts
worker_organizations [6] pk=id :: id, worker_id→workers, org_id→organizations, role, active:b, deleted_at:ts, created_at:ts, updated_at:ts
users [7] pk=user_id :: user_id:i, email, full_name, static_token, role, status, worker_id→workers, organization_id→organizations, is_global_admin:b, created_at:ts, updated_at:ts
security_policies [89] pk=policy_id :: policy_id:i, policy_name, policy_type, policy_description, resource_type, created_at:ts, updated_at:ts
user_security_policies [301] pk=user_policy_id :: user_policy_id:i, user_id:i→users, policy_id:i→security_policies, granted_at:ts, granted_by:i→users, expires_at:ts, created_at:ts, updated_at:ts
absence_plans [5] pk=plan_id :: plan_id, plan_name, plan_type, organization_id→organizations, description, is_active:b, created_at:ts, updated_at:ts
leave_types [7] pk=leave_type_id :: leave_type_id, leave_type_name, absence_plan_id→absence_plans, description, created_at:ts, updated_at:ts
time_units [3] pk=unit_id :: unit_id, unit_name, unit_type, description, conversion_factor:n, created_at:ts, updated_at:ts
absence_categories [5] pk=category_id :: category_id, category_name, category_type, description, is_paid:b, created_at:ts, updated_at:ts
absence_tables [3] pk=table_id :: table_id, table_name, organization_id→organizations, description, is_active:b, created_at:ts, updated_at:ts
absence_balances [6] pk=balance_id :: balance_id, worker_id→workers, absence_plan_id→absence_plans, leave_type_id→leave_types, balance_amount:n, effective_date:ts, expiration_date:ts, created_at:ts, updated_at:ts
time_off_requests [5] pk=request_id :: request_id, worker_id→workers, leave_type_id→leave_types, start_date:ts, end_date:ts, status, approved_by:i→users, rejected_by, requested_at:ts, approved_at:ts, rejection_reason, comments, created_at:ts, updated_at:ts
suppliers [5] pk=supplier_id :: supplier_id, supplier_name, supplier_code, tax_id, contact_name, contact_email, contact_phone, address_line1, address_line2, city, state, postal_code, country, is_active:b, created_at:ts, updated_at:ts
supplier_invoices [5] pk=invoice_id :: invoice_id, supplier_id→suppliers, invoice_number, invoice_date:ts, due_date:ts, amount:n, currency_code, status, approved_by:i→users, paid_date:ts, payment_reference, notes, created_at:ts, updated_at:ts
supplier_invoice_lines [10] pk=line_id :: line_id, invoice_id→supplier_invoices, item_description, quantity:i, unit_price:n, line_amount:n, line_order:i, created_at:ts, updated_at:ts
supplier_invoice_attachments [5] pk=attachment_id :: attachment_id, invoice_id→supplier_invoices, file_name, file_path, file_size:i, file_type, uploaded_at:ts, created_at:ts, updated_at:ts
supplier_invoice_requests [5] pk=request_id :: request_id, request_number, company_id→organizations, supplier_id→suppliers, currency_id, requester_id→workers, invoice_date:ts, due_date:ts, invoice_received_date:ts, suppliers_invoice_number, reference_number, control_total_amount:n, tax_amount:n, freight_amount:n, memo, internal_memo, status, payment_terms_id, reference_type_id, statutory_invoice_type_id, handling_code_id, ship_to_address_id, remit_to_connection_id, created_at:ts, updated_at:ts
supplier_invoice_request_lines [8] pk=line_id :: line_id, request_id→supplier_invoice_requests, split_by_id, spend_category_id, unit_of_measure_id, item_id, line_order:i, line_order_text, memo, internal_memo, item_description, quantity:i, unit_cost:n, extended_amount:n, tax_amount:n, billable:b, service_line:i, created_at:ts, updated_at:ts
supplier_invoice_request_attachments [6] pk=attachment_id :: attachment_id, request_id→supplier_invoice_requests, file_name, file_path, file_size:i, file_type, uploaded_at:ts, created_at:ts, updated_at:ts
business_process_events [8] pk=event_id :: event_id, process_type→process_type_definitions, status, initiated_by→workers, initiated_at:ts, completed_at:ts, created_at:ts, updated_at:ts
event_steps [14] pk=step_id :: step_id, event_id→business_process_events, step_type→step_type_definitions, step_order:i, status, assigned_to→workers, due_date:ts, completed_at:ts, delayed_date:ts, comments:j, created_at:ts, updated_at:ts
reference_id_mappings [558] pk=reference_code :: wid, reference_code, descriptor, entity_type, created_at:ts, updated_at:ts
step_types [5] pk=step_type_id :: step_type_id, step_type_name→step_type_definitions, description, created_at:ts, updated_at:ts
step_statuses [6] pk=status_id :: status_id, status_name, description, created_at:ts, updated_at:ts
business_process_types [8] pk=process_type_id :: process_type_id, process_type_name, description, created_at:ts, updated_at:ts
process_type_definitions [7] pk=process_type :: process_type, display_name, description, typical_duration_days:i, created_at:ts, updated_at:ts
step_type_definitions [5] pk=step_type :: step_type, display_name, description, typical_duration_hours:i, requires_input:b, created_at:ts, updated_at:ts
system_users [4] pk=user_id :: user_id, user_name, user_type, description, created_at:ts, updated_at:ts
questionnaires [12] pk=questionnaire_id :: questionnaire_id, step_id→event_steps, question_text, response_text, responded_at:ts, created_at:ts, updated_at:ts
academic_units [5] pk=academic_unit_id :: academic_unit_id, academic_unit_name, academic_unit_type, parent_academic_unit_id→academic_units, organization_id→organizations, academic_unit_code, effective_start_date:ts, effective_end_date, created_at:ts, updated_at:ts
academic_appointments [5] pk=appointment_id :: appointment_id, worker_id→workers, academic_unit_id→academic_units, appointment_type, appointment_start_date:ts, appointment_end_date:ts, primary_appointment:i, fte:n, salary_amount:n, currency_code, funding_source, created_at:ts, updated_at:ts
compensation_plans [5] pk=plan_id :: plan_id, plan_name, plan_type, effective_date:ts, description, created_at:ts, updated_at:ts
scorecard_results [10] pk=scorecard_id :: scorecard_id, worker_id, template_scorecard_id, period_start_date:ts, period_end_date:ts, total_score:n, status, reviewer_id:i→users, approver_id:i→users, approved_at:ts, created_at:ts, updated_at:ts
scorecard_scores [29] pk=score_id :: score_id, scorecard_id→scorecard_results, metric_name, score_value:n, max_score:n, weight:n, comments, created_at:ts, updated_at:ts
goals [3] pk=goal_id :: goal_id, goal_name, description, created_at:ts, updated_at:ts
eligibility_rules [2] pk=eligibility_rule_id :: eligibility_rule_id, worker_id→workers, rule_type, rule_name, description, created_at:ts, updated_at:ts
scorecard_goals_results [2] pk=goals_result_id :: goals_result_id, scorecard_id→scorecard_results, result_type, weighted_funding_percent:n, eligibility_rule_id→eligibility_rules, created_at:ts, updated_at:ts
scorecard_goal_scores [6] pk=perf_score_id :: perf_score_id, goals_result_id→scorecard_goals_results, goal_id→goals, achievement:n, goal_weight:n, created_at:ts, updated_at:ts
countries [20] pk=country_id :: country_id, country_code, alpha3_code, country_name, enabled_for_address_lookup:b, created_at:ts, updated_at:ts
address_component_types [8] pk=type_id :: type_id, type_code, descriptor, created_at:ts, updated_at:ts
address_components [31] pk=component_id :: component_id, country_id→countries, component_name, component_type, address_configuration_format, web_service_alias, is_required:b, component_order:i, component_data_type, created_at:ts, updated_at:ts
name_component_types [4] pk=type_id :: type_id, type_code, descriptor, created_at:ts, updated_at:ts
name_components [18] pk=component_id :: component_id, country_id→countries, component_name, component_type, name_configuration_format, web_service_alias, component_order:i, is_required:b, show_display_only_on_preferred:i, label, max_length:i, created_at:ts, updated_at:ts
expense_entries [22] pk=entry_id :: entry_id, worker_id→workers, transaction_date:ts, amount:n, currency_code, expense_type, description, status, created_at:ts, updated_at:ts
expense_attachments [13] pk=attachment_id :: attachment_id, entry_id→expense_entries, file_name, file_path, file_size:i, file_type, uploaded_at:ts, created_at:ts, updated_at:ts
expense_reports [6] pk=report_id :: report_id, worker_id→workers, report_name, total_amount:n, currency_code, status, approver_id:i→users, submitted_at:ts, approved_at:ts, created_at:ts, updated_at:ts
expense_report_lines [18] pk=line_id :: line_id, report_id→expense_reports, entry_id→expense_entries, line_amount:n, line_order:i, created_at:ts, updated_at:ts
home_contact_information_changes [8] pk=change_id :: change_id, worker_id→workers, change_type, old_value, new_value, effective_date:ts, status, approver_id:i→users, approved_at:ts, created_at:ts, updated_at:ts
projects [5] pk=project_id :: project_id, project_name, project_status, start_date:ts, end_date:ts, project_manager_id→workers, organization_id→organizations, description, created_at:ts, updated_at:ts
project_roles [7] pk=role_id :: role_id, role_name, role_description, is_active:b, created_at:ts, updated_at:ts
billing_statuses [6] pk=status_id :: status_id, status_name, status_description, is_billable:b, is_active:b, created_at:ts, updated_at:ts
project_phases [7] pk=phase_id :: phase_id, project_id→projects, phase_name, phase_order:i, start_date:ts, end_date:ts, status, created_at:ts, updated_at:ts
project_tasks [9] pk=task_id :: task_id, project_id→projects, phase_id→project_phases, task_name, assigned_to→workers, status, due_date:ts, description, created_at:ts, updated_at:ts
time_entries [8] pk=entry_id :: entry_id, worker_id→workers, date:ts, hours_worked:n, project_id→projects, description, clock_event_id, time_transaction_id→project_time_transactions, created_at:ts, updated_at:ts
project_time_transactions [6] pk=transaction_id :: transaction_id, project_id→projects, worker_id→workers, task_id→project_tasks, transaction_date:ts, hours_worked:n, description, project_role_id→project_roles, billing_status_id→billing_statuses, standard_cost_rate:n, rate_to_bill:n, include_cost:b, created_at:ts, updated_at:ts
candidates [5] pk=candidate_id :: candidate_id, first_name, last_name, email, phone, status, applied_position_id→positions, applied_date:ts, created_at:ts, updated_at:ts
interviews [7] pk=interview_id :: interview_id, candidate_id→candidates, position_id→positions, interviewer_id→workers, interview_date:ts, interview_type, status, location, notes, job_application_id, job_application_data:j, job_requisition_id→requisitions, job_requisition_data:j, interview_statuses:j, overall_comment, overall_rating, has_competencies_questionnaires:b, workers_pending_feedback:j, interviewers_data:j, give_interview_feedback_link, created_at:ts, updated_at:ts
interview_feedback [4] pk=feedback_id :: feedback_id, interview_id→interviews, interviewer_id→workers, rating:i, comments, recommendation, submitted_at:ts, created_at:ts, updated_at:ts
job_changes [3] pk=change_id :: change_id, worker_id→workers, old_position_id→positions, new_position_id→positions, old_organization_id→organizations, new_organization_id→organizations, change_type, status, effective_date:ts, requested_at:ts, approver_id:i→users, approved_at:ts, created_at:ts, updated_at:ts
administrative_options [3] pk=option_id :: option_id, job_change_id→job_changes, pay_rate_type_id, pay_rate_type_descriptor, workers_comp_code_id, workers_comp_code_descriptor, fte:n, working_fte:n, paid_fte:n, default_weekly_hours:n, specify_working_fte:b, specify_paid_fte:b, position_worker_type_id, position_worker_type_descriptor, time_type_id, time_type_descriptor, assignment_type_id, assignment_type_descriptor, work_study_id, work_study_descriptor, first_day_of_work:ts, notify_by:ts, end_employment_date, expected_assignment_end_date, company_insider_types:j, created_at:ts, updated_at:ts
organization_assignment_changes [10] pk=change_id :: change_id, worker_id→workers, old_organization_id→organizations, new_organization_id→organizations, status, effective_date:ts, requested_at:ts, approver_id:i→users, approved_at:ts, comments, created_at:ts, updated_at:ts
business_process_instances [10] pk=process_id :: process_id, change_id→organization_assignment_changes, process_type, overall_status, initiated_by→workers, initiated_at:ts, completed_at:ts, created_at:ts, updated_at:ts
business_process_actions [13] pk=action_id :: action_id, process_id→business_process_instances, action_type_id, action_descriptor, performed_by→workers, performed_at:ts, comment, created_at:ts, updated_at:ts
business_process_statuses [3] pk=status_id :: status_id, process_id→business_process_instances, status_type_id, status_descriptor, set_at:ts, set_by→workers, created_at:ts, updated_at:ts
mentorships [3] pk=mentorship_id :: mentorship_id, mentor_id→workers, mentee_id→workers, status, start_date:ts, end_date:ts, description, comment, mentor_type_id, event_id, created_at:ts, updated_at:ts
time_clock_events [54] pk=event_id :: event_id, worker_id→workers, event_type, event_type_id, event_timestamp:ts, location, time_zone, time_entry_code, project, project_plan_task, position→positions, business_unit, cost_center, job_profile, currency, override_rate:n, fund, grant, gift, program, region, allocation_pool, appropriation, custom_organization_01, custom_organization_02, custom_organization_03, custom_organization_04, custom_organization_05, custom_organization_06, custom_organization_07, custom_organization_08, custom_organization_09, custom_organization_10, custom_worktag_01, custom_worktag_02, custom_worktag_03, custom_worktag_04, custom_worktag_05, custom_worktag_06, custom_worktag_07, custom_worktag_08, custom_worktag_09, custom_worktag_10, custom_worktag_11, custom_worktag_12, custom_worktag_13, custom_worktag_14, custom_worktag_15, comment, reference_id
time_attestation_prompts [22] pk=prompt_id :: prompt_id, event_id→time_clock_events, order, prompt_text, response_required:b, response_text, responded_at:ts, blocking:i, time_remaining, requires_comment:b, created_at:ts, updated_at:ts
time_attestation_prompt_response_options [44] pk=response_option_id :: response_option_id, prompt_id→time_attestation_prompts, order, has_followup_prompt:b, requires_comment:b, descriptor
analytics_buckets [6] pk=bucket_id :: bucket_id, bucket_name, table_name, dataset_name, status, owner_id:i→users, creator_id:i→users, description, operation_id, operation_descriptor, schema_data:j, stats_data:j, files_data:j, created_at:ts, updated_at:ts
purchase_orders [4] pk=po_id :: po_id, po_number, supplier_id→suppliers, requester_id→workers, total_amount:n, currency_code, status, order_date:ts, expected_delivery_date:ts, approver_id:i→users, approved_at:ts, receiver_id:i, received_at:ts, tax_amount:n, freight_amount:n, other_charges:n, created_at:ts, updated_at:ts
purchase_order_lines [5] pk=line_id :: line_id, po_id→purchase_orders, item_description, quantity:i, unit_price:n, line_amount:n, line_order:i, created_at:ts, updated_at:ts
spend_categories [6] pk=category_id :: category_id, category_name, category_description, created_at:ts, updated_at:ts
units_of_measure [7] pk=unit_id :: unit_id, unit_name, unit_abbreviation, unit_type, created_at:ts, updated_at:ts
tax_codes [6] pk=tax_code_id :: tax_code_id, tax_code_name, tax_rate:n, tax_description, created_at:ts, updated_at:ts
locations [8] pk=location_id :: location_id, location_name, address_line1, address_line2, city, state, postal_code, country, created_at:ts, updated_at:ts
purchase_order_line_details [5] pk=detail_id :: detail_id, line_id→purchase_order_lines, spend_category_id→spend_categories, unit_of_measure_id→units_of_measure, tax_code_id→tax_codes, location_id→locations, lead_time_days:i, supplier_item_id, item_name, memo, delivery_type, tax_applicability, created_at:ts, updated_at:ts
worktags [18] pk=worktag_id :: worktag_id, worktag_type, worktag_name, worktag_description, created_at:ts, updated_at:ts
purchase_order_line_worktags [6] pk=line_worktag_id :: line_worktag_id, line_id→purchase_order_lines, worktag_id→worktags, created_at:ts, updated_at:ts
requisitions [6] pk=requisition_id :: requisition_id, requisition_number, requester_id→workers, total_amount:n, currency_code, status, approver_id:i→users, approved_at:ts, converted_to_po_id→purchase_orders, created_at:ts, updated_at:ts
commodity_codes [6] pk=code_id :: code_id, code_name, code_description, created_at:ts, updated_at:ts
reason_codes [5] pk=reason_id :: reason_id, reason_name, reason_description, created_at:ts, updated_at:ts
requisition_types [5] pk=type_id :: type_id, type_name, type_description, bill_only:b, par_replenishment:i, inactive:b, just_in_time:i, consignment:i, inventory_replenishment:i, procedure_information:i, has_service:b, supplier_contract_request:i, created_at:ts, updated_at:ts
contacts [5] pk=contact_id :: contact_id, contact_name, contact_email, contact_phone, contact_title, organization_id→organizations, created_at:ts, updated_at:ts
addresses [5] pk=address_id :: address_id, address_line1, address_line2, city, state, postal_code, country, address_type, organization_id→organizations, created_at:ts, updated_at:ts
supplier_contracts [5] pk=contract_id :: contract_id, supplier_id→suppliers, contract_name, contract_number, start_date:ts, end_date:ts, contract_value:n, currency_code, contract_status, created_at:ts, updated_at:ts
order_from_connections [5] pk=connection_id :: connection_id, supplier_id→suppliers, connection_name, connection_type, is_active:b, created_at:ts, updated_at:ts
items [6] pk=item_id :: item_id, item_name, item_description, item_category, supplier_id→suppliers, unit_of_measure_id→units_of_measure, unit_cost:n, is_catalog_item:b, is_web_item:b, item_url, image_url, created_at:ts, updated_at:ts
item_identifiers [5] pk=identifier_id :: identifier_id, item_id→items, identifier_type, identifier_value, created_at:ts, updated_at:ts
item_tags [5] pk=tag_id :: tag_id, tag_name, tag_description, created_at:ts, updated_at:ts
item_tag_associations [7] pk=item_id,tag_id :: item_id→items, tag_id→item_tags, created_at:ts, updated_at:ts
lot_serial_info [3] pk=info_id :: info_id, item_id→items, lot_number, serial_number, expiry_date:ts, created_at:ts, updated_at:ts
fulfillment_sources [4] pk=source_id :: source_id, source_name, source_type, location_id→locations, is_active:b, created_at:ts, updated_at:ts
inventory_sites [3] pk=site_id :: site_id, site_name, location_id→locations, site_type, is_active:b, created_at:ts, updated_at:ts
external_systems [3] pk=system_id :: system_id, system_name, system_type, system_url, is_active:b, created_at:ts, updated_at:ts
requisition_details [6] pk=requisition_id :: requisition_id, requisition_type_id→requisition_types, reason_code_id→reason_codes, deliver_to_location_id→locations, ship_to_address_id→addresses, ship_to_contact_id→contacts, sourcing_buyer_id→workers, high_priority:i, supplier_representative, verified_by, additional_information, comments, internal_memo, freight_amount:n, other_charges:n, supplier_sales_order_number, external_system_id→external_systems, external_sourceable_id, procedure_date:ts, procedure_number, physician_id, patient_id, medical_record_number, par_location_id→locations, inventory_site_id→inventory_sites, created_at:ts, updated_at:ts
requisition_templates [3] pk=template_id :: template_id, template_name, description, creator_id:i→users, created_at:ts, updated_at:ts
requisition_template_goods_lines [4] pk=line_id :: line_id, template_id, item_description, quantity, unit_cost, extended_amount, line_order:i, spend_category_id→spend_categories, unit_of_measure_id→units_of_measure, item_name, memo, supplier_item_identifier, created_at:ts, updated_at:ts
requisition_template_service_lines [2] pk=line_id :: line_id, template_id, item_description, extended_amount, line_order:i, spend_category_id→spend_categories, item_name, memo, start_date:ts, end_date:ts, created_at:ts, updated_at:ts
requisition_lines [7] pk=line_id :: line_id, requisition_id→requisitions, item_description, quantity:i, unit_price:n, line_amount:n, line_order:i, created_at:ts, updated_at:ts
requisition_line_details [7] pk=line_id :: line_id, item_id, supplier_id, spend_category_id→spend_categories, unit_of_measure_id→units_of_measure, commodity_code_id→commodity_codes, ship_to_address_id→addresses, ship_to_contact_id→contacts, deliver_to_location_id→locations, supplier_contract_id, order_from_connection_id, fulfillment_source_id→fulfillment_sources, inventory_site_id→inventory_sites, supplier_item_identifier, memo, requested_delivery_date:ts, start_date:ts, end_date:ts, catalog_item:i, web_item:i, write_in_goods:b, write_in_service:b, no_charge:b, rfq_required:b, service_requisition_line:i, item_url, web_item_image_url, lot_serial_info_id→lot_serial_info, warning_custom_validations, critical_custom_validations, created_at:ts, updated_at:ts
requisition_line_worktags [14] pk=line_id,worktag_id :: line_id, worktag_id→worktags, created_at:ts, updated_at:ts
requisition_worktags [12] pk=requisition_id,worktag_id :: requisition_id→requisitions, worktag_id→worktags, created_at:ts, updated_at:ts
requisition_attachments [5] pk=attachment_id :: attachment_id, requisition_id→requisitions, file_name, file_path, file_size:i, file_type, uploaded_at:ts, created_at:ts, updated_at:ts
employee_daily_history [5] pk=history_id :: history_id:i, worker_id→workers, position_id→positions, organization_id→organizations, history_date:ts, worker_status, position_title, organization_name, salary_amount:n, currency_code, fte:n, is_active:b, created_at:ts, updated_at:ts
monthly_summary [5] pk=summary_id :: summary_id:i, worker_id→workers, summary_year:i, summary_month:i, month_end_date:ts, total_compensation:n, total_months_employed:i, position_changes_count:i, organization_changes_count:i, status_changes_count:i, created_at:ts, updated_at:ts
custom_object_definitions [3] pk=custom_object_id :: custom_object_id, object_name, object_type, parent_object_name, custom_object_description, effective_date:ts, created_at:ts, updated_at:ts
custom_object_data [9] pk=custom_data_id :: custom_data_id:i, custom_object_id→custom_object_definitions, instance_id, parent_object_id, parent_object_type, custom_field_name, custom_field_value, data_type, effective_start_date:ts, effective_end_date:ts, created_at:ts, updated_at:ts
minimum_wage_rates [4] pk=rate_id :: rate_id, country_code, effective_date:ts, minimum_wage:n, currency_code, created_at:ts, updated_at:ts
feedback_badges [5] pk=badge_id :: badge_id, badge_name, badge_description, icon_id, icon_descriptor, workday_id→feedback_badges, is_active:b, created_at:ts, updated_at:ts
feedback_events [5] pk=event_id :: event_id, requester_id→workers, responder_id→workers, feedback_type, status, requested_at:ts, responded_at:ts, feedback_text, due_date:ts, feedback_given_date:ts, feedback_creation_date:ts, expiration_date:ts, display_name_of_responder:i→users, feedback_private:b, feedback_confidential:b, overall_status, business_process_comment, created_at:ts, updated_at:ts
feedback_question_types [4] pk=type_id :: type_id, type_name, type_description, created_at:ts, updated_at:ts
feedback_questions [5] pk=question_id :: question_id, question_text, question_type_id→feedback_question_types, feedback_type, is_active:b, created_at:ts, updated_at:ts
feedback_question_choices [23] pk=choice_id :: choice_id, question_id→feedback_questions, choice_text, choice_value:n, choice_order:i, created_at:ts, updated_at:ts
feedback_skill_competencies [7] pk=skill_id :: skill_id, skill_name, skill_category, skill_description, is_active:b, created_at:ts, updated_at:ts
feedback_responses [3] pk=response_id :: response_id, event_id→feedback_events, question_id→feedback_questions, choice_id→feedback_question_choices, numeric_answer:n, text_response, date_answer, is_declined:b, decline_reason, created_at:ts, updated_at:ts
template_currencies [3] pk=template_id :: template_id, currency_code, is_default:b, created_at:ts, updated_at:ts
template_types [3] pk=type_id :: type_id, type_name, type_description, created_at:ts, updated_at:ts
template_type_assignments [3] pk=template_id :: template_id, type_id→template_types, created_at:ts, updated_at:ts
template_locations [4] pk=template_id,location_id :: template_id, location_id→locations, created_at:ts, updated_at:ts
template_worktags [6] pk=template_id,worktag_id :: template_id, worktag_id→worktags, created_at:ts, updated_at:ts
template_goods_line_details [4] pk=line_id :: line_id, supplier_id→suppliers, location_id→locations, delivery_type, tax_code_id→tax_codes, tax_applicability, lead_time_days:i, fulfillment_source_id→fulfillment_sources, inventory_site_id→inventory_sites, order_from_connection_id→order_from_connections, created_at:ts, updated_at:ts
template_goods_line_worktags [8] pk=line_id,worktag_id :: line_id→requisition_template_goods_lines, worktag_id→worktags, created_at:ts, updated_at:ts
template_service_line_details [2] pk=line_id :: line_id, supplier_id→suppliers, location_id→locations, tax_code_id→tax_codes, tax_applicability, fulfillment_source_id→fulfillment_sources, order_from_connection_id→order_from_connections, created_at:ts, updated_at:ts
template_service_line_worktags [4] pk=line_id,worktag_id :: line_id→requisition_template_service_lines, worktag_id→worktags, created_at:ts, updated_at:ts
```

Overrides from `import.json` → `schema`:

```json
{
  "extra_sql": "\n-- What a scorecard result needs beyond the published table: the name it was given and its evaluation date.\nCREATE TABLE scorecard_result_details (\n  scorecard_id TEXT PRIMARY KEY REFERENCES scorecard_results(scorecard_id),\n  descriptor TEXT,\n  evaluation_date TIMESTAMP,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n-- Merchant, memo and receipt-scan details of an expense entry. The published table has no columns for them.\nCREATE TABLE expense_entry_details (\n  entry_id TEXT PRIMARY KEY REFERENCES expense_entries(entry_id),\n  merchant TEXT,\n  memo TEXT,\n  has_ocr_receipt BOOLEAN,\n  scan_status_id TEXT,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n-- Display name and documentation of a Prism Analytics bucket.\nCREATE TABLE analytics_bucket_details (\n  bucket_id TEXT PRIMARY KEY REFERENCES analytics_buckets(bucket_id),\n  display_name TEXT,\n  documentation TEXT,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n-- One row per submission of a requisition: who submitted it, when, and with which comment.\nCREATE TABLE requisition_events (\n  event_id TEXT PRIMARY KEY,\n  requisition_id TEXT NOT NULL REFERENCES requisitions(requisition_id),\n  event_type TEXT,\n  comment TEXT,\n  auto_complete BOOLEAN,\n  submitted_by TEXT,\n  submitted_at TIMESTAMP,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n-- Why and by whom a mentorship was closed.\nCREATE TABLE mentorship_closures (\n  mentorship_id TEXT PRIMARY KEY REFERENCES mentorships(mentorship_id),\n  close_reason_id TEXT,\n  close_reason_descriptor TEXT,\n  comment TEXT,\n  closed_by TEXT,\n  closed_at TIMESTAMP,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n-- Plan details of a project phase that the published table does not hold.\nCREATE TABLE project_plan_phase_details (\n  phase_id TEXT PRIMARY KEY REFERENCES project_phases(phase_id),\n  parent_phase_id TEXT,\n  from_quote_phase BOOLEAN,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n-- Plan details of a project task that the published table does not hold.\nCREATE TABLE project_plan_task_details (\n  task_id TEXT PRIMARY KEY REFERENCES project_tasks(task_id),\n  task_order INTEGER,\n  start_date TIMESTAMP,\n  end_date TIMESTAMP,\n  utilization BOOLEAN,\n  percent_complete REAL,\n  billable_task BOOLEAN,\n  milestone BOOLEAN,\n  from_quote_task BOOLEAN,\n  memo TEXT,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n-- What create_project_event records about a new project beyond the published projects table.\nCREATE TABLE project_details (\n  project_id TEXT PRIMARY KEY REFERENCES projects(project_id),\n  project_code TEXT,\n  event_id TEXT,\n  event_status TEXT,\n  created_by TEXT,\n  details JSON,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n-- Worker time attestations handed in together with a time clock event.\nCREATE TABLE time_clock_event_attestations (\n  attestation_id TEXT PRIMARY KEY,\n  event_id TEXT NOT NULL REFERENCES time_clock_events(event_id),\n  position INTEGER NOT NULL,\n  attestation JSON,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n-- One row per call of send_supplier_invoice_attachments_for_scanning.\nCREATE TABLE ocr_supplier_invoice_containers (\n  container_id TEXT PRIMARY KEY,\n  descriptor TEXT,\n  invoice_count INTEGER,\n  submitted_by INTEGER REFERENCES users(user_id),\n  submitted_at TIMESTAMP,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n-- The invoices sent for scanning. Nothing is scanned: the request is recorded.\nCREATE TABLE ocr_supplier_invoices (\n  ocr_invoice_id TEXT PRIMARY KEY,\n  container_id TEXT NOT NULL REFERENCES ocr_supplier_invoice_containers(container_id),\n  invoice_reference TEXT,\n  received_date TIMESTAMP,\n  assignee_id TEXT REFERENCES workers(worker_id),\n  company_id TEXT REFERENCES organizations(organization_id),\n  high_priority BOOLEAN,\n  external_reference TEXT,\n  external_source_id TEXT REFERENCES external_systems(system_id),\n  work_queue_notes TEXT,\n  additional_fields JSON,\n  status TEXT,\n  submitted_at TIMESTAMP,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n-- The files of an invoice sent for scanning (name, size and type only; no file content is kept).\nCREATE TABLE ocr_supplier_invoice_attachments (\n  attachment_id TEXT PRIMARY KEY,\n  ocr_invoice_id TEXT NOT NULL REFERENCES ocr_supplier_invoices(ocr_invoice_id),\n  file_name TEXT NOT NULL,\n  file_size INTEGER,\n  file_type TEXT,\n  created_at TIMESTAMP,\n  updated_at TIMESTAMP\n);\n"
}
```

## Tools

| Tool | How | What it does |
|---|---|---|
| `approve_event_step` | handler | handler approve_event_step |
| `close_mentorship` | handler | handler close_mentorship |
| `complete_prism_bucket` | handler | handler complete_prism_bucket |
| `complete_questionnaire_event_step` | handler | handler complete_questionnaire_event_step |
| `create_ad_hoc_project_time_transaction` | handler | handler create_ad_hoc_project_time_transaction |
| `create_expense_attachment` | handler | handler create_expense_attachment |
| `create_expense_entry` | handler | handler create_expense_entry |
| `create_expense_report_lines` | handler | handler create_expense_report_lines |
| `create_interview_feedback` | handler | handler create_interview_feedback |
| `create_mentorship_for_me` | handler | handler create_mentorship_for_me |
| `create_mentorship_for_worker` | handler | handler create_mentorship_for_worker |
| `create_prism_bucket` | handler | handler create_prism_bucket |
| `create_project_event` | handler | handler create_project_event |
| `create_project_plan_phase` | handler | handler create_project_plan_phase |
| `create_project_plan_task` | handler | handler create_project_plan_task |
| `create_requisition_attachment` | handler | handler create_requisition_attachment |
| `create_requisition_lines` | handler | handler create_requisition_lines |
| `create_scorecard_result` | handler | handler create_scorecard_result |
| `create_supplier_invoice_request` | handler | handler create_supplier_invoice_request |
| `create_time_clock_event` | handler | handler create_time_clock_event |
| `delete_expense_entry` | handler | handler delete_expense_entry |
| `deny_event_step` | handler | handler deny_event_step |
| `get_ad_hoc_project_time_transaction_by_id` | handler | handler get_ad_hoc_project_time_transaction_by_id |
| `get_ad_hoc_project_time_transactions` | handler | handler get_ad_hoc_project_time_transactions |
| `get_balance` | handler | handler get_balance |
| `get_balance_by_id` | handler | handler get_balance_by_id |
| `get_compensation_worker_by_id` | handler | handler get_compensation_worker_by_id |
| `get_compensation_workers` | handler | handler get_compensation_workers |
| `get_countries` | handler | handler get_countries |
| `get_country_address_components` | handler | handler get_country_address_components |
| `get_country_by_id` | handler | handler get_country_by_id |
| `get_country_name_components` | handler | handler get_country_name_components |
| `get_event_step_by_id` | handler | handler get_event_step_by_id |
| `get_event_steps` | handler | handler get_event_steps |
| `get_expense_entries` | handler | handler get_expense_entries |
| `get_expense_entry_by_id` | handler | handler get_expense_entry_by_id |
| `get_feedback_badge_by_id` | handler | handler get_feedback_badge_by_id |
| `get_feedback_badges` | handler | handler get_feedback_badges |
| `get_feedback_given_event_by_id` | handler | handler get_feedback_given_event_by_id |
| `get_feedback_given_events` | handler | handler get_feedback_given_events |
| `get_home_contact_change` | handler | handler get_home_contact_change |
| `get_interview_by_id` | handler | handler get_interview_by_id |
| `get_interview_feedback` | handler | handler get_interview_feedback |
| `get_interview_feedback_by_id` | handler | handler get_interview_feedback_by_id |
| `get_interviews` | handler | handler get_interviews |
| `get_job_by_id` | handler | handler get_job_by_id |
| `get_job_change` | handler | handler get_job_change |
| `get_job_change_administrative` | handler | handler get_job_change_administrative |
| `get_job_change_administrative_by_id` | handler | handler get_job_change_administrative_by_id |
| `get_job_change_business_title` | handler | handler get_job_change_business_title |
| `get_jobs` | handler | handler get_jobs |
| `get_leave_status` | handler | handler get_leave_status |
| `get_mentorship_by_id` | handler | handler get_mentorship_by_id |
| `get_minimum_wage_rates` | handler | handler get_minimum_wage_rates |
| `get_pay_group_by_id` | handler | handler get_pay_group_by_id |
| `get_pay_group_for_job` | handler | handler get_pay_group_for_job |
| `get_prism_bucket` | handler | handler get_prism_bucket |
| `get_project_plan_phases` | handler | handler get_project_plan_phases |
| `get_purchase_order_by_id` | handler | handler get_purchase_order_by_id |
| `get_purchase_orders` | handler | handler get_purchase_orders |
| `get_requisition_template_by_id` | handler | handler get_requisition_template_by_id |
| `get_requisition_templates` | handler | handler get_requisition_templates |
| `get_requisitions` | handler | handler get_requisitions |
| `get_scorecard_result_by_id` | handler | handler get_scorecard_result_by_id |
| `get_scorecard_results` | handler | handler get_scorecard_results |
| `get_supplier_invoice_request_attachments` | handler | handler get_supplier_invoice_request_attachments |
| `get_supplier_invoice_request_by_id` | handler | handler get_supplier_invoice_request_by_id |
| `get_supplier_invoice_requests` | handler | handler get_supplier_invoice_requests |
| `get_time_attestation_prompts` | handler | handler get_time_attestation_prompts |
| `get_time_clock_event_by_id` | handler | handler get_time_clock_event_by_id |
| `get_time_clock_events` | handler | handler get_time_clock_events |
| `get_time_off_status` | handler | handler get_time_off_status |
| `get_workers` | handler | handler get_workers |
| `list_mentorships` | handler | handler list_mentorships |
| `list_prism_buckets` | handler | handler list_prism_buckets |
| `send_supplier_invoice_attachments_for_scanning` | handler | handler send_supplier_invoice_attachments_for_scanning |
| `submit_expense_report` | handler | handler submit_expense_report |
| `submit_job_change` | handler | handler submit_job_change |
| `submit_org_assignment_change` | handler | handler submit_org_assignment_change |
| `submit_requisition_event` | handler | handler submit_requisition_event |
| `update_expense_entry` | handler | handler update_expense_entry |
| `update_feedback_given_event` | handler | handler update_feedback_given_event |
| `update_job_change_administrative` | handler | handler update_job_change_administrative |
| `update_prism_bucket` | handler | handler update_prism_bucket |
| `update_time_clock_event` | handler | handler update_time_clock_event |
