"""Tools of the Confluence gym.

IMPORTANT - how this file came to be: the gym was imported from the *published definitions* of 212 tools
(names, descriptions, parameters) and one seed database. The code of the original tool server was not
available, so what each tool does is a reconstruction from those definitions, from the data and from the
Confluence Cloud REST API v2 the definitions follow. Where the definitions leave something open, the
choice made here is written down in the README ("How the tools behave in this gym").

House rules that every tool follows
-----------------------------------
* **Who is acting.** The acting user is a row of ``confluence_users``. Every call goes through that user's
  API token (``oauth_access_tokens``, found by e-mail): the token must be ``active`` and carry the OAuth
  scope of the operation (a classic scope such as ``read:confluence-content.all`` covers the granular
  scopes of its area). Otherwise the call is ``PERMISSION_DENIED``.
* **What the user can see.** A space is visible when the user holds any permission in it: a row of
  ``space_permissions`` or ``space_permission_assignments`` for the user, one of their groups or
  ``anonymous`` (which means everybody), a space role assigned to the user or a group, or having created
  the space. Content is visible when its space is, and: a draft only to its author, a private blog post or
  whiteboard only to its author / owner, a page only when its ``read`` restrictions (its own and those of
  its ancestor pages) include the user. What the user cannot see does not exist for them: ``NOT_FOUND``.
* **What the user can change.** Creating, updating, deleting and administering need the matching space
  permission; restrictions on a page or whiteboard narrow that further. A visible record the user may not
  change is ``PERMISSION_DENIED``.
* **Admin key.** A site admin whose admin key is enabled and not expired passes every space permission and
  content restriction (but still needs the token scope).
* **Results look like Confluence Cloud REST API v2.** camelCase fields, ids as strings, times as ISO 8601
  UTC, lists as ``{"results": [...], "_links": {"base", "next"}}`` with an opaque ``cursor``. The data
  names no site host, so links are site-relative (``/wiki/...``). An operation that the product answers
  with "204 No Content" returns a short confirmation that names what was changed.
* **Versions.** Every content update writes a new row to the version table of its type and moves
  ``current_version`` on; nothing is overwritten.
* **Trash.** current -> trashed (delete) -> deleted (purge). A deleted record is ``NOT_FOUND``; repeating a
  step is ``INVALID_TRANSITION``.
* **Nothing leaves the environment.** No e-mail, notification, upload or background job is run; what the
  database can record is recorded and the result says so.
* A tool that fails changes nothing.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
from datetime import UTC, datetime, timedelta
from typing import Any

from rlgym_sdk import conflict, invalid_transition, not_found, permission_denied, validation_error

BASE = "/wiki"
API = "/wiki/api/v2"
NOT_SENT = "Recorded only: this environment sends no e-mail or notification and runs no background job."

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_MOMENT = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.(\d{1,9}))?)?)?\s*(Z|z|[+-]\d{2}:?\d{2})?$")


# ======================================================================================================
# Small helpers
# ======================================================================================================
def _j(value: Any, fallback: Any = None) -> Any:
    """A JSON column as a Python value."""
    if value is None:
        return fallback
    if isinstance(value, (dict, list, bool, int, float)):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return value


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _flag(value: Any) -> bool:
    return bool(value) and str(value).strip().lower() not in ("0", "false", "no")


def _moment(value: Any, field: str) -> datetime:
    """An ISO 8601 argument as a UTC moment."""
    match = _MOMENT.match(str(value).strip()) if value is not None else None
    if not match:
        raise validation_error(f"{field} must be an ISO 8601 date-time such as 2026-05-20T09:30:00Z.", field=field, value=value)
    year, month, day, hour, minute, second, fraction, zone = match.groups()
    try:
        moment = datetime(int(year), int(month), int(day), int(hour or 0), int(minute or 0), int(second or 0), tzinfo=UTC)
    except ValueError:
        raise validation_error(f"{field} is not a real date-time.", field=field, value=value) from None
    if zone and zone not in ("Z", "z"):
        sign = 1 if zone[0] == "+" else -1
        digits = zone[1:].replace(":", "")
        moment -= sign * timedelta(hours=int(digits[:2]), minutes=int(digits[2:] or 0))
    return moment


def _stored(moment: datetime) -> str:
    """How the tables write a moment: ``2025-11-18 23:59:59`` (UTC)."""
    return moment.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S")


def _now(tk) -> str:
    return _stored(tk.ctx.now())


def _parse_stored(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    text = str(value).strip().replace("T", " ").rstrip("Z")
    for layout in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, layout).replace(tzinfo=UTC)
        except ValueError:
            continue
    return None


def _ts(value: Any) -> Any:
    """A stored moment the way the API writes it: ``2025-11-18T23:59:59.000Z``."""
    moment = _parse_stored(value)
    if moment is None:
        return value if value else None
    return moment.strftime("%Y-%m-%dT%H:%M:%S.") + f"{moment.microsecond // 1000:03d}Z"


def _epoch_ms(value: Any) -> int | None:
    moment = _parse_stored(value)
    return int(moment.timestamp() * 1000) if moment else None


def _int(value: Any, field: str, *, prefix: str = "") -> int:
    """An identifier argument as a number. ``"123"``, ``123`` and (for attachments) ``"att123"`` are accepted."""
    if isinstance(value, bool) or value is None:
        raise validation_error(f"{field} must be a numeric id.", field=field, value=value)
    if isinstance(value, int):
        number = value
    else:
        text = str(value).strip()
        if prefix and text.lower().startswith(prefix):
            text = text[len(prefix) :]
        if not re.fullmatch(r"\d{1,15}", text):
            raise validation_error(f"{field} must be a numeric id.", field=field, value=value)
        number = int(text)
    if number < 1:
        raise validation_error(f"{field} must be a positive id.", field=field, value=value)
    return number


def _opt_int(value: Any, field: str) -> int | None:
    return None if value is None or value == "" else _int(value, field)


def _sid(value: Any) -> Any:
    """Ids leave as strings, as in the REST API."""
    return None if value is None else str(value)


def _text(value: Any, field: str, *, required: bool = True, limit: int | None = None) -> str | None:
    if value is None:
        if required:
            raise validation_error(f"{field} is required.", field=field)
        return None
    if not isinstance(value, str):
        raise validation_error(f"{field} must be text.", field=field, value=value)
    text = value.strip()
    if not text:
        raise validation_error(f"{field} must not be empty.", field=field)
    if limit is not None and len(text) > limit:
        raise validation_error(f"{field} must be at most {limit} characters long.", field=field, length=len(text), limit=limit)
    return text


def _done(message: str, **fields: Any) -> dict[str, Any]:
    """The answer of an operation the product answers with '204 No Content'."""
    return {"success": True, "message": message, **fields}


def _in(values: Any) -> tuple[str, dict[str, Any]]:
    """``(:v0, :v1)`` and its parameters for an SQL ``IN`` list (never empty: an impossible value stands in)."""
    items = list(values)
    if not items:
        return "(NULL)", {}
    return "(" + ", ".join(f":in{index}" for index in range(len(items))) + ")", {f"in{index}": item for index, item in enumerate(items)}


def _rows_in(tk, sql: str, values: Any, **params: Any) -> list[dict[str, Any]]:
    """Run ``sql`` (which contains ``{in}``) for a long list of values in chunks."""
    items = list(dict.fromkeys(values))
    found: list[dict[str, Any]] = []
    for start in range(0, len(items), 400):
        marks, bound = _in(items[start : start + 400])
        found.extend(tk.db.query(sql.replace("{in}", marks), {**bound, **params}))
    return found


# ------------------------------------------------------------------------------------------ paging
def _query_key(tool: str, kw: dict[str, Any]) -> str:
    shown = {key: value for key, value in sorted(kw.items()) if key not in ("cursor", "limit") and value is not None}
    return hashlib.sha256((tool + "|" + _dump(shown)).encode("utf-8")).hexdigest()[:10]


def _cursor(offset: int, key: str) -> str:
    raw = json.dumps({"k": key, "o": offset}, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _offset(cursor: Any, key: str) -> int:
    if cursor is None or cursor == "":
        return 0
    try:
        raw = str(cursor)
        found = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)).decode("utf-8"))
        offset = int(found["o"])
        same = found["k"] == key
    except (ValueError, KeyError, TypeError, UnicodeDecodeError):
        raise validation_error("cursor is not a cursor this tool handed out.", field="cursor") from None
    if not same or offset < 0:
        raise validation_error("cursor belongs to a different query; start again without a cursor.", field="cursor")
    return offset


def _paged(tool: str, kw: dict[str, Any], items: list[Any], path: str, *, default: int = 25, render: Any = None) -> dict[str, Any]:
    """One page of ``items``: ``results`` plus ``_links`` with ``next`` when more follow.

    The cursor is the offset of the next page together with a fingerprint of the query, so it is the same
    every time and cannot be carried over to another query.
    """
    key = _query_key(tool, kw)
    start = _offset(kw.get("cursor"), key)
    limit = kw.get("limit")
    size = default if limit is None else int(limit)
    page = items[start : start + size] if size > 0 else []
    links: dict[str, Any] = {"base": BASE}
    if size > 0 and start + size < len(items):
        links["next"] = f"{API}{path}{'&' if '?' in path else '?'}cursor={_cursor(start + size, key)}&limit={size}"
    return {"results": [render(item) for item in page] if render else page, "_links": links}


def _sorted(items: list[dict[str, Any]], sort: Any, fields: dict[str, Any], default: str) -> list[dict[str, Any]]:
    """Sort by one of the API's sort words (``-`` in front for descending); the id breaks ties."""
    word = str(sort or default).strip()
    reverse = word.startswith("-")
    name = word.lstrip("-+")
    if name not in fields:
        raise validation_error(f"sort must be one of: {', '.join(sorted(fields))} (with '-' in front for descending).", field="sort", value=sort)
    key = fields[name]

    def value(item: dict[str, Any]) -> tuple[Any, ...]:
        found = key(item) if callable(key) else item.get(key)
        if isinstance(found, str):
            return (found is None, found.lower())
        return (found is None, found if found is not None else 0)

    tie = fields.get("id")
    ordered = sorted(items, key=lambda item: (tie(item) if callable(tie) else item.get(tie)) if tie else 0)
    return sorted(ordered, key=value, reverse=reverse)


# ======================================================================================================
# OAuth scopes
# ======================================================================================================
#: The OAuth 2.0 scopes each operation needs. Where the tool's description names them they are taken from it;
#: for the others the scope of the REST API v2 operation of the same name is used.
SCOPES = {
    "check_site_access_for_a_list_of_emails": ("read:user:confluence",),
    "convert_content_ids_to_content_types": ("read:content.metadata:confluence",),
    "create_a_space_role": ("write:configuration:confluence",),
    "create_blog_post": ("write:page:confluence",),
    "create_bulk_user_lookup_using_ids": ("read:user:confluence",),
    "create_content_property_for_attachment": ("read:attachment:confluence", "write:attachment:confluence"),
    "create_content_property_for_blog_post": ("read:page:confluence", "write:page:confluence"),
    "create_content_property_for_comment": ("read:comment:confluence", "write:comment:confluence"),
    "create_content_property_for_custom_content": ("read:custom-content:confluence", "write:custom-content:confluence"),
    "create_content_property_for_database": ("read:database:confluence", "write:database:confluence"),
    "create_content_property_for_folder": ("read:folder:confluence", "write:folder:confluence"),
    "create_content_property_for_page": ("read:page:confluence", "write:page:confluence"),
    "create_content_property_for_smart_link_in_the_content_tree": ("read:embed:confluence", "write:embed:confluence"),
    "create_content_property_for_whiteboard": ("read:whiteboard:confluence", "write:whiteboard:confluence"),
    "create_custom_content": ("write:custom-content:confluence",),
    "create_database": ("write:database:confluence",),
    "create_folder": ("write:folder:confluence",),
    "create_footer_comment": ("write:comment:confluence",),
    "create_inline_comment": ("write:comment:confluence",),
    "create_or_update_a_forge_app_property": ("write:app-data:confluence",),
    "create_page": ("write:page:confluence",),
    "create_smart_link_in_the_content_tree": ("write:embed:confluence",),
    "create_space": ("write:space:confluence",),
    "create_space_property_in_space": ("read:space:confluence", "write:space:confluence"),
    "create_whiteboard": ("write:whiteboard:confluence",),
    "delete_a_space_role": ("write:configuration:confluence",),
    "delete_attachment": ("delete:attachment:confluence",),
    "delete_blog_post": ("delete:page:confluence",),
    "delete_content_property_for_attachment_by_id": ("read:attachment:confluence", "write:attachment:confluence"),
    "delete_content_property_for_blogpost_by_id": ("read:page:confluence", "write:page:confluence"),
    "delete_content_property_for_comment_by_id": ("read:comment:confluence", "write:comment:confluence"),
    "delete_content_property_for_custom_content_by_id": ("read:custom-content:confluence", "write:custom-content:confluence"),
    "delete_content_property_for_database_by_id": ("read:database:confluence", "write:database:confluence"),
    "delete_content_property_for_folder_by_id": ("read:folder:confluence", "write:folder:confluence"),
    "delete_content_property_for_page_by_id": ("read:page:confluence", "write:page:confluence"),
    "delete_content_property_for_smart_link_in_the_content_tree_by_id": ("read:embed:confluence", "write:embed:confluence"),
    "delete_content_property_for_whiteboard_by_id": ("read:whiteboard:confluence", "write:whiteboard:confluence"),
    "delete_custom_content": ("delete:custom-content:confluence",),
    "delete_database": ("delete:database:confluence",),
    "delete_folder": ("delete:folder:confluence",),
    "delete_footer_comment": ("delete:comment:confluence",),
    "delete_inline_comment": ("delete:comment:confluence",),
    "delete_page": ("delete:page:confluence",),
    "delete_smart_link_in_the_content_tree": ("delete:embed:confluence",),
    "delete_space_default_classification_level": ("read:space:confluence", "write:space:confluence"),
    "delete_space_property_by_id": ("read:space:confluence", "write:space:confluence"),
    "delete_whiteboard": ("delete:whiteboard:confluence",),
    "deletes_a_forge_app_property": ("write:app-data:confluence",),
    "disable_admin_key": ("delete:admin-key:confluence",),
    "enable_admin_key": ("write:admin-key:confluence",),
    "get_a_forge_app_property_by_key": ("read:app-data:confluence",),
    "get_account_ids_of_likes_for_blog_post": ("read:page:confluence",),
    "get_account_ids_of_likes_for_footer_comment": ("read:comment:confluence",),
    "get_account_ids_of_likes_for_inline_comment": ("read:comment:confluence",),
    "get_account_ids_of_likes_for_page": ("read:page:confluence",),
    "get_admin_key": ("read:admin-key:confluence",),
    "get_all_ancestors_of_database": ("read:database:confluence",),
    "get_all_ancestors_of_folder": ("read:folder:confluence",),
    "get_all_ancestors_of_page": ("read:page:confluence",),
    "get_all_ancestors_of_smart_link_in_content_tree": ("read:embed:confluence",),
    "get_all_ancestors_of_whiteboard": ("read:whiteboard:confluence",),
    "get_attachment_by_id": ("read:attachment:confluence",),
    "get_attachment_comments": ("read:comment:confluence",),
    "get_attachment_versions": ("read:attachment:confluence",),
    "get_attachments": ("read:attachment:confluence",),
    "get_attachments_for_blog_post": ("read:attachment:confluence",),
    "get_attachments_for_custom_content": ("read:custom-content:confluence",),
    "get_attachments_for_label": ("read:attachment:confluence",),
    "get_attachments_for_page": ("read:attachment:confluence",),
    "get_available_space_permissions": ("read:space.permission:confluence",),
    "get_available_space_roles": ("read:space.permission:confluence",),
    "get_blog_post_by_id": ("read:page:confluence",),
    "get_blog_post_classification_level": ("read:page:confluence", "write:page:confluence"),
    "get_blog_post_versions": ("read:page:confluence",),
    "get_blog_posts": ("read:page:confluence",),
    "get_blog_posts_for_label": ("read:page:confluence",),
    "get_blog_posts_in_space": ("read:page:confluence",),
    "get_blogposts_for_label": ("read:page:confluence",),
    "get_child_custom_content": ("read:custom-content:confluence",),
    "get_children_footer_comments": ("read:comment:confluence",),
    "get_children_inline_comments": ("read:comment:confluence",),
    "get_content_properties_for_attachment": ("read:attachment:confluence",),
    "get_content_properties_for_blog_post": ("read:page:confluence",),
    "get_content_properties_for_comment": ("read:comment:confluence",),
    "get_content_properties_for_custom_content": ("read:custom-content:confluence",),
    "get_content_properties_for_database": ("read:database:confluence",),
    "get_content_properties_for_folder": ("read:folder:confluence",),
    "get_content_properties_for_page": ("read:page:confluence",),
    "get_content_properties_for_smart_link_in_the_content_tree": ("read:embed:confluence",),
    "get_content_properties_for_whiteboard": ("read:whiteboard:confluence",),
    "get_content_property_for_attachment_by_id": ("read:attachment:confluence",),
    "get_content_property_for_blog_post_by_id": ("read:page:confluence",),
    "get_content_property_for_comment_by_id": ("read:comment:confluence",),
    "get_content_property_for_custom_content_by_id": ("read:custom-content:confluence",),
    "get_content_property_for_database_by_id": ("read:database:confluence",),
    "get_content_property_for_folder_by_id": ("read:folder:confluence",),
    "get_content_property_for_page_by_id": ("read:page:confluence",),
    "get_content_property_for_smart_link_in_the_content_tree_by_id": ("read:embed:confluence",),
    "get_content_property_for_whiteboard_by_id": ("read:whiteboard:confluence",),
    "get_custom_content_by_id": ("read:custom-content:confluence",),
    "get_custom_content_by_type": ("read:custom-content:confluence",),
    "get_custom_content_by_type_in_blog_post": ("read:custom-content:confluence",),
    "get_custom_content_by_type_in_page": ("read:custom-content:confluence",),
    "get_custom_content_by_type_in_space": ("read:custom-content:confluence",),
    "get_custom_content_comments": ("read:comment:confluence",),
    "get_custom_content_versions": ("read:custom-content:confluence",),
    "get_data_policy_metadata_for_the_workspace": ("read:configuration:confluence",),
    "get_database_by_id": ("read:database:confluence",),
    "get_database_classification_level": ("read:database:confluence",),
    "get_descendants_of_a_database": ("read:database:confluence",),
    "get_descendants_of_a_smart_link": ("read:embed:confluence",),
    "get_descendants_of_a_whiteboard": ("read:whiteboard:confluence",),
    "get_descendants_of_folder": ("read:folder:confluence",),
    "get_descendants_of_page": ("read:page:confluence",),
    "get_direct_children_of_a_database": ("read:database:confluence",),
    "get_direct_children_of_a_folder": ("read:folder:confluence",),
    "get_direct_children_of_a_page": ("read:page:confluence",),
    "get_direct_children_of_a_smart_link": ("read:embed:confluence",),
    "get_direct_children_of_a_whiteboard": ("read:whiteboard:confluence",),
    "get_folder_by_id": ("read:folder:confluence",),
    "get_footer_comment_by_id": ("read:comment:confluence",),
    "get_footer_comment_versions": ("read:comment:confluence",),
    "get_footer_comments": ("read:comment:confluence",),
    "get_footer_comments_for_blog_post": ("read:comment:confluence",),
    "get_footer_comments_for_page": ("read:comment:confluence",),
    "get_forge_app_properties": ("read:app-data:confluence",),
    "get_inline_comment_by_id": ("read:comment:confluence",),
    "get_inline_comment_versions": ("read:comment:confluence",),
    "get_inline_comments": ("read:comment:confluence",),
    "get_inline_comments_for_blog_post": ("read:comment:confluence",),
    "get_inline_comments_for_page": ("read:comment:confluence",),
    "get_labels": ("read:label:confluence",),
    "get_labels_for_attachment": ("read:label:confluence",),
    "get_labels_for_custom_content": ("read:label:confluence",),
    "get_labels_for_page": ("read:label:confluence",),
    "get_labels_for_space": ("read:label:confluence",),
    "get_labels_for_space_content": ("read:label:confluence",),
    "get_like_count_for_blog_post": ("read:page:confluence",),
    "get_like_count_for_footer_comment": ("read:comment:confluence",),
    "get_like_count_for_inline_comment": ("read:comment:confluence",),
    "get_like_count_for_page": ("read:page:confluence",),
    "get_list_of_classification_levels": ("read:configuration:confluence",),
    "get_page_by_id": ("read:page:confluence",),
    "get_page_classification_level": ("read:page:confluence", "write:page:confluence"),
    "get_page_versions": ("read:page:confluence",),
    "get_pages": ("read:page:confluence",),
    "get_pages_for_label": ("read:page:confluence",),
    "get_pages_in_space": ("read:page:confluence",),
    "get_permitted_operations_for_a_database": ("read:database:confluence",),
    "get_permitted_operations_for_a_folder": ("read:folder:confluence",),
    "get_permitted_operations_for_a_smart_link_in_the_content_tree": ("read:embed:confluence",),
    "get_permitted_operations_for_a_whiteboard": ("read:whiteboard:confluence",),
    "get_permitted_operations_for_attachment": ("read:attachment:confluence",),
    "get_permitted_operations_for_blog_post": ("read:page:confluence",),
    "get_permitted_operations_for_custom_content": ("read:custom-content:confluence",),
    "get_permitted_operations_for_footer_comment": ("read:comment:confluence",),
    "get_permitted_operations_for_inline_comment": ("read:comment:confluence",),
    "get_permitted_operations_for_page": ("read:page:confluence",),
    "get_permitted_operations_for_space": ("read:space:confluence",),
    "get_smart_link_in_the_content_tree_by_id": ("read:embed:confluence",),
    "get_space_by_id": ("read:space:confluence",),
    "get_space_default_classification_level": ("read:space:confluence",),
    "get_space_permissions": ("read:space.permission:confluence",),
    "get_space_permissions_assignments": ("read:space.permission:confluence",),
    "get_space_properties_in_space": ("read:space:confluence",),
    "get_space_property_by_id": ("read:space:confluence",),
    "get_space_role_assignments": ("read:space.permission:confluence",),
    "get_space_role_by_id": ("read:space.permission:confluence",),
    "get_space_role_mode": ("read:space.permission:confluence",),
    "get_spaces": ("read:space:confluence",),
    "get_spaces_with_data_policies": ("read:space:confluence",),
    "get_task_by_id": ("read:task:confluence",),
    "get_tasks": ("read:task:confluence",),
    "get_version_details_for_attachment_version": ("read:attachment:confluence",),
    "get_version_details_for_blog_post_version": ("read:page:confluence",),
    "get_version_details_for_custom_content_version": ("read:custom-content:confluence",),
    "get_version_details_for_footer_comment_version": ("read:comment:confluence",),
    "get_version_details_for_inline_comment_version": ("read:comment:confluence",),
    "get_version_details_for_page_version": ("read:page:confluence",),
    "get_whiteboard_by_id": ("read:whiteboard:confluence",),
    "get_whiteboard_classification_level": ("read:whiteboard:confluence",),
    "invite_a_list_of_emails_to_the_site": ("write:configuration:confluence",),
    "redact_content_in_a_confluence_blog_post": ("write:page:confluence",),
    "redact_content_in_a_confluence_page": ("write:page:confluence",),
    "reset_blog_post_classification_level": ("write:page:confluence",),
    "reset_database_classification_level": ("write:database:confluence",),
    "reset_page_classification_level": ("write:page:confluence",),
    "reset_whiteboard_classification_level": ("write:whiteboard:confluence",),
    "set_space_role_assignments": ("write:space.permission:confluence",),
    "update_a_space_role": ("write:configuration:confluence",),
    "update_blog_post": ("write:page:confluence",),
    "update_blog_post_classification_level": ("write:page:confluence",),
    "update_content_property_for_attachment_by_id": ("read:attachment:confluence", "write:attachment:confluence"),
    "update_content_property_for_blog_post_by_id": ("read:page:confluence", "write:page:confluence"),
    "update_content_property_for_comment_by_id": ("read:comment:confluence", "write:comment:confluence"),
    "update_content_property_for_custom_content_by_id": ("read:custom-content:confluence", "write:custom-content:confluence"),
    "update_content_property_for_database_by_id": ("read:database:confluence", "write:database:confluence"),
    "update_content_property_for_folder_by_id": ("read:folder:confluence", "write:folder:confluence"),
    "update_content_property_for_page_by_id": ("read:page:confluence", "write:page:confluence"),
    "update_content_property_for_smart_link_in_the_content_tree_by_id": ("read:embed:confluence", "write:embed:confluence"),
    "update_content_property_for_whiteboard_by_id": ("read:whiteboard:confluence", "write:whiteboard:confluence"),
    "update_custom_content": ("write:custom-content:confluence",),
    "update_database_classification_level": ("write:database:confluence",),
    "update_footer_comment": ("write:comment:confluence",),
    "update_inline_comment": ("write:comment:confluence",),
    "update_page": ("write:page:confluence",),
    "update_page_classification_level": ("write:page:confluence",),
    "update_page_title": ("write:page:confluence",),
    "update_space_default_classification_level": ("read:space:confluence", "write:space:confluence"),
    "update_space_property_by_id": ("read:space:confluence", "write:space:confluence"),
    "update_task": ("write:task:confluence",),
    "update_whiteboard_classification_level": ("write:whiteboard:confluence",),
}

#: Operations whose write scope the classic scope ``write:confluence-props`` also covers.
PROPERTY_WRITE_TOOLS = (
    "create_content_property_for_attachment",
    "create_content_property_for_blog_post",
    "create_content_property_for_comment",
    "create_content_property_for_custom_content",
    "create_content_property_for_database",
    "create_content_property_for_folder",
    "create_content_property_for_page",
    "create_content_property_for_smart_link_in_the_content_tree",
    "create_content_property_for_whiteboard",
    "create_space_property_in_space",
    "delete_content_property_for_attachment_by_id",
    "delete_content_property_for_blogpost_by_id",
    "delete_content_property_for_comment_by_id",
    "delete_content_property_for_custom_content_by_id",
    "delete_content_property_for_database_by_id",
    "delete_content_property_for_folder_by_id",
    "delete_content_property_for_page_by_id",
    "delete_content_property_for_smart_link_in_the_content_tree_by_id",
    "delete_content_property_for_whiteboard_by_id",
    "delete_space_property_by_id",
    "update_content_property_for_attachment_by_id",
    "update_content_property_for_blog_post_by_id",
    "update_content_property_for_comment_by_id",
    "update_content_property_for_custom_content_by_id",
    "update_content_property_for_database_by_id",
    "update_content_property_for_folder_by_id",
    "update_content_property_for_page_by_id",
    "update_content_property_for_smart_link_in_the_content_tree_by_id",
    "update_content_property_for_whiteboard_by_id",
    "update_space_property_by_id",
)


# ======================================================================================================
# Who is acting, and what they may reach
# ======================================================================================================
#: Granular scopes a classic scope stands for.
_CONTENT_KINDS = ("page", "attachment", "comment", "custom-content", "whiteboard", "database", "folder", "embed")
CLASSIC_SCOPES: dict[str, tuple[str, ...]] = {
    "read:confluence-content.all": tuple(f"read:{kind}:confluence" for kind in _CONTENT_KINDS)
    + ("read:label:confluence", "read:task:confluence", "read:content.metadata:confluence", "read:hierarchical-content:confluence"),
    "read:confluence-content.summary": tuple(f"read:{kind}:confluence" for kind in _CONTENT_KINDS)
    + ("read:label:confluence", "read:task:confluence", "read:content.metadata:confluence", "read:hierarchical-content:confluence"),
    "read:confluence-space.summary": ("read:space:confluence", "read:space.permission:confluence", "read:space.setting:confluence"),
    "write:confluence-content": tuple(f"write:{kind}:confluence" for kind in _CONTENT_KINDS)
    + tuple(f"delete:{kind}:confluence" for kind in _CONTENT_KINDS)
    + ("write:task:confluence",),
    "write:confluence-space": ("write:space:confluence", "write:space.permission:confluence", "write:space.setting:confluence"),
    "read:confluence-user": ("read:user:confluence",),
    "manage:confluence-configuration": ("read:configuration:confluence", "write:configuration:confluence"),
}
ADMIN_SCOPES = ("admin:admin-key:confluence", "manage:confluence-configuration")

#: What the words in ``space_roles.permissions`` let somebody do in a space.
ROLE_WORDS = {
    "read": "read", "view": "read", "use": "use", "write": "update", "edit": "update", "update": "update", "publish": "update",
    "create": "create", "delete": "delete", "export": "export", "space.export": "export", "admin": "administer",
    "administer": "administer", "space.admin": "administer", "comment": "comment", "comment.delete": "delete_comment",
    "moderate": "delete_comment", "restrict_content": "restrict_content", "copy": "copy", "move": "move", "restore": "restore",
}
ALL_SPACE_OPS = ("use", "read", "create", "update", "delete", "export", "restrict_content", "copy", "move", "restore", "comment", "delete_comment", "administer")
#: ``space_permission_assignments.operation_target_type`` for each kind of content.
TARGET_OF = {
    "page": "pages", "blogpost": "blogs", "whiteboard": "whiteboards", "database": "databases", "custom-content": "custom_content",
    "attachment": "attachments", "footer-comment": "comments", "inline-comment": "comments", "folder": "folders", "embed": "embeds",
}
EVERYBODY_CLASSES = ("anonymous-users", "authenticated-users", "all-licensed-users")
ADMIN_ROLE_SUBJECTS = ("confluence-administrators", "site-admins")


class _Actor:
    """The acting user with everything the access rules need, read from the database once per call."""

    def __init__(self, tk, tool: str) -> None:
        self.tk = tk
        self.id = str(tk.principal_id())
        user = tk.db.one("SELECT * FROM confluence_users WHERE user_id = :u", {"u": self.id})
        if user is None:
            raise permission_denied("The acting user is not a user of this Confluence site.", user_id=self.id)
        if not user.get("active"):
            raise permission_denied(f"{user['display_name']} is deactivated and cannot use Confluence.", user_id=self.id)
        self.user = user
        tokens = tk.db.query("SELECT status, scope FROM oauth_access_tokens WHERE user_email = :e ORDER BY id", {"e": user["email"]})
        active = [token for token in tokens if token["status"] == "active"]
        if not active:
            states = sorted({str(token["status"]) for token in tokens})
            raise permission_denied(
                f"{user['display_name']} has no active API token" + (f" (the token is {' / '.join(states)})" if states else "") + ", so no API operation is available.",
                token_status=states or ["none"],
            )
        self.scopes: set[str] = {word for token in active for word in str(token["scope"] or "").split()}
        granted = set(self.scopes)
        for classic, covered in CLASSIC_SCOPES.items():
            if classic in self.scopes:
                granted.update(covered)
        if tool in PROPERTY_WRITE_TOOLS and "write:confluence-props" in self.scopes:
            granted.update(scope for scope in SCOPES.get(tool, ()) if scope.startswith("write:"))
        missing = [scope for scope in SCOPES.get(tool, ()) if scope not in granted]
        if missing:
            raise permission_denied(
                f"The API token of {user['display_name']} does not carry the scope {', '.join(missing)} that this operation needs.",
                required_scopes=list(SCOPES.get(tool, ())), missing_scopes=missing,
            )
        self.groups: set[str] = {str(row["group_id"]) for row in tk.db.query("SELECT group_id FROM confluence_group_members WHERE user_id = :u", {"u": self.id})}
        self.key_row = tk.db.one("SELECT * FROM admin_keys WHERE user_id = :u ORDER BY id DESC LIMIT 1", {"u": self.id})
        self.site_admin = bool(self.key_row) or any(scope in self.scopes for scope in ADMIN_SCOPES)
        expires = _parse_stored(self.key_row["expires_at"]) if self.key_row else None
        self.admin_key = bool(self.key_row and self.key_row.get("is_active") and expires and expires > tk.ctx.now())
        self._grants: dict[int, set[str]] | None = None
        self._typed: dict[int, set[tuple[str, str]]] = {}
        self._pages: dict[int, dict[str, Any]] | None = None
        self._blogs: dict[int, dict[str, Any]] | None = None
        self._restrictions: dict[tuple[int, str], bool] | None = None
        self._hidden: dict[int, bool] = {}
        self._wb_restrictions: dict[tuple[int, str], bool] | None = None
        self._cc: dict[int, bool] = {}
        self._space_rows: dict[int, dict[str, Any]] | None = None

    # ------------------------------------------------------------------ matching a grant to the user
    def matches(self, subject_type: Any, subject_id: Any, space_id: int | None = None) -> bool:
        kind = str(subject_type or "").lower().rstrip("s")
        subject = str(subject_id) if subject_id is not None else ""
        if kind in ("anonymou", "anonymous"):
            return True
        if kind == "user":
            return subject == self.id
        if kind == "group":
            return subject in self.groups
        if kind in ("access_clas", "access_class"):
            return subject in EVERYBODY_CLASSES or (subject == "all-product-admins" and self.site_admin)
        if kind == "role":
            if subject == "confluence-users":
                return True
            if subject in ADMIN_ROLE_SUBJECTS:
                return self.site_admin
            if subject == "space-admins":
                return space_id is not None and self.can(space_id, "administer")
        return False

    # ------------------------------------------------------------------ spaces
    def spaces(self) -> dict[int, dict[str, Any]]:
        if self._space_rows is None:
            self._space_rows = {int(row["space_id"]): row for row in self.tk.db.query("SELECT * FROM spaces")}
        return self._space_rows

    def grants(self) -> dict[int, set[str]]:
        """Space id -> the operations the user holds there (already closed over what each one requires)."""
        if self._grants is not None:
            return self._grants
        db = self.tk.db
        requires = {str(row["id"]): [str(item) for item in _j(row["required_permission_ids"], []) or []] for row in db.query("SELECT id, required_permission_ids FROM space_permission_catalog")}
        found: dict[int, set[str]] = {}
        typed: dict[int, set[tuple[str, str]]] = {}
        for row in db.query("SELECT space_id, subject_type, subject_id, operation FROM space_permissions"):
            if row["space_id"] is not None and self.matches(row["subject_type"], row["subject_id"]):
                found.setdefault(int(row["space_id"]), set()).add(str(row["operation"]).lower())
        for row in db.query("SELECT space_id, principal_type, principal_id, operation_key, operation_target_type FROM space_permission_assignments"):
            if str(row["space_id"] or "").isdigit() and self.matches(row["principal_type"], row["principal_id"]):
                typed.setdefault(int(row["space_id"]), set()).add((str(row["operation_key"]).lower(), str(row["operation_target_type"] or "").lower()))
        for row in db.query("SELECT a.space_id, a.subject_type, a.subject_id, r.permissions FROM space_role_assignments a JOIN space_roles r ON r.role_id = a.role_id"):
            if str(row["space_id"] or "").isdigit() and self.matches(row["subject_type"], row["subject_id"]):
                words = _j(row["permissions"], []) or []
                found.setdefault(int(row["space_id"]), set()).update(ROLE_WORDS[str(word)] for word in words if str(word) in ROLE_WORDS)
        for row in db.query("SELECT space_id FROM spaces WHERE created_by = :u", {"u": self.id}):
            found.setdefault(int(row["space_id"]), set()).add("administer")
        for space_id in set(found) | set(typed):
            ops = found.setdefault(space_id, set())
            if "administer" in ops:
                ops.update(ALL_SPACE_OPS)
            changed = True
            while changed:
                changed = False
                for op in list(ops):
                    for needed in requires.get(op, ()):
                        if needed not in ops:
                            ops.add(needed)
                            changed = True
            # Every grant in a space includes entering and reading it.
            ops.update(("use", "read"))
        self._grants, self._typed = found, typed
        return found

    def sees_space(self, space_id: Any) -> bool:
        if space_id is None:
            return False
        return self.admin_key or int(space_id) in self.grants()

    def visible_space_ids(self) -> list[int]:
        return sorted(self.spaces()) if self.admin_key else sorted(space_id for space_id in self.grants() if space_id in self.spaces())

    def can(self, space_id: Any, op: str, kind: str | None = None) -> bool:
        """Whether the user holds ``op`` in the space (for a kind of content, a grant on that kind also counts)."""
        if space_id is None:
            return False
        if self.admin_key:
            return True
        ops = self.grants().get(int(space_id), set())
        if op in ops:
            return True
        if op == "comment" and "create" in ops:
            return True
        if op == "delete_comment" and "delete" in ops:
            return True
        targets = {"content"} | ({TARGET_OF[kind]} if kind in TARGET_OF else set())
        base = {"comment": "create", "delete_comment": "delete"}.get(op, op)
        if kind in ("footer-comment", "inline-comment") or op in ("comment", "delete_comment"):
            targets = {"comments"}
        return any((base, target) in self._typed.get(int(space_id), set()) or ("administer", target) in self._typed.get(int(space_id), set()) for target in targets)

    def space_ops(self, space_id: Any) -> list[str]:
        if self.admin_key:
            return list(ALL_SPACE_OPS)
        return [op for op in ALL_SPACE_OPS if op in self.grants().get(int(space_id), set())]

    # ------------------------------------------------------------------ pages
    def pages(self) -> dict[int, dict[str, Any]]:
        if self._pages is None:
            rows = self.tk.db.query("SELECT content_id, space_id, parent_content_id, parent_type, status, created_by, owner_id FROM content_pages")
            self._pages = {int(row["content_id"]): row for row in rows}
        return self._pages

    def restrictions(self) -> dict[tuple[int, str], bool]:
        """(page id, operation) -> whether the user is among those the restriction names."""
        if self._restrictions is None:
            found: dict[tuple[int, str], bool] = {}
            pages = self.pages()
            for row in self.tk.db.query("SELECT content_id, operation, subject_type, subject_id FROM content_restrictions"):
                if row["content_id"] is None:
                    continue
                page_id = int(row["content_id"])
                key = (page_id, str(row["operation"]).lower())
                space_id = (pages.get(page_id) or {}).get("space_id")
                found[key] = found.get(key, False) or self.matches(row["subject_type"], row["subject_id"], space_id)
            self._restrictions = found
        return self._restrictions

    def mine(self, row: dict[str, Any]) -> bool:
        return any(row.get(column) == self.id for column in ("created_by", "owner_id", "author_id"))

    def page_blocked(self, page_id: int) -> bool:
        """A read restriction of the page or of one of its ancestor pages leaves the user out."""
        if page_id in self._hidden:
            return self._hidden[page_id]
        pages, restrictions = self.pages(), self.restrictions()
        chain: list[int] = []
        current: int | None = page_id
        blocked = False
        while current is not None and current in pages and current not in chain:
            if current in self._hidden:
                blocked = self._hidden[current]
                break
            chain.append(current)
            row = pages[current]
            if restrictions.get((current, "read")) is False and not self.mine(row):
                blocked = True
                break
            # Restrictions are inherited from pages; a page under a folder or another tree record stops the walk.
            parent = row.get("parent_content_id") if str(row.get("parent_type") or "page").lower() == "page" else None
            current = int(parent) if parent is not None else None
        for item in chain:
            self._hidden[item] = blocked
        return blocked

    def page_ok(self, page_id: Any) -> bool:
        """The page exists, is not purged, and the user may see it."""
        if page_id is None:
            return False
        row = self.pages().get(int(page_id))
        if row is None or row["status"] == "deleted":
            return False
        if self.admin_key:
            return True
        if not self.sees_space(row["space_id"]):
            return False
        if row["status"] == "draft" and not self.mine(row):
            return False
        return not self.page_blocked(int(page_id))

    def page_allows(self, page_id: Any, op: str) -> bool:
        """No restriction of the page keeps the user from ``op`` (update, delete, comment, ...)."""
        if self.admin_key:
            return True
        row = self.pages().get(int(page_id)) or {}
        return self.restrictions().get((int(page_id), op)) is not False or self.mine(row)

    # ------------------------------------------------------------------ blog posts
    def blogs(self) -> dict[int, dict[str, Any]]:
        if self._blogs is None:
            rows = self.tk.db.query('SELECT blog_id, space_id, status, author_id, created_by, "private" FROM content_blogposts')
            self._blogs = {int(row["blog_id"]): row for row in rows}
        return self._blogs

    def blog_ok(self, blog_id: Any) -> bool:
        if blog_id is None:
            return False
        row = self.blogs().get(int(blog_id))
        if row is None or row["status"] == "deleted":
            return False
        if self.admin_key:
            return True
        if not self.sees_space(row["space_id"]):
            return False
        if (row["status"] == "draft" or row.get("private")) and not self.mine(row):
            return False
        return True

    # ------------------------------------------------------------------ whiteboards
    def whiteboard_restrictions(self) -> dict[tuple[int, str], bool]:
        if self._wb_restrictions is None:
            found: dict[tuple[int, str], bool] = {}
            for row in self.tk.db.query("SELECT whiteboard_id, operation, subject_type, subject_id FROM whiteboard_restrictions"):
                key = (int(row["whiteboard_id"]), str(row["operation"]).lower())
                found[key] = found.get(key, False) or self.matches(row["subject_type"], row["subject_id"])
            self._wb_restrictions = found
        return self._wb_restrictions

    def whiteboard_allows(self, row: dict[str, Any], op: str) -> bool:
        if self.admin_key:
            return True
        word = {"read": "view", "update": "edit", "delete": "delete"}.get(op, op)
        return self.whiteboard_restrictions().get((int(row["whiteboard_id"]), word)) is not False or self.mine(row)

    # ------------------------------------------------------------------ custom content
    def custom_ok(self, row: dict[str, Any] | None) -> bool:
        if row is None or row["status"] == "deleted":
            return False
        key = int(row["custom_content_id"])
        if key not in self._cc:
            if self.admin_key:
                ok = True
            elif not self.sees_space(row["space_id"]) or (row["status"] == "draft" and not self.mine(row)):
                ok = False
            elif row.get("page_id") is not None:
                ok = self.page_ok(row["page_id"])
            elif row.get("blog_post_id") is not None:
                ok = self.blog_ok(row["blog_post_id"])
            else:
                ok = True
            self._cc[key] = ok
        return self._cc[key]


def _me(tk, tool: str) -> _Actor:
    return _Actor(tk, tool)


def _site_admin(me: _Actor, what: str) -> None:
    if not me.site_admin:
        raise permission_denied(f"Only an organization or site admin may {what}.", user_id=me.id)


def _space(me: _Actor, space_id: Any, field: str = "id", *, need: str | None = None, what: str | None = None) -> dict[str, Any]:
    """A space the user can see (``NOT_FOUND`` otherwise) and, with ``need``, may use for that operation."""
    number = _int(space_id, field)
    row = me.spaces().get(number)
    if row is None or not me.sees_space(number):
        raise not_found("Space", str(space_id))
    if need and not me.can(number, need):
        raise permission_denied(
            f"You do not have the '{need}' permission in space {row['space_key']} ({row['name']}), which is needed to {what or need}.",
            space_id=str(number), required_permission=need, your_permissions=me.space_ops(number),
        )
    return row


# ======================================================================================================
# The kinds of content and what they have in common
# ======================================================================================================
#: table, key, and the columns that play the usual parts. ``api`` is the path segment of REST API v2.
KINDS: dict[str, dict[str, Any]] = {
    "page": {"table": "content_pages", "pk": "content_id", "label": "Page", "api": "pages", "author": "created_by", "owner": "owner_id",
             "version": "current_version", "versions": ("page_versions", "content_id", "edited_by", "edited_at"), "parent": ("parent_content_id", "parent_type"),
             "scope": "page", "prop_type": "page", "trash_from": ("current", "archived", "historical")},
    "blogpost": {"table": "content_blogposts", "pk": "blog_id", "label": "Blog post", "api": "blogposts", "author": "author_id", "owner": None,
                 "version": "current_version", "versions": ("blogpost_versions", "blog_id", "edited_by", "edited_at"), "parent": None,
                 "scope": "page", "prop_type": "blogpost", "trash_from": ("current", "archived", "historical")},
    "whiteboard": {"table": "whiteboards", "pk": "whiteboard_id", "label": "Whiteboard", "api": "whiteboards", "author": "author_id", "owner": "owner_id",
                   "version": "current_version", "versions": ("whiteboard_versions", "whiteboard_id", "author_id", "created_at"), "parent": ("parent_id", "parent_type"),
                   "scope": "whiteboard", "prop_type": "whiteboard", "trash_from": ("current",)},
    "database": {"table": "databases", "pk": "id", "label": "Database", "api": "databases", "author": "author_id", "owner": "owner_id",
                 "version": "version_number", "versions": None, "parent": ("parent_id", "parent_type"), "scope": "database", "prop_type": "database", "trash_from": ("current",)},
    "folder": {"table": "folders", "pk": "folder_id", "label": "Folder", "api": "folders", "author": "author_id", "owner": "owner_id",
               "version": "version_number", "versions": None, "parent": ("parent_id", "parent_type"), "scope": "folder", "prop_type": "folder", "trash_from": ("current",)},
    "embed": {"table": "smart_links", "pk": "content_id", "label": "Smart Link", "api": "embeds", "author": "author_id", "owner": "owner_id",
              "version": "version_number", "versions": None, "parent": ("parent_content_id", "parent_type"), "scope": "embed", "prop_type": "embed", "trash_from": ("current",)},
    "custom-content": {"table": "custom_content", "pk": "custom_content_id", "label": "Custom content", "api": "custom-content", "author": "author_id", "owner": None,
                       "version": "current_version", "versions": ("custom_content_versions", "custom_content_id", "author_id", "created_at"), "parent": None,
                       "scope": "custom-content", "prop_type": "custom-content", "trash_from": ("current", "archived")},
    "attachment": {"table": "attachments", "pk": "attachment_id", "label": "Attachment", "api": "attachments", "author": "created_by", "owner": None,
                   "version": "current_version", "versions": ("attachment_versions", "attachment_id", "uploaded_by", "uploaded_at"), "parent": None,
                   "scope": "attachment", "prop_type": "attachment", "trash_from": ("current",)},
    "footer-comment": {"table": "footer_comments", "pk": "comment_id", "label": "Footer comment", "api": "footer-comments", "author": "created_by", "owner": None,
                       "version": "current_version", "versions": ("footer_comment_versions", "comment_id", "author_id", "created_at"), "parent": None,
                       "scope": "comment", "prop_type": "comment", "trash_from": ()},
    "inline-comment": {"table": "inline_comments", "pk": "comment_id", "label": "Inline comment", "api": "inline-comments", "author": "created_by", "owner": None,
                       "version": "current_version", "versions": ("inline_comment_versions", "comment_id", "author_id", "created_at"), "parent": None,
                       "scope": "comment", "prop_type": "comment", "trash_from": ()},
}
#: The five kinds that form the content tree, and what the stored ``parent_type`` words mean.
TREE_KINDS = ("page", "whiteboard", "database", "folder", "embed")
PARENT_WORD = {"page": "page", "whiteboard": "whiteboard", "database": "database", "folder": "folder", "embed": "embed", "smart_link": "embed", "smart-link": "embed"}


def _get(tk, kind: str, key: Any) -> dict[str, Any] | None:
    spec = KINDS[kind]
    return tk.db.one(f'SELECT * FROM "{spec["table"]}" WHERE "{spec["pk"]}" = :k', {"k": key})


def _gone(kind: str, row: dict[str, Any]) -> bool:
    """Permanently deleted: the record is kept, but no tool opens it."""
    return row.get("status") == "deleted" or (kind in ("footer-comment", "inline-comment") and row.get("deleted_at") is not None and row.get("status") not in ("trashed",))


def _container(tk, kind: str, row: dict[str, Any]) -> tuple[str, int] | None:
    """What a comment, attachment or custom content hangs on: ``(kind, id)``."""
    if kind == "attachment":
        pairs = (("page", "page_id"), ("blogpost", "blog_id"), ("custom-content", "custom_content_id"))
    elif kind == "footer-comment":
        pairs = (("page", "page_id"), ("blogpost", "blog_post_id"), ("attachment", "attachment_id"), ("custom-content", "custom_content_id"))
    elif kind == "inline-comment":
        pairs = (("page", "page_id"), ("blogpost", "blog_post_id"))
    elif kind == "custom-content":
        pairs = (("page", "page_id"), ("blogpost", "blog_post_id"))
    else:
        return None
    for name, column in pairs:
        if row.get(column) is not None:
            return name, int(row[column])
    return None


def _space_id(me: _Actor, kind: str, row: dict[str, Any], depth: int = 0) -> int | None:
    """The space a record belongs to (through its container for comments and attachments)."""
    if row.get("space_id") is not None and kind not in ("attachment", "footer-comment", "inline-comment"):
        return int(row["space_id"])
    holder = _container(me.tk, kind, row)
    if holder is None or depth > 4:
        return None
    if holder[0] == "page":
        found = me.pages().get(holder[1])
        return int(found["space_id"]) if found and found["space_id"] is not None else None
    if holder[0] == "blogpost":
        found = me.blogs().get(holder[1])
        return int(found["space_id"]) if found and found["space_id"] is not None else None
    parent = _get(me.tk, holder[0], holder[1])
    return _space_id(me, holder[0], parent, depth + 1) if parent else None


def _sees(me: _Actor, kind: str, row: dict[str, Any] | None, depth: int = 0) -> bool:
    """Whether the record exists for the acting user (permanently deleted records exist for nobody)."""
    if row is None or _gone(kind, row):
        return False
    if kind == "page":
        return me.page_ok(row["content_id"])
    if kind == "blogpost":
        return me.blog_ok(row["blog_id"])
    if kind == "custom-content":
        return me.custom_ok(row)
    if me.admin_key:
        if kind in ("attachment", "footer-comment", "inline-comment"):
            holder = _container(me.tk, kind, row)
            parent = _get(me.tk, holder[0], holder[1]) if holder else None
            return parent is not None and not _gone(holder[0], parent)
        return True
    if kind in ("attachment", "footer-comment", "inline-comment"):
        holder = _container(me.tk, kind, row)
        if holder is None or depth > 4:
            return False
        if holder[0] == "page":
            ok = me.page_ok(holder[1])
        elif holder[0] == "blogpost":
            ok = me.blog_ok(holder[1])
        else:
            ok = _sees(me, holder[0], _get(me.tk, holder[0], holder[1]), depth + 1)
        if not ok:
            return False
        return not (row.get("status") == "draft" and not me.mine(row))
    if not me.sees_space(row.get("space_id")):
        return False
    if row.get("status") == "draft" and not me.mine(row):
        return False
    if kind == "whiteboard":
        if row.get("is_private") and not me.mine(row):
            return False
        return me.whiteboard_allows(row, "read")
    return True


def _allowed(me: _Actor, kind: str, row: dict[str, Any], op: str) -> bool:
    """Whether the user may ``op`` (update, delete, comment, administer) this visible record."""
    if me.admin_key:
        return True
    space_id = _space_id(me, kind, row)
    if kind in ("footer-comment", "inline-comment"):
        if op == "update":
            return me.mine(row) and me.can(space_id, "comment", kind) or me.can(space_id, "administer")
        if op == "delete":
            return (me.mine(row) and me.can(space_id, "comment", kind)) or me.can(space_id, "delete_comment", kind)
    if not me.can(space_id, op, kind):
        return False
    if kind == "page":
        return me.page_allows(row["content_id"], op)
    if kind == "whiteboard":
        return me.whiteboard_allows(row, op)
    if kind in ("attachment", "custom-content"):
        holder = _container(me.tk, kind, row)
        if holder and holder[0] == "page" and op in ("update", "delete"):
            return me.page_allows(holder[1], op)
    return True


def _open(me: _Actor, kind: str, key: Any, field: str = "id", *, need: str | None = None, what: str | None = None, write: bool = False) -> dict[str, Any]:
    """The record, if the user can see it; with ``need`` also checked for that operation.

    ``write`` refuses records that are read-only because of their state (in the trash, archived).
    """
    spec = KINDS[kind]
    number = _int(key, field, prefix="att" if kind == "attachment" else "")
    row = _get(me.tk, kind, number)
    if not _sees(me, kind, row):
        raise not_found(spec["label"], str(key))
    assert row is not None
    if need and not _allowed(me, kind, row, need):
        raise permission_denied(
            f"You are not allowed to {what or need} {spec['label'].lower()} {number}: it needs the '{need}' permission in its space, and no restriction on the content may leave you out.",
            required_permission=need, id=str(number),
        )
    if write:
        _writable(kind, row)
    return row


def _writable(kind: str, row: dict[str, Any]) -> None:
    status = row.get("status")
    if status in ("trashed", "archived", "historical"):
        label = KINDS[kind]["label"]
        hint = "it is in the trash" if status == "trashed" else f"it is {status} and read-only"
        raise invalid_transition(f"{label} {row[KINDS[kind]['pk']]} cannot be changed: {hint}.", status=status)


# ------------------------------------------------------------------------------------------ versions
def _version_rows(tk, kind: str, row: dict[str, Any]) -> list[dict[str, Any]]:
    """Every stored version of a record, oldest first, in one shape."""
    spec = KINDS[kind]
    key = row[spec["pk"]]
    if spec["versions"] is None:
        # Databases, folders and Smart Links keep only their current version, on the record itself.
        return [{
            "number": row.get("version_number") or 1,
            "authorId": row.get("version_author_id") or row.get(spec["author"]),
            "createdAt": row.get("version_created_at") or row.get("updated_at") or row.get("created_at"),
            "message": row.get("version_message"), "minorEdit": False, "contentTypeModified": None, "collaborators": None, "raw": {},
        }]
    table, fk, author, created = spec["versions"]
    found = []
    for item in tk.db.query(f'SELECT * FROM "{table}" WHERE "{fk}" = :k ORDER BY version_number', {"k": key}):
        found.append({
            "number": item["version_number"], "authorId": item.get(author), "createdAt": item.get(created), "message": item.get("message"),
            "minorEdit": bool(item["minor_edit"]) if item.get("minor_edit") is not None else None,
            "contentTypeModified": bool(item["content_type_modified"]) if item.get("content_type_modified") is not None else None,
            "collaborators": _j(item.get("collaborators")) if "collaborators" in item else None, "raw": item,
        })
    return found


def _version_obj(version: dict[str, Any] | None, number: Any = None) -> dict[str, Any]:
    if version is None:
        return {"number": number, "message": None, "minorEdit": None, "authorId": None, "createdAt": None}
    return {"number": version["number"], "message": version["message"], "minorEdit": version["minorEdit"], "authorId": version["authorId"], "createdAt": _ts(version["createdAt"])}


def _current_version(tk, kind: str, row: dict[str, Any], number: Any = None) -> dict[str, Any]:
    wanted = number if number is not None else row.get(KINDS[kind]["version"])
    for version in _version_rows(tk, kind, row):
        if version["number"] == wanted:
            return _version_obj(version)
    return _version_obj(None, wanted)


def _pick_version(tk, kind: str, row: dict[str, Any], number: Any, field: str = "version") -> dict[str, Any]:
    """A stored version by number (``NOT_FOUND`` when the record has no such version)."""
    for version in _version_rows(tk, kind, row):
        if version["number"] == int(number):
            return version
    raise not_found(f"Version {number} of {KINDS[kind]['label'].lower()}", str(row[KINDS[kind]["pk"]]), field=field)


def _add_version(tk, kind: str, key: Any, number: int, author: str, message: Any, minor: Any, extra: dict[str, Any] | None = None) -> None:
    table, fk, author_column, created_column = KINDS[kind]["versions"]
    values = {fk: key, "version_number": number, author_column: author, created_column: _now(tk), "message": message, "minor_edit": 1 if minor else 0}
    info = tk.table(table)
    if info.has("content_type_modified"):
        values["content_type_modified"] = 0
    if info.has("collaborators"):
        values["collaborators"] = _dump([author])
    values.update(extra or {})
    tk.db.insert(table, values)


# ------------------------------------------------------------------------------------------ bodies
def _bodies(tk, kind: str, row: dict[str, Any], number: Any = None) -> dict[str, str]:
    """The stored body of one version: representation -> text."""
    spec = KINDS[kind]
    key = row[spec["pk"]]
    version = number if number is not None else row.get(spec["version"])
    found: dict[str, str] = {}
    if kind == "page":
        for item in tk.db.query("SELECT representation, body_content FROM page_bodies WHERE content_id = :k AND version_number = :v", {"k": key, "v": version}):
            found[str(item["representation"])] = item["body_content"]
    elif kind in ("custom-content", "attachment"):
        table = "custom_content_bodies" if kind == "custom-content" else "attachment_bodies"
        for item in tk.db.query(f'SELECT representation, body_content FROM "{table}" WHERE "{spec["pk"]}" = :k AND version_number = :v', {"k": key, "v": version}):
            found[str(item["representation"])] = item["body_content"]
    elif kind == "database":
        if row.get("body_content") is not None:
            found[str(row.get("body_format") or "storage")] = row["body_content"]
    else:
        if kind == "blogpost":
            item = tk.db.one("SELECT body_storage, body_atlas_doc_format, body_view FROM blogpost_bodies WHERE blog_id = :k AND version_number = :v", {"k": key, "v": version})
        elif kind in ("footer-comment", "inline-comment"):
            table = KINDS[kind]["versions"][0]
            item = tk.db.one(f'SELECT body_storage, body_atlas_doc_format, body_view FROM "{table}" WHERE comment_id = :k AND version_number = :v', {"k": key, "v": version})
        else:
            item = None
        for name, column in (("storage", "body_storage"), ("atlas_doc_format", "body_atlas_doc_format"), ("view", "body_view")):
            if item and item.get(column) is not None:
                value = item[column]
                found[name] = value if isinstance(value, str) else _dump(value)
    return found


def _body_out(target: dict[str, Any], stored: dict[str, str], wanted: Any) -> None:
    """Put ``body`` into a result: the stored text of the requested format, never a conversion."""
    if wanted is None:
        target["body"] = {}
        return
    name = str(wanted)
    if name == "raw" and stored:
        first = "storage" if "storage" in stored else sorted(stored)[0]
        target["body"] = {"raw": {"representation": "raw", "value": stored[first]}}
        return
    if name in stored:
        target["body"] = {name: {"representation": name, "value": stored[name]}}
        return
    target["body"] = {}
    held = ", ".join(sorted(stored)) or "none"
    target["bodyNote"] = f"No '{name}' body is stored for this version (stored formats: {held}). This environment returns stored bodies only and converts nothing."


def _body_in(body: Any, field: str = "body", *, allowed: tuple[str, ...] = ("storage", "atlas_doc_format"), required: bool = True) -> tuple[str, str] | None:
    """``{"representation", "value"}`` (or the nested ``{"storage": {...}}`` form) as (representation, text)."""
    if body is None:
        if required:
            raise validation_error(f"{field} is required: an object with 'representation' and 'value'.", field=field)
        return None
    if isinstance(body, dict) and "value" not in body and len(body) == 1 and isinstance(next(iter(body.values())), dict):
        name, inner = next(iter(body.items()))
        body = {"representation": inner.get("representation") or name, "value": inner.get("value")}
    if not isinstance(body, dict) or not isinstance(body.get("value"), str):
        raise validation_error(f"{field} must be an object with 'representation' and a text 'value'.", field=field)
    name = str(body.get("representation") or "storage")
    if name == "wiki":
        raise validation_error(f"{field}.representation 'wiki' would have to be converted to storage format, which this environment does not do. Send 'storage' or 'atlas_doc_format'.", field=f"{field}.representation")
    if name == "raw":
        name = "storage"
    if name not in allowed:
        raise validation_error(f"{field}.representation must be one of: {', '.join(allowed)}.", field=f"{field}.representation", value=name)
    if name == "atlas_doc_format":
        try:
            parsed = json.loads(body["value"])
        except ValueError:
            parsed = None
        if not isinstance(parsed, dict):
            raise validation_error(f"{field}.value must be an Atlassian Document Format document written as JSON text.", field=f"{field}.value")
    return name, body["value"]


def _store_body(tk, kind: str, key: Any, number: int, body: tuple[str, str]) -> dict[str, Any]:
    """Write the body of a new version where its kind keeps bodies. Returns extra columns for the version row."""
    name, value = body
    if kind == "page":
        tk.db.insert("page_bodies", {"content_id": key, "version_number": number, "representation": name, "body_content": value})
    elif kind == "custom-content":
        tk.db.insert("custom_content_bodies", {"custom_content_id": key, "version_number": number, "representation": name, "body_content": value})
    elif kind == "blogpost":
        tk.db.insert("blogpost_bodies", {"blog_id": key, "version_number": number, "representation": name, "body_storage": value if name == "storage" else None,
                                         "body_atlas_doc_format": value if name == "atlas_doc_format" else None, "body_view": None})
    else:
        return {"body_storage": value if name == "storage" else None, "body_atlas_doc_format": value if name == "atlas_doc_format" else None, "body_view": None}
    return {}


def _carry_body(tk, kind: str, row: dict[str, Any], number: int) -> dict[str, Any]:
    """A new version without a new body keeps the body of the version before it."""
    stored = _bodies(tk, kind, row)
    extra: dict[str, Any] = {}
    for name, value in stored.items():
        extra.update(_store_body(tk, kind, row[KINDS[kind]["pk"]], number, (name, value)) if kind in ("page", "custom-content") else {})
    if kind == "blogpost" and stored:
        tk.db.insert("blogpost_bodies", {"blog_id": row["blog_id"], "version_number": number, "representation": "storage" if "storage" in stored else sorted(stored)[0],
                                         "body_storage": stored.get("storage"), "body_atlas_doc_format": stored.get("atlas_doc_format"), "body_view": stored.get("view")})
    return extra


def _slug(title: Any) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "+", str(title or "")).strip("+")


# ======================================================================================================
# Spaces
# ======================================================================================================
def _space_out(row: dict[str, Any], description_format: Any = None) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": _sid(row["space_id"]), "key": row["space_key"], "name": row["name"], "type": row["type"], "status": row["status"],
        "authorId": row["created_by"], "createdAt": _ts(row["created_at"]), "homepageId": _sid(row["homepage_content_id"]),
        "currentActiveAlias": row["current_active_alias"],
        "description": {"plain": {"representation": "plain", "value": row["description"]}} if row["description"] is not None else None,
        "icon": None,
        "_links": {"webui": f"/spaces/{row['space_key']}"},
    }
    if description_format in ("view", "storage") and row["description"] is not None:
        out["descriptionNote"] = f"The description is stored as plain text only; no '{description_format}' rendering is made."
    return out


def _label_out(row: dict[str, Any]) -> dict[str, Any]:
    return {"id": _sid(row["label_id"]), "name": row["name"], "prefix": row["prefix"]}


def _inline(items: list[Any]) -> dict[str, Any]:
    """A collection embedded in a single record (the include-* options)."""
    return {"results": items[:50], "meta": {"hasMore": len(items) > 50, "total": len(items)}}


def _principal_out(subject_type: Any, subject_id: Any) -> dict[str, Any]:
    return {"type": str(subject_type or "").lower().rstrip("s") if str(subject_type or "").lower() not in ("anonymous", "access_class") else str(subject_type).lower(), "id": subject_id}


def _space_permission_rows(tk, space_id: int) -> list[dict[str, Any]]:
    rows = tk.db.query("SELECT * FROM space_permissions WHERE space_id = :s ORDER BY permission_id", {"s": space_id})
    return [{"id": _sid(row["permission_id"]), "principal": _principal_out(row["subject_type"], row["subject_id"]),
             "operation": {"key": str(row["operation"]).lower(), "targetType": "space"}} for row in rows]


def _role_principal_type(subject_type: Any) -> str:
    return {"user": "USER", "group": "GROUP", "access_clas": "ACCESS_CLASS", "access_class": "ACCESS_CLASS"}.get(str(subject_type or "").lower().rstrip("s"), str(subject_type or "").upper())


def _role_assignment_out(row: dict[str, Any]) -> dict[str, Any]:
    return {"principal": {"principalType": _role_principal_type(row["subject_type"]), "principalId": row["subject_id"]}, "roleId": _sid(row["role_id"])}


def _space_labels(tk, space_id: int) -> list[dict[str, Any]]:
    return tk.db.query("SELECT l.* FROM space_labels s JOIN labels l ON l.label_id = s.label_id WHERE s.space_id = :s ORDER BY l.label_id", {"s": space_id})


def _space_property_out(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["property_id"], "key": row["key"], "value": _j(row["value"]), "createdAt": _ts(row["created_at"]), "createdBy": row["created_by"],
        "version": {"createdAt": _ts(row["version_created_at"]), "createdBy": row["version_created_by"], "message": row["version_message"], "number": row["version_number"]},
    }


def get_spaces(tk, **kw):
    """GET /spaces - the spaces the acting user can see."""
    me = _me(tk, "get_spaces")
    rows = [me.spaces()[space_id] for space_id in me.visible_space_ids()]
    if kw.get("ids"):
        wanted = {_int(item, "ids") for item in kw["ids"]}
        rows = [row for row in rows if int(row["space_id"]) in wanted]
    if kw.get("keys"):
        keys = {str(item).upper() for item in kw["keys"]}
        rows = [row for row in rows if str(row["space_key"]).upper() in keys]
    if kw.get("type"):
        rows = [row for row in rows if row["type"] == kw["type"]]
    if kw.get("status"):
        rows = [row for row in rows if row["status"] == kw["status"]]
    if kw.get("labels"):
        names = {str(item).lower() for item in kw["labels"]}
        rows = [row for row in rows if any(str(label["name"]).lower() in names for label in _space_labels(tk, int(row["space_id"])))]
    for name, keep in (("favorited_by", True), ("not_favorited_by", False)):
        if kw.get(name):
            if tk.db.one("SELECT 1 AS x FROM confluence_users WHERE user_id = :u", {"u": kw[name]}) is None:
                raise not_found("User", kw[name], field=name)
            favorites = {int(item["space_id"]) for item in tk.db.query("SELECT space_id FROM favorites WHERE subject_type = 'space' AND user_id = :u AND space_id IS NOT NULL", {"u": kw[name]})}
            rows = [row for row in rows if (int(row["space_id"]) in favorites) == keep]
    rows = _sorted(rows, kw.get("sort"), {"id": "space_id", "key": "space_key", "name": "name"}, "id")
    return _paged("get_spaces", kw, rows, "/spaces", render=lambda row: _space_out(row, kw.get("description_format")))


def get_space_by_id(tk, id, **kw):
    """GET /spaces/{id}."""
    me = _me(tk, "get_space_by_id")
    row = _space(me, id)
    space_id = int(row["space_id"])
    out = _space_out(row, kw.get("description_format"))
    if kw.get("include_labels"):
        out["labels"] = _inline([_label_out(label) for label in _space_labels(tk, space_id)])
    if kw.get("include_properties"):
        out["properties"] = _inline([_space_property_out(item) for item in tk.db.query("SELECT * FROM space_properties WHERE space_id = :s ORDER BY key, property_id", {"s": space_id})])
    if kw.get("include_operations"):
        out["operations"] = _inline(_space_operations(me, row))
    if kw.get("include_permissions"):
        out["permissions"] = _inline(_space_permission_rows(tk, space_id))
    if kw.get("include_role_assignments"):
        out["roleAssignments"] = _inline([_role_assignment_out(item) for item in tk.db.query("SELECT * FROM space_role_assignments WHERE space_id = :s ORDER BY assignment_id", {"s": str(space_id)})])
    out["_links"]["base"] = BASE
    return out


def _generated_key(tk, name: str) -> str:
    words = re.findall(r"[A-Za-z0-9]+", name)
    key = "".join(word[0] for word in words).upper() if len(words) > 1 else "".join(words).upper()[:10]
    key = key or "SPACE"
    candidate, number = key, 1
    while tk.db.one("SELECT 1 AS x FROM spaces WHERE UPPER(space_key) = :k", {"k": candidate}):
        number += 1
        candidate = f"{key}{number}"
    return candidate


def _role_principal(tk, item: Any, field: str) -> tuple[str, str]:
    """A principal of a role assignment as (stored subject type, id); the principal must exist."""
    if not isinstance(item, dict):
        raise validation_error(f"{field} must be an object with principalType and principalId.", field=field)
    kind = str(item.get("principalType") or "").upper()
    ident = str(item.get("principalId") or "").strip()
    if kind not in ("USER", "GROUP", "ACCESS_CLASS") or not ident:
        raise validation_error(f"{field}.principalType must be USER, GROUP or ACCESS_CLASS and principalId must be given.", field=field)
    if kind == "USER" and tk.db.one("SELECT 1 AS x FROM confluence_users WHERE user_id = :u", {"u": ident}) is None:
        raise not_found("User", ident, field=field)
    if kind == "GROUP" and tk.db.one("SELECT 1 AS x FROM confluence_groups WHERE group_id = :g", {"g": ident}) is None:
        raise not_found("Group", ident, field=field)
    if kind == "ACCESS_CLASS" and ident not in (*EVERYBODY_CLASSES, "all-product-admins"):
        raise validation_error(f"{field}.principalId must be one of: anonymous-users, authenticated-users, all-licensed-users, all-product-admins.", field=field, value=ident)
    return {"USER": "users", "GROUP": "groups", "ACCESS_CLASS": "access_class"}[kind], ident


def _role(tk, role_id: Any, field: str = "roleId") -> dict[str, Any]:
    number = _int(role_id, field)
    row = tk.db.one("SELECT * FROM space_roles WHERE role_id = :r", {"r": number})
    if row is None:
        raise not_found("Space role", str(role_id), field=field)
    return row


def create_space(tk, name, **kw):
    """POST /spaces. The creator administers the new space; no home page is made (no space of the data has one)."""
    me = _me(tk, "create_space")
    name = _text(name, "name", limit=256)
    key = kw.get("key")
    if key is not None:
        key = _text(key, "key", limit=128).upper()
        if tk.db.one("SELECT 1 AS x FROM spaces WHERE UPPER(space_key) = :k", {"k": key}):
            raise conflict(f"A space with the key {key} already exists.", field="key", value=key)
    else:
        key = _generated_key(tk, name)
    alias = kw.get("alias")
    if alias is not None:
        alias = _text(alias, "alias", limit=255).lower()
        if tk.db.one("SELECT 1 AS x FROM spaces WHERE LOWER(alias) = :a OR LOWER(current_active_alias) = :a", {"a": alias}):
            raise conflict(f"The alias {alias} is already used by another space.", field="alias", value=alias)
    if kw.get("templateKey") is not None:
        raise not_found("Space template", kw["templateKey"], field="templateKey", hint="This site has no space templates; leave templateKey out.")
    private = bool(kw.get("createPrivateSpace"))
    assignments = kw.get("roleAssignments") or []
    copy_from = kw.get("copySpaceAccessConfiguration")
    if private and (assignments or copy_from is not None):
        raise validation_error("createPrivateSpace cannot be combined with roleAssignments or copySpaceAccessConfiguration: a private space is for its creator only.", field="createPrivateSpace")
    description = kw.get("description")
    text = None
    if description is not None:
        if not isinstance(description, dict) or not isinstance(description.get("value"), str):
            raise validation_error("description must be an object with a text 'value'.", field="description")
        text = description["value"]
    planned = []
    for index, item in enumerate(assignments):
        if not isinstance(item, dict):
            raise validation_error("roleAssignments items must be objects with principal and roleId.", field=f"roleAssignments[{index}]")
        subject = _role_principal(tk, item.get("principal"), f"roleAssignments[{index}].principal")
        planned.append((subject, _role(tk, item.get("roleId"), f"roleAssignments[{index}].roleId")))
    source = _space(me, copy_from, "copySpaceAccessConfiguration", need="administer", what="copy its access configuration") if copy_from is not None else None
    space_id = tk.ctx.ids.next_int("spaces.space_id", table="spaces", column="space_id")
    now = _now(tk)
    tk.db.insert("spaces", {
        "space_key": key, "space_id": space_id, "name": name, "alias": alias, "type": kw.get("type") or "global", "status": "current", "description": text,
        "homepage_content_id": None, "current_active_alias": alias, "default_classification_level_id": None, "created_by": me.id, "created_at": now,
        "updated_at": now, "is_private": 1 if private else 0,
    })
    copied = {"permissions": 0, "roleAssignments": 0}
    if source is not None:
        for row in tk.db.query("SELECT * FROM space_permissions WHERE space_id = :s ORDER BY permission_id", {"s": source["space_id"]}):
            tk.db.insert("space_permissions", {"space_id": space_id, "permission_id": tk.ctx.ids.next_int("space_permissions.permission_id", table="space_permissions", column="permission_id"),
                                               "subject_type": row["subject_type"], "subject_id": row["subject_id"], "operation": row["operation"], "granted_at": now, "granted_by": me.id})
            copied["permissions"] += 1
        for row in tk.db.query("SELECT * FROM space_role_assignments WHERE space_id = :s ORDER BY assignment_id", {"s": str(source["space_id"])}):
            tk.db.insert("space_role_assignments", {"assignment_id": tk.ctx.ids.next_int("space_role_assignments.assignment_id", table="space_role_assignments", column="assignment_id"),
                                                    "space_id": str(space_id), "role_id": row["role_id"], "subject_type": row["subject_type"], "subject_id": row["subject_id"], "assigned_by": me.id, "assigned_at": now})
            copied["roleAssignments"] += 1
    for (subject_type, subject_id), role in planned:
        tk.db.execute("DELETE FROM space_role_assignments WHERE space_id = :s AND subject_type = :t AND subject_id = :i", {"s": str(space_id), "t": subject_type, "i": subject_id})
        tk.db.insert("space_role_assignments", {"assignment_id": tk.ctx.ids.next_int("space_role_assignments.assignment_id", table="space_role_assignments", column="assignment_id"),
                                                "space_id": str(space_id), "role_id": role["role_id"], "subject_type": subject_type, "subject_id": subject_id, "assigned_by": me.id, "assigned_at": now})
    out = _space_out(tk.db.one("SELECT * FROM spaces WHERE space_id = :s", {"s": space_id}), (description or {}).get("representation"))
    out["_links"]["base"] = BASE
    if source is not None:
        out["copiedAccessConfiguration"] = {"fromSpaceId": _sid(source["space_id"]), **copied}
    return out


# ------------------------------------------------------------------------------------------ space properties
def _space_property(tk, space: dict[str, Any], property_id: Any) -> dict[str, Any]:
    row = tk.db.one("SELECT * FROM space_properties WHERE property_id = :p AND space_id = :s", {"p": str(property_id), "s": space["space_id"]})
    if row is None:
        raise not_found("Space property", str(property_id), space_id=_sid(space["space_id"]))
    return row


def _property_key(value: Any, limit: int = 256) -> str:
    key = _text(value, "key", limit=limit)
    assert key is not None
    return key


def _own_or_admin(me: _Actor, space: dict[str, Any], row: dict[str, Any], what: str) -> None:
    if row["created_by"] != me.id and not me.can(space["space_id"], "administer"):
        raise permission_denied(f"Only the creator of the property or an administrator of space {space['space_key']} may {what} it.", space_id=_sid(space["space_id"]), property_id=row["property_id"])


def get_space_properties_in_space(tk, space_id, **kw):
    me = _me(tk, "get_space_properties_in_space")
    space = _space(me, space_id, "space_id")
    rows = tk.db.query("SELECT * FROM space_properties WHERE space_id = :s ORDER BY key, property_id", {"s": space["space_id"]})
    if kw.get("key") is not None:
        rows = [row for row in rows if row["key"] == kw["key"]]
    return _paged("get_space_properties_in_space", {"space_id": space_id, **kw}, rows, f"/spaces/{space['space_id']}/properties", render=_space_property_out)


def get_space_property_by_id(tk, space_id, property_id, **kw):
    me = _me(tk, "get_space_property_by_id")
    return _space_property_out(_space_property(tk, _space(me, space_id, "space_id"), property_id))


def create_space_property_in_space(tk, space_id, key, **kw):
    me = _me(tk, "create_space_property_in_space")
    space = _space(me, space_id, "space_id", need="administer", what="create space properties")
    key = _property_key(key)
    if "value" not in kw:
        raise validation_error("value is required (any JSON value).", field="value")
    if tk.db.one("SELECT 1 AS x FROM space_properties WHERE space_id = :s AND key = :k", {"s": space["space_id"], "k": key}):
        raise conflict(f"Space {space['space_key']} already has a property with the key '{key}'.", field="key", value=key)
    now = _now(tk)
    property_id = tk.new_id("space_properties")
    tk.db.insert("space_properties", {"property_id": property_id, "space_id": space["space_id"], "key": key, "value": json.dumps(kw["value"], ensure_ascii=False), "created_at": now,
                                      "created_by": me.id, "version_number": 1, "version_created_at": now, "version_created_by": me.id, "version_message": None})
    return _space_property_out(_space_property(tk, space, property_id))


def update_space_property_by_id(tk, space_id, property_id, **kw):
    me = _me(tk, "update_space_property_by_id")
    space = _space(me, space_id, "space_id")
    row = _space_property(tk, space, property_id)
    _own_or_admin(me, space, row, "update")
    changes: dict[str, Any] = {}
    if kw.get("key") is not None:
        key = _property_key(kw["key"])
        if key != row["key"] and tk.db.one("SELECT 1 AS x FROM space_properties WHERE space_id = :s AND key = :k AND property_id != :p", {"s": space["space_id"], "k": key, "p": row["property_id"]}):
            raise conflict(f"Space {space['space_key']} already has another property with the key '{key}'.", field="key", value=key)
        changes["key"] = key
    if "value" in kw:
        changes["value"] = json.dumps(kw["value"], ensure_ascii=False)
    version = kw.get("version") or {}
    current = int(row["version_number"] or 1)
    if version.get("number") is not None and int(version["number"]) != current + 1:
        raise conflict(f"version.number must be {current + 1} (the current version is {current}).", field="version.number", current_version=current, expected=current + 1)
    changes.update({"version_number": current + 1, "version_created_at": _now(tk), "version_created_by": me.id, "version_message": version.get("message")})
    tk.db.update("space_properties", changes, {"property_id": row["property_id"]})
    return _space_property_out(_space_property(tk, space, property_id))


def delete_space_property_by_id(tk, space_id, property_id, **kw):
    me = _me(tk, "delete_space_property_by_id")
    space = _space(me, space_id, "space_id")
    row = _space_property(tk, space, property_id)
    _own_or_admin(me, space, row, "delete")
    tk.db.delete("space_properties", {"property_id": row["property_id"]})
    return _done(f"Property '{row['key']}' of space {space['space_key']} was deleted for good, with its version history.", id=row["property_id"], spaceId=_sid(space["space_id"]))


# ------------------------------------------------------------------------------------------ space permissions and roles
def get_space_permissions(tk, id, **kw):
    """GET /spaces/{id}/permissions - the rows of ``space_permissions``; they apply to the space as a whole."""
    me = _me(tk, "get_space_permissions")
    space = _space(me, id)
    return _paged("get_space_permissions", {"id": id, **kw}, _space_permission_rows(tk, int(space["space_id"])), f"/spaces/{space['space_id']}/permissions")


def get_space_permissions_assignments(tk, id, **kw):
    """GET /spaces/{id}/permissions (assignments) - the rows of ``space_permission_assignments``, each for one kind of content."""
    me = _me(tk, "get_space_permissions_assignments")
    space = _space(me, id)
    rows = tk.db.query("SELECT * FROM space_permission_assignments WHERE space_id = :s ORDER BY id", {"s": str(space["space_id"])})
    items = [{"id": row["id"], "principal": _principal_out(row["principal_type"], row["principal_id"]),
              "operation": {"key": str(row["operation_key"]).lower(), "targetType": row["operation_target_type"]}} for row in rows]
    return _paged("get_space_permissions_assignments", {"id": id, **kw}, items, f"/spaces/{space['space_id']}/permission-assignments")


def get_available_space_permissions(tk, **kw):
    _me(tk, "get_available_space_permissions")
    rows = tk.db.query("SELECT * FROM space_permission_catalog ORDER BY id")
    items = [{"id": row["id"], "displayName": row["display_name"], "description": row["description"], "requiredPermissionIds": _j(row["required_permission_ids"], [])} for row in rows]
    return _paged("get_available_space_permissions", kw, items, "/space-permissions")


def get_space_role_mode(tk, **kw):
    _me(tk, "get_space_role_mode")
    row = tk.db.one("SELECT mode FROM space_role_configurations ORDER BY id LIMIT 1")
    if row is None:
        raise not_found("Space role mode", "site")
    return {"mode": row["mode"]}


def _role_out(row: dict[str, Any]) -> dict[str, Any]:
    return {"id": _sid(row["role_id"]), "type": "SYSTEM" if row["is_system"] else "CUSTOM", "name": row["name"], "description": row["description"],
            "spacePermissions": _j(row["permissions"], []), "_links": {"base": BASE}}


def _role_type(value: Any, field: str = "role-type") -> str | None:
    if value is None:
        return None
    word = str(value).upper()
    if word not in ("SYSTEM", "CUSTOM"):
        raise validation_error(f"{field} must be SYSTEM or CUSTOM.", field=field, value=value)
    return word


def _assignment_filter(rows: list[dict[str, Any]], kw: dict[str, Any]) -> list[dict[str, Any]]:
    if kw.get("principal-type"):
        rows = [row for row in rows if _role_principal_type(row["subject_type"]) == str(kw["principal-type"]).upper()]
    if kw.get("principal-id"):
        rows = [row for row in rows if str(row["subject_id"]) == str(kw["principal-id"])]
    return rows


def get_available_space_roles(tk, **kw):
    """GET /space-roles. With space-id or a principal, only the roles assigned there / to them."""
    me = _me(tk, "get_available_space_roles")
    roles = tk.db.query("SELECT * FROM space_roles ORDER BY role_id")
    kind = _role_type(kw.get("role-type"))
    if kind:
        roles = [row for row in roles if ("SYSTEM" if row["is_system"] else "CUSTOM") == kind]
    if kw.get("space-id") is not None or kw.get("principal-id") or kw.get("principal-type"):
        assignments = tk.db.query("SELECT * FROM space_role_assignments ORDER BY assignment_id")
        if kw.get("space-id") is not None:
            space = _space(me, kw["space-id"], "space-id")
            assignments = [row for row in assignments if str(row["space_id"]) == str(space["space_id"])]
        else:
            assignments = [row for row in assignments if str(row["space_id"]).isdigit() and me.sees_space(int(row["space_id"]))]
        used = {int(row["role_id"]) for row in _assignment_filter(assignments, kw)}
        roles = [row for row in roles if int(row["role_id"]) in used]
    return _paged("get_available_space_roles", kw, roles, "/space-roles", render=_role_out)


def get_space_role_by_id(tk, id, **kw):
    _me(tk, "get_space_role_by_id")
    return _role_out(_role(tk, id, "id"))


def _role_permissions(tk, values: Any) -> list[str]:
    if not isinstance(values, list) or not values:
        raise validation_error("spacePermissions must be a non-empty list of space permission ids.", field="spacePermissions")
    known = [str(row["id"]) for row in tk.db.query("SELECT id FROM space_permission_catalog ORDER BY id")]
    unknown = [str(item) for item in values if str(item) not in known]
    if unknown:
        raise validation_error(f"spacePermissions names unknown space permissions: {', '.join(unknown)}. Available: {', '.join(known)}.", field="spacePermissions", unknown=unknown, allowed=known)
    return list(dict.fromkeys(str(item) for item in values))


def create_a_space_role(tk, name, description, spacePermissions, **kw):
    me = _me(tk, "create_a_space_role")
    _site_admin(me, "create space roles")
    name = _text(name, "name", limit=255)
    description = _text(description, "description", limit=1000)
    permissions = _role_permissions(tk, spacePermissions)
    if tk.db.one("SELECT 1 AS x FROM space_roles WHERE LOWER(name) = LOWER(:n)", {"n": name}):
        raise conflict(f"A space role named '{name}' already exists.", field="name", value=name)
    role_id = tk.ctx.ids.next_int("space_roles.role_id", table="space_roles", column="role_id")
    now = _now(tk)
    tk.db.insert("space_roles", {"role_id": role_id, "name": name, "description": description, "is_default": 0, "is_system": 0, "permissions": _dump(permissions), "created_at": now, "updated_at": now})
    return _role_out(_role(tk, role_id, "id"))


def _custom_role(tk, role_id: Any, what: str) -> dict[str, Any]:
    row = _role(tk, role_id, "id")
    if row["is_system"]:
        raise permission_denied(f"'{row['name']}' is a system role; system roles cannot be {what}.", id=_sid(row["role_id"]), type="SYSTEM")
    return row


def update_a_space_role(tk, id, name, description, spacePermissions, **kw):
    """PUT /space-roles/{id}. The change is applied at once, so there is no background task to wait for."""
    me = _me(tk, "update_a_space_role")
    _site_admin(me, "update space roles")
    row = _custom_role(tk, id, "changed")
    name = _text(name, "name", limit=255)
    description = _text(description, "description", limit=1000)
    permissions = _role_permissions(tk, spacePermissions)
    if tk.db.one("SELECT 1 AS x FROM space_roles WHERE LOWER(name) = LOWER(:n) AND role_id != :r", {"n": name, "r": row["role_id"]}):
        raise conflict(f"Another space role is already named '{name}'.", field="name", value=name)
    moved = 0
    for field, subjects in (("anonymous_reassignment_role_id", ("anonymous-users",)), ("guest_reassignment_role_id", ("guest", "guests", "guest-users"))):
        if kw.get(field) is None:
            continue
        target = _role(tk, kw[field], field)
        if int(target["role_id"]) == int(row["role_id"]):
            raise validation_error(f"{field} must name a different role.", field=field)
        marks, bound = _in(subjects)
        moved += tk.db.execute(f"UPDATE space_role_assignments SET role_id = :t WHERE role_id = :r AND (subject_id IN {marks} OR (subject_type = 'anonymous' AND :a = 1))",
                               {"t": target["role_id"], "r": row["role_id"], "a": 1 if field.startswith("anonymous") else 0, **bound})
    tk.db.update("space_roles", {"name": name, "description": description, "permissions": _dump(permissions), "updated_at": _now(tk)}, {"role_id": row["role_id"]})
    out = _role_out(_role(tk, row["role_id"], "id"))
    return {"id": out["id"], "type": out["type"], "name": out["name"], "description": out["description"], "spacePermissions": out["spacePermissions"], "taskId": None,
            "reassignedAssignments": moved, "note": "Applied at once; this environment runs no background task, so taskId is empty."}


def delete_a_space_role(tk, id, **kw):
    me = _me(tk, "delete_a_space_role")
    _site_admin(me, "delete space roles")
    row = _custom_role(tk, id, "deleted")
    used = tk.db.scalar("SELECT COUNT(*) FROM space_role_assignments WHERE role_id = :r", {"r": row["role_id"]})
    if used:
        raise conflict(f"Space role '{row['name']}' is still assigned {used} time(s); give those users and groups another role first.", id=_sid(row["role_id"]), assignments=int(used))
    tk.db.delete("space_roles", {"role_id": row["role_id"]})
    return {"taskId": None, "id": _sid(row["role_id"]), "deleted": True, "note": "Deleted at once; this environment runs no background task, so taskId is empty."}


def get_space_role_assignments(tk, id, **kw):
    me = _me(tk, "get_space_role_assignments")
    space = _space(me, id)
    rows = tk.db.query("SELECT a.*, r.is_system FROM space_role_assignments a JOIN space_roles r ON r.role_id = a.role_id WHERE a.space_id = :s ORDER BY a.assignment_id", {"s": str(space["space_id"])})
    if kw.get("role-id") is not None:
        wanted = _int(kw["role-id"], "role-id")
        rows = [row for row in rows if int(row["role_id"]) == wanted]
    kind = _role_type(kw.get("role-type"))
    if kind:
        rows = [row for row in rows if ("SYSTEM" if row["is_system"] else "CUSTOM") == kind]
    rows = _assignment_filter(rows, kw)
    return _paged("get_space_role_assignments", {"id": id, **kw}, rows, f"/spaces/{space['space_id']}/role-assignments", render=_role_assignment_out)


def set_space_role_assignments(tk, id, principal, **kw):
    """POST /spaces/{id}/role-assignments: every principal named gets the role (one role per principal and space).

    Without ``roleId`` the principals lose their role in the space.
    """
    me = _me(tk, "set_space_role_assignments")
    space = _space(me, id, need="administer", what="manage role assignments")
    if not isinstance(principal, list) or not principal:
        raise validation_error("principal must be a non-empty list of {principalType, principalId}.", field="principal")
    subjects = list(dict.fromkeys(_role_principal(tk, item, f"principal[{index}]") for index, item in enumerate(principal)))
    role = _role(tk, kw["roleId"]) if kw.get("roleId") is not None else None
    key = str(space["space_id"])
    now = _now(tk)
    if role is None:
        held = [subject for subject in subjects if tk.db.one("SELECT 1 AS x FROM space_role_assignments WHERE space_id = :s AND subject_type = :t AND subject_id = :i", {"s": key, "t": subject[0], "i": subject[1]})]
        if not held:
            raise not_found("Space role assignment", ", ".join(subject[1] for subject in subjects), space_id=key, hint="None of these principals has a role in the space; pass roleId to assign one.")
    for subject_type, subject_id in subjects:
        tk.db.execute("DELETE FROM space_role_assignments WHERE space_id = :s AND subject_type = :t AND subject_id = :i", {"s": key, "t": subject_type, "i": subject_id})
        if role is not None:
            tk.db.insert("space_role_assignments", {"assignment_id": tk.ctx.ids.next_int("space_role_assignments.assignment_id", table="space_role_assignments", column="assignment_id"),
                                                    "space_id": key, "role_id": role["role_id"], "subject_type": subject_type, "subject_id": subject_id, "assigned_by": me.id, "assigned_at": now})
    results = [{"principal": {"principalType": _role_principal_type(subject_type), "principalId": subject_id}, "roleId": _sid(role["role_id"]) if role else None} for subject_type, subject_id in subjects]
    return {"results": results, "_links": {"base": BASE}}


def _space_operations(me: _Actor, row: dict[str, Any]) -> list[dict[str, Any]]:
    return [{"operation": op, "targetType": "space"} for op in me.space_ops(row["space_id"])] + _stored_operations(me, "space", row["space_id"], row["space_id"])


def _stored_operations(me: _Actor, content_type: str, content_id: Any, space_id: Any) -> list[dict[str, Any]]:
    """Rows of ``permitted_operations`` for this record that name the acting user, one of their groups or a role they hold."""
    found = []
    for row in me.tk.db.query("SELECT * FROM permitted_operations WHERE content_type = :t AND content_id = :c ORDER BY operation_id", {"t": content_type, "c": str(content_id)}):
        if me.admin_key or me.matches(row["subject_type"], row["subject_id"], int(space_id) if space_id is not None else None):
            found.append({"operation": str(row["operation"]).lower(), "targetType": str(row["target_type"] or content_type).lower().replace("_", "-")})
    return found


def _unique_operations(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, str]] = set()
    out = []
    for item in items:
        key = (item["operation"], item["targetType"])
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def get_permitted_operations_for_space(tk, id, **kw):
    me = _me(tk, "get_permitted_operations_for_space")
    return {"operations": _unique_operations(_space_operations(me, _space(me, id)))}


# ------------------------------------------------------------------------------------------ classification of a space
def _level_out(row: dict[str, Any]) -> dict[str, Any]:
    return {"id": row["id"], "status": row["status"], "order": row["order"], "name": row["name"], "description": row["description"], "guideline": row["guideline"], "color": row["color"]}


def _level(tk, level_id: Any, field: str = "id") -> dict[str, Any]:
    row = tk.db.one("SELECT * FROM classification_levels WHERE id = :i", {"i": str(level_id)})
    if row is None:
        raise not_found("Classification level", str(level_id), field=field)
    if row["status"] != "PUBLISHED":
        raise validation_error(f"Classification level '{row['name']}' is {row['status']}; only a PUBLISHED level can be applied.", field=field, status=row["status"])
    return row


def get_list_of_classification_levels(tk, **kw):
    _me(tk, "get_list_of_classification_levels")
    return {"results": [_level_out(row) for row in tk.db.query('SELECT * FROM classification_levels ORDER BY "order", id')]}


def get_space_default_classification_level(tk, id, **kw):
    me = _me(tk, "get_space_default_classification_level")
    space = _space(me, id)
    row = tk.db.one("SELECT * FROM classification_levels WHERE id = :i", {"i": space["default_classification_level_id"]}) if space["default_classification_level_id"] else None
    if row is None:
        raise not_found("Default classification level of space", str(id))
    return _level_out(row)


def update_space_default_classification_level(tk, space_id, id, **kw):
    me = _me(tk, "update_space_default_classification_level")
    space = _space(me, space_id, "space_id", need="administer", what="set its default classification level")
    level = _level(tk, id)
    changed = space["default_classification_level_id"] != level["id"]
    if changed:
        tk.db.update("spaces", {"default_classification_level_id": level["id"], "updated_at": _now(tk)}, {"space_id": space["space_id"]})
    return _done(f"The default classification level of space {space['space_key']} is {level['name']}.", spaceId=_sid(space["space_id"]), classificationLevel=_level_out(level), changed=changed)


def delete_space_default_classification_level(tk, id, **kw):
    me = _me(tk, "delete_space_default_classification_level")
    space = _space(me, id, need="administer", what="remove its default classification level")
    if not space["default_classification_level_id"]:
        raise not_found("Default classification level of space", str(id), hint="The space has no default classification level.")
    tk.db.update("spaces", {"default_classification_level_id": None, "updated_at": _now(tk)}, {"space_id": space["space_id"]})
    return _done(f"Space {space['space_key']} no longer has a default classification level.", spaceId=_sid(space["space_id"]))


# ======================================================================================================
# Users, site access, admin key, Forge app properties, data policies
# ======================================================================================================
def create_bulk_user_lookup_using_ids(tk, accountIds, **kw):
    """POST /users-bulk. Unknown ids are left out. E-mail addresses are not part of the answer."""
    _me(tk, "create_bulk_user_lookup_using_ids")
    if not isinstance(accountIds, list) or not accountIds:
        raise validation_error("accountIds must be a non-empty list of account ids.", field="accountIds")
    if len(accountIds) > 250:
        raise validation_error("accountIds may name at most 250 accounts.", field="accountIds", count=len(accountIds))
    wanted = list(dict.fromkeys(str(item) for item in accountIds))
    rows = {row["user_id"]: row for row in _rows_in(tk, "SELECT * FROM confluence_users WHERE user_id IN {in}", wanted)}
    results = [{"accountId": row["user_id"], "accountType": "atlassian", "accountStatus": "active" if row["active"] else "inactive", "displayName": row["display_name"],
                "publicName": row["display_name"], "timeZone": row["time_zone"]} for row in (rows.get(item) for item in wanted) if row]
    return {"results": results, "_links": {"base": BASE}}


def _emails(values: Any) -> tuple[list[str], list[str]]:
    if not isinstance(values, list) or not values:
        raise validation_error("emails must be a non-empty list of e-mail addresses.", field="emails")
    valid, invalid = [], []
    for item in values:
        text = str(item).strip()
        (valid if _EMAIL.match(text) else invalid).append(text)
    return list(dict.fromkeys(valid)), list(dict.fromkeys(invalid))


def _with_access(tk, emails: list[str]) -> set[str]:
    rows = _rows_in(tk, "SELECT LOWER(email) AS email FROM confluence_users WHERE active = 1 AND LOWER(email) IN {in}", [item.lower() for item in emails])
    return {row["email"] for row in rows}


def check_site_access_for_a_list_of_emails(tk, emails, **kw):
    """POST /user/access/check-access-by-email: the addresses that belong to no active user of the site."""
    _me(tk, "check_site_access_for_a_list_of_emails")
    valid, invalid = _emails(emails)
    known = _with_access(tk, valid)
    return {"emailsWithoutAccess": [item for item in valid if item.lower() not in known] + invalid}


def invite_a_list_of_emails_to_the_site(tk, emails, **kw):
    """POST /user/access/invite-by-email. The invitation is recorded; no e-mail leaves and no account is created."""
    me = _me(tk, "invite_a_list_of_emails_to_the_site")
    valid, invalid = _emails(emails)
    known = _with_access(tk, valid)
    pending = {row["email"] for row in _rows_in(tk, "SELECT LOWER(email) AS email FROM site_invitations WHERE status = 'pending' AND LOWER(email) IN {in}", [item.lower() for item in valid])}
    invited, waiting = [], []
    now = _now(tk)
    for email in valid:
        if email.lower() in known:
            continue
        if email.lower() in pending:
            waiting.append(email)
            continue
        tk.db.insert("site_invitations", {"invitation_id": tk.ctx.ids.next_int("site_invitations.invitation_id", table="site_invitations", column="invitation_id"),
                                          "email": email, "status": "pending", "invited_by": me.id, "invited_at": now})
        invited.append(email)
    return {"invited": invited, "alreadyInvited": waiting, "alreadyHaveAccess": [item for item in valid if item.lower() in known], "ignoredInvalid": invalid,
            "note": "Invitations are recorded as pending. " + NOT_SENT + " No account is created."}


def _key_out(me: _Actor, row: dict[str, Any]) -> dict[str, Any]:
    return {"accountId": me.id, "expirationTime": _ts(row["expires_at"])}


def get_admin_key(tk, **kw):
    """GET /admin-key. The key itself is a secret and is never shown."""
    me = _me(tk, "get_admin_key")
    if not me.admin_key:
        raise not_found("Admin key", me.id, hint="No admin key is enabled for you at the moment (none was issued, it was disabled or it has expired).")
    return _key_out(me, me.key_row)


def enable_admin_key(tk, **kw):
    """POST /admin-key: admin key access for the next ``durationInMinutes`` minutes (10 when 0 or left out, at most 60)."""
    me = _me(tk, "enable_admin_key")
    _site_admin(me, "enable an admin key")
    minutes = kw.get("durationInMinutes") or 0
    if isinstance(minutes, bool) or int(minutes) < 0 or int(minutes) > 60:
        raise validation_error("durationInMinutes must be between 0 and 60.", field="durationInMinutes", value=minutes)
    minutes = int(minutes) or 10
    now = tk.ctx.now()
    expires = _stored(now + timedelta(minutes=minutes))
    secret = tk.ctx.ids.token("admin_keys.key", 64)
    if me.key_row:
        tk.db.update("admin_keys", {"is_active": 1, "expires_at": expires, "created_at": _stored(now), "key": secret}, {"id": me.key_row["id"]})
        key_id = me.key_row["id"]
    else:
        key_id = tk.ctx.ids.next_int("admin_keys.id", table="admin_keys", column="id")
        tk.db.insert("admin_keys", {"id": key_id, "user_id": me.id, "key": secret, "created_at": _stored(now), "expires_at": expires, "is_active": 1, "database_id": None})
    row = tk.db.one("SELECT * FROM admin_keys WHERE id = :i", {"i": key_id})
    return {**_key_out(me, row), "durationInMinutes": minutes}


def disable_admin_key(tk, **kw):
    """DELETE /admin-key."""
    me = _me(tk, "disable_admin_key")
    if not me.admin_key:
        raise invalid_transition("No admin key is enabled for you, so there is nothing to disable.", user_id=me.id)
    tk.db.update("admin_keys", {"is_active": 0}, {"id": me.key_row["id"]})
    return _done("Admin key access is disabled.", accountId=me.id)


def _app_key(value: Any) -> str:
    key = _text(value, "propertyKey", limit=255)
    assert key is not None
    if not re.fullmatch(r"[A-Za-z0-9._\-]+", key):
        raise validation_error("propertyKey may contain letters, digits, '.', '_' and '-' only.", field="propertyKey", value=value)
    return key


def _app_property_out(row: dict[str, Any]) -> dict[str, Any]:
    return {"key": row["key"], "value": _j(row["value"])}


def get_forge_app_properties(tk, **kw):
    _me(tk, "get_forge_app_properties")
    rows = tk.db.query("SELECT * FROM app_properties ORDER BY key, id")
    return _paged("get_forge_app_properties", kw, rows, "/app/properties", default=50, render=_app_property_out)


def get_a_forge_app_property_by_key(tk, propertyKey, **kw):
    _me(tk, "get_a_forge_app_property_by_key")
    row = tk.db.one("SELECT * FROM app_properties WHERE key = :k", {"k": _app_key(propertyKey)})
    if row is None:
        raise not_found("Forge app property", propertyKey)
    return _app_property_out(row)


def create_or_update_a_forge_app_property(tk, propertyKey, value, **kw):
    _me(tk, "create_or_update_a_forge_app_property")
    key = _app_key(propertyKey)
    if not isinstance(value, dict):
        raise validation_error("value must be a JSON object.", field="value")
    row = tk.db.one("SELECT * FROM app_properties WHERE key = :k", {"k": key})
    now = _now(tk)
    if row is None:
        tk.db.insert("app_properties", {"id": tk.ctx.ids.next_int("app_properties.id", table="app_properties", column="id"), "key": key, "value": json.dumps(value, ensure_ascii=False), "created_at": now, "updated_at": now})
    else:
        tk.db.update("app_properties", {"value": json.dumps(value, ensure_ascii=False), "updated_at": now}, {"id": row["id"]})
    return {**_app_property_out(tk.db.one("SELECT * FROM app_properties WHERE key = :k", {"k": key})), "created": row is None}


def deletes_a_forge_app_property(tk, propertyKey, **kw):
    _me(tk, "deletes_a_forge_app_property")
    key = _app_key(propertyKey)
    row = tk.db.one("SELECT * FROM app_properties WHERE key = :k", {"k": key})
    if row is None:
        raise not_found("Forge app property", propertyKey)
    tk.db.delete("app_properties", {"id": row["id"]})
    return _done(f"Forge app property '{key}' was deleted.", key=key)


def get_data_policy_metadata_for_the_workspace(tk, **kw):
    """GET /data-policies/metadata: true when any stored workspace record says content is blocked."""
    _me(tk, "get_data_policy_metadata_for_the_workspace")
    rows = tk.db.query("SELECT * FROM data_policy_metadata ORDER BY metadata_id")
    return {"anyContentBlocked": any(bool(row["any_content_blocked"]) for row in rows),
            "workspaces": [{"workspaceId": row["workspace_id"], "anyContentBlocked": bool(row["any_content_blocked"])} for row in rows]}


def get_spaces_with_data_policies(tk, **kw):
    """GET /data-policies/spaces - the visible spaces with their data policy."""
    me = _me(tk, "get_spaces_with_data_policies")
    rows = [me.spaces()[space_id] for space_id in me.visible_space_ids()]
    if kw.get("ids"):
        wanted = {_int(item, "ids") for item in kw["ids"]}
        rows = [row for row in rows if int(row["space_id"]) in wanted]
    if kw.get("keys"):
        keys = {str(item).upper() for item in kw["keys"]}
        rows = [row for row in rows if str(row["space_key"]).upper() in keys]
    rows = _sorted(rows, kw.get("sort"), {"id": "space_id", "key": "space_key", "name": "name"}, "id")
    blocked = {int(row["space_id"]): bool(row["any_content_blocked"]) for row in tk.db.query("SELECT space_id, any_content_blocked FROM space_data_policies WHERE space_id IS NOT NULL")}

    def render(row: dict[str, Any]) -> dict[str, Any]:
        return {"id": _sid(row["space_id"]), "key": row["space_key"], "name": row["name"],
                "description": {"plain": {"representation": "plain", "value": row["description"]}} if row["description"] is not None else None,
                "dataPolicy": {"anyContentBlocked": blocked.get(int(row["space_id"]), False)}, "icon": None, "_links": {"webui": f"/spaces/{row['space_key']}"}}

    return _paged("get_spaces_with_data_policies", kw, rows, "/data-policies/spaces", render=render)


# ======================================================================================================
# What every kind of content shares: output, tree, labels, likes, operations
# ======================================================================================================
_LABEL_TABLES = {"page": ("page_labels", "content_id"), "blogpost": ("blogpost_labels", "blog_post_id"), "attachment": ("attachment_labels", "attachment_id"),
                 "custom-content": ("custom_content_labels", "custom_content_id")}
_LIKE_WORD = {"page": "page", "blogpost": "blogpost", "footer-comment": "footer_comment", "inline-comment": "inline_comment"}
_STORED_OPERATION_TYPE = {"page": "page", "blogpost": "blogpost", "attachment": "attachment", "custom-content": "custom-content", "whiteboard": "whiteboard",
                          "database": "database", "folder": "folder", "embed": "smart-link", "footer-comment": "comment", "inline-comment": "comment"}
_CONTENT_SORTS = {"created-date": "created_at", "modified-date": "updated_at", "title": "title"}


def _space_key(me: _Actor, space_id: Any) -> str | None:
    row = me.spaces().get(int(space_id)) if space_id is not None else None
    return row["space_key"] if row else None


def _webui(me: _Actor, kind: str, row: dict[str, Any]) -> str | None:
    key = _space_key(me, _space_id(me, kind, row))
    ident = row[KINDS[kind]["pk"]]
    if key is None:
        return None
    if kind == "page":
        return f"/spaces/{key}/pages/{ident}/{_slug(row['title'])}"
    if kind == "blogpost":
        return f"/spaces/{key}/blog/{ident}"
    if kind in TREE_KINDS:
        return f"/spaces/{key}/{kind}/{ident}"
    return None


def _labels_of(tk, kind: str, key: Any) -> list[dict[str, Any]]:
    table, column = _LABEL_TABLES[kind]
    return tk.db.query(f'SELECT l.* FROM "{table}" x JOIN labels l ON l.label_id = x.label_id WHERE x."{column}" = :k ORDER BY l.label_id', {"k": key})


def _likers(tk, kind: str, key: Any) -> list[str]:
    rows = tk.db.query("SELECT user_id FROM likes WHERE source_type = :t AND content_id = :k ORDER BY created_at, like_id", {"t": _LIKE_WORD[kind], "k": key})
    return list(dict.fromkeys(str(row["user_id"]) for row in rows))


def _collaborators(tk, kind: str, row: dict[str, Any]) -> list[dict[str, Any]]:
    """Everybody who wrote a version of the record (and its author), in order of first appearance."""
    people = [row.get(KINDS[kind]["author"])]
    for version in _version_rows(tk, kind, row):
        people.append(version["authorId"])
        people.extend(version["collaborators"] or [] if isinstance(version["collaborators"], list) else [])
    return [{"accountId": person} for person in dict.fromkeys(str(item) for item in people if item)]


def _operations(me: _Actor, kind: str, row: dict[str, Any]) -> list[dict[str, Any]]:
    """What the acting user may do with a record they can see - worked out from the access rules, plus the
    rows of ``permitted_operations`` that name the user, one of their groups or a role they hold."""
    target = {"footer-comment": "comment", "inline-comment": "comment"}.get(kind, kind)
    found = [{"operation": "read", "targetType": target}]
    frozen = row.get("status") in ("trashed", "archived", "historical")
    for op in ("update", "delete"):
        if _allowed(me, kind, row, op) and not (frozen and op == "update"):
            found.append({"operation": op, "targetType": target})
    space_id = _space_id(me, kind, row)
    if kind in ("page", "blogpost", "attachment", "custom-content") and not frozen and me.can(space_id, "comment", "footer-comment") and (kind != "page" or me.page_allows(row["content_id"], "comment")):
        found.append({"operation": "create", "targetType": "comment"})
    if kind in ("footer-comment", "inline-comment") and row.get("status") == "current" and me.can(space_id, "comment", kind):
        found.append({"operation": "create", "targetType": "comment"})
    if kind in ("page", "blogpost", "whiteboard", "database") and me.can(space_id, "administer"):
        found.append({"operation": "purge", "targetType": target})
    stored_type = _STORED_OPERATION_TYPE[kind]
    if kind != "inline-comment" or _get(me.tk, "footer-comment", row["comment_id"]) is None:
        for item in _stored_operations(me, stored_type, row[KINDS[kind]["pk"]], space_id):
            found.append({"operation": item["operation"], "targetType": "embed" if item["targetType"] == "smart-link" else item["targetType"]})
    return _unique_operations(found)


# ------------------------------------------------------------------------------------------ the content tree
def _parent_of(kind: str, row: dict[str, Any]) -> tuple[str, int] | None:
    id_column, type_column = KINDS[kind]["parent"]
    if row.get(id_column) is None:
        return None
    word = PARENT_WORD.get(str(row.get(type_column) or "").lower())
    return (word, int(row[id_column])) if word else None


def _children(me: _Actor, kind: str, key: int) -> list[tuple[str, dict[str, Any]]]:
    """The visible records of the content tree whose stored parent is this one (not in the trash)."""
    words = [word for word, name in PARENT_WORD.items() if name == kind]
    marks, bound = _in(words)
    found = []
    for child_kind in TREE_KINDS:
        spec = KINDS[child_kind]
        id_column, type_column = spec["parent"]
        for row in me.tk.db.query(f'SELECT * FROM "{spec["table"]}" WHERE "{id_column}" = :p AND LOWER("{type_column}") IN {marks}', {"p": key, **bound}):
            if row.get("status") != "trashed" and _sees(me, child_kind, row):
                found.append((child_kind, row))
    found.sort(key=lambda pair: (pair[1].get("position") is None, pair[1].get("position") or 0, TREE_KINDS.index(pair[0]), pair[1][KINDS[pair[0]]["pk"]]))
    return found


def _child_out(kind: str, row: dict[str, Any]) -> dict[str, Any]:
    return {"id": _sid(row[KINDS[kind]["pk"]]), "status": row.get("status"), "title": row.get("title"), "type": kind, "spaceId": _sid(row.get("space_id")), "childPosition": row.get("position")}


def _children_tool(tk, tool: str, kind: str, key: Any, kw: dict[str, Any]) -> dict[str, Any]:
    me = _me(tk, tool)
    row = _open(me, kind, key)
    pairs = _children(me, kind, int(row[KINDS[kind]["pk"]]))
    sort = kw.get("sort")
    if sort:
        items = [{"kind": child_kind, "row": child, "id": child[KINDS[child_kind]["pk"]], **{name: child.get(name) for name in ("created_at", "updated_at", "position", "title")}} for child_kind, child in pairs]
        items = _sorted(items, sort, {"id": "id", "created-date": "created_at", "modified-date": "updated_at", "child-position": "position", "title": "title"}, "child-position")
        pairs = [(item["kind"], item["row"]) for item in items]
    return _paged(tool, {"id": str(key), **kw}, pairs, f"/{KINDS[kind]['api']}/{row[KINDS[kind]['pk']]}/direct-children", render=lambda pair: _child_out(*pair))


def _descendants_tool(tk, tool: str, kind: str, key: Any, kw: dict[str, Any]) -> dict[str, Any]:
    """Breadth first down to ``depth`` levels (2 unless given); every record once, even if the stored parents loop."""
    me = _me(tk, tool)
    row = _open(me, kind, key)
    start = (kind, int(row[KINDS[kind]["pk"]]))
    depth = int(kw.get("depth") or 2)
    seen = {start}
    level = [start]
    found: list[dict[str, Any]] = []
    for step in range(1, depth + 1):
        following = []
        for parent_kind, parent_id in level:
            for child_kind, child in _children(me, parent_kind, parent_id):
                node = (child_kind, int(child[KINDS[child_kind]["pk"]]))
                if node in seen:
                    continue
                seen.add(node)
                following.append(node)
                found.append({"id": _sid(node[1]), "status": child.get("status"), "title": child.get("title"), "type": child_kind, "parentId": _sid(parent_id),
                              "depth": step, "childPosition": child.get("position")})
        level = following
    return _paged(tool, {"id": str(key), **kw}, found, f"/{KINDS[kind]['api']}/{start[1]}/descendants")


def _ancestors_tool(tk, tool: str, kind: str, key: Any, kw: dict[str, Any]) -> dict[str, Any]:
    """The stored parents, highest first; with ``limit`` only the nearest ones."""
    me = _me(tk, tool)
    row = _open(me, kind, key)
    chain: list[tuple[str, int]] = []
    seen = {(kind, int(row[KINDS[kind]["pk"]]))}
    current_kind, current = kind, row
    while current is not None:
        parent = _parent_of(current_kind, current)
        if parent is None or parent in seen:
            break
        seen.add(parent)
        current_kind, current = parent[0], _get(tk, parent[0], parent[1])
        if current is None:
            break
        chain.append(parent)
    nearest = chain[: int(kw.get("limit") or 25)]
    return {"results": [{"id": _sid(ident), "type": name} for name, ident in reversed(nearest)], "_links": {"base": BASE}}


def get_direct_children_of_a_page(tk, id, **kw):
    return _children_tool(tk, "get_direct_children_of_a_page", "page", id, kw)


def get_direct_children_of_a_whiteboard(tk, id, **kw):
    return _children_tool(tk, "get_direct_children_of_a_whiteboard", "whiteboard", id, kw)


def get_direct_children_of_a_database(tk, id, **kw):
    return _children_tool(tk, "get_direct_children_of_a_database", "database", id, kw)


def get_direct_children_of_a_folder(tk, id, **kw):
    return _children_tool(tk, "get_direct_children_of_a_folder", "folder", id, kw)


def get_direct_children_of_a_smart_link(tk, id, **kw):
    return _children_tool(tk, "get_direct_children_of_a_smart_link", "embed", id, kw)


def get_descendants_of_page(tk, id, **kw):
    return _descendants_tool(tk, "get_descendants_of_page", "page", id, kw)


def get_descendants_of_a_whiteboard(tk, id, **kw):
    return _descendants_tool(tk, "get_descendants_of_a_whiteboard", "whiteboard", id, kw)


def get_descendants_of_a_database(tk, id, **kw):
    return _descendants_tool(tk, "get_descendants_of_a_database", "database", id, kw)


def get_descendants_of_folder(tk, id, **kw):
    return _descendants_tool(tk, "get_descendants_of_folder", "folder", id, kw)


def get_descendants_of_a_smart_link(tk, id, **kw):
    return _descendants_tool(tk, "get_descendants_of_a_smart_link", "embed", id, kw)


def get_all_ancestors_of_page(tk, id, **kw):
    return _ancestors_tool(tk, "get_all_ancestors_of_page", "page", id, kw)


def get_all_ancestors_of_whiteboard(tk, id, **kw):
    return _ancestors_tool(tk, "get_all_ancestors_of_whiteboard", "whiteboard", id, kw)


def get_all_ancestors_of_database(tk, id, **kw):
    return _ancestors_tool(tk, "get_all_ancestors_of_database", "database", id, kw)


def get_all_ancestors_of_folder(tk, id, **kw):
    return _ancestors_tool(tk, "get_all_ancestors_of_folder", "folder", id, kw)


def get_all_ancestors_of_smart_link_in_content_tree(tk, id, **kw):
    return _ancestors_tool(tk, "get_all_ancestors_of_smart_link_in_content_tree", "embed", id, kw)


# ------------------------------------------------------------------------------------------ likes
def _like_count(tk, tool: str, kind: str, key: Any) -> dict[str, Any]:
    me = _me(tk, tool)
    row = _open(me, kind, key)
    return {"count": len(_likers(tk, kind, row[KINDS[kind]["pk"]]))}


def _like_accounts(tk, tool: str, kind: str, key: Any, kw: dict[str, Any]) -> dict[str, Any]:
    me = _me(tk, tool)
    row = _open(me, kind, key)
    ident = row[KINDS[kind]["pk"]]
    return _paged(tool, {"id": str(key), **kw}, [{"accountId": user} for user in _likers(tk, kind, ident)], f"/{KINDS[kind]['api']}/{ident}/likes/users")


def get_like_count_for_page(tk, id, **kw):
    return _like_count(tk, "get_like_count_for_page", "page", id)


def get_like_count_for_blog_post(tk, id, **kw):
    return _like_count(tk, "get_like_count_for_blog_post", "blogpost", id)


def get_like_count_for_footer_comment(tk, id, **kw):
    return _like_count(tk, "get_like_count_for_footer_comment", "footer-comment", id)


def get_like_count_for_inline_comment(tk, id, **kw):
    return _like_count(tk, "get_like_count_for_inline_comment", "inline-comment", id)


def get_account_ids_of_likes_for_page(tk, id, **kw):
    return _like_accounts(tk, "get_account_ids_of_likes_for_page", "page", id, kw)


def get_account_ids_of_likes_for_blog_post(tk, id, **kw):
    return _like_accounts(tk, "get_account_ids_of_likes_for_blog_post", "blogpost", id, kw)


def get_account_ids_of_likes_for_footer_comment(tk, id, **kw):
    return _like_accounts(tk, "get_account_ids_of_likes_for_footer_comment", "footer-comment", id, kw)


def get_account_ids_of_likes_for_inline_comment(tk, id, **kw):
    return _like_accounts(tk, "get_account_ids_of_likes_for_inline_comment", "inline-comment", id, kw)


# ------------------------------------------------------------------------------------------ permitted operations
def _operations_tool(tk, tool: str, kind: str, key: Any) -> dict[str, Any]:
    me = _me(tk, tool)
    return {"operations": _operations(me, kind, _open(me, kind, key))}


def get_permitted_operations_for_page(tk, id, **kw):
    return _operations_tool(tk, "get_permitted_operations_for_page", "page", id)


def get_permitted_operations_for_blog_post(tk, id, **kw):
    return _operations_tool(tk, "get_permitted_operations_for_blog_post", "blogpost", id)


def get_permitted_operations_for_attachment(tk, id, **kw):
    return _operations_tool(tk, "get_permitted_operations_for_attachment", "attachment", id)


def get_permitted_operations_for_custom_content(tk, id, **kw):
    return _operations_tool(tk, "get_permitted_operations_for_custom_content", "custom-content", id)


def get_permitted_operations_for_a_whiteboard(tk, id, **kw):
    return _operations_tool(tk, "get_permitted_operations_for_a_whiteboard", "whiteboard", id)


def get_permitted_operations_for_a_database(tk, id, **kw):
    return _operations_tool(tk, "get_permitted_operations_for_a_database", "database", id)


def get_permitted_operations_for_a_smart_link_in_the_content_tree(tk, id, **kw):
    return _operations_tool(tk, "get_permitted_operations_for_a_smart_link_in_the_content_tree", "embed", id)


def get_permitted_operations_for_a_folder(tk, id, **kw):
    return _operations_tool(tk, "get_permitted_operations_for_a_folder", "folder", id)


def get_permitted_operations_for_footer_comment(tk, id, **kw):
    return _operations_tool(tk, "get_permitted_operations_for_footer_comment", "footer-comment", id)


def get_permitted_operations_for_inline_comment(tk, id, **kw):
    return _operations_tool(tk, "get_permitted_operations_for_inline_comment", "inline-comment", id)


# ======================================================================================================
# Pages and blog posts
# ======================================================================================================
def _favorite(me: _Actor, kind: str, row: dict[str, Any]) -> bool:
    if kind == "blogpost":
        return bool(row.get("is_favorited_by_current_user"))
    return me.tk.db.one("SELECT 1 AS x FROM favorites WHERE subject_type = 'content' AND content_id = :c AND user_id = :u", {"c": row["content_id"], "u": me.id}) is not None


def _doc_out(me: _Actor, kind: str, row: dict[str, Any], body_format: Any = None, *, version: Any = None, with_version: bool = True) -> dict[str, Any]:
    """A page or blog post in the shape of REST API v2. ``body`` only when a body format is asked for."""
    tk = me.tk
    ident = row[KINDS[kind]["pk"]]
    if kind == "page":
        parent = _parent_of("page", row)
        out: dict[str, Any] = {
            "id": _sid(ident), "status": row["status"], "title": row["title"], "spaceId": _sid(row["space_id"]),
            "parentId": _sid(parent[1]) if parent else None, "parentType": parent[0] if parent else None, "position": row["position"],
            "authorId": row["created_by"], "ownerId": row["owner_id"], "lastOwnerId": row["last_owner_id"], "subtype": row["subtype"], "createdAt": _ts(row["created_at"]),
        }
    else:
        out = {"id": _sid(ident), "status": row["status"], "title": row["title"], "spaceId": _sid(row["space_id"]), "authorId": row["author_id"], "createdAt": _ts(row["created_at"])}
    if with_version:
        out["version"] = _current_version(tk, kind, row, version)
    if body_format is not None:
        _body_out(out, _bodies(tk, kind, row, version), body_format)
    else:
        out["body"] = {}
    links = {"webui": _webui(me, kind, row)}
    if kind == "page":
        links["editui"] = f"/pages/resumedraft.action?draftId={ident}"
    out["_links"] = links
    return out


def _doc_single(me: _Actor, kind: str, row: dict[str, Any], kw: dict[str, Any], tool: str) -> dict[str, Any]:
    tk = me.tk
    ident = row[KINDS[kind]["pk"]]
    version = kw.get("version")
    if version is not None:
        _pick_version(tk, kind, row, version)
    out = _doc_out(me, kind, row, kw.get("body-format"), version=version, with_version=kw.get("include-version", True) is not False)
    if kw.get("include-labels"):
        out["labels"] = _inline([_label_out(label) for label in _labels_of(tk, kind, ident)])
    if kw.get("include-properties"):
        out["properties"] = _inline([_property_out(item) for item in _properties(tk, kind, ident)])
    if kw.get("include-operations"):
        out["operations"] = _inline(_operations(me, kind, row))
    if kw.get("include-likes"):
        likers = _likers(tk, kind, ident)
        out["likes"] = {"count": len(likers), **_inline([{"accountId": user} for user in likers])}
    if kw.get("include-versions"):
        out["versions"] = _inline([_version_obj(item) for item in reversed(_version_rows(tk, kind, row))])
    if kw.get("include-collaborators"):
        out["collaborators"] = _inline(_collaborators(tk, kind, row))
    if kind == "page" or kw.get("include-favorited-by-current-user-status"):
        out["isFavoritedByCurrentUser"] = _favorite(me, kind, row)
    if kw.get("include-webresources"):
        out["webresources"] = None
        out["webresourcesNote"] = "No web resources are stored for content in this environment."
    out["_links"]["base"] = BASE
    return out


def _doc_list(me: _Actor, tool: str, kind: str, kw: dict[str, Any], rows: list[dict[str, Any]], path: str, default_status: tuple[str, ...]) -> dict[str, Any]:
    statuses = set(kw.get("status") or default_status)
    rows = [row for row in rows if row["status"] in statuses and _sees(me, kind, row)]
    if kw.get("title") is not None:
        rows = [row for row in rows if str(row["title"] or "").lower() == str(kw["title"]).lower()]
    if kw.get("subtype"):
        rows = [row for row in rows if (row.get("subtype") or "page") == kw["subtype"]]
    if kw.get("space-id"):
        wanted = {_int(item, "space-id") for item in kw["space-id"]}
        rows = [row for row in rows if row["space_id"] is not None and int(row["space_id"]) in wanted]
    rows = _sorted(rows, kw.get("sort"), {"id": KINDS[kind]["pk"], **_CONTENT_SORTS}, "id")
    return _paged(tool, kw, rows, path, render=lambda row: _doc_out(me, kind, row, kw.get("body-format")))


def _doc_rows(tk, kind: str, ids: Any = None, space_id: Any = None) -> list[dict[str, Any]]:
    spec = KINDS[kind]
    if ids:
        return _rows_in(tk, f'SELECT * FROM "{spec["table"]}" WHERE "{spec["pk"]}" IN {{in}}', [_int(item, "id") for item in ids])
    if space_id is not None:
        return tk.db.query(f'SELECT * FROM "{spec["table"]}" WHERE space_id = :s', {"s": space_id})
    return tk.db.query(f'SELECT * FROM "{spec["table"]}"')


def _label(tk, label_id: Any) -> dict[str, Any]:
    row = tk.db.one("SELECT * FROM labels WHERE label_id = :l", {"l": _int(label_id, "id")})
    if row is None:
        raise not_found("Label", str(label_id))
    return row


def _for_label(tk, tool: str, kind: str, label_id: Any, kw: dict[str, Any], default_status: tuple[str, ...]) -> dict[str, Any]:
    me = _me(tk, tool)
    label = _label(tk, label_id)
    table, column = _LABEL_TABLES[kind]
    ids = [row[column] for row in tk.db.query(f'SELECT "{column}" FROM "{table}" WHERE label_id = :l', {"l": label["label_id"]})]
    rows = _doc_rows(tk, kind, ids) if ids else []
    return _doc_list(me, tool, kind, {"id": label_id, **kw}, rows, f"/labels/{label['label_id']}/{KINDS[kind]['api']}", default_status)


def _get_doc(tk, tool: str, kind: str, key: Any, kw: dict[str, Any], default_status: tuple[str, ...]) -> dict[str, Any]:
    me = _me(tk, tool)
    row = _open(me, kind, key)
    statuses = set(kw.get("status") or default_status)
    if kw.get("get-draft"):
        statuses.add("draft")
    if row["status"] not in statuses:
        raise not_found(KINDS[kind]["label"], str(key), status=row["status"], hint=f"It exists with the status '{row['status']}'; name that status in 'status' to read it.")
    return _doc_single(me, kind, row, kw, tool)


def get_pages(tk, **kw):
    me = _me(tk, "get_pages")
    return _doc_list(me, "get_pages", "page", kw, _doc_rows(tk, "page", kw.get("id")), "/pages", ("current", "archived"))


def get_pages_in_space(tk, id, **kw):
    me = _me(tk, "get_pages_in_space")
    space = _space(me, id)
    depth = str(kw.get("depth") or "all").lower()
    if depth not in ("all", "root"):
        raise validation_error("depth must be 'all' or 'root'.", field="depth", value=kw.get("depth"))
    rows = _doc_rows(tk, "page", space_id=space["space_id"])
    if depth == "root":
        rows = [row for row in rows if row["parent_content_id"] is None]
    return _doc_list(me, "get_pages_in_space", "page", {"id": id, **kw}, rows, f"/spaces/{space['space_id']}/pages", ("current", "archived"))


def get_pages_for_label(tk, id, **kw):
    return _for_label(tk, "get_pages_for_label", "page", id, kw, ("current", "archived"))


def get_page_by_id(tk, id, **kw):
    return _get_doc(tk, "get_page_by_id", "page", id, kw, ("current", "archived"))


def get_blog_posts(tk, **kw):
    me = _me(tk, "get_blog_posts")
    return _doc_list(me, "get_blog_posts", "blogpost", kw, _doc_rows(tk, "blogpost", kw.get("id")), "/blogposts", ("current",))


def get_blog_posts_in_space(tk, id, **kw):
    me = _me(tk, "get_blog_posts_in_space")
    space = _space(me, id)
    return _doc_list(me, "get_blog_posts_in_space", "blogpost", {"id": id, **kw}, _doc_rows(tk, "blogpost", space_id=space["space_id"]), f"/spaces/{space['space_id']}/blogposts", ("current",))


def get_blogposts_for_label(tk, id, **kw):
    return _for_label(tk, "get_blogposts_for_label", "blogpost", id, kw, ("current",))


def get_blog_posts_for_label(tk, id, **kw):
    return _for_label(tk, "get_blog_posts_for_label", "blogpost", id, kw, ("current",))


def get_blog_post_by_id(tk, id, **kw):
    return _get_doc(tk, "get_blog_post_by_id", "blogpost", id, kw, ("current",))


# ------------------------------------------------------------------------------------------ writing pages and blog posts
def _title_free(tk, kind: str, space_id: Any, title: str, except_id: Any = None) -> None:
    """Two published pages (or blog posts) of a space cannot carry the same title."""
    spec = KINDS[kind]
    clash = tk.db.one(f'SELECT "{spec["pk"]}" AS id FROM "{spec["table"]}" WHERE space_id = :s AND LOWER(title) = LOWER(:t) AND status = \'current\' AND "{spec["pk"]}" != :x LIMIT 1',
                      {"s": space_id, "t": title, "x": except_id if except_id is not None else -1})
    if clash:
        raise conflict(f"Another {spec['label'].lower()} of this space is already titled '{title}'.", field="title", value=title, existing_id=_sid(clash["id"]))


def _title_in(value: Any, status: str) -> str | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        if status != "draft":
            raise validation_error("title is required unless the content is created as a draft.", field="title")
        return None
    return _text(value, "title", limit=255)


def _version_in(me: _Actor, version: Any) -> tuple[Any, bool]:
    version = version or {}
    if not isinstance(version, dict):
        raise validation_error("version must be an object.", field="version")
    if version.get("authorId") not in (None, "", me.id):
        raise validation_error("version.authorId must be the acting user: a version is always written in the acting user's name.", field="version.authorId", value=version.get("authorId"))
    return version.get("message"), bool(version.get("minorEdit"))


def create_page(tk, spaceId, **kw):
    """POST /pages."""
    me = _me(tk, "create_page")
    space = _space(me, spaceId, "spaceId", need="create", what="create pages")
    if space["status"] != "current":
        raise invalid_transition(f"Space {space['space_key']} is {space['status']}; nothing can be created in it.", status=space["status"])
    status = kw.get("status") or "current"
    title = _title_in(kw.get("title"), status)
    body = _body_in(kw.get("body"), required=False)
    # The parent may be any record of the content tree (a page, a folder, ...), found as for the other tree tools.
    found = _tree_parent(me, int(space["space_id"]), kw.get("parentId"))
    parent_kind, parent = found if found else ("page", None)
    parent_id = parent[KINDS[parent_kind]["pk"]] if parent else None
    if title is not None and status == "current":
        _title_free(tk, "page", space["space_id"], title)
    page_id = tk.ctx.ids.next_int("content_pages.content_id", table="content_pages", column="content_id")
    now = _now(tk)
    position = tk.db.scalar("SELECT COALESCE(MAX(position), 0) + 1 FROM content_pages WHERE space_id = :s AND COALESCE(parent_content_id, 0) = :p AND LOWER(COALESCE(parent_type, 'page')) = :t",
                            {"s": space["space_id"], "p": parent_id or 0, "t": parent_kind})
    tk.db.insert("content_pages", {
        "content_id": page_id, "space_id": space["space_id"], "parent_content_id": parent_id, "parent_type": parent_kind, "title": title or "",
        "status": status, "current_version": 1, "position": position, "subtype": kw.get("subtype") or "page", "created_by": me.id, "owner_id": me.id, "last_owner_id": None,
        "created_at": now, "updated_at": now, "classification_level_id": None,
    })
    _add_version(tk, "page", page_id, 1, me.id, None, False)
    if body:
        _store_body(tk, "page", page_id, 1, body)
    row = _get(tk, "page", page_id)
    out = _doc_out(me, "page", row, body[0] if body else None)
    out["isFavoritedByCurrentUser"] = False
    out["_links"]["base"] = BASE
    return out


def create_blog_post(tk, spaceId, **kw):
    """POST /blogposts."""
    me = _me(tk, "create_blog_post")
    space = _space(me, spaceId, "spaceId", need="create", what="create blog posts")
    if space["status"] != "current":
        raise invalid_transition(f"Space {space['space_key']} is {space['status']}; nothing can be created in it.", status=space["status"])
    status = kw.get("status") or "current"
    title = _title_in(kw.get("title"), status)
    body = _body_in(kw.get("body"), required=False)
    now = tk.ctx.now()
    created = _moment(kw["createdAt"], "createdAt") if kw.get("createdAt") else now
    if created > now:
        raise validation_error("createdAt cannot lie in the future.", field="createdAt", value=kw.get("createdAt"))
    if title is not None and status == "current":
        _title_free(tk, "blogpost", space["space_id"], title)
    blog_id = tk.ctx.ids.next_int("content_blogposts.blog_id", table="content_blogposts", column="blog_id")
    tk.db.insert("content_blogposts", {
        "blog_id": blog_id, "space_id": space["space_id"], "title": title or "", "status": status, "current_version": 1, "author_id": me.id, "created_by": me.id,
        "classification_level_id": None, "is_favorited_by_current_user": 0, "private": 0, "created_at": _stored(created), "updated_at": _stored(now), "deleted_at": None,
    })
    _add_version(tk, "blogpost", blog_id, 1, me.id, None, False)
    if body:
        _store_body(tk, "blogpost", blog_id, 1, body)
    out = _doc_out(me, "blogpost", _get(tk, "blogpost", blog_id), body[0] if body else None)
    out["_links"]["base"] = BASE
    return out


def _next_status(kind: str, row: dict[str, Any], wanted: Any) -> str:
    """The status after an update: publish a draft, archive / unarchive, take out of the trash - nothing else."""
    current = row["status"]
    target = str(wanted) if wanted else current
    label = f"{KINDS[kind]['label']} {row[KINDS[kind]['pk']]}"
    allowed = {"draft": {"draft", "current"}, "current": {"current", "archived"}, "archived": {"current"}, "trashed": {"current"}}.get(current, set())
    if kind == "blogpost":
        allowed.discard("archived")
    if target not in allowed:
        if target == current:
            how = {"archived": "set status to 'current' to take it out of the archive", "trashed": "set status to 'current' to restore it from the trash"}.get(current, "it is read-only")
            raise invalid_transition(f"{label} is {current} and cannot be changed; {how}.", status=current)
        raise invalid_transition(f"{label} is {current} and cannot become {target}.", status=current, requested=target, allowed=sorted(allowed))
    return target


def _update_doc(tk, tool: str, kind: str, key: Any, kw: dict[str, Any]) -> dict[str, Any]:
    me = _me(tk, tool)
    row = _open(me, kind, key, need="update", what="update")
    spec = KINDS[kind]
    ident = row[spec["pk"]]
    status = _next_status(kind, row, kw.get("status"))
    message, minor = _version_in(me, kw.get("version"))
    body = _body_in(kw.get("body"), required=False, allowed=("storage", "atlas_doc_format") if kind == "page" else ("storage",))
    if kw.get("spaceId") is not None and _int(kw["spaceId"], "spaceId") != int(row["space_id"]):
        raise validation_error("spaceId must be the space the content is in; moving content to another space is not part of this operation.", field="spaceId", value=kw["spaceId"])
    title = row["title"]
    if kw.get("title") is not None:
        title = _text(kw["title"], "title", limit=255)
    if status == "current" and not title:
        raise validation_error("title is required to publish.", field="title")
    if title == row["title"] and status == row["status"] and body is None:
        raise validation_error("Nothing to update: give a new title, status or body.", field="title")
    if status == "current" and (title != row["title"] or row["status"] != "current"):
        _title_free(tk, kind, row["space_id"], title, ident)
    number = int(row[spec["version"]] or 0) + 1
    _add_version(tk, kind, ident, number, me.id, message, minor)
    if body:
        _store_body(tk, kind, ident, number, body)
    else:
        _carry_body(tk, kind, row, number)
    changes = {"title": title, "status": status, spec["version"]: number, "updated_at": _now(tk)}
    if row["status"] == "trashed":
        changes["deleted_at"] = None
    tk.db.update(spec["table"], changes, {spec["pk"]: ident})
    fresh = _get(tk, kind, ident)
    out = _doc_out(me, kind, fresh, body[0] if body else None)
    if kind == "page":
        out["isFavoritedByCurrentUser"] = _favorite(me, kind, fresh)
    out["_links"]["base"] = BASE
    return out


def update_page(tk, id, **kw):
    """PUT /pages/{id}: a new version; the version number is counted on by the environment."""
    return _update_doc(tk, "update_page", "page", id, kw)


def update_blog_post(tk, id, **kw):
    """PUT /blogposts/{id}: a new version; the version number is counted on by the environment."""
    return _update_doc(tk, "update_blog_post", "blogpost", id, kw)


def update_page_title(tk, id, status, title, **kw):
    """PUT /pages/{id}/title: only the title changes; ``status`` must be the page's own status."""
    me = _me(tk, "update_page_title")
    row = _open(me, "page", id, need="update", what="update")
    if status not in ("current", "draft"):
        raise validation_error("status must be 'current' or 'draft': the status the page has.", field="status", value=status)
    if row["status"] not in ("current", "draft"):
        _writable("page", row)
    if status != row["status"]:
        raise validation_error(f"status must be the page's own status, which is '{row['status']}'.", field="status", value=status, page_status=row["status"])
    title = _text(title, "title", limit=255)
    if title == row["title"]:
        raise validation_error("The page already has this title.", field="title", value=title)
    if status == "current":
        _title_free(tk, "page", row["space_id"], title, row["content_id"])
    number = int(row["current_version"] or 0) + 1
    _add_version(tk, "page", row["content_id"], number, me.id, None, False)
    _carry_body(tk, "page", row, number)
    tk.db.update("content_pages", {"title": title, "current_version": number, "updated_at": _now(tk)}, {"content_id": row["content_id"]})
    fresh = _get(tk, "page", row["content_id"])
    out = _doc_out(me, "page", fresh)
    out["isFavoritedByCurrentUser"] = _favorite(me, "page", fresh)
    out["_links"]["base"] = BASE
    return out


def _trash(tk, tool: str, kind: str, key: Any, *, purge: Any = False, draft: Any = False, field: str = "id") -> dict[str, Any]:
    """The one way content leaves: current -> trashed -> deleted (purged); a draft is discarded straight away."""
    me = _me(tk, tool)
    spec = KINDS[kind]
    row = _open(me, kind, key, field)
    ident = row[spec["pk"]]
    label = f"{spec['label']} {ident}"
    status = row.get("status")
    if purge and draft:
        raise validation_error("purge and draft cannot be combined: purge removes trashed content, draft discards a draft.", field="purge")
    now = _now(tk)
    changes: dict[str, Any] = {"deleted_at": now}
    if tk.table(spec["table"]).has("updated_at"):
        changes["updated_at"] = now
    if draft:
        if status != "draft":
            raise invalid_transition(f"{label} is {status}, not a draft; leave 'draft' out to move it to the trash.", status=status)
        if not (me.mine(row) or _allowed(me, kind, row, "delete")):
            raise permission_denied(f"You are not allowed to discard {label.lower()}.", id=str(ident))
        tk.db.update(spec["table"], {**changes, "status": "deleted"}, {spec["pk"]: ident})
        return _done(f"Draft {label.lower()} was discarded for good; drafts do not go to the trash.", id=_sid(ident), status="deleted")
    if purge:
        if status != "trashed":
            raise invalid_transition(f"{label} is {status}; only content in the trash can be purged. Delete it first.", status=status)
        if not _allowed(me, kind, row, "administer"):
            raise permission_denied(f"Purging {label.lower()} needs the 'administer' permission in its space.", required_permission="administer", id=str(ident))
        tk.db.update(spec["table"], {**changes, "status": "deleted"}, {spec["pk"]: ident})
        return _done(f"{label} was purged from the trash for good.", id=_sid(ident), status="deleted")
    if status == "trashed":
        raise invalid_transition(f"{label} is already in the trash." + (" Use purge=true to delete it for good." if "purge" in _PURGEABLE.get(kind, ()) else ""), status=status)
    if status == "draft":
        hint = " Use draft=true to discard a draft." if kind in ("page", "blogpost") else ""
        if kind in ("page", "blogpost"):
            raise invalid_transition(f"{label} is a draft; drafts are not moved to the trash.{hint}", status=status)
    if status not in spec["trash_from"] and status != "draft":
        raise invalid_transition(f"{label} is {status} and cannot be moved to the trash.", status=status)
    if not _allowed(me, kind, row, "delete"):
        raise permission_denied(f"You are not allowed to delete {label.lower()}: it needs the 'delete' permission in its space, and no restriction on the content may leave you out.",
                                required_permission="delete", id=str(ident))
    tk.db.update(spec["table"], {**changes, "status": "trashed"}, {spec["pk"]: ident})
    return _done(f"{label} was moved to the trash.", id=_sid(ident), status="trashed")


_PURGEABLE = {"page": ("purge",), "blogpost": ("purge",), "custom-content": ("purge",)}


def delete_page(tk, id, **kw):
    return _trash(tk, "delete_page", "page", id, purge=kw.get("purge"), draft=kw.get("draft"))


def delete_blog_post(tk, id, **kw):
    return _trash(tk, "delete_blog_post", "blogpost", id, purge=kw.get("purge"), draft=kw.get("draft"))


# ------------------------------------------------------------------------------------------ versions of content
def _versions_tool(tk, tool: str, kind: str, key: Any, kw: dict[str, Any]) -> dict[str, Any]:
    me = _me(tk, tool)
    row = _open(me, kind, key)
    versions = _version_rows(tk, kind, row)
    if str(kw.get("sort") or "-modified-date") == "-modified-date":
        versions = list(reversed(versions))
    ident = row[KINDS[kind]["pk"]]

    def render(version: dict[str, Any]) -> dict[str, Any]:
        out = _version_obj(version)
        if kw.get("body-format"):
            _body_out(out, _bodies(tk, kind, row, version["number"]), kw["body-format"])
        return out

    shown = {name: value for name, value in kw.items() if name not in ("custom-content-id",)}
    return _paged(tool, {"id": str(ident), **shown}, versions, f"/{KINDS[kind]['api']}/{ident}/versions", render=render)


def _version_tool(tk, tool: str, kind: str, key: Any, number: Any) -> dict[str, Any]:
    me = _me(tk, tool)
    row = _open(me, kind, key)
    version = _pick_version(tk, kind, row, number, "version-number")
    out = _version_obj(version)
    out["contentTypeModified"] = version["contentTypeModified"]
    out["collaborators"] = version["collaborators"]
    out["prevVersion"] = max((item["number"] for item in _version_rows(tk, kind, row) if item["number"] < version["number"]), default=None)
    out["nextVersion"] = min((item["number"] for item in _version_rows(tk, kind, row) if item["number"] > version["number"]), default=None)
    return out


def get_page_versions(tk, id, **kw):
    return _versions_tool(tk, "get_page_versions", "page", id, kw)


def get_blog_post_versions(tk, id, **kw):
    return _versions_tool(tk, "get_blog_post_versions", "blogpost", id, kw)


def get_footer_comment_versions(tk, id, **kw):
    return _versions_tool(tk, "get_footer_comment_versions", "footer-comment", id, kw)


def get_inline_comment_versions(tk, id, **kw):
    return _versions_tool(tk, "get_inline_comment_versions", "inline-comment", id, kw)


def get_attachment_versions(tk, id, **kw):
    return _versions_tool(tk, "get_attachment_versions", "attachment", id, kw)


def get_custom_content_versions(tk, **kw):
    return _versions_tool(tk, "get_custom_content_versions", "custom-content", kw.get("custom-content-id"), kw)


def get_version_details_for_page_version(tk, **kw):
    return _version_tool(tk, "get_version_details_for_page_version", "page", kw.get("page-id"), kw.get("version-number"))


def get_version_details_for_blog_post_version(tk, **kw):
    return _version_tool(tk, "get_version_details_for_blog_post_version", "blogpost", kw.get("blogpost-id"), kw.get("version-number"))


def get_version_details_for_footer_comment_version(tk, id, **kw):
    return _version_tool(tk, "get_version_details_for_footer_comment_version", "footer-comment", id, kw.get("version-number"))


def get_version_details_for_inline_comment_version(tk, id, **kw):
    return _version_tool(tk, "get_version_details_for_inline_comment_version", "inline-comment", id, kw.get("version-number"))


def get_version_details_for_attachment_version(tk, attachment_id, version_number, **kw):
    return _version_tool(tk, "get_version_details_for_attachment_version", "attachment", attachment_id, version_number)


def get_version_details_for_custom_content_version(tk, **kw):
    return _version_tool(tk, "get_version_details_for_custom_content_version", "custom-content", kw.get("custom-content-id"), kw.get("version-number"))


# ======================================================================================================
# Comments
# ======================================================================================================
_COMMENT_HOLDERS = (("pageId", "page_id", "page"), ("blogPostId", "blog_post_id", "blogpost"), ("attachmentId", "attachment_id", "attachment"), ("customContentId", "custom_content_id", "custom-content"))


def _comment_out(me: _Actor, kind: str, row: dict[str, Any], body_format: Any = None, *, version: Any = None, with_version: bool = True) -> dict[str, Any]:
    out: dict[str, Any] = {"id": _sid(row["comment_id"]), "status": row["status"]}
    for name, column, _holder in _COMMENT_HOLDERS:
        if column in row:
            out[name] = _sid(row[column])
    out["parentCommentId"] = _sid(row["parent_comment_id"])
    out["authorId"] = row["created_by"]
    out["createdAt"] = _ts(row["created_at"])
    if with_version:
        out["version"] = _current_version(me.tk, kind, row, version)
    if body_format is not None:
        _body_out(out, _bodies(me.tk, kind, row, version), body_format)
    else:
        out["body"] = {}
    if kind == "inline-comment":
        out["resolutionStatus"] = str(row["resolution_status"] or "open").lower()
        out["resolutionLastModifierId"] = row["last_modifier_id"]
        out["resolutionLastModifiedAt"] = _ts(row["last_modified_at"])
        out["properties"] = {"inlineMarkerRef": row["inline_marker_ref"], "inlineOriginalSelection": row["inline_original_selection"], "textSelection": row["text_selection"],
                             "textSelectionMatchCount": row["text_selection_match_count"], "textSelectionMatchIndex": row["text_selection_match_index"]}
    holder = _container(me.tk, kind, row)
    link = None
    if holder and holder[0] in ("page", "blogpost"):
        parent = _get(me.tk, holder[0], holder[1])
        base = _webui(me, holder[0], parent) if parent else None
        link = f"{base}?focusedCommentId={row['comment_id']}" if base else None
    out["_links"] = {"webui": link}
    return out


def _comment_list(me: _Actor, tool: str, kind: str, kw: dict[str, Any], rows: list[dict[str, Any]], path: str) -> dict[str, Any]:
    statuses = set(kw.get("status") or ("current",))
    rows = [row for row in rows if row["status"] in statuses and _sees(me, kind, row)]
    if kw.get("resolution-status"):
        wanted = {str(item).lower() for item in kw["resolution-status"]}
        rows = [row for row in rows if str(row.get("resolution_status") or "open").lower() in wanted]
    rows = _sorted(rows, kw.get("sort"), {"id": "comment_id", "created-date": "created_at", "modified-date": "updated_at"}, "created-date")
    return _paged(tool, kw, rows, path, render=lambda row: _comment_out(me, kind, row, kw.get("body-format")))


def _comments_on(tk, tool: str, kind: str, holder: str, key: Any, kw: dict[str, Any]) -> dict[str, Any]:
    """The root comments of one page, blog post, attachment or custom content."""
    me = _me(tk, tool)
    parent = _open(me, holder, key)
    ident = parent[KINDS[holder]["pk"]]
    if kw.get("version") is not None:
        _pick_version(tk, holder, parent, kw["version"])
    column = next(column for _name, column, name in _COMMENT_HOLDERS if name == holder)
    rows = tk.db.query(f'SELECT * FROM "{KINDS[kind]["table"]}" WHERE "{column}" = :k AND parent_comment_id IS NULL', {"k": ident})
    return _comment_list(me, tool, kind, {"id": str(ident), **kw}, rows, f"/{KINDS[holder]['api']}/{ident}/{KINDS[kind]['api']}")


def get_footer_comments_for_page(tk, id, **kw):
    return _comments_on(tk, "get_footer_comments_for_page", "footer-comment", "page", id, kw)


def get_inline_comments_for_page(tk, id, **kw):
    return _comments_on(tk, "get_inline_comments_for_page", "inline-comment", "page", id, kw)


def get_footer_comments_for_blog_post(tk, id, **kw):
    return _comments_on(tk, "get_footer_comments_for_blog_post", "footer-comment", "blogpost", id, kw)


def get_inline_comments_for_blog_post(tk, id, **kw):
    return _comments_on(tk, "get_inline_comments_for_blog_post", "inline-comment", "blogpost", id, kw)


def get_attachment_comments(tk, id, **kw):
    """The comments are kept per attachment, not per version of it; ``version`` only has to exist."""
    return _comments_on(tk, "get_attachment_comments", "footer-comment", "attachment", id, kw)


def get_custom_content_comments(tk, id, **kw):
    return _comments_on(tk, "get_custom_content_comments", "footer-comment", "custom-content", id, kw)


def get_footer_comments(tk, **kw):
    me = _me(tk, "get_footer_comments")
    return _comment_list(me, "get_footer_comments", "footer-comment", kw, tk.db.query("SELECT * FROM footer_comments"), "/footer-comments")


def get_inline_comments(tk, **kw):
    me = _me(tk, "get_inline_comments")
    return _comment_list(me, "get_inline_comments", "inline-comment", kw, tk.db.query("SELECT * FROM inline_comments"), "/inline-comments")


def _replies(tk, tool: str, kind: str, key: Any, kw: dict[str, Any]) -> dict[str, Any]:
    me = _me(tk, tool)
    parent = _open(me, kind, key)
    rows = tk.db.query(f'SELECT * FROM "{KINDS[kind]["table"]}" WHERE parent_comment_id = :k', {"k": parent["comment_id"]})
    return _comment_list(me, tool, kind, {"id": str(key), **kw}, rows, f"/{KINDS[kind]['api']}/{parent['comment_id']}/children")


def get_children_footer_comments(tk, id, **kw):
    return _replies(tk, "get_children_footer_comments", "footer-comment", id, kw)


def get_children_inline_comments(tk, id, **kw):
    return _replies(tk, "get_children_inline_comments", "inline-comment", id, kw)


def _comment_single(tk, tool: str, kind: str, key: Any, kw: dict[str, Any]) -> dict[str, Any]:
    me = _me(tk, tool)
    row = _open(me, kind, key, "comment_id")
    if kw.get("version") is not None:
        _pick_version(tk, kind, row, kw["version"])
    out = _comment_out(me, kind, row, kw.get("body-format"), version=kw.get("version"), with_version=kw.get("include-version", True) is not False)
    if kw.get("include-properties"):
        found = _inline([_property_out(item) for item in _properties(tk, kind, row["comment_id"])])
        out["properties"] = {**out["properties"], **found} if kind == "inline-comment" else found
    if kw.get("include-operations"):
        out["operations"] = _inline(_operations(me, kind, row))
    if kw.get("include-likes"):
        likers = _likers(tk, kind, row["comment_id"])
        out["likes"] = {"count": len(likers), **_inline([{"accountId": user} for user in likers])}
    if kw.get("include-versions"):
        out["versions"] = _inline([_version_obj(item) for item in reversed(_version_rows(tk, kind, row))])
    out["_links"]["base"] = BASE
    return out


def get_footer_comment_by_id(tk, comment_id, **kw):
    return _comment_single(tk, "get_footer_comment_by_id", "footer-comment", comment_id, kw)


def get_inline_comment_by_id(tk, comment_id, **kw):
    return _comment_single(tk, "get_inline_comment_by_id", "inline-comment", comment_id, kw)


def _comment_target(me: _Actor, kind: str, kw: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Where a new comment goes: the columns of its container and, for a reply, the comment it answers."""
    names = [name for name, _column, _holder in _COMMENT_HOLDERS if kind == "footer-comment" or name in ("pageId", "blogPostId")] + ["parentCommentId"]
    given = [name for name in names if kw.get(name) is not None]
    if len(given) != 1:
        raise validation_error(f"Give exactly one of: {', '.join(names)}.", field=given[1] if len(given) > 1 else names[0], given=given)
    name = given[0]
    columns = {column: None for _name, column, _holder in _COMMENT_HOLDERS if column in me.tk.table(KINDS[kind]["table"]).columns}
    if name == "parentCommentId":
        parent = _open(me, kind, kw[name], "parentCommentId")
        if parent["status"] != "current":
            raise invalid_transition(f"{KINDS[kind]['label']} {parent['comment_id']} is {parent['status']}; only a current comment can be answered.", status=parent["status"])
        for column in columns:
            columns[column] = parent[column]
        holder = _container(me.tk, kind, parent)
    else:
        column, holder_kind = next((column, holder) for item, column, holder in _COMMENT_HOLDERS if item == name)
        target = _open(me, holder_kind, kw[name], name)
        columns[column] = target[KINDS[holder_kind]["pk"]]
        holder = (holder_kind, int(target[KINDS[holder_kind]["pk"]]))
        parent = None
    if holder is not None:
        on = _get(me.tk, holder[0], holder[1])
        if on is None or on.get("status") not in ("current", "draft"):
            state = on.get("status") if on else "missing"
            raise invalid_transition(f"{KINDS[holder[0]]['label']} {holder[1]} is {state}; comments can only be added to current content.", status=state)
        space_id = _space_id(me, holder[0], on)
        if not me.can(space_id, "comment", kind) or (holder[0] == "page" and not me.page_allows(holder[1], "comment")):
            raise permission_denied("You are not allowed to comment here: it needs the permission to add comments in the space, and no restriction on the page may leave you out.",
                                    required_permission="comment", space_id=_sid(space_id))
    return columns, parent


def _new_comment(tk, me: _Actor, kind: str, columns: dict[str, Any], parent: dict[str, Any] | None, body: tuple[str, str], extra: dict[str, Any]) -> dict[str, Any]:
    table = KINDS[kind]["table"]
    comment_id = tk.ctx.ids.next_int(f"{table}.comment_id", table=table, column="comment_id")
    now = _now(tk)
    tk.db.insert(table, {"comment_id": comment_id, **columns, "parent_comment_id": parent["comment_id"] if parent else None, "status": "current", "current_version": 1,
                         "created_by": me.id, "created_at": now, "updated_at": now, "deleted_at": None, **extra})
    _add_version(tk, kind, comment_id, 1, me.id, None, False, _store_body(tk, kind, comment_id, 1, body))
    out = _comment_out(me, kind, _get(tk, kind, comment_id), body[0])
    out["_links"]["base"] = BASE
    return out


def create_footer_comment(tk, body, **kw):
    """POST /footer-comments."""
    me = _me(tk, "create_footer_comment")
    text = _body_in(body)
    columns, parent = _comment_target(me, "footer-comment", kw)
    return _new_comment(tk, me, "footer-comment", columns, parent, text, {})


def create_inline_comment(tk, body, inlineCommentProperties, **kw):
    """POST /inline-comments. A reply hangs on the highlighted text of the comment it answers."""
    me = _me(tk, "create_inline_comment")
    text = _body_in(body)
    columns, parent = _comment_target(me, "inline-comment", kw)
    extra: dict[str, Any] = {"resolution_status": "OPEN", "last_modifier_id": None, "last_modified_at": None, "text_selection": None, "text_selection_match_count": None,
                             "text_selection_match_index": None, "inline_marker_ref": None, "inline_original_selection": None}
    if parent is None:
        if not isinstance(inlineCommentProperties, dict):
            raise validation_error("inlineCommentProperties must be an object with textSelection.", field="inlineCommentProperties")
        selection = _text(inlineCommentProperties.get("textSelection"), "inlineCommentProperties.textSelection", limit=2000)
        count = inlineCommentProperties.get("textSelectionMatchCount")
        index = inlineCommentProperties.get("textSelectionMatchIndex")
        if count is None:
            holder = ("page", columns["page_id"]) if columns.get("page_id") is not None else ("blogpost", columns["blog_post_id"])
            stored = _bodies(tk, holder[0], _get(tk, holder[0], holder[1]))
            count = max((value.count(selection) for value in stored.values()), default=0)
            if count == 0:
                raise validation_error("textSelection does not occur in the stored body of the content; give textSelectionMatchCount if the text is there in another form.",
                                       field="inlineCommentProperties.textSelection", value=selection)
        if int(count) < 1:
            raise validation_error("textSelectionMatchCount must be at least 1.", field="inlineCommentProperties.textSelectionMatchCount", value=count)
        index = 0 if index is None else int(index)
        if index < 0 or index >= int(count):
            raise validation_error("textSelectionMatchIndex must be between 0 and textSelectionMatchCount - 1.", field="inlineCommentProperties.textSelectionMatchIndex", value=index, match_count=int(count))
        extra.update({"text_selection": selection, "text_selection_match_count": int(count), "text_selection_match_index": index, "inline_original_selection": selection,
                      "inline_marker_ref": tk.ctx.ids.next("inline_comments.inline_marker_ref", prefix="marker-", table="inline_comments", column="inline_marker_ref")})
    return _new_comment(tk, me, "inline-comment", columns, parent, text, extra)


def _update_comment(tk, tool: str, kind: str, key: Any, kw: dict[str, Any]) -> dict[str, Any]:
    me = _me(tk, tool)
    row = _open(me, kind, key, "comment_id")
    label = f"{KINDS[kind]['label']} {row['comment_id']}"
    if row["status"] not in ("current", "draft"):
        raise invalid_transition(f"{label} is {row['status']} and cannot be changed.", status=row["status"])
    body = _body_in(kw.get("body"))
    version = kw.get("version") or {}
    current = int(row["current_version"] or 0)
    stored = _bodies(tk, kind, row)
    same_text = stored.get(body[0]) == body[1]
    resolving = kind == "inline-comment" and kw.get("resolved") is not None
    space_id = _space_id(me, kind, row)
    if not _allowed(me, kind, row, "update") and not (resolving and same_text and me.can(space_id, "comment", kind)):
        raise permission_denied(f"Only the author of {label.lower()} (or an administrator of its space) may change its text; anybody who may comment may resolve or reopen an inline comment "
                                "by sending its text unchanged.", id=str(row["comment_id"]), author_id=row["created_by"])
    if version.get("number") is None or int(version["number"]) != current + 1:
        raise conflict(f"version.number must be {current + 1} (the current version of {label.lower()} is {current}).", field="version.number", current_version=current, expected=current + 1)
    now = _now(tk)
    changes: dict[str, Any] = {"current_version": current + 1, "updated_at": now}
    if resolving:
        was = str(row["resolution_status"] or "OPEN").upper()
        target = "RESOLVED" if kw["resolved"] else ("REOPENED" if was == "RESOLVED" else was)
        if target != was:
            changes.update({"resolution_status": target, "last_modifier_id": me.id, "last_modified_at": now})
    _add_version(tk, kind, row["comment_id"], current + 1, me.id, version.get("message"), False, _store_body(tk, kind, row["comment_id"], current + 1, body))
    tk.db.update(KINDS[kind]["table"], changes, {"comment_id": row["comment_id"]})
    out = _comment_out(me, kind, _get(tk, kind, row["comment_id"]), body[0])
    out["_links"]["base"] = BASE
    return out


def update_footer_comment(tk, comment_id, **kw):
    return _update_comment(tk, "update_footer_comment", "footer-comment", comment_id, kw)


def update_inline_comment(tk, comment_id, **kw):
    return _update_comment(tk, "update_inline_comment", "inline-comment", comment_id, kw)


def _delete_comment(tk, tool: str, kind: str, key: Any) -> dict[str, Any]:
    """Permanent: the comment and every answer below it get the status ``deleted`` and no tool finds them again."""
    me = _me(tk, tool)
    row = _open(me, kind, key, "comment_id")
    if not _allowed(me, kind, row, "delete"):
        raise permission_denied(f"Only the author of {KINDS[kind]['label'].lower()} {row['comment_id']} or somebody who may delete comments in its space may delete it.",
                                id=str(row["comment_id"]), author_id=row["created_by"])
    table = KINDS[kind]["table"]
    doomed, level = [int(row["comment_id"])], [int(row["comment_id"])]
    while level:
        level = [int(item["comment_id"]) for item in _rows_in(tk, f'SELECT comment_id FROM "{table}" WHERE parent_comment_id IN {{in}} AND status != \'deleted\'', level) if int(item["comment_id"]) not in doomed]
        doomed.extend(level)
    now = _now(tk)
    for comment_id in doomed:
        tk.db.update(table, {"status": "deleted", "deleted_at": now, "updated_at": now}, {"comment_id": comment_id})
    return _done(f"{KINDS[kind]['label']} {row['comment_id']} was deleted for good" + (f", with {len(doomed) - 1} answer(s) below it." if len(doomed) > 1 else "."),
                 id=_sid(row["comment_id"]), deletedCommentIds=[_sid(item) for item in doomed])


def delete_footer_comment(tk, comment_id, **kw):
    return _delete_comment(tk, "delete_footer_comment", "footer-comment", comment_id)


def delete_inline_comment(tk, comment_id, **kw):
    return _delete_comment(tk, "delete_inline_comment", "inline-comment", comment_id)


# ======================================================================================================
# Attachments
# ======================================================================================================
def _attachment_out(me: _Actor, row: dict[str, Any], *, version: Any = None, with_version: bool = True) -> dict[str, Any]:
    holder = _container(me.tk, "attachment", row)
    number = version if version is not None else row["current_version"]
    download = f"/download/attachments/{holder[1]}/{row['filename']}?version={number}" if holder else None
    out: dict[str, Any] = {
        "id": _sid(row["attachment_id"]), "status": row["status"], "title": row["title"], "createdAt": _ts(row["created_at"]), "authorId": row["created_by"],
        "pageId": _sid(row["page_id"]), "blogPostId": _sid(row["blog_id"]), "customContentId": _sid(row["custom_content_id"]),
        "mediaType": row["media_type"], "fileSize": row["size_bytes"], "fileName": row["filename"], "downloadLink": download,
    }
    if with_version:
        out["version"] = _current_version(me.tk, "attachment", row, version)
    out["_links"] = {"download": download}
    return out


def _attachment_modified(tk, row: dict[str, Any]) -> Any:
    return tk.db.scalar("SELECT MAX(uploaded_at) FROM attachment_versions WHERE attachment_id = :a", {"a": row["attachment_id"]}) or row["created_at"]


def _attachment_list(me: _Actor, tool: str, kw: dict[str, Any], rows: list[dict[str, Any]], path: str) -> dict[str, Any]:
    statuses = set(kw.get("status") or ("current", "archived"))
    rows = [row for row in rows if row["status"] in statuses and _sees(me, "attachment", row)]
    if kw.get("mediaType"):
        rows = [row for row in rows if str(row["media_type"] or "").lower() == str(kw["mediaType"]).lower()]
    if kw.get("filename"):
        rows = [row for row in rows if str(row["filename"] or "").lower() == str(kw["filename"]).lower()]
    rows = _sorted(rows, kw.get("sort"), {"id": "attachment_id", "created-date": "created_at", "modified-date": lambda row: _attachment_modified(me.tk, row)}, "created-date")
    return _paged(tool, kw, rows, path, default=50, render=lambda row: _attachment_out(me, row))


def get_attachments(tk, **kw):
    me = _me(tk, "get_attachments")
    return _attachment_list(me, "get_attachments", kw, tk.db.query("SELECT * FROM attachments"), "/attachments")


def _attachments_on(tk, tool: str, holder: str, column: str, key: Any, kw: dict[str, Any]) -> dict[str, Any]:
    me = _me(tk, tool)
    parent = _open(me, holder, key)
    ident = parent[KINDS[holder]["pk"]]
    return _attachment_list(me, tool, {"id": str(ident), **kw}, tk.db.query(f'SELECT * FROM attachments WHERE "{column}" = :k', {"k": ident}), f"/{KINDS[holder]['api']}/{ident}/attachments")


def get_attachments_for_page(tk, id, **kw):
    return _attachments_on(tk, "get_attachments_for_page", "page", "page_id", id, kw)


def get_attachments_for_blog_post(tk, id, **kw):
    return _attachments_on(tk, "get_attachments_for_blog_post", "blogpost", "blog_id", id, kw)


def get_attachments_for_custom_content(tk, id, **kw):
    return _attachments_on(tk, "get_attachments_for_custom_content", "custom-content", "custom_content_id", id, kw)


def get_attachments_for_label(tk, id, **kw):
    me = _me(tk, "get_attachments_for_label")
    label = _label(tk, id)
    rows = tk.db.query("SELECT a.* FROM attachment_labels x JOIN attachments a ON a.attachment_id = x.attachment_id WHERE x.label_id = :l", {"l": label["label_id"]})
    return _attachment_list(me, "get_attachments_for_label", {"id": str(id), **kw}, rows, f"/labels/{label['label_id']}/attachments")


def get_attachment_by_id(tk, attachment_id, **kw):
    me = _me(tk, "get_attachment_by_id")
    row = _open(me, "attachment", attachment_id, "attachment_id")
    if kw.get("version") is not None:
        _pick_version(tk, "attachment", row, kw["version"])
    out = _attachment_out(me, row, version=kw.get("version"), with_version=kw.get("include_version", True) is not False)
    ident = row["attachment_id"]
    if kw.get("include_labels"):
        out["labels"] = _inline([_label_out(label) for label in _labels_of(tk, "attachment", ident)])
    if kw.get("include_properties"):
        out["properties"] = _inline([_property_out(item) for item in _properties(tk, "attachment", ident)])
    if kw.get("include_operations"):
        out["operations"] = _inline(_operations(me, "attachment", row))
    if kw.get("include_versions"):
        out["versions"] = _inline([_version_obj(item) for item in reversed(_version_rows(tk, "attachment", row))])
    if kw.get("include_collaborators"):
        out["collaborators"] = _inline(_collaborators(tk, "attachment", row))
    out["_links"]["base"] = BASE
    return out


def delete_attachment(tk, attachment_id, **kw):
    """DELETE /attachments/{id}: to the trash. The file itself is not part of the data, so nothing else is removed."""
    return _trash(tk, "delete_attachment", "attachment", attachment_id, field="attachment_id")


# ======================================================================================================
# Whiteboards, databases, folders and Smart Links
# ======================================================================================================
def _node_out(me: _Actor, kind: str, row: dict[str, Any]) -> dict[str, Any]:
    spec = KINDS[kind]
    id_column, type_column = spec["parent"]
    out: dict[str, Any] = {
        "id": _sid(row[spec["pk"]]), "type": kind, "status": row["status"], "title": row["title"],
        "parentId": _sid(row[id_column]), "parentType": row[type_column] if row[id_column] is not None else None, "position": row["position"],
        "authorId": row["author_id"], "ownerId": row["owner_id"], "createdAt": _ts(row["created_at"]), "spaceId": _sid(row["space_id"]),
        "version": _current_version(me.tk, kind, row),
    }
    if kind == "embed":
        out["embedUrl"] = row["embed_url"]
    if kind == "whiteboard":
        out["templateKey"] = row["template_key"]
        out["locale"] = row["locale"]
    if kind in ("whiteboard", "database"):
        out["private"] = bool(row.get("is_private"))
    out["_links"] = {"webui": _webui(me, kind, row)}
    return out


def _node_single(tk, tool: str, kind: str, key: Any, kw: dict[str, Any], field: str = "id") -> dict[str, Any]:
    me = _me(tk, tool)
    row = _open(me, kind, key, field)
    out = _node_out(me, kind, row)
    wants = {name.replace("-", "_"): value for name, value in kw.items()}
    ident = row[KINDS[kind]["pk"]]
    if wants.get("include_collaborators"):
        out["collaborators"] = _inline(_collaborators(tk, kind, row))
    if wants.get("include_direct_children"):
        out["directChildren"] = _inline([_child_out(*pair) for pair in _children(me, kind, int(ident))])
    if wants.get("include_operations"):
        out["operations"] = _inline(_operations(me, kind, row))
    if wants.get("include_properties"):
        out["properties"] = _inline([_property_out(item) for item in _properties(tk, kind, ident)])
    out["_links"]["base"] = BASE
    return out


def get_whiteboard_by_id(tk, whiteboard_id, **kw):
    return _node_single(tk, "get_whiteboard_by_id", "whiteboard", whiteboard_id, kw, "whiteboard_id")


def get_database_by_id(tk, id, **kw):
    return _node_single(tk, "get_database_by_id", "database", id, kw)


def get_folder_by_id(tk, id, **kw):
    return _node_single(tk, "get_folder_by_id", "folder", id, kw)


def get_smart_link_in_the_content_tree_by_id(tk, id, **kw):
    return _node_single(tk, "get_smart_link_in_the_content_tree_by_id", "embed", id, kw)


def _tree_parent(me: _Actor, space_id: int, parent_id: Any) -> tuple[str, dict[str, Any]] | None:
    """``parentId`` names no type and ids repeat across types, so the parent is the first visible, current record
    of the same space with that id, looked for in the order page, folder, whiteboard, database, Smart Link."""
    if parent_id is None:
        return None
    number = _int(parent_id, "parentId")
    elsewhere = False
    for kind in ("page", "folder", "whiteboard", "database", "embed"):
        row = _get(me.tk, kind, number)
        if row is None or not _sees(me, kind, row):
            continue
        if row.get("space_id") is None or int(row["space_id"]) != space_id or row.get("status") != "current":
            elsewhere = True
            continue
        return kind, row
    if elsewhere:
        raise validation_error("parentId must be current content of the same space.", field="parentId", value=parent_id)
    raise not_found("Parent content", str(parent_id), field="parentId")


def _create_node(tk, tool: str, kind: str, kw: dict[str, Any], values: dict[str, Any]) -> dict[str, Any]:
    me = _me(tk, tool)
    spec = KINDS[kind]
    space = _space(me, kw.get("spaceId"), "spaceId")
    if not me.can(space["space_id"], "create", kind):
        raise permission_denied(f"You do not have the 'create' permission in space {space['space_key']} ({space['name']}), which is needed to create a {spec['label'].lower()}.",
                                space_id=_sid(space["space_id"]), required_permission="create", your_permissions=me.space_ops(space["space_id"]))
    if space["status"] != "current":
        raise invalid_transition(f"Space {space['space_key']} is {space['status']}; nothing can be created in it.", status=space["status"])
    title = _text(kw.get("title"), "title", required=kind == "whiteboard", limit=255)
    parent = _tree_parent(me, int(space["space_id"]), kw.get("parentId"))
    id_column, type_column = spec["parent"]
    ident = tk.ctx.ids.next_int(f"{spec['table']}.{spec['pk']}", table=spec["table"], column=spec["pk"])
    now = _now(tk)
    if parent:
        siblings = len(_children(me, parent[0], int(parent[1][KINDS[parent[0]]["pk"]])))
    else:
        siblings = int(tk.db.scalar(f'SELECT COUNT(*) FROM "{spec["table"]}" WHERE space_id = :s AND "{id_column}" IS NULL', {"s": space["space_id"]}) or 0)
    row = {
        spec["pk"]: ident, "space_id": space["space_id"], "title": title or "", "status": "current", "position": siblings,
        id_column: parent[1][KINDS[parent[0]]["pk"]] if parent else None, type_column: parent[0] if parent else ("space" if kind == "whiteboard" else kind if kind == "folder" else "page"),
        "author_id": me.id, "owner_id": me.id, "created_at": now, "updated_at": now, "deleted_at": None, **values,
    }
    if spec["versions"]:
        row[spec["version"]] = 1
    else:
        row["version_number"] = 1
        row["version_message"] = None
        if kind == "database":
            row.update({"version_created_at": now, "version_author_id": me.id})
    tk.db.insert(spec["table"], row)
    if spec["versions"]:
        _add_version(tk, kind, ident, 1, me.id, None, False)
    out = _node_out(me, kind, _get(tk, kind, ident))
    out["_links"]["base"] = BASE
    return out


def create_whiteboard(tk, spaceId, title, **kw):
    """POST /whiteboards. A template key is recorded; no template content exists in the data, so the board starts empty."""
    out = _create_node(tk, "create_whiteboard", "whiteboard", {"spaceId": spaceId, "title": title, **kw},
                       {"template_key": kw.get("templateKey"), "locale": kw.get("locale"), "is_private": 1 if kw.get("private") else 0, "classification_level_id": None})
    if kw.get("templateKey"):
        out["note"] = "The template key is recorded on the whiteboard; no template content is stored in this environment, so the whiteboard starts empty."
    return out


def create_database(tk, spaceId, **kw):
    return _create_node(tk, "create_database", "database", {"spaceId": spaceId, **kw},
                        {"type": "database", "is_private": 1 if kw.get("private") else 0, "body_content": None, "body_format": None, "classification_level_id": None})


def create_folder(tk, spaceId, **kw):
    return _create_node(tk, "create_folder", "folder", {"spaceId": spaceId, **kw}, {})


def create_smart_link_in_the_content_tree(tk, spaceId, **kw):
    url = kw.get("embedUrl")
    if url is not None and not re.fullmatch(r"https?://[^\s/]+\.[^\s]+", str(url).strip()):
        raise validation_error("embedUrl must be an http(s) URL.", field="embedUrl", value=url)
    return _create_node(tk, "create_smart_link_in_the_content_tree", "embed", {"spaceId": spaceId, **kw}, {"embed_url": str(url).strip() if url else None})


def delete_whiteboard(tk, whiteboard_id, **kw):
    return _trash(tk, "delete_whiteboard", "whiteboard", whiteboard_id, field="whiteboard_id")


def delete_database(tk, id, **kw):
    return _trash(tk, "delete_database", "database", id)


def delete_smart_link_in_the_content_tree(tk, id, **kw):
    return _trash(tk, "delete_smart_link_in_the_content_tree", "embed", id)


def delete_folder(tk, id, **kw):
    """DELETE /folders/{id}: the folder and the folders below it go to the trash; other content in them stays."""
    me = _me(tk, "delete_folder")
    row = _open(me, "folder", id)
    below, level, seen = [], [int(row["folder_id"])], {int(row["folder_id"])}
    while level:
        found = _rows_in(tk, "SELECT folder_id FROM folders WHERE parent_id IN {in} AND LOWER(parent_type) = 'folder' AND status = 'current'", level)
        level = [int(item["folder_id"]) for item in found if int(item["folder_id"]) not in seen]
        seen.update(level)
        below.extend(level)
    out = _trash(tk, "delete_folder", "folder", id)
    now = _now(tk)
    for folder_id in below:
        tk.db.update("folders", {"status": "trashed", "deleted_at": now, "updated_at": now}, {"folder_id": folder_id})
    out["trashedChildFolderIds"] = [_sid(item) for item in below]
    if below:
        out["message"] = f"Folder {row['folder_id']} and {len(below)} folder(s) below it were moved to the trash."
    return out


# ======================================================================================================
# Custom content
# ======================================================================================================
def _custom_out(me: _Actor, row: dict[str, Any], body_format: Any = None, *, version: Any = None, with_version: bool = True) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": _sid(row["custom_content_id"]), "type": row["type"], "status": row["status"], "title": row["title"], "spaceId": _sid(row["space_id"]),
        "pageId": _sid(row["page_id"]), "blogPostId": _sid(row["blog_post_id"]), "customContentId": _sid(row["parent_custom_content_id"]),
        "authorId": row["author_id"], "createdAt": _ts(row["created_at"]),
    }
    if with_version:
        out["version"] = _current_version(me.tk, "custom-content", row, version)
    if body_format is not None:
        _body_out(out, _bodies(me.tk, "custom-content", row, version), body_format)
    else:
        out["body"] = {}
    out["_links"] = {"webui": None}
    return out


def _custom_list(me: _Actor, tool: str, kw: dict[str, Any], rows: list[dict[str, Any]], path: str) -> dict[str, Any]:
    rows = [row for row in rows if row["status"] == "current" and me.custom_ok(row)]
    if kw.get("type") is not None:
        rows = [row for row in rows if row["type"] == kw["type"]]
    if kw.get("space-id"):
        wanted = {_int(item, "space-id") for item in kw["space-id"]}
        rows = [row for row in rows if row["space_id"] is not None and int(row["space_id"]) in wanted]
    rows = _sorted(rows, kw.get("sort"), {"id": "custom_content_id", **_CONTENT_SORTS}, "id")
    return _paged(tool, kw, rows, path, render=lambda row: _custom_out(me, row, kw.get("body-format")))


def get_custom_content_by_type(tk, type, **kw):
    me = _me(tk, "get_custom_content_by_type")
    if kw.get("id"):
        rows = _rows_in(tk, "SELECT * FROM custom_content WHERE custom_content_id IN {in}", [_int(item, "id") for item in kw["id"]])
    else:
        rows = tk.db.query("SELECT * FROM custom_content WHERE type = :t", {"t": type})
    return _custom_list(me, "get_custom_content_by_type", {"type": type, **kw}, rows, "/custom-content")


def get_custom_content_by_type_in_page(tk, id, type, **kw):
    me = _me(tk, "get_custom_content_by_type_in_page")
    page = _open(me, "page", id)
    rows = tk.db.query("SELECT * FROM custom_content WHERE page_id = :p AND type = :t", {"p": page["content_id"], "t": type})
    return _custom_list(me, "get_custom_content_by_type_in_page", {"id": id, "type": type, **kw}, rows, f"/pages/{page['content_id']}/custom-content")


def get_custom_content_by_type_in_blog_post(tk, id, type, **kw):
    me = _me(tk, "get_custom_content_by_type_in_blog_post")
    blog = _open(me, "blogpost", id)
    rows = tk.db.query("SELECT * FROM custom_content WHERE blog_post_id = :b AND type = :t", {"b": blog["blog_id"], "t": type})
    return _custom_list(me, "get_custom_content_by_type_in_blog_post", {"id": id, "type": type, **kw}, rows, f"/blogposts/{blog['blog_id']}/custom-content")


def get_custom_content_by_type_in_space(tk, id, type, **kw):
    me = _me(tk, "get_custom_content_by_type_in_space")
    space = _space(me, id)
    rows = tk.db.query("SELECT * FROM custom_content WHERE space_id = :s AND type = :t", {"s": space["space_id"], "t": type})
    return _custom_list(me, "get_custom_content_by_type_in_space", {"id": id, "type": type, **kw}, rows, f"/spaces/{space['space_id']}/custom-content")


def get_child_custom_content(tk, id, **kw):
    me = _me(tk, "get_child_custom_content")
    parent = _open(me, "custom-content", id)
    rows = tk.db.query("SELECT * FROM custom_content WHERE parent_custom_content_id = :p", {"p": parent["custom_content_id"]})
    return _custom_list(me, "get_child_custom_content", {"id": id, **kw}, rows, f"/custom-content/{parent['custom_content_id']}/children")


def get_custom_content_by_id(tk, id, **kw):
    me = _me(tk, "get_custom_content_by_id")
    row = _open(me, "custom-content", id)
    if kw.get("version") is not None:
        _pick_version(tk, "custom-content", row, kw["version"])
    out = _custom_out(me, row, kw.get("body-format"), version=kw.get("version"), with_version=kw.get("include_version", True) is not False)
    ident = row["custom_content_id"]
    if kw.get("include_labels"):
        out["labels"] = _inline([_label_out(label) for label in _labels_of(tk, "custom-content", ident)])
    if kw.get("include_properties"):
        out["properties"] = _inline([_property_out(item) for item in _properties(tk, "custom-content", ident)])
    if kw.get("include_operations"):
        out["operations"] = _inline(_operations(me, "custom-content", row))
    if kw.get("include_versions"):
        out["versions"] = _inline([_version_obj(item) for item in reversed(_version_rows(tk, "custom-content", row))])
    if kw.get("include_collaborators"):
        out["collaborators"] = _inline(_collaborators(tk, "custom-content", row))
    out["_links"]["base"] = BASE
    return out


def _custom_place(me: _Actor, kw: dict[str, Any]) -> dict[str, Any]:
    """Where custom content lives: on a page, a blog post, under other custom content, or directly in a space."""
    given = [name for name in ("pageId", "blogPostId", "customContentId") if kw.get(name) is not None]
    if len(given) > 1:
        raise validation_error("Give at most one of pageId, blogPostId and customContentId.", field=given[1], given=given)
    place: dict[str, Any] = {"page_id": None, "blog_post_id": None, "parent_custom_content_id": None, "space_id": None}
    if not given:
        if kw.get("spaceId") is None:
            raise validation_error("Give the container: one of pageId, blogPostId, customContentId, or spaceId for custom content directly in a space.", field="spaceId")
        place["space_id"] = int(_space(me, kw["spaceId"], "spaceId")["space_id"])
        return place
    name = given[0]
    if name == "pageId":
        page = _open(me, "page", kw[name], name)
        place.update({"page_id": page["content_id"], "space_id": int(page["space_id"])})
        state = page["status"]
    elif name == "blogPostId":
        blog = _open(me, "blogpost", kw[name], name)
        place.update({"blog_post_id": blog["blog_id"], "space_id": int(blog["space_id"])})
        state = blog["status"]
    else:
        parent = _open(me, "custom-content", kw[name], name)
        place.update({"parent_custom_content_id": parent["custom_content_id"], "page_id": parent["page_id"], "blog_post_id": parent["blog_post_id"], "space_id": int(parent["space_id"])})
        state = parent["status"]
    if state not in ("current", "draft"):
        raise invalid_transition(f"The container is {state}; custom content can only be added to current content.", status=state)
    if kw.get("spaceId") is not None and _int(kw["spaceId"], "spaceId") != place["space_id"]:
        raise validation_error("spaceId must be the space of the container.", field="spaceId", value=kw["spaceId"], container_space_id=_sid(place["space_id"]))
    return place


def create_custom_content(tk, type, title, body, **kw):
    """POST /custom-content."""
    me = _me(tk, "create_custom_content")
    kind_name = _text(type, "type", limit=255)
    title = _text(title, "title", limit=255)
    text = _body_in(body)
    place = _custom_place(me, kw)
    space = me.spaces()[place["space_id"]]
    if not me.can(place["space_id"], "create", "custom-content") or (place["page_id"] is not None and not me.page_allows(place["page_id"], "update")):
        raise permission_denied(f"You do not have the 'create' permission in space {space['space_key']} ({space['name']}), or a restriction on the page leaves you out.",
                                space_id=_sid(place["space_id"]), required_permission="create")
    if space["status"] != "current":
        raise invalid_transition(f"Space {space['space_key']} is {space['status']}; nothing can be created in it.", status=space["status"])
    ident = tk.ctx.ids.next_int("custom_content.custom_content_id", table="custom_content", column="custom_content_id")
    now = _now(tk)
    tk.db.insert("custom_content", {"custom_content_id": ident, **place, "title": title, "type": kind_name, "status": kw.get("status") or "current", "current_version": 1,
                                    "author_id": me.id, "created_at": now, "updated_at": now, "deleted_at": None})
    _add_version(tk, "custom-content", ident, 1, me.id, None, False)
    _store_body(tk, "custom-content", ident, 1, text)
    out = _custom_out(me, _get(tk, "custom-content", ident), text[0])
    out["_links"]["base"] = BASE
    return out


def update_custom_content(tk, id, type, status, title, body, version, **kw):
    """PUT /custom-content/{id}: a new version. Type and container cannot be changed."""
    me = _me(tk, "update_custom_content")
    row = _open(me, "custom-content", id, need="update", what="update")
    label = f"Custom content {row['custom_content_id']}"
    if row["status"] not in ("current", "draft"):
        raise invalid_transition(f"{label} is {row['status']} and cannot be changed.", status=row["status"])
    if type != row["type"]:
        raise validation_error(f"type cannot be changed; this custom content is of the type '{row['type']}'.", field="type", value=type)
    for name, column in (("spaceId", "space_id"), ("pageId", "page_id"), ("blogPostId", "blog_post_id"), ("customContentId", "parent_custom_content_id")):
        if kw.get(name) is not None and (row[column] is None or _int(kw[name], name) != int(row[column])):
            raise validation_error(f"{name} must be the one the custom content already has; moving it is not part of this operation.", field=name, value=kw[name], current=_sid(row[column]))
    title = _text(title, "title", limit=255)
    text = _body_in(body)
    current = int(row["current_version"] or 0)
    version = version or {}
    if version.get("number") is None or int(version["number"]) != current + 1:
        raise conflict(f"version.number must be {current + 1} (the current version of {label.lower()} is {current}).", field="version.number", current_version=current, expected=current + 1)
    _add_version(tk, "custom-content", row["custom_content_id"], current + 1, me.id, version.get("message"), False)
    _store_body(tk, "custom-content", row["custom_content_id"], current + 1, text)
    tk.db.update("custom_content", {"title": title, "status": status or "current", "current_version": current + 1, "updated_at": _now(tk)}, {"custom_content_id": row["custom_content_id"]})
    out = _custom_out(me, _get(tk, "custom-content", row["custom_content_id"]), text[0])
    out["_links"]["base"] = BASE
    return out


def delete_custom_content(tk, id, **kw):
    return _trash(tk, "delete_custom_content", "custom-content", id, purge=kw.get("purge"))


# ======================================================================================================
# Content properties
# ======================================================================================================
#: Attachments and whiteboards also have properties in tables of their own (without a version history).
_LEGACY_PROPERTIES = {"attachment": ("attachment_properties", "attachment_id"), "whiteboard": ("whiteboard_properties", "whiteboard_id")}


def _properties(tk, kind: str, key: Any) -> list[dict[str, Any]]:
    """Every property of one record, from ``content_properties`` and the table of its own kind, in one shape."""
    found = []
    for row in tk.db.query("SELECT * FROM content_properties WHERE content_type = :t AND content_id = :c", {"t": KINDS[kind]["prop_type"], "c": key}):
        version = tk.db.one("SELECT * FROM content_property_versions WHERE property_id = :p AND version_number = :v", {"p": row["property_id"], "v": row["current_version"]}) or {}
        found.append({"id": int(row["property_id"]), "key": row["key"], "value": _j(row["value"]), "table": "content_properties", "number": int(row["current_version"] or 1),
                      "authorId": version.get("author_id") or row["created_by"], "createdAt": version.get("created_at") or row["updated_at"] or row["created_at"],
                      "message": version.get("message"), "minorEdit": bool(version.get("minor_edit")) if version else False})
    if kind in _LEGACY_PROPERTIES:
        table, column = _LEGACY_PROPERTIES[kind]
        for row in tk.db.query(f'SELECT * FROM "{table}" WHERE "{column}" = :c', {"c": key}):
            found.append({"id": int(row["property_id"]), "key": row["key"], "value": _j(row["value"]), "table": table, "number": int(row.get("version_number") or 1),
                          "authorId": row.get("version_author_id"), "createdAt": row["updated_at"] or row["created_at"], "message": row.get("version_message"), "minorEdit": False})
    found.sort(key=lambda item: (str(item["key"]).lower(), item["id"], item["table"]))
    return found


def _property_out(item: dict[str, Any]) -> dict[str, Any]:
    return {"id": _sid(item["id"]), "key": item["key"], "value": item["value"],
            "version": {"number": item["number"], "message": item["message"], "minorEdit": item["minorEdit"], "authorId": item["authorId"], "createdAt": _ts(item["createdAt"])}}


def _property_owner(tk, tool: str, kind: str, key: Any, field: str, *, write: bool = False) -> tuple[_Actor, str, dict[str, Any]]:
    """The record whose properties are meant. A comment id is a footer comment if one has it, else an inline comment."""
    me = _me(tk, tool)
    if kind == "comment":
        number = _int(key, field)
        footer = _get(tk, "footer-comment", number)
        kind = "footer-comment" if _sees(me, "footer-comment", footer) or (footer is not None and not _sees(me, "inline-comment", _get(tk, "inline-comment", number))) else "inline-comment"
    row = _open(me, kind, key, field)
    if write:
        if not _allowed(me, kind, row, "update"):
            raise permission_denied(f"Changing the properties of {KINDS[kind]['label'].lower()} {row[KINDS[kind]['pk']]} needs the permission to update it.",
                                    required_permission="update", id=str(row[KINDS[kind]["pk"]]))
        if row.get("status") == "trashed":
            raise invalid_transition(f"{KINDS[kind]['label']} {row[KINDS[kind]['pk']]} is in the trash; its properties cannot be changed.", status="trashed")
    return me, kind, row


def _one_property(tk, kind: str, row: dict[str, Any], property_id: Any) -> dict[str, Any]:
    number = _int(property_id, "property_id")
    for item in _properties(tk, kind, row[KINDS[kind]["pk"]]):
        if item["id"] == number:
            return item
    raise not_found("Content property", str(property_id), content_id=_sid(row[KINDS[kind]["pk"]]))


def _prop_list(tk, tool: str, kind: str, key: Any, field: str, kw: dict[str, Any]) -> dict[str, Any]:
    me, kind, row = _property_owner(tk, tool, kind, key, field)
    items = _properties(tk, kind, row[KINDS[kind]["pk"]])
    if kw.get("key") is not None:
        items = [item for item in items if item["key"] == kw["key"]]
    if str(kw.get("sort") or "key") == "-key":
        items = list(reversed(items))
    ident = row[KINDS[kind]["pk"]]
    return _paged(tool, {"id": str(ident), **kw}, items, f"/{KINDS[kind]['api']}/{ident}/properties", render=_property_out)


def _prop_get(tk, tool: str, kind: str, key: Any, field: str, property_id: Any) -> dict[str, Any]:
    me, kind, row = _property_owner(tk, tool, kind, key, field)
    return _property_out(_one_property(tk, kind, row, property_id))


def _prop_create(tk, tool: str, kind: str, key: Any, field: str, kw: dict[str, Any]) -> dict[str, Any]:
    me, kind, row = _property_owner(tk, tool, kind, key, field, write=True)
    name = _property_key(kw.get("key"), 255)
    if "value" not in kw:
        raise validation_error("value is required (any JSON value).", field="value")
    ident = row[KINDS[kind]["pk"]]
    if any(item["key"] == name for item in _properties(tk, kind, ident)):
        raise conflict(f"{KINDS[kind]['label']} {ident} already has a property with the key '{name}'.", field="key", value=name)
    highest = max(int(tk.db.scalar(f'SELECT COALESCE(MAX(property_id), 0) FROM "{table}"') or 0) for table in ("content_properties", "attachment_properties", "whiteboard_properties"))
    property_id = max(highest + 1, tk.ctx.ids.next_int("content_properties.property_id", table="content_properties", column="property_id"))
    while tk.db.one("SELECT 1 AS x FROM content_properties WHERE property_id = :p", {"p": property_id}):
        property_id += 1
    now = _now(tk)
    text = json.dumps(kw["value"], ensure_ascii=False)
    tk.db.insert("content_properties", {"property_id": property_id, "content_type": KINDS[kind]["prop_type"], "content_id": ident, "key": name, "value": text, "current_version": 1,
                                        "created_at": now, "created_by": me.id, "updated_at": now})
    tk.db.insert("content_property_versions", {"property_id": property_id, "version_number": 1, "author_id": me.id, "created_at": now, "message": None, "minor_edit": 0, "value": text})
    return _property_out(_one_property(tk, kind, row, property_id))


def _prop_update(tk, tool: str, kind: str, key: Any, field: str, property_id: Any, kw: dict[str, Any]) -> dict[str, Any]:
    me, kind, row = _property_owner(tk, tool, kind, key, field, write=True)
    item = _one_property(tk, kind, row, property_id)
    ident = row[KINDS[kind]["pk"]]
    name = _property_key(kw.get("key"), 255)
    if "value" not in kw:
        raise validation_error("value is required (any JSON value).", field="value")
    if name != item["key"] and any(other["key"] == name for other in _properties(tk, kind, ident)):
        raise conflict(f"{KINDS[kind]['label']} {ident} already has another property with the key '{name}'.", field="key", value=name)
    version = kw.get("version") or {}
    if version.get("number") is None or int(version["number"]) != item["number"] + 1:
        raise conflict(f"version.number must be {item['number'] + 1} (the current version of the property is {item['number']}).", field="version.number",
                       current_version=item["number"], expected=item["number"] + 1)
    now = _now(tk)
    text = json.dumps(kw["value"], ensure_ascii=False)
    if item["table"] == "content_properties":
        tk.db.update("content_properties", {"key": name, "value": text, "current_version": item["number"] + 1, "updated_at": now}, {"property_id": item["id"]})
        tk.db.insert("content_property_versions", {"property_id": item["id"], "version_number": item["number"] + 1, "author_id": me.id, "created_at": now,
                                                   "message": version.get("message"), "minor_edit": 0, "value": text})
    else:
        column = _LEGACY_PROPERTIES[kind][1]
        tk.db.update(item["table"], {"key": name, "value": text, "updated_at": now, "version_number": item["number"] + 1, "version_message": version.get("message"), "version_author_id": me.id},
                     {"property_id": item["id"], column: ident})
    return _property_out(_one_property(tk, kind, row, property_id))


def _prop_delete(tk, tool: str, kind: str, key: Any, field: str, property_id: Any) -> dict[str, Any]:
    me, kind, row = _property_owner(tk, tool, kind, key, field, write=True)
    item = _one_property(tk, kind, row, property_id)
    ident = row[KINDS[kind]["pk"]]
    if item["table"] == "content_properties":
        tk.db.delete("content_property_versions", {"property_id": item["id"]})
        tk.db.delete("content_properties", {"property_id": item["id"]})
    else:
        tk.db.delete(item["table"], {"property_id": item["id"], _LEGACY_PROPERTIES[kind][1]: ident})
    return _done(f"Property '{item['key']}' of {KINDS[kind]['label'].lower()} {ident} was deleted for good, with its version history.", id=_sid(item["id"]), key=item["key"])


# ======================================================================================================
# Classification of content
# ======================================================================================================
def _classified(tk, tool: str, kind: str, key: Any, status: Any, field: str = "id", *, write: bool = False) -> tuple[_Actor, dict[str, Any]]:
    me = _me(tk, tool)
    row = _open(me, kind, key, field)
    wanted = status or "current"
    if row["status"] != wanted:
        raise validation_error(f"status must be the status of the {KINDS[kind]['label'].lower()}, which is '{row['status']}'.", field="status", value=wanted, content_status=row["status"])
    if write:
        if not _allowed(me, kind, row, "update"):
            raise permission_denied(f"Changing the classification level of {KINDS[kind]['label'].lower()} {row[KINDS[kind]['pk']]} needs the permission to update it.",
                                    required_permission="update", id=str(row[KINDS[kind]["pk"]]))
        _writable(kind, row)
    return me, row


def _class_get(tk, tool: str, kind: str, key: Any, status: Any = None) -> dict[str, Any]:
    """The level set on the content, else the default of its space; ``NOT_FOUND`` when neither is set."""
    me, row = _classified(tk, tool, kind, key, status)
    level_id, source = row.get("classification_level_id"), "content"
    if not level_id:
        space = me.spaces().get(int(row["space_id"])) if row.get("space_id") is not None else None
        level_id, source = (space or {}).get("default_classification_level_id"), "space default"
    level = tk.db.one("SELECT * FROM classification_levels WHERE id = :i", {"i": level_id}) if level_id else None
    if level is None:
        raise not_found(f"Classification level of {KINDS[kind]['label'].lower()}", str(key), hint="Neither the content nor its space has a classification level.")
    return {**_level_out(level), "source": source}


def _class_set(tk, tool: str, kind: str, key: Any, level_id: Any, status: Any, field: str = "id", level_field: str = "id") -> dict[str, Any]:
    me, row = _classified(tk, tool, kind, key, status, field, write=True)
    level = _level(tk, level_id, level_field)
    spec = KINDS[kind]
    changed = row.get("classification_level_id") != level["id"]
    if changed:
        tk.db.update(spec["table"], {"classification_level_id": level["id"], "updated_at": _now(tk)}, {spec["pk"]: row[spec["pk"]]})
    return _done(f"{spec['label']} {row[spec['pk']]} is classified as {level['name']}.", id=_sid(row[spec["pk"]]), classificationLevel=_level_out(level), changed=changed)


def _class_reset(tk, tool: str, kind: str, key: Any, status: Any, field: str = "id") -> dict[str, Any]:
    """Back to the default of the space: the level on the content itself is removed."""
    me, row = _classified(tk, tool, kind, key, status, field, write=True)
    spec = KINDS[kind]
    changed = bool(row.get("classification_level_id"))
    if changed:
        tk.db.update(spec["table"], {"classification_level_id": None, "updated_at": _now(tk)}, {spec["pk"]: row[spec["pk"]]})
    space = me.spaces().get(int(row["space_id"])) if row.get("space_id") is not None else None
    default = tk.db.one("SELECT * FROM classification_levels WHERE id = :i", {"i": (space or {}).get("default_classification_level_id")})
    return _done(f"{spec['label']} {row[spec['pk']]} now follows the default classification level of its space" + (f" ({default['name']})." if default else " (the space has none)."),
                 id=_sid(row[spec["pk"]]), classificationLevel=_level_out(default) if default else None, changed=changed)


def get_page_classification_level(tk, id, **kw):
    return _class_get(tk, "get_page_classification_level", "page", id, kw.get("status"))


def update_page_classification_level(tk, id, classification_level_id, status, **kw):
    return _class_set(tk, "update_page_classification_level", "page", id, classification_level_id, status, level_field="classification_level_id")


def reset_page_classification_level(tk, id, status, **kw):
    return _class_reset(tk, "reset_page_classification_level", "page", id, status)


def get_blog_post_classification_level(tk, id, **kw):
    return _class_get(tk, "get_blog_post_classification_level", "blogpost", id, kw.get("status"))


def update_blog_post_classification_level(tk, blogpost_id, id, status, **kw):
    return _class_set(tk, "update_blog_post_classification_level", "blogpost", blogpost_id, id, status, "blogpost_id")


def reset_blog_post_classification_level(tk, id, status, **kw):
    return _class_reset(tk, "reset_blog_post_classification_level", "blogpost", id, status)


def get_whiteboard_classification_level(tk, id, **kw):
    return _class_get(tk, "get_whiteboard_classification_level", "whiteboard", id)


def update_whiteboard_classification_level(tk, whiteboard_id, id, **kw):
    return _class_set(tk, "update_whiteboard_classification_level", "whiteboard", whiteboard_id, id, kw.get("status"), "whiteboard_id")


def reset_whiteboard_classification_level(tk, id, **kw):
    return _class_reset(tk, "reset_whiteboard_classification_level", "whiteboard", id, kw.get("status"))


def get_database_classification_level(tk, id, **kw):
    return _class_get(tk, "get_database_classification_level", "database", id)


def update_database_classification_level(tk, database_id, id, **kw):
    return _class_set(tk, "update_database_classification_level", "database", database_id, id, kw.get("status"), "database_id")


def reset_database_classification_level(tk, database_id, **kw):
    return _class_reset(tk, "reset_database_classification_level", "database", database_id, kw.get("status"), "database_id")


# ======================================================================================================
# Labels
# ======================================================================================================
_LABEL_SORTS = {"id": "label_id", "name": "name", "created-date": "created_at", "created-at": "created_at"}


def _label_page(tool: str, kw: dict[str, Any], rows: list[dict[str, Any]], path: str, prefixes: Any = None, counts: dict[int, int] | None = None) -> dict[str, Any]:
    if prefixes:
        rows = [row for row in rows if row["prefix"] in prefixes]
    rows = _sorted(rows, kw.get("sort"), _LABEL_SORTS, "id")

    def render(row: dict[str, Any]) -> dict[str, Any]:
        out = _label_out(row)
        if counts is not None:
            out["count"] = counts.get(int(row["label_id"]), 0)
        return out

    return _paged(tool, kw, rows, path, render=render)


def get_labels(tk, **kw):
    _me(tk, "get_labels")
    rows = tk.db.query("SELECT * FROM labels")
    if kw.get("label-id"):
        wanted = {_int(item.strip(), "label-id") for item in str(kw["label-id"]).split(",") if item.strip()}
        rows = [row for row in rows if int(row["label_id"]) in wanted]
    prefixes = [item.strip() for item in str(kw.get("prefix") or "").split(",") if item.strip()]
    return _label_page("get_labels", kw, rows, "/labels", prefixes)


def _labels_tool(tk, tool: str, kind: str, key: Any, kw: dict[str, Any]) -> dict[str, Any]:
    me = _me(tk, tool)
    row = _open(me, kind, key)
    ident = row[KINDS[kind]["pk"]]
    return _label_page(tool, {"id": str(ident), **kw}, _labels_of(tk, kind, ident), f"/{KINDS[kind]['api']}/{ident}/labels", [kw["prefix"]] if kw.get("prefix") else None)


def get_labels_for_page(tk, id, **kw):
    return _labels_tool(tk, "get_labels_for_page", "page", id, kw)


def get_labels_for_attachment(tk, id, **kw):
    return _labels_tool(tk, "get_labels_for_attachment", "attachment", id, kw)


def get_labels_for_custom_content(tk, id, **kw):
    return _labels_tool(tk, "get_labels_for_custom_content", "custom-content", id, kw)


def get_labels_for_space(tk, id, **kw):
    """GET /spaces/{id}/labels - labels put on the space itself. ``count`` is the number of spaces carrying the label."""
    me = _me(tk, "get_labels_for_space")
    space = _space(me, id)
    rows = _space_labels(tk, int(space["space_id"]))
    counts = {int(row["label_id"]): int(row["n"]) for row in tk.db.query("SELECT label_id, COUNT(*) AS n FROM space_labels GROUP BY label_id")}
    return _label_page("get_labels_for_space", {"id": id, **kw}, rows, f"/spaces/{space['space_id']}/labels", [kw["prefix"]] if kw.get("prefix") else None, counts)


def get_labels_for_space_content(tk, id, **kw):
    """GET /spaces/{id}/content/labels - the labels on the pages, blog posts, attachments and custom content of the
    space that the acting user can see; ``count`` is the number of those records carrying the label."""
    me = _me(tk, "get_labels_for_space_content")
    space = _space(me, id)
    counts: dict[int, int] = {}
    for kind, (table, column) in _LABEL_TABLES.items():
        spec = KINDS[kind]
        for link in tk.db.query(f'SELECT c.*, x.label_id AS applied_label_id FROM "{table}" x JOIN "{spec["table"]}" c ON c."{spec["pk"]}" = x."{column}"'):
            if link.get("status") in ("trashed", "deleted") or not _sees(me, kind, link):
                continue
            if _space_id(me, kind, link) == int(space["space_id"]):
                counts[int(link["applied_label_id"])] = counts.get(int(link["applied_label_id"]), 0) + 1
    rows = _rows_in(tk, "SELECT * FROM labels WHERE label_id IN {in}", list(counts)) if counts else []
    return _label_page("get_labels_for_space_content", {"id": id, **kw}, rows, f"/spaces/{space['space_id']}/content/labels", [kw["prefix"]] if kw.get("prefix") else None, counts)


# ======================================================================================================
# Tasks
# ======================================================================================================
def _task_home(me: _Actor, task: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
    """The page or blog post a task sits on (through its comment for a task written in a comment); None if the user cannot see it."""
    tk = me.tk
    if task["comment_id"] is not None:
        footer = _get(tk, "footer-comment", task["comment_id"])
        kind, comment = ("footer-comment", footer) if footer is not None else ("inline-comment", _get(tk, "inline-comment", task["comment_id"]))
        if comment is None or not _sees(me, kind, comment):
            return None
        holder = _container(tk, kind, comment)
        depth = 0
        while holder is not None and holder[0] not in ("page", "blogpost") and depth < 4:
            parent = _get(tk, holder[0], holder[1])
            holder = _container(tk, holder[0], parent) if parent else None
            depth += 1
        if holder is None:
            return None
        found = _get(tk, holder[0], holder[1])
        return (holder[0], found) if found is not None else None
    if task["content_id"] is None or not me.page_ok(task["content_id"]):
        return None
    page = _get(tk, "page", task["content_id"])
    return ("page", page) if page is not None else None


def _task_out(me: _Actor, task: dict[str, Any], home: tuple[str, dict[str, Any]], body_format: Any) -> dict[str, Any]:
    tk = me.tk
    if task["comment_id"] is not None:
        local = tk.db.scalar("SELECT COUNT(*) FROM tasks WHERE comment_id = :c AND task_id <= :t", {"c": task["comment_id"], "t": task["task_id"]})
    else:
        local = tk.db.scalar("SELECT COUNT(*) FROM tasks WHERE comment_id IS NULL AND content_id = :c AND task_id <= :t", {"c": task["content_id"], "t": task["task_id"]})
    summary = task["summary"] or ""
    if body_format == "atlas_doc_format":
        content = [{"type": "paragraph", "content": [{"type": "text", "text": summary}]}] if summary else []
        body = {"atlas_doc_format": {"representation": "atlas_doc_format", "value": _dump({"version": 1, "type": "doc", "content": content})}}
    else:
        body = {"storage": {"representation": "storage", "value": summary}}
    return {
        "id": _sid(task["task_id"]), "localId": _sid(local), "spaceId": _sid(home[1]["space_id"]),
        "pageId": _sid(home[1]["content_id"]) if home[0] == "page" else None, "blogPostId": _sid(home[1]["blog_id"]) if home[0] == "blogpost" else None,
        "status": task["status"], "body": body, "createdBy": task["created_by"], "assignedTo": task["assignee_user_id"], "completedBy": task.get("completed_by"),
        "createdAt": _ts(task["created_at"]), "updatedAt": _ts(task.get("updated_at")), "dueAt": _ts(task["due_date"]), "completedAt": _ts(task["completed_at"]),
    }


def _within(value: Any, start: Any, end: Any) -> bool:
    if start is None and end is None:
        return True
    stamp = _epoch_ms(value)
    return stamp is not None and (start is None or stamp >= int(start)) and (end is None or stamp <= int(end))


def get_tasks(tk, **kw):
    """GET /tasks - the tasks on content the acting user can see. The ``*-from`` / ``*-to`` filters are epoch milliseconds."""
    me = _me(tk, "get_tasks")
    rows = tk.db.query("SELECT * FROM tasks ORDER BY task_id")
    if kw.get("status"):
        rows = [row for row in rows if row["status"] == kw["status"]]
    if kw.get("task-id"):
        wanted = {int(item) for item in kw["task-id"]}
        rows = [row for row in rows if int(row["task_id"]) in wanted]
    for name, column in (("created-by", "created_by"), ("assigned-to", "assignee_user_id"), ("completed-by", "completed_by")):
        if kw.get(name):
            people = {str(item) for item in kw[name]}
            rows = [row for row in rows if row.get(column) in people]
    rows = [row for row in rows if _within(row["created_at"], kw.get("created-at-from"), kw.get("created-at-to")) and _within(row["due_date"], kw.get("due-at-from"), kw.get("due-at-to"))
            and _within(row["completed_at"], kw.get("completed-at-from"), kw.get("completed-at-to"))]
    if kw.get("include-blank-tasks") is False:
        rows = [row for row in rows if str(row["summary"] or "").strip()]
    spaces = {int(item) for item in kw.get("space-id") or []}
    pages = {int(item) for item in kw.get("page-id") or []}
    blogs = {int(item) for item in kw.get("blogpost-id") or []}
    found = []
    for row in rows:
        home = _task_home(me, row)
        if home is None:
            continue
        if spaces and (home[1]["space_id"] is None or int(home[1]["space_id"]) not in spaces):
            continue
        if pages and not (home[0] == "page" and int(home[1]["content_id"]) in pages):
            continue
        if blogs and not (home[0] == "blogpost" and int(home[1]["blog_id"]) in blogs):
            continue
        found.append((row, home))
    return _paged("get_tasks", kw, found, "/tasks", render=lambda pair: _task_out(me, pair[0], pair[1], kw.get("body-format")))


def _task(me: _Actor, task_id: Any) -> tuple[dict[str, Any], tuple[str, dict[str, Any]]]:
    row = me.tk.db.one("SELECT * FROM tasks WHERE task_id = :t", {"t": _int(task_id, "id")})
    home = _task_home(me, row) if row else None
    if row is None or home is None:
        raise not_found("Task", str(task_id))
    return row, home


def get_task_by_id(tk, id, **kw):
    me = _me(tk, "get_task_by_id")
    row, home = _task(me, id)
    return _task_out(me, row, home, kw.get("body-format"))


def _day_or_moment(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%d") if (moment.hour, moment.minute, moment.second) == (0, 0, 0) else _stored(moment)


def update_task(tk, id, **kw):
    """PUT /tasks/{id}. Completing records who did it and when; reopening clears both."""
    me = _me(tk, "update_task")
    row, home = _task(me, id)
    if not _allowed(me, home[0], home[1], "update"):
        raise permission_denied(f"Changing task {row['task_id']} needs the permission to update the {KINDS[home[0]]['label'].lower()} it is on.", required_permission="update", id=str(row["task_id"]))
    if home[1]["status"] in ("trashed", "archived", "historical"):
        raise invalid_transition(f"Task {row['task_id']} is on content that is {home[1]['status']} and cannot be changed.", status=home[1]["status"])
    fields = [name for name in ("summary", "status", "assignedTo", "dueAt", "completedAt") if kw.get(name) is not None]
    if not fields:
        raise validation_error("Nothing to update: give summary, status, assignedTo, dueAt or completedAt.", field="status")
    changes: dict[str, Any] = {}
    status = kw.get("status") or row["status"]
    if kw.get("status") is not None and kw["status"] == row["status"] and fields == ["status"]:
        raise invalid_transition(f"Task {row['task_id']} is already {row['status']}.", status=row["status"])
    if kw.get("summary") is not None:
        changes["summary"] = _text(kw["summary"], "summary", limit=2000)
    if kw.get("assignedTo") is not None:
        if tk.db.one("SELECT 1 AS x FROM confluence_users WHERE user_id = :u AND active = 1", {"u": kw["assignedTo"]}) is None:
            raise not_found("User", str(kw["assignedTo"]), field="assignedTo")
        changes["assignee_user_id"] = kw["assignedTo"]
    if kw.get("dueAt") is not None:
        changes["due_date"] = _day_or_moment(_moment(kw["dueAt"], "dueAt"))
    now = tk.ctx.now()
    if kw.get("completedAt") is not None:
        if status != "complete":
            raise validation_error("completedAt can only be given for a task that is (or becomes) complete.", field="completedAt")
        done = _moment(kw["completedAt"], "completedAt")
        if done > now:
            raise validation_error("completedAt cannot lie in the future.", field="completedAt", value=kw["completedAt"])
        changes["completed_at"] = _stored(done)
    if status != row["status"]:
        changes["status"] = status
        if status == "complete":
            changes.setdefault("completed_at", _stored(now))
            changes["completed_by"] = me.id
        else:
            changes.update({"completed_at": None, "completed_by": None})
    changes["updated_at"] = _stored(now)
    tk.db.update("tasks", changes, {"task_id": row["task_id"]})
    return _task_out(me, tk.db.one("SELECT * FROM tasks WHERE task_id = :t", {"t": row["task_id"]}), home, kw.get("body-format"))


# ======================================================================================================
# Redaction
# ======================================================================================================
REDACTED = "[REDACTED]"


def _pointer(document: Any, pointer: str, field: str) -> tuple[Any, Any, str]:
    """Follow a JSON pointer to a text: (the container, the key or index in it, the text)."""
    parts = [part.replace("~1", "/").replace("~0", "~") for part in pointer.split("/")[1:]]
    holder, key, node = None, None, document
    for part in parts:
        holder = node
        if isinstance(node, list) and part.isdigit() and int(part) < len(node):
            key = int(part)
        elif isinstance(node, dict) and part in node:
            key = part
        else:
            raise validation_error(f"{field} '{pointer}' leads nowhere in the document.", field=field, value=pointer)
        node = holder[key]
    if not isinstance(node, str) or holder is None:
        raise validation_error(f"{field} '{pointer}' must lead to a text value of the document.", field=field, value=pointer)
    return holder, key, node


def _ranges(items: Any, field: str) -> list[dict[str, Any]]:
    if not isinstance(items, dict) or not isinstance(items.get("redactions"), list) or not items["redactions"]:
        raise validation_error(f"{field}.redactions must be a non-empty list.", field=f"{field}.redactions")
    return items["redactions"]


def _redact(tk, tool: str, kind: str, key: Any, kw: dict[str, Any]) -> dict[str, Any]:
    """Replace the named ranges of the title and of the stored body with ``[REDACTED]`` and record each redaction.

    A body pointer is a JSON pointer into the stored ADF document (``/content/0/content/0/text``); the empty
    pointer means the storage-format body as one text. The removed text is also replaced wherever it stands
    literally in the other stored formats of that version, and with ``cleanHistory`` in every earlier version.
    """
    me = _me(tk, tool)
    row = _open(me, kind, key, need="update", what="redact")
    _writable(kind, row)
    spec = KINDS[kind]
    ident = row[spec["pk"]]
    stamp = _moment(kw.get("createdAt"), "createdAt")
    current = _current_version(tk, kind, row)
    known = {_parse_stored(value) for value in (row["created_at"], row["updated_at"], current["createdAt"]) if value}
    if stamp not in known:
        raise conflict("createdAt must be the time the content was last updated (the createdAt of its current version); the content may have changed since you read it.",
                       field="createdAt", value=kw.get("createdAt"), current_version_created_at=current["createdAt"])
    if kw.get("body") is None and kw.get("title") is None:
        raise validation_error("Give body.redactions, title.redactions or both.", field="body")
    stored = _bodies(tk, kind, row)
    document = _j(stored["atlas_doc_format"]) if "atlas_doc_format" in stored else None
    title = row["title"] or ""
    planned: list[dict[str, Any]] = []
    for section in ("body", "title"):
        if kw.get(section) is None:
            continue
        for index, item in enumerate(_ranges(kw[section], section)):
            field = f"{section}.redactions[{index}]"
            pointer = str(item.get("pointer") if item.get("pointer") is not None else "")
            if section == "title":
                if pointer not in ("", "/", "/title"):
                    raise validation_error(f"{field}.pointer must be '/title' (or empty): the title is one text.", field=f"{field}.pointer", value=pointer)
                text, where = title, ("title", None, None)
            elif pointer in ("", "/"):
                if "storage" not in stored:
                    raise validation_error(f"{field}.pointer is empty, which means the storage body, but this content has none.", field=f"{field}.pointer")
                text, where = stored["storage"], ("storage", None, None)
            else:
                if not isinstance(document, dict):
                    raise validation_error(f"{field}.pointer is a JSON pointer into the ADF body, but this content has no atlas_doc_format body; use an empty pointer for the storage body.",
                                           field=f"{field}.pointer", value=pointer)
                holder, slot, text = _pointer(document, pointer, f"{field}.pointer")
                where = ("adf", holder, slot)
            start = int(item.get("from") or 0)
            end = int(item["to"]) if item.get("to") is not None else len(text)
            if start >= end or end > len(text):
                raise validation_error(f"{field}: 'from' must be smaller than 'to' and both inside the text ({len(text)} characters).", field=field, length=len(text))
            planned.append({"section": section, "pointer": pointer, "from": start, "to": end, "reason": item.get("reason"), "where": where, "text": text[start:end], "order": len(planned)})
    # Ranges inside one text: a range inside another is the same redaction; partly overlapping ranges are refused.
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for entry in planned:
        groups.setdefault((entry["section"], entry["pointer"] if entry["section"] == "body" else "/title"), []).append(entry)
    now = _now(tk)
    removed: list[str] = []
    for entries in groups.values():
        outer: list[dict[str, Any]] = []
        for entry in sorted(entries, key=lambda item: (item["from"], -item["to"], item["order"])):
            cover = next((item for item in outer if item["from"] <= entry["from"] and entry["to"] <= item["to"]), None)
            if cover is not None:
                entry["merged_into"] = cover
                continue
            if any(entry["from"] < item["to"] and item["from"] < entry["to"] for item in outer):
                raise validation_error("Two redactions of the same text overlap only partly; make them one range or keep them apart.", field=f"{entry['section']}.redactions", pointer=entry["pointer"])
            outer.append(entry)
        for entry in sorted(outer, key=lambda item: -item["from"]):
            kind_of, holder, slot = entry["where"]
            if kind_of == "title":
                title = title[: entry["from"]] + REDACTED + title[entry["to"] :]
            elif kind_of == "storage":
                stored["storage"] = stored["storage"][: entry["from"]] + REDACTED + stored["storage"][entry["to"] :]
            else:
                holder[slot] = holder[slot][: entry["from"]] + REDACTED + holder[slot][entry["to"] :]
            removed.append(entry["text"])
            entry["id"] = tk.ctx.ids.next_int("redactions.redaction_id", table="redactions", column="redaction_id")
    if isinstance(document, dict) and "atlas_doc_format" in stored:
        stored["atlas_doc_format"] = json.dumps(document, ensure_ascii=False)
    clean = bool(kw.get("cleanHistory"))
    secrets = sorted({text for text in removed if len(text) >= 3}, key=len, reverse=True)

    def scrub(value: Any) -> Any:
        if not isinstance(value, str):
            return value
        for text in secrets:
            value = value.replace(text, REDACTED)
        return value

    numbers = [version["number"] for version in _version_rows(tk, kind, row)]
    for number in numbers:
        is_current = number == row[spec["version"]]
        if not is_current and not clean:
            continue
        held = stored if is_current else _bodies(tk, kind, row, number)
        fresh = {name: scrub(value) for name, value in held.items()}
        if kind == "page":
            for name, value in fresh.items():
                tk.db.execute("UPDATE page_bodies SET body_content = :b WHERE content_id = :k AND version_number = :v AND representation = :r", {"b": value, "k": ident, "v": number, "r": name})
        else:
            tk.db.execute("UPDATE blogpost_bodies SET body_storage = :s, body_atlas_doc_format = :a, body_view = :w WHERE blog_id = :k AND version_number = :v",
                          {"s": fresh.get("storage"), "a": fresh.get("atlas_doc_format"), "w": fresh.get("view"), "k": ident, "v": number})
    tk.db.update(spec["table"], {"title": title, "updated_at": now}, {spec["pk"]: ident})
    content_type = "page" if kind == "page" else "blogpost"
    session = f"sess-{tk.ctx.ids.next_int('redaction_sessions.session', start=int(tk.db.scalar('SELECT COUNT(*) FROM redaction_sessions') or 0) + 1)}-{content_type}-{ident}"
    results: dict[str, list[dict[str, Any]]] = {"body": [], "title": []}
    made = 0
    for entry in planned:
        source = entry.get("merged_into") or entry
        if "merged_into" not in entry:
            made += 1
            tk.db.insert("redactions", {"redaction_id": entry["id"], "content_type": content_type, "content_id": ident, "section_type": entry["section"],
                                        "json_pointer": entry["pointer"] or ("/title" if entry["section"] == "title" else ""), "from_index": entry["from"], "to_index": entry["to"],
                                        "reason": entry["reason"], "original_text": entry["text"], "redacted_by": me.id, "redacted_at": now, "content_created_at": _stored(stamp),
                                        "clean_history": 1 if clean else 0, "is_active": 1})
            tk.db.insert("redaction_history", {"history_id": tk.ctx.ids.next_int("redaction_history.history_id", table="redaction_history", column="history_id"), "redaction_id": entry["id"],
                                               "operation": "created", "performed_by": me.id, "performed_at": now,
                                               "operation_details": _dump({"initiator": me.id, "reason": entry["reason"], "automated": False})})
        results[entry["section"]].append({"id": _sid(source["id"]), "pointer": entry["pointer"], "from": entry["from"], "to": entry["to"], "reason": entry["reason"]})
    tk.db.insert("redaction_sessions", {"session_id": session, "content_type": content_type, "content_id": ident, "session_started_by": me.id, "session_started_at": now,
                                        "content_created_at": _stored(stamp), "clean_history": 1 if clean else 0, "total_redactions": made, "session_metadata": _dump({"clean_history": clean})})
    out: dict[str, Any] = {"id": _sid(ident), "sessionId": session, "cleanHistory": clean, "redactedVersions": numbers if clean else [row[spec["version"]]]}
    for section in ("body", "title"):
        if kw.get(section) is not None:
            out[section] = {"redactions": results[section]}
    return out


def redact_content_in_a_confluence_page(tk, id, **kw):
    return _redact(tk, "redact_content_in_a_confluence_page", "page", id, kw)


def redact_content_in_a_confluence_blog_post(tk, id, **kw):
    return _redact(tk, "redact_content_in_a_confluence_blog_post", "blogpost", id, kw)


# ======================================================================================================
# Content ids to content types
# ======================================================================================================
_TYPE_ORDER = ("page", "blogpost", "attachment", "custom-content", "footer-comment", "inline-comment", "whiteboard", "database", "folder", "embed")


def convert_content_ids_to_content_types(tk, contentIds, **kw):
    """POST /content/convert-ids-to-types. Ids repeat across the types of this data, so an id maps to the first
    type (in the order page, blogpost, attachment, custom-content, footer-comment, inline-comment, whiteboard,
    database, folder, embed) in which the acting user can see a record with that id; otherwise to null."""
    me = _me(tk, "convert_content_ids_to_content_types")
    if not isinstance(contentIds, list) or not contentIds:
        raise validation_error("contentIds must be a non-empty list of content ids.", field="contentIds")
    results: dict[str, Any] = {}
    for item in contentIds:
        text = str(item).strip()
        found = None
        if isinstance(item, (int, str)) and not isinstance(item, bool) and re.fullmatch(r"(att)?\d{1,15}", text):
            number = int(text[3:] if text.startswith("att") else text)
            for kind in (("attachment",) if text.startswith("att") else _TYPE_ORDER):
                if _sees(me, kind, _get(tk, kind, number)):
                    found = kind
                    break
        results[text] = found
    return {"results": results}


# ======================================================================================================
# The content property tools: one per kind of content and operation, all served by the functions above
# ======================================================================================================


def get_content_properties_for_attachment(tk, attachment_id, **kw):
    return _prop_list(tk, "get_content_properties_for_attachment", "attachment", attachment_id, "attachment_id", kw)


def create_content_property_for_attachment(tk, attachment_id, **kw):
    return _prop_create(tk, "create_content_property_for_attachment", "attachment", attachment_id, "attachment_id", kw)


def delete_content_property_for_attachment_by_id(tk, attachment_id, property_id, **kw):
    return _prop_delete(tk, "delete_content_property_for_attachment_by_id", "attachment", attachment_id, "attachment_id", property_id)


def get_content_property_for_blog_post_by_id(tk, blogpost_id, property_id, **kw):
    return _prop_get(tk, "get_content_property_for_blog_post_by_id", "blogpost", blogpost_id, "blogpost_id", property_id)


def update_content_property_for_blog_post_by_id(tk, blogpost_id, property_id, **kw):
    return _prop_update(tk, "update_content_property_for_blog_post_by_id", "blogpost", blogpost_id, "blogpost_id", property_id, kw)


def get_content_properties_for_comment(tk, comment_id, **kw):
    return _prop_list(tk, "get_content_properties_for_comment", "comment", comment_id, "comment_id", kw)


def create_content_property_for_comment(tk, comment_id, **kw):
    return _prop_create(tk, "create_content_property_for_comment", "comment", comment_id, "comment_id", kw)


def get_content_property_for_comment_by_id(tk, comment_id, property_id, **kw):
    return _prop_get(tk, "get_content_property_for_comment_by_id", "comment", comment_id, "comment_id", property_id)


def update_content_property_for_comment_by_id(tk, comment_id, property_id, **kw):
    return _prop_update(tk, "update_content_property_for_comment_by_id", "comment", comment_id, "comment_id", property_id, kw)


def delete_content_property_for_comment_by_id(tk, comment_id, property_id, **kw):
    return _prop_delete(tk, "delete_content_property_for_comment_by_id", "comment", comment_id, "comment_id", property_id)


def get_content_properties_for_page(tk, page_id, **kw):
    return _prop_list(tk, "get_content_properties_for_page", "page", page_id, "page_id", kw)


def create_content_property_for_page(tk, page_id, **kw):
    return _prop_create(tk, "create_content_property_for_page", "page", page_id, "page_id", kw)


def get_content_property_for_page_by_id(tk, page_id, property_id, **kw):
    return _prop_get(tk, "get_content_property_for_page_by_id", "page", page_id, "page_id", property_id)


def update_content_property_for_page_by_id(tk, page_id, property_id, **kw):
    return _prop_update(tk, "update_content_property_for_page_by_id", "page", page_id, "page_id", property_id, kw)


def delete_content_property_for_page_by_id(tk, page_id, property_id, **kw):
    return _prop_delete(tk, "delete_content_property_for_page_by_id", "page", page_id, "page_id", property_id)


def get_content_properties_for_whiteboard(tk, id, **kw):
    return _prop_list(tk, "get_content_properties_for_whiteboard", "whiteboard", id, "id", kw)


def create_content_property_for_whiteboard(tk, id, **kw):
    return _prop_create(tk, "create_content_property_for_whiteboard", "whiteboard", id, "id", kw)


def get_content_property_for_whiteboard_by_id(tk, whiteboard_id, property_id, **kw):
    return _prop_get(tk, "get_content_property_for_whiteboard_by_id", "whiteboard", whiteboard_id, "whiteboard_id", property_id)


def update_content_property_for_whiteboard_by_id(tk, whiteboard_id, property_id, **kw):
    return _prop_update(tk, "update_content_property_for_whiteboard_by_id", "whiteboard", whiteboard_id, "whiteboard_id", property_id, kw)


def delete_content_property_for_whiteboard_by_id(tk, whiteboard_id, property_id, **kw):
    return _prop_delete(tk, "delete_content_property_for_whiteboard_by_id", "whiteboard", whiteboard_id, "whiteboard_id", property_id)


def get_content_properties_for_smart_link_in_the_content_tree(tk, id, **kw):
    return _prop_list(tk, "get_content_properties_for_smart_link_in_the_content_tree", "embed", id, "id", kw)


def create_content_property_for_smart_link_in_the_content_tree(tk, id, **kw):
    return _prop_create(tk, "create_content_property_for_smart_link_in_the_content_tree", "embed", id, "id", kw)


def get_content_property_for_smart_link_in_the_content_tree_by_id(tk, embed_id, property_id, **kw):
    return _prop_get(tk, "get_content_property_for_smart_link_in_the_content_tree_by_id", "embed", embed_id, "embed_id", property_id)


def update_content_property_for_smart_link_in_the_content_tree_by_id(tk, embed_id, property_id, **kw):
    return _prop_update(tk, "update_content_property_for_smart_link_in_the_content_tree_by_id", "embed", embed_id, "embed_id", property_id, kw)


def delete_content_property_for_smart_link_in_the_content_tree_by_id(tk, embed_id, property_id, **kw):
    return _prop_delete(tk, "delete_content_property_for_smart_link_in_the_content_tree_by_id", "embed", embed_id, "embed_id", property_id)


def get_content_properties_for_folder(tk, id, **kw):
    return _prop_list(tk, "get_content_properties_for_folder", "folder", id, "id", kw)


def create_content_property_for_folder(tk, id, **kw):
    return _prop_create(tk, "create_content_property_for_folder", "folder", id, "id", kw)


def get_content_property_for_folder_by_id(tk, folder_id, property_id, **kw):
    return _prop_get(tk, "get_content_property_for_folder_by_id", "folder", folder_id, "folder_id", property_id)


def update_content_property_for_folder_by_id(tk, folder_id, property_id, **kw):
    return _prop_update(tk, "update_content_property_for_folder_by_id", "folder", folder_id, "folder_id", property_id, kw)


def delete_content_property_for_folder_by_id(tk, folder_id, property_id, **kw):
    return _prop_delete(tk, "delete_content_property_for_folder_by_id", "folder", folder_id, "folder_id", property_id)


def delete_content_property_for_blogpost_by_id(tk, blogpost_id, property_id, **kw):
    return _prop_delete(tk, "delete_content_property_for_blogpost_by_id", "blogpost", blogpost_id, "blogpost_id", property_id)


def create_content_property_for_blog_post(tk, blogpost_id, **kw):
    return _prop_create(tk, "create_content_property_for_blog_post", "blogpost", blogpost_id, "blogpost_id", kw)


def get_content_properties_for_blog_post(tk, blogpost_id, **kw):
    return _prop_list(tk, "get_content_properties_for_blog_post", "blogpost", blogpost_id, "blogpost_id", kw)


def update_content_property_for_attachment_by_id(tk, attachment_id, property_id, **kw):
    return _prop_update(tk, "update_content_property_for_attachment_by_id", "attachment", attachment_id, "attachment_id", property_id, kw)


def get_content_property_for_attachment_by_id(tk, attachment_id, property_id, **kw):
    return _prop_get(tk, "get_content_property_for_attachment_by_id", "attachment", attachment_id, "attachment_id", property_id)


def get_content_property_for_custom_content_by_id(tk, custom_content_id, property_id, **kw):
    return _prop_get(tk, "get_content_property_for_custom_content_by_id", "custom-content", custom_content_id, "custom_content_id", property_id)


def delete_content_property_for_custom_content_by_id(tk, custom_content_id, property_id, **kw):
    return _prop_delete(tk, "delete_content_property_for_custom_content_by_id", "custom-content", custom_content_id, "custom_content_id", property_id)


def create_content_property_for_custom_content(tk, custom_content_id, **kw):
    return _prop_create(tk, "create_content_property_for_custom_content", "custom-content", custom_content_id, "custom_content_id", kw)


def update_content_property_for_custom_content_by_id(tk, custom_content_id, property_id, **kw):
    return _prop_update(tk, "update_content_property_for_custom_content_by_id", "custom-content", custom_content_id, "custom_content_id", property_id, kw)


def get_content_properties_for_custom_content(tk, custom_content_id, **kw):
    return _prop_list(tk, "get_content_properties_for_custom_content", "custom-content", custom_content_id, "custom_content_id", kw)


def get_content_properties_for_database(tk, id, **kw):
    return _prop_list(tk, "get_content_properties_for_database", "database", id, "id", kw)


def create_content_property_for_database(tk, id, **kw):
    return _prop_create(tk, "create_content_property_for_database", "database", id, "id", kw)


def get_content_property_for_database_by_id(tk, database_id, property_id, **kw):
    return _prop_get(tk, "get_content_property_for_database_by_id", "database", database_id, "database_id", property_id)


def update_content_property_for_database_by_id(tk, database_id, property_id, **kw):
    return _prop_update(tk, "update_content_property_for_database_by_id", "database", database_id, "database_id", property_id, kw)


def delete_content_property_for_database_by_id(tk, database_id, property_id, **kw):
    return _prop_delete(tk, "delete_content_property_for_database_by_id", "database", database_id, "database_id", property_id)
