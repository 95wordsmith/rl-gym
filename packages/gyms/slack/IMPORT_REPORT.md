# Import report — slack

Written by `gymctl import-mcp`. It records what was read, what was decided automatically and what a person
decided in `import.json` / `tools/handlers.py`. Re-running the import rewrites this file.

## Summary

- Tools: **257**
- Tables: **71**
- Seed databases: **1** (`db_1768305520001_q802uacn2`)
- Bound handler: **257**
- Unresolved: **0**

## Seed databases

| Id | Name | Exported | Latest record | Rows | Tables |
|---|---|---|---|---:|---:|
| `db_1768305520001_q802uacn2` | anthony_task_216 | 2026-01-13 11:58:56 | 2025-12-11 06:09:22 | 2,668 | 71 |

## Table layout (inferred)

`i` whole number, `n` number, `b` true/false, `ts` time stamp, `d` date, `j` JSON, `→` reference, `!` unique, `++` numbered automatically.

```
slack_users [100] pk=id :: id, name, real_name, is_bot, is_deactivated:b, expiration_date, is_app_user:b, team_id→slack_teams, deleted:b, color, is_email_confirmed:b, tz, tz_label, tz_offset, is_admin:b, is_owner:b, is_primary_owner:b, is_restricted:b, is_ultra_restricted:b, who_can_share_contact_card, updated, profile_data:j, bot_id, api_app_id, always_active, token, created_at:ts, last_synced:ts
slack_teams [24] pk=id :: id, name, domain, email_domain, description, discoverability, icon:j, enterprise_id→slack_enterprises, enterprise_name, is_verified:b, is_paid:b, date_created:ts, created_at:ts, last_synced:ts, updated_at:ts, salesforce_object_id
slack_user_groups [40] pk=id :: id, team_id→slack_teams, enterprise_id→slack_enterprises, name, description, handle, is_external:b, is_active:b, auto_type, member_count, user_ids:j, date_create, date_update, created_at:ts, updated_at:ts
slack_usergroup_channels [40] pk=id :: id, usergroup_id, channel_id→slack_channels, team_id→slack_teams, is_default:b, added_by, added_at:ts, created_at:ts, updated_at:ts
slack_usergroup_teams [40] pk=id :: id, usergroup_id, team_id→slack_teams, enterprise_id→slack_enterprises, auto_provisioned:i, added_by, added_at:ts, created_at:ts, updated_at:ts
slack_channels [80] pk=id :: id, name, team_id→slack_teams, is_channel:b, is_group:b, is_im:b, is_mpim:b, is_private:b, is_archived:b, is_general:b, unlinked, name_normalized, is_shared:b, is_org_shared:b, is_pending_ext_shared:b, pending_shared:j, context_team_id→slack_teams, updated, parent_conversation, creator→slack_users, is_ext_shared:b, shared_team_ids:j, pending_connected_team_ids:j, internal_team_ids:j, is_member:b, last_read, topic:j, purpose:j, previous_names:j, num_members, locale, user_id→slack_users, original_connected_host_id→slack_teams, original_connected_channel_id→slack_channels, is_policy_enabled:b, duration_days:i, created_at:ts, updated_at:ts, salesforce_object_id, salesforce_org_id, is_salesforce_linked:b
slack_remote_files [5] pk=id :: id, external_id, external_url, title, filetype, indexable_file_contents, preview_image, created_by, created_at:ts, updated_at:ts
slack_bookmarks [40] pk=id :: id, channel_id→slack_channels, title, type, link, emoji, entity_id, access_level, parent_id, quip_section_id, icon_url, created_at:ts, updated_at:ts, rank, last_updated_by_user_id, last_updated_by_team_id, shortcut_id, app_id
slack_messages [600] pk=channel,ts :: ts:n, channel→slack_channels, user→slack_users, text, thread_ts:n, reply_count:i, reply_users_count:i, latest_reply:n, reply_users:j, replies:j, subscribed:i, last_read:n, unread_count:i, type, subtype, hidden:i, deleted_ts, event_ts, bot_id, username, icons:j, inviter, topic, purpose, name, old_name, members:j, created_at:ts, updated_at:ts
slack_api_calls [40] pk=id :: id, method, url, request_params:j, response_data:j, status_code, success:i, error_message, timestamp:ts, response_time_ms
slack_user_sessions [40] pk=id :: id, session_id, user_id→slack_users, team_id→slack_teams, session_type, session_status, ip_address, user_agent, device_info:j, desktop_app_browser_quit:i, location:j, created_at:ts, last_activity:ts, expires_at:ts, is_active:b, updated_at:ts
slack_user_unsupported_versions [40] pk=id :: id, user_id→slack_users, team_id→slack_teams, client_version, platform, status, last_seen:ts, recommended_version, security_risk, update_required:b, compliance_status, created_at:ts, updated_at:ts
slack_functions [40] pk=id :: id, name, description, callback_id, app_id→slack_apps, team_id→slack_teams, enterprise_id→slack_enterprises, created_by→slack_users, created_at, updated_at, status, version, runtime, timeout, memory_limit, triggers:j, permissions:j, is_public:b, execution_count, last_executed, error_count, success_rate:n, input_parameters:j, output_parameters:j, is_distributed:b, db_created_at:ts, db_updated_at:ts
log_levels [6] pk=name :: name, level:i, description, is_active:b, created_at:ts, updated_at:ts
slack_function_permissions [40] pk=id :: id, function_id→slack_functions, user_id→slack_users, permission, description, required:i, scope, granted:i, created_at:ts, updated_at:ts, granted_at, granted_by
slack_function_executions [40] pk=id :: id, function_id→slack_functions, execution_id, trigger_type, trigger_data:j, status, start_time, end_time, duration_ms, result:j, error_message, logs, user_id→slack_users, team_id→slack_teams, channel_id→slack_channels, created_at:ts
slack_function_grants [40] pk=id :: id, function_id→slack_functions, permission, granted_by, granted_at, grant_reason, team_id→slack_teams, enterprise_id→slack_enterprises, created_at:ts
slack_shared_invites [40] pk=id :: id, channel_name, channel_id→slack_channels, invite_id→slack_invites, team_id→slack_teams, target_team_id→slack_teams, inviter_id→slack_users, is_private:b, free_trial_accepted:b, status, implicit_approval:i, created_at:ts, updated_at:ts
slack_invite_requests [40] pk=id :: id, team_id→slack_teams, enterprise_id→slack_enterprises, email!, first_name, last_name, message, status, requested_at, processed_at, requester_ids, processed_by, approval_reason, invite_sent:i, invite_sent_at, db_created_at:ts, db_updated_at:ts
slack_invites [40] pk=id :: id, team_id→slack_teams, enterprise_id→slack_enterprises, email!, inviter_id→slack_users, invite_request_id→slack_invite_requests, status, date_created, date_resent, date_expires, date_accepted, is_restricted:b, is_ultra_restricted:b, is_domain_matched:b, real_name, is_bouncing:b, bounce_reason, db_created_at:ts, db_updated_at:ts
slack_invite_request_channels [40] pk=id :: id, invite_request_id→slack_invite_requests, channel_id→slack_channels, created_at:ts
slack_invite_channels [40] pk=id :: id, invite_id→slack_invites, channel_id→slack_channels, created_at:ts
slack_apps [40] pk=id :: id, name, description, help_url, privacy_policy_url, app_homepage_url, app_directory_url, is_app_directory_approved:b, is_internal:b, developer_type, socket_mode_enabled:b, additional_info, created_at:ts, updated_at:ts
slack_app_scopes [40] pk=id :: id, app_id→slack_apps, name, description, is_sensitive:b, token_type, created_at:ts, updated_at:ts
slack_app_icons [40] pk=id :: id, app_id→slack_apps, size, url, created_at:ts
slack_app_requests [40] pk=id :: id, app_id→slack_apps, enterprise_id→slack_enterprises, team_id→slack_teams, user_id→slack_users, user_name, user_email, team_name, team_domain, message, is_user_app_collaborator:b, status, date_created:ts, date_updated:ts
slack_approved_apps [40] pk=id :: id, app_id→slack_apps, enterprise_id→slack_enterprises, team_id→slack_teams, date_updated:ts, last_resolved_by_actor_id→slack_users, last_resolved_by_actor_type, created_at:ts, updated_at:ts
slack_restricted_apps [40] pk=id :: id, app_id→slack_apps, enterprise_id→slack_enterprises, team_id→slack_teams, date_updated:ts, last_resolved_by_actor_id→slack_users, last_resolved_by_actor_type, created_at:ts, updated_at:ts
slack_app_configs [40] pk=id :: id, app_id→slack_apps, workflow_auth_strategy, rich_link_preview_type, domain_restrictions_emails, domain_restrictions_urls, created_at:ts, updated_at:ts
slack_app_datastore_entries [3] pk=id :: id, app_id→slack_apps, datastore_name, key, value:j, created_at:ts, updated_at:ts
slack_enterprises [8] pk=id :: id, name, domain, is_verified:b, date_created:ts, created_at:ts, updated_at:ts
slack_audit_logs [40] pk=id :: id, event_id, event_type, event_category, event_source, actor_id→slack_users, actor_type, actor_email, actor_name, target_id, target_type, target_name, action, description, details:j, changes:j, team_id→slack_teams, enterprise_id→slack_enterprises, channel_id→slack_channels, ip_address, user_agent, event_time:ts, created_at:ts, status, error_message, metadata_json:j
slack_audit_anomaly_allow [40] pk=id :: id, enterprise_id→slack_enterprises, team_id→slack_teams, trusted_cidr:j, trusted_asns:j, enabled:b, description, notes, created_at:ts, updated_at:ts, last_modified_by
slack_audit_anomaly_events [40] pk=id :: id, event_id, anomaly_type, severity, detection_method, confidence_score, risk_score, user_id→slack_users, team_id→slack_teams, enterprise_id→slack_enterprises, ip_address, user_agent, location, description, indicators:j, context:j, status, resolution, resolved_by, resolved_at:ts, detected_at:ts, created_at:ts, updated_at:ts
slack_audit_policies [40] pk=id :: id, policy_name, policy_type, display_name, description, enabled:b, configuration:j, rules:j, enterprise_id→slack_enterprises, team_id→slack_teams, target_entities:j, version, tags:j, notes, created_at:ts, updated_at:ts, created_by→slack_users, updated_by→slack_users
slack_audit_compliance [40] pk=id :: id, framework, framework_version, requirement_id, requirement_name, requirement_description, status, compliance_level, evidence:j, gaps:j, enterprise_id→slack_enterprises, team_id→slack_teams, applicable_entities:j, reviewed_by, reviewed_at:ts, approved_by→slack_users, approved_at:ts, created_at:ts, updated_at:ts, next_review_date:ts
slack_audit_reports [40] pk=id :: id, report_name, report_type, report_format, enterprise_id→slack_enterprises, team_id→slack_teams, date_from:ts, date_to:ts, filters:j, query_parameters:j, record_count, file_size, file_path, status, progress, error_message, requested_at:ts, started_at:ts, completed_at:ts, expires_at:ts, requested_by→slack_users, requested_by_email
slack_barriers [40] pk=id :: id, barrier_id, enterprise_id→slack_enterprises, primary_usergroup_id, primary_usergroup_name, barriered_from_usergroup_ids:j, barriered_from_usergroup_names:j, restricted_subjects:j, enabled:b, description, notes, date_update, created_at:ts, updated_at:ts, created_by→slack_users, updated_by→slack_users
slack_channel_restrictions [40] pk=id :: id, channel_id→slack_channels, team_id→slack_teams, enterprise_id→slack_enterprises, is_active:b, created_at:ts, updated_at:ts, group_id→slack_user_groups, deactivated_at:ts, created_by→slack_users, updated_by→slack_users
slack_emojis [40] pk=id :: id, name, url, team_id→slack_teams, enterprise_id→slack_enterprises, is_alias:b, alias_for, created_by→slack_users, created_at:ts, updated_at:ts
slack_emoji_aliases [40] pk=id :: id, alias_name, original_name, team_id→slack_teams, enterprise_id→slack_enterprises, created_by→slack_users, created_at:ts, updated_at:ts
slack_emoji_categories [10] pk=id :: id, name, emoji_names, display_order:i, is_active:b, created_at:ts, updated_at:ts
slack_app_activities [10] pk=id :: id, app_id, component_id, component_type, log_level_id:i, event_type, source, payload, team_id, user_id, channel_id, trace_id, created:i, created_at:ts
slack_workflow_trigger_types [43] pk=id :: id, trigger_type, name, description, is_enabled:b, created_at:ts, updated_at:ts
slack_workflow_trigger_type_permissions [11] pk=id :: id, trigger_type_id→slack_workflow_trigger_types, team_id→slack_teams, requires_scope:j, requires_channel_access:b, requires_user_permission:b, allowed_channels:j, restricted_channels:j, created_at:ts, updated_at:ts, created_by→slack_users
slack_workflows [40] pk=id :: id, name, description, team_id→slack_teams, creator_id→slack_users, workflow_type, status, workflow_data:j, created_at:ts, updated_at:ts, is_public:b, version, app_id, callback_id
slack_workflow_steps [40] pk=id :: id, workflow_id→slack_workflows, function_id→slack_functions, title, step_id, is_deleted:b, workflow_version_created, responses:j, created_at:ts, updated_at:ts
slack_workflow_collaborators [40] pk=id :: id, workflow_id→slack_workflows, user_id→slack_users, team_id→slack_teams, permission_level, added_by→slack_users, created_at:ts, updated_at:ts, is_active:b
slack_workflow_triggers [40] pk=id :: id, workflow_id→slack_workflows, trigger_type_id→slack_workflow_trigger_types, channel_id→slack_channels, is_active:b, created_at:ts, updated_at:ts, created_by→slack_users
slack_scheduled_messages [40] pk=id :: id, channel→slack_channels, user→slack_users, text, post_at:i, date_created:i, as_user:b, attachments:j, blocks:j, thread_ts:n, status, created_at:ts, updated_at:ts
slack_ephemeral_messages [5] pk=id :: id, ts, channel, user, target_user, text, attachments:j, blocks:j, thread_ts, is_visible:b, expires_at:i, created_at:ts, updated_at:ts
slack_message_unfurls [5] pk=id :: id, message_ts, channel, user, url, unfurl_data:j, unfurl_type, is_successful:b, error_message, unfurled_at:i, created_at:ts, updated_at:ts
slack_calls [40] pk=id :: id, external_unique_id, join_url, created_by→slack_users, date_start, desktop_app_join_url, external_display_id, title, status, duration, created_at:ts, updated_at:ts, ended_at:ts
slack_call_participants [40] pk=id :: id, call_id→slack_calls, slack_id→slack_users, external_id, display_name, avatar_url, status, added_at:ts, joined_at:ts, left_at:ts, removed_at:ts
slack_roles [40] pk=id :: id, name, description, is_active:b, created_at:ts, updated_at:ts
slack_role_assignments [40] pk=id :: id, role_id→slack_roles, entity_id, entity_type, user_id→slack_users, assigned_by→slack_users, date_create, is_active:b, created_at:ts, updated_at:ts, cursor:i
slack_stars [2] pk=- :: user→slack_users, channel→slack_channels, file, file_comment, timestamp, item_type, team_id, created_at:ts, updated_at:ts
slack_lists [6] pk=id :: id, name, description_blocks:j, schema:j, todo_mode:b, created_at:ts, updated_at:ts, created_by→slack_users, updated_by→slack_users
slack_list_items [5] pk=id :: id, list_id→slack_lists, item_values:j, archived:b, created:i, updated:i, last_synced:ts
slack_list_access [15] pk=id :: id, list_id→slack_lists, entity_id, entity_type, access_level, granted_by→slack_users, revoked:i, revoked_at:ts, created_at:ts, updated_at:ts
slack_list_export_jobs [5] pk=id :: id, list_id→slack_lists, status, archived:b, download_url, created_by→slack_users, created_at:ts, updated_at:ts
slack_pins [2] pk=id :: id, channel, message_ts, pinned_by, pinned_at:i, is_active:b
slack_dnd_settings [2] pk=user_id :: user_id, team_id→slack_teams, dnd_enabled:b, snooze_enabled:b, snooze_endtime:i, next_dnd_start_ts:i, next_dnd_end_ts:i, created_at:ts, updated_at:ts
slack_reactions [1] pk=id :: id, message_ts, channel→slack_channels, user→slack_users, name, created_at:i
slack_canvases [5] pk=id :: id, title, sections:j, user_id→slack_users, channel_id, created_at:ts, updated_at:ts, is_deletable:b, access_levels:j
assistant_threads [5] pk=id :: id, channel_id→slack_channels, thread_ts, title, prompts_title, created_at:ts, updated_at:ts
assistant_thread_statuses [5] pk=id :: id, thread_id→assistant_threads, status, created_at:ts, updated_at:ts
assistant_thread_prompts [10] pk=id :: id, thread_id→assistant_threads, title, message, order_number:i, created_at:ts
slack_file_comments [5] pk=id :: id, file_id→slack_remote_files, user_id→slack_users, comment, timestamp:ts, created_at:ts, updated_at:ts
slack_files [5] pk=id :: id, team_id→slack_teams, user→slack_users, username, name, title, filetype, mimetype, pretty_type, mode, size:i, is_public:b, is_external:b, external_type, created:i, updated:i, permalink, permalink_public, url_private, url_private_download, thumb_360, thumb_480, comments_count:i, score, channels, groups:j, ims:j, public_url_shared:i, top_file:i, created_at:ts, updated_at:ts
slack_billing_status [5] pk=user_id :: user_id, team_id→slack_teams, billing_active:b, computed_at:ts
```

Overrides from `import.json` → `schema`:

```json
{
  "tables": {
    "slack_messages": {
      "pk": [
        "channel",
        "ts"
      ]
    }
  },
  "no_fk": [
    "slack_barriers.primary_usergroup_id",
    "slack_usergroup_channels.usergroup_id",
    "slack_usergroup_teams.usergroup_id"
  ],
  "extra_sql": "-- Conversation membership. The source data has no member list: a join, leave, invite or kick is written here\n-- and the view below combines it with what the data shows (creator, authors of messages, pins, reactions, stars\n-- and scheduled messages). is_open is the \"closed\" state of a direct message for one member.\nCREATE TABLE slack_channel_members (\n  channel_id TEXT NOT NULL REFERENCES slack_channels(id),\n  user_id TEXT NOT NULL REFERENCES slack_users(id),\n  is_member BOOLEAN NOT NULL,\n  is_open BOOLEAN,\n  changed_by TEXT,\n  changed_at TIMESTAMP,\n  PRIMARY KEY (channel_id, user_id)\n);\n\n-- Columns the tools take or return that the published data has no place for.\nALTER TABLE \"slack_channels\" ADD COLUMN \"deleted_at\" TIMESTAMP;\nALTER TABLE \"slack_messages\" ADD COLUMN \"blocks\" JSON;\nALTER TABLE \"slack_messages\" ADD COLUMN \"attachments\" JSON;\nALTER TABLE \"slack_messages\" ADD COLUMN \"metadata\" JSON;\nALTER TABLE \"slack_messages\" ADD COLUMN \"files\" JSON;\nALTER TABLE \"slack_messages\" ADD COLUMN \"edited_ts\" REAL;\nALTER TABLE \"slack_messages\" ADD COLUMN \"edited_by\" TEXT;\nALTER TABLE \"slack_files\" ADD COLUMN \"upload_status\" TEXT;\nALTER TABLE \"slack_remote_files\" ADD COLUMN \"channels\" JSON;\nALTER TABLE \"slack_user_groups\" ADD COLUMN \"created_by\" TEXT;\nALTER TABLE \"slack_user_groups\" ADD COLUMN \"updated_by\" TEXT;\nALTER TABLE \"slack_user_groups\" ADD COLUMN \"enable_section\" BOOLEAN;\nALTER TABLE \"slack_list_items\" ADD COLUMN \"parent_item_id\" TEXT;\nALTER TABLE \"slack_list_items\" ADD COLUMN \"created_by\" TEXT;\nALTER TABLE \"slack_list_items\" ADD COLUMN \"updated_by\" TEXT;\nALTER TABLE \"slack_channels\" ADD COLUMN \"prefs\" JSON;\nALTER TABLE \"slack_channels\" ADD COLUMN \"external_limited_team_ids\" JSON;\nALTER TABLE \"slack_shared_invites\" ADD COLUMN \"is_external_limited\" BOOLEAN;\nALTER TABLE \"slack_shared_invites\" ADD COLUMN \"message\" TEXT;\nALTER TABLE \"slack_shared_invites\" ADD COLUMN \"accepted_by\" TEXT;\nALTER TABLE \"slack_shared_invites\" ADD COLUMN \"decided_by\" TEXT;\nALTER TABLE \"slack_teams\" ADD COLUMN \"default_channels\" JSON;\nALTER TABLE \"slack_workflow_triggers\" ADD COLUMN \"permission_type\" TEXT;\nALTER TABLE \"slack_workflow_triggers\" ADD COLUMN \"permitted\" JSON;\nALTER TABLE \"slack_workflow_trigger_type_permissions\" ADD COLUMN \"visibility\" TEXT;\nALTER TABLE \"slack_workflow_trigger_type_permissions\" ADD COLUMN \"user_ids\" JSON;\n-- Workflow triggers featured in a channel.\nCREATE TABLE slack_featured_workflows (\n  channel_id TEXT NOT NULL REFERENCES slack_channels(id),\n  trigger_id TEXT NOT NULL REFERENCES slack_workflow_triggers(id),\n  position INTEGER NOT NULL,\n  added_by TEXT,\n  added_at TIMESTAMP,\n  PRIMARY KEY (channel_id, trigger_id)\n);\n-- External sign-ins of apps (records only: the providers' tokens are not kept in this database).\n-- The two rows are not part of the published data; without them no tool could show such a record.\nCREATE TABLE slack_app_external_auth (\n  id TEXT PRIMARY KEY,\n  app_id TEXT NOT NULL,\n  provider_key TEXT NOT NULL,\n  team_id TEXT NOT NULL,\n  user_id TEXT,\n  created_at TIMESTAMP,\n  revoked_at TIMESTAMP,\n  revoked_by TEXT\n);\nINSERT INTO slack_app_external_auth (id, app_id, provider_key, team_id, user_id, created_at) VALUES ('Et0000000001', 'IW8ZP1GL883X', 'google', 'TWHGQ1YAFE1I', 'U78WIO9ZAOE9', '2025-11-08 06:09:22');\nINSERT INTO slack_app_external_auth (id, app_id, provider_key, team_id, user_id, created_at) VALUES ('Et0000000002', 'I2RJH5NDB9Q5', 'github', 'TY05VMRW24JX', 'UNXXUC9AYMIG', '2025-11-12 09:30:00');\nALTER TABLE \"slack_invites\" ADD COLUMN \"guest_expiration_ts\" INTEGER;\nALTER TABLE \"slack_invites\" ADD COLUMN \"custom_message\" TEXT;\nALTER TABLE \"slack_invites\" ADD COLUMN \"email_password_policy_enabled\" BOOLEAN;\n-- Session settings an admin stores for a user (the published data has no place for them).\nCREATE TABLE slack_user_session_settings (\n  user_id TEXT PRIMARY KEY REFERENCES slack_users(id),\n  team_id TEXT,\n  session_timeout INTEGER,\n  session_duration INTEGER,\n  session_idle_timeout INTEGER,\n  session_remember_me BOOLEAN,\n  session_require_reauthentication BOOLEAN,\n  session_max_concurrent INTEGER,\n  updated_by TEXT,\n  updated_at TIMESTAMP\n);\n-- Who is a member of which conversation (read-only; see slack_channel_members).\nCREATE VIEW slack_channel_membership AS\nSELECT b.channel_id AS channel_id, b.user_id AS user_id\nFROM (\n  SELECT id AS channel_id, creator AS user_id FROM slack_channels WHERE creator IS NOT NULL\n  UNION SELECT channel, \"user\" FROM slack_messages WHERE \"user\" IS NOT NULL\n  UNION SELECT channel, pinned_by FROM slack_pins WHERE pinned_by IS NOT NULL\n  UNION SELECT channel, \"user\" FROM slack_reactions WHERE \"user\" IS NOT NULL\n  UNION SELECT channel, \"user\" FROM slack_stars WHERE channel IS NOT NULL\n  UNION SELECT channel, \"user\" FROM slack_scheduled_messages WHERE \"user\" IS NOT NULL\n  UNION SELECT channel_id, user_id FROM slack_channel_members WHERE is_member = 1\n) b\nWHERE b.channel_id IN (SELECT id FROM slack_channels WHERE deleted_at IS NULL)\n  AND NOT EXISTS (SELECT 1 FROM slack_channel_members x WHERE x.channel_id = b.channel_id AND x.user_id = b.user_id AND x.is_member = 0);\n"
}
```

## Notes

- tool 'admin_inviteRequests_approve' renamed to 'admin_invite_requests_approve' (names must match ^[a-z][a-z0-9_]{0,63}$)
- tool 'admin_inviteRequests_deny' renamed to 'admin_invite_requests_deny' (names must match ^[a-z][a-z0-9_]{0,63}$)
- tool 'admin_inviteRequests_list' renamed to 'admin_invite_requests_list' (names must match ^[a-z][a-z0-9_]{0,63}$)
- tool 'admin_inviteRequests_approved_list' renamed to 'admin_invite_requests_approved_list' (names must match ^[a-z][a-z0-9_]{0,63}$)
- tool 'admin_inviteRequests_denied_list' renamed to 'admin_invite_requests_denied_list' (names must match ^[a-z][a-z0-9_]{0,63}$)
- tool 'admin_roles_addAssignments' renamed to 'admin_roles_add_assignments' (names must match ^[a-z][a-z0-9_]{0,63}$)
- tool 'admin_roles_listAssignments' renamed to 'admin_roles_list_assignments' (names must match ^[a-z][a-z0-9_]{0,63}$)
- tool 'admin_roles_removeAssignments' renamed to 'admin_roles_remove_assignments' (names must match ^[a-z][a-z0-9_]{0,63}$)
- table slack_stars: no primary key could be identified

## Tools

| Tool | How | What it does |
|---|---|---|
| `admin_apps_approve` | handler | handler admin_apps_approve |
| `admin_apps_approved_list` | handler | handler admin_apps_approved_list |
| `admin_apps_clear_resolution` | handler | handler admin_apps_clear_resolution |
| `admin_apps_config_lookup` | handler | handler admin_apps_config_lookup |
| `admin_apps_config_set` | handler | handler admin_apps_config_set |
| `admin_apps_requests_cancel` | handler | handler admin_apps_requests_cancel |
| `admin_apps_requests_list` | handler | handler admin_apps_requests_list |
| `admin_apps_restrict` | handler | handler admin_apps_restrict |
| `admin_apps_restricted_list` | handler | handler admin_apps_restricted_list |
| `admin_apps_uninstall` | handler | handler admin_apps_uninstall |
| `admin_audit_anomaly_allow_get_item` | handler | handler admin_audit_anomaly_allow_get_item |
| `admin_audit_anomaly_allow_update_item` | handler | handler admin_audit_anomaly_allow_update_item |
| `admin_auth_policy_assign_entities` | handler | handler admin_auth_policy_assign_entities |
| `admin_auth_policy_get_entities` | handler | handler admin_auth_policy_get_entities |
| `admin_auth_policy_remove_entities` | handler | handler admin_auth_policy_remove_entities |
| `admin_barriers_create` | handler | handler admin_barriers_create |
| `admin_barriers_delete` | handler | handler admin_barriers_delete |
| `admin_barriers_list` | handler | handler admin_barriers_list |
| `admin_barriers_update` | handler | handler admin_barriers_update |
| `admin_conversations_archive` | handler | handler admin_conversations_archive |
| `admin_conversations_bulk_archive` | handler | handler admin_conversations_bulk_archive |
| `admin_conversations_bulk_delete` | handler | handler admin_conversations_bulk_delete |
| `admin_conversations_bulk_move` | handler | handler admin_conversations_bulk_move |
| `admin_conversations_convert_to_private` | handler | handler admin_conversations_convert_to_private |
| `admin_conversations_convert_to_public` | handler | handler admin_conversations_convert_to_public |
| `admin_conversations_create` | handler | handler admin_conversations_create |
| `admin_conversations_create_for_objects` | handler | handler admin_conversations_create_for_objects |
| `admin_conversations_delete` | handler | handler admin_conversations_delete |
| `admin_conversations_disconnect_shared` | handler | handler admin_conversations_disconnect_shared |
| `admin_conversations_ekm_list_original_connected_channel_info` | handler | handler admin_conversations_ekm_list_original_connected_channel_info |
| `admin_conversations_get_conversation_prefs` | handler | handler admin_conversations_get_conversation_prefs |
| `admin_conversations_get_custom_retention` | handler | handler admin_conversations_get_custom_retention |
| `admin_conversations_get_teams` | handler | handler admin_conversations_get_teams |
| `admin_conversations_invite` | handler | handler admin_conversations_invite |
| `admin_conversations_link_objects` | handler | handler admin_conversations_link_objects |
| `admin_conversations_lookup` | handler | handler admin_conversations_lookup |
| `admin_conversations_remove_custom_retention` | handler | handler admin_conversations_remove_custom_retention |
| `admin_conversations_rename` | handler | handler admin_conversations_rename |
| `admin_conversations_restrict_access_add_group` | handler | handler admin_conversations_restrict_access_add_group |
| `admin_conversations_restrict_access_list_groups` | handler | handler admin_conversations_restrict_access_list_groups |
| `admin_conversations_restrict_access_remove_group` | handler | handler admin_conversations_restrict_access_remove_group |
| `admin_conversations_search` | handler | handler admin_conversations_search |
| `admin_conversations_set_conversation_prefs` | handler | handler admin_conversations_set_conversation_prefs |
| `admin_conversations_set_custom_retention` | handler | handler admin_conversations_set_custom_retention |
| `admin_conversations_set_teams` | handler | handler admin_conversations_set_teams |
| `admin_conversations_unarchive` | handler | handler admin_conversations_unarchive |
| `admin_conversations_unlink_objects` | handler | handler admin_conversations_unlink_objects |
| `admin_emoji_add` | handler | handler admin_emoji_add |
| `admin_emoji_add_alias` | handler | handler admin_emoji_add_alias |
| `admin_emoji_list` | handler | handler admin_emoji_list |
| `admin_emoji_remove` | handler | handler admin_emoji_remove |
| `admin_emoji_rename` | handler | handler admin_emoji_rename |
| `admin_functions_list` | handler | handler admin_functions_list |
| `admin_functions_permissions_lookup` | handler | handler admin_functions_permissions_lookup |
| `admin_functions_permissions_set` | handler | handler admin_functions_permissions_set |
| `admin_invite_requests_approve` | handler | handler admin_invite_requests_approve |
| `admin_invite_requests_approved_list` | handler | handler admin_invite_requests_approved_list |
| `admin_invite_requests_denied_list` | handler | handler admin_invite_requests_denied_list |
| `admin_invite_requests_deny` | handler | handler admin_invite_requests_deny |
| `admin_invite_requests_list` | handler | handler admin_invite_requests_list |
| `admin_roles_add_assignments` | handler | handler admin_roles_add_assignments |
| `admin_roles_list_assignments` | handler | handler admin_roles_list_assignments |
| `admin_roles_remove_assignments` | handler | handler admin_roles_remove_assignments |
| `admin_teams_admins_list` | handler | handler admin_teams_admins_list |
| `admin_teams_create` | handler | handler admin_teams_create |
| `admin_teams_list` | handler | handler admin_teams_list |
| `admin_teams_owners_list` | handler | handler admin_teams_owners_list |
| `admin_teams_settings_info` | handler | handler admin_teams_settings_info |
| `admin_teams_settings_set_default_channels` | handler | handler admin_teams_settings_set_default_channels |
| `admin_teams_settings_set_description` | handler | handler admin_teams_settings_set_description |
| `admin_teams_settings_set_discoverability` | handler | handler admin_teams_settings_set_discoverability |
| `admin_teams_settings_set_icon` | handler | handler admin_teams_settings_set_icon |
| `admin_teams_settings_set_name` | handler | handler admin_teams_settings_set_name |
| `admin_usergroups_add_channels` | handler | handler admin_usergroups_add_channels |
| `admin_usergroups_add_teams` | handler | handler admin_usergroups_add_teams |
| `admin_usergroups_list_channels` | handler | handler admin_usergroups_list_channels |
| `admin_usergroups_remove_channels` | handler | handler admin_usergroups_remove_channels |
| `admin_users_assign` | handler | handler admin_users_assign |
| `admin_users_invite` | handler | handler admin_users_invite |
| `admin_users_list` | handler | handler admin_users_list |
| `admin_users_remove` | handler | handler admin_users_remove |
| `admin_users_session_clear_settings` | handler | handler admin_users_session_clear_settings |
| `admin_users_session_get_settings` | handler | handler admin_users_session_get_settings |
| `admin_users_session_invalidate` | handler | handler admin_users_session_invalidate |
| `admin_users_session_list` | handler | handler admin_users_session_list |
| `admin_users_session_reset` | handler | handler admin_users_session_reset |
| `admin_users_session_reset_bulk` | handler | handler admin_users_session_reset_bulk |
| `admin_users_session_set_settings` | handler | handler admin_users_session_set_settings |
| `admin_users_set_admin` | handler | handler admin_users_set_admin |
| `admin_users_set_expiration` | handler | handler admin_users_set_expiration |
| `admin_users_set_owner` | handler | handler admin_users_set_owner |
| `admin_users_set_regular` | handler | handler admin_users_set_regular |
| `admin_users_unsupported_versions_export` | handler | handler admin_users_unsupported_versions_export |
| `admin_workflows_collaborators_add` | handler | handler admin_workflows_collaborators_add |
| `admin_workflows_collaborators_remove` | handler | handler admin_workflows_collaborators_remove |
| `admin_workflows_permissions_lookup` | handler | handler admin_workflows_permissions_lookup |
| `admin_workflows_search` | handler | handler admin_workflows_search |
| `admin_workflows_triggers_types_permissions_lookup` | handler | handler admin_workflows_triggers_types_permissions_lookup |
| `admin_workflows_triggers_types_permissions_set` | handler | handler admin_workflows_triggers_types_permissions_set |
| `admin_workflows_unpublish` | handler | handler admin_workflows_unpublish |
| `apps_auth_external_delete` | handler | handler apps_auth_external_delete |
| `apps_auth_external_get` | handler | handler apps_auth_external_get |
| `apps_connections_open` | handler | handler apps_connections_open |
| `apps_datastore_bulk_delete` | handler | handler apps_datastore_bulk_delete |
| `apps_datastore_bulk_get` | handler | handler apps_datastore_bulk_get |
| `apps_datastore_bulk_put` | handler | handler apps_datastore_bulk_put |
| `apps_datastore_count` | handler | handler apps_datastore_count |
| `apps_datastore_delete` | handler | handler apps_datastore_delete |
| `apps_datastore_get` | handler | handler apps_datastore_get |
| `apps_datastore_put` | handler | handler apps_datastore_put |
| `apps_datastore_query` | handler | handler apps_datastore_query |
| `apps_datastore_update` | handler | handler apps_datastore_update |
| `assistant_search_context` | handler | handler assistant_search_context |
| `assistant_search_info` | handler | handler assistant_search_info |
| `assistant_threads_set_status` | handler | handler assistant_threads_set_status |
| `assistant_threads_set_suggested_prompts` | handler | handler assistant_threads_set_suggested_prompts |
| `assistant_threads_set_title` | handler | handler assistant_threads_set_title |
| `auth_revoke` | handler | handler auth_revoke |
| `auth_teams_list` | handler | handler auth_teams_list |
| `auth_test` | handler | handler auth_test |
| `bookmarks_add` | handler | handler bookmarks_add |
| `bookmarks_edit` | handler | handler bookmarks_edit |
| `bookmarks_list` | handler | handler bookmarks_list |
| `bookmarks_remove` | handler | handler bookmarks_remove |
| `bots_info` | handler | handler bots_info |
| `calls_add` | handler | handler calls_add |
| `calls_end` | handler | handler calls_end |
| `calls_info` | handler | handler calls_info |
| `calls_participants_add` | handler | handler calls_participants_add |
| `calls_participants_remove` | handler | handler calls_participants_remove |
| `calls_update` | handler | handler calls_update |
| `canvases_access_delete` | handler | handler canvases_access_delete |
| `canvases_access_set` | handler | handler canvases_access_set |
| `canvases_create` | handler | handler canvases_create |
| `canvases_delete` | handler | handler canvases_delete |
| `canvases_edit` | handler | handler canvases_edit |
| `canvases_sections_lookup` | handler | handler canvases_sections_lookup |
| `chat_delete` | handler | handler chat_delete |
| `chat_delete_scheduled_message` | handler | handler chat_delete_scheduled_message |
| `chat_get_permalink` | handler | handler chat_get_permalink |
| `chat_me_message` | handler | handler chat_me_message |
| `chat_post_ephemeral` | handler | handler chat_post_ephemeral |
| `chat_post_message` | handler | handler chat_post_message |
| `chat_schedule_message` | handler | handler chat_schedule_message |
| `chat_scheduled_messages_list` | handler | handler chat_scheduled_messages_list |
| `chat_unfurl` | handler | handler chat_unfurl |
| `chat_update` | handler | handler chat_update |
| `conversations_accept_shared_invite` | handler | handler conversations_accept_shared_invite |
| `conversations_approve_shared_invite` | handler | handler conversations_approve_shared_invite |
| `conversations_archive` | handler | handler conversations_archive |
| `conversations_close` | handler | handler conversations_close |
| `conversations_create` | handler | handler conversations_create |
| `conversations_decline_shared_invite` | handler | handler conversations_decline_shared_invite |
| `conversations_external_invite_permissions_set` | handler | handler conversations_external_invite_permissions_set |
| `conversations_info` | handler | handler conversations_info |
| `conversations_invite` | handler | handler conversations_invite |
| `conversations_join` | handler | handler conversations_join |
| `conversations_kick` | handler | handler conversations_kick |
| `conversations_leave` | handler | handler conversations_leave |
| `conversations_list` | handler | handler conversations_list |
| `conversations_list_connect_invites` | handler | handler conversations_list_connect_invites |
| `conversations_members` | handler | handler conversations_members |
| `conversations_open` | handler | handler conversations_open |
| `conversations_rename` | handler | handler conversations_rename |
| `conversations_replies` | handler | handler conversations_replies |
| `conversations_request_shared_invite_approve` | handler | handler conversations_request_shared_invite_approve |
| `conversations_request_shared_invite_deny` | handler | handler conversations_request_shared_invite_deny |
| `conversations_request_shared_invite_list` | handler | handler conversations_request_shared_invite_list |
| `conversations_set_purpose` | handler | handler conversations_set_purpose |
| `conversations_set_topic` | handler | handler conversations_set_topic |
| `conversations_unarchive` | handler | handler conversations_unarchive |
| `dnd_end_dnd` | handler | handler dnd_end_dnd |
| `dnd_end_snooze` | handler | handler dnd_end_snooze |
| `dnd_info` | handler | handler dnd_info |
| `dnd_set_snooze` | handler | handler dnd_set_snooze |
| `dnd_team_info` | handler | handler dnd_team_info |
| `emoji_list` | handler | handler emoji_list |
| `files_comments_delete` | handler | handler files_comments_delete |
| `files_complete_upload_external` | handler | handler files_complete_upload_external |
| `files_delete` | handler | handler files_delete |
| `files_get_upload_url_external` | handler | handler files_get_upload_url_external |
| `files_info` | handler | handler files_info |
| `files_list` | handler | handler files_list |
| `files_remote_add` | handler | handler files_remote_add |
| `files_remote_info` | handler | handler files_remote_info |
| `files_remote_list` | handler | handler files_remote_list |
| `files_remote_remove` | handler | handler files_remote_remove |
| `files_remote_share` | handler | handler files_remote_share |
| `files_remote_update` | handler | handler files_remote_update |
| `files_revoke_public_url` | handler | handler files_revoke_public_url |
| `files_shared_public_url` | handler | handler files_shared_public_url |
| `files_upload` | handler | handler files_upload |
| `functions_complete_error` | handler | handler functions_complete_error |
| `functions_complete_success` | handler | handler functions_complete_success |
| `functions_distributions_permissions_add` | handler | handler functions_distributions_permissions_add |
| `functions_distributions_permissions_list` | handler | handler functions_distributions_permissions_list |
| `functions_distributions_permissions_remove` | handler | handler functions_distributions_permissions_remove |
| `functions_distributions_permissions_set` | handler | handler functions_distributions_permissions_set |
| `functions_workflows_steps_list` | handler | handler functions_workflows_steps_list |
| `functions_workflows_steps_responses_export` | handler | handler functions_workflows_steps_responses_export |
| `get_channels_list` | handler | handler get_channels_list |
| `get_conversations_history` | handler | handler get_conversations_history |
| `get_user_info` | handler | handler get_user_info |
| `get_user_profile` | handler | handler get_user_profile |
| `get_users_list` | handler | handler get_users_list |
| `pins_add` | handler | handler pins_add |
| `pins_list` | handler | handler pins_list |
| `pins_remove` | handler | handler pins_remove |
| `reactions_add` | handler | handler reactions_add |
| `reactions_get` | handler | handler reactions_get |
| `reactions_list` | handler | handler reactions_list |
| `reactions_remove` | handler | handler reactions_remove |
| `rtm_connect` | handler | handler rtm_connect |
| `search_all` | handler | handler search_all |
| `search_files` | handler | handler search_files |
| `search_messages` | handler | handler search_messages |
| `set_user_profile` | handler | handler set_user_profile |
| `slack_lists_access_delete` | handler | handler slack_lists_access_delete |
| `slack_lists_access_set` | handler | handler slack_lists_access_set |
| `slack_lists_create` | handler | handler slack_lists_create |
| `slack_lists_download_get` | handler | handler slack_lists_download_get |
| `slack_lists_download_start` | handler | handler slack_lists_download_start |
| `slack_lists_items_create` | handler | handler slack_lists_items_create |
| `slack_lists_items_delete` | handler | handler slack_lists_items_delete |
| `slack_lists_items_delete_multiple` | handler | handler slack_lists_items_delete_multiple |
| `slack_lists_items_info` | handler | handler slack_lists_items_info |
| `slack_lists_items_list` | handler | handler slack_lists_items_list |
| `slack_lists_items_update` | handler | handler slack_lists_items_update |
| `slack_lists_update` | handler | handler slack_lists_update |
| `stars_add` | handler | handler stars_add |
| `stars_list` | handler | handler stars_list |
| `stars_remove` | handler | handler stars_remove |
| `team_access_logs` | handler | handler team_access_logs |
| `team_billable_info` | handler | handler team_billable_info |
| `team_billing_info` | handler | handler team_billing_info |
| `team_external_teams_disconnect` | handler | handler team_external_teams_disconnect |
| `team_external_teams_list` | handler | handler team_external_teams_list |
| `team_info` | handler | handler team_info |
| `team_integration_logs` | handler | handler team_integration_logs |
| `team_preferences_list` | handler | handler team_preferences_list |
| `team_profile_get` | handler | handler team_profile_get |
| `usergroups_create` | handler | handler usergroups_create |
| `usergroups_disable` | handler | handler usergroups_disable |
| `usergroups_enable` | handler | handler usergroups_enable |
| `usergroups_list` | handler | handler usergroups_list |
| `usergroups_update` | handler | handler usergroups_update |
| `usergroups_users_list` | handler | handler usergroups_users_list |
| `usergroups_users_update` | handler | handler usergroups_users_update |
| `users_conversations` | handler | handler users_conversations |
| `workflows_featured_add` | handler | handler workflows_featured_add |
| `workflows_featured_list` | handler | handler workflows_featured_list |
| `workflows_featured_remove` | handler | handler workflows_featured_remove |
| `workflows_featured_set` | handler | handler workflows_featured_set |
| `workflows_triggers_permissions_add` | handler | handler workflows_triggers_permissions_add |
| `workflows_triggers_permissions_list` | handler | handler workflows_triggers_permissions_list |
| `workflows_triggers_permissions_remove` | handler | handler workflows_triggers_permissions_remove |
| `workflows_triggers_permissions_set` | handler | handler workflows_triggers_permissions_set |

## Notes added by hand

These notes are not written by the importer; `README.md` ("How the tools behave in this gym") says the same.

- **Tools.** 257 tools, all bound as handlers in `tools/handlers.py`; 0 unresolved, none dropped. The tool file has no two entries with the same name, so nothing had to be chosen between duplicates. The importer writes
  `admin_inviteRequests_*` as `admin_invite_requests_*` and `admin_roles_addAssignments`, `listAssignments`, `removeAssignments` as `admin_roles_add_assignments`, `list_assignments`, `remove_assignments`.
- **Rows added to the published data (2).** The seed has no external sign-in of an app, so `apps_auth_external_get` could show nothing. `schema.extra_sql` creates the table `slack_app_external_auth` and inserts
  `Et0000000001` (app IW8ZP1GL883X, provider google, workspace TWHGQ1YAFE1I, user U78WIO9ZAOE9, created 2025-11-08 06:09:22) and `Et0000000002` (app I2RJH5NDB9Q5, provider github, workspace TY05VMRW24JX,
  user UNXXUC9AYMIG, created 2025-11-12 09:30:00). They hold no token. No other row was added.
- **Tables, columns and a view added to the published schema** (all in `schema.extra_sql`): tables `slack_channel_members`, `slack_user_session_settings`, `slack_featured_workflows`, `slack_app_external_auth`; view
  `slack_channel_membership`; columns `slack_channels.deleted_at`, `prefs`, `external_limited_team_ids`; `slack_messages.blocks`, `attachments`, `metadata`, `files`, `edited_ts`, `edited_by`; `slack_files.upload_status`;
  `slack_remote_files.channels`; `slack_user_groups.created_by`, `updated_by`, `enable_section`; `slack_list_items.parent_item_id`, `created_by`, `updated_by`; `slack_shared_invites.is_external_limited`, `message`,
  `accepted_by`, `decided_by`; `slack_teams.default_channels`; `slack_invites.guest_expiration_ts`, `custom_message`, `email_password_policy_enabled`; `slack_workflow_triggers.permission_type`, `permitted`;
  `slack_workflow_trigger_type_permissions.visibility`, `user_ids`.
- **Hidden column.** `slack_users.token`. It is the only column of the 71 tables that holds a secret; no tool returns it and no test or task contains a value of it. E-mail addresses and phone numbers are not returned by any tool.
- **Acting user.** John Smith `U78WIO9ZAOE9`, primary owner, workspace TWHGQ1YAFE1I (Engineering) of the organization EKYB5MHBX9B7 (TechVault Electronics LLC).
- **What the tool tests depend on.** Nearly every identifier is looked up in the data (`$sql`), relative to the acting user: their workspace and organization, the first public and private channel of their workspace, the
  channel and message they pinned, a colleague, a guest, user groups, apps, requests, functions, workflows, files and lists. Written out as constants are only: the member who acts in the "not an admin" cases
  (`UORNC4X3VT1R`, Olivia Moore), the guest in one case (`U9ID1ZCY39JR`), the admin of another organization who decides its pending Slack Connect request (`U985OUO9ZYKT`), the two workspaces in the success case
  of `admin_conversations_set_teams` (`TWHGQ1YAFE1I,TY05VMRW24JX`), the user named in a posting permission (`UORNC4X3VT1R`), the added row `Et0000000001`, the Salesforce record and org ids of the Salesforce cases
  (free values), and the time of the scheduled messages (1768400000, after the start of the episode at 2026-01-13 12:00 UTC).
