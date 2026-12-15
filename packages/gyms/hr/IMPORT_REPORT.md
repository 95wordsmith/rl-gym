# Import report — hr

Written by `gymctl import-mcp`. It records what was read, what was decided automatically and what a person
decided in `import.json` / `tools/handlers.py`. Re-running the import rewrites this file.

## Summary

- Tools: **89**
- Tables: **26**
- Seed databases: **3** (`db_1785503108830_w1z19rexz`, `db_1785503108832_3tke32cl4`, `db_1785503108838_4c3ysv9yx`)
- Bound auto (high): **71**
- Bound auto (low): **1**
- Bound configured: **11**
- Bound handler: **6**
- Unresolved: **0**
- Tool tests on the default database: **209 passed, 0 failed, 0 skipped** (209 cases)

## Seed databases

| Id | Name | Exported | Latest record | Rows | Tables |
|---|---|---|---|---:|---:|
| `db_1785503108830_w1z19rexz` | sn-hr-db1 | 2026-07-31 13:17:52 | 2023-09-15 10:10:00 | 1,388 | 26 |
| `db_1785503108832_3tke32cl4` | sn-hr-db2 | 2026-07-31 13:17:54 | 2024-02-09 12:40:00 | 288 | 26 |
| `db_1785503108838_4c3ysv9yx` | sn-hr-db3 | 2026-07-31 13:17:56 | 2023-09-15 10:10:00 | 1,389 | 26 |

## Table layout (inferred)

`i` whole number, `n` number, `b` true/false, `ts` time stamp, `d` date, `j` JSON, `→` reference, `!` unique, `++` numbered automatically.

```
organization [20/2/20] pk=org_id :: org_id:i, name, active:b, created_at:ts, updated_at:ts
permission [38/38/38] pk=perm_id :: perm_id:i, resource, action, created_at:ts, updated_at:ts
role [4/4/4] pk=role_id :: role_id:i, name, created_at:ts, updated_at:ts
role_permission [76/76/76] pk=role_id,perm_id :: role_id:i→role, perm_id:i→permission, created_at:ts, updated_at:ts
user [100/15/100] pk=user_id :: user_id:i, first_name, last_name, email!, phone, role, active:b, org_id:i→organization, static_token, created_at:ts, updated_at:ts
user_role [100/15/100] pk=user_id,role_id,org_id :: user_id:i→user, role_id:i→role, org_id:i→organization, created_at:ts, updated_at:ts
user_group [18/18/18] pk=group_id :: group_id:i, name, type, active:b, org_id:i→organization, created_at:ts, updated_at:ts
user_group_member [43/6/44] pk=member_id :: group_id:i→user_group, user_id:i→user, org_id:i→organization, created_at:ts, updated_at:ts, member_id:i++
hr_profile [100/15/100] pk=hr_profile_id :: hr_profile_id:i, number!, gender, user_id:i→user, personal_email, marital_status, type, dob:ts, nationality, employment_start_date:ts, employment_end_date, manager:i→hr_profile, location_type, national_tax_id, position, created_at:ts, updated_at:ts, org_id:i→organization
topic_category [12/5/12] pk=topic_category_id :: topic_category_id:i, name, active:b, coe_type, org_id:i→organization, created_at:ts, updated_at:ts
topic_detail [35/10/35] pk=topic_detail_id :: topic_detail_id:i, active:b, name, topic_category:i→topic_category, org_id:i→organization, created_at:ts, updated_at:ts
hr_service [54/5/54] pk=hr_service_id :: hr_service_id:i, service_name, fulfillment_type, topic_detail:i→topic_detail, service_template:i→service_template, hr_criteria:i→hr_criteria, active:b, org_id:i→organization, created_at:ts, updated_at:ts
service_template [6/5/6] pk=service_template_id :: service_template_id:i, name, change_request_values:j, active:b, coe_type, org_id:i→organization, created_at:ts, updated_at:ts
hr_criteria [7/3/7] pk=hr_criteria_id :: hr_criteria_id:i, name, type, active:b, user_group:i→user_group, users:j, created_at:ts, updated_at:ts, org_id:i→organization
skill [19/8/19] pk=skill_id :: skill_id:i, name, active:b, org_id:i→organization, created_at:ts, updated_at:ts
user_skill [335/8/335] pk=user_skill_id :: skill:i→skill, user:i→user, org_id:i→organization, created_at:ts, updated_at:ts, user_skill_id:i++
hr_case [60/14/60] pk=hr_case_id :: hr_case_id:i, number!, status, hr_service:i→hr_service, opened_for:i→user, opened_by:i→user, priority, source, assigned_to:i→user, assignment_group:i→user_group, short_description, worknotes, skills:j, approval_criteria:i→hr_criteria, coe_type, approver:i→user, request_status, account_number, account_type, created_at:ts, updated_at:ts, org_id:i→organization
hr_case_task [149/5/149] pk=hr_case_task_id :: hr_case_task_id:i, number!, status, assigned_to:i→user, assignment_group:i→user_group, short_description, task_type, hr_service:i→hr_service, external_url, worknotes, active:b, parent_case:i→hr_case, org_id:i→organization, created_at:ts, updated_at:ts
checklist [90/5/90] pk=checklist_id :: checklist_item_description, checked:b, case_task_id:i→hr_case_task, org_id:i→organization, created_at:ts, updated_at:ts, checklist_id:i++
survey [6/2/6] pk=survey_id :: survey_id:i, question_1, question_2, question_3, question_4, question_5, org_id:i→organization, created_at:ts, updated_at:ts
survey_instance [25/1/25] pk=survey_instance_id :: survey_id:i→survey, case_task_id:i→hr_case_task, assigned_to:i→user, org_id:i→organization, answer_1, answer_2, answer_3, answer_4, answer_5, created_at:ts, updated_at:ts, survey_instance_id:i++
assignment_rules [8/3/8] pk=assignment_rule_id :: assignment_rule_id:i, name, based_on_skills:j, based_on_country, based_on_priority, active:b, user_group:i→user_group, users:j, org_id:i→organization, created_at:ts, updated_at:ts
escalation_rule [5/12/5] pk=escalation_rule_id :: escalation_rule_id:i, escalate_from:i→user_group, escalate_to:i→user_group, org_id:i→organization, created_at:ts, updated_at:ts
knowledge [6/5/6] pk=knowledge_id :: knowledge_id:i, kb_number, title, body, state, visibility, owner_id:i→user, created_at:ts, updated_at:ts, org_id:i→organization
hr_case_knowledge [12/4/12] pk=hr_case_kb_id :: hr_case_kb_id:i, hr_case_id:i→hr_case, knowledge_id:i→knowledge, used_as, org_id:i→organization, created_at:ts, updated_at:ts
notification [60/4/60] pk=notification_id :: notification_id:i, hr_case_id:i→hr_case, email, type, status, created_at:ts, org_id:i→organization, updated_at:ts
```

Overrides from `import.json` → `schema`:

```json
{
  "fks": {
    "escalation_rule.escalate_from": "user_group",
    "escalation_rule.escalate_to": "user_group",
    "hr_case_task.parent_case": "hr_case",
    "hr_profile.manager": "hr_profile"
  }
}
```

## Tools

| Tool | How | What it does |
|---|---|---|
| `add_new_assignment_rule` | auto (high) | create assignment_rules: set name, based_on_skills, based_on_country, based_on_priority, active, user_group, users; defaults {"based_on_priority": "planning", "active": false, "org_id": "$principal.org_id"} |
| `add_new_escalation_rule` | auto (high) | create escalation_rule: set escalate_from, escalate_to; defaults {"org_id": "$principal.org_id"} |
| `add_new_group_member` | auto (high) | create user_group_member: set group_id, user_id; defaults {"org_id": "$principal.org_id"} |
| `add_new_skill` | auto (high) | create skill: set name, active; defaults {"active": true, "org_id": "$principal.org_id"} |
| `add_new_skill_to_user` | auto (high) | create user_skill: set skill, user; defaults {"org_id": "$principal.org_id"} |
| `add_new_topic_category` | auto (high) | create topic_category: set name, coe_type, active; defaults {"active": true, "org_id": "$principal.org_id"} |
| `add_new_topic_detail` | configured | create topic_detail: set name, active, topic_category (by name); defaults {"active": true, "org_id": "$principal.org_id"} |
| `add_new_user` | auto (high) | create user: set first_name, last_name, email, phone, role, active; defaults {"active": true, "org_id": "$principal.org_id"} |
| `add_new_user_group` | auto (high) | create user_group: set name, type, active; defaults {"active": true, "org_id": "$principal.org_id"} |
| `avg_notifications_by_case` | handler | handler avg_notifications_by_case |
| `count_case_for_assignment_group` | auto (high) | count hr_case: where assignment_group=assignment_group_id, status∈statuses, priority∈priority_list, source |
| `count_case_task_for_assignment_group` | auto (high) | count hr_case_task: where assignment_group=assignment_group_id, status∈statuses |
| `count_notifications_by_case` | configured | count notification: where hr_case_id∈case_ids |
| `count_notifications_by_status` | auto (high) | aggregate notification: where status∈status; group_by ["status"] |
| `count_notifications_by_type` | auto (high) | aggregate notification: where type∈type; group_by ["type"] |
| `create_checklist` | auto (high) | create checklist: set checklist_item_description, checked, case_task_id; defaults {"checked": false, "org_id": "$principal.org_id"} |
| `create_hr_case_task` | auto (high) | create hr_case_task: set status, short_description, assigned_to (by name), assignment_group (by name), task_type, hr_service (by name), external_url, worknotes, active, parent_case; defaults {"active": true, "org_id": "$principal.org_id"} |
| `create_knowledge_article` | auto (high) | create knowledge: set title, body, state, visibility, owner_id; defaults {"state": "published", "visibility": "internal", "org_id": "$principal.org_id"} |
| `create_new_hr_case` | auto (high) | create hr_case: set status, hr_service, opened_for (by name), priority, source, assigned_to (by name), assignment_group (by name), short_description, worknotes, skills, approval_criteria, coe_type, approver (by name), request_status, account_number, account_type; defaults {"status": "draft", "priority": "planning", "opened_by": "$principal.id", "org_id": "$principal.org_id"} |
| `create_new_hr_service` | auto (high) | create hr_service: set service_name, fulfillment_type, topic_detail (by name), service_template (by name), hr_criteria (by name), active; defaults {"active": true, "org_id": "$principal.org_id"} |
| `create_new_service_template` | auto (high) | create service_template: set name, change_request_values, coe_type, active; defaults {"active": true, "org_id": "$principal.org_id"} |
| `create_survey` | auto (high) | create survey: set question_1, question_2, question_3, question_4, question_5; defaults {"org_id": "$principal.org_id"} |
| `create_survey_instance` | auto (high) | create survey_instance: set survey_id, case_task_id, assigned_to, answer_1, answer_2, answer_3, answer_4, answer_5; defaults {"org_id": "$principal.org_id"} |
| `delete_hr_service` | configured | action hr_service: by hr_service_id, service_name; when {"active": [true, 1]}; set {"active": false} |
| `delete_notifications` | configured | delete notification: where notification_id, hr_case_id, email≈email, type, status, created_atdate_eqsys_created_on, created_at<created_before, created_at>created_after |
| `fetch_hr_profile_by_number` | auto (high) | get hr_profile: by number |
| `fetch_hr_profiles` | auto (high) | list hr_profile: where gender, marital_status, type, dob, nationality, employment_start_date, employment_end_date, manager, location_type, national_tax_id, position |
| `find_group_by_name` | auto (high) | get user_group: by name |
| `find_hr_case_by_number` | auto (high) | get hr_case: by number |
| `find_hr_case_knowledge_links` | auto (high) | list hr_case_knowledge: where hr_case_kb_id, hr_case_id, knowledge_id, used_as |
| `find_hr_services` | auto (high) | list hr_service: where hr_service_id, fulfillment_type, topic_detail~topic_detail (by name), service_template~service_template (by name), hr_criteria~hr_criteria (by name), active |
| `find_my_cases_to_approve` | configured | list hr_case; where {"approver": "$principal.id", "request_status": "requested"} |
| `find_notifications` | configured | list notification: where notification_id, hr_case_id, email≈email, type, status, created_atdate_eqsys_created_on |
| `find_notifications_for_email` | auto (high) | list notification: where email≈email |
| `find_notifications_sent_for_incident` | configured | list notification: where hr_case_id |
| `get_cases_assigned_to` | configured | list hr_case: where assignment_group (by name), assigned_to (by name) |
| `get_count_of_case_priority_wise` | configured | aggregate hr_case: where priority∈priority_list; group_by ["priority"] |
| `get_hr_profile_by_id` | auto (high) | get hr_profile: by hr_profile_id |
| `get_hr_profile_by_personal_email` | auto (high) | get hr_profile: by personal_email≈personal_email |
| `get_hr_service_by_name` | auto (high) | get hr_service: by service_name |
| `get_service_template_by_name` | auto (high) | get service_template: by name |
| `get_service_templates` | auto (high) | list service_template: where service_template_id, name~name, active, coe_type |
| `get_topic_categories` | auto (high) | list topic_category: where topic_category_id, name~name, active, coe_type |
| `get_topic_details` | auto (high) | list topic_detail: where topic_detail_id, name~name, active, topic_category~topic_category (by name) |
| `get_user` | auto (high) | get user: by user_id |
| `get_user_using_email` | auto (high) | get user: by email≈email |
| `get_user_using_name` | auto (high) | get user: by first_name, last_name |
| `get_users_hr_profile` | auto (high) | get hr_profile: by user_id |
| `link_knowledge_to_hr_case` | auto (high) | create hr_case_knowledge: set hr_case_id, knowledge_id, used_as; defaults {"used_as": "suggested", "org_id": "$principal.org_id"} |
| `list_assignment_rules` | auto (high) | list assignment_rules: where assignment_rule_id, name~name, based_on_skills, based_on_country, based_on_priority, active, user_group, users; size limit |
| `list_checklists` | auto (high) | list checklist: where checklist_id, checklist_item_description~checklist_item_description, checked, case_task_id |
| `list_escalation_rules` | auto (high) | list escalation_rule: where escalation_rule_id, escalate_from, escalate_to |
| `list_group_members` | auto (high) | list user_group_member: where group_id, member_id, user_id |
| `list_hr_case_tasks` | auto (high) | list hr_case_task: where hr_case_task_id, number, status, assigned_to (by name), assignment_group (by name), task_type, hr_service (by name), external_url~external_url, short_description~short_description, worknotes~worknotes, active, parent_case |
| `list_hr_cases` | auto (high) | list hr_case: where hr_case_id, number, status, hr_service (by name), opened_for (by name), opened_by (by name), priority, source, assigned_to (by name), assignment_group (by name), short_description~short_description, worknotes~worknotes, skills∈skills, approval_criteria (by name), coe_type, approver (by name), request_status, account_number~account_number, account_type, created_at>created_after, created_at<created_before; size limit |
| `list_hr_criteria` | auto (high) | list hr_criteria: where hr_criteria_id, name~name, type, active, user_group, users, created_at<created_before, created_at>created_after |
| `list_skills` | auto (high) | list skill: where skill_id, name~name, active, created_at<created_before, created_at>created_after |
| `list_survey_instances` | auto (high) | list survey_instance: where survey_instance_id, survey_id, case_task_id, assigned_to, answer_1~answer_1, answer_2~answer_2, answer_3~answer_3, answer_4~answer_4, answer_5~answer_5 |
| `list_surveys` | auto (high) | list survey: where survey_id, question_1~question_1, question_2~question_2, question_3~question_3, question_4~question_4, question_5~question_5 |
| `list_user_groups` | auto (high) | list user_group: where group_id, name, active, type |
| `list_user_skills` | auto (high) | list user_skill: where user_skill_id, skill, user, created_at<created_before, created_at>created_after |
| `list_users` | auto (high) | list user: where role∈roles, active, email~email_like, first_name~first_name_like, last_name~last_name_like; size limit; offset offset; sort order_by; direction order_direction |
| `offboard_hr_profile` | configured | action hr_profile: by hr_profile_id, number, personal_email≈personal_email, user_id; set {"employment_end_date": "$today"} |
| `offboard_hr_profiles` | handler | handler offboard_hr_profiles |
| `onboard_new_hr_profile` | handler | create hr_profile: set user_id, personal_email, national_tax_id, gender, marital_status, type, dob, nationality, employment_start_date, employment_end_date, manager, location_type, position; defaults {"org_id": "$principal.org_id"} |
| `register_hr_criteria` | handler | create hr_criteria: set name, type, active, user_group, users; defaults {"active": true, "org_id": "$principal.org_id"} |
| `remove_escalation_rule` | auto (high) | delete escalation_rule: by escalation_rule_id |
| `remove_group_membership` | auto (low) | delete user_group_member: where group_id, user_id — table is a close call: user_group_member (0.5875) vs user_group (0.4083) |
| `remove_knowledge_link_to_hr_case` | auto (high) | delete hr_case_knowledge: where hr_case_kb_id, hr_case_id, knowledge_id, used_as |
| `remove_user_skills` | auto (high) | delete user_skill: by user_skill_id |
| `retrieve_knowledge_articles` | auto (high) | list knowledge: where knowledge_id, kb_number, title, body, state, visibility, owner_id, created_at<created_before, created_at>created_after |
| `send_notification` | auto (high) | create notification: set hr_case_id, email, type, status; defaults {"org_id": "$principal.org_id"} |
| `update_assignment_rules` | auto (high) | update assignment_rules: by assignment_rule_id; set name, based_on_skills, based_on_country, based_on_priority, active, user_group, users |
| `update_checklist` | auto (high) | update checklist: by checklist_id; set checklist_item_description, checked, case_task_id |
| `update_hr_case` | configured | update hr_case: by hr_case_id, number; set status, hr_service, opened_for (by name), priority, source, assigned_to (by name), assignment_group (by name), short_description, worknotes, skills, approval_criteria, coe_type, approver (by name), request_status, account_number, account_type; ignore created_before, created_after |
| `update_hr_case_task` | auto (high) | update hr_case_task: by hr_case_task_id; set number, status, assigned_to (by name), assignment_group (by name), task_type, hr_service (by name), external_url, short_description, worknotes, active, parent_case |
| `update_hr_criteria` | handler | update hr_criteria: by hr_criteria_id; set name, type, active, user_group, users |
| `update_hr_profile` | handler | update hr_profile: by hr_profile_id, number, user_id; set personal_email, gender, marital_status, type, dob, nationality, employment_start_date, employment_end_date, manager, location_type, position, national_tax_id |
| `update_hr_service` | auto (high) | update hr_service: by hr_service_id; set service_name, fulfillment_type, topic_detail (by name), service_template (by name), hr_criteria (by name), active |
| `update_knowledge_article` | auto (high) | update knowledge: by knowledge_id, kb_number; set title, body, state, visibility, owner_id |
| `update_notification` | auto (high) | update notification: by notification_id; set hr_case_id, email, type, status |
| `update_service_template` | auto (high) | update service_template: by service_template_id; set name, change_request_values, coe_type, active |
| `update_skill` | auto (high) | update skill: by skill_id; set name, active |
| `update_survey` | auto (high) | update survey: by survey_id; set question_1, question_2, question_3, question_4, question_5 |
| `update_survey_instance` | auto (high) | update survey_instance: by survey_instance_id; set survey_id, case_task_id, assigned_to, answer_1, answer_2, answer_3, answer_4, answer_5 |
| `update_topic_category` | auto (high) | update topic_category: by topic_category_id; set name, coe_type, active |
| `update_topic_detail` | auto (high) | update topic_detail: by topic_detail_id; set name, active, topic_category (by name) |
| `update_user_details` | auto (high) | update user: by user_id; set email, first_name, last_name, phone, role, active |
| `update_user_group` | auto (high) | update user_group: by group_id; set name, type, active |
