# Import report — freshdesk

Written by `gymctl import-mcp`. It records what was read, what was decided automatically and what a person
decided in `import.json` / `tools/handlers.py`. Re-running the import rewrites this file.

## Summary

- Tools: **84**
- Tables: **63**
- Seed databases: **2** (`db_1774940792871_o9fw8qexo`, `db_1775155211069_3tm4a2grm`)
- Bound auto (high): **12**
- Bound auto (medium): **6**
- Bound configured: **34**
- Bound handler: **32**
- Unresolved: **0**
- Tool tests on the default database: **220 passed, 0 failed, 0 skipped** (220 cases)

## Seed databases

| Id | Name | Exported | Latest record | Rows | Tables |
|---|---|---|---|---:|---:|
| `db_1774940792871_o9fw8qexo` | Seed_31_03_2026 | 2026-03-31 07:07:27 | 2026-03-31 12:06:12 | 18,096 | 63 |
| `db_1775155211069_3tm4a2grm` | freshdesk_seed_02_04_26 | 2026-04-02 18:40:37 | 2026-04-02 21:46:10 | 21,490 | 61 |

## Table layout (inferred)

`i` whole number, `n` number, `b` true/false, `ts` time stamp, `d` date, `j` JSON, `→` reference, `!` unique, `++` numbered automatically.

```
users [100/100] pk=id :: id:i, email!, api_key, is_active:b, is_admin:b, created_at:ts, updated_at:ts
roles [4/4] pk=id :: id:i, name, description, default:b, created_at:ts, updated_at:ts
products [200/200] pk=id :: id:i, name, description, created_at:ts, updated_at:ts
canned_response_folders [88/88] pk=id :: id:i, name, created_at:ts, updated_at:ts
business_hours [15/15] pk=id :: id:i, name, description, is_default:b, time_zone, created_at:ts, updated_at:ts
business_hour_schedules [54/58] pk=id :: id:i, business_hour_id:i→business_hours, day_of_week, start_time, end_time, created_at:ts, updated_at:ts
business_hour_holidays [121/135] pk=id :: id:i, business_hour_id:i→business_hours, holiday_name, holiday_date:ts, created_at:ts, updated_at:ts
email_settings [1/1] pk=id :: id:i, personalized_email_replies:i, create_requester_using_reply_to:i, allow_agent_to_initiate_conversation:b, original_sender_as_requester_for_forward:i, created_at:ts, updated_at:ts
helpdesk_settings [1/1] pk=id :: id:i, account_name, account_url, helpdesk_name, default_locale, time_zone, date_format, time_format, currency, email_settings:j, portal_settings:j, ticket_settings:j, security_settings:j, business_hours:j, features:j, created_at:ts, updated_at:ts
admin_groups [20/20] pk=id :: id:i, name, description, type, escalate_to:i→agents, unassigned_for, agent_ids:j, business_calendar_id:i→business_hours, sync_status, allow_agents_to_change_availability:b, automatic_agent_assignment:j, created_at:ts, updated_at:ts
companies [50/50] pk=id :: id:i, name, description, note, custom_fields:j, domains:j, health_score, account_tier, renewal_date:d, industry, lookup_parameter, created_at:ts, updated_at:ts
groups [20/20] pk=id :: id:i, name, description, auto_ticket_assign:i, business_hour_id:i→business_hours, escalate_to:i→agents, unassigned_for, created_at:ts, updated_at:ts
sla_policies [10/10] pk=id :: id:i, name, description, active:b, is_default:b, position:i, created_at:ts, updated_at:ts
sla_policy_targets [40/40] pk=id :: id:i, policy_id:i→sla_policies, priority:i, respond_within:i, resolve_within:i, business_hours:b, escalation_enabled:b
sla_policy_applicable_to [10/10] pk=id :: id:i, policy_id:i→sla_policies, company_ids:j, group_ids:j, sources:j, source_infos:j, ticket_types:j, product_ids:j
solution_categories [30/30] pk=id :: id:i, name, description, visible_in_portals:j, created_at:ts, updated_at:ts
forum_categories [20/20] pk=id :: id:i, name, description, created_at:ts, updated_at:ts
forums [30/30] pk=id :: id:i, name, description, forum_category_id:i→forum_categories, forum_type:i, forum_visibility:i, position:i, posts_count:i, topics_count:i, company_ids:j, created_at:ts, updated_at:ts
skills [50/50] pk=id :: id:i, name, rank:i, match_type, created_at:ts, updated_at:ts
forum_followers [438/507] pk=id :: id:i, forum_id:i→forums, user_id:i→users, created_at:ts, updated_at:ts
email_configs [50/50] pk=id :: id:i, name, group_id:i→groups, product_id:i→products, reply_email, to_email, primary_role:i, active:b, created_at:ts, updated_at:ts
email_mailboxes [40/40] pk=id :: id:i, name, support_email, group_id:i→groups, product_id:i→products, default_reply_email:i, active:b, mailbox_type, custom_mailbox:j, freshdesk_mailbox:j, created_at:ts, updated_at:ts
skill_conditions [49/50] pk=id :: id:i, skill_id:i→skills, resource_type, field_name, operator, value, nested_fields:j, created_at:ts, updated_at:ts
contacts [100/100] pk=id :: id:i, user_id:i→users, active:b, deleted:b, name, other_emails:j, phone, mobile, job_title, language, time_zone, description, twitter_id, unique_external_id, address, city, state, postal_code, country, last_login_at:ts, company_id:i→companies, view_all_tickets:b, tags:j, custom_fields:j, contact_type, social_handler:j, lookup_parameter, created_at:ts, updated_at:ts
contact_avatars [76/73] pk=id :: id:i, contact_id:i→contacts, avatar_url, content_type, name, size:i, created_at:ts, updated_at:ts
contact_devices [28/32] pk=id :: id:i, contact_id:i→contacts, device_type, device_make, device_model, app_version, os, os_version
contacts_other_companies [53/51] pk=contact_id,company_id :: contact_id:i→contacts, company_id:i→companies
solution_folders [50/50] pk=id :: id:i, category_id:i→solution_categories, name, description, parent_folder_id:i→solution_folders, hierarchy:j, articles_count:i, sub_folders_count:i, visibility:i, company_ids:j, contact_segment_ids:j, company_segment_ids:j, created_at:ts, updated_at:ts
agents [82/80] pk=id :: id:i, contact_id:i→contacts, available:b, available_since:ts, occasional:b, type, ticket_scope:i, signature, focus_mode:b, created_at:ts, updated_at:ts
sla_policy_escalation_response [1/3] pk=policy_id :: policy_id:i→sla_policies, escalation_time:i, agent_ids:j
sla_policy_escalation_levels [3/5] pk=id :: id:i, policy_id:i→sla_policies, level:i, escalation_time:i, agent_ids:j
topics [522/745] pk=id :: id:i, title, forum_id:i→forums, user_id:i→users, locked:b, published:i, stamp_type, replied_by:i→users, posts_count:i, hits:i, user_votes:i, merged_topic_id, sticky:i, message, replied_at:ts, created_at:ts, updated_at:ts
canned_responses [250/250] pk=id :: id:i, title, content, content_html, folder_id:i→canned_response_folders, visibility:i, group_ids:j, attachments:j, created_at:ts, updated_at:ts
topic_followers [3565/4960] pk=id :: id:i, topic_id:i→topics, user_id:i→users, created_at:ts, updated_at:ts
automations [25/25] pk=id :: id:i, name, description, actions:j, private:b, created_at:ts, updated_at:ts
automation_rules [75/75] pk=id :: id:i, name, description, position:i, active:b, automation_type_id:i, performer_type:i, performer_member_ids:j, operator, meta:j, outdated:i, last_updated_by:i→users, affected_tickets_count:i, summary:j, created_at:ts, updated_at:ts
automation_rule_events [75/102] pk=id :: id:i, rule_id:i→automation_rules, position:i, field_name, from_value, to_value, value, from_nested_field:j, to_nested_field:j
automation_condition_sets [100/101] pk=id :: id:i, rule_id:i→automation_rules, position:i, name, match_type
automation_condition_properties [334/317] pk=id :: id:i, condition_set_id:i→automation_condition_sets, position:i, resource_type, field_name, operator, value, business_hours_id:i→business_hours, case_sensitive:i, nested_fields:j, associated_fields:j, related_conditions:j
automation_rule_actions [98/125] pk=id :: id:i, rule_id:i→automation_rules, position:i, field_name, value:j, email_to:i, email_subject, email_body, api_key, auth_header:j, custom_headers:j, content:j, request_type, url, note_body, notify_agents:j, nested_fields:j, fwd_to:j, fwd_cc, fwd_bcc, fwd_note_body, push_to, slack_text, office365_text, resource_type
skill_agents [262/223] pk=skill_id,agent_id :: skill_id:i→skills, agent_id:i→agents
surveys [20/20] pk=id :: id:i, title, state, created_at:ts, updated_at:ts
survey_questions [65/50] pk=id :: id:i, survey_id:i→surveys, question_key, label, position:i
survey_question_ratings [255/196] pk=id :: id:i, question_id:i→survey_questions, rating_value:i
tickets [500/500] pk=id :: id:i, requester_id:i→contacts, name, email, phone, facebook_id, twitter_id, unique_external_id, company_id:i→companies, subject, type, status:i, priority:i, source:i, description, description_text, responder_id:i→agents, group_id:i→groups, product_id:i→products, email_config_id:i→email_configs, parent_id:i→tickets, internal_agent_id:i→agents, internal_group_id:i→groups, cc_emails:j, fwd_emails:j, reply_cc_emails:j, to_emails:j, deleted:b, urgent:b, spam:b, is_escalated:b, fr_escalated:i, archived:b, due_by:ts, fr_due_by:ts, custom_fields:j, lookup_parameter, tags:j, created_at:ts, updated_at:ts
conversations [2065/2003] pk=id :: id:i, body_text, body, ticket_id:i→tickets, user_id:i→users, incoming:b, private:b, from_email, support_email, to_emails:j, cc_emails:j, bcc_emails, source:i, structured_body:j, created_at:ts, updated_at:ts
conversation_attachments [446/426] pk=id :: id:i, conversation_id:i→conversations, file_name, file_type, file_url, file_size:i, created_at:ts, updated_at:ts
outbound_emails [10/9] pk=id :: id:i, ticket_id:i→tickets, email_config_id:i→email_configs, subject, description, type, status:i, priority:i, custom_fields:j, attachments:j, group_id:i→groups, due_by:ts, fr_due_by:ts, created_at:ts, updated_at:ts
watchers [752/724] pk=id :: id:i, ticket_id:i→tickets, user_id:i→users, created_at:ts, updated_at:ts
forward_tickets [227/226] pk=id :: id:i, ticket_id:i→tickets, body, body_text, incoming:b, private:b, agent_id:i, support_email, from_email, source:i, include_quoted_text:i, include_original_attachments:i, to_emails:j, cc_emails:j, bcc_emails:j, created_at:ts, updated_at:ts
ticket_attachments [455/511] pk=id :: id:i, ticket_id:i→tickets, forward_ticket_id:i→forward_tickets, file_name, file_type, file_url, file_size:i, content_id, inline:i, created_at:ts, updated_at:ts
ticket_summaries [100/100] pk=id :: id:i, ticket_id:i→tickets, body, body_text, user_id:i→users, last_edited_user_id:i→users, last_edited_at:ts, attachments:j, cloud_files:j, created_at:ts, updated_at:ts
ticket_accesses [429/448] pk=id :: id:i, ticket_id:i→tickets, user_ids:j, created_at:ts, updated_at:ts
solution_folder_translations [33/0] pk=id :: id:i, folder_id:i, language_code, name, description, created_at:ts, updated_at:ts
time_entries [1211/1198] pk=id :: id:i, agent_id:i→agents, ticket_id:i→tickets, company_id:i→companies, note, time_spent, billable:b, timer_running:b, start_time:ts, executed_at:ts, created_at:ts, updated_at:ts
agent_roles [196/124] pk=agent_id,role_id :: agent_id:i→agents, role_id:i→roles
solution_articles [155/160] pk=id :: id:i, agent_id:i→agents, category_id:i→solution_categories, folder_id:i→solution_folders, title, description, description_text, hierarchy:j, hits:i, type:i, status:i, seo_data:j, tags:j, thumbs_down:i, thumbs_up:i, path, modified_by:i→agents, language_id:i, created_at:ts, updated_at:ts
comments [2747/4263] pk=id :: id:i, body_text, body, topic_id:i→topics, forum_id:i→forums, user_id:i→users, answer:i, published:i, spam:b, trash:i, created_at:ts, updated_at:ts
threads [150/251] pk=id :: id:i, type, title, created_by, updated_by, parent:j, anchor:j, participants:j, linked_object, additional_info:j, is_read:b, created_at:ts, updated_at:ts
message_threads [450/753] pk=id :: id:i, body, body_text, thread_id:i→threads, created_by, attachment_ids:j, inline_attachment_ids:j, participants:j, edited:i, source:i, additional_info:j, created_at:ts, updated_at:ts
solution_category_translations [30/0] pk=id :: id:i, category_id:i→solution_categories, language_code, name, description, created_at:ts, updated_at:ts
satisfaction_ratings [139/139] pk=id :: id:i, survey_id:i→surveys, user_id:i→users, agent_id:i→agents, group_id:i→groups, ticket_id:i→tickets, feedback, questions:j, ratings:j, created_at:ts, updated_at:ts
agent_groups [521/543] pk=agent_id,group_id :: agent_id:i→agents, group_id:i→groups
```

Overrides from `import.json` → `schema`:

```json
{
  "fks": {
    "tickets.requester_id": "contacts",
    "tickets.responder_id": "agents",
    "tickets.internal_agent_id": "agents",
    "tickets.internal_group_id": "groups",
    "groups.escalate_to": "agents",
    "admin_groups.escalate_to": "agents",
    "admin_groups.business_calendar_id": "business_hours",
    "solution_folders.parent_folder_id": "solution_folders",
    "solution_articles.folder_id": "solution_folders",
    "solution_articles.modified_by": "agents",
    "ticket_summaries.last_edited_user_id": "users",
    "topics.replied_by": "users",
    "automation_rules.last_updated_by": "users",
    "sla_policy_escalation_response.policy_id": "sla_policies"
  }
}
```

## Tools

| Tool | How | What it does |
|---|---|---|
| `add_contact_to_company` | handler | handler add_contact_to_company |
| `add_ticket_access` | handler | handler add_ticket_access |
| `bulk_update_tickets` | handler | handler bulk_update_tickets |
| `create_admin_group` | auto (high) | create admin_groups: set name, description, type, escalate_to, unassigned_for, agent_ids, business_calendar_id, allow_agents_to_change_availability, automatic_agent_assignment; defaults {"allow_agents_to_change_availability": false} |
| `create_agent` | handler | handler create_agent |
| `create_automation_rule` | handler | handler create_automation_rule |
| `create_canned_response` | auto (high) | create canned_responses: set title, content_html, folder_id, visibility, group_ids, attachments; defaults {"visibility": 0} |
| `create_company` | configured | create companies: set name, description, domains, note, custom_fields, health_score, account_tier, renewal_date, industry, lookup_parameter |
| `create_contact` | handler | create contacts: set name, phone, mobile, twitter_id, unique_external_id, other_emails, company_id, view_all_tickets, address, custom_fields, description, job_title, language, tags, time_zone, lookup_parameter, social_handler; ignore email, avatar; children other_companies; defaults {"active": true, "deleted": false, "language": "en", "contact_type": "Contact", "view_all_tickets": false} |
| `create_forum` | handler | create forums: set forum_category_id←category_id, name, description, forum_type, forum_visibility, company_ids; defaults {"posts_count": 0, "topics_count": 0} |
| `create_forum_category` | auto (high) | create forum_categories: set name, description |
| `create_group` | configured | create groups: set name, description, auto_ticket_assign, escalate_to, unassigned_for; children agent_ids; defaults {"auto_ticket_assign": 0, "unassigned_for": "30m"} |
| `create_note_to_ticket` | handler | handler create_note_to_ticket |
| `create_reply_to_ticket` | handler | handler create_reply_to_ticket |
| `create_skill` | configured | create skills: set name, match_type; children agents, conditions; defaults {"match_type": "all"} |
| `create_sla_policy` | handler | handler create_sla_policy |
| `create_solution_article` | handler | create solution_articles: set folder_id, title, description, status, seo_data, tags; defaults {"type": 1, "hits": 0, "thumbs_up": 0, "thumbs_down": 0} |
| `create_solution_category` | auto (high) | create solution_categories: set name, description, visible_in_portals |
| `create_solution_folder` | handler | create solution_folders: set category_id←id, name, description, parent_folder_id, visibility, company_ids, contact_segment_ids, company_segment_ids; defaults {"visibility": 1, "articles_count": 0, "sub_folders_count": 0} |
| `create_ticket` | handler | create tickets: set name, requester_id, email, facebook_id, phone, twitter_id, unique_external_id, subject, type, status, priority, description, responder_id, cc_emails, custom_fields, due_by, email_config_id, fr_due_by, group_id, parent_id, product_id, source, tags, company_id, internal_agent_id, internal_group_id, lookup_parameter; ignore attachments, related_ticket_ids; defaults {"status": 2, "priority": 1, "source": 2, "deleted": false, "spam": false, "urgent": false, "is_escalated": false, "fr_escalated": false, "archived": false} |
| `create_time_entry_for_ticket` | handler | create time_entries: set ticket_id, agent_id, note, time_spent, billable, timer_running, start_time, executed_at; defaults {"billable": true} |
| `delete_agent` | configured | delete agents: by id=agent_id |
| `delete_company` | configured | delete companies: by id |
| `delete_contact` | configured | action contacts: by id=contact_id; when {"deleted": [false, 0]}; set {"deleted": true} |
| `delete_conversation` | configured | delete conversations: by id; cascade ["conversation_attachments.conversation_id"] |
| `delete_group` | configured | delete groups: by id |
| `delete_ticket` | configured | action tickets: by id; when {"deleted": [false, 0]}; set {"deleted": true} |
| `filter_contacts` | configured | list contacts: fielded_filter query; page page; where {"deleted": false} |
| `get_agent` | configured | get agents: by id=agent_id |
| `get_archived_ticket` | configured | get tickets: by id; where {"archived": true} |
| `get_archived_ticket_conversations` | handler | list conversations: where ticket_id=id |
| `get_business_hour` | configured | get business_hours: by id |
| `get_canned_response` | auto (high) | get canned_responses: by id |
| `get_company` | auto (high) | get companies: by id |
| `get_company_by_name` | configured | get companies: by name≈name |
| `get_contact` | configured | get contacts: by id |
| `get_contact_by_email` | configured | get contacts: by user_id=email (by name) |
| `get_conversations_of_a_ticket` | handler | list conversations: where ticket_id=id; page page |
| `get_group` | configured | get groups: by id |
| `get_role` | auto (high) | get roles: by id |
| `get_satisfaction_ratings` | configured | list satisfaction_ratings: where ticket_id |
| `get_skill` | configured | get skills: by id |
| `get_ticket_access` | handler | handler get_ticket_access |
| `get_ticket_by_id` | handler | get tickets: by id; expand include |
| `get_ticket_summary` | configured | get ticket_summaries: by ticket_id=id |
| `get_watchers` | auto (high) | list watchers: where ticket_id |
| `list_admin_groups` | auto (medium) | list admin_groups |
| `list_agents` | configured | list agents: where contact_id=email (by name), contact_id=mobile (by name), contact_id=phone (by name); preset state; size per_page; page page |
| `list_all_groups` | configured | list groups |
| `list_all_solution_categories` | auto (medium) | list solution_categories |
| `list_all_tickets` | handler | list tickets: page page; size per_page; where updated_at>=updated_since, requester_id, email≈email, unique_external_id, company_id; ignore include; preset filter; odata_orderby order_by; direction order_type |
| `list_automation_rules` | handler | list automation_rules: where automation_type_id |
| `list_business_hours` | auto (medium) | list business_hours |
| `list_canned_response_folders` | auto (medium) | list canned_response_folders |
| `list_companies` | auto (high) | list companies: where updated_at>=updated_since |
| `list_contacts` | configured | list contacts: where user_id=email (by name), mobile, phone, company_id, contact_type≈contact_type, updated_at>=updated_since; preset state; page page; size per_page |
| `list_folders_in_solution_category` | auto (high) | list solution_folders: where category_id |
| `list_forum_categories` | auto (medium) | list forum_categories |
| `list_forums_in_category` | handler | list forums: where forum_category_id=id |
| `list_responses_in_canned_response_folder` | handler | list canned_responses: where folder_id=id |
| `list_roles` | auto (medium) | list roles |
| `list_skills` | configured | list skills |
| `list_sla_policies` | configured | list sla_policies |
| `make_agent` | handler | handler make_agent |
| `merge_tickets` | handler | handler merge_tickets |
| `modify_agents_in_group` | handler | handler modify_agents_in_group |
| `restore_contact` | configured | action contacts: by id; when {"deleted": [true, 1]}; set {"deleted": false} |
| `restore_ticket` | configured | action tickets: by id; when {"deleted": [true, 1]}; set {"deleted": false} |
| `search_agents` | configured | list agents: ignore term |
| `search_companies` | configured | list companies: fielded_filter query; page page |
| `search_contacts` | configured | list contacts: where nameword_prefixterm; where {"deleted": false} |
| `search_tickets` | configured | list tickets: fielded_filter query; page page; where {"deleted": false, "spam": false} |
| `update_admin_group` | auto (high) | update admin_groups: by id; set name, description, type, escalate_to, unassigned_for, agent_ids, business_calendar_id, allow_agents_to_change_availability, automatic_agent_assignment |
| `update_agent` | handler | update agents: by id=agent_id; set occasional, signature, ticket_scope, focus_mode; children skill_ids, group_ids, role_ids; ignore email, language, time_zone |
| `update_canned_response` | auto (high) | update canned_responses: by id; set title, content_html, folder_id, visibility, group_ids, attachments |
| `update_company` | configured | update companies: by id; set name, description, domains, note, custom_fields, health_score, account_tier, renewal_date, industry, lookup_parameter |
| `update_contact` | handler | update contacts: by id; set name, phone, mobile, twitter_id, unique_external_id, other_emails, company_id, view_all_tickets, address, custom_fields, description, job_title, language, tags, time_zone, social_handler, lookup_parameter; ignore email, avatar; children other_companies |
| `update_conversation` | handler | update conversations: by id; set body; ignore attachments |
| `update_group` | configured | update groups: by id; set name, description, auto_ticket_assign, escalate_to, unassigned_for; children agent_ids |
| `update_skill` | configured | update skills: by id; set name, rank, match_type; children agents, conditions |
| `update_solution_article` | handler | update solution_articles: by id; set agent_id, title, description, status, seo_data, tags |
| `update_ticket` | handler | update tickets: by id; set name, requester_id, email, facebook_id, phone, twitter_id, unique_external_id, subject, type, status, priority, description, responder_id, custom_fields, due_by, email_config_id, fr_due_by, group_id, parent_id, product_id, source, tags, company_id, internal_agent_id, internal_group_id, lookup_parameter; ignore attachments; when {"deleted": [false, 0], "spam": [false, 0]} |
| `update_ticket_summary` | handler | handler update_ticket_summary |
| `watch_ticket` | handler | create watchers: set ticket_id, user_id |
