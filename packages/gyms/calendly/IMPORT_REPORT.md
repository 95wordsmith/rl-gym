# Import report — calendly

Written by `gymctl import-mcp`. It records what was read, what was decided automatically and what a person
decided in `import.json` / `tools/handlers.py`. Re-running the import rewrites this file.

## Summary

- Tools: **55**
- Tables: **27**
- Seed databases: **1** (`db_1772551734150_9tf0dkpha`)
- Bound handler: **55**
- Unresolved: **0**
- Tool tests on the default database: **323 passed, 0 failed, 0 skipped** (323 cases)

## Seed databases

| Id | Name | Exported | Latest record | Rows | Tables |
|---|---|---|---|---:|---:|
| `db_1772551734150_9tf0dkpha` | vav-calendly-new | 2026-03-03 15:28:59 | 2025-12-05 18:50:56 | 8,148 | 27 |

## Table layout (inferred)

`i` whole number, `n` number, `b` true/false, `ts` time stamp, `d` date, `j` JSON, `→` reference, `!` unique, `++` numbered automatically.

```
users [200] pk=id :: id, uri, name, slug!, email!, scheduling_url, timezone, time_notation, avatar_url, locale, current_organization, resource_type, token, created_at:ts, updated_at:ts
organizations [39] pk=id :: id, uri, kind, name, plan, stage, created_at:ts, updated_at:ts
user_availability_schedules [290] pk=id :: id, uri, is_default:b, name, user_uri, timezone, created_at:ts, updated_at:ts
availability_rules [970] pk=id :: id, schedule_id→user_availability_schedules, type, wday, date:d, intervals:j
meeting_locations [10] pk=id :: id, kind, connected:b
routing_forms [147] pk=id :: id, uri, organization, name, status, created_at:ts, updated_at:ts
guests [70] pk=id :: id, email, created_at:ts, updated_at:ts
calendar_events [200] pk=id :: id, kind, external_id
groups [72] pk=id :: id, uri, name, organization, created_at:ts, updated_at:ts, member_count:i
event_types [400] pk=id :: id, uri, name, description, duration:i, slug!, scheduling_url, booking_method, active:b, profile_owner, resource_type, duration_options:j, kind, pooling_type, classification, color, internal_note, description_plain, description_html, secret:b, custom_questions:j, deleted_at:ts, admin_managed:b, locations:j, position:i, locale, profile_type, profile_name, created_at:ts, updated_at:ts
event_type_availability_schedules [436] pk=id :: id, event_type, availability_setting, schedule_uri, created_at:ts
scheduled_events [154] pk=id :: id, uri, name, meeting_notes_plain, meeting_notes_html, status, start_time:ts, end_time:ts, event_type, location:j, invitees_counter:j, event_memberships:j, event_guests:j, cancellation:j, calendar_event:j, resource_type, created_at:ts, updated_at:ts
scheduling_links [192] pk=id :: id, booking_url, owner, owner_type, max_event_count:i, created_at:ts, updated_at:ts
organization_invitations [300] pk=id :: id, uri, organization_uri, email, status, created_at:ts, updated_at:ts, last_sent_at:ts, user
organization_memberships [200] pk=id :: id, uri, role, user_uri, organization_uri, created_at:ts, updated_at:ts
webhook_subscriptions [150] pk=uuid :: uuid, uri, callback_url, created_at:ts, updated_at:ts, retry_started_at:ts, state, events:j, scope, organization, user, group, creator
group_relationships [205] pk=id :: id, uri, role, type, membership_uri, membership_role, organization, groups, user_object:j, created_at:ts, updated_at:ts
routing_form_questions [364] pk=id :: id, routing_form_id→routing_forms, name, type, required:b, answer_choices:j, created_at:ts, updated_at:ts, resource_type
shares [151] pk=id :: id, event_type, name, duration:i, duration_options:j, period_type, start_date:d, end_date:d, max_booking_time:i, hide_location:b, position:i, kind, locations:j, availability_rule:j, created_at:ts, updated_at:ts
activity_log_entries [1477] pk=id :: id, uri, occurred_at:ts, namespace, action, fully_qualified_name, details:j, organization, actor_uri, actor_display_name, actor_email, actor_group_uri, actor_group_name, actor_group_role, actor_role, created_at:ts, updated_at:ts
invitees [329] pk=id :: id, uri, email, name, first_name, last_name, status, event, timezone, questions_and_answers:j, tracking:j, rescheduled:b, old_invitee, new_invitee, cancel_url, reschedule_url, routing_form_submission, cancellation:j, payment:j, no_show:j, reconfirmation:j, scheduling_method, invitee_scheduled_by, resource_type, created_at:ts, updated_at:ts
routing_form_submissions [156] pk=id :: id, uri, routing_form_uuid→routing_forms, tracking:j, result:j, submitter, submitter_type, created_at:ts, updated_at:ts
routing_form_submission_answers [375] pk=id :: id, submission_id→routing_form_submissions, question_uuid→routing_form_questions, question, answer, created_at:ts, updated_at:ts
invitee_no_shows [10] pk=id :: id, uri, invitee, created_at:ts
cancellations [29] pk=id :: id, canceled_by, reason, canceler_type, created_at:ts
outgoing_communications [792] pk=id :: id, type, to, from, subject, body, sender_uri, sender_email, organization_uri, event_type_uri, event_uri, scheduling_url, sent_at:ts, created_at:ts, resource_type
user_busy_times [430] pk=id :: id, type, start_time:ts, end_time:ts, buffered_start_time:ts, buffered_end_time:ts, event_uri, user_uri, created_at:ts, updated_at:ts
```

Overrides from `import.json` → `schema`:

```json
{
  "tables": {
    "organization_invitations": {
      "columns": {
        "email": {
          "unique": false
        }
      }
    },
    "guests": {
      "columns": {
        "email": {
          "unique": false
        }
      }
    },
    "event_types": {
      "columns": {
        "secret": {
          "type": "BOOLEAN"
        }
      }
    },
    "invitees": {
      "columns": {
        "rescheduled": {
          "type": "BOOLEAN"
        }
      }
    },
    "routing_form_questions": {
      "columns": {
        "required": {
          "type": "BOOLEAN"
        }
      }
    },
    "meeting_locations": {
      "columns": {
        "connected": {
          "type": "BOOLEAN"
        }
      }
    }
  },
  "extra_sql": "-- What a one-off event type carries beyond an event type. The published data has no column for the host,\n-- the co-hosts, the time zone and the date range that create_one_off_event_type takes.\nCREATE TABLE one_off_event_types (\n  event_type TEXT PRIMARY KEY,\n  host TEXT NOT NULL,\n  co_hosts JSON,\n  timezone TEXT NOT NULL,\n  start_date DATE NOT NULL,\n  end_date DATE NOT NULL,\n  created_at TIMESTAMP\n);\n"
}
```

## Tools

| Tool | How | What it does |
|---|---|---|
| `cancel_event` | handler | handler cancel_event |
| `create_availability_rule` | handler | handler create_availability_rule |
| `create_event_type` | handler | handler create_event_type |
| `create_invitee_no_show` | handler | handler create_invitee_no_show |
| `create_one_off_event_type` | handler | handler create_one_off_event_type |
| `create_share` | handler | handler create_share |
| `create_single_use_scheduling_link` | handler | handler create_single_use_scheduling_link |
| `create_user` | handler | handler create_user |
| `create_user_availability_schedule` | handler | handler create_user_availability_schedule |
| `create_user_busy_time` | handler | handler create_user_busy_time |
| `create_webhook_subscription` | handler | handler create_webhook_subscription |
| `delete_invitee_data` | handler | handler delete_invitee_data |
| `delete_invitee_no_show` | handler | handler delete_invitee_no_show |
| `delete_scheduled_event_data` | handler | handler delete_scheduled_event_data |
| `delete_webhook_subscription` | handler | handler delete_webhook_subscription |
| `export_user` | handler | handler export_user |
| `get_current_user` | handler | handler get_current_user |
| `get_event` | handler | handler get_event |
| `get_event_invitee` | handler | handler get_event_invitee |
| `get_event_type` | handler | handler get_event_type |
| `get_group` | handler | handler get_group |
| `get_group_relationship` | handler | handler get_group_relationship |
| `get_invitee_no_show` | handler | handler get_invitee_no_show |
| `get_organization` | handler | handler get_organization |
| `get_organization_invitation` | handler | handler get_organization_invitation |
| `get_organization_membership` | handler | handler get_organization_membership |
| `get_routing_form` | handler | handler get_routing_form |
| `get_routing_form_submission` | handler | handler get_routing_form_submission |
| `get_sample_webhook_data` | handler | handler get_sample_webhook_data |
| `get_user` | handler | handler get_user |
| `get_user_availability_schedule` | handler | handler get_user_availability_schedule |
| `get_webhook_subscription` | handler | handler get_webhook_subscription |
| `invite_user_to_organization` | handler | handler invite_user_to_organization |
| `list_activity_log_entries` | handler | handler list_activity_log_entries |
| `list_event_invitees` | handler | handler list_event_invitees |
| `list_event_type_availability_schedules` | handler | handler list_event_type_availability_schedules |
| `list_event_type_available_times` | handler | handler list_event_type_available_times |
| `list_event_type_hosts` | handler | handler list_event_type_hosts |
| `list_events` | handler | handler list_events |
| `list_group_relationships` | handler | handler list_group_relationships |
| `list_groups` | handler | handler list_groups |
| `list_organization_invitations` | handler | handler list_organization_invitations |
| `list_organization_memberships` | handler | handler list_organization_memberships |
| `list_outgoing_communications` | handler | handler list_outgoing_communications |
| `list_routing_form_submissions` | handler | handler list_routing_form_submissions |
| `list_routing_forms` | handler | handler list_routing_forms |
| `list_user_availability_schedules` | handler | handler list_user_availability_schedules |
| `list_user_busy_times` | handler | handler list_user_busy_times |
| `list_user_meeting_locations` | handler | handler list_user_meeting_locations |
| `list_users_event_types` | handler | handler list_users_event_types |
| `list_webhook_subscriptions` | handler | handler list_webhook_subscriptions |
| `remove_user_from_organization` | handler | handler remove_user_from_organization |
| `revoke_organization_invitation` | handler | handler revoke_organization_invitation |
| `update_event_type` | handler | handler update_event_type |
| `update_event_type_availability_schedule` | handler | handler update_event_type_availability_schedule |
