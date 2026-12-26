# Import report — confluence

Written by `gymctl import-mcp`. It records what was read, what was decided automatically and what a person
decided in `import.json` / `tools/handlers.py`. Re-running the import rewrites this file.

## Summary

- Tools: **212**
- Tables: **62**
- Seed databases: **1** (`db_1779717632460_f9h20rwyy`)
- Bound handler: **212**
- Unresolved: **0**
- Tool tests on the default database: **791 passed, 0 failed, 0 skipped** (791 cases)

## Seed databases

| Id | Name | Exported | Latest record | Rows | Tables |
|---|---|---|---|---:|---:|
| `db_1779717632460_f9h20rwyy` | Confluence | 2026-05-25 14:01:41 | 2025-11-18 23:59:59 | 42,367 | 62 |

## Table layout (inferred)

`i` whole number, `n` number, `b` true/false, `ts` time stamp, `d` date, `j` JSON, `→` reference, `!` unique, `++` numbered automatically.

```
admin_keys [10] pk=id :: id:i, user_id→confluence_users, key, created_at:ts, expires_at:ts, is_active:b, database_id:i
app_properties [30] pk=id :: id:i, key, value:j, created_at:ts, updated_at:ts
attachment_bodies [50] pk=- :: attachment_id:i→attachments, version_number:i, representation, body_content
attachment_labels [132] pk=attachment_id,label_id :: attachment_id:i→attachments, label_id:i→labels, applied_at:ts, applied_by→confluence_users
attachment_properties [414] pk=property_id :: property_id:i, attachment_id:i→attachments, key, value:j, created_at:ts, updated_at:ts
attachment_versions [50] pk=- :: attachment_id:i→attachments, version_number:i, uploaded_by→confluence_users, uploaded_at:ts, message, minor_edit:b, content_type_modified:i, collaborators:j
attachments [150] pk=attachment_id :: attachment_id:i, filename, title, media_type, size_bytes:i, status, current_version:i, created_by→confluence_users, created_at:ts, page_id:i→content_pages, blog_id:i→content_blogposts, custom_content_id:i→custom_content, label_id:i
blogpost_bodies [748] pk=- :: blog_id:i→content_blogposts, version_number:i, representation, body_storage, body_atlas_doc_format:j, body_view
blogpost_labels [50] pk=blog_post_id,label_id :: blog_post_id:i, label_id:i→labels, applied_at:ts, applied_by→confluence_users
blogpost_versions [748] pk=- :: blog_id:i→content_blogposts, version_number:i, edited_by→confluence_users, edited_at:ts, message, minor_edit:b
classification_levels [5] pk=id :: id, status, order:n, name, description, guideline, color
confluence_group_members [150] pk=group_id,user_id :: group_id→confluence_groups, user_id→confluence_users, added_at:ts
confluence_groups [50] pk=group_id :: group_id, name, created_at:ts
confluence_users [50] pk=user_id :: user_id, email!, display_name, time_zone, active:b, created_at:ts, updated_at:ts
content_blogposts [250] pk=blog_id :: blog_id:i, space_id:i→spaces, title, status, current_version:i, author_id→confluence_users, created_by→confluence_users, classification_level_id→classification_levels, is_favorited_by_current_user:b, private:b, created_at:ts, updated_at:ts, deleted_at:ts
content_data_policies [402] pk=policy_id :: policy_id:i, content_type, content_id:i, space_id:i→spaces, is_blocked:b, block_reason, applied_by→confluence_users, applied_at:ts, updated_at:ts
content_pages [2000] pk=content_id :: content_id:i, space_id:i→spaces, parent_content_id:i, parent_type, title, status, current_version:i, position:i, subtype, created_by→confluence_users, owner_id→confluence_users, last_owner_id→confluence_users, created_at:ts, updated_at:ts, classification_level_id→classification_levels
content_properties [50] pk=property_id :: property_id:i, content_type, content_id:i, key, value:j, current_version:i, created_at:ts, created_by→confluence_users, updated_at:ts
content_property_versions [119] pk=- :: property_id:i, version_number:i, author_id→confluence_users, created_at:ts, message, minor_edit:b, value:j
content_restrictions [1299] pk=restriction_id :: restriction_id:i, content_id:i, operation, subject_type, subject_id, created_at:ts, created_by→confluence_users
custom_content [4000] pk=custom_content_id :: custom_content_id:i, space_id:i→spaces, page_id:i→content_pages, blog_post_id:i, parent_custom_content_id:i→custom_content, title, type, status, current_version:i, author_id→confluence_users, created_at:ts, updated_at:ts
custom_content_bodies [50] pk=- :: custom_content_id:i→custom_content, version_number:i, representation, body_content
custom_content_labels [50] pk=custom_content_id,label_id :: custom_content_id:i→custom_content, label_id:i→labels, applied_at:ts, applied_by→confluence_users
custom_content_versions [6391] pk=- :: custom_content_id:i→custom_content, version_number:i, author_id→confluence_users, created_at:ts, message, minor_edit:b, content_type_modified:i, collaborators:j
data_policy_metadata [4] pk=metadata_id :: metadata_id:i, workspace_id, any_content_blocked:i, created_at:ts, updated_at:ts
databases [50] pk=id :: id:i, type, status, title, parent_id, parent_type, position:i, space_id:i→spaces, author_id→confluence_users, owner_id→confluence_users, created_at:ts, updated_at:ts, version_number:i, version_created_at:ts, version_message, version_author_id→confluence_users, body_content, body_format, classification_level_id→classification_levels
favorites [150] pk=favorite_id :: favorite_id:i, user_id→confluence_users, subject_type, content_id:i, space_id:i→spaces, created_at:ts
folders [50] pk=folder_id :: folder_id:i, space_id:i→spaces, parent_id, parent_type, title, status, position:i, author_id→confluence_users, owner_id→confluence_users, created_at:ts, updated_at:ts, version_number:i, version_message
footer_comment_versions [210] pk=- :: comment_id:i, version_number:i, author_id→confluence_users, created_at:ts, message, minor_edit:b, content_type_modified:i, collaborators:j, body_storage, body_atlas_doc_format:j, body_view
footer_comments [100] pk=comment_id :: comment_id:i, page_id:i→content_pages, blog_post_id:i, attachment_id:i→attachments, custom_content_id:i→custom_content, parent_comment_id:i, status, current_version:i, created_by→confluence_users, created_at:ts, updated_at:ts, deleted_at:ts
inline_comment_versions [552] pk=- :: comment_id:i→inline_comments, version_number:i, author_id→confluence_users, created_at:ts, message, minor_edit:b, content_type_modified:i, collaborators:j, body_storage, body_atlas_doc_format:j, body_view
inline_comments [200] pk=comment_id :: comment_id:i, page_id:i→content_pages, blog_post_id:i, parent_comment_id:i→inline_comments, status, current_version:i, created_by→confluence_users, created_at:ts, updated_at:ts, resolution_status, last_modifier_id→confluence_users, last_modified_at:ts, text_selection, text_selection_match_count:i, text_selection_match_index:i, inline_marker_ref, inline_original_selection, deleted_at:ts
labels [32] pk=label_id :: label_id:i, name, prefix, created_at:ts
likes [100] pk=like_id :: like_id:i, source_type, content_id:i, comment_id:i, user_id→confluence_users, created_at:ts
mentions [100] pk=mention_id :: mention_id:i, source_type, content_id:i, comment_id:i, mentioned_user_id→confluence_users, created_at:ts
oauth_access_tokens [50] pk=id :: id, encoded_token, api_token, scope, status, user_email, created_at:ts, last_used_at:ts
operation_logs [500] pk=log_id :: log_id:i, operation, target_type, content_type, content_id, user_id→confluence_users, executed_at:ts, success, error_message, ip_address, user_agent
page_bodies [12921] pk=- :: content_id:i, version_number:i, representation, body_content
page_labels [50] pk=content_id,label_id :: content_id:i, label_id:i→labels, applied_at:ts, applied_by→confluence_users
page_links [500] pk=content_id,linked_content_id :: content_id:i, linked_content_id:i, first_seen_at:ts, last_seen_at:ts
page_versions [6791] pk=- :: content_id:i, version_number:i, edited_by→confluence_users, edited_at:ts, message, minor_edit:b
permitted_operations [50] pk=operation_id :: operation_id:i, content_type, content_id, operation, target_type, subject_type, subject_id, created_at:ts, created_by→confluence_users, updated_at:ts, description, conditions:j
reactions [100] pk=reaction_id :: reaction_id:i, source_type, content_id:i, comment_id:i, emoji, reacted_by→confluence_users, reacted_at:ts
redaction_history [163] pk=history_id :: history_id:i, redaction_id→redactions, operation, performed_by→confluence_users, performed_at:ts, operation_details:j
redaction_sessions [100] pk=session_id :: session_id, content_type, content_id:i, session_started_by→confluence_users, session_started_at:ts, content_created_at:ts, clean_history:b, total_redactions:i, session_metadata:j
redactions [100] pk=redaction_id :: redaction_id, content_type, content_id:i, section_type, json_pointer, from_index:i, to_index:i, reason, original_text, redacted_by→confluence_users, redacted_at:ts, content_created_at:ts, clean_history:b, is_active:b
smart_links [50] pk=content_id :: content_id:i, space_id:i→spaces, parent_content_id:i, parent_type, title, status, embed_url, position:i, author_id→confluence_users, owner_id→confluence_users, created_at:ts, updated_at:ts, version_number:i, version_message
space_data_policies [50] pk=policy_id :: policy_id:i, space_id:i→spaces, any_content_blocked:i, blocked_content_types:j, policy_reason, applied_by→confluence_users, applied_at:ts, updated_at:ts
space_permission_assignments [25] pk=id :: id, space_id, principal_type, principal_id, operation_key, operation_target_type, created_at:ts, created_by→confluence_users
space_permission_catalog [8] pk=id :: id, display_name, description, required_permission_ids:j, created_at:ts, updated_at:ts
space_permissions [200] pk=permission_id :: space_id:i→spaces, permission_id:i, subject_type, subject_id, operation, granted_at:ts, granted_by→confluence_users
space_properties [50] pk=property_id :: property_id, space_id:i→spaces, key, value:j, created_at:ts, created_by→confluence_users, version_number:i, version_created_at:ts, version_created_by→confluence_users, version_message
space_role_assignments [50] pk=assignment_id :: assignment_id:i, space_id, role_id:i→space_roles, subject_type, subject_id, assigned_by→confluence_users, assigned_at:ts
space_role_configurations [1] pk=id :: id:i, mode, created_at:ts, updated_at:ts
space_roles [50] pk=role_id :: role_id:i, name, description, is_default:b, is_system:b, permissions:j, created_at:ts, updated_at:ts
spaces [50] pk=space_id :: space_key, space_id:i, name, alias, type, status, description, homepage_content_id, current_active_alias, default_classification_level_id→classification_levels, created_by→confluence_users, created_at:ts, updated_at:ts
tasks [1430] pk=task_id :: task_id:i, source_type, content_id:i, comment_id:i, summary, assignee_user_id→confluence_users, status, due_date:d, created_by→confluence_users, created_at:ts, completed_at:ts
watches [100] pk=watch_id :: watch_id:i, subject_type, space_id:i→spaces, content_id:i, user_id→confluence_users, created_at:ts
whiteboard_properties [59] pk=property_id :: property_id:i, whiteboard_id:i→whiteboards, key, value, created_at:ts, updated_at:ts
whiteboard_restrictions [23] pk=restriction_id :: restriction_id:i, whiteboard_id:i→whiteboards, operation, subject_type, subject_id, created_at:ts, created_by→confluence_users
whiteboard_versions [50] pk=whiteboard_id,version_number :: whiteboard_id:i→whiteboards, version_number:i, author_id→confluence_users, created_at:ts, message, minor_edit:b, content_data:j
whiteboards [50] pk=whiteboard_id :: whiteboard_id:i, space_id:i→spaces, title, status, parent_id, parent_type, position:i, author_id→confluence_users, owner_id→confluence_users, created_at:ts, updated_at:ts, current_version:i, classification_level_id→classification_levels, template_key, locale, is_private:b
```

Overrides from `import.json` → `schema`:

```json
{
  "tables": {
    "page_labels": {
      "pk": [
        "content_id",
        "label_id"
      ]
    },
    "whiteboard_versions": {
      "pk": [
        "whiteboard_id",
        "version_number"
      ]
    }
  },
  "no_fk": [
    "admin_keys.database_id",
    "attachments.current_version",
    "content_blogposts.current_version",
    "content_pages.current_version",
    "content_properties.current_version",
    "custom_content.current_version",
    "footer_comments.current_version",
    "inline_comments.current_version",
    "whiteboards.current_version",
    "content_data_policies.content_id",
    "content_properties.content_id",
    "page_links.linked_content_id",
    "redaction_sessions.content_id",
    "redactions.content_id",
    "smart_links.parent_content_id",
    "attachments.label_id"
  ],
  "extra_sql": "-- Columns the tools take or return that the published data has no place for.\nALTER TABLE \"tasks\" ADD COLUMN \"completed_by\" TEXT;\nALTER TABLE \"tasks\" ADD COLUMN \"updated_at\" TIMESTAMP;\nALTER TABLE \"content_pages\" ADD COLUMN \"deleted_at\" TIMESTAMP;\nALTER TABLE \"custom_content\" ADD COLUMN \"deleted_at\" TIMESTAMP;\nALTER TABLE \"attachments\" ADD COLUMN \"deleted_at\" TIMESTAMP;\nALTER TABLE \"whiteboards\" ADD COLUMN \"deleted_at\" TIMESTAMP;\nALTER TABLE \"databases\" ADD COLUMN \"deleted_at\" TIMESTAMP;\nALTER TABLE \"folders\" ADD COLUMN \"deleted_at\" TIMESTAMP;\nALTER TABLE \"smart_links\" ADD COLUMN \"deleted_at\" TIMESTAMP;\nALTER TABLE \"databases\" ADD COLUMN \"is_private\" BOOLEAN;\nALTER TABLE \"spaces\" ADD COLUMN \"is_private\" BOOLEAN;\n\n-- Version of a property kept in the attachment / whiteboard property tables (they have no history table).\nALTER TABLE \"attachment_properties\" ADD COLUMN \"version_number\" INTEGER;\nALTER TABLE \"attachment_properties\" ADD COLUMN \"version_message\" TEXT;\nALTER TABLE \"attachment_properties\" ADD COLUMN \"version_author_id\" TEXT;\nALTER TABLE \"whiteboard_properties\" ADD COLUMN \"version_number\" INTEGER;\nALTER TABLE \"whiteboard_properties\" ADD COLUMN \"version_message\" TEXT;\nALTER TABLE \"whiteboard_properties\" ADD COLUMN \"version_author_id\" TEXT;\n\n-- Labels put on a space itself (get_labels_for_space). The seed labels only content, so this starts empty.\nCREATE TABLE space_labels (\n  space_id INTEGER NOT NULL,\n  label_id INTEGER NOT NULL,\n  applied_at TIMESTAMP,\n  applied_by TEXT,\n  PRIMARY KEY (space_id, label_id)\n);\n\n-- Invitations to the site (invite_a_list_of_emails_to_the_site). Nothing is ever sent.\nCREATE TABLE site_invitations (\n  invitation_id INTEGER PRIMARY KEY,\n  email TEXT NOT NULL,\n  status TEXT NOT NULL,\n  invited_by TEXT NOT NULL,\n  invited_at TIMESTAMP\n);\n"
}
```

## Notes

- tool 'get_labels_for_space_content' is defined twice in the source — the first definition is used
- tool 'get_labels_for_space' is defined twice in the source — the first definition is used
- table attachment_bodies: no primary key could be identified
- table attachment_versions: no primary key could be identified
- table blogpost_bodies: no primary key could be identified
- table blogpost_versions: no primary key could be identified
- table content_property_versions: no primary key could be identified
- table custom_content_bodies: no primary key could be identified
- table custom_content_versions: no primary key could be identified
- table footer_comment_versions: no primary key could be identified
- table inline_comment_versions: no primary key could be identified
- table page_bodies: no primary key could be identified
- table page_versions: no primary key could be identified

## Tools

| Tool | How | What it does |
|---|---|---|
| `check_site_access_for_a_list_of_emails` | handler | handler check_site_access_for_a_list_of_emails |
| `convert_content_ids_to_content_types` | handler | handler convert_content_ids_to_content_types |
| `create_a_space_role` | handler | handler create_a_space_role |
| `create_blog_post` | handler | handler create_blog_post |
| `create_bulk_user_lookup_using_ids` | handler | handler create_bulk_user_lookup_using_ids |
| `create_content_property_for_attachment` | handler | handler create_content_property_for_attachment |
| `create_content_property_for_blog_post` | handler | handler create_content_property_for_blog_post |
| `create_content_property_for_comment` | handler | handler create_content_property_for_comment |
| `create_content_property_for_custom_content` | handler | handler create_content_property_for_custom_content |
| `create_content_property_for_database` | handler | handler create_content_property_for_database |
| `create_content_property_for_folder` | handler | handler create_content_property_for_folder |
| `create_content_property_for_page` | handler | handler create_content_property_for_page |
| `create_content_property_for_smart_link_in_the_content_tree` | handler | handler create_content_property_for_smart_link_in_the_content_tree |
| `create_content_property_for_whiteboard` | handler | handler create_content_property_for_whiteboard |
| `create_custom_content` | handler | handler create_custom_content |
| `create_database` | handler | handler create_database |
| `create_folder` | handler | handler create_folder |
| `create_footer_comment` | handler | handler create_footer_comment |
| `create_inline_comment` | handler | handler create_inline_comment |
| `create_or_update_a_forge_app_property` | handler | handler create_or_update_a_forge_app_property |
| `create_page` | handler | handler create_page |
| `create_smart_link_in_the_content_tree` | handler | handler create_smart_link_in_the_content_tree |
| `create_space` | handler | handler create_space |
| `create_space_property_in_space` | handler | handler create_space_property_in_space |
| `create_whiteboard` | handler | handler create_whiteboard |
| `delete_a_space_role` | handler | handler delete_a_space_role |
| `delete_attachment` | handler | handler delete_attachment |
| `delete_blog_post` | handler | handler delete_blog_post |
| `delete_content_property_for_attachment_by_id` | handler | handler delete_content_property_for_attachment_by_id |
| `delete_content_property_for_blogpost_by_id` | handler | handler delete_content_property_for_blogpost_by_id |
| `delete_content_property_for_comment_by_id` | handler | handler delete_content_property_for_comment_by_id |
| `delete_content_property_for_custom_content_by_id` | handler | handler delete_content_property_for_custom_content_by_id |
| `delete_content_property_for_database_by_id` | handler | handler delete_content_property_for_database_by_id |
| `delete_content_property_for_folder_by_id` | handler | handler delete_content_property_for_folder_by_id |
| `delete_content_property_for_page_by_id` | handler | handler delete_content_property_for_page_by_id |
| `delete_content_property_for_smart_link_in_the_content_tree_by_id` | handler | handler delete_content_property_for_smart_link_in_the_content_tree_by_id |
| `delete_content_property_for_whiteboard_by_id` | handler | handler delete_content_property_for_whiteboard_by_id |
| `delete_custom_content` | handler | handler delete_custom_content |
| `delete_database` | handler | handler delete_database |
| `delete_folder` | handler | handler delete_folder |
| `delete_footer_comment` | handler | handler delete_footer_comment |
| `delete_inline_comment` | handler | handler delete_inline_comment |
| `delete_page` | handler | handler delete_page |
| `delete_smart_link_in_the_content_tree` | handler | handler delete_smart_link_in_the_content_tree |
| `delete_space_default_classification_level` | handler | handler delete_space_default_classification_level |
| `delete_space_property_by_id` | handler | handler delete_space_property_by_id |
| `delete_whiteboard` | handler | handler delete_whiteboard |
| `deletes_a_forge_app_property` | handler | handler deletes_a_forge_app_property |
| `disable_admin_key` | handler | handler disable_admin_key |
| `enable_admin_key` | handler | handler enable_admin_key |
| `get_a_forge_app_property_by_key` | handler | handler get_a_forge_app_property_by_key |
| `get_account_ids_of_likes_for_blog_post` | handler | handler get_account_ids_of_likes_for_blog_post |
| `get_account_ids_of_likes_for_footer_comment` | handler | handler get_account_ids_of_likes_for_footer_comment |
| `get_account_ids_of_likes_for_inline_comment` | handler | handler get_account_ids_of_likes_for_inline_comment |
| `get_account_ids_of_likes_for_page` | handler | handler get_account_ids_of_likes_for_page |
| `get_admin_key` | handler | handler get_admin_key |
| `get_all_ancestors_of_database` | handler | handler get_all_ancestors_of_database |
| `get_all_ancestors_of_folder` | handler | handler get_all_ancestors_of_folder |
| `get_all_ancestors_of_page` | handler | handler get_all_ancestors_of_page |
| `get_all_ancestors_of_smart_link_in_content_tree` | handler | handler get_all_ancestors_of_smart_link_in_content_tree |
| `get_all_ancestors_of_whiteboard` | handler | handler get_all_ancestors_of_whiteboard |
| `get_attachment_by_id` | handler | handler get_attachment_by_id |
| `get_attachment_comments` | handler | handler get_attachment_comments |
| `get_attachment_versions` | handler | handler get_attachment_versions |
| `get_attachments` | handler | handler get_attachments |
| `get_attachments_for_blog_post` | handler | handler get_attachments_for_blog_post |
| `get_attachments_for_custom_content` | handler | handler get_attachments_for_custom_content |
| `get_attachments_for_label` | handler | handler get_attachments_for_label |
| `get_attachments_for_page` | handler | handler get_attachments_for_page |
| `get_available_space_permissions` | handler | handler get_available_space_permissions |
| `get_available_space_roles` | handler | handler get_available_space_roles |
| `get_blog_post_by_id` | handler | handler get_blog_post_by_id |
| `get_blog_post_classification_level` | handler | handler get_blog_post_classification_level |
| `get_blog_post_versions` | handler | handler get_blog_post_versions |
| `get_blog_posts` | handler | handler get_blog_posts |
| `get_blog_posts_for_label` | handler | handler get_blog_posts_for_label |
| `get_blog_posts_in_space` | handler | handler get_blog_posts_in_space |
| `get_blogposts_for_label` | handler | handler get_blogposts_for_label |
| `get_child_custom_content` | handler | handler get_child_custom_content |
| `get_children_footer_comments` | handler | handler get_children_footer_comments |
| `get_children_inline_comments` | handler | handler get_children_inline_comments |
| `get_content_properties_for_attachment` | handler | handler get_content_properties_for_attachment |
| `get_content_properties_for_blog_post` | handler | handler get_content_properties_for_blog_post |
| `get_content_properties_for_comment` | handler | handler get_content_properties_for_comment |
| `get_content_properties_for_custom_content` | handler | handler get_content_properties_for_custom_content |
| `get_content_properties_for_database` | handler | handler get_content_properties_for_database |
| `get_content_properties_for_folder` | handler | handler get_content_properties_for_folder |
| `get_content_properties_for_page` | handler | handler get_content_properties_for_page |
| `get_content_properties_for_smart_link_in_the_content_tree` | handler | handler get_content_properties_for_smart_link_in_the_content_tree |
| `get_content_properties_for_whiteboard` | handler | handler get_content_properties_for_whiteboard |
| `get_content_property_for_attachment_by_id` | handler | handler get_content_property_for_attachment_by_id |
| `get_content_property_for_blog_post_by_id` | handler | handler get_content_property_for_blog_post_by_id |
| `get_content_property_for_comment_by_id` | handler | handler get_content_property_for_comment_by_id |
| `get_content_property_for_custom_content_by_id` | handler | handler get_content_property_for_custom_content_by_id |
| `get_content_property_for_database_by_id` | handler | handler get_content_property_for_database_by_id |
| `get_content_property_for_folder_by_id` | handler | handler get_content_property_for_folder_by_id |
| `get_content_property_for_page_by_id` | handler | handler get_content_property_for_page_by_id |
| `get_content_property_for_smart_link_in_the_content_tree_by_id` | handler | handler get_content_property_for_smart_link_in_the_content_tree_by_id |
| `get_content_property_for_whiteboard_by_id` | handler | handler get_content_property_for_whiteboard_by_id |
| `get_custom_content_by_id` | handler | handler get_custom_content_by_id |
| `get_custom_content_by_type` | handler | handler get_custom_content_by_type |
| `get_custom_content_by_type_in_blog_post` | handler | handler get_custom_content_by_type_in_blog_post |
| `get_custom_content_by_type_in_page` | handler | handler get_custom_content_by_type_in_page |
| `get_custom_content_by_type_in_space` | handler | handler get_custom_content_by_type_in_space |
| `get_custom_content_comments` | handler | handler get_custom_content_comments |
| `get_custom_content_versions` | handler | handler get_custom_content_versions |
| `get_data_policy_metadata_for_the_workspace` | handler | handler get_data_policy_metadata_for_the_workspace |
| `get_database_by_id` | handler | handler get_database_by_id |
| `get_database_classification_level` | handler | handler get_database_classification_level |
| `get_descendants_of_a_database` | handler | handler get_descendants_of_a_database |
| `get_descendants_of_a_smart_link` | handler | handler get_descendants_of_a_smart_link |
| `get_descendants_of_a_whiteboard` | handler | handler get_descendants_of_a_whiteboard |
| `get_descendants_of_folder` | handler | handler get_descendants_of_folder |
| `get_descendants_of_page` | handler | handler get_descendants_of_page |
| `get_direct_children_of_a_database` | handler | handler get_direct_children_of_a_database |
| `get_direct_children_of_a_folder` | handler | handler get_direct_children_of_a_folder |
| `get_direct_children_of_a_page` | handler | handler get_direct_children_of_a_page |
| `get_direct_children_of_a_smart_link` | handler | handler get_direct_children_of_a_smart_link |
| `get_direct_children_of_a_whiteboard` | handler | handler get_direct_children_of_a_whiteboard |
| `get_folder_by_id` | handler | handler get_folder_by_id |
| `get_footer_comment_by_id` | handler | handler get_footer_comment_by_id |
| `get_footer_comment_versions` | handler | handler get_footer_comment_versions |
| `get_footer_comments` | handler | handler get_footer_comments |
| `get_footer_comments_for_blog_post` | handler | handler get_footer_comments_for_blog_post |
| `get_footer_comments_for_page` | handler | handler get_footer_comments_for_page |
| `get_forge_app_properties` | handler | handler get_forge_app_properties |
| `get_inline_comment_by_id` | handler | handler get_inline_comment_by_id |
| `get_inline_comment_versions` | handler | handler get_inline_comment_versions |
| `get_inline_comments` | handler | handler get_inline_comments |
| `get_inline_comments_for_blog_post` | handler | handler get_inline_comments_for_blog_post |
| `get_inline_comments_for_page` | handler | handler get_inline_comments_for_page |
| `get_labels` | handler | handler get_labels |
| `get_labels_for_attachment` | handler | handler get_labels_for_attachment |
| `get_labels_for_custom_content` | handler | handler get_labels_for_custom_content |
| `get_labels_for_page` | handler | handler get_labels_for_page |
| `get_labels_for_space` | handler | handler get_labels_for_space |
| `get_labels_for_space_content` | handler | handler get_labels_for_space_content |
| `get_like_count_for_blog_post` | handler | handler get_like_count_for_blog_post |
| `get_like_count_for_footer_comment` | handler | handler get_like_count_for_footer_comment |
| `get_like_count_for_inline_comment` | handler | handler get_like_count_for_inline_comment |
| `get_like_count_for_page` | handler | handler get_like_count_for_page |
| `get_list_of_classification_levels` | handler | handler get_list_of_classification_levels |
| `get_page_by_id` | handler | handler get_page_by_id |
| `get_page_classification_level` | handler | handler get_page_classification_level |
| `get_page_versions` | handler | handler get_page_versions |
| `get_pages` | handler | handler get_pages |
| `get_pages_for_label` | handler | handler get_pages_for_label |
| `get_pages_in_space` | handler | handler get_pages_in_space |
| `get_permitted_operations_for_a_database` | handler | handler get_permitted_operations_for_a_database |
| `get_permitted_operations_for_a_folder` | handler | handler get_permitted_operations_for_a_folder |
| `get_permitted_operations_for_a_smart_link_in_the_content_tree` | handler | handler get_permitted_operations_for_a_smart_link_in_the_content_tree |
| `get_permitted_operations_for_a_whiteboard` | handler | handler get_permitted_operations_for_a_whiteboard |
| `get_permitted_operations_for_attachment` | handler | handler get_permitted_operations_for_attachment |
| `get_permitted_operations_for_blog_post` | handler | handler get_permitted_operations_for_blog_post |
| `get_permitted_operations_for_custom_content` | handler | handler get_permitted_operations_for_custom_content |
| `get_permitted_operations_for_footer_comment` | handler | handler get_permitted_operations_for_footer_comment |
| `get_permitted_operations_for_inline_comment` | handler | handler get_permitted_operations_for_inline_comment |
| `get_permitted_operations_for_page` | handler | handler get_permitted_operations_for_page |
| `get_permitted_operations_for_space` | handler | handler get_permitted_operations_for_space |
| `get_smart_link_in_the_content_tree_by_id` | handler | handler get_smart_link_in_the_content_tree_by_id |
| `get_space_by_id` | handler | handler get_space_by_id |
| `get_space_default_classification_level` | handler | handler get_space_default_classification_level |
| `get_space_permissions` | handler | handler get_space_permissions |
| `get_space_permissions_assignments` | handler | handler get_space_permissions_assignments |
| `get_space_properties_in_space` | handler | handler get_space_properties_in_space |
| `get_space_property_by_id` | handler | handler get_space_property_by_id |
| `get_space_role_assignments` | handler | handler get_space_role_assignments |
| `get_space_role_by_id` | handler | handler get_space_role_by_id |
| `get_space_role_mode` | handler | handler get_space_role_mode |
| `get_spaces` | handler | handler get_spaces |
| `get_spaces_with_data_policies` | handler | handler get_spaces_with_data_policies |
| `get_task_by_id` | handler | handler get_task_by_id |
| `get_tasks` | handler | handler get_tasks |
| `get_version_details_for_attachment_version` | handler | handler get_version_details_for_attachment_version |
| `get_version_details_for_blog_post_version` | handler | handler get_version_details_for_blog_post_version |
| `get_version_details_for_custom_content_version` | handler | handler get_version_details_for_custom_content_version |
| `get_version_details_for_footer_comment_version` | handler | handler get_version_details_for_footer_comment_version |
| `get_version_details_for_inline_comment_version` | handler | handler get_version_details_for_inline_comment_version |
| `get_version_details_for_page_version` | handler | handler get_version_details_for_page_version |
| `get_whiteboard_by_id` | handler | handler get_whiteboard_by_id |
| `get_whiteboard_classification_level` | handler | handler get_whiteboard_classification_level |
| `invite_a_list_of_emails_to_the_site` | handler | handler invite_a_list_of_emails_to_the_site |
| `redact_content_in_a_confluence_blog_post` | handler | handler redact_content_in_a_confluence_blog_post |
| `redact_content_in_a_confluence_page` | handler | handler redact_content_in_a_confluence_page |
| `reset_blog_post_classification_level` | handler | handler reset_blog_post_classification_level |
| `reset_database_classification_level` | handler | handler reset_database_classification_level |
| `reset_page_classification_level` | handler | handler reset_page_classification_level |
| `reset_whiteboard_classification_level` | handler | handler reset_whiteboard_classification_level |
| `set_space_role_assignments` | handler | handler set_space_role_assignments |
| `update_a_space_role` | handler | handler update_a_space_role |
| `update_blog_post` | handler | handler update_blog_post |
| `update_blog_post_classification_level` | handler | handler update_blog_post_classification_level |
| `update_content_property_for_attachment_by_id` | handler | handler update_content_property_for_attachment_by_id |
| `update_content_property_for_blog_post_by_id` | handler | handler update_content_property_for_blog_post_by_id |
| `update_content_property_for_comment_by_id` | handler | handler update_content_property_for_comment_by_id |
| `update_content_property_for_custom_content_by_id` | handler | handler update_content_property_for_custom_content_by_id |
| `update_content_property_for_database_by_id` | handler | handler update_content_property_for_database_by_id |
| `update_content_property_for_folder_by_id` | handler | handler update_content_property_for_folder_by_id |
| `update_content_property_for_page_by_id` | handler | handler update_content_property_for_page_by_id |
| `update_content_property_for_smart_link_in_the_content_tree_by_id` | handler | handler update_content_property_for_smart_link_in_the_content_tree_by_id |
| `update_content_property_for_whiteboard_by_id` | handler | handler update_content_property_for_whiteboard_by_id |
| `update_custom_content` | handler | handler update_custom_content |
| `update_database_classification_level` | handler | handler update_database_classification_level |
| `update_footer_comment` | handler | handler update_footer_comment |
| `update_inline_comment` | handler | handler update_inline_comment |
| `update_page` | handler | handler update_page |
| `update_page_classification_level` | handler | handler update_page_classification_level |
| `update_page_title` | handler | handler update_page_title |
| `update_space_default_classification_level` | handler | handler update_space_default_classification_level |
| `update_space_property_by_id` | handler | handler update_space_property_by_id |
| `update_task` | handler | handler update_task |
| `update_whiteboard_classification_level` | handler | handler update_whiteboard_classification_level |

## Notes from the configuration (added after the import run)

These notes are not written by the importer; a new import run removes them (they are repeated in `README.md`, section "How the tools behave in this gym").

- **214 entries, 212 tools.** The source tool file lists `get_labels_for_space_content` and `get_labels_for_space` twice each. The entries differ: the first definitions (kept, as the importer does) give `id` a minimum of 1, describe `prefix` as an enumeration (`my`, `team`), take `sort` as free text and document a `count` per label; the second definitions (dropped) give `prefix` and `sort` as patterns (`^(my|team)$`, `^(-?)?(name|created-date|id)$`) and document no `count`. The handlers accept exactly the sort words of the second definitions and return the `count` of the first, so nothing either definition promises is lost. No other entry was merged or dropped.
- **All 212 tools are handlers** (`tools/handlers.py`): every tool checks the acting user's API token scope and the access rules of the data, which the data-driven bindings cannot express. No top-level `scope` is used in the bindings.
- **Added to the schema, no rows added** (`import.json` -> `schema.extra_sql`, shown above): the columns `deleted_at` (pages, custom content, attachments, whiteboards, databases, folders, Smart Links), `tasks.completed_by`, `tasks.updated_at`, `spaces.is_private`, `databases.is_private`, version columns on `attachment_properties` and `whiteboard_properties`; the empty tables `space_labels` and `site_invitations`.
- **Blog post bodies.** The published input schema of `create_blog_post` and `update_blog_post` says the body is exactly one of two forms, but the nested form has no required field, so a simple `{representation, value}` body matches both and the schema check refuses it. The importer's `input_corrections` step into the first alternative and cannot replace the `oneOf` itself, so the schema was left as published; the nested form `{"storage": {"representation": "storage", "value": "..."}}` works and is what the tool tests and the documentation use.
- **Constants the tool tests depend on.** Everything is looked up in the database except three users the refusal cases act as: one with an active token that carries only the classic read scope for content, one whose token covers users only, and one whose token is revoked.
