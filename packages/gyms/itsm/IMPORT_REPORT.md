# Import report — itsm

Written by `gymctl import-mcp`. It records what was read, what was decided automatically and what a person
decided in `import.json` / `tools/handlers.py`. Re-running the import rewrites this file.

## Summary

- Tools: **93**
- Tables: **24**
- Seed databases: **2** (`db_1777567629523_90522egw7`, `db_1778512872902_to708hy33`)
- Bound auto (high): **72**
- Bound auto (low): **2**
- Bound configured: **11**
- Bound handler: **8**
- Unresolved: **0**
- Tool tests on the default database: **219 passed, 0 failed, 0 skipped** (219 cases)

## Seed databases

| Id | Name | Exported | Latest record | Rows | Tables |
|---|---|---|---|---:|---:|
| `db_1777567629523_90522egw7` | sn_itsm_seed_30_04_2026 | 2026-04-30 16:47:46 | 2026-04-30 22:02:19 | 6,666 | 24 |
| `db_1778512872902_to708hy33` | blaise-sn-itsm-seed-2026-05-11 | 2026-05-11 15:21:30 | 2026-05-09 09:05:26 | 23,841 | 24 |

## Table layout (inferred)

`i` whole number, `n` number, `b` true/false, `ts` time stamp, `d` date, `j` JSON, `→` reference, `!` unique, `++` numbered automatically.

```
organization [5/5] pk=org_id :: org_id, name, active:b, created_at:ts, updated_at:ts
role [4/4] pk=role_id :: role_id, name
permission [250/250] pk=perm_id :: perm_id, resource, action
role_permission [783/785] pk=role_id,perm_id :: role_id→role, perm_id→permission
location [15/15] pk=location_id :: location_id, name, org_id→organization, plot_no, street, city, state, country, active:b, created_on:ts, updated_on:ts
users [300/400] pk=user_id :: user_id, user_name!, first_name, last_name, email!, phone, role, active:b, static_token, org_id→organization, location_id→location, created_on:ts, updated_on:ts
service [30/20] pk=service_id :: service_id, name, owned_by→users, org_id→organization, used_for, status, service_classification, business_criticality, description, created_on:ts, updated_on:ts
service_offering [90/60] pk=service_offering_id :: service_offering_id, name, short_description, owned_by→users, business_service→service, org_id→organization, used_for, status, service_classification, business_criticality, description, created_on:ts, updated_on:ts
configuration_item [500/3000] pk=configuration_item_id :: configuration_item_id, name, serial_number!, owner_id→users, location_id→location, org_id→organization, status, cost:n, created_on:ts, updated_on:ts
knowledge [400/800] pk=knowledge_id :: knowledge_id, kb_number, title, short_description, body, state, visibility, owner_id→users, org_id→organization, created_on:ts, updated_on:ts
user_group [60/60] pk=group_id :: group_id, name, type, active:b, email!, description, manager_id→users, org_id→organization, created_on:ts, updated_on:ts
user_group_member [750/1000] pk=member_id :: member_id, group_id→user_group, user_id→users, org_id→organization, created_on:ts, updated_on:ts
incident_template [50/50] pk=incident_template_id :: incident_template_id, name, active:b, caller_id→users, channel, short_description, category, impact, urgency, priority, configuration_item→configuration_item, service→service, service_offering→service_offering, org_id→organization, created_at:ts, updated_at:ts
sla_definition [20/20] pk=sla_def_id :: sla_def_id, name, metric, target_mins:i, pause_on_pending:b, applies_to_priority, active:b, schedule, org_id→organization, created_on:ts, updated_on:ts
change [300/1000] pk=change_id :: change_id, number, short_description, requested_by→users, service→service, service_offering→service_offering, configuration_item→configuration_item, assigned_to→users, assignment_group→user_group, org_id→organization, status, category, description, implementation_plan, testing_plan, close_notes, cab_required:b, impact, priority, risk, close_code, created_on:ts, updated_on:ts
incident [500/3000] pk=incident_id :: incident_id, number, short_description, caller_id→users, service→service, service_offering→service_offering, configuration_item→configuration_item, assigned_to→users, assignment_group→user_group, resolved_by→users, problem→problem, change_request→change, caused_by_change→change, incident_template→incident_template, parent_incident→incident, org_id→organization, channel, contact_type, status, category, description, worknotes, resolution_notes, close_notes, impact, urgency, priority, resolution_code, on_hold_reason, resolved:ts, created_at:ts, updated_at:ts, service_display, service_offering_display, configuration_item_display, assigned_to_display, assignment_group_display, parent_incident_display, problem_display, change_request_display, incident_template_display
child_incident [164/600] pk=child_incident_mapping_id :: child_incident_mapping_id, parent_incident→incident, child_incident→incident, created_at:ts, updated_at:ts
incident_affected_cis [500/4843] pk=incident_affected_cis_id :: incident_affected_cis_id, configuration_item→configuration_item, incident_id→incident, org_id→organization, created_on:ts, updated_on:ts
problem [400/840] pk=problem_id :: problem_id, number, problem_statement, short_description, opened_by→users, service→service, service_offering→service_offering, configuration_item→configuration_item, assigned_to→users, assignment_group→user_group, original_task→incident, org_id→organization, status, category, worknotes, workaround, fix_notes, impact, urgency, priority, created_on:ts, updated_on:ts
incident_sla [473/2993] pk=incident_sla_id :: incident_sla_id, incident_id→incident, sla_def_id→sla_definition, org_id→organization, stage, has_breached:b, start_time:ts, breach_time:ts, completed_time:ts, created_on:ts, updated_on:ts
incident_knowledge [175/1050] pk=incident_kb_id :: incident_kb_id, incident_id→incident, knowledge_id→knowledge, org_id→organization, used_as, created_on:ts, updated_on:ts
change_request_mapping [202/565] pk=change_request_mapping_id :: change_request_mapping_id, change_id→change, incident_id→incident, problem_id→problem, org_id→organization, created_at:ts, updated_at:ts
notification [335/2001] pk=notification_id :: notification_id, incident_id→incident, org_id→organization, email, subject, message, type, status, created_on:ts, updated_on:ts
user_role [360/480] pk=user_id,role_id,org_id :: user_id→users, role_id→role, org_id→organization
```

## Tools

| Tool | How | What it does |
|---|---|---|
| `add_child_incident` | handler | create child_incident: set parent_incident, child_incident |
| `add_child_incidents` | handler | handler add_child_incidents |
| `add_location` | auto (high) | create location: set name, active, plot_no, street, city, state, country; defaults {"active": true} |
| `add_new_group_member` | auto (high) | create user_group_member: set group_id, user_id |
| `add_new_service` | auto (high) | create service: set name, owned_by, used_for, status, service_classification, business_criticality, description |
| `add_new_sla_definition` | auto (high) | create sla_definition: set name, metric, target_mins, pause_on_pending, active, applies_to_priority, schedule |
| `add_new_user` | handler | create users: set first_name, last_name, email, phone, role, active, user_name, location_id |
| `add_new_user_group` | auto (high) | create user_group: set name, type, active, email, description, manager_id; defaults {"active": true} |
| `average_notifications_by_incident` | handler | handler average_notifications_by_incident |
| `average_target_mins_per_priority` | configured | aggregate sla_definition: where applies_to_priority∈priority; group_by ["applies_to_priority"]; measure "avg:target_mins" |
| `count_incident_for_assignment_group` | auto (high) | count incident: where assignment_group=assignment_group_id, status, priority, channel |
| `count_notifications_by_incident` | auto (high) | aggregate notification: where incident_id∈incident_id; group_by ["incident_id"] |
| `count_notifications_by_status` | auto (high) | aggregate notification: where status∈status; group_by ["status"] |
| `count_notifications_by_type` | auto (high) | aggregate notification: where type∈type; group_by ["type"] |
| `create_change` | auto (high) | create change: set short_description, status, impact, risk, priority, service, service_offering, configuration_item, category, description, implementation_plan, testing_plan, cab_required, assigned_to, assignment_group, close_code, close_notes; defaults {"requested_by": "$principal.id"} |
| `create_incident` | handler | create incident: set service, service_offering, configuration_item, caller_id, channel, status, category, short_description, description, impact, urgency, priority, assigned_to, assignment_group, worknotes, resolution_notes, close_notes, resolution_code, parent_incident, problem, change_request, caused_by_change, resolved_by, on_hold_reason, incident_template, resolved; defaults {"status": "new", "category": "inquiry-help", "impact": "low", "urgency": "low", "priority": "planning"} |
| `create_knowledge_article` | auto (high) | create knowledge: set title, body, state, visibility, owner_id; defaults {"state": "published", "visibility": "internal"} |
| `create_new_incident_template` | configured | create incident_template: set name, change_request_values:fields, active; defaults {"active": true} |
| `create_problem` | auto (high) | create problem: set problem_statement, status, impact, urgency, priority, short_description, service, service_offering, configuration_item, assigned_to, assignment_group, original_task, category, worknotes, workaround, fix_notes; defaults {"opened_by": "$principal.id"} |
| `delete_change_request_mappings` | auto (high) | delete change_request_mapping: where change_request_mapping_id, change_id, incident_id, problem_id |
| `delete_incident_slas` | auto (high) | delete incident_sla: where incident_sla_id, incident_id, sla_def_id, stage, has_breached, created_on<created_before, created_on>created_after |
| `delete_notification` | auto (high) | delete notification: by notification_id |
| `find_change_by_number` | auto (high) | get change: by number |
| `find_change_request_mappings_for_incident` | auto (high) | list change_request_mapping: where incident_id |
| `find_change_request_mappings_for_problem` | auto (high) | list change_request_mapping: where problem_id |
| `find_configuration_item_by_serial_number` | auto (high) | get configuration_item: by serial_number |
| `find_configuration_items` | auto (high) | list configuration_item: where configuration_item_id, owner_id, location_id, serial_number, status, cost, created_on>created_after, created_on<created_before |
| `find_group_by_name` | auto (high) | list user_group: where name |
| `find_incident_by_id` | auto (high) | get incident: by incident_id |
| `find_incident_by_number` | auto (high) | get incident: by number |
| `find_incident_knowledge_links` | auto (high) | list incident_knowledge: where incident_kb_id, incident_id, knowledge_id, used_as |
| `find_incident_slas` | auto (high) | list incident_sla: where incident_sla_id, incident_id, sla_def_id, stage, has_breached, created_on<created_before, created_on>created_after |
| `find_location_by_given_name` | auto (high) | get location: by name |
| `find_locations` | auto (high) | list location: where name, city, country, active, created_on>created_after, created_on<created_before |
| `find_notifications` | auto (high) | list notification: where notification_id, incident_id, email≈email, type, status, created_on<created_before, created_on>created_after |
| `find_notifications_for_email` | auto (high) | list notification: where email≈email |
| `find_notifications_sent_for_incident` | auto (high) | list notification: where incident_id |
| `find_parent_incident` | auto (low) | get child_incident: by child_incident — table is a close call: child_incident (0.6333) vs incident (0.275) |
| `find_problem_by_number` | auto (high) | get problem: by number |
| `find_service_by_name` | auto (high) | get service: by name |
| `find_service_offering_by_name` | auto (high) | list service_offering: where name |
| `find_service_offerings` | configured | list service_offering: where service_offering_id, name~name, owned_by, used_for, status, service_classification, business_criticality, short_description~short_description, business_service=parent, created_on>created_after, created_on<created_before |
| `find_services` | auto (high) | list service: where service_id, name~name, owned_by, used_for, status, service_classification, business_criticality, created_on>created_after, created_on<created_before |
| `find_sla_definition_by_name` | auto (high) | get sla_definition: by name |
| `find_sla_definitions` | auto (high) | list sla_definition: where sla_def_id, name, metric, target_mins, pause_on_pending, applies_to_priority, active, created_on>created_after, created_on<created_before |
| `find_stage_wise_breached_incident_sla_counts` | configured | aggregate incident_sla: where stage∈stages; where {"has_breached": true}; group_by ["stage"] |
| `get_changes_assigned_to` | auto (high) | list change: where assignment_group, assigned_to |
| `get_count_of_incident_priority_wise` | configured | aggregate incident: where priority∈priority_list; group_by ["priority"] |
| `get_incident_template_by_name` | auto (high) | get incident_template: by name |
| `get_incident_templates` | auto (high) | list incident_template: where incident_template_id, name, active, created_at>created_after, created_at<created_before |
| `get_incidents_assigned_to` | auto (high) | list incident: where assignment_group, assigned_to |
| `get_location_by_id` | auto (high) | get location: by location_id |
| `get_problems_assigned_to` | auto (high) | list problem: where assignment_group, assigned_to |
| `get_user` | auto (high) | get users: by user_id |
| `get_user_using_email` | auto (high) | get users: by email≈email |
| `get_user_using_name` | auto (high) | get users: by first_name, last_name |
| `link_affected_ci_to_incident` | auto (high) | create incident_affected_cis: set configuration_item, incident_id |
| `link_knowledge_to_incident` | auto (high) | create incident_knowledge: set incident_id, knowledge_id, used_as |
| `link_new_incident_sla` | auto (high) | create incident_sla: set incident_id, sla_def_id, stage, has_breached, start_time, breach_time, completed_time |
| `list_change_request_mappings` | auto (high) | list change_request_mapping: where change_request_mapping_id, change_id, incident_id, problem_id, created_at>created_after, created_at<created_before |
| `list_changes` | auto (high) | list change: where change_id, number, service, service_offering, configuration_item, requested_by, assigned_to, assignment_group, status, category, impact, risk, priority, close_code, short_description~short_description, description~description, implementation_plan~implementation_plan, testing_plan~testing_plan, close_notes~close_notes, created_on>created_after, created_on<created_before |
| `list_child_incidents` | auto (high) | list child_incident: where parent_incident |
| `list_group_members` | auto (high) | list user_group_member: where member_id, group_id, user_id, created_on>created_after, created_on<created_before |
| `list_incident_affected_cis` | auto (high) | list incident_affected_cis: where incident_affected_cis_id, configuration_item, incident_id, created_on<created_before, created_on>created_after |
| `list_incidents` | configured | list incident: where incident_id, number, service, service_offering, configuration_item, caller_id=called_id, channel, status, category, short_description, description, impact, urgency, priority, assigned_to, assignment_group, worknotes, resolution_notes, close_notes, resolution_code, parent_incident, problem, change_request, caused_by_change, resolved_by, on_hold_reason, incident_template, resolved, created_at>created_after, created_at<created_before |
| `list_problems` | auto (high) | list problem: where problem_id, number, service, service_offering, configuration_item, opened_by, status, category, problem_statement, short_description, impact, urgency, priority, assigned_to, assignment_group, worknotes, workaround, fix_notes, original_task, created_on>created_after, created_on<created_before |
| `list_user_groups` | auto (high) | list user_group: where group_id, name~name, active, type, created_on>created_after, created_on<created_before |
| `list_users` | auto (high) | list users: where email≈email, user_id, first_name, last_name, phone, role, active, created_on>created_after, created_on<created_before |
| `map_change_request` | auto (high) | create change_request_mapping: set change_id, incident_id, problem_id |
| `register_configuration_item` | auto (high) | create configuration_item: set name, owner_id, location_id, serial_number, status, cost |
| `register_new_service_offering` | configured | create service_offering: set name, owned_by, used_for, status, service_classification, business_criticality, short_description, business_service←parent |
| `remove_affected_ci_from_incident` | auto (high) | delete incident_affected_cis: where incident_affected_cis_id, configuration_item, incident_id, created_on<created_before, created_on>created_after |
| `remove_child_incident` | handler | handler remove_child_incident |
| `remove_group_membership` | auto (low) | delete user_group_member: where group_id, user_id, member_id — table is a close call: user_group_member (0.5875) vs user_group (0.3333) |
| `remove_knowledge_link_to_incident` | auto (high) | delete incident_knowledge: where incident_kb_id, incident_id, knowledge_id, used_as |
| `retrieve_knowledge_articles` | auto (high) | list knowledge: where knowledge_id, kb_number, title~title, body~body, state, visibility, owner_id, created_on>created_after, created_on<created_before |
| `send_notification` | auto (high) | create notification: set incident_id, email, type, status, subject, message; defaults {"status": "queued"} |
| `total_sum_of_target_mins_per_priority` | configured | aggregate sla_definition: where applies_to_priority∈priority; group_by ["applies_to_priority"]; measure "sum:target_mins" |
| `update_change` | auto (high) | update change: by change_id; set number, requested_by, short_description, service, service_offering, configuration_item, category, description, implementation_plan, testing_plan, cab_required, assigned_to, assignment_group, close_code, close_notes, status, impact, risk, priority |
| `update_child_incident` | handler | update child_incident: by child_incident_mapping_id; set parent_incident, child_incident |
| `update_configuration_item` | auto (high) | update configuration_item: by configuration_item_id; set owner_id, location_id, serial_number, status, cost, name |
| `update_incident` | handler | update incident: by incident_id; set number, service, service_offering, configuration_item, caller_id, channel, status, category, short_description, description, impact, urgency, priority, assigned_to, assignment_group, worknotes, resolution_notes, close_notes, resolution_code, parent_incident, problem, change_request, caused_by_change, resolved_by, on_hold_reason, incident_template, resolved |
| `update_incident_sla_details` | auto (high) | update incident_sla: by incident_sla_id; set incident_id, sla_def_id, stage, has_breached, start_time, breach_time, completed_time |
| `update_incident_template` | configured | update incident_template: by incident_template_id; set name, change_request_values:fields, active |
| `update_knowledge_article` | auto (high) | update knowledge: by knowledge_id, kb_number; set title, body, state, visibility, owner_id |
| `update_location` | auto (high) | update location: by location_id; set name, active, plot_no, street, city, state, country |
| `update_notification` | auto (high) | update notification: by notification_id; set incident_id, email, type, status, subject, message |
| `update_problem` | auto (high) | update problem: by problem_id, number; set opened_by, problem_statement, short_description, service, service_offering, configuration_item, assigned_to, assignment_group, original_task, status, category, worknotes, workaround, fix_notes, impact, urgency, priority |
| `update_service` | auto (high) | update service: by service_id; set name, owned_by, used_for, status, service_classification, business_criticality, description |
| `update_service_offering` | configured | update service_offering: by service_offering_id; set name, owned_by, used_for, status, service_classification, business_criticality, short_description, business_service←parent |
| `update_sla_definition` | auto (high) | update sla_definition: by sla_def_id; set name, metric, target_mins, pause_on_pending, active, applies_to_priority, schedule |
| `update_user_details` | configured | update users: by user_id; set email, first_name, last_name, active, phone, role, user_name, org_id←company_id, location_id |
| `update_user_group` | auto (high) | update user_group: by group_id; set name, type, active |
