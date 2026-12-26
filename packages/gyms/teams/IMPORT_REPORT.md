# Import report — teams

Written by `gymctl import-mcp`. It records what was read, what was decided automatically and what a person
decided in `import.json` / `tools/handlers.py`. Re-running the import rewrites this file.

## Summary

- Tools: **145**
- Tables: **31**
- Seed databases: **1** (`session_1930d404_db_1764307403396_ewmlhvv5p`)
- Bound handler: **145**
- Unresolved: **0**
- Tool tests on the default database: **610 passed, 0 failed, 0 skipped** (610 cases)

## Seed databases

| Id | Name | Exported | Latest record | Rows | Tables |
|---|---|---|---|---:|---:|
| `session_1930d404_db_1764307403396_ewmlhvv5p` | Session Database for 1930d404-4211-4ddb-a0cb-b5b8345cf8a7 | 2026-04-11 06:17:41 | 2025-07-22 06:18:36 | 26,913 | 31 |

## Table layout (inferred)

`i` whole number, `n` number, `b` true/false, `ts` time stamp, `d` date, `j` JSON, `→` reference, `!` unique, `++` numbered automatically.

```
teams_orgs [10] pk=org_id :: org_id, tenant_id, display_name, domain_name, country_letter_code, preferred_language, created_at:ts, updated_at:ts, soft_deleted:b
teams_apps [195] pk=org_id,app_id :: app_id, org_id→teams_orgs, display_name, external_id, distribution_method, description, version, developer_name, publishing_state, teams_app_id, azure_ad_app_id, created_at:ts, updated_at:ts
teams_users [100] pk=user_id :: user_id, org_id→teams_orgs, user_principal_name, display_name, job_title, mail, given_name, surname, mail_nickname, account_enabled:b, department, company_name, usage_location, city, state, country, street_address, postal_code, business_phones:j, mobile_phone, office_location, preferred_language, employee_id, employee_type, user_type, employee_hire_date:ts, other_mails:j, on_premises_sync_enabled:b, identities:j, password_policies, about_me, birthday:ts, interests:j, skills:j, my_site, preferred_name, age_group, last_password_change_datetime:ts, is_resource_account:b, past_projects:j, responsibilities:j, schools:j, employee_org_data:j, static_token, created_at:ts, updated_at:ts, soft_deleted:b
virtual_event_townhalls [22] pk=id :: org_id→teams_orgs, id, display_name, description_content_type, description_content, start_date_time:ts, start_time_zone, end_date_time:ts, end_time_zone, audience, is_invite_only:b, status, created_by_user_id→teams_users, created_by_display_name, created_by_tenant_id, is_attendee_email_notification_enabled:b, external_event_information:j, created_at:ts, updated_at:ts
virtual_event_townhall_coorganizers [15] pk=org_id,townhall_id,user_id :: org_id→teams_orgs, townhall_id→virtual_event_townhalls, user_id→teams_users, added_at:ts
virtual_event_townhall_invited_attendees [48] pk=townhall_id,identity_id :: org_id→teams_orgs, townhall_id→virtual_event_townhalls, identity_id, identity_type, display_name, tenant_id, guest_email, added_at:ts
groups [50] pk=group_id :: org_id→teams_orgs, group_id, display_name, description, mail_nickname, mail, visibility, group_types:j, security_enabled:b, mail_enabled:b, classification, membership_rule, membership_rule_processing_state, members:j, owners:j, proxy_addresses:j, allow_external_senders:b, auto_subscribe_new_members:b, assigned_labels:j, assigned_licenses:j, renewed_date_time:ts, expiration_date_time:ts, deleted_date_time:ts, is_assignable_to_role:b, on_premises_domain_name, on_premises_last_sync_date_time:ts, on_premises_net_bios_name, on_premises_sam_account_name, on_premises_security_identifier, on_premises_sync_enabled:b, on_premises_provisioning_errors:j, preferred_data_location, preferred_language, resource_behavior_options:j, resource_provisioning_options:j, security_identifier, service_provisioning_errors:j, theme, hide_from_address_lists:i, hide_from_outlook_clients:i, is_subscribed_by_mail:b, unseen_count:i, is_management_restricted:b, is_archived:b, has_members_with_license_errors:b, license_processing_state, created_date_time:ts, updated_date_time:ts, soft_delete:i
teams [50] pk=team_id :: team_id, org_id→teams_orgs, group_id→groups, template_id, display_name, description, visibility, specialization, classification, internal_id, template, first_channel_name, channels:j, installed_apps:j, member_settings:j, guest_settings:j, messaging_settings:j, fun_settings:j, discovery_settings:j, members:j, incoming_channels:j, is_archived:b, web_url, migration_mode:i, migration_started_date_time:ts, migration_completed_date_time:ts, created_date_time:ts, updated_date_time:ts, soft_delete:i
installed_apps [253] pk=installation_id :: org_id→teams_orgs, team_id→teams, installation_id, teams_app_id, teams_app_external_id, teams_app_display_name, teams_app_distribution_method, teams_app_definition_id, teams_app_definition_version, azure_ad_app_id, publishing_state, short_description, description, required_resource_specific_permissions:j, consented_permission_set:j, created_date_time:ts, last_modified_date_time:ts, created_by:j, soft_delete:i, deleted_date_time:ts, deleted_by_user_id→teams_users, last_upgraded_date_time:ts, last_upgraded_by_user_id→teams_users, previous_version, upgrade_history:j
chats [120] pk=id :: id:i, chat_id, org_id→teams_orgs, topic, chat_type, created_at:ts, updated_at:ts, soft_delete:i
chat_members [484] pk=id :: id:i, chat_id, org_id→teams_orgs, user_id→teams_users, roles:j, tenant_id, display_name, visible_history_start_datetime:ts, added_at:ts, is_hidden:b, last_message_read_datetime:ts
chat_messages [766] pk=id :: id:i, message_id, chat_id, reply_to_id, etag, message_type, created_datetime:ts, last_modified_datetime:ts, last_edited_datetime:ts, deleted_datetime:ts, subject, summary, importance, locale, web_url, body_json:j, from_json:j, attachments_json:j, mentions_json:j, reactions_json:j, message_history_json:j, event_detail_json, channel_identity_json:j, policy_violation_json:j, on_behalf_of_json:j
pinned_chat_messages [125] pk=id :: id:i, pinned_message_id, chat_id, message_id, created_datetime:ts
teamwork [10] pk=org_id :: org_id, teamwork_id, is_teams_enabled:b, region
teamwork_tags [200] pk=id :: id, display_name, description, tag_type, team_id→teams, created_at:ts, updated_at:ts
teamwork_tag_members [581] pk=id :: id, displayName, tenantId, userId→teams_users, teamId→teams, tagId→teamwork_tags
channels [300] pk=id :: id:i, org_id→teams_orgs, channel_id, team_id→teams, display_name, description, email, web_url, membership_type, is_favorite_by_default:b, is_archived:b, created_date_time:ts, soft_delete:i, migration_mode
channel_members [1603] pk=id :: id:i, channel_id, user_id, roles:j, display_name, email, tenant_id, visible_history_start_datetime:ts, added_at:ts
shared_with_channel_teams [20] pk=id :: id:i, shared_team_id, channel_id, team_id→teams, tenant_id, display_name, is_host_team:b, created_at:ts, updated_at:ts, soft_delete:i
channel_files_folders [300] pk=id :: id:i, channel_id, team_id→teams, drive_item_id, name, created_date_time:ts, last_modified_date_time:ts, web_url, size:i, e_tag, c_tag, description, web_dav_url, created_by_json:j, last_modified_by_json:j, drive_id, drive_type, parent_id, parent_path, parent_name, parent_site_id, child_count:i, fs_created_date_time:ts, fs_last_modified_date_time:ts
chat_app_installations [186] pk=installation_id :: installation_id, chat_id, org_id→teams_orgs, app_id, app_display_name, app_external_id, app_distribution_method, installed_by_user_id→teams_users, installed_at:ts, consented_permission_set:j, teams_app_definition_id
teams_chat_tabs [125] pk=tab_id :: org_id→teams_orgs, chat_id, tab_id, display_name, web_url, app_id, sort_order_index, message_id, configuration_json:j, created_at:ts, updated_at:ts
permissions_catalog [178] pk=id :: id, name, type, admin_consent_required:b, description, resource, operation, constraint, category, source_url, constraint_scope, permission_level_rank:i, requires_resource_ownership:b, allowed_fields_read:j, allowed_fields_write:j, applies_to_scope, resource_constraint, created_at:ts, updated_at:ts
user_permissions [18600] pk=org_id,user_id,permission_id :: org_id→teams_orgs, user_id→teams_users, permission_id, resource_scope, granted_by, granted_at:ts
teams_channel_tabs [861] pk=tab_id :: org_id→teams_orgs, team_id→teams, channel_id, tab_id, display_name, web_url, app_id, sort_order_index, configuration_json:j, created_at:ts, updated_at:ts
channel_messages [1095] pk=id :: id:i, message_id, channel_id, team_id→teams, reply_to_id, etag, message_type, created_datetime:ts, last_modified_datetime:ts, last_edited_datetime:ts, deleted_datetime:ts, subject, summary, importance, locale, web_url, channel_identity_json:j, policy_violation_json, on_behalf_of_json, event_detail_json, from_json:j, body_json:j, attachments_json:j, mentions_json:j, reactions_json:j, message_history_json:j
teams_user_roles [100] pk=user_id :: user_id, org_id→teams_orgs, role_id, role_name, role_description, assigned_at:ts, assigned_by
online_meetings [40] pk=id :: id, org_id→teams_orgs, user_id→teams_users, subject, start_date_time:ts, end_date_time:ts, creation_date_time:ts, external_id, join_web_url, video_teleconference_id, allow_attendee_to_enable_camera:b, allow_attendee_to_enable_mic:b, allow_breakout_rooms:b, allow_copying_and_sharing_meeting_content:b, allow_live_share, allow_meeting_chat, allow_participants_to_change_name:b, allow_powerpoint_sharing:b, allow_recording:b, allow_teamwork_reactions:b, allow_transcription:b, allow_whiteboard:b, allowed_lobby_admitters, allowed_presenters, anonymize_identity_for_roles:j, is_end_to_end_encryption_enabled:b, is_entry_exit_announced:b, record_automatically:i, share_meeting_chat_history_default, meeting_template_id, is_broadcast:b, chat_info:j, participants:j, lobby_bypass_settings:j, audio_conferencing:j, chat_restrictions:j, join_information:j, join_meeting_id_settings:j, watermark_protection:j, broadcast_settings:j, created_at:ts, updated_at:ts
virtual_event_webinars [31] pk=id :: id, org_id→teams_orgs, display_name, description_content_type, description_content, start_date_time:ts, start_time_zone, end_date_time:ts, end_time_zone, audience, status, created_by_user_id→teams_users, created_by_display_name, created_by_tenant_id, is_attendee_email_notification_enabled:b, external_event_information, created_at:ts, updated_at:ts
virtual_event_webinar_coorganizers [29] pk=webinar_id,org_id,user_id :: webinar_id→virtual_event_webinars, org_id→teams_orgs, user_id→teams_users, added_at:ts
calls [416] pk=id :: id, org_id→teams_orgs, callback_uri, call_chain_id, call_options:j, call_routes:j, chat_info:j, direction, incoming_context, media_config:j, media_state:j, meeting_info, my_participant_id, requested_modalities:j, result_info, source:j, state, subject, targets:j, tone_info, transcription, created_at:ts, updated_at:ts, soft_delete:i
```

Overrides from `import.json` → `schema`:

```json
{
  "tables": {
    "virtual_event_townhall_invited_attendees": {
      "pk": [
        "townhall_id",
        "identity_id"
      ]
    },
    "teams_apps": {
      "pk": [
        "org_id",
        "app_id"
      ]
    }
  },
  "no_fk": [
    "virtual_event_townhall_invited_attendees.guest_email",
    "teams.internal_id"
  ],
  "extra_sql": "-- Columns the tools take or return that the published data has no place for.\nALTER TABLE \"teams_users\" ADD COLUMN \"fax_number\" TEXT;\nALTER TABLE \"teams\" ADD COLUMN \"class_settings\" JSON;\nALTER TABLE \"teams\" ADD COLUMN \"spo_site_read_only_for_members\" BOOLEAN;\nALTER TABLE \"groups\" ADD COLUMN \"unique_name\" TEXT;\n\n-- Change-notification subscriptions (create_channel_subscription). Nothing is ever delivered to the address.\nCREATE TABLE subscriptions (\n  id TEXT PRIMARY KEY,\n  org_id TEXT NOT NULL,\n  resource TEXT NOT NULL,\n  change_type TEXT NOT NULL,\n  notification_url TEXT NOT NULL,\n  expiration_date_time TIMESTAMP NOT NULL,\n  client_state TEXT,\n  latest_supported_tls_version TEXT,\n  creator_id TEXT NOT NULL,\n  created_at TIMESTAMP\n);\n\n-- What an application asked of a call: recording status, mute, hold music, rejection.\nCREATE TABLE call_operations (\n  id TEXT PRIMARY KEY,\n  org_id TEXT NOT NULL,\n  call_id TEXT NOT NULL,\n  kind TEXT NOT NULL,\n  participant_id TEXT,\n  status TEXT NOT NULL,\n  client_context TEXT,\n  details JSON,\n  created_by TEXT NOT NULL,\n  created_at TIMESTAMP\n);\n\n-- Private audio routes inside a call (create_audio_routing_group).\nCREATE TABLE audio_routing_groups (\n  id TEXT PRIMARY KEY,\n  org_id TEXT NOT NULL,\n  call_id TEXT NOT NULL,\n  routing_mode TEXT NOT NULL,\n  sources JSON NOT NULL,\n  receivers JSON NOT NULL,\n  created_by TEXT NOT NULL,\n  created_at TIMESTAMP\n);\n\n-- Quality figures a video teleconferencing device reported (log_teleconference_device_quality).\nCREATE TABLE teleconference_device_quality (\n  id TEXT PRIMARY KEY,\n  org_id TEXT NOT NULL,\n  call_id TEXT NOT NULL,\n  call_chain_id TEXT NOT NULL,\n  participant_id TEXT NOT NULL,\n  media_leg_id TEXT NOT NULL,\n  device_name TEXT NOT NULL,\n  device_description TEXT,\n  media_quality_list JSON NOT NULL,\n  logged_by TEXT NOT NULL,\n  logged_at TIMESTAMP\n);\n\n-- The presence status message of a user (set_user_status_message); one per user.\nCREATE TABLE user_status_messages (\n  user_id TEXT PRIMARY KEY,\n  org_id TEXT NOT NULL,\n  content TEXT NOT NULL,\n  content_type TEXT NOT NULL,\n  expiry_date_time TIMESTAMP,\n  expiry_time_zone TEXT,\n  published_date_time TIMESTAMP,\n  set_by TEXT NOT NULL\n);\n"
}
```

## Tools

| Tool | How | What it does |
|---|---|---|
| `add_channel_member` | handler | handler add_channel_member |
| `add_chat_member` | handler | handler add_chat_member |
| `add_group_member` | handler | handler add_group_member |
| `add_group_owner` | handler | handler add_group_owner |
| `add_tab_to_chat` | handler | handler add_tab_to_chat |
| `add_tabs_to_channels` | handler | handler add_tabs_to_channels |
| `add_team_member` | handler | handler add_team_member |
| `add_team_members_in_bulk` | handler | handler add_team_members_in_bulk |
| `archive_channel` | handler | handler archive_channel |
| `archive_team` | handler | handler archive_team |
| `cancel_virtual_event_townhall` | handler | handler cancel_virtual_event_townhall |
| `cancel_virtual_event_webinar` | handler | handler cancel_virtual_event_webinar |
| `complete_channel_migration` | handler | handler complete_channel_migration |
| `create_audio_routing_group` | handler | handler create_audio_routing_group |
| `create_call` | handler | handler create_call |
| `create_channel` | handler | handler create_channel |
| `create_channel_subscription` | handler | handler create_channel_subscription |
| `create_chat` | handler | handler create_chat |
| `create_group` | handler | handler create_group |
| `create_team` | handler | handler create_team |
| `create_teamwork_tag` | handler | handler create_teamwork_tag |
| `create_teamwork_tag_member` | handler | handler create_teamwork_tag_member |
| `create_user` | handler | handler create_user |
| `create_virtual_event_townhall` | handler | handler create_virtual_event_townhall |
| `create_virtual_event_webinar` | handler | handler create_virtual_event_webinar |
| `delete_audio_routing_group` | handler | handler delete_audio_routing_group |
| `delete_channel` | handler | handler delete_channel |
| `delete_channel_tab` | handler | handler delete_channel_tab |
| `delete_chat` | handler | handler delete_chat |
| `delete_group` | handler | handler delete_group |
| `delete_shared_with_team` | handler | handler delete_shared_with_team |
| `delete_team` | handler | handler delete_team |
| `delete_user` | handler | handler delete_user |
| `get_all_channel_messages` | handler | handler get_all_channel_messages |
| `get_all_messages` | handler | handler get_all_messages |
| `get_all_messages_delta` | handler | handler get_all_messages_delta |
| `get_all_retained_messages` | handler | handler get_all_retained_messages |
| `get_call_record` | handler | handler get_call_record |
| `get_channel_member` | handler | handler get_channel_member |
| `get_channel_message` | handler | handler get_channel_message |
| `get_channel_tab` | handler | handler get_channel_tab |
| `get_chat` | handler | handler get_chat |
| `get_chat_between_user_app` | handler | handler get_chat_between_user_app |
| `get_chat_member` | handler | handler get_chat_member |
| `get_chat_message` | handler | handler get_chat_message |
| `get_chat_message_hosted_content` | handler | handler get_chat_message_hosted_content |
| `get_chat_tab` | handler | handler get_chat_tab |
| `get_content_sharing_session` | handler | handler get_content_sharing_session |
| `get_deleted_chat` | handler | handler get_deleted_chat |
| `get_files_folder` | handler | handler get_files_folder |
| `get_group` | handler | handler get_group |
| `get_groups_delta` | handler | handler get_groups_delta |
| `get_primary_channel` | handler | handler get_primary_channel |
| `get_pstn_calls` | handler | handler get_pstn_calls |
| `get_shared_with_team` | handler | handler get_shared_with_team |
| `get_specific_chat_installed_app` | handler | handler get_specific_chat_installed_app |
| `get_team` | handler | handler get_team |
| `get_team_member` | handler | handler get_team_member |
| `get_townhalls_by_user_id_and_role` | handler | handler get_townhalls_by_user_id_and_role |
| `get_townhalls_by_user_role` | handler | handler get_townhalls_by_user_role |
| `get_user` | handler | handler get_user |
| `get_virtual_event_townhall` | handler | handler get_virtual_event_townhall |
| `get_virtual_event_webinar` | handler | handler get_virtual_event_webinar |
| `get_webinars_by_user_id_and_role` | handler | handler get_webinars_by_user_id_and_role |
| `get_webinars_by_user_role` | handler | handler get_webinars_by_user_role |
| `install_app_in_chat` | handler | handler install_app_in_chat |
| `keep_alive_call` | handler | handler keep_alive_call |
| `list_all_channel_members` | handler | handler list_all_channel_members |
| `list_all_channels` | handler | handler list_all_channels |
| `list_call_participants_v2` | handler | handler list_call_participants_v2 |
| `list_call_records` | handler | handler list_call_records |
| `list_call_sessions` | handler | handler list_call_sessions |
| `list_channel_members` | handler | handler list_channel_members |
| `list_channel_message_replies` | handler | handler list_channel_message_replies |
| `list_channel_messages` | handler | handler list_channel_messages |
| `list_channels` | handler | handler list_channels |
| `list_chat_installed_apps` | handler | handler list_chat_installed_apps |
| `list_chat_messages` | handler | handler list_chat_messages |
| `list_chat_permission_grants` | handler | handler list_chat_permission_grants |
| `list_chat_tabs` | handler | handler list_chat_tabs |
| `list_chats` | handler | handler list_chats |
| `list_content_sharing_sessions` | handler | handler list_content_sharing_sessions |
| `list_group_members` | handler | handler list_group_members |
| `list_group_owners` | handler | handler list_group_owners |
| `list_groups` | handler | handler list_groups |
| `list_incoming_channels` | handler | handler list_incoming_channels |
| `list_pinned_chat_messages` | handler | handler list_pinned_chat_messages |
| `list_shared_with_teams` | handler | handler list_shared_with_teams |
| `list_tabs_in_channel` | handler | handler list_tabs_in_channel |
| `list_team_members` | handler | handler list_team_members |
| `list_teams` | handler | handler list_teams |
| `list_teamwork_tags` | handler | handler list_teamwork_tags |
| `list_users` | handler | handler list_users |
| `list_virtual_event_townhalls` | handler | handler list_virtual_event_townhalls |
| `list_virtual_event_webinars` | handler | handler list_virtual_event_webinars |
| `log_teleconference_device_quality` | handler | handler log_teleconference_device_quality |
| `mute_participant` | handler | handler mute_participant |
| `pin_chat_message` | handler | handler pin_chat_message |
| `provision_channel_email` | handler | handler provision_channel_email |
| `publish_virtual_event_townhall` | handler | handler publish_virtual_event_townhall |
| `publish_virtual_event_webinar` | handler | handler publish_virtual_event_webinar |
| `reject_call` | handler | handler reject_call |
| `remove_channel_email` | handler | handler remove_channel_email |
| `remove_channel_member` | handler | handler remove_channel_member |
| `remove_chat_member` | handler | handler remove_chat_member |
| `remove_group_member` | handler | handler remove_group_member |
| `remove_group_owner` | handler | handler remove_group_owner |
| `remove_tab_from_chat` | handler | handler remove_tab_from_chat |
| `remove_team_member` | handler | handler remove_team_member |
| `remove_team_members_in_bulk` | handler | handler remove_team_members_in_bulk |
| `restore_user` | handler | handler restore_user |
| `send_channel_message` | handler | handler send_channel_message |
| `send_chat_message` | handler | handler send_chat_message |
| `set_channel_message_reaction` | handler | handler set_channel_message_reaction |
| `set_chat_message_reaction` | handler | handler set_chat_message_reaction |
| `set_user_status_message` | handler | handler set_user_status_message |
| `soft_delete_channel_message` | handler | handler soft_delete_channel_message |
| `soft_delete_chat_message` | handler | handler soft_delete_chat_message |
| `start_hold_music` | handler | handler start_hold_music |
| `stop_hold_music` | handler | handler stop_hold_music |
| `unarchive_channel` | handler | handler unarchive_channel |
| `unarchive_team` | handler | handler unarchive_team |
| `undo_delete_chat` | handler | handler undo_delete_chat |
| `undo_soft_delete_channel_message` | handler | handler undo_soft_delete_channel_message |
| `undo_soft_delete_chat_message` | handler | handler undo_soft_delete_chat_message |
| `uninstall_app_from_chat` | handler | handler uninstall_app_from_chat |
| `unpin_chat_message` | handler | handler unpin_chat_message |
| `unset_channel_message_reaction` | handler | handler unset_channel_message_reaction |
| `unset_chat_message_reaction` | handler | handler unset_chat_message_reaction |
| `update_channel` | handler | handler update_channel |
| `update_channel_member` | handler | handler update_channel_member |
| `update_channel_message` | handler | handler update_channel_message |
| `update_channel_tab` | handler | handler update_channel_tab |
| `update_chat` | handler | handler update_chat |
| `update_chat_message` | handler | handler update_chat_message |
| `update_chat_tab` | handler | handler update_chat_tab |
| `update_group` | handler | handler update_group |
| `update_recording_status` | handler | handler update_recording_status |
| `update_team` | handler | handler update_team |
| `update_team_member` | handler | handler update_team_member |
| `update_teamwork_tag` | handler | handler update_teamwork_tag |
| `update_user` | handler | handler update_user |
| `update_virtual_event_townhall` | handler | handler update_virtual_event_townhall |
| `update_virtual_event_webinar` | handler | handler update_virtual_event_webinar |
| `upgrade_chat_installed_app` | handler | handler upgrade_chat_installed_app |
