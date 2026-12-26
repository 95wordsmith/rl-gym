"""Tools of the Slack gym.

IMPORTANT - how this file came to be: the gym was imported from the *published definitions* of 257 tools
(names, descriptions, parameters) and one seed database. The code of the original tool server was not
available, so what each tool does is a reconstruction from those definitions, from the data and from the
Slack Web API the definitions follow. Where the definitions leave something open, the choice made here is
written down in the README ("How the tools behave in this gym").

House rules that every tool follows
-----------------------------------
* **One organization.** The acting user belongs to a workspace (``slack_users.team_id``) of an Enterprise
  Grid organization (``slack_teams.enterprise_id``). The tools work inside that organization: its
  workspaces, their users and their records. A record of another organization is ``NOT_FOUND``. The
  workspace of a record (``team_id``) decides where it belongs; the ``enterprise_id`` columns of the seed
  contradict ``slack_teams`` and are not used for that.
* **Conversations.** The seed has no member list, so membership is read from what the data shows: a person
  is a member of a conversation they created, posted in, pinned, reacted or starred in or scheduled a
  message for, until a join / leave / invite / kick is recorded in ``slack_channel_members``. Both are
  combined in the view ``slack_channel_membership``. The acting user reaches the conversations of the
  organization's workspaces, those shared into them (``shared_team_ids``) and those they are a member of.
  Private channels and direct messages exist only for their members; the ``admin_*`` tools reach every
  channel of the organization.
* **Who may do what.** ``is_admin`` / ``is_owner`` / ``is_primary_owner`` of the acting user's row open the
  ``admin_*`` tools for the whole organization. ``is_restricted`` / ``is_ultra_restricted`` mark guests (an
  admin or owner is never treated as a guest).
* **Errors.** The platform's error codes are used; the message starts with the error word of the Slack API
  (``channel_not_found: ...``) and ``details.slack_error`` repeats it.
* **Results** have the shape of the Slack Web API answer without its ``ok`` field (the platform's envelope
  carries it). Lists continue with ``response_metadata.next_cursor`` or with ``paging``.
* **Time** is the episode clock. Message timestamps (``ts``) are made from it and are unique.
* **Nothing leaves the environment.** No notification, e-mail, webhook, modal, file content or call is
  delivered; what the database can record is recorded and the result says so.
* A tool that fails changes nothing.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
from datetime import UTC, datetime
from typing import Any

from rlgym_sdk import ErrorCode, ToolError

NOT_SENT = "Recorded only: this environment delivers no notification, e-mail, webhook, modal, file content or call."
WORKSPACE_URL = "https://{domain}.slack.com/"
_ID = re.compile(r"^[A-Z][A-Z0-9_-]{2,}$")
_CHANNEL_NAME = re.compile(r"^[a-z0-9_-]{1,80}$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_TS = re.compile(r"^\d{1,12}(\.\d{1,6})?$")
_B36 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


# ======================================================================================================
# Errors
# ======================================================================================================
def _fail(code: Any, word: str, text: str, **details: Any) -> ToolError:
    return ToolError(code, f"{word}: {text}", {"slack_error": word, **details})


def _missing(word: str, text: str, **details: Any) -> ToolError:
    return _fail(ErrorCode.NOT_FOUND, word, text, **details)


def _denied(word: str, text: str, **details: Any) -> ToolError:
    return _fail(ErrorCode.PERMISSION_DENIED, word, text, **details)


def _bad(word: str, text: str, **details: Any) -> ToolError:
    return _fail(ErrorCode.VALIDATION_ERROR, word, text, **details)


def _state(word: str, text: str, **details: Any) -> ToolError:
    return _fail(ErrorCode.INVALID_TRANSITION, word, text, **details)


def _clash(word: str, text: str, **details: Any) -> ToolError:
    return _fail(ErrorCode.CONFLICT, word, text, **details)


def _over(word: str, text: str, **details: Any) -> ToolError:
    return _fail(ErrorCode.LIMIT_EXCEEDED, word, text, **details)


# ======================================================================================================
# Small helpers
# ======================================================================================================
def _j(value: Any, fallback: Any = None) -> Any:
    """A JSON column as a Python value (``null``, an empty text and broken JSON give ``fallback``)."""
    if isinstance(value, (dict, list)):
        return value
    if value in (None, ""):
        return fallback
    try:
        found = json.loads(value)
    except (TypeError, ValueError):
        try:  # some seed columns hold Python-style lists: ['C123']
            found = json.loads(str(value).replace("'", '"'))
        except (TypeError, ValueError):
            return fallback
    return fallback if found is None else found


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _b(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "y", "on")
    return bool(value)


def _text(value: Any, field: str, *, required: bool = True, limit: int | None = None, word: str = "invalid_arguments") -> str | None:
    """A trimmed text argument; an empty one is ``None`` (or an error when it is required)."""
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise _bad(word, f"{field} must not be empty.", field=field)
        return None
    if not isinstance(value, str):
        raise _bad(word, f"{field} must be text.", field=field)
    text = value.strip()
    if limit is not None and len(text) > limit:
        raise _bad("too_long", f"{field} must be at most {limit} characters long.", field=field, length=len(text), limit=limit)
    return text


def _ids(value: Any, field: str, *, required: bool = True, maximum: int | None = None) -> list[str]:
    """A list of ids given as a JSON array or as comma-separated text; duplicates are dropped, order is kept."""
    if isinstance(value, str):
        value = [part for part in value.split(",")]
    if value is None:
        value = []
    if not isinstance(value, (list, tuple)):
        raise _bad("invalid_arguments", f"{field} must be a list of ids.", field=field)
    found: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise _bad("invalid_arguments", f"{field} must hold ids as text.", field=field)
        item = item.strip()
        if item and item not in found:
            found.append(item)
    if required and not found:
        raise _bad("invalid_arguments", f"{field} must name at least one id.", field=field)
    if maximum is not None and len(found) > maximum:
        raise _over("too_many_ids", f"{field} takes at most {maximum} ids.", field=field, given=len(found), limit=maximum)
    return found


def _one_of(value: Any, allowed: tuple[str, ...], field: str, default: str | None = None) -> str:
    if value is None and default is not None:
        return default
    for word in allowed:
        if isinstance(value, str) and value.strip().lower() == word.lower():
            return word
    raise _bad("invalid_arguments", f"{field} must be one of: {', '.join(allowed)}.", field=field, value=value, allowed=list(allowed))


def _done(note: str, /, **fields: Any) -> dict[str, Any]:
    """The answer of a method that Slack answers with a bare ``ok``: it names what was changed."""
    return {**fields, ("note" if "message" in fields else "message"): note}


def _recorded(note: str, /, **fields: Any) -> dict[str, Any]:
    """The answer of a method that reaches the outside world in Slack and is only recorded here."""
    return {**fields, ("note" if "message" in fields else "message"): note, "delivery": NOT_SENT}


# ---------------------------------------------------------------------------------------------- time
def _epoch(tk) -> int:
    return int(tk.ctx.now().timestamp())


def _stamp(tk) -> str:
    """Now, the way the seed writes ``created_at`` / ``updated_at``."""
    return tk.ctx.now().strftime("%Y-%m-%d %H:%M:%S")


def _iso(tk) -> str:
    return tk.ctx.now().strftime("%Y-%m-%dT%H:%M:%S")


def _to_epoch(value: Any) -> int | None:
    """Seconds since 1970 from a stored moment: a number, ``2025-03-09 12:14:16`` or ISO-8601 (read as UTC)."""
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value).strip()
    if re.fullmatch(r"\d+(\.\d+)?", text):
        return int(float(text))
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00").replace(" ", "T", 1))
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return int(moment.timestamp())


def _from_epoch(seconds: Any) -> str:
    return datetime.fromtimestamp(int(seconds), UTC).strftime("%Y-%m-%d %H:%M:%S")


def _when(value: Any, field: str) -> int:
    """A moment given as a Unix timestamp (number or text); anything else is refused."""
    if isinstance(value, bool) or value in (None, ""):
        raise _bad("invalid_arguments", f"{field} must be a Unix timestamp in seconds.", field=field)
    try:
        return int(float(str(value).strip()))
    except ValueError:
        raise _bad("invalid_arguments", f"{field} must be a Unix timestamp in seconds.", field=field, value=value) from None


# ---------------------------------------------------------------------------------------------- ids
def _new_id(tk, prefix: str, table: str, column: str = "id", length: int = 11) -> str:
    """A new Slack-style id (``C`` + letters and digits). It follows from a counter kept in the database."""
    for _ in range(200):
        number = tk.ctx.ids.next_int(f"slack:{table}.{column}", table="", start=1)
        value = int(hashlib.sha256(f"{table}.{column}:{number}".encode()).hexdigest(), 16)
        body = ""
        while len(body) < length - len(prefix):
            value, digit = divmod(value, 36)
            body += _B36[digit]
        candidate = prefix + body
        if not tk.db.exists(f'SELECT 1 FROM "{table}" WHERE "{column}" = :v', {"v": candidate}):
            return candidate
    raise RuntimeError(f"could not make an unused id for {table}.{column}")


# ---------------------------------------------------------------------------------------------- paging
def _cursor_of(offset: int) -> str:
    return base64.urlsafe_b64encode(f"offset:{offset}".encode()).decode("ascii")


def _offset_of(cursor: Any) -> int:
    if cursor in (None, ""):
        return 0
    try:
        text = base64.urlsafe_b64decode(str(cursor).encode("ascii")).decode("ascii")
        if not text.startswith("offset:"):
            raise ValueError(text)
        return max(0, int(text[7:]))
    except (ValueError, UnicodeError):
        raise _bad("invalid_cursor", "cursor must be a next_cursor value returned by an earlier call of this tool.", field="cursor") from None


def _page(items: list[Any], cursor: Any = None, limit: Any = None, *, default: int = 100, maximum: int = 1000) -> tuple[list[Any], str]:
    """One page of ``items`` and the cursor of the next page ("" when there is none)."""
    size = default if limit is None else int(limit)
    if size < 1 or size > maximum:
        raise _bad("invalid_limit", f"limit must be between 1 and {maximum}.", field="limit", value=limit)
    start = _offset_of(cursor)
    chunk = items[start : start + size]
    return chunk, (_cursor_of(start + size) if start + size < len(items) else "")


def _listed(key: str, items: list[Any], cursor: Any = None, limit: Any = None, *, default: int = 100, maximum: int = 1000, **more: Any) -> dict[str, Any]:
    chunk, following = _page(items, cursor, limit, default=default, maximum=maximum)
    return {key: chunk, **more, "response_metadata": {"next_cursor": following}}


def _numbered(items: list[Any], page: Any = None, count: Any = None, *, default: int = 20, maximum: int = 1000) -> tuple[list[Any], dict[str, int]]:
    """Page-number paging (``page`` / ``count``) as the older Slack methods do it."""
    size = default if count is None else int(count)
    number = 1 if page is None else int(page)
    if size < 1 or size > maximum:
        raise _bad("invalid_arguments", f"count must be between 1 and {maximum}.", field="count", value=count)
    if number < 1:
        raise _bad("invalid_arguments", "page must be 1 or more.", field="page", value=page)
    pages = max(1, -(-len(items) // size))
    return items[(number - 1) * size : number * size], {"count": size, "total": len(items), "page": number, "pages": pages}


# ======================================================================================================
# The acting user, the organization and its workspaces
# ======================================================================================================
def _me(tk) -> dict[str, Any]:
    """The acting user with their workspace, their organization and what their flags allow."""
    row = tk.db.one("SELECT * FROM slack_users WHERE id = :id", {"id": str(tk.principal_id())})
    if row is None:
        raise _denied("invalid_auth", "The signed-in user is not in the data of this environment.")
    if _b(row.get("deleted")) or _b(row.get("is_deactivated")):
        raise _denied("account_inactive", "The signed-in user has been deactivated.", user=row["id"])
    team = tk.db.one("SELECT * FROM slack_teams WHERE id = :id", {"id": row["team_id"]}) or {"id": row["team_id"]}
    enterprise = team.get("enterprise_id")
    teams = [found["id"] for found in tk.db.query("SELECT id FROM slack_teams WHERE enterprise_id = :e ORDER BY id", {"e": enterprise})] if enterprise else [row["team_id"]]
    owner = _b(row.get("is_owner")) or _b(row.get("is_primary_owner"))
    admin = owner or _b(row.get("is_admin"))
    return {
        "id": row["id"],
        "row": row,
        "team": row["team_id"],
        "team_row": team,
        "ent": enterprise,
        "teams": teams,
        "admin": admin,
        "owner": owner,
        "primary": _b(row.get("is_primary_owner")),
        "guest": not admin and (_b(row.get("is_restricted")) or _b(row.get("is_ultra_restricted"))),
        "bot": _b(row.get("is_bot")),
    }


def _admin(tk, what: str = "This method") -> dict[str, Any]:
    """The acting user, who must be an admin or owner of the organization."""
    actor = _me(tk)
    if not actor["admin"]:
        raise _denied("not_an_admin", f"{what} is reserved for admins and owners of the organization.", user=actor["id"])
    return actor


def _owner(tk, what: str = "This method") -> dict[str, Any]:
    actor = _me(tk)
    if not actor["owner"]:
        raise _denied("not_an_owner", f"{what} is reserved for owners of the organization.", user=actor["id"])
    return actor


def _no_guest(actor: dict[str, Any], what: str) -> None:
    if actor["guest"]:
        raise _denied("restricted_action", f"Guests may not {what}.", user=actor["id"])


def _team(tk, actor: dict[str, Any], team_id: Any = None, field: str = "team_id") -> str:
    """A workspace of the acting user's organization (their own when none is named)."""
    if team_id in (None, ""):
        return actor["team"]
    if not isinstance(team_id, str) or team_id.strip() not in actor["teams"]:
        raise _missing("team_not_found", f"No workspace {team_id!r} in your organization.", field=field, id=team_id)
    return team_id.strip()


def _team_row(tk, team_id: str) -> dict[str, Any]:
    return tk.db.one("SELECT * FROM slack_teams WHERE id = :id", {"id": team_id}) or {}


def _enterprise(tk, actor: dict[str, Any], enterprise_id: Any = None, field: str = "enterprise_id") -> str | None:
    """The organization itself; naming another one is refused."""
    if enterprise_id in (None, ""):
        return actor["ent"]
    if enterprise_id != actor["ent"]:
        raise _missing("enterprise_not_found", f"{enterprise_id!r} is not your organization.", field=field, id=enterprise_id)
    return actor["ent"]


def _in_teams(actor: dict[str, Any], column: str = "team_id") -> tuple[str, dict[str, Any]]:
    """SQL condition and parameters for "this column names a workspace of the organization"."""
    names = [f":org{index}" for index in range(len(actor["teams"]))]
    return f"{column} IN ({', '.join(names)})", {f"org{index}": team for index, team in enumerate(actor["teams"])}


def _org_rows(tk, actor: dict[str, Any], table: str, *, where: str = "1 = 1", params: dict[str, Any] | None = None, order: str = "id", team: str | None = None, column: str = "team_id") -> list[dict[str, Any]]:
    """The rows of a table that belong to the organization (or to one of its workspaces)."""
    if team is not None:
        condition, values = f"{column} = :team_only", {"team_only": team}
    else:
        condition, values = _in_teams(actor, column)
    return tk.db.query(f'SELECT * FROM "{table}" WHERE {condition} AND ({where}) ORDER BY {order}', {**values, **(params or {})})


def _org_row(tk, actor: dict[str, Any], table: str, key: Any, word: str, what: str, *, column: str = "id", field: str | None = None, team_column: str = "team_id") -> dict[str, Any]:
    """One row of the organization by key, or ``NOT_FOUND`` with Slack's error word."""
    condition, values = _in_teams(actor, team_column)
    row = tk.db.one(f'SELECT * FROM "{table}" WHERE "{column}" = :key AND {condition}', {"key": key, **values}) if isinstance(key, (str, int)) else None
    if row is None:
        raise _missing(word, f"No {what} {key!r} in your organization.", field=field or column, id=key)
    return row


# ======================================================================================================
# Users
# ======================================================================================================
PROFILE_PRIVATE = ("email", "phone")


def _profile(row: dict[str, Any]) -> dict[str, Any]:
    """The profile of a user as tools return it: without e-mail address and phone number."""
    data = _j(row.get("profile_data"), {})
    data = data if isinstance(data, dict) else {}
    shown = {key: value for key, value in data.items() if key not in PROFILE_PRIVATE}
    shown.setdefault("real_name", row.get("real_name"))
    shown.setdefault("display_name", "")
    return shown


def _user_out(row: dict[str, Any], *, locale: bool = False) -> dict[str, Any]:
    result = {
        "id": row["id"],
        "team_id": row.get("team_id"),
        "name": row.get("name"),
        "real_name": row.get("real_name"),
        "deleted": _b(row.get("deleted")) or _b(row.get("is_deactivated")),
        "color": row.get("color"),
        "tz": row.get("tz"),
        "tz_label": row.get("tz_label"),
        "profile": _profile(row),
        "is_admin": _b(row.get("is_admin")),
        "is_owner": _b(row.get("is_owner")),
        "is_primary_owner": _b(row.get("is_primary_owner")),
        "is_restricted": _b(row.get("is_restricted")),
        "is_ultra_restricted": _b(row.get("is_ultra_restricted")),
        "is_bot": _b(row.get("is_bot")),
        "is_app_user": _b(row.get("is_app_user")),
        "is_email_confirmed": _b(row.get("is_email_confirmed")),
        "who_can_share_contact_card": row.get("who_can_share_contact_card"),
        "updated": _to_epoch(row.get("updated")),
    }
    if locale:
        result["locale"] = "en-US"
    return result


def _active(row: dict[str, Any]) -> bool:
    return not (_b(row.get("deleted")) or _b(row.get("is_deactivated")))


def _org_user(tk, actor: dict[str, Any], user_id: Any, field: str = "user", *, active: bool = False, team: str | None = None) -> dict[str, Any]:
    """A user of the organization (of one workspace when ``team`` is given)."""
    row = tk.db.one("SELECT * FROM slack_users WHERE id = :id", {"id": user_id}) if isinstance(user_id, str) else None
    if row is None or row["team_id"] not in actor["teams"] or (team is not None and row["team_id"] != team):
        where = f"workspace {team}" if team else "your organization"
        raise _missing("user_not_found", f"No user {user_id!r} in {where}.", field=field, id=user_id)
    if active and not _active(row):
        raise _state("user_disabled", f"User {user_id} has been deactivated.", field=field, id=user_id)
    return row


def _user(tk, actor: dict[str, Any], user_id: Any, field: str = "user") -> dict[str, Any]:
    """A user the acting user can see: of the organization, or a member of a conversation in their reach."""
    row = tk.db.one("SELECT * FROM slack_users WHERE id = :id", {"id": user_id}) if isinstance(user_id, str) else None
    if row is not None and row["team_id"] not in actor["teams"]:
        shared = {found["channel_id"] for found in tk.db.query("SELECT channel_id FROM slack_channel_membership WHERE user_id = :u", {"u": row["id"]})}
        if not shared & set(_reach(tk, actor)):
            row = None
    if row is None:
        raise _missing("user_not_found", f"No user {user_id!r} that you can see.", field=field, id=user_id)
    return row


# ======================================================================================================
# Conversations
# ======================================================================================================
def _kind(row: dict[str, Any]) -> str:
    if _b(row.get("is_im")):
        return "im"
    if _b(row.get("is_mpim")):
        return "mpim"
    return "private_channel" if _b(row.get("is_private")) else "public_channel"


def _reach(tk, actor: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Every conversation in the acting user's reach, by id. ``_org`` marks those the organization holds."""
    if "reach" not in actor:
        mine = {row["channel_id"] for row in tk.db.query("SELECT channel_id FROM slack_channel_membership WHERE user_id = :u", {"u": actor["id"]})}
        teams = set(actor["teams"])
        found: dict[str, dict[str, Any]] = {}
        for row in tk.db.query("SELECT * FROM slack_channels WHERE deleted_at IS NULL ORDER BY id"):
            held = row.get("team_id") in teams or bool(teams & set(_j(row.get("shared_team_ids"), []) or []))
            if held or row["id"] in mine:
                found[row["id"]] = {**row, "_org": held, "_member": row["id"] in mine}
        actor["reach"] = found
    return actor["reach"]


def _members(tk, channel_id: str) -> list[str]:
    return [row["user_id"] for row in tk.db.query("SELECT user_id FROM slack_channel_membership WHERE channel_id = :c ORDER BY user_id", {"c": channel_id})]


def _is_member(tk, channel_id: str, user_id: str) -> bool:
    return tk.db.exists("SELECT 1 FROM slack_channel_membership WHERE channel_id = :c AND user_id = :u", {"c": channel_id, "u": user_id})


def _set_member(tk, channel_id: str, user_id: str, member: bool, by: str | None = None) -> None:
    """Record a join / invite (``member``) or a leave / kick in ``slack_channel_members``."""
    values = {"is_member": 1 if member else 0, "changed_by": by or user_id, "changed_at": _stamp(tk)}
    if tk.db.exists("SELECT 1 FROM slack_channel_members WHERE channel_id = :c AND user_id = :u", {"c": channel_id, "u": user_id}):
        tk.db.update("slack_channel_members", values, {"channel_id": channel_id, "user_id": user_id})
    else:
        tk.db.insert("slack_channel_members", {"channel_id": channel_id, "user_id": user_id, **values})


def _keep_member(tk, channel_id: str, user_id: str) -> None:
    """Before a row that shows somebody's membership is removed: write the membership down, so it stays."""
    if _is_member(tk, channel_id, user_id) and not tk.db.exists("SELECT 1 FROM slack_channel_members WHERE channel_id = :c AND user_id = :u", {"c": channel_id, "u": user_id}):
        _set_member(tk, channel_id, user_id, True)


def _chan(tk, actor: dict[str, Any], channel: Any, field: str = "channel", *, member: bool = False, write: bool = False, admin: bool = False, kinds: tuple[str, ...] | None = None) -> dict[str, Any]:
    """A conversation the acting user reaches.

    ``admin`` - an ``admin_*`` tool: every channel the organization holds, also private ones.
    ``member`` - the acting user must be a member (``not_in_channel``).
    ``write`` - the conversation must not be archived (``is_archived``).
    """
    row = _reach(tk, actor).get(channel) if isinstance(channel, str) else None
    if row is not None and admin and not row["_org"]:
        row = None
    if row is not None and not admin and _kind(row) != "public_channel" and not row["_member"]:
        row = None
    if row is None:
        raise _missing("channel_not_found", f"No conversation {channel!r} that you can reach.", field=field, id=channel)
    if kinds is not None and _kind(row) not in kinds:
        raise _bad("method_not_supported_for_channel_type", f"This method does not work on a {_kind(row).replace('_', ' ')}.", field=field, id=channel, channel_type=_kind(row))
    if member and not row["_member"]:
        raise _denied("not_in_channel", f"You are not a member of {row.get('name') or row['id']}; join it or have yourself invited first.", field=field, id=channel)
    if write and _b(row.get("is_archived")):
        raise _state("is_archived", f"Conversation {row.get('name') or row['id']} is archived.", field=field, id=channel)
    return row


def _chan_out(tk, actor: dict[str, Any], row: dict[str, Any], *, num_members: bool = False, locale: bool = False) -> dict[str, Any]:
    kind = _kind(row)
    result: dict[str, Any] = {
        "id": row["id"],
        "name": row.get("name"),
        "name_normalized": row.get("name_normalized") or row.get("name"),
        "team_id": row.get("team_id"),
        "is_channel": kind in ("public_channel", "private_channel"),
        "is_group": False,
        "is_im": kind == "im",
        "is_mpim": kind == "mpim",
        "is_private": kind != "public_channel",
        "is_archived": _b(row.get("is_archived")),
        "is_general": _b(row.get("is_general")),
        "is_shared": _b(row.get("is_shared")),
        "is_org_shared": _b(row.get("is_org_shared")),
        "is_ext_shared": _b(row.get("is_ext_shared")),
        "is_pending_ext_shared": _b(row.get("is_pending_ext_shared")),
        "shared_team_ids": _j(row.get("shared_team_ids"), []),
        "pending_connected_team_ids": _j(row.get("pending_connected_team_ids"), []),
        "creator": row.get("creator"),
        "created": _to_epoch(row.get("created_at")),
        "updated": _to_epoch(row.get("updated_at")),
        "topic": _j(row.get("topic"), {"value": "", "creator": "", "last_set": 0}),
        "purpose": _j(row.get("purpose"), {"value": "", "creator": "", "last_set": 0}),
        "previous_names": _j(row.get("previous_names"), []),
        "is_member": row["_member"] if "_member" in row else _is_member(tk, row["id"], actor["id"]),
    }
    if kind == "im":
        others = [user for user in _members(tk, row["id"]) if user != actor["id"]]
        result["user"] = others[0] if others else row.get("user_id")
    if num_members:
        result["num_members"] = len(_members(tk, row["id"]))
    if locale:
        result["locale"] = row.get("locale")
    return result


def _channel_types(types: Any, default: str = "public_channel") -> set[str]:
    words = [word.strip() for word in str(types if types not in (None, "") else default).split(",") if word.strip()]
    unknown = [word for word in words if word not in ("public_channel", "private_channel", "mpim", "im")]
    if unknown:
        raise _bad("invalid_types", "types must be a comma-separated list of public_channel, private_channel, mpim and im.", field="types", value=types)
    return set(words)


def _channels_of_team(tk, actor: dict[str, Any], team: str) -> list[dict[str, Any]]:
    """The conversations of one workspace the acting user can see: its public ones and those they are in.

    A conversation of another organization the acting user belongs to counts for their own workspace.
    """
    found = []
    for row in _reach(tk, actor).values():
        here = row.get("team_id") == team or team in (_j(row.get("shared_team_ids"), []) or []) or team in (_j(row.get("internal_team_ids"), []) or []) or (team == actor["team"] and not row["_org"])
        if here and (_kind(row) == "public_channel" or row["_member"]):
            found.append(row)
    return sorted(found, key=lambda row: (str(row.get("name") or ""), row["id"]))


def _name_free(tk, name: str, team: str, *, but: str | None = None) -> None:
    taken = tk.db.one("SELECT id FROM slack_channels WHERE team_id = :t AND LOWER(name) = :n AND deleted_at IS NULL AND id != :but", {"t": team, "n": name.lower(), "but": but or ""})
    if taken is not None:
        raise _clash("name_taken", f"Workspace {team} already has a channel named {name!r}.", field="name", name=name, channel=taken["id"])


def _channel_name(value: Any, field: str = "name") -> str:
    name = _text(value, field, word="invalid_name_required") or ""
    name = name.lstrip("#")
    if not _CHANNEL_NAME.match(name):
        raise _bad("invalid_name_specials", f"{field} may hold lowercase letters, digits, hyphens and underscores only (at most 80 characters).", field=field, value=value)
    return name


# ======================================================================================================
# Messages
# ======================================================================================================
def _ts(value: Any) -> str:
    """A stored timestamp the way Slack writes it: seconds, a dot and six digits."""
    return f"{float(value):.6f}"


def _ts_arg(value: Any, field: str = "ts") -> float:
    if not isinstance(value, (str, int, float)) or isinstance(value, bool) or not _TS.match(str(value).strip()):
        raise _bad("invalid_ts", f"{field} must be a message timestamp such as 1758715585.324696.", field=field, value=value)
    return float(str(value).strip())


def _new_ts(tk) -> float:
    """A timestamp for a new message: the clock's second plus a running number, unused so far."""
    second = _epoch(tk)
    count = tk.db.scalar("SELECT COUNT(*) FROM slack_messages WHERE ts >= :a AND ts < :b", {"a": second, "b": second + 1}) or 0
    count += tk.db.scalar("SELECT COUNT(*) FROM slack_ephemeral_messages WHERE CAST(ts AS REAL) >= :a AND CAST(ts AS REAL) < :b", {"a": second, "b": second + 1}) or 0
    for step in range(int(count) + 1, 9999):
        candidate = float(f"{second}.{step * 100:06d}")
        if not tk.db.exists("SELECT 1 FROM slack_messages WHERE ts = :ts", {"ts": candidate}) and not tk.db.exists("SELECT 1 FROM slack_ephemeral_messages WHERE CAST(ts AS REAL) = :ts", {"ts": candidate}):
            return candidate
    raise RuntimeError("could not make an unused message timestamp")


def _msg(tk, channel_id: str, ts: Any, field: str = "ts", *, word: str = "message_not_found") -> dict[str, Any]:
    row = tk.db.one("SELECT * FROM slack_messages WHERE channel = :c AND ts = :ts", {"c": channel_id, "ts": _ts_arg(ts, field)})
    if row is None or _b(row.get("hidden")):
        raise _missing(word, f"No message {ts} in conversation {channel_id}.", field=field, id=str(ts), channel=channel_id)
    return row


def _replies(tk, channel_id: str, ts: Any) -> list[dict[str, Any]]:
    return tk.db.query("SELECT * FROM slack_messages WHERE channel = :c AND thread_ts = :ts AND ts != :ts AND COALESCE(hidden, 0) = 0 ORDER BY ts", {"c": channel_id, "ts": float(ts)})


def _reactions_of(tk, channel_id: str, ts: Any) -> list[dict[str, Any]]:
    """Reactions on a message, grouped by emoji in the order they were first given."""
    grouped: dict[str, list[str]] = {}
    for row in tk.db.query("SELECT name, user FROM slack_reactions WHERE channel = :c AND ABS(CAST(message_ts AS REAL) - :ts) < 0.00005 ORDER BY created_at, id", {"c": channel_id, "ts": float(ts)}):
        grouped.setdefault(row["name"], [])
        if row["user"] not in grouped[row["name"]]:
            grouped[row["name"]].append(row["user"])
    return [{"name": name, "users": users, "count": len(users)} for name, users in grouped.items()]


def _msg_out(tk, row: dict[str, Any], *, thread: bool = True) -> dict[str, Any]:
    """A message as Slack shows it. Thread figures are counted from the replies that exist."""
    result: dict[str, Any] = {"type": "message", "user": row.get("user"), "text": row.get("text") or "", "ts": _ts(row["ts"])}
    if row.get("subtype") not in (None, "", "user"):
        result["subtype"] = row["subtype"]
    author = tk.db.one("SELECT team_id FROM slack_users WHERE id = :id", {"id": row.get("user")})
    if author:
        result["team"] = author["team_id"]
    for column in ("blocks", "attachments", "metadata"):
        value = _j(row.get(column))
        if value:
            result[column] = value
    if row.get("edited_ts"):
        result["edited"] = {"user": row.get("edited_by") or row.get("user"), "ts": _ts(row["edited_ts"])}
    is_reply = row.get("thread_ts") is not None and float(row["thread_ts"]) != float(row["ts"])
    if is_reply:
        result["thread_ts"] = _ts(row["thread_ts"])
        result["parent_user_id"] = tk.db.scalar("SELECT user FROM slack_messages WHERE channel = :c AND ts = :ts", {"c": row["channel"], "ts": float(row["thread_ts"])})
    elif thread:
        replies = _replies(tk, row["channel"], row["ts"])
        if replies:
            users: list[str] = []
            for reply in replies:
                if reply["user"] not in users:
                    users.append(reply["user"])
            result.update({"thread_ts": _ts(row["ts"]), "reply_count": len(replies), "reply_users_count": len(users), "reply_users": users, "latest_reply": _ts(replies[-1]["ts"])})
    reactions = _reactions_of(tk, row["channel"], row["ts"])
    if reactions:
        result["reactions"] = reactions
    pin = tk.db.one("SELECT 1 AS x FROM slack_pins WHERE channel = :c AND ABS(CAST(message_ts AS REAL) - :ts) < 0.00005 AND is_active = 1", {"c": row["channel"], "ts": float(row["ts"])})
    if pin:
        result["pinned_to"] = [row["channel"]]
    return result


def _check_content(text: Any, blocks: Any, attachments: Any, *, limit: int = 40000) -> tuple[str, Any, Any]:
    """What a message says: text, blocks or attachments - at least one of them."""
    if text is not None and not isinstance(text, str):
        raise _bad("invalid_arguments", "text must be text.", field="text")
    for name, value in (("blocks", blocks), ("attachments", attachments)):
        if value is not None and not isinstance(value, list):
            raise _bad(f"invalid_{name}", f"{name} must be a JSON array.", field=name)
    if not (text or "").strip() and not blocks and not attachments:
        raise _bad("no_text", "Give text, blocks or attachments: a message needs something to say.", field="text")
    if text and len(text) > limit:
        raise _bad("msg_too_long", f"text must be at most {limit} characters long.", field="text", length=len(text), limit=limit)
    if blocks and len(blocks) > 50:
        raise _bad("invalid_blocks", "A message takes at most 50 blocks.", field="blocks", given=len(blocks))
    if attachments and len(attachments) > 100:
        raise _bad("too_many_attachments", "A message takes at most 100 attachments.", field="attachments", given=len(attachments))
    return (text or ""), (blocks or None), (attachments or None)


def _thread_parent(tk, channel_id: str, thread_ts: Any) -> float | None:
    """The parent a reply hangs on. A reply to a reply goes to the same thread."""
    if thread_ts in (None, ""):
        return None
    parent = _msg(tk, channel_id, thread_ts, "thread_ts", word="thread_not_found")
    return float(parent["thread_ts"]) if parent.get("thread_ts") is not None else float(parent["ts"])


def _allowed_by(tk, actor: dict[str, Any], rule: Any) -> bool:
    """Whether a conversation preference (``who_can_post``, ``can_thread``) lets the acting user through."""
    if not isinstance(rule, dict) or not (rule.get("type") or rule.get("user") or rule.get("subteam")):
        return True
    kinds = set(rule.get("type") or [])
    if actor["id"] in (rule.get("user") or []) or "everyone" in kinds:
        return True
    if ("regular" in kinds and not actor["guest"]) or ("ra" in kinds and actor["guest"]) or ({"admin", "org_admin"} & kinds and actor["admin"]) or ("owner" in kinds and actor["owner"]):
        return True
    for group in rule.get("subteam") or []:
        row = tk.db.one("SELECT user_ids FROM slack_user_groups WHERE id = :id AND is_active = 1", {"id": group})
        if row and actor["id"] in (_j(row.get("user_ids"), []) or []):
            return True
    return False


def _allowlist_ok(tk, channel_id: str, user: dict[str, Any]) -> bool:
    """A channel with an allowlist of groups for a workspace takes only members of those groups from that workspace."""
    rows = tk.db.query("SELECT group_id FROM slack_channel_restrictions WHERE channel_id = :c AND team_id = :t AND is_active = 1", {"c": channel_id, "t": user.get("team_id")})
    if not rows:
        return True
    for row in rows:
        group = tk.db.one("SELECT user_ids FROM slack_user_groups WHERE id = :id", {"id": row["group_id"]})
        if group and user["id"] in (_j(group.get("user_ids"), []) or []):
            return True
    return False


def _insert_message(tk, actor: dict[str, Any], channel: dict[str, Any], text: str, *, blocks: Any = None, attachments: Any = None, metadata: Any = None, thread_ts: float | None = None, subtype: str | None = None, user: str | None = None) -> dict[str, Any]:
    if not _allowed_by(tk, actor, (_j(channel.get("prefs"), {}) or {}).get("can_thread" if thread_ts is not None else "who_can_post")):
        raise _denied("restricted_action", f"Posting {'replies ' if thread_ts is not None else ''}in {channel.get('name') or channel['id']} is limited by the channel's posting permissions.", field="channel", id=channel["id"])
    ts = _new_ts(tk)
    now = _stamp(tk)
    tk.db.insert(
        "slack_messages",
        {
            "ts": ts,
            "channel": channel["id"],
            "user": user or actor["id"],
            "text": text,
            "thread_ts": thread_ts if thread_ts is not None else ts,
            "type": "message",
            "subtype": subtype,
            "hidden": 0,
            "blocks": _dump(blocks) if blocks else None,
            "attachments": _dump(attachments) if attachments else None,
            "metadata": _dump(metadata) if metadata else None,
            "created_at": now,
            "updated_at": now,
        },
    )
    return tk.db.one("SELECT * FROM slack_messages WHERE channel = :c AND ts = :ts", {"c": channel["id"], "ts": ts})


def _permalink(tk, channel: dict[str, Any], ts: Any, thread_ts: Any = None) -> str:
    """Where a message is found on the web: workspace domain, channel and timestamp, nothing else."""
    team = _team_row(tk, channel.get("team_id"))
    link = f"https://{team.get('domain') or 'workspace'}.slack.com/archives/{channel['id']}/p{_ts(ts).replace('.', '')}"
    if thread_ts is not None and float(thread_ts) != float(ts):
        link += f"?thread_ts={_ts(thread_ts)}&cid={channel['id']}"
    return link


def _dual_page(key: str, items: list[Any], cursor: Any = None, limit: Any = None, page: Any = None, count: Any = None, *, default: int = 100, maximum: int = 1000) -> dict[str, Any]:
    """Methods that take both paging styles: ``cursor`` / ``limit`` wins, otherwise ``page`` / ``count``."""
    if cursor not in (None, "") or limit is not None:
        chunk, following = _page(items, cursor, limit if limit is not None else count, default=default, maximum=maximum)
        return {key: chunk, "response_metadata": {"next_cursor": following}}
    chunk, paging = _numbered(items, page, count, default=default, maximum=maximum)
    return {key: chunk, "paging": paging, "response_metadata": {"next_cursor": ""}}


def _json_arg(value: Any, field: str, kind: type = list) -> Any:
    """An argument that Slack takes as JSON text (``blocks``, ``attachments``, ``metadata``); a parsed value is fine too."""
    if value in (None, ""):
        return None
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            raise _bad(f"invalid_{field}", f"{field} must be valid JSON.", field=field) from None
    if not isinstance(value, kind):
        raise _bad(f"invalid_{field}", f"{field} must be a JSON {'array' if kind is list else 'object'}.", field=field)
    return value


def _metadata(value: Any) -> dict[str, Any] | None:
    data = _json_arg(value, "metadata", dict)
    if data is None:
        return None
    if not isinstance(data.get("event_type"), str) or not data["event_type"].strip() or not isinstance(data.get("event_payload"), dict):
        raise _bad("invalid_metadata_format", "metadata needs event_type (text) and event_payload (object).", field="metadata")
    return {"event_type": data["event_type"].strip(), "event_payload": data["event_payload"]}


# ======================================================================================================
# Users
# ======================================================================================================
def get_users_list(tk, cursor=None, include_locale=False, limit=None, team_id=None):
    """users.list - the users of one workspace of the organization (the acting user's by default)."""
    actor = _me(tk)
    team = _team(tk, actor, team_id)
    rows = tk.db.query("SELECT * FROM slack_users WHERE team_id = :t ORDER BY name, id", {"t": team})
    return _listed("members", [_user_out(row, locale=bool(include_locale)) for row in rows], cursor, limit, cache_ts=_epoch(tk))


def get_user_info(tk, user, include_locale=False):
    """users.info."""
    actor = _me(tk)
    row = _user(tk, actor, user)
    found = _user_out(row, locale=bool(include_locale))
    if row["team_id"] not in actor["teams"]:
        found["is_stranger"] = True
    return {"user": found}


def get_user_profile(tk, user, include_labels=False):
    """users.profile.get. The data has no custom profile fields, so there are no labels to include."""
    actor = _me(tk)
    return {"profile": _profile(_user(tk, actor, user))}


PROFILE_LIMITS = {"real_name": 50, "display_name": 80, "first_name": 50, "last_name": 50, "title": 100, "phone": 50, "pronouns": 50, "location": 100, "status_text": 100, "status_emoji": 100, "email": 255}


def set_user_profile(tk, user=None, profile=None, name=None, value=None):
    """users.profile.set - one's own profile; an admin may change the profile of another user of the organization."""
    actor = _me(tk)
    if profile is not None and (name is not None or value is not None):
        raise _bad("invalid_arguments", "Give either profile or name and value, not both.", field="profile")
    if profile is None:
        if name is None or value is None:
            raise _bad("invalid_arguments", "Give profile (an object of fields) or name and value.", field="profile")
        profile = {name: value}
    if not isinstance(profile, dict) or not profile:
        raise _bad("invalid_profile", "profile must be an object with at least one field.", field="profile")
    target = actor["row"]
    if user not in (None, "", actor["id"]):
        if not actor["admin"]:
            raise _denied("not_admin", "Only an admin or owner may change the profile of another user.", field="user")
        target = _org_user(tk, actor, user, active=True)
    changes: dict[str, Any] = {}
    for key, given in profile.items():
        if key == "status_expiration":
            changes[key] = 0 if given in (None, "", 0) else _when(given, "status_expiration")
            continue
        if key not in PROFILE_LIMITS:
            raise _bad("invalid_profile", f"{key!r} is not a profile field that can be set. Fields: {', '.join([*PROFILE_LIMITS, 'status_expiration'])}.", field=key)
        if given is not None and not isinstance(given, str):
            raise _bad("invalid_profile", f"{key} must be text.", field=key)
        text = (given or "").strip()
        if len(text) > PROFILE_LIMITS[key]:
            raise _bad("too_long", f"{key} must be at most {PROFILE_LIMITS[key]} characters long.", field=key, limit=PROFILE_LIMITS[key])
        if key == "email":
            if not actor["admin"]:
                raise _denied("not_admin", "Only an admin or owner may change an e-mail address.", field="email")
            if not _EMAIL.match(text):
                raise _bad("invalid_email", "email must be an e-mail address.", field="email")
        if key == "real_name" and not text:
            raise _bad("invalid_profile", "real_name must not be empty.", field="real_name")
        if key == "status_emoji" and text and not re.fullmatch(r":[a-z0-9_+'-]+:(:skin-tone-[2-6]:)?", text):
            raise _bad("invalid_emoji", "status_emoji must be an emoji name between colons, such as :palm_tree:.", field="status_emoji")
        changes[key] = text
    data = _j(target.get("profile_data"), {})
    data = {**(data if isinstance(data, dict) else {}), **changes}
    if "first_name" in changes or "last_name" in changes:
        data["real_name"] = " ".join(part for part in (data.get("first_name"), data.get("last_name")) if part) or data.get("real_name")
    values = {"profile_data": _dump(data), "updated": str(_epoch(tk))}
    if data.get("real_name") and data["real_name"] != target.get("real_name"):
        values["real_name"] = data["real_name"]
    tk.db.update("slack_users", values, {"id": target["id"]})
    row = tk.db.one("SELECT * FROM slack_users WHERE id = :id", {"id": target["id"]})
    return {"profile": _profile(row), "user": row["id"], "changed": sorted(changes)}


# ======================================================================================================
# Conversations: reading
# ======================================================================================================
def _conversation_list(tk, cursor, exclude_archived, limit, team_id, types):
    actor = _me(tk)
    team = _team(tk, actor, team_id)
    wanted = _channel_types(types)
    rows = [row for row in _channels_of_team(tk, actor, team) if _kind(row) in wanted and not (exclude_archived and _b(row.get("is_archived")))]
    return _listed("channels", [_chan_out(tk, actor, row) for row in rows], cursor, limit)


def get_channels_list(tk, cursor=None, exclude_archived=False, limit=None, team_id=None, types=None):
    """conversations.list for one workspace: its public channels and the other conversations you are in."""
    return _conversation_list(tk, cursor, exclude_archived, limit, team_id, types)


def conversations_list(tk, cursor=None, exclude_archived=False, limit=None, team_id=None, types=None):
    """conversations.list (the same list as get_channels_list)."""
    return _conversation_list(tk, cursor, exclude_archived, limit, team_id, types)


def users_conversations(tk, cursor=None, exclude_archived=False, limit=None, team_id=None, types=None, user=None):
    """users.conversations - what a user is a member of; non-public ones only where you are a member too."""
    actor = _me(tk)
    target = actor["row"] if user in (None, "", actor["id"]) else _user(tk, actor, user)
    wanted = _channel_types(types)
    rows = _channels_of_team(tk, actor, _team(tk, actor, team_id)) if team_id not in (None, "") else sorted(_reach(tk, actor).values(), key=lambda row: (str(row.get("name") or ""), row["id"]))
    theirs = {row["channel_id"] for row in tk.db.query("SELECT channel_id FROM slack_channel_membership WHERE user_id = :u", {"u": target["id"]})}
    found = []
    for row in rows:
        if row["id"] not in theirs or _kind(row) not in wanted or (exclude_archived and _b(row.get("is_archived"))):
            continue
        if _kind(row) != "public_channel" and not row["_member"]:
            continue
        found.append(_chan_out(tk, actor, row))
    return _listed("channels", found, cursor, limit, maximum=999)


def conversations_info(tk, channel, include_locale=False, include_num_members=False):
    """conversations.info."""
    actor = _me(tk)
    return {"channel": _chan_out(tk, actor, _chan(tk, actor, channel), num_members=bool(include_num_members), locale=bool(include_locale))}


def conversations_members(tk, channel, cursor=None, limit=None):
    """conversations.members - user ids, in the order of the ids."""
    actor = _me(tk)
    row = _chan(tk, actor, channel)
    return _listed("members", _members(tk, row["id"]), cursor, limit)


def _range(oldest: Any, latest: Any, inclusive: Any) -> tuple[float | None, float | None, bool]:
    low = _ts_arg(oldest, "oldest") if oldest not in (None, "") else None
    high = _ts_arg(latest, "latest") if latest not in (None, "") else None
    if low is not None and high is not None and low > high:
        raise _bad("invalid_ts_oldest", "oldest must not be after latest.", field="oldest")
    return low, high, bool(inclusive)


def _in_range(ts: float, low: float | None, high: float | None, inclusive: bool) -> bool:
    if low is not None and (ts < low or (ts == low and not inclusive)):
        return False
    return not (high is not None and (ts > high or (ts == high and not inclusive)))


def get_conversations_history(tk, channel, cursor=None, inclusive=False, latest=None, limit=None, oldest=None):
    """conversations.history - the messages of a conversation, newest first; replies stay in their threads."""
    actor = _me(tk)
    row = _chan(tk, actor, channel)
    low, high, both = _range(oldest, latest, inclusive)
    rows = tk.db.query("SELECT * FROM slack_messages WHERE channel = :c AND COALESCE(hidden, 0) = 0 AND (thread_ts IS NULL OR thread_ts = ts OR subtype = 'thread_broadcast') ORDER BY ts DESC", {"c": row["id"]})
    rows = [found for found in rows if _in_range(float(found["ts"]), low, high, both)]
    chunk, following = _page(rows, cursor, limit)
    pins = tk.db.scalar("SELECT COUNT(*) FROM slack_pins WHERE channel = :c AND is_active = 1", {"c": row["id"]})
    return {"messages": [_msg_out(tk, found) for found in chunk], "has_more": bool(following), "pin_count": int(pins or 0), "response_metadata": {"next_cursor": following}}


def conversations_replies(tk, channel, ts, cursor=None, include_all_metadata=False, inclusive=False, latest=None, limit=None, oldest=None):
    """conversations.replies - the parent message and then its replies, oldest first."""
    actor = _me(tk)
    row = _chan(tk, actor, channel)
    message = _msg(tk, row["id"], ts, word="thread_not_found")
    low, high, both = _range(oldest, latest, inclusive)
    is_reply = message.get("thread_ts") is not None and float(message["thread_ts"]) != float(message["ts"])
    replies = [] if is_reply else [found for found in _replies(tk, row["id"], message["ts"]) if _in_range(float(found["ts"]), low, high, both)]
    chunk, following = _page([message, *replies], cursor, limit, default=15, maximum=15)
    return {"messages": [_msg_out(tk, found) for found in chunk], "has_more": bool(following), "response_metadata": {"next_cursor": following}}


# ======================================================================================================
# Conversations: changing
# ======================================================================================================
EMPTY_NOTE = {"value": "", "creator": "", "last_set": 0}


def _create_channel(tk, actor: dict[str, Any], name: str | None, team: str, *, private: bool, kind: str = "channel", other: str | None = None, description: str | None = None) -> dict[str, Any]:
    prefix = {"channel": "C", "im": "D", "mpim": "G"}[kind]
    channel_id = _new_id(tk, prefix, "slack_channels")
    now = _stamp(tk)
    purpose = {"value": description, "creator": actor["id"], "last_set": _epoch(tk)} if description else EMPTY_NOTE
    tk.db.insert(
        "slack_channels",
        {
            "id": channel_id, "name": name, "name_normalized": name, "team_id": team, "context_team_id": team,
            "is_channel": 1 if kind == "channel" else 0, "is_group": 0, "is_im": 1 if kind == "im" else 0, "is_mpim": 1 if kind == "mpim" else 0,
            "is_private": 1 if private else 0, "is_archived": 0, "is_general": 0, "is_shared": 0, "is_org_shared": 0, "is_ext_shared": 0,
            "is_pending_ext_shared": 0, "pending_shared": "[]", "shared_team_ids": "[]", "pending_connected_team_ids": "[]", "internal_team_ids": _dump([team]),
            "creator": actor["id"], "user_id": other, "topic": _dump(EMPTY_NOTE), "purpose": _dump(purpose), "previous_names": "[]",
            "is_policy_enabled": 0, "is_salesforce_linked": 0, "updated": str(_epoch(tk)), "created_at": now, "updated_at": now,
        },
    )
    actor.pop("reach", None)
    return _reach(tk, actor)[channel_id]


def _touch_channel(tk, actor: dict[str, Any], channel_id: str, values: dict[str, Any]) -> dict[str, Any]:
    tk.db.update("slack_channels", {**values, "updated": str(_epoch(tk)), "updated_at": _stamp(tk)}, {"id": channel_id})
    actor.pop("reach", None)
    row = _reach(tk, actor).get(channel_id)
    return row if row is not None else {**(tk.db.one("SELECT * FROM slack_channels WHERE id = :id", {"id": channel_id}) or {}), "_org": True, "_member": False}


def conversations_create(tk, name, is_private=False, team_id=None):
    """conversations.create - the acting user becomes the creator and first member."""
    actor = _me(tk)
    _no_guest(actor, "create channels")
    team = _team(tk, actor, team_id)
    name = _channel_name(name)
    _name_free(tk, name, team)
    return {"channel": _chan_out(tk, actor, _create_channel(tk, actor, name, team, private=bool(is_private)), num_members=True)}


def _manage(tk, actor: dict[str, Any], channel: Any, what: str) -> dict[str, Any]:
    """A channel the acting user may manage: as a member, or as an admin of the organization that holds it."""
    row = _chan(tk, actor, channel, kinds=("public_channel", "private_channel"))
    _no_guest(actor, what)
    if not row["_member"] and not (actor["admin"] and row["_org"]):
        raise _denied("not_in_channel", f"Only a member of {row.get('name') or row['id']} or an admin of the organization may {what}.", field="channel", id=row["id"])
    return row


def conversations_archive(tk, channel):
    """conversations.archive."""
    actor = _me(tk)
    row = _manage(tk, actor, channel, "archive channels")
    if _b(row.get("is_general")):
        raise _denied("cant_archive_general", "The general channel of a workspace cannot be archived.", field="channel", id=row["id"])
    if _b(row.get("is_archived")):
        raise _state("already_archived", f"Channel {row['name']} is archived already.", field="channel", id=row["id"])
    _touch_channel(tk, actor, row["id"], {"is_archived": 1})
    return _done(f"Channel {row['name']} is archived.", channel=row["id"], is_archived=True)


def conversations_unarchive(tk, channel):
    """conversations.unarchive."""
    actor = _me(tk)
    row = _manage(tk, actor, channel, "unarchive channels")
    if not _b(row.get("is_archived")):
        raise _state("not_archived", f"Channel {row['name']} is not archived.", field="channel", id=row["id"])
    _touch_channel(tk, actor, row["id"], {"is_archived": 0})
    return _done(f"Channel {row['name']} is open again.", channel=row["id"], is_archived=False)


def _rename(tk, actor: dict[str, Any], row: dict[str, Any], name: Any) -> dict[str, Any]:
    name = _channel_name(name)
    if name == row.get("name"):
        raise _clash("name_taken", f"The channel is called {name!r} already.", field="name", name=name, channel=row["id"])
    _name_free(tk, name, row["team_id"], but=row["id"])
    previous = [*(_j(row.get("previous_names"), []) or []), row.get("name")]
    return _touch_channel(tk, actor, row["id"], {"name": name, "name_normalized": name, "previous_names": _dump(previous)})


def conversations_rename(tk, channel, name):
    """conversations.rename - for the creator of the channel and for admins of the organization that holds it."""
    actor = _me(tk)
    row = _chan(tk, actor, channel, write=True, kinds=("public_channel", "private_channel"))
    if row.get("creator") != actor["id"] and not (actor["admin"] and row["_org"]):
        raise _denied("not_authorized", "Only the creator of a channel or an admin of the organization may rename it.", field="channel", id=row["id"])
    return {"channel": _chan_out(tk, actor, _rename(tk, actor, row, name))}


def _set_note(tk, channel, value, column: str):
    actor = _me(tk)
    row = _chan(tk, actor, channel, member=True, write=True)
    if not isinstance(value, str):
        raise _bad("invalid_arguments", f"{column} must be text.", field=column)
    if len(value.strip()) > 250:
        raise _bad("too_long", f"{column} must be at most 250 characters long.", field=column, length=len(value.strip()), limit=250)
    note = {"value": value.strip(), "creator": actor["id"], "last_set": _epoch(tk)}
    return {"channel": _chan_out(tk, actor, _touch_channel(tk, actor, row["id"], {column: _dump(note)})), column: note["value"]}


def conversations_set_purpose(tk, channel, purpose):
    """conversations.setPurpose - by a member of the conversation."""
    return _set_note(tk, channel, purpose, "purpose")


def conversations_set_topic(tk, channel, topic):
    """conversations.setTopic - by a member of the conversation."""
    return _set_note(tk, channel, topic, "topic")


def conversations_join(tk, channel):
    """conversations.join - public channels only; a private channel needs an invitation."""
    actor = _me(tk)
    row = _chan(tk, actor, channel, write=True, kinds=("public_channel", "private_channel"))
    if row["_member"]:
        raise _clash("already_in_channel", f"You are a member of {row['name']} already.", field="channel", id=row["id"])
    _no_guest(actor, "join channels on their own; they must be invited")
    if not _allowlist_ok(tk, row["id"], actor["row"]):
        raise _denied("restricted_action", f"Channel {row['name']} takes only members of its allowlisted groups from your workspace.", field="channel", id=row["id"])
    _set_member(tk, row["id"], actor["id"], True)
    actor.pop("reach", None)
    return {"channel": _chan_out(tk, actor, _reach(tk, actor)[row["id"]], num_members=True)}


def conversations_leave(tk, channel):
    """conversations.leave."""
    actor = _me(tk)
    row = _chan(tk, actor, channel, kinds=("public_channel", "private_channel", "mpim"))
    if not row["_member"]:
        raise _state("not_in_channel", f"You are not a member of {row.get('name') or row['id']}.", field="channel", id=row["id"])
    if _b(row.get("is_general")):
        raise _denied("cant_leave_general", "The general channel of a workspace cannot be left.", field="channel", id=row["id"])
    if _kind(row) == "private_channel" and len(_members(tk, row["id"])) == 1:
        raise _state("last_member", "The last member of a private channel cannot leave it; archive the channel instead.", field="channel", id=row["id"])
    _set_member(tk, row["id"], actor["id"], False)
    return _done(f"You left {row.get('name') or row['id']}.", channel=row["id"], is_member=False)


def _invite(tk, actor: dict[str, Any], row: dict[str, Any], users: Any, force: bool, field: str = "users") -> tuple[list[str], list[dict[str, Any]]]:
    """Add users of the organization to a conversation. Returns who was added and, with ``force``, who was skipped."""
    wanted = _ids(users, field, maximum=1000)
    if actor["team"] in (_j(row.get("external_limited_team_ids"), []) or []):
        raise _denied("restricted_action", "Your organization has post-only access to this shared channel and cannot invite people.", field="channel", id=row["id"])
    added: list[str] = []
    problems: list[dict[str, Any]] = []
    for user_id in wanted:
        try:
            target = _org_user(tk, actor, user_id, field, active=True)
            if _is_member(tk, row["id"], target["id"]):
                if target["id"] == actor["id"]:
                    raise _bad("cant_invite_self", "You are a member of this conversation already.", field=field, id=user_id)
                raise _clash("already_in_channel", f"User {user_id} is a member of {row.get('name') or row['id']} already.", field=field, id=user_id)
            if not _allowlist_ok(tk, row["id"], target):
                raise _denied("restricted_action", f"User {user_id} is in none of the groups allowlisted for this channel in their workspace.", field=field, id=user_id)
            added.append(target["id"])
        except ToolError as problem:
            if not force:
                raise
            problems.append({"user": user_id, "error": (problem.details or {}).get("slack_error"), "ok": False})
    if not added:
        raise _bad("no_user", "None of the users named can be added to this conversation.", field=field, errors=problems)
    for user_id in added:
        _set_member(tk, row["id"], user_id, True, by=actor["id"])
    actor.pop("reach", None)
    return added, problems


def conversations_invite(tk, channel, users, force=False):
    """conversations.invite - by a member, for users of the organization."""
    actor = _me(tk)
    row = _chan(tk, actor, channel, member=True, write=True, kinds=("public_channel", "private_channel"))
    _no_guest(actor, "invite people to channels")
    added, problems = _invite(tk, actor, row, users, bool(force))
    result = {"channel": _chan_out(tk, actor, _reach(tk, actor)[row["id"]], num_members=True), "invited": added}
    if problems:
        result["errors"] = problems
    return result


def conversations_kick(tk, channel, user=None):
    """conversations.kick - by a member of the conversation or an admin of the organization that holds it."""
    actor = _me(tk)
    row = _manage(tk, actor, channel, "remove people from channels")
    target = _text(user, "user", word="user_not_found")
    if target == actor["id"]:
        raise _bad("cant_kick_self", "You cannot remove yourself; leave the conversation instead.", field="user")
    if _b(row.get("is_archived")):
        raise _state("is_archived", f"Conversation {row['name']} is archived.", field="channel", id=row["id"])
    if not _is_member(tk, row["id"], target):
        if tk.db.one("SELECT id FROM slack_users WHERE id = :id", {"id": target}) is None:
            raise _missing("user_not_found", f"No user {target!r}.", field="user", id=target)
        raise _state("not_in_channel", f"User {target} is not a member of {row['name']}.", field="user", id=target)
    if _b(row.get("is_general")):
        raise _denied("cant_kick_from_general", "Nobody can be removed from the general channel of a workspace.", field="channel", id=row["id"])
    _set_member(tk, row["id"], target, False, by=actor["id"])
    return _done(f"User {target} was removed from {row['name']}.", channel=row["id"], user=target)


def _dm_between(tk, actor: dict[str, Any], people: list[str]) -> dict[str, Any] | None:
    wanted = sorted({actor["id"], *people})
    for row in _reach(tk, actor).values():
        if _kind(row) in ("im", "mpim") and sorted(_members(tk, row["id"])) == wanted:
            return row
    return None


def _open_dm(tk, actor: dict[str, Any], people: list[str], *, create: bool = True) -> tuple[dict[str, Any] | None, bool]:
    """The direct message between the acting user and ``people``; it is created when it does not exist yet."""
    found = _dm_between(tk, actor, people)
    if found is not None or not create:
        return found, False
    others = [user for user in people if user != actor["id"]]
    _no_barrier(tk, [actor["id"], *others], "im" if len(others) <= 1 else "mpim")
    if len(others) <= 1:
        row = _create_channel(tk, actor, None, actor["team"], private=True, kind="im", other=others[0] if others else actor["id"])
    else:
        names = sorted(str(tk.db.scalar("SELECT name FROM slack_users WHERE id = :id", {"id": user})) for user in {actor["id"], *others})
        row = _create_channel(tk, actor, "mpdm-" + "--".join(names) + "-1", actor["team"], private=True, kind="mpim")
    for user_id in {actor["id"], *others}:
        _set_member(tk, row["id"], user_id, True, by=actor["id"])
    actor.pop("reach", None)
    return _reach(tk, actor)[row["id"]], True


def conversations_open(tk, channel=None, prevent_creation=False, return_im=False, users=None):
    """conversations.open - resume a direct message by id, or open the one with the users named (1 to 8)."""
    actor = _me(tk)
    if (channel in (None, "")) == (users in (None, "")):
        raise _bad("invalid_arguments", "Give either channel (the id of a direct message) or users, not both.", field="channel")
    created = False
    if channel not in (None, ""):
        row = _chan(tk, actor, channel, member=True, kinds=("im", "mpim"))
    else:
        people = _ids(users, "users")
        if len(people) > 8:
            raise _over("too_many_users", "A direct message takes at most 8 other people.", field="users", given=len(people), limit=8)
        _no_guest(actor, "open direct messages with people outside their channels") if len(people) > 1 else None
        for user_id in people:
            _org_user(tk, actor, user_id, "users", active=True)
        row, created = _open_dm(tk, actor, people, create=not prevent_creation)
        if row is None:
            raise _missing("channel_not_found", "There is no direct message with these users yet, and prevent_creation is set.", field="users")
    was_open = created or _b(tk.db.scalar("SELECT COALESCE(is_open, 1) FROM slack_channel_members WHERE channel_id = :c AND user_id = :u", {"c": row["id"], "u": actor["id"]}))
    if not was_open:
        tk.db.update("slack_channel_members", {"is_open": 1, "changed_at": _stamp(tk)}, {"channel_id": row["id"], "user_id": actor["id"]})
    result: dict[str, Any] = {"channel": _chan_out(tk, actor, row) if return_im else {"id": row["id"]}}
    if not created and was_open:
        result.update({"no_op": True, "already_open": True})
    return result


def conversations_close(tk, channel):
    """conversations.close - hide a direct message from one's own list. Its messages stay."""
    actor = _me(tk)
    row = _chan(tk, actor, channel, member=True, kinds=("im", "mpim"))
    state = tk.db.one("SELECT * FROM slack_channel_members WHERE channel_id = :c AND user_id = :u", {"c": row["id"], "u": actor["id"]})
    if state is not None and state.get("is_open") is not None and not _b(state["is_open"]):
        raise _state("already_closed", "This direct message is closed already.", field="channel", id=row["id"])
    if state is None:
        _set_member(tk, row["id"], actor["id"], True)
    tk.db.update("slack_channel_members", {"is_open": 0, "changed_at": _stamp(tk)}, {"channel_id": row["id"], "user_id": actor["id"]})
    return _done("The direct message is closed for you.", channel=row["id"], is_open=False)


# ======================================================================================================
# Chat
# ======================================================================================================
NO_EFFECT = "username, icon_emoji, icon_url, as_user, link_names, parse, mrkdwn, unfurl_links and unfurl_media are accepted and have no effect here: a message is posted as the signed-in user, as written."


def _post_target(tk, actor: dict[str, Any], channel: Any) -> dict[str, Any]:
    """Where a message goes: a conversation id, ``#name`` in one's own workspace, or a user id (their direct message)."""
    if isinstance(channel, str) and channel.startswith("#"):
        named = [row for row in _channels_of_team(tk, actor, actor["team"]) if row.get("name") == channel[1:]]
        if not named:
            raise _missing("channel_not_found", f"No channel {channel} in your workspace that you can reach.", field="channel", id=channel)
        channel = named[0]["id"]
    elif isinstance(channel, str) and channel.startswith("U") and channel not in _reach(tk, actor):
        _org_user(tk, actor, channel, "channel", active=True)
        row, _created = _open_dm(tk, actor, [channel])
        return row
    return _chan(tk, actor, channel, member=True, write=True)


def chat_post_message(tk, channel, text=None, blocks=None, attachments=None, thread_ts=None, reply_broadcast=None, metadata=None, **_ignored):
    """chat.postMessage - as the signed-in user, who must be a member of the conversation."""
    actor = _me(tk)
    row = _post_target(tk, actor, channel)
    text, blocks, attachments = _check_content(text, blocks, attachments)
    parent = _thread_parent(tk, row["id"], thread_ts)
    if reply_broadcast and parent is None:
        raise _bad("invalid_arguments", "reply_broadcast needs thread_ts: only a reply can be broadcast.", field="reply_broadcast")
    message = _insert_message(tk, actor, row, text, blocks=blocks, attachments=attachments, metadata=_metadata(metadata), thread_ts=parent, subtype="thread_broadcast" if reply_broadcast else None)
    return {"channel": row["id"], "ts": _ts(message["ts"]), "message": _msg_out(tk, message)}


def chat_me_message(tk, channel, text):
    """chat.meMessage - a message of subtype ``me_message``."""
    actor = _me(tk)
    row = _chan(tk, actor, channel, member=True, write=True)
    text, _blocks, _attachments = _check_content(text, None, None)
    message = _insert_message(tk, actor, row, text, subtype="me_message")
    return {"channel": row["id"], "ts": _ts(message["ts"])}


def chat_update(tk, channel, ts, text=None, blocks=None, attachments=None, file_ids=None, markdown_text=None, metadata=None, reply_broadcast=None, **_ignored):
    """chat.update - one's own messages only. The edit is stamped with the clock."""
    actor = _me(tk)
    row = _chan(tk, actor, channel, member=True, write=True)
    message = _msg(tk, row["id"], ts)
    if message.get("user") != actor["id"]:
        raise _denied("cant_update_message", "Only the author of a message can change it.", field="ts", id=str(ts), author=message.get("user"))
    if message.get("subtype") == "tombstone":
        raise _state("message_not_found", "This message was deleted; only its place in the thread is left.", field="ts", id=str(ts))
    blocks, attachments = _json_arg(blocks, "blocks"), _json_arg(attachments, "attachments")
    if markdown_text is not None and (text is not None or blocks is not None):
        raise _bad("markdown_text_conflict", "markdown_text cannot be combined with text or blocks.", field="markdown_text")
    files = _ids(_json_arg(file_ids, "file_ids") if isinstance(file_ids, str) and file_ids.strip().startswith("[") else file_ids, "file_ids", required=False)
    for file_id in files:
        _file(tk, actor, file_id, "file_ids")
    body = markdown_text if markdown_text is not None else text
    changes: dict[str, Any] = {}
    if body is not None or blocks is not None or attachments is not None:
        # As in Slack: blocks and attachments that are not named stay; an empty array removes them.
        body, kept_blocks, kept_attachments = _check_content(
            body if body is not None else message.get("text"),
            blocks if blocks is not None else _j(message.get("blocks")),
            attachments if attachments is not None else _j(message.get("attachments")),
            limit=12000,
        )
        changes.update({"text": body, "blocks": _dump(kept_blocks) if kept_blocks else None, "attachments": _dump(kept_attachments) if kept_attachments else None})
    found = _metadata(metadata)
    if found is not None:
        changes["metadata"] = _dump(found)
    if files:
        changes["files"] = _dump(files)
    if reply_broadcast:
        if message.get("thread_ts") is None or float(message["thread_ts"]) == float(message["ts"]):
            raise _bad("invalid_arguments", "reply_broadcast applies to a reply in a thread only.", field="reply_broadcast")
        changes["subtype"] = "thread_broadcast"
    if not changes:
        raise _bad("no_text", "Give text, markdown_text, blocks, attachments, file_ids, metadata or reply_broadcast: there is nothing to change.", field="text")
    changes.update({"edited_ts": float(_epoch(tk)), "edited_by": actor["id"], "updated_at": _stamp(tk)})
    tk.db.update("slack_messages", changes, {"channel": row["id"], "ts": message["ts"]})
    updated = _msg(tk, row["id"], ts)
    return {"channel": row["id"], "ts": _ts(updated["ts"]), "text": updated.get("text") or "", "message": _msg_out(tk, updated)}


def _drop_message(tk, row: dict[str, Any], message: dict[str, Any]) -> bool:
    """Remove a message with its reactions, pins and stars. A parent with replies stays as a tombstone."""
    near = "channel = :c AND ABS(CAST({col} AS REAL) - :ts) < 0.00005"
    values = {"c": row["id"], "ts": float(message["ts"])}
    _keep_member(tk, row["id"], message["user"]) if message.get("user") else None
    for found in tk.db.query("SELECT DISTINCT user FROM slack_reactions WHERE " + near.format(col="message_ts"), values):
        _keep_member(tk, row["id"], found["user"])
    for found in tk.db.query('SELECT DISTINCT "user" AS user FROM slack_stars WHERE item_type = \'message\' AND ' + near.format(col="timestamp"), values):
        _keep_member(tk, row["id"], found["user"])
    tk.db.execute("DELETE FROM slack_reactions WHERE " + near.format(col="message_ts"), values)
    tk.db.execute("DELETE FROM slack_stars WHERE item_type = 'message' AND " + near.format(col="timestamp"), values)
    tk.db.execute("UPDATE slack_pins SET is_active = 0 WHERE " + near.format(col="message_ts"), values)
    if _replies(tk, row["id"], message["ts"]):
        tk.db.update("slack_messages", {"text": "This message was deleted.", "subtype": "tombstone", "blocks": None, "attachments": None, "metadata": None, "files": None, "updated_at": _stamp(tk)}, {"channel": row["id"], "ts": message["ts"]})
        return False
    tk.db.execute("DELETE FROM slack_messages WHERE channel = :c AND ts = :ts", {"c": row["id"], "ts": message["ts"]})
    return True


def chat_delete(tk, channel, ts, as_user=None):
    """chat.delete - one's own message; an admin may delete any message in a channel of the organization."""
    actor = _me(tk)
    row = _chan(tk, actor, channel)
    message = _msg(tk, row["id"], ts)
    if message.get("subtype") == "tombstone":
        raise _state("message_not_found", "This message was deleted already; only its place in the thread is left.", field="ts", id=str(ts))
    if message.get("user") != actor["id"] and not (actor["admin"] and row["_org"]):
        raise _denied("cant_delete_message", "Only the author of a message or an admin of the organization can delete it.", field="ts", id=str(ts), author=message.get("user"))
    gone = _drop_message(tk, row, message)
    return _done("The message was deleted." if gone else "The message was deleted; it stays as an empty placeholder because it has replies.", channel=row["id"], ts=_ts(message["ts"]))


def chat_get_permalink(tk, channel, message_ts):
    """chat.getPermalink - made from the workspace's domain, the conversation and the timestamp."""
    actor = _me(tk)
    row = _chan(tk, actor, channel)
    message = _msg(tk, row["id"], message_ts, "message_ts")
    return {"channel": row["id"], "permalink": _permalink(tk, row, message["ts"], message.get("thread_ts"))}


def chat_post_ephemeral(tk, channel, user, text=None, blocks=None, attachments=None, thread_ts=None, **_ignored):
    """chat.postEphemeral - recorded for one member of the conversation; nobody is shown anything here."""
    actor = _me(tk)
    row = _chan(tk, actor, channel, member=True, write=True)
    target = _user(tk, actor, user)
    if not _is_member(tk, row["id"], target["id"]):
        raise _bad("user_not_in_channel", f"User {target['id']} is not a member of {row.get('name') or row['id']}.", field="user", id=target["id"])
    text, blocks, attachments = _check_content(text, _json_arg(blocks, "blocks"), _json_arg(attachments, "attachments"))
    parent = _thread_parent(tk, row["id"], thread_ts)
    ts, now = _new_ts(tk), _stamp(tk)
    tk.db.insert(
        "slack_ephemeral_messages",
        {"id": _new_id(tk, "EM", "slack_ephemeral_messages", length=12), "ts": _ts(ts), "channel": row["id"], "user": actor["id"], "target_user": target["id"], "text": text,
         "attachments": _dump(attachments or []), "blocks": _dump(blocks or []), "thread_ts": _ts(parent) if parent is not None else None, "is_visible": 1, "created_at": now, "updated_at": now},
    )
    return _recorded(f"The ephemeral message for {target['id']} was recorded.", message_ts=_ts(ts), channel=row["id"])


SCHEDULE_DAYS = 120


def _scheduled_out(row: dict[str, Any]) -> dict[str, Any]:
    return {"id": row["id"], "channel_id": row["channel"], "post_at": row["post_at"], "date_created": row["date_created"], "text": row.get("text") or "", "user": row.get("user"), "status": row.get("status")}


def chat_schedule_message(tk, channel, post_at, text=None, blocks=None, attachments=None, thread_ts=None, reply_broadcast=None, metadata=None, as_user=None, **_ignored):
    """chat.scheduleMessage - queued only: no message is posted when the time comes."""
    actor = _me(tk)
    row = _chan(tk, actor, channel, member=True, write=True)
    text, blocks, attachments = _check_content(text, _json_arg(blocks, "blocks"), _json_arg(attachments, "attachments"))
    _metadata(metadata)
    moment, now = _when(post_at, "post_at"), _epoch(tk)
    if moment <= now:
        raise _bad("time_in_past", "post_at must lie in the future.", field="post_at", now=now)
    if moment > now + SCHEDULE_DAYS * 86400:
        raise _bad("time_too_far", f"post_at must be within {SCHEDULE_DAYS} days from now.", field="post_at", latest=now + SCHEDULE_DAYS * 86400)
    parent = _thread_parent(tk, row["id"], thread_ts)
    if reply_broadcast and parent is None:
        raise _bad("invalid_arguments", "reply_broadcast needs thread_ts.", field="reply_broadcast")
    crowd = tk.db.scalar("SELECT COUNT(*) FROM slack_scheduled_messages WHERE channel = :c AND status = 'scheduled' AND post_at BETWEEN :a AND :b", {"c": row["id"], "a": moment - 150, "b": moment + 150})
    if int(crowd or 0) >= 30:
        raise _over("restricted_too_many", "At most 30 messages can be scheduled for the same 5 minutes in one channel.", field="post_at", limit=30)
    stamp = _stamp(tk)
    values = {"id": _new_id(tk, "SM", "slack_scheduled_messages", length=12), "channel": row["id"], "user": actor["id"], "text": text, "post_at": moment, "date_created": now,
              "as_user": 1 if as_user is None else int(bool(as_user)), "attachments": _dump(attachments or []), "blocks": _dump(blocks or []), "thread_ts": parent, "status": "scheduled", "created_at": stamp, "updated_at": stamp}
    tk.db.insert("slack_scheduled_messages", values)
    return _recorded("The message is queued. This environment posts nothing when the time comes.", channel=row["id"], scheduled_message_id=values["id"], post_at=moment,
                     message={"type": "message", "user": actor["id"], "text": text, **({"thread_ts": _ts(parent)} if parent is not None else {})})


def chat_delete_scheduled_message(tk, channel, scheduled_message_id, as_user=None):
    """chat.deleteScheduledMessage - one's own queued message (an admin: any in the organization's channels)."""
    actor = _me(tk)
    row = _chan(tk, actor, channel)
    found = tk.db.one("SELECT * FROM slack_scheduled_messages WHERE id = :id AND channel = :c", {"id": scheduled_message_id, "c": row["id"]})
    if found is None or (found["user"] != actor["id"] and not (actor["admin"] and row["_org"])):
        raise _missing("invalid_scheduled_message_id", f"No scheduled message {scheduled_message_id!r} of yours for conversation {row['id']}.", field="scheduled_message_id", id=scheduled_message_id)
    if found.get("status") != "scheduled":
        raise _state("invalid_scheduled_message_id", f"Scheduled message {found['id']} is {found.get('status')}, not waiting in the queue.", field="scheduled_message_id", id=found["id"], status=found.get("status"))
    if int(found["post_at"]) <= _epoch(tk) + 60:
        raise _state("invalid_scheduled_message_id", "The time of this message has come (or is less than 60 seconds away); it can no longer be deleted.", field="scheduled_message_id", id=found["id"], post_at=found["post_at"])
    tk.db.update("slack_scheduled_messages", {"status": "cancelled", "updated_at": _stamp(tk)}, {"id": found["id"]})
    return _done(f"Scheduled message {found['id']} was taken out of the queue.", scheduled_message_id=found["id"], channel=row["id"], status="cancelled")


def chat_scheduled_messages_list(tk, channel=None, cursor=None, latest=None, limit=None, oldest=None, team_id=None):
    """chat.scheduledMessages.list - one's own waiting messages; an admin sees all in the organization's channels."""
    actor = _me(tk)
    team = _team(tk, actor, team_id) if team_id not in (None, "") else None
    only = _chan(tk, actor, channel)["id"] if channel not in (None, "") else None
    low = _when(oldest, "oldest") if oldest not in (None, "") else None
    high = _when(latest, "latest") if latest not in (None, "") else None
    reach = _reach(tk, actor)
    found = []
    for row in tk.db.query("SELECT * FROM slack_scheduled_messages WHERE status = 'scheduled' ORDER BY post_at, id"):
        place = reach.get(row["channel"])
        if place is None or (only and row["channel"] != only) or (team and place.get("team_id") != team):
            continue
        if row["user"] != actor["id"] and not (actor["admin"] and place["_org"]):
            continue
        if (low is not None and row["post_at"] < low) or (high is not None and row["post_at"] > high):
            continue
        found.append(_scheduled_out(row))
    return _listed("scheduled_messages", found, cursor, limit, maximum=100)


def chat_unfurl(tk, unfurls, channel=None, ts=None, user_auth_message=None, user_auth_required=None, user_auth_url=None, user_auth_blocks=None, unfurl_id=None, source=None):
    """chat.unfurl - the preview given for each link is stored; nothing is rendered or fetched."""
    actor = _me(tk)
    by_message = channel not in (None, "") or ts not in (None, "")
    if by_message and (channel in (None, "") or ts in (None, "")):
        raise _bad("invalid_arguments", "channel and ts must be given together.", field="channel")
    if not by_message and (unfurl_id in (None, "") or source in (None, "")):
        raise _bad("invalid_arguments", "Give channel and ts, or unfurl_id and source.", field="channel")
    if not by_message:
        _one_of(source, ("composer", "conversations_history"), "source")
    previews = _json_arg(unfurls, "unfurls", dict)
    if not previews or not all(isinstance(url, str) and re.match(r"^https?://\S+$", url) and isinstance(data, dict) for url, data in previews.items()):
        raise _bad("invalid_unfurls", "unfurls must be a JSON object that maps each link (http or https) to its preview.", field="unfurls")
    _json_arg(user_auth_blocks, "user_auth_blocks")
    message_ts, channel_id = None, None
    if by_message:
        row = _chan(tk, actor, channel, member=True)
        message = _msg(tk, row["id"], ts)
        absent = [url for url in previews if url not in (message.get("text") or "")]
        if absent:
            raise _bad("cannot_unfurl_url", "A link can be unfurled only where the message contains it.", field="unfurls", urls=absent)
        message_ts, channel_id = _ts(message["ts"]), row["id"]
    now, ids = _stamp(tk), []
    for url, data in previews.items():
        ids.append(_new_id(tk, "UF", "slack_message_unfurls", length=12))
        stored = {url: data} if by_message else {url: data, "unfurl_id": unfurl_id, "source": source}
        tk.db.insert("slack_message_unfurls", {"id": ids[-1], "message_ts": message_ts, "channel": channel_id, "user": actor["id"], "url": url, "unfurl_data": _dump(stored),
                                               "unfurl_type": "manual", "is_successful": 1, "unfurled_at": _epoch(tk), "created_at": now, "updated_at": now})
    return _recorded(f"{len(ids)} link preview(s) were stored.", unfurl_ids=ids, channel=channel_id, ts=message_ts)


# ======================================================================================================
# Reactions, pins, stars
# ======================================================================================================
_REACTION = re.compile(r"^[a-z0-9_+'-]+(::skin-tone-[2-6])?$")
NEAR = "ABS(CAST({col} AS REAL) - :ts) < 0.00005"


def _reaction_name(name: Any) -> str:
    text = (_text(name, "name", word="invalid_name") or "").strip(":")
    if not _REACTION.match(text):
        raise _bad("invalid_name", "name must be an emoji name such as thumbsup or thumbsup::skin-tone-3.", field="name", value=name)
    return text


def reactions_add(tk, channel, timestamp, name):
    """reactions.add - by a member of the conversation. Any well-formed emoji name is taken."""
    actor = _me(tk)
    row = _chan(tk, actor, channel, member=True, write=True)
    message = _msg(tk, row["id"], timestamp, "timestamp")
    name = _reaction_name(name)
    values = {"c": row["id"], "ts": float(message["ts"]), "u": actor["id"], "n": name}
    if tk.db.exists("SELECT 1 FROM slack_reactions WHERE channel = :c AND user = :u AND name = :n AND " + NEAR.format(col="message_ts"), values):
        raise _clash("already_reacted", f"You reacted to this message with :{name}: already.", field="name", name=name)
    reaction_id = tk.ctx.ids.next("slack_reactions", prefix="R", width=10, table="slack_reactions")
    tk.db.insert("slack_reactions", {"id": reaction_id, "message_ts": _ts(message["ts"]), "channel": row["id"], "user": actor["id"], "name": name, "created_at": _epoch(tk)})
    return _done(f"Reaction :{name}: was added.", channel=row["id"], timestamp=_ts(message["ts"]), name=name)


def _one_item(channel: Any, timestamp: Any, file: Any, file_comment: Any, *, channel_alone: bool = False) -> str:
    given = [channel not in (None, "") or timestamp not in (None, ""), file not in (None, ""), file_comment not in (None, "")]
    if sum(given) != 1:
        raise _bad("no_item_specified", "Name exactly one item: channel and timestamp, or file, or file_comment.", field="channel")
    if given[0] and (channel in (None, "") or (timestamp in (None, "") and not channel_alone)):
        raise _bad("no_item_specified", "A message is named by channel and timestamp together.", field="timestamp")
    return "file" if given[1] else "file_comment" if given[2] else ("channel" if timestamp in (None, "") else "message")


def reactions_remove(tk, name, channel=None, timestamp=None, file=None, file_comment=None):
    """reactions.remove - one's own reaction. Files and file comments carry no reactions in this data."""
    actor = _me(tk)
    name = _reaction_name(name)
    kind = _one_item(channel, timestamp, file, file_comment)
    if kind != "message":
        _file_comment(tk, actor, file_comment) if kind == "file_comment" else _file(tk, actor, file)
        raise _state("no_reaction", f"You have no reaction :{name}: on this {kind.replace('_', ' ')}.", field="name", name=name)
    row = _chan(tk, actor, channel, member=True)
    message = _msg(tk, row["id"], timestamp, "timestamp")
    values = {"c": row["id"], "ts": float(message["ts"]), "u": actor["id"], "n": name}
    if not tk.db.exists("SELECT 1 FROM slack_reactions WHERE channel = :c AND user = :u AND name = :n AND " + NEAR.format(col="message_ts"), values):
        raise _state("no_reaction", f"You have no reaction :{name}: on this message.", field="name", name=name)
    _keep_member(tk, row["id"], actor["id"])
    tk.db.execute("DELETE FROM slack_reactions WHERE channel = :c AND user = :u AND name = :n AND " + NEAR.format(col="message_ts"), values)
    return _done(f"Reaction :{name}: was removed.", channel=row["id"], timestamp=_ts(message["ts"]), name=name)


def reactions_get(tk, channel=None, timestamp=None, file=None, file_comment=None, full=False):
    """reactions.get - a message with its reactions (always the complete list); a file or file comment has none."""
    actor = _me(tk)
    kind = _one_item(channel, timestamp, file, file_comment)
    if kind == "file":
        return {"type": "file", "file": {**_file_out(tk, _file(tk, actor, file)), "reactions": []}}
    if kind == "file_comment":
        comment = _file_comment(tk, actor, file_comment)
        return {"type": "file_comment", "comment": {**_comment_out(comment), "reactions": []}}
    row = _chan(tk, actor, channel)
    message = _msg_out(tk, _msg(tk, row["id"], timestamp, "timestamp"))
    message.setdefault("reactions", [])
    message["permalink"] = _permalink(tk, row, float(message["ts"]))
    return {"type": "message", "channel": row["id"], "message": message}


def reactions_list(tk, count=None, cursor=None, full=None, limit=None, page=None, team_id=None, user=None):
    """reactions.list - the messages a user reacted to, newest first, in the conversations you can read."""
    actor = _me(tk)
    team = _team(tk, actor, team_id) if team_id not in (None, "") else None
    target = actor["row"] if user in (None, "", actor["id"]) else _user(tk, actor, user)
    reach, items, seen = _reach(tk, actor), [], set()
    for found in tk.db.query("SELECT channel, message_ts FROM slack_reactions WHERE user = :u ORDER BY CAST(message_ts AS REAL) DESC, id", {"u": target["id"]}):
        place = reach.get(found["channel"])
        if place is None or (_kind(place) != "public_channel" and not place["_member"]) or (team and place.get("team_id") != team):
            continue
        message = tk.db.one("SELECT * FROM slack_messages WHERE channel = :c AND COALESCE(hidden, 0) = 0 AND " + NEAR.format(col="ts"), {"c": found["channel"], "ts": float(found["message_ts"])})
        if message is None or (message["channel"], message["ts"]) in seen:
            continue
        seen.add((message["channel"], message["ts"]))
        items.append({"type": "message", "channel": found["channel"], "message": _msg_out(tk, message)})
    return _dual_page("items", items, cursor, limit, page, count)


def pins_add(tk, channel, timestamp):
    """pins.add - by a member of the conversation; at most 100 pins per conversation."""
    actor = _me(tk)
    row = _chan(tk, actor, channel, member=True, write=True)
    message = _msg(tk, row["id"], timestamp, "timestamp")
    values = {"c": row["id"], "ts": float(message["ts"])}
    pin = tk.db.one("SELECT * FROM slack_pins WHERE channel = :c AND " + NEAR.format(col="message_ts") + " ORDER BY is_active DESC, id", values)
    if pin is not None and _b(pin.get("is_active")):
        raise _clash("already_pinned", "This message is pinned already.", field="timestamp", id=_ts(message["ts"]))
    if int(tk.db.scalar("SELECT COUNT(*) FROM slack_pins WHERE channel = :c AND is_active = 1", {"c": row["id"]}) or 0) >= 100:
        raise _over("too_many_pins", "A conversation holds at most 100 pins.", field="channel", limit=100)
    if pin is not None:
        tk.db.update("slack_pins", {"is_active": 1, "pinned_by": actor["id"], "pinned_at": _epoch(tk)}, {"id": pin["id"]})
    else:
        tk.db.insert("slack_pins", {"id": tk.ctx.ids.next("slack_pins", prefix="Pin", table="slack_pins"), "channel": row["id"], "message_ts": _ts(message["ts"]), "pinned_by": actor["id"], "pinned_at": _epoch(tk), "is_active": 1})
    return _done("The message was pinned.", channel=row["id"], timestamp=_ts(message["ts"]))


def pins_remove(tk, channel, timestamp):
    """pins.remove - by a member of the conversation."""
    actor = _me(tk)
    row = _chan(tk, actor, channel, member=True)
    stamp = _ts_arg(timestamp, "timestamp")
    pin = tk.db.one("SELECT * FROM slack_pins WHERE channel = :c AND is_active = 1 AND " + NEAR.format(col="message_ts"), {"c": row["id"], "ts": stamp})
    if pin is None:
        _msg(tk, row["id"], timestamp, "timestamp")
        raise _state("no_pin", "This message is not pinned.", field="timestamp", id=str(timestamp))
    tk.db.update("slack_pins", {"is_active": 0}, {"id": pin["id"]})
    return _done("The pin was removed.", channel=row["id"], timestamp=_ts(stamp))


def pins_list(tk, channel):
    """pins.list - the pinned messages of a conversation, the newest pin first."""
    actor = _me(tk)
    row = _chan(tk, actor, channel)
    items = []
    for pin in tk.db.query("SELECT * FROM slack_pins WHERE channel = :c AND is_active = 1 ORDER BY pinned_at DESC, id DESC", {"c": row["id"]}):
        message = tk.db.one("SELECT * FROM slack_messages WHERE channel = :c AND COALESCE(hidden, 0) = 0 AND " + NEAR.format(col="ts"), {"c": row["id"], "ts": float(pin["message_ts"])})
        if message is not None:
            items.append({"type": "message", "channel": row["id"], "created": pin.get("pinned_at"), "created_by": pin.get("pinned_by"), "message": _msg_out(tk, message)})
    return {"items": items}


def _star_target(tk, actor: dict[str, Any], channel: Any, timestamp: Any, file: Any, file_comment: Any) -> dict[str, Any]:
    """What a star is put on, as the columns of ``slack_stars``."""
    kind = _one_item(channel, timestamp, file, file_comment, channel_alone=True)
    if kind == "file":
        return {"item_type": "file", "file": _file(tk, actor, file)["id"], "channel": None, "file_comment": None, "timestamp": None}
    if kind == "file_comment":
        return {"item_type": "file_comment", "file_comment": _file_comment(tk, actor, file_comment)["id"], "channel": None, "file": None, "timestamp": None}
    row = _chan(tk, actor, channel)
    if kind == "channel":
        return {"item_type": "channel", "channel": row["id"], "file": None, "file_comment": None, "timestamp": None}
    return {"item_type": "message", "channel": row["id"], "file": None, "file_comment": None, "timestamp": _ts(_msg(tk, row["id"], timestamp, "timestamp")["ts"])}


def _star_where(target: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    column = {"file": "file", "file_comment": "file_comment", "channel": "channel", "message": "channel"}[target["item_type"]]
    sql = f'"user" = :u AND item_type = :kind AND "{column}" = :key'
    values = {"kind": target["item_type"], "key": target[column]}
    if target["item_type"] == "message":
        sql += " AND " + NEAR.format(col='"timestamp"')
        values["ts"] = float(target["timestamp"])
    return sql, values


def stars_add(tk, channel=None, file=None, file_comment=None, timestamp=None):
    """stars.add - save a message, a conversation, a file or a file comment for oneself."""
    actor = _me(tk)
    target = _star_target(tk, actor, channel, timestamp, file, file_comment)
    sql, values = _star_where(target)
    if tk.db.exists("SELECT 1 FROM slack_stars WHERE " + sql, {"u": actor["id"], **values}):
        raise _clash("already_starred", f"You have saved this {target['item_type'].replace('_', ' ')} already.", item_type=target["item_type"])
    now = _stamp(tk)
    tk.db.insert("slack_stars", {"user": actor["id"], **target, "team_id": actor["team"], "created_at": now, "updated_at": now})
    return _done(f"The {target['item_type'].replace('_', ' ')} was saved.", **{key: value for key, value in target.items() if value is not None})


def stars_remove(tk, channel=None, file=None, file_comment=None, timestamp=None):
    """stars.remove."""
    actor = _me(tk)
    target = _star_target(tk, actor, channel, timestamp, file, file_comment)
    sql, values = _star_where(target)
    if not tk.db.exists("SELECT 1 FROM slack_stars WHERE " + sql, {"u": actor["id"], **values}):
        raise _state("not_starred", f"You have not saved this {target['item_type'].replace('_', ' ')}.", item_type=target["item_type"])
    if target["channel"]:
        _keep_member(tk, target["channel"], actor["id"])
    tk.db.execute("DELETE FROM slack_stars WHERE " + sql, {"u": actor["id"], **values})
    return _done(f"The {target['item_type'].replace('_', ' ')} is no longer saved.", **{key: value for key, value in target.items() if value is not None})


def stars_list(tk, count=None, cursor=None, limit=None, page=None, team_id=None):
    """stars.list - one's own saved items, the newest first. Items that can no longer be reached are left out."""
    actor = _me(tk)
    _team(tk, actor, team_id)
    reach, items = _reach(tk, actor), []
    for star in tk.db.query('SELECT * FROM slack_stars WHERE "user" = :u ORDER BY created_at DESC, item_type, channel, "timestamp"', {"u": actor["id"]}):
        created = _to_epoch(str(star.get("created_at") or "").split(".")[0])
        try:
            if star["item_type"] == "file":
                items.append({"type": "file", "file": _file_out(tk, _file(tk, actor, star["file"])), "date_create": created})
            elif star["item_type"] == "file_comment":
                items.append({"type": "file_comment", "comment": _comment_out(_file_comment(tk, actor, star["file_comment"])), "date_create": created})
            elif star["channel"] in reach and star["item_type"] == "channel":
                items.append({"type": "channel", "channel": star["channel"], "date_create": created})
            elif star["channel"] in reach:
                message = tk.db.one("SELECT * FROM slack_messages WHERE channel = :c AND COALESCE(hidden, 0) = 0 AND " + NEAR.format(col="ts"), {"c": star["channel"], "ts": float(star["timestamp"])})
                if message is not None:
                    items.append({"type": "message", "channel": star["channel"], "message": _msg_out(tk, message), "date_create": created})
        except ToolError:
            continue
    return _dual_page("items", items, cursor, limit, page, count)


# ======================================================================================================
# Files (hosted in ``slack_files``, remote in ``slack_remote_files``) and file comments
# ======================================================================================================
MIME = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif", "csv": "text/csv", "txt": "text/plain", "text": "text/plain",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "json": "application/json", "zip": "application/zip", "md": "text/markdown", "html": "text/html"}
FILE_KINDS = {"images": ("png", "jpg", "jpeg", "gif", "bmp", "svg"), "pdfs": ("pdf",), "zips": ("zip", "gz", "tar"), "gdocs": ("gdoc", "gsheet", "gslides")}
FILE_NOTE = "Only the description of the file is kept: this environment stores and transfers no file content."


def _file_channels(row: dict[str, Any]) -> list[str]:
    return [item for item in (_j(row.get("channels"), []) or []) if isinstance(item, str)]


def _can_read(place: dict[str, Any] | None) -> bool:
    return place is not None and (_kind(place) == "public_channel" or place["_member"])


def _file(tk, actor: dict[str, Any], file_id: Any, field: str = "file", *, remote: bool | None = None, pending: bool = False) -> dict[str, Any]:
    """A file the acting user can see: their own, one shared into a conversation they can read, or (for an
    admin) one of the organization. ``remote`` narrows to hosted (False) or remote (True) files."""
    row = None
    if isinstance(file_id, str):
        if remote is not True:
            row = tk.db.one("SELECT * FROM slack_files WHERE id = :id", {"id": file_id})
        if row is None and remote is not False:
            row = tk.db.one("SELECT * FROM slack_remote_files WHERE id = :id", {"id": file_id})
            row = {**row, "_remote": True, "user": row.get("created_by")} if row else None
    if row is not None and not pending and row.get("upload_status") == "pending":
        row = None
    if row is not None:
        reach = _reach(tk, actor)
        owner = tk.db.one("SELECT team_id FROM slack_users WHERE id = :id", {"id": row.get("user")}) or {}
        team = row.get("team_id") or owner.get("team_id")
        seen = row.get("user") == actor["id"] or any(_can_read(reach.get(channel)) for channel in _file_channels(row)) or (team in actor["teams"] and (actor["admin"] or row.get("_remote")))
        row = row if seen else None
    if row is None:
        raise _missing("file_not_found", f"No file {file_id!r} that you can see.", field=field, id=file_id)
    return row


def _comments(tk, file_id: str) -> list[dict[str, Any]]:
    return tk.db.query('SELECT * FROM slack_file_comments WHERE file_id = :f ORDER BY "timestamp", id', {"f": file_id})


def _comment_out(row: dict[str, Any]) -> dict[str, Any]:
    return {"id": row["id"], "file": row.get("file_id"), "user": row.get("user_id"), "comment": row.get("comment"), "timestamp": _to_epoch(str(row.get("timestamp") or "").split(".")[0]), "created": _to_epoch(str(row.get("created_at") or "").split(".")[0])}


def _file_comment(tk, actor: dict[str, Any], comment_id: Any, field: str = "file_comment") -> dict[str, Any]:
    row = tk.db.one("SELECT * FROM slack_file_comments WHERE id = :id", {"id": comment_id}) if isinstance(comment_id, str) else None
    try:
        if row is not None:
            _file(tk, actor, row["file_id"])
    except ToolError:
        row = None
    if row is None:
        raise _missing("file_comment_not_found", f"No file comment {comment_id!r} that you can see.", field=field, id=comment_id)
    return row


def _file_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    """A file as tools show it. ``comments_count`` counts the comments that exist."""
    count = int(tk.db.scalar("SELECT COUNT(*) FROM slack_file_comments WHERE file_id = :f", {"f": row["id"]}) or 0)
    if row.get("_remote"):
        return {"id": row["id"], "title": row.get("title"), "filetype": row.get("filetype"), "is_external": True, "external_type": "app", "external_id": row.get("external_id"),
                "external_url": row.get("external_url"), "url_private": row.get("external_url"), "user": row.get("created_by"), "created": _to_epoch(row.get("created_at")),
                "updated": _to_epoch(row.get("updated_at")), "has_preview_image": bool(row.get("preview_image")), "channels": _file_channels(row), "comments_count": count}
    shared = _b(row.get("public_url_shared"))
    return {"id": row["id"], "team_id": row.get("team_id"), "user": row.get("user"), "name": row.get("name"), "title": row.get("title"), "filetype": row.get("filetype"),
            "mimetype": row.get("mimetype"), "pretty_type": row.get("pretty_type"), "mode": row.get("mode"), "size": row.get("size"), "is_public": _b(row.get("is_public")),
            "is_external": _b(row.get("is_external")), "created": row.get("created"), "updated": row.get("updated"), "permalink": row.get("permalink"), "url_private": row.get("url_private"),
            "public_url_shared": shared, "permalink_public": row.get("permalink_public") if shared else None, "channels": _file_channels(row), "comments_count": count}


def _file_with_comments(tk, row: dict[str, Any], cursor=None, limit=None, page=None, count=None) -> dict[str, Any]:
    listed = _dual_page("comments", [_comment_out(found) for found in _comments(tk, row["id"])], cursor, limit, page, count)
    return {"file": _file_out(tk, row), **listed}


def _file_admin(tk, actor: dict[str, Any], row: dict[str, Any], what: str) -> None:
    if row.get("user") != actor["id"] and not actor["admin"]:
        raise _denied("cant_delete_file" if "delete" in what or "remove" in what else "not_allowed", f"Only the owner of a file or an admin may {what}.", file=row["id"], owner=row.get("user"))


def _share_targets(tk, actor: dict[str, Any], channels: Any, channel_id: Any = None, thread_ts: Any = None) -> tuple[list[dict[str, Any]], float | None]:
    """The conversations a file is shared into (the acting user posts there, so they must be a member)."""
    wanted = _ids(channels, "channels", required=False)
    if channel_id not in (None, "") and channel_id not in wanted:
        wanted.insert(0, channel_id)
    rows = [_chan(tk, actor, channel, "channels", member=True, write=True) for channel in wanted]
    parent = None
    if thread_ts not in (None, ""):
        if len(rows) != 1:
            raise _bad("invalid_arguments", "thread_ts needs exactly one channel to share into.", field="thread_ts")
        parent = _thread_parent(tk, rows[0]["id"], thread_ts)
    return rows, parent


def _share_files(tk, actor: dict[str, Any], files: list[dict[str, Any]], rows: list[dict[str, Any]], parent: float | None, comment: Any = None, blocks: Any = None) -> list[dict[str, Any]]:
    """Post one message with the files into each conversation and note the conversation on the files."""
    shares = []
    for row in rows:
        message = _insert_message(tk, actor, row, comment or "", blocks=blocks, thread_ts=parent)
        tk.db.update("slack_messages", {"files": _dump([found["id"] for found in files])}, {"channel": row["id"], "ts": message["ts"]})
        shares.append({"channel": row["id"], "ts": _ts(message["ts"])})
    for found in files:
        table = "slack_remote_files" if found.get("_remote") else "slack_files"
        merged = _file_channels(found) + [row["id"] for row in rows if row["id"] not in _file_channels(found)]
        values: dict[str, Any] = {"channels": _dump(merged), "updated_at": _stamp(tk)}
        if not found.get("_remote") and any(_kind(row) == "public_channel" for row in rows):
            values["is_public"] = 1
        tk.db.update(table, values, {"id": found["id"]})
    return shares


def _new_file(tk, actor: dict[str, Any], name: str, title: str | None, filetype: str | None, size: int, mode: str, status: str | None = None) -> dict[str, Any]:
    file_id = tk.ctx.ids.next("slack_files", prefix="F", width=10, table="slack_files")
    extension = (filetype or (name.rsplit(".", 1)[1] if "." in name else "text")).lower()
    team, now = _team_row(tk, actor["team"]), _epoch(tk)
    tk.db.insert(
        "slack_files",
        {"id": file_id, "team_id": actor["team"], "user": actor["id"], "username": actor["row"].get("name"), "name": name, "title": title or (name.rsplit(".", 1)[0] if "." in name else name),
         "filetype": extension, "mimetype": MIME.get(extension, "application/octet-stream"), "pretty_type": extension.upper(), "mode": mode, "size": size, "is_public": 0, "is_external": 0,
         "created": now, "updated": now, "permalink": f"https://{team.get('domain') or 'workspace'}.slack.com/files/{actor['id']}/{file_id}/{name}",
         "url_private": f"https://files.slack.com/files-pri/{actor['team']}-{file_id}/{name}", "url_private_download": f"https://files.slack.com/files-pri/{actor['team']}-{file_id}/download/{name}",
         "comments_count": 0, "channels": "[]", "groups": "[]", "ims": "[]", "public_url_shared": 0, "top_file": 0, "upload_status": status, "created_at": _stamp(tk), "updated_at": _stamp(tk)},
    )
    return tk.db.one("SELECT * FROM slack_files WHERE id = :id", {"id": file_id})


def _file_name(value: Any, field: str = "filename") -> str:
    name = _text(value, field, limit=255) or ""
    if "/" in name or "\\" in name:
        raise _bad("invalid_arguments", f"{field} must be a plain file name without a path.", field=field)
    return name


def files_upload(tk, content=None, file=None, filename=None, filetype=None, title=None, initial_comment=None, channels=None, thread_ts=None):
    """files.upload - the file is described and, when channels are named, shared there with one message each."""
    actor = _me(tk)
    if (content in (None, "")) == (file in (None, "")):
        raise _bad("invalid_arguments", "Give either content (a text snippet) or file (base64 data), not both.", field="content")
    if content not in (None, ""):
        size, mode = len(str(content).encode("utf-8")), "snippet"
        if size > 1_000_000:
            raise _over("file_too_large", "A snippet may be at most 1 MB.", field="content", size=size, limit=1_000_000)
    else:
        try:
            size, mode = len(base64.b64decode(str(file), validate=True)), "hosted"
        except ValueError:
            raise _bad("invalid_file", "file must be base64 data.", field="file") from None
    name = _file_name(filename if filename not in (None, "") else ("snippet.txt" if mode == "snippet" else "file"))
    rows, parent = _share_targets(tk, actor, channels, thread_ts=thread_ts)
    if initial_comment not in (None, "") and not rows:
        raise _bad("invalid_arguments", "initial_comment needs channels to share the file into.", field="initial_comment")
    created = _new_file(tk, actor, name, _text(title, "title", required=False, limit=255), _text(filetype, "filetype", required=False, limit=20), size, mode)
    shares = _share_files(tk, actor, [created], rows, parent, initial_comment)
    return {"file": _file_out(tk, _file(tk, actor, created["id"])), "shares": shares, "note": FILE_NOTE}


def files_get_upload_url_external(tk, length, filename, snippet_type=None, alt_txt=None):
    """files.getUploadURLExternal - opens an upload that files_complete_upload_external finishes. Nothing can be sent to the URL."""
    actor = _me(tk)
    if not isinstance(length, int) or isinstance(length, bool) or length < 1:
        raise _bad("invalid_arguments", "length must be the size of the file in bytes (1 or more).", field="length")
    if length > 1_000_000_000:
        raise _over("file_too_large", "A file may be at most 1 GB.", field="length", limit=1_000_000_000)
    created = _new_file(tk, actor, _file_name(filename), None, _text(snippet_type, "snippet_type", required=False, limit=20), length, "snippet" if snippet_type else "hosted", status="pending")
    return {"upload_url": f"https://files.slack.com/upload/v1/{created['id']}", "file_id": created["id"], "note": FILE_NOTE}


def files_complete_upload_external(tk, files, channel_id=None, thread_ts=None, channels=None, initial_comment=None, blocks=None):
    """files.completeUploadExternal - finish one's own open uploads and share them (one message per channel)."""
    actor = _me(tk)
    if not isinstance(files, list) or not files:
        raise _bad("invalid_arguments", "files must be a list of {id, title}.", field="files")
    found, seen = [], set()
    for item in files:
        file_id = item.get("id") if isinstance(item, dict) else None
        row = tk.db.one("SELECT * FROM slack_files WHERE id = :id AND user = :u", {"id": file_id, "u": actor["id"]}) if isinstance(file_id, str) else None
        if row is None or file_id in seen:
            raise _missing("file_not_found", f"No upload {file_id!r} of yours.", field="files", id=file_id)
        if row.get("upload_status") != "pending":
            raise _state("file_already_complete", f"Upload {file_id} was finished already.", field="files", id=file_id)
        seen.add(file_id)
        found.append((row, _text(item.get("title"), "title", required=False, limit=255)))
    rows, parent = _share_targets(tk, actor, channels, channel_id, thread_ts)
    if (initial_comment not in (None, "") or blocks not in (None, "")) and not rows:
        raise _bad("invalid_arguments", "initial_comment and blocks need a channel to share the files into.", field="initial_comment")
    parsed = _json_arg(blocks, "blocks")
    for row, title in found:
        tk.db.update("slack_files", {"upload_status": "complete", **({"title": title} if title else {}), "updated": _epoch(tk), "updated_at": _stamp(tk)}, {"id": row["id"]})
    done = [_file(tk, actor, row["id"]) for row, _title in found]
    shares = _share_files(tk, actor, done, rows, parent, initial_comment, parsed)
    return {"files": [_file_out(tk, _file(tk, actor, row["id"])) for row in done], "shares": shares, "note": FILE_NOTE}


def files_info(tk, file, count=None, page=None, cursor=None, limit=None):
    """files.info - the file and its comments."""
    actor = _me(tk)
    return _file_with_comments(tk, _file(tk, actor, file), cursor, limit, page, count)


def files_list(tk, channel=None, count=None, page=None, show_files_hidden_by_limit=None, team_id=None, ts_from=None, ts_to=None, types=None, user=None):
    """files.list - the hosted files you can see, newest first. No file here is hidden by a plan limit."""
    actor = _me(tk)
    team = _team(tk, actor, team_id) if team_id not in (None, "") else None
    only = _chan(tk, actor, channel)["id"] if channel not in (None, "") else None
    owner = _user(tk, actor, user)["id"] if user not in (None, "") else None
    low = _when(ts_from, "ts_from") if ts_from not in (None, "") else None
    high = _when(ts_to, "ts_to") if ts_to not in (None, "") else None
    kinds = [word.strip() for word in str(types or "all").split(",") if word.strip()]
    unknown = [word for word in kinds if word not in ("all", "spaces", "snippets", *FILE_KINDS)]
    if unknown:
        raise _bad("invalid_arguments", "types must be a comma-separated list of all, spaces, snippets, images, gdocs, zips and pdfs.", field="types", value=types)
    found = []
    for row in tk.db.query("SELECT * FROM slack_files WHERE COALESCE(upload_status, 'complete') = 'complete' ORDER BY created DESC, id DESC"):
        try:
            _file(tk, actor, row["id"])
        except ToolError:
            continue
        fits = "all" in kinds or ("snippets" in kinds and row.get("mode") == "snippet") or ("spaces" in kinds and row.get("mode") in ("space", "post")) or any(row.get("filetype") in FILE_KINDS.get(word, ()) for word in kinds)
        if not fits or (team and row.get("team_id") != team) or (only and only not in _file_channels(row)) or (owner and row.get("user") != owner):
            continue
        if (low is not None and int(row.get("created") or 0) < low) or (high is not None and int(row.get("created") or 0) > high):
            continue
        found.append(_file_out(tk, row))
    chunk, paging = _numbered(found, page, count, default=100)
    return {"files": chunk, "paging": paging}


def files_delete(tk, file):
    """files.delete - a hosted file, by its owner or an admin. Its comments and stars go with it."""
    actor = _me(tk)
    row = _file(tk, actor, file, remote=False)
    _file_admin(tk, actor, row, "delete it")
    tk.db.execute("DELETE FROM slack_stars WHERE file = :f", {"f": row["id"]})
    tk.db.execute("DELETE FROM slack_file_comments WHERE file_id = :f", {"f": row["id"]})
    tk.db.execute("DELETE FROM slack_files WHERE id = :f", {"f": row["id"]})
    return _done(f"File {row['id']} ({row.get('name')}) was deleted.", file=row["id"])


def files_comments_delete(tk, file, id):  # noqa: A002 - the parameter is called id
    """files.comments.delete - by the author of the comment or an admin."""
    actor = _me(tk)
    row = _file(tk, actor, file)
    comment = tk.db.one("SELECT * FROM slack_file_comments WHERE id = :id AND file_id = :f", {"id": id, "f": row["id"]}) if isinstance(id, str) else None
    if comment is None:
        raise _missing("file_comment_not_found", f"File {row['id']} has no comment {id!r}.", field="id", id=id)
    if comment.get("user_id") != actor["id"] and not actor["admin"]:
        raise _denied("cant_delete", "Only the author of a comment or an admin may delete it.", field="id", id=id, author=comment.get("user_id"))
    tk.db.execute("DELETE FROM slack_stars WHERE file_comment = :c", {"c": comment["id"]})
    tk.db.execute("DELETE FROM slack_file_comments WHERE id = :c", {"c": comment["id"]})
    return _done(f"Comment {comment['id']} was deleted.", file=row["id"], id=comment["id"])


def files_shared_public_url(tk, file, count=None, page=None):
    """files.sharedPublicURL - by the creator, or by anyone once the file is in a public channel."""
    actor = _me(tk)
    row = _file(tk, actor, file, remote=False)
    if row.get("user") != actor["id"] and not _b(row.get("is_public")):
        raise _denied("not_allowed", "Only the creator may make a file public that is not shared into a public channel.", field="file", id=row["id"])
    if _b(row.get("public_url_shared")):
        raise _clash("already_public", f"File {row['id']} has a public link already.", field="file", id=row["id"])
    tk.db.update("slack_files", {"public_url_shared": 1, "permalink_public": row.get("permalink_public") or f"https://slack-public.com/{row['id']}", "updated": _epoch(tk), "updated_at": _stamp(tk)}, {"id": row["id"]})
    return _file_with_comments(tk, _file(tk, actor, row["id"]), page=page, count=count)


def files_revoke_public_url(tk, file):
    """files.revokePublicURL - by the owner or an admin."""
    actor = _me(tk)
    row = _file(tk, actor, file, remote=False)
    _file_admin(tk, actor, row, "revoke its public link")
    if not _b(row.get("public_url_shared")):
        raise _state("not_public", f"File {row['id']} has no public link.", field="file", id=row["id"])
    tk.db.update("slack_files", {"public_url_shared": 0, "updated": _epoch(tk), "updated_at": _stamp(tk)}, {"id": row["id"]})
    return {"file": _file_out(tk, _file(tk, actor, row["id"]))}


# ------------------------------------------------------------------------------------------ remote files
def _remote(tk, actor: dict[str, Any], file: Any, external_id: Any) -> dict[str, Any]:
    if file in (None, "") and external_id in (None, ""):
        raise _bad("invalid_arguments", "Give file (the Slack id) or external_id.", field="file")
    if file not in (None, ""):
        row = _file(tk, actor, file, remote=True)
        if external_id not in (None, "") and row.get("external_id") != external_id:
            raise _missing("file_not_found", f"Remote file {file} does not carry external_id {external_id!r}.", field="external_id", id=external_id)
        return row
    found = tk.db.one("SELECT id FROM slack_remote_files WHERE external_id = :e ORDER BY id", {"e": external_id}) if isinstance(external_id, str) else None
    if found is None:
        raise _missing("file_not_found", f"No remote file with external_id {external_id!r}.", field="external_id", id=external_id)
    return _file(tk, actor, found["id"], "external_id", remote=True)


def _url(value: Any, field: str) -> str:
    text = _text(value, field, limit=2000) or ""
    if not re.match(r"^https?://[^\s/]+\.[^\s]+$", text):
        raise _bad("invalid_external_url", f"{field} must be a complete http or https address.", field=field, value=value)
    return text


def files_remote_add(tk, external_id, external_url, title, filetype=None, indexable_file_contents=None, preview_image=None):
    """files.remote.add - registers a file that lives elsewhere. An external_id can be registered once."""
    actor = _me(tk)
    external_id = _text(external_id, "external_id", limit=255)
    if tk.db.exists("SELECT 1 FROM slack_remote_files WHERE external_id = :e", {"e": external_id}):
        raise _clash("external_id_taken", f"A remote file with external_id {external_id!r} is registered already; update it instead.", field="external_id", id=external_id)
    file_id, now = tk.ctx.ids.next("slack_remote_files", prefix="F", width=10, table="slack_remote_files"), _stamp(tk)
    tk.db.insert("slack_remote_files", {"id": file_id, "external_id": external_id, "external_url": _url(external_url, "external_url"), "title": _text(title, "title", limit=255),
                                        "filetype": _text(filetype, "filetype", required=False, limit=20), "indexable_file_contents": _text(indexable_file_contents, "indexable_file_contents", required=False, limit=1_000_000),
                                        "preview_image": _text(preview_image, "preview_image", required=False), "created_by": actor["id"], "channels": "[]", "created_at": now, "updated_at": now})
    return {"file": _file_out(tk, _file(tk, actor, file_id))}


def files_remote_info(tk, file=None, external_id=None):
    """files.remote.info."""
    actor = _me(tk)
    return {"file": _file_out(tk, _remote(tk, actor, file, external_id))}


def files_remote_list(tk, cursor=None, limit=None, channel=None, ts_from=None, ts_to=None):
    """files.remote.list - the remote files you can see, newest first."""
    actor = _me(tk)
    only = _chan(tk, actor, channel)["id"] if channel not in (None, "") else None
    low = _when(ts_from, "ts_from") if ts_from is not None else None
    high = _when(ts_to, "ts_to") if ts_to is not None else None
    found = []
    for row in tk.db.query("SELECT id FROM slack_remote_files ORDER BY created_at DESC, id DESC"):
        try:
            item = _file(tk, actor, row["id"], remote=True)
        except ToolError:
            continue
        created = _to_epoch(item.get("created_at")) or 0
        if (only and only not in _file_channels(item)) or (low is not None and created < low) or (high is not None and created > high):
            continue
        found.append(_file_out(tk, item))
    return _listed("files", found, cursor, limit, default=100, maximum=200)


def files_remote_update(tk, file=None, external_id=None, external_url=None, title=None, filetype=None, indexable_file_contents=None, preview_image=None):
    """files.remote.update - by the user who registered the file or an admin."""
    actor = _me(tk)
    row = _remote(tk, actor, file, external_id)
    _file_admin(tk, actor, row, "change it")
    changes: dict[str, Any] = {}
    if external_url is not None:
        changes["external_url"] = _url(external_url, "external_url")
    for name, value, limit in (("title", title, 255), ("filetype", filetype, 20), ("indexable_file_contents", indexable_file_contents, 1_000_000), ("preview_image", preview_image, None)):
        if value is not None:
            changes[name] = _text(value, name, required=name == "title", limit=limit)
    if not changes:
        raise _bad("invalid_arguments", "Name at least one of external_url, title, filetype, indexable_file_contents and preview_image.", field="title")
    tk.db.update("slack_remote_files", {**changes, "updated_at": _stamp(tk)}, {"id": row["id"]})
    return {"file": _file_out(tk, _file(tk, actor, row["id"]))}


def files_remote_remove(tk, file=None, external_id=None):
    """files.remote.remove - by the user who registered the file or an admin. Its comments and stars go with it."""
    actor = _me(tk)
    row = _remote(tk, actor, file, external_id)
    _file_admin(tk, actor, row, "remove it")
    tk.db.execute("DELETE FROM slack_stars WHERE file = :f OR file_comment IN (SELECT id FROM slack_file_comments WHERE file_id = :f)", {"f": row["id"]})
    tk.db.execute("DELETE FROM slack_file_comments WHERE file_id = :f", {"f": row["id"]})
    tk.db.execute("DELETE FROM slack_remote_files WHERE id = :f", {"f": row["id"]})
    return _done(f"Remote file {row['id']} ({row.get('title')}) was removed.", file=row["id"], external_id=row.get("external_id"))


def files_remote_share(tk, channels, external_id=None, file=None):
    """files.remote.share - one message with the file in each channel named (the acting user must be a member)."""
    actor = _me(tk)
    row = _remote(tk, actor, file, external_id)
    rows, _parent = _share_targets(tk, actor, _ids(channels, "channels"))
    already = [found["id"] for found in rows if found["id"] in _file_channels(row)]
    if already:
        raise _clash("already_shared", f"Remote file {row['id']} is shared in {', '.join(already)} already.", field="channels", channels=already)
    shares = _share_files(tk, actor, [row], rows, None)
    return {"file": _file_out(tk, _file(tk, actor, row["id"])), "shares": shares}


# ======================================================================================================
# Search
# ======================================================================================================
_TOKEN = re.compile(r'(-?)(?:"([^"]+)"|(\S+))')
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MARK = ("\ue000", "\ue001")


def _query(tk, actor: dict[str, Any], query: Any) -> dict[str, Any]:
    """A search query: words (all must occur), "phrases", -excluded words, OR between words, and the filters
    in:channel, from:user, before:/after:/on:YYYY-MM-DD, has:pin|reaction|link|star and type:filetype."""
    text = _text(query, "query", word="no_query", limit=1000) or ""
    parsed: dict[str, Any] = {"groups": [[]], "none": [], "in": [], "from": [], "has": [], "type": [], "before": None, "after": None, "on": None}
    for minus, phrase, word in _TOKEN.findall(text):
        term = phrase or word
        key, _, value = term.partition(":")
        key = key.lower()
        if not phrase and value and key in ("in", "from", "has", "type", "before", "after", "on", "during"):
            value = value.strip("<>#@")
            if key in ("before", "after", "on", "during"):
                if not _DAY.match(value):
                    raise _bad("invalid_query", f"{key}: takes a date as YYYY-MM-DD.", field="query", value=term)
                parsed["on" if key == "during" else key] = int(datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=UTC).timestamp())
            elif key == "has" and value not in ("pin", "reaction", "link", "star"):
                raise _bad("invalid_query", "has: takes pin, reaction, link or star.", field="query", value=term)
            else:
                parsed[key].append(value.split("|")[0].lower() if key != "has" else value)
        elif not phrase and not minus and term == "OR":
            parsed["groups"].append([])
        elif minus:
            parsed["none"].append(term.lower())
        else:
            parsed["groups"][-1].append(term.lower())
    parsed["groups"] = [group for group in parsed["groups"] if group]
    if "me" in parsed["from"]:
        parsed["from"] = [actor["id"].lower() if item == "me" else item for item in parsed["from"]]
    return parsed


def _score(parsed: dict[str, Any], text: str) -> int:
    """How well a text fits: 0 for no match, else the number of times the words of the best group occur."""
    low = text.lower()
    if any(word in low for word in parsed["none"]):
        return 0
    if not parsed["groups"]:
        return 1
    return max((sum(low.count(word) for word in group) if all(word in low for word in group) else 0) for group in parsed["groups"])


def _day_ok(parsed: dict[str, Any], moment: float) -> bool:
    if parsed["before"] is not None and moment >= parsed["before"]:
        return False
    if parsed["after"] is not None and moment < parsed["after"] + 86400:
        return False
    return parsed["on"] is None or parsed["on"] <= moment < parsed["on"] + 86400


def _marked(parsed: dict[str, Any], text: str) -> str:
    words = sorted({word for group in parsed["groups"] for word in group}, key=len, reverse=True)
    return re.sub("|".join(re.escape(word) for word in words), lambda found: MARK[0] + found.group(0) + MARK[1], text, flags=re.IGNORECASE) if words else text


def _order(matches: list[tuple[int, float, dict[str, Any]]], sort: Any, sort_dir: Any) -> list[dict[str, Any]]:
    by = _one_of(sort, ("score", "timestamp"), "sort", "score")
    down = _one_of(sort_dir, ("asc", "desc"), "sort_dir", "desc") == "desc"
    ordered = sorted(matches, key=lambda item: ((item[0], item[1]) if by == "score" else (item[1], item[0]), item[2].get("iid", "")), reverse=down)
    return [item[2] for item in ordered]


def _find_messages(tk, actor: dict[str, Any], parsed: dict[str, Any], team: str | None, highlight: bool) -> list[tuple[int, float, dict[str, Any]]]:
    reach, users, found = _reach(tk, actor), {}, []
    for row in tk.db.query("SELECT * FROM slack_messages WHERE COALESCE(hidden, 0) = 0 AND COALESCE(subtype, '') != 'tombstone' ORDER BY ts"):
        place = reach.get(row["channel"])
        if not _can_read(place) or (team and place.get("team_id") != team):
            continue
        if parsed["in"] and not ({str(place.get("name") or "").lower(), place["id"].lower()} & set(parsed["in"])):
            continue
        if row.get("user") not in users:
            users[row.get("user")] = tk.db.one("SELECT id, name, team_id FROM slack_users WHERE id = :id", {"id": row.get("user")}) or {}
        author = users[row.get("user")]
        if parsed["from"] and not ({str(author.get("id") or "").lower(), str(author.get("name") or "").lower()} & set(parsed["from"])):
            continue
        if parsed["type"] or not _day_ok(parsed, float(row["ts"])):
            continue
        text = row.get("text") or ""
        score = _score(parsed, text)
        if not score:
            continue
        values = {"c": row["channel"], "ts": float(row["ts"])}
        checks = {"pin": "SELECT 1 FROM slack_pins WHERE channel = :c AND is_active = 1 AND " + NEAR.format(col="message_ts"), "reaction": "SELECT 1 FROM slack_reactions WHERE channel = :c AND " + NEAR.format(col="message_ts"),
                  "star": "SELECT 1 FROM slack_stars WHERE channel = :c AND item_type = 'message' AND " + NEAR.format(col='"timestamp"')}
        if any((kind == "link" and not re.search(r"https?://", text)) or (kind in checks and not tk.db.exists(checks[kind], values)) for kind in parsed["has"]):
            continue
        found.append((score, float(row["ts"]), {"iid": f"{row['channel']}-{_ts(row['ts'])}", "type": "message", "team": place.get("team_id"), "user": row.get("user"), "username": author.get("name"), "ts": _ts(row["ts"]),
                                                "text": _marked(parsed, text) if highlight else text, "channel": {"id": place["id"], "name": place.get("name"), "is_private": _kind(place) != "public_channel", "is_im": _kind(place) == "im", "is_mpim": _kind(place) == "mpim"},
                                                "permalink": _permalink(tk, place, row["ts"], row.get("thread_ts"))}))
    return found


def _find_files(tk, actor: dict[str, Any], parsed: dict[str, Any], team: str | None, highlight: bool) -> list[tuple[int, float, dict[str, Any]]]:
    reach, found = _reach(tk, actor), []
    rows = [*tk.db.query("SELECT id FROM slack_files WHERE COALESCE(upload_status, 'complete') = 'complete' ORDER BY id"), *tk.db.query("SELECT id FROM slack_remote_files ORDER BY id")]
    for item in rows:
        try:
            row = _file(tk, actor, item["id"])
        except ToolError:
            continue
        created = float(row.get("created") or _to_epoch(row.get("created_at")) or 0)
        places = [reach[channel] for channel in _file_channels(row) if channel in reach]
        owner = tk.db.one("SELECT id, name FROM slack_users WHERE id = :id", {"id": row.get("user")}) or {}
        if team and (row.get("team_id") or team) != team and not any(place.get("team_id") == team for place in places):
            continue
        if parsed["in"] and not any({str(place.get("name") or "").lower(), place["id"].lower()} & set(parsed["in"]) for place in places):
            continue
        if parsed["from"] and not ({str(owner.get("id") or "").lower(), str(owner.get("name") or "").lower()} & set(parsed["from"])):
            continue
        if (parsed["type"] and str(row.get("filetype") or "").lower() not in parsed["type"]) or parsed["has"] or not _day_ok(parsed, created):
            continue
        score = _score(parsed, " ".join(str(row.get(column) or "") for column in ("name", "title", "indexable_file_contents")))
        if not score:
            continue
        shown = _file_out(tk, row)
        if highlight:
            shown["title"] = _marked(parsed, str(shown.get("title") or ""))
        found.append((score, created, {**shown, "iid": row["id"]}))
    return found


def _search_page(matches: list[dict[str, Any]], page: Any, count: Any, cursor: Any = None) -> dict[str, Any]:
    for item in matches:
        item.pop("iid", None)
    if cursor not in (None, ""):
        chunk, following = _page(matches, None if cursor == "*" else cursor, count, default=20, maximum=100)
        return {"total": len(matches), "matches": chunk, "paging": {"count": len(chunk), "total": len(matches), "page": 1, "pages": 1}, "response_metadata": {"next_cursor": following}}
    chunk, paging = _numbered(matches, page, count, default=20, maximum=100)
    first = (paging["page"] - 1) * paging["count"]
    return {"total": len(matches), "matches": chunk, "paging": paging,
            "pagination": {"total_count": len(matches), "page": paging["page"], "per_page": paging["count"], "page_count": paging["pages"], "first": first + 1 if chunk else 0, "last": first + len(chunk)}}


def _search(tk, query, count, highlight, page, sort, sort_dir, team_id, *, messages: bool, files: bool, cursor=None):
    actor = _me(tk)
    team = _team(tk, actor, team_id) if team_id not in (None, "") else None
    parsed = _query(tk, actor, query)
    result: dict[str, Any] = {"query": query}
    if messages:
        result["messages"] = _search_page(_order(_find_messages(tk, actor, parsed, team, bool(highlight)), sort, sort_dir), page, count, cursor)
    if files:
        result["files"] = _search_page(_order(_find_files(tk, actor, parsed, team, bool(highlight)), sort, sort_dir), page, count)
    return result


def search_messages(tk, query, count=None, cursor=None, highlight=False, page=None, sort=None, sort_dir=None, team_id=None):
    """search.messages - in the conversations you can read. The score is the number of times the words occur."""
    return _search(tk, query, count, highlight, page, sort, sort_dir, team_id, messages=True, files=False, cursor=cursor)


def search_files(tk, query, count=None, highlight=False, page=None, sort=None, sort_dir=None, team_id=None):
    """search.files - name, title and indexed text of the files you can see."""
    return _search(tk, query, count, highlight, page, sort, sort_dir, team_id, messages=False, files=True)


def search_all(tk, query, count=None, highlight=False, page=None, sort=None, sort_dir=None, team_id=None):
    """search.all - messages and files in one answer."""
    return _search(tk, query, count, highlight, page, sort, sort_dir, team_id, messages=True, files=True)


# ======================================================================================================
# Bookmarks
# ======================================================================================================
BOOKMARK_TYPES = ("link", "doc", "message")


def _bookmark_out(row: dict[str, Any]) -> dict[str, Any]:
    return {"id": row["id"], "channel_id": row.get("channel_id"), "title": row.get("title"), "type": row.get("type"), "link": row.get("link"), "emoji": row.get("emoji"), "icon_url": row.get("icon_url"),
            "entity_id": row.get("entity_id"), "access_level": row.get("access_level"), "parent_id": row.get("parent_id"), "rank": row.get("rank"), "date_created": _to_epoch(row.get("created_at")),
            "date_updated": _to_epoch(row.get("updated_at")), "last_updated_by_user_id": row.get("last_updated_by_user_id"), "last_updated_by_team_id": row.get("last_updated_by_team_id")}


def _bookmark(tk, channel_id: str, bookmark_id: Any) -> dict[str, Any]:
    row = tk.db.one("SELECT * FROM slack_bookmarks WHERE id = :id AND channel_id = :c", {"id": bookmark_id, "c": channel_id}) if isinstance(bookmark_id, str) else None
    if row is None:
        raise _missing("bookmark_not_found", f"Conversation {channel_id} has no bookmark {bookmark_id!r}.", field="bookmark_id", id=bookmark_id)
    return row


def _emoji_arg(value: Any) -> str | None:
    text = _text(value, "emoji", required=False, limit=100)
    if text is not None and not re.fullmatch(r":?[a-z0-9_+'-]+:?", text):
        raise _bad("invalid_emoji", "emoji must be an emoji name such as :bookmark: or bookmark.", field="emoji", value=value)
    return text


def bookmarks_list(tk, channel_id):
    """bookmarks.list - in the order of their rank."""
    actor = _me(tk)
    row = _chan(tk, actor, channel_id, "channel_id")
    return {"bookmarks": [_bookmark_out(found) for found in tk.db.query("SELECT * FROM slack_bookmarks WHERE channel_id = :c ORDER BY rank, created_at, id", {"c": row["id"]})]}


def bookmarks_add(tk, channel_id, title, type, link=None, emoji=None, entity_id=None, access_level=None, parent_id=None):  # noqa: A002
    """bookmarks.add - by a member of the conversation. A bookmark of type link needs its link."""
    actor = _me(tk)
    row = _chan(tk, actor, channel_id, "channel_id", member=True, write=True)
    kind = _one_of(type, BOOKMARK_TYPES, "type")
    if kind == "link" and link in (None, ""):
        raise _bad("invalid_link", "A bookmark of type link needs link.", field="link")
    if parent_id not in (None, ""):
        _bookmark(tk, row["id"], parent_id)
    now, bookmark_id = _stamp(tk), _new_id(tk, "Bk", "slack_bookmarks", length=12)
    last = tk.db.scalar("SELECT MAX(rank) FROM slack_bookmarks WHERE channel_id = :c", {"c": row["id"]})
    tk.db.insert("slack_bookmarks", {"id": bookmark_id, "channel_id": row["id"], "title": _text(title, "title", limit=255), "type": kind, "link": _url(link, "link") if link not in (None, "") else None, "emoji": _emoji_arg(emoji),
                                     "entity_id": _text(entity_id, "entity_id", required=False, limit=255), "access_level": _one_of(access_level, ("read", "write"), "access_level", "write"),
                                     "parent_id": parent_id or None, "rank": (str(last) if last else "") + "n", "last_updated_by_user_id": actor["id"], "last_updated_by_team_id": actor["team"], "created_at": now, "updated_at": now})
    return {"bookmark": _bookmark_out(_bookmark(tk, row["id"], bookmark_id))}


def bookmarks_edit(tk, channel_id, bookmark_id, title=None, link=None, emoji=None):
    """bookmarks.edit - by a member of the conversation."""
    actor = _me(tk)
    row = _chan(tk, actor, channel_id, "channel_id", member=True, write=True)
    found = _bookmark(tk, row["id"], bookmark_id)
    changes: dict[str, Any] = {}
    if title is not None:
        changes["title"] = _text(title, "title", limit=255)
    if link is not None:
        changes["link"] = _url(link, "link")
    if emoji is not None:
        changes["emoji"] = _emoji_arg(emoji)
    if not changes:
        raise _bad("invalid_arguments", "Name at least one of title, link and emoji.", field="title")
    tk.db.update("slack_bookmarks", {**changes, "last_updated_by_user_id": actor["id"], "last_updated_by_team_id": actor["team"], "updated_at": _stamp(tk)}, {"id": found["id"]})
    return {"bookmark": _bookmark_out(_bookmark(tk, row["id"], found["id"]))}


def bookmarks_remove(tk, channel_id, bookmark_id, quip_section_id=None):
    """bookmarks.remove - by a member of the conversation. Bookmarks filed under it go too."""
    actor = _me(tk)
    row = _chan(tk, actor, channel_id, "channel_id", member=True)
    found = _bookmark(tk, row["id"], bookmark_id)
    if quip_section_id not in (None, "") and found.get("quip_section_id") != quip_section_id:
        raise _missing("bookmark_not_found", f"Bookmark {found['id']} is not in Quip section {quip_section_id!r}.", field="quip_section_id", id=quip_section_id)
    children = tk.db.execute("DELETE FROM slack_bookmarks WHERE channel_id = :c AND parent_id = :p", {"c": row["id"], "p": found["id"]})
    tk.db.execute("DELETE FROM slack_bookmarks WHERE id = :id", {"id": found["id"]})
    return _done(f"Bookmark {found['id']} ({found.get('title')}) was removed.", bookmark_id=found["id"], channel_id=row["id"], removed_children=int(children or 0))


# ======================================================================================================
# User groups
# ======================================================================================================
def _group(tk, actor: dict[str, Any], usergroup: Any, team_id: Any = None, *, enabled: bool = False) -> dict[str, Any]:
    team = _team(tk, actor, team_id) if team_id not in (None, "") else None
    row = tk.db.one("SELECT * FROM slack_user_groups WHERE id = :id", {"id": usergroup}) if isinstance(usergroup, str) else None
    if row is None or row["team_id"] not in actor["teams"] or (team and team not in _group_teams(tk, row)):
        raise _missing("no_such_subteam", f"No user group {usergroup!r} in {'workspace ' + team if team else 'your organization'}.", field="usergroup", id=usergroup)
    if enabled and not _b(row.get("is_active")):
        raise _state("subteam_disabled", f"User group {row['id']} ({row.get('name')}) is disabled.", field="usergroup", id=row["id"])
    return row


def _group_teams(tk, row: dict[str, Any]) -> list[str]:
    """The workspaces a user group is available in: its own and those it was added to."""
    return [row["team_id"], *[link["team_id"] for link in tk.db.query("SELECT team_id FROM slack_usergroup_teams WHERE usergroup_id = :g ORDER BY team_id", {"g": row["id"]}) if link["team_id"] != row["team_id"]]]


def _group_channels(tk, group_id: str) -> tuple[list[str], list[str]]:
    rows = tk.db.query("SELECT channel_id, is_default FROM slack_usergroup_channels WHERE usergroup_id = :g ORDER BY channel_id", {"g": group_id})
    return [row["channel_id"] for row in rows if _b(row["is_default"])], [row["channel_id"] for row in rows if not _b(row["is_default"])]


def _group_out(tk, row: dict[str, Any], *, count: bool = False, users: bool = False) -> dict[str, Any]:
    """A user group. ``user_count`` counts the stored member list (the seed's member_count is not a count)."""
    members = [user for user in (_j(row.get("user_ids"), []) or []) if isinstance(user, str)]
    default, extra = _group_channels(tk, row["id"])
    active = _b(row.get("is_active"))
    result: dict[str, Any] = {"id": row["id"], "team_id": row.get("team_id"), "is_usergroup": True, "name": row.get("name"), "description": row.get("description") or "", "handle": row.get("handle"),
                              "is_external": _b(row.get("is_external")), "is_active": active, "date_create": _to_epoch(row.get("date_create")), "date_update": _to_epoch(row.get("date_update")),
                              "date_delete": 0 if active else _to_epoch(row.get("date_update")), "created_by": row.get("created_by"), "updated_by": row.get("updated_by"),
                              "prefs": {"channels": default, "additional_channels": extra, "groups": []}, "enable_section": _b(row.get("enable_section"))}
    if users:
        result["users"] = members
    if count:
        result["user_count"] = len(members)
    return result


def _group_word(tk, team: str, column: str, value: str, word: str, but: str = "") -> None:
    if tk.db.exists(f"SELECT 1 FROM slack_user_groups WHERE team_id = :t AND LOWER({column}) = :v AND id != :but", {"t": team, "v": value.lower(), "but": but}):
        raise _clash(word, f"Workspace {team} already has a user group with {column} {value!r}.", field=column, value=value)


def _set_group_channels(tk, actor: dict[str, Any], group: dict[str, Any], channels: Any, additional: Any) -> None:
    """Replace the default and / or the additional channels of a group (``None`` leaves a list as it is)."""
    for given, default in ((channels, 1), (additional, 0)):
        if given is None:
            continue
        wanted = [_chan(tk, actor, channel, "channels" if default else "additional_channels", kinds=("public_channel", "private_channel"))["id"] for channel in _ids(given, "channels", required=False)]
        tk.db.execute("DELETE FROM slack_usergroup_channels WHERE usergroup_id = :g AND COALESCE(is_default, 0) = :d", {"g": group["id"], "d": default})
        now = _stamp(tk)
        for channel in wanted:
            tk.db.execute("DELETE FROM slack_usergroup_channels WHERE usergroup_id = :g AND channel_id = :c", {"g": group["id"], "c": channel})
            tk.db.insert("slack_usergroup_channels", {"id": _new_id(tk, "I", "slack_usergroup_channels", length=12), "usergroup_id": group["id"], "channel_id": channel, "team_id": group["team_id"],
                                                      "is_default": default, "added_by": actor["id"], "added_at": now, "created_at": now, "updated_at": now})


def usergroups_list(tk, include_count=False, include_disabled=False, include_users=False, team_id=None):
    """usergroups.list - the user groups of one workspace (the acting user's by default)."""
    actor = _me(tk)
    team = _team(tk, actor, team_id)
    rows = tk.db.query("SELECT * FROM slack_user_groups WHERE team_id = :t OR id IN (SELECT usergroup_id FROM slack_usergroup_teams WHERE team_id = :t) ORDER BY name, id", {"t": team})
    rows = [row for row in rows if row["team_id"] in actor["teams"]]
    return {"usergroups": [_group_out(tk, row, count=bool(include_count), users=bool(include_users)) for row in rows if include_disabled or _b(row.get("is_active"))]}


def usergroups_create(tk, name, description=None, handle=None, channels=None, additional_channels=None, include_count=False, team_id=None, enable_section=None):
    """usergroups.create - not for guests. Name and handle are unique in the workspace."""
    actor = _me(tk)
    _no_guest(actor, "create user groups")
    team = _team(tk, actor, team_id)
    name = _text(name, "name", limit=255)
    _group_word(tk, team, "name", name, "name_already_exists")
    handle = _text(handle, "handle", required=False, limit=21)
    if handle is not None:
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", handle):
            raise _bad("invalid_handle", "handle may hold lowercase letters, digits, periods, hyphens and underscores.", field="handle", value=handle)
        _group_word(tk, team, "handle", handle, "handle_already_exists")
    if enable_section and not _ids(channels, "channels", required=False):
        raise _bad("invalid_arguments", "enable_section needs at least one default channel.", field="enable_section")
    group_id, now = _new_id(tk, "S", "slack_user_groups"), _epoch(tk)
    tk.db.insert("slack_user_groups", {"id": group_id, "team_id": team, "enterprise_id": actor["ent"], "name": name, "description": _text(description, "description", required=False, limit=1000), "handle": handle,
                                       "is_external": 0, "is_active": 1, "member_count": 0, "user_ids": "[]", "date_create": now, "date_update": now, "created_by": actor["id"], "updated_by": actor["id"],
                                       "enable_section": 1 if enable_section else 0, "created_at": _stamp(tk), "updated_at": _stamp(tk)})
    group = _group(tk, actor, group_id)
    _set_group_channels(tk, actor, group, channels or [], additional_channels or [])
    return {"usergroup": _group_out(tk, group, count=bool(include_count), users=True)}


def _toggle_group(tk, usergroup, include_count, team_id, active: bool):
    actor = _me(tk)
    _no_guest(actor, "enable or disable user groups")
    group = _group(tk, actor, usergroup, team_id)
    if _b(group.get("is_active")) == active:
        raise _state("already_enabled" if active else "already_disabled", f"User group {group['id']} ({group.get('name')}) is {'enabled' if active else 'disabled'} already.", field="usergroup", id=group["id"])
    tk.db.update("slack_user_groups", {"is_active": 1 if active else 0, "date_update": _epoch(tk), "updated_by": actor["id"], "updated_at": _stamp(tk)}, {"id": group["id"]})
    return {"usergroup": _group_out(tk, _group(tk, actor, group["id"]), count=bool(include_count))}


def usergroups_disable(tk, usergroup, include_count=False, team_id=None):
    """usergroups.disable."""
    return _toggle_group(tk, usergroup, include_count, team_id, False)


def usergroups_enable(tk, usergroup, include_count=False, team_id=None):
    """usergroups.enable."""
    return _toggle_group(tk, usergroup, include_count, team_id, True)


def usergroups_update(tk, usergroup, channels=None, additional_channels=None, description=None, handle=None, include_count=False, name=None, team_id=None, enable_section=None):
    """usergroups.update - name, handle, description and the two channel lists (a list given replaces the old one)."""
    actor = _me(tk)
    _no_guest(actor, "change user groups")
    group = _group(tk, actor, usergroup, team_id, enabled=True)
    changes: dict[str, Any] = {}
    if name is not None:
        changes["name"] = _text(name, "name", limit=255)
        _group_word(tk, group["team_id"], "name", changes["name"], "name_already_exists", group["id"])
    if handle is not None:
        changes["handle"] = _text(handle, "handle", limit=21)
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", changes["handle"]):
            raise _bad("invalid_handle", "handle may hold lowercase letters, digits, periods, hyphens and underscores.", field="handle", value=handle)
        _group_word(tk, group["team_id"], "handle", changes["handle"], "handle_already_exists", group["id"])
    if description is not None:
        changes["description"] = _text(description, "description", required=False, limit=1000) or ""
    if enable_section is not None:
        changes["enable_section"] = 1 if enable_section else 0
    if not changes and channels is None and additional_channels is None:
        raise _bad("invalid_arguments", "Name at least one of name, handle, description, channels, additional_channels and enable_section.", field="name")
    _set_group_channels(tk, actor, group, channels, additional_channels)
    if changes.get("enable_section") and not _group_channels(tk, group["id"])[0]:
        raise _bad("invalid_arguments", "enable_section needs at least one default channel.", field="enable_section")
    tk.db.update("slack_user_groups", {**changes, "date_update": _epoch(tk), "updated_by": actor["id"], "updated_at": _stamp(tk)}, {"id": group["id"]})
    return {"usergroup": _group_out(tk, _group(tk, actor, group["id"]), count=bool(include_count), users=True)}


def usergroups_users_list(tk, usergroup, include_disabled=False, team_id=None):
    """usergroups.users.list - the stored member list of a group."""
    actor = _me(tk)
    group = _group(tk, actor, usergroup, team_id, enabled=not include_disabled)
    return {"users": [user for user in (_j(group.get("user_ids"), []) or []) if isinstance(user, str)]}


def usergroups_users_update(tk, usergroup, users, include_count=False, team_id=None, additional_channels=None, is_shared=None):
    """usergroups.users.update - the list given replaces the members; they must be active users of the organization."""
    actor = _me(tk)
    _no_guest(actor, "change user groups")
    group = _group(tk, actor, usergroup, team_id, enabled=True)
    members = [_org_user(tk, actor, user, "users", active=True)["id"] for user in _ids(users, "users")]
    _set_group_channels(tk, actor, group, None, additional_channels)
    tk.db.update("slack_user_groups", {"user_ids": _dump(members), "member_count": len(members), "date_update": _epoch(tk), "updated_by": actor["id"], "updated_at": _stamp(tk)}, {"id": group["id"]})
    return {"usergroup": _group_out(tk, _group(tk, actor, group["id"]), count=bool(include_count), users=True)}


# ======================================================================================================
# Workspace: team, auth, bots, emoji, do not disturb
# ======================================================================================================
def _team_out(row: dict[str, Any], *, icon: bool = True) -> dict[str, Any]:
    result = {"id": row["id"], "name": row.get("name"), "domain": row.get("domain"), "url": WORKSPACE_URL.format(domain=row.get("domain")), "email_domain": str(row.get("email_domain") or "").rsplit("@", 1)[-1] or None,
              "description": row.get("description"), "discoverability": row.get("discoverability"), "enterprise_id": row.get("enterprise_id"), "enterprise_name": row.get("enterprise_name"),
              "is_verified": _b(row.get("is_verified")), "date_created": _to_epoch(row.get("date_created"))}
    if icon:
        result["icon"] = _j(row.get("icon"), {})
    return result


def team_info(tk, team=None, domain=None):
    """team.info - a workspace of the organization, by id or (without an id) by domain."""
    actor = _me(tk)
    if team in (None, "") and domain not in (None, ""):
        found = tk.db.one("SELECT id FROM slack_teams WHERE LOWER(domain) = :d", {"d": str(domain).strip().lower()})
        if found is None or found["id"] not in actor["teams"]:
            raise _missing("team_not_found", f"No workspace with domain {domain!r} in your organization.", field="domain", id=domain)
        team = found["id"]
    return {"team": _team_out(_team_row(tk, _team(tk, actor, team, "team")))}


def team_billing_info(tk):
    """team.billing.info - the plan of the acting user's workspace: ``free`` unless the workspace is marked as paid (``std``)."""
    actor = _me(tk)
    return {"plan": "std" if _b(actor["team_row"].get("is_paid")) else "free", "team_id": actor["team"]}


def team_billable_info(tk, cursor=None, limit=None, user=None, team_id=None):
    """team.billableInfo - for admins. Only users with a stored billing status are listed."""
    actor = _admin(tk, "team.billableInfo")
    team = _team(tk, actor, team_id)
    only = _org_user(tk, actor, user, team=team)["id"] if user not in (None, "") else None
    rows = [row for row in tk.db.query("SELECT * FROM slack_billing_status WHERE team_id = :t ORDER BY user_id", {"t": team}) if only in (None, row["user_id"])]
    chunk, following = _page(rows, cursor, limit, maximum=1000)
    return {"billable_info": {row["user_id"]: {"billing_active": _b(row.get("billing_active"))} for row in chunk}, "response_metadata": {"next_cursor": following}}


def team_preferences_list(tk):
    """Preferences of every workspace of the organization. For admins."""
    actor = _admin(tk, "Listing team preferences")
    rows = [_team_row(tk, team) for team in actor["teams"]]
    return {"preferences": [{"team_id": row["id"], **{key: value for key, value in _team_out(row).items() if key not in ("id", "url", "date_created")}, "is_paid": _b(row.get("is_paid"))} for row in rows]}


def team_profile_get(tk, team_id=None, visibility=None):
    """team.profile.get - for admins. The data holds no custom profile fields or sections, so both lists are empty."""
    actor = _admin(tk, "team.profile.get")
    _team(tk, actor, team_id)
    _one_of(visibility, ("all", "visible", "hidden"), "visibility", "all")
    return {"profile": {"fields": [], "sections": []}}


def team_access_logs(tk, before=None, count=None, page=None, cursor=None, limit=None, team_id=None):
    """team.accessLogs - for admins: one entry per stored session of the workspace, the latest activity first."""
    actor = _admin(tk, "team.accessLogs")
    team = _team(tk, actor, team_id)
    until = _epoch(tk) if before in (None, "", "now") else _when(before, "before")
    logins = []
    for row in tk.db.query("SELECT s.*, u.name AS username FROM slack_user_sessions s LEFT JOIN slack_users u ON u.id = s.user_id WHERE s.team_id = :t ORDER BY s.last_activity DESC, s.id", {"t": team}):
        last = _to_epoch(row.get("last_activity")) or 0
        if last <= until:
            logins.append({"user_id": row["user_id"], "username": row.get("username"), "date_first": _to_epoch(row.get("created_at")), "date_last": last, "count": 1, "ip": row.get("ip_address"), "user_agent": row.get("user_agent")})
    try:
        size = int(count) if count not in (None, "") else None
        number = int(page) if page not in (None, "") else None
    except (TypeError, ValueError):
        raise _bad("invalid_arguments", "count and page must be whole numbers.", field="count") from None
    listed = _dual_page("logins", logins, cursor, limit, number, size, maximum=1000)
    if "paging" in listed and number is not None and number > 100:
        raise _bad("invalid_arguments", "page must be between 1 and 100.", field="page")
    return listed


def team_integration_logs(tk, app_id=None, service_id=None, change_type=None, team_id=None, user=None, count=None, page=None):
    """team.integrationLogs - for admins: the stored app activity of the workspace, newest first."""
    actor = _admin(tk, "team.integrationLogs")
    team = _team(tk, actor, team_id)
    if change_type not in (None, ""):
        _one_of(change_type, ("added", "removed", "enabled", "disabled", "updated", "expanded"), "change_type")
    wanted = str(user).strip().lower() if user not in (None, "") else None
    logs = []
    for row in tk.db.query("SELECT a.*, u.name AS user_name, u.real_name AS real_name FROM slack_app_activities a LEFT JOIN slack_users u ON u.id = a.user_id WHERE a.team_id = :t ORDER BY a.created DESC, a.id", {"t": team}):
        if app_id not in (None, "") and row.get("app_id") != app_id:
            continue
        if service_id not in (None, "") and row.get("component_id") != service_id:
            continue
        if wanted and wanted not in (str(row.get("user_id") or "").lower(), str(row.get("user_name") or "").lower(), str(row.get("real_name") or "").lower()):
            continue
        if change_type not in (None, "") and change_type not in str(row.get("event_type") or ""):
            continue
        logs.append({"app_id": row.get("app_id"), "service_id": row.get("component_id"), "service_type": row.get("component_type"), "user_id": row.get("user_id"), "user_name": row.get("user_name"),
                     "channel": row.get("channel_id"), "date": str(int(row["created"]) // 1_000_000) if row.get("created") else None, "change_type": row.get("event_type"), "reason": row.get("source")})
    chunk, paging = _numbered(logs, page, count, default=100)
    return {"logs": chunk, "paging": paging}


def _connections(tk, actor: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Organizations connected through Slack Connect: every outside workspace that shares a channel with the organization."""
    ours, found = set(actor["teams"]), {}
    for row in tk.db.query("SELECT * FROM slack_channels WHERE deleted_at IS NULL ORDER BY id"):
        shared = [team for team in (_j(row.get("shared_team_ids"), []) or []) if isinstance(team, str)]
        if row.get("team_id") in ours:
            pairs = [(team, row["team_id"]) for team in shared if team not in ours]
        else:
            pairs = [(row["team_id"], team) for team in shared if team in ours]
        for outside, workspace in pairs:
            entry = found.setdefault(outside, {"channels": [], "workspaces": []})
            entry["channels"].append(row) if row["id"] not in [item["id"] for item in entry["channels"]] else None
            entry["workspaces"].append(workspace) if workspace not in entry["workspaces"] else None
    return found


def team_external_teams_list(tk, limit=None, cursor=None, sort_field=None, sort_direction=None, slack_connect_pref_filter=None, workspace_filter=None, connection_status_filter=None):
    """team.externalTeams.list - for admins: the outside workspaces that share a channel with the organization."""
    actor = _admin(tk, "team.externalTeams.list")
    field = _one_of(sort_field, ("team_name", "team_id", "team_domain", "last_active_timestamp"), "sort_field", "team_name")
    down = _one_of(sort_direction, ("asc", "desc"), "sort_direction", "asc") == "desc"
    workspaces = [_team(tk, actor, team, "workspace_filter") for team in _ids(workspace_filter, "workspace_filter", required=False)]
    status = str(connection_status_filter or "CONNECTED").strip().upper()
    items = []
    for team_id, entry in _connections(tk, actor).items():
        if workspaces and not set(workspaces) & set(entry["workspaces"]):
            continue
        team = _team_row(tk, team_id)
        last = max([float(tk.db.scalar("SELECT MAX(ts) FROM slack_messages WHERE channel = :c", {"c": row["id"]}) or 0) for row in entry["channels"]] or [0])
        items.append({"team_id": team_id, "team_name": team.get("name"), "team_domain": team.get("domain"), "public_channel_count": sum(1 for row in entry["channels"] if not _b(row.get("is_private"))),
                      "private_channel_count": sum(1 for row in entry["channels"] if _b(row.get("is_private"))), "im_channel_count": 0, "mpim_channel_count": 0,
                      "connected_workspaces": [{"workspace_id": workspace, "workspace_name": _team_row(tk, workspace).get("name")} for workspace in sorted(entry["workspaces"])],
                      "last_active_timestamp": int(last), "connection_status": "CONNECTED"})
    if status != "CONNECTED" or _ids(slack_connect_pref_filter, "slack_connect_pref_filter", required=False):
        items = []  # only live connections are known, and no Slack Connect preference overrides are stored
    items.sort(key=lambda item: (str(item[field] or "") if field != "last_active_timestamp" else item[field], item["team_id"]), reverse=down)
    return _listed("organizations", items, cursor, limit, default=20, total_count=len(items))


def team_external_teams_disconnect(tk, target_team):
    """team.externalTeams.disconnect - for admins: ends the sharing of every channel with that outside workspace."""
    actor = _admin(tk, "team.externalTeams.disconnect")
    entry = _connections(tk, actor).get(target_team) if isinstance(target_team, str) else None
    if entry is None:
        raise _missing("team_not_connected", f"No outside workspace {target_team!r} is connected to your organization.", field="target_team", id=target_team)
    ours, left = set(actor["teams"]), 0
    for row in entry["channels"]:
        gone = {target_team} if row.get("team_id") in ours else ours
        shared = [team for team in (_j(row.get("shared_team_ids"), []) or []) if team not in gone]
        outside = [team for team in shared if (team in ours) != (row.get("team_id") in ours)]
        tk.db.update("slack_channels", {"shared_team_ids": _dump(shared), "is_ext_shared": 1 if outside else 0, "is_shared": 1 if shared or _b(row.get("is_org_shared")) else 0, "updated": str(_epoch(tk)), "updated_at": _stamp(tk)}, {"id": row["id"]})
        for user_id in _members(tk, row["id"]):
            home = (tk.db.one("SELECT team_id FROM slack_users WHERE id = :id", {"id": user_id}) or {}).get("team_id")
            if (home in gone) or (row.get("team_id") in ours and home == target_team):
                _set_member(tk, row["id"], user_id, False, by=actor["id"])
                left += 1
    return _done(f"Workspace {target_team} is disconnected: {len(entry['channels'])} shared channel(s) are no longer shared with it.", target_team=target_team, channels=[row["id"] for row in entry["channels"]], members_removed=left)


def auth_test(tk):
    """auth.test - who the tools act as."""
    actor = _me(tk)
    team = actor["team_row"]
    return {"url": WORKSPACE_URL.format(domain=team.get("domain")), "team": team.get("name"), "user": actor["row"].get("name"), "team_id": actor["team"], "user_id": actor["id"],
            "enterprise_id": actor["ent"], "is_enterprise_install": False, "is_admin": actor["admin"]}


def auth_teams_list(tk, limit=None, cursor=None, include_icon=False):
    """auth.teams.list - the workspaces of the organization."""
    actor = _me(tk)
    teams = []
    for team in actor["teams"]:
        row = _team_row(tk, team)
        teams.append({"id": row["id"], "name": row.get("name"), **({"icon": _j(row.get("icon"), {})} if include_icon else {})})
    return _listed("teams", sorted(teams, key=lambda item: (str(item["name"]), item["id"])), cursor, limit)


def auth_revoke(tk, test=None):
    """auth.revoke - clears the stored token of the signed-in user. The environment's own sign-in does not use it."""
    actor = _me(tk)
    if test:
        return {"revoked": False, "message": "Test mode: nothing was revoked."}
    if actor["row"].get("token") in (None, ""):
        raise _state("token_revoked", "The token of the signed-in user was revoked already.", user=actor["id"])
    tk.db.update("slack_users", {"token": None}, {"id": actor["id"]})
    return {"revoked": True, "message": "The stored token of the signed-in user was cleared. The environment keeps working: its sign-in does not depend on that token."}


def bots_info(tk, bot=None, team_id=None):
    """bots.info - a bot user, named by its user id or by the bot id its messages carry."""
    actor = _me(tk)
    if team_id not in (None, "", actor["ent"]):
        _team(tk, actor, team_id)
    name = _text(bot, "bot", word="bot_not_found")
    row = tk.db.one("SELECT u.* FROM slack_users u WHERE u.is_bot = 1 AND (u.id = :b OR u.id IN (SELECT m.user FROM slack_messages m WHERE m.bot_id = :b)) ORDER BY u.id", {"b": name})
    try:
        row = _user(tk, actor, row["id"]) if row else None
    except ToolError:
        row = None
    if row is None:
        raise _missing("bot_not_found", f"No bot {bot!r} that you can see.", field="bot", id=bot)
    return {"bot": {"id": name, "user_id": row["id"], "name": row.get("name"), "deleted": not _active(row), "app_id": row.get("api_app_id"), "team_id": row.get("team_id"), "updated": _to_epoch(row.get("updated")), "icons": {}}}


def rtm_connect(tk, batch_presence_aware=None, presence_sub=None):
    """rtm.connect - identity only: this environment opens no WebSocket, so the address is a placeholder made from the workspace domain."""
    actor = _me(tk)
    team = actor["team_row"]
    return {"url": f"wss://{team.get('domain')}.slack.com/rtm", "self": {"id": actor["id"], "name": actor["row"].get("name")}, "team": {"id": actor["team"], "name": team.get("name"), "domain": team.get("domain")},
            "note": "No real-time session exists in this environment; nothing can connect to this address."}


def emoji_list(tk, include_categories=False):
    """emoji.list - the custom emoji of the organization's workspaces (an alias as ``alias:name``)."""
    actor = _me(tk)
    emoji: dict[str, str] = {}
    for row in _org_rows(tk, actor, "slack_emojis", order="name, id"):
        emoji.setdefault(row["name"], f"alias:{row.get('alias_for')}" if _b(row.get("is_alias")) else row.get("url"))
    for row in _org_rows(tk, actor, "slack_emoji_aliases", order="alias_name, id"):
        emoji.setdefault(row["alias_name"], f"alias:{row.get('original_name')}")
    result: dict[str, Any] = {"emoji": emoji, "cache_ts": str(_epoch(tk))}
    if include_categories:
        result["categories"] = [{"name": row["name"], "emoji_names": _j(row.get("emoji_names"), [])} for row in tk.db.query("SELECT * FROM slack_emoji_categories WHERE is_active = 1 ORDER BY display_order, name")]
    return result


# ------------------------------------------------------------------------------------------ do not disturb
def _dnd(tk, user_id: str) -> dict[str, Any]:
    """Do Not Disturb of a user. Whether a snooze or a session is running is decided against the clock."""
    row = tk.db.one("SELECT * FROM slack_dnd_settings WHERE user_id = :u", {"u": user_id}) or {}
    now = _epoch(tk)
    end = int(row.get("snooze_endtime") or 0)
    snoozing = _b(row.get("snooze_enabled")) and end > now
    start, stop = int(row.get("next_dnd_start_ts") or 0), int(row.get("next_dnd_end_ts") or 0)
    return {"dnd_enabled": _b(row.get("dnd_enabled")), "next_dnd_start_ts": start, "next_dnd_end_ts": stop, "snooze_enabled": snoozing, "snooze_endtime": end if snoozing else 0,
            "snooze_remaining": end - now if snoozing else 0, "snooze_is_indefinite": False, "_in_session": _b(row.get("dnd_enabled")) and start <= now < stop, "_stored": bool(row)}


def _dnd_out(state: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in state.items() if not key.startswith("_")}


def dnd_info(tk, user=None, team_id=None):
    """dnd.info."""
    actor = _me(tk)
    _team(tk, actor, team_id)
    target = actor["row"] if user in (None, "", actor["id"]) else _user(tk, actor, user)
    return _dnd_out(_dnd(tk, target["id"]))


def dnd_team_info(tk, users, team_id=None):
    """dnd.teamInfo - the schedule of each user named."""
    actor = _me(tk)
    _team(tk, actor, team_id)
    found = {}
    for user_id in _ids(users, "users", maximum=50):
        state = _dnd(tk, _user(tk, actor, user_id, "users")["id"])
        found[user_id] = {"dnd_enabled": state["dnd_enabled"], "next_dnd_start_ts": state["next_dnd_start_ts"], "next_dnd_end_ts": state["next_dnd_end_ts"]}
    return {"users": found}


def _save_dnd(tk, actor: dict[str, Any], values: dict[str, Any]) -> None:
    if tk.db.exists("SELECT 1 FROM slack_dnd_settings WHERE user_id = :u", {"u": actor["id"]}):
        tk.db.update("slack_dnd_settings", {**values, "updated_at": _stamp(tk)}, {"user_id": actor["id"]})
    else:
        tk.db.insert("slack_dnd_settings", {"user_id": actor["id"], "team_id": actor["team"], "dnd_enabled": 0, "snooze_enabled": 0, "snooze_endtime": 0, "next_dnd_start_ts": 0, "next_dnd_end_ts": 0, **values, "created_at": _stamp(tk), "updated_at": _stamp(tk)})


def dnd_set_snooze(tk, num_minutes):
    """dnd.setSnooze - snooze notifications for a number of minutes from now (at most one year)."""
    actor = _me(tk)
    try:
        minutes = int(str(num_minutes).strip())
    except (TypeError, ValueError):
        raise _bad("missing_duration", "num_minutes must be a whole number of minutes.", field="num_minutes", value=num_minutes) from None
    if minutes < 1 or minutes > 525600:
        raise _bad("missing_duration", "num_minutes must be between 1 and 525600.", field="num_minutes", value=num_minutes)
    _save_dnd(tk, actor, {"snooze_enabled": 1, "snooze_endtime": _epoch(tk) + minutes * 60})
    state = _dnd(tk, actor["id"])
    return {"snooze_enabled": True, "snooze_endtime": state["snooze_endtime"], "snooze_remaining": state["snooze_remaining"], "snooze_is_indefinite": False}


def dnd_end_snooze(tk):
    """dnd.endSnooze."""
    actor = _me(tk)
    if not _dnd(tk, actor["id"])["snooze_enabled"]:
        raise _state("snooze_not_active", "You are not snoozing notifications.", user=actor["id"])
    _save_dnd(tk, actor, {"snooze_enabled": 0, "snooze_endtime": 0})
    return _dnd_out(_dnd(tk, actor["id"]))


def dnd_end_dnd(tk):
    """dnd.endDnd - ends the running Do Not Disturb session: a snooze and / or the scheduled window that is open now."""
    actor = _me(tk)
    state = _dnd(tk, actor["id"])
    if not state["snooze_enabled"] and not state["_in_session"]:
        raise _state("not_in_dnd", "No Do Not Disturb session is running for you.", user=actor["id"])
    changes: dict[str, Any] = {"snooze_enabled": 0, "snooze_endtime": 0} if state["snooze_enabled"] else {}
    if state["_in_session"]:
        changes["next_dnd_end_ts"] = _epoch(tk)
    _save_dnd(tk, actor, changes)
    return _done("Your Do Not Disturb session has ended.", **_dnd_out(_dnd(tk, actor["id"])))


# ======================================================================================================
# Canvases
# ======================================================================================================
LEVELS = ("read", "write", "owner")
_HEADER = re.compile(r"^(#{1,3})\s+\S")


def _best(levels: list[str]) -> str | None:
    known = [level for level in levels if level in LEVELS]
    return max(known, key=LEVELS.index) if known else None


def _canvas(tk, actor: dict[str, Any], canvas_id: Any, need: str = "read") -> dict[str, Any]:
    """A canvas the acting user has access to: as its owner, by a grant to the user, or by a grant to a
    conversation the user is a member of. Without any access the canvas does not exist for the user."""
    row = tk.db.one("SELECT * FROM slack_canvases WHERE id = :id", {"id": canvas_id}) if isinstance(canvas_id, str) and canvas_id.strip() else None
    level = None
    if row is not None:
        reach, grants = _reach(tk, actor), _j(row.get("access_levels"), {}) or {}
        level = _best([("owner" if row.get("user_id") == actor["id"] else ""), *[str(value) for key, value in grants.items() if key == actor["id"] or (key in reach and reach[key]["_member"])]])
    if row is None or level is None:
        raise _missing("canvas_not_found", f"No canvas {canvas_id!r} that you have access to.", field="canvas_id", id=canvas_id)
    if LEVELS.index(level) < LEVELS.index(need):
        raise _denied("restricted_action", f"You have {level} access to canvas {row['id']}; this needs {need} access.", field="canvas_id", id=row["id"], access_level=level, needed=need)
    row["_level"] = level
    return row


def _sections_of(tk, content: Any, taken: set[str], field: str = "document_content") -> list[dict[str, Any]]:
    """Markdown turned into canvas sections: one per block of text (blocks are separated by empty lines)."""
    if not isinstance(content, dict) or content.get("type") != "markdown" or not isinstance(content.get("markdown"), str):
        raise _bad("invalid_document_content", f'{field} must look like {{"type": "markdown", "markdown": "..."}}.', field=field)
    if len(content["markdown"]) > 100000:
        raise _bad("too_long", f"{field}.markdown must be at most 100000 characters long.", field=field, limit=100000)
    sections = []
    for block in re.split(r"\n\s*\n", content["markdown"].strip()):
        if not block.strip():
            continue
        for _ in range(200):
            number = tk.ctx.ids.next_int("slack:canvas_sections", table="", start=1)
            section_id = "temp:C:" + hashlib.sha256(f"canvas_section:{number}".encode()).hexdigest()[:4].upper()
            if section_id not in taken:
                break
        taken.add(section_id)
        sections.append({"type": "markdown", "markdown": block.strip(), "id": section_id})
    return sections


def _canvas_sections(row: dict[str, Any]) -> list[dict[str, Any]]:
    return [item for item in (_j(row.get("sections"), []) or []) if isinstance(item, dict)]


def canvases_create(tk, title=None, document_content=None, channel_id=None):
    """canvases.create - a canvas owned by the acting user; with channel_id the members of that conversation may edit it."""
    actor = _me(tk)
    _no_guest(actor, "create canvases")
    grants = {actor["id"]: "owner"}
    channel = None
    if channel_id not in (None, ""):
        channel = _chan(tk, actor, channel_id, "channel_id", member=True, write=True)
        grants[channel["id"]] = "write"
    sections = _sections_of(tk, document_content, set()) if document_content is not None else []
    canvas_id = _new_id(tk, "F", "slack_canvases")
    tk.db.insert("slack_canvases", {"id": canvas_id, "title": _text(title, "title", required=False, limit=255) or "", "sections": _dump(sections), "user_id": actor["id"], "channel_id": channel["id"] if channel else None,
                                    "created_at": _stamp(tk), "updated_at": _stamp(tk), "is_deletable": 1, "access_levels": _dump(grants)})
    return {"canvas_id": canvas_id}


def canvases_edit(tk, canvas_id=None, changes=None):
    """canvases.edit - insert, replace or delete sections. All changes of one call apply, or none."""
    actor = _me(tk)
    canvas = _canvas(tk, actor, canvas_id, "write")
    changes = _json_arg(changes, "changes")
    if not changes:
        raise _bad("invalid_arguments", "changes must hold at least one change.", field="changes")
    sections = _canvas_sections(canvas)
    for number, change in enumerate(changes):
        if not isinstance(change, dict):
            raise _bad("invalid_arguments", "Every change must be an object.", field=f"changes[{number}]")
        operation = _one_of(change.get("operation"), ("insert_after", "insert_before", "insert_at_start", "insert_at_end", "replace", "delete"), f"changes[{number}].operation")
        target = change.get("section_id")
        place = next((index for index, section in enumerate(sections) if section.get("id") == target), None)
        if operation in ("insert_after", "insert_before", "delete") and target in (None, ""):
            raise _bad("invalid_arguments", f"{operation} needs a section_id.", field=f"changes[{number}].section_id")
        if target not in (None, "") and place is None:
            raise _missing("section_not_found", f"Canvas {canvas['id']} has no section {target!r}.", field=f"changes[{number}].section_id", id=target)
        fresh = [] if operation == "delete" else _sections_of(tk, change.get("document_content"), {str(section.get("id")) for section in sections}, f"changes[{number}].document_content")
        if operation == "insert_at_start":
            sections = fresh + sections
        elif operation == "insert_at_end":
            sections = sections + fresh
        elif operation == "insert_before":
            sections = sections[:place] + fresh + sections[place:]
        elif operation == "insert_after":
            sections = sections[:place + 1] + fresh + sections[place + 1:]
        elif operation == "delete":
            sections = sections[:place] + sections[place + 1:]
        elif place is None:
            sections = fresh  # replace without a section: the whole canvas
        else:
            sections = sections[:place] + fresh + sections[place + 1:]
    tk.db.update("slack_canvases", {"sections": _dump(sections), "updated_at": _stamp(tk)}, {"id": canvas["id"]})
    return _done(f"{len(changes)} change(s) applied to canvas {canvas['id']}.", canvas_id=canvas["id"], section_ids=[section.get("id") for section in sections])


def canvases_delete(tk, canvas_id=None):
    """canvases.delete - for an owner of the canvas, unless the canvas is marked as not deletable."""
    actor = _me(tk)
    canvas = _canvas(tk, actor, canvas_id, "owner")
    if not _b(canvas.get("is_deletable")):
        raise _denied("canvas_deleting_disabled", f"Canvas {canvas['id']} is protected from deletion.", field="canvas_id", id=canvas["id"])
    tk.db.delete("slack_canvases", {"id": canvas["id"]})
    return _done(f"Canvas {canvas['id']} was deleted.", canvas_id=canvas["id"])


def canvases_sections_lookup(tk, canvas_id=None, criteria=None):
    """canvases.sections.lookup - ids of the sections that are headers of the given levels and / or contain a text."""
    actor = _me(tk)
    canvas = _canvas(tk, actor, canvas_id)
    criteria = _json_arg(criteria, "criteria", dict)
    kinds = _ids(criteria.get("section_types"), "criteria.section_types", required=False)
    for kind in kinds:
        _one_of(kind, ("h1", "h2", "h3", "any_header"), "criteria.section_types")
    needle = criteria.get("contains_text")
    if not kinds and needle in (None, ""):
        raise _bad("invalid_arguments", "criteria needs section_types and / or contains_text.", field="criteria")
    if needle not in (None, "") and not isinstance(needle, str):
        raise _bad("invalid_arguments", "criteria.contains_text must be text.", field="criteria.contains_text")
    found = []
    for section in _canvas_sections(canvas):
        text = str(section.get("markdown") or "")
        header = _HEADER.match(text)
        level = f"h{len(header.group(1))}" if header else None
        if kinds and not (level and ("any_header" in kinds or level in kinds)):
            continue
        if needle and needle.lower() not in text.lower():
            continue
        found.append({"id": section.get("id")})
    return {"sections": found}


def _grantees(tk, actor: dict[str, Any], channel_ids: Any, user_ids: Any, *, owner: bool = False) -> tuple[str, list[str]]:
    """The users or the conversations (never both) named for an access change."""
    channels, users = _ids(channel_ids, "channel_ids", required=False), _ids(user_ids, "user_ids", required=False)
    if bool(channels) == bool(users):
        raise _bad("invalid_arguments", "Name either channel_ids or user_ids (one of them, not both).", field="user_ids" if channels else "channel_ids")
    if channels:
        if owner:
            raise _bad("invalid_arguments", "Only users can be owners; a conversation gets read or write access.", field="access_level")
        return "channel", [_chan(tk, actor, channel, "channel_ids")["id"] for channel in channels]
    return "user", [_user(tk, actor, user, "user_ids")["id"] for user in users]


def canvases_access_set(tk, canvas_id, access_level, channel_ids=None, user_ids=None):
    """canvases.access.set - for an owner of the canvas."""
    actor = _me(tk)
    canvas = _canvas(tk, actor, canvas_id, "owner")
    level = _one_of(access_level, LEVELS, "access_level")
    kind, entities = _grantees(tk, actor, channel_ids, user_ids, owner=level == "owner")
    grants = _j(canvas.get("access_levels"), {}) or {}
    if level != "owner" and canvas.get("user_id") in entities:
        raise _denied("restricted_action", "The access of the user the canvas belongs to cannot be lowered.", field="user_ids", id=canvas.get("user_id"))
    grants.update({entity: level for entity in entities})
    tk.db.update("slack_canvases", {"access_levels": _dump(grants), "updated_at": _stamp(tk)}, {"id": canvas["id"]})
    return _done(f"{len(entities)} {kind}(s) now have {level} access to canvas {canvas['id']}.", canvas_id=canvas["id"], access_level=level, **{f"{kind}_ids": entities})


def canvases_access_delete(tk, canvas_id, channel_ids=None, user_ids=None):
    """canvases.access.delete - for an owner of the canvas. Every entity named must have access."""
    actor = _me(tk)
    canvas = _canvas(tk, actor, canvas_id, "owner")
    channels, users = _ids(channel_ids, "channel_ids", required=False), _ids(user_ids, "user_ids", required=False)
    if not channels and not users:
        raise _bad("invalid_arguments", "Name channel_ids and / or user_ids.", field="user_ids")
    grants = _j(canvas.get("access_levels"), {}) or {}
    for entity in [*channels, *users]:
        if entity == canvas.get("user_id"):
            raise _denied("restricted_action", "The user the canvas belongs to keeps access.", field="user_ids", id=entity)
        if entity not in grants:
            raise _state("no_access_to_remove", f"{entity} has no access to canvas {canvas['id']}.", field="user_ids" if entity in users else "channel_ids", id=entity)
        del grants[entity]
    tk.db.update("slack_canvases", {"access_levels": _dump(grants), "updated_at": _stamp(tk)}, {"id": canvas["id"]})
    return _done(f"Access to canvas {canvas['id']} was removed for {len(channels) + len(users)} entity(ies).", canvas_id=canvas["id"], channel_ids=channels, user_ids=users)


# ======================================================================================================
# Lists
# ======================================================================================================
COLUMN_TYPES = ("text", "rich_text", "message", "number", "select", "multi_select", "date", "user", "channel", "checkbox", "email", "phone", "attachment", "rating", "vote", "link", "canvas", "reference",
                "todo_completed", "todo_assignee", "todo_due_date", "created_by", "created_time", "last_edited_by", "last_edited_time")
TODO_COLUMNS = (("todo_completed", "Completed", "todo_completed"), ("todo_assignee", "Assignee", "todo_assignee"), ("todo_due_date", "Due date", "todo_due_date"))
EXPORT_NOTE = "The job is recorded; no file is produced in this environment, so the address leads nowhere."


def _list_level(tk, actor: dict[str, Any], row: dict[str, Any]) -> str | None:
    reach = _reach(tk, actor)
    levels = ["owner"] if row.get("created_by") == actor["id"] else []
    for grant in tk.db.query("SELECT * FROM slack_list_access WHERE list_id = :l AND COALESCE(revoked, 0) = 0", {"l": row["id"]}):
        if grant["entity_id"] == actor["id"] or (grant["entity_id"] in reach and reach[grant["entity_id"]]["_member"]):
            levels.append(str(grant.get("access_level")))
    return _best(levels)


def _list(tk, actor: dict[str, Any], list_id: Any, need: str = "read", field: str = "list_id") -> dict[str, Any]:
    """A list the acting user has access to: as its creator, by a grant to the user, or by a grant to a
    conversation the user is a member of."""
    row = tk.db.one("SELECT * FROM slack_lists WHERE id = :id", {"id": list_id}) if isinstance(list_id, str) and list_id.strip() else None
    level = _list_level(tk, actor, row) if row else None
    if row is None or level is None:
        raise _missing("list_not_found", f"No list {list_id!r} that you have access to.", field=field, id=list_id)
    if LEVELS.index(level) < LEVELS.index(need):
        raise _denied("restricted_action", f"You have {level} access to list {row['id']}; this needs {need} access.", field=field, id=row["id"], access_level=level, needed=need)
    row["_level"] = level
    return row


def _columns(row: dict[str, Any]) -> list[dict[str, Any]]:
    return [item for item in (_j(row.get("schema"), []) or []) if isinstance(item, dict)]


def _list_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    return {"id": row["id"], "name": row.get("name"), "list_metadata": {"schema": _columns(row), "description_blocks": _j(row.get("description_blocks"), []) or [], "todo_mode": _b(row.get("todo_mode"))},
            "created_by": row.get("created_by"), "updated_by": row.get("updated_by"), "date_created": _to_epoch(row.get("created_at")), "date_updated": _to_epoch(row.get("updated_at")),
            "item_count": tk.db.scalar("SELECT COUNT(*) FROM slack_list_items WHERE list_id = :l AND COALESCE(archived, 0) = 0", {"l": row["id"]})}


def _item_out(row: dict[str, Any], columns: list[dict[str, Any]]) -> dict[str, Any]:
    keys = {column.get("id"): column.get("key") for column in columns}
    values = _j(row.get("item_values"), {}) or {}
    return {"id": row["id"], "list_id": row["list_id"], "parent_item_id": row.get("parent_item_id"), "archived": _b(row.get("archived")), "date_created": row.get("created"), "updated_timestamp": row.get("updated"),
            "created_by": row.get("created_by"), "updated_by": row.get("updated_by"),
            "fields": [{"column_id": column_id, "key": keys.get(column_id), **(value if isinstance(value, dict) else {"value": value})} for column_id, value in values.items()]}


def _item(tk, lst: dict[str, Any], item_id: Any, field: str = "id") -> dict[str, Any]:
    row = tk.db.one("SELECT * FROM slack_list_items WHERE id = :id AND list_id = :l", {"id": item_id, "l": lst["id"]}) if isinstance(item_id, str) else None
    if row is None:
        raise _missing("item_not_found", f"List {lst['id']} has no item {item_id!r}.", field=field, id=item_id)
    return row


def _schema_arg(tk, schema: Any, todo: bool) -> list[dict[str, Any]]:
    """Column definitions: each needs a name or a key; ids are given here. Todo mode adds its three columns."""
    columns: list[dict[str, Any]] = []
    for number, column in enumerate(_json_arg(schema, "schema") if schema is not None else []):
        if not isinstance(column, dict) or not (isinstance(column.get("name"), str) and column["name"].strip() or isinstance(column.get("key"), str) and column["key"].strip()):
            raise _bad("invalid_schema", "Every column needs a name or a key.", field=f"schema[{number}]")
        name = str(column.get("name") or column.get("key")).strip()
        key = str(column.get("key") or re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or f"column_{number + 1}").strip()
        kind = _one_of(column.get("type", "text"), COLUMN_TYPES, f"schema[{number}].type")
        if any(key == other["key"] for other in columns):
            raise _bad("invalid_schema", f"Two columns have the key {key!r}.", field=f"schema[{number}].key", value=key)
        columns.append({**{k: v for k, v in column.items() if k not in ("id", "key", "name", "type")}, "id": None, "key": key, "name": name, "type": kind, "is_primary_column": bool(column.get("is_primary_column")) if "is_primary_column" in column else not columns})
    if todo:
        for key, name, kind in TODO_COLUMNS:
            if not any(column["type"] == kind for column in columns):
                columns.append({"id": None, "key": key, "name": name, "type": kind, "is_primary_column": False})
    for column in columns:
        number = tk.ctx.ids.next_int("slack:list_columns", table="", start=1)
        column["id"] = "Col" + hashlib.sha256(f"list_column:{number}".encode()).hexdigest()[:8].upper()
    return columns


def _grant(tk, actor: dict[str, Any], list_id: str, entity: str, kind: str, level: str) -> None:
    now = _stamp(tk)
    old = tk.db.one("SELECT id FROM slack_list_access WHERE list_id = :l AND entity_id = :e", {"l": list_id, "e": entity})
    if old:
        tk.db.update("slack_list_access", {"access_level": level, "granted_by": actor["id"], "revoked": 0, "revoked_at": None, "updated_at": now}, {"id": old["id"]})
    else:
        tk.db.insert("slack_list_access", {"id": tk.ctx.ids.next("slack_list_access", prefix="AC", width=10, table="slack_list_access"), "list_id": list_id, "entity_id": entity, "entity_type": kind, "access_level": level,
                                           "granted_by": actor["id"], "revoked": 0, "created_at": now, "updated_at": now})


def _new_item(tk, actor: dict[str, Any], lst: dict[str, Any], values: dict[str, Any], parent: str | None = None, archived: Any = 0) -> str:
    item_id = tk.ctx.ids.next("slack_list_items", prefix="LI", width=10, table="slack_list_items")
    now = _epoch(tk)
    tk.db.insert("slack_list_items", {"id": item_id, "list_id": lst["id"], "item_values": _dump(values), "archived": 1 if _b(archived) else 0, "created": now, "updated": now, "last_synced": _stamp(tk),
                                      "parent_item_id": parent, "created_by": actor["id"], "updated_by": actor["id"]})
    return item_id


def _cells(lst: dict[str, Any], cells: Any, field: str, *, rows: bool = False) -> list[tuple[str | None, str, dict[str, Any]]]:
    """Cell values for a list: (row id, column id, value). A column is named by its id or its key."""
    columns = _columns(lst)
    found = []
    for number, cell in enumerate(_json_arg(cells, field)):
        where = f"{field}[{number}]"
        if not isinstance(cell, dict):
            raise _bad("invalid_arguments", "Every cell must be an object.", field=where)
        column = next((item for item in columns if cell.get("column_id") in (item.get("id"), item.get("key"))), None) if isinstance(cell.get("column_id"), str) else None
        if column is None:
            raise _missing("column_not_found", f"List {lst['id']} has no column {cell.get('column_id')!r}. Its columns: {', '.join(str(item.get('id')) + ' (' + str(item.get('key')) + ')' for item in columns) or 'none'}.", field=f"{where}.column_id", id=cell.get("column_id"))
        if rows and not isinstance(cell.get("row_id"), str):
            raise _bad("invalid_arguments", "Every cell needs a row_id.", field=f"{where}.row_id")
        value = {key: item for key, item in cell.items() if key not in ("column_id", "row_id")}
        if not value:
            raise _bad("invalid_arguments", "Every cell needs a value, for example {\"text\": \"...\"} or {\"number\": [3]}.", field=where)
        found.append((cell.get("row_id"), column["id"], value))
    return found


def slack_lists_create(tk, name, description_blocks=None, schema=None, copy_from_list_id=None, include_copied_list_records=None, todo_mode=None):
    """Create a list owned by the acting user, empty or as a copy of a list the user can read."""
    actor = _me(tk)
    _no_guest(actor, "create lists")
    name = _text(name, "name", limit=255)
    source = _list(tk, actor, copy_from_list_id, field="copy_from_list_id") if copy_from_list_id not in (None, "") else None
    if include_copied_list_records and source is None:
        raise _bad("invalid_arguments", "include_copied_list_records needs copy_from_list_id.", field="include_copied_list_records")
    todo = bool(todo_mode) if todo_mode is not None else bool(source and _b(source.get("todo_mode")))
    if source is not None and schema is None:
        columns = _columns(source)
        if todo:
            columns += [column for column in _schema_arg(tk, None, True) if not any(column["type"] == other.get("type") for other in columns)]
    else:
        columns = _schema_arg(tk, schema, todo)
    blocks = _json_arg(description_blocks, "description_blocks") if description_blocks is not None else (_j(source.get("description_blocks"), []) if source else [])
    list_id, now = _new_id(tk, "L", "slack_lists"), _stamp(tk)
    tk.db.insert("slack_lists", {"id": list_id, "name": name, "description_blocks": _dump(blocks or []), "schema": _dump(columns), "todo_mode": 1 if todo else 0, "created_at": now, "updated_at": now,
                                 "created_by": actor["id"], "updated_by": actor["id"]})
    _grant(tk, actor, list_id, actor["id"], "user", "owner")
    created = tk.db.one("SELECT * FROM slack_lists WHERE id = :id", {"id": list_id})
    copied = 0
    if source is not None and include_copied_list_records:
        kept, fresh = {column.get("id") for column in columns}, {}
        for item in tk.db.query("SELECT * FROM slack_list_items WHERE list_id = :l ORDER BY created, id", {"l": source["id"]}):
            values = {key: value for key, value in (_j(item.get("item_values"), {}) or {}).items() if key in kept}
            fresh[item["id"]] = _new_item(tk, actor, created, values, fresh.get(item.get("parent_item_id")), item.get("archived"))
            copied += 1
    result = {"list_id": list_id, "list_metadata": _list_out(tk, created)["list_metadata"], "name": name}
    if source is not None:
        result.update(copied_from=source["id"], copied_records=copied)
    return result


def slack_lists_update(tk, id, name=None, description_blocks=None, todo_mode=None):
    """Change name, description and todo mode of a list (write access)."""
    actor = _me(tk)
    lst = _list(tk, actor, id, "write", "id")
    changes: dict[str, Any] = {}
    if name is not None:
        changes["name"] = _text(name, "name", limit=255)
    if description_blocks is not None:
        changes["description_blocks"] = _dump(_json_arg(description_blocks, "description_blocks"))
    if todo_mode is not None:
        changes["todo_mode"] = 1 if todo_mode else 0
        if todo_mode:
            columns = _columns(lst)
            changes["schema"] = _dump(columns + [column for column in _schema_arg(tk, None, True) if not any(column["type"] == other.get("type") for other in columns)])
    if not changes:
        raise _bad("invalid_arguments", "Name at least one of name, description_blocks and todo_mode.", field="name")
    tk.db.update("slack_lists", {**changes, "updated_by": actor["id"], "updated_at": _stamp(tk)}, {"id": lst["id"]})
    return {"list": _list_out(tk, tk.db.one("SELECT * FROM slack_lists WHERE id = :id", {"id": lst["id"]}))}


def slack_lists_items_list(tk, list_id, cursor=None, limit=None, include_archived=None):
    """Items of a list, oldest first."""
    actor = _me(tk)
    lst = _list(tk, actor, list_id)
    columns = _columns(lst)
    rows = [row for row in tk.db.query("SELECT * FROM slack_list_items WHERE list_id = :l ORDER BY created, id", {"l": lst["id"]}) if include_archived or not _b(row.get("archived"))]
    return _listed("items", [_item_out(row, columns) for row in rows], cursor, limit)


def slack_lists_items_info(tk, list_id, id, include_is_subscribed=None):
    """One item of a list with the list it belongs to and its subtasks."""
    actor = _me(tk)
    lst = _list(tk, actor, list_id)
    columns = _columns(lst)
    row = _item(tk, lst, id)
    record = _item_out(row, columns)
    if include_is_subscribed:
        record["is_subscribed"] = False  # no subscriptions are kept in this data
    return {"list": _list_out(tk, lst), "record": record,
            "subtasks": [_item_out(child, columns) for child in tk.db.query("SELECT * FROM slack_list_items WHERE list_id = :l AND parent_item_id = :p ORDER BY created, id", {"l": lst["id"], "p": row["id"]})]}


def slack_lists_items_create(tk, list_id, duplicated_item_id=None, parent_item_id=None, initial_fields=None):
    """Add an item to a list (write access), empty, with values, or as a copy of another item of the list."""
    actor = _me(tk)
    lst = _list(tk, actor, list_id, "write")
    values: dict[str, Any] = {}
    if duplicated_item_id not in (None, ""):
        values = dict(_j(_item(tk, lst, duplicated_item_id, "duplicated_item_id").get("item_values"), {}) or {})
    parent = _item(tk, lst, parent_item_id, "parent_item_id")["id"] if parent_item_id not in (None, "") else None
    for _, column, value in (_cells(lst, initial_fields, "initial_fields") if initial_fields is not None else []):
        values[column] = value
    item_id = _new_item(tk, actor, lst, values, parent)
    return {"item": _item_out(_item(tk, lst, item_id), _columns(lst))}


def slack_lists_items_update(tk, list_id, cells):
    """Set cells of items of a list (write access). All cells of one call are set, or none."""
    actor = _me(tk)
    lst = _list(tk, actor, list_id, "write")
    found = _cells(lst, cells, "cells", rows=True)
    if not found:
        raise _bad("invalid_arguments", "cells must hold at least one cell.", field="cells")
    touched: dict[str, dict[str, Any]] = {}
    for row_id, column, value in found:
        if row_id not in touched:
            touched[row_id] = dict(_j(_item(tk, lst, row_id, "cells.row_id").get("item_values"), {}) or {})
        touched[row_id][column] = value
    for row_id, values in touched.items():
        tk.db.update("slack_list_items", {"item_values": _dump(values), "updated": _epoch(tk), "updated_by": actor["id"]}, {"id": row_id})
    columns = _columns(lst)
    return {"items": [_item_out(_item(tk, lst, row_id), columns) for row_id in touched]}


def _delete_items(tk, lst: dict[str, Any], item_ids: list[str]) -> list[str]:
    gone: list[str] = []
    for item_id in item_ids:
        _item(tk, lst, item_id, "id")
    queue = list(item_ids)
    while queue:
        item_id = queue.pop(0)
        if item_id in gone:
            continue
        gone.append(item_id)
        queue += [row["id"] for row in tk.db.query("SELECT id FROM slack_list_items WHERE list_id = :l AND parent_item_id = :p ORDER BY id", {"l": lst["id"], "p": item_id})]
    for item_id in reversed(gone):
        tk.db.delete("slack_list_items", {"id": item_id})
    return gone


def slack_lists_items_delete(tk, list_id, id):
    """Delete an item of a list (write access); its subtasks go with it."""
    actor = _me(tk)
    lst = _list(tk, actor, list_id, "write")
    gone = _delete_items(tk, lst, [_text(id, "id")])
    return _done(f"Item {id} was deleted from list {lst['id']}" + (f" together with {len(gone) - 1} subtask(s)." if len(gone) > 1 else "."), list_id=lst["id"], deleted=gone)


def slack_lists_items_delete_multiple(tk, list_id, ids):
    """Delete several items of a list (write access). Every id must be an item of the list, or nothing is deleted."""
    actor = _me(tk)
    lst = _list(tk, actor, list_id, "write")
    gone = _delete_items(tk, lst, _ids(ids, "ids", maximum=100))
    return _done(f"{len(gone)} item(s) were deleted from list {lst['id']}.", list_id=lst["id"], deleted=gone)


def slack_lists_download_start(tk, list_id, include_archived=False):
    """Record an export job for a list. No file is produced here."""
    actor = _me(tk)
    lst = _list(tk, actor, list_id)
    job_id, now = _new_id(tk, "LE", "slack_list_export_jobs", length=10), _stamp(tk)
    url = f"https://slack-files.com/export/list_{lst['id']}_{now[:10]}.csv"
    tk.db.insert("slack_list_export_jobs", {"id": job_id, "list_id": lst["id"], "status": "COMPLETED", "archived": 1 if include_archived else 0, "download_url": url, "created_by": actor["id"], "created_at": now, "updated_at": now})
    count = tk.db.scalar("SELECT COUNT(*) FROM slack_list_items WHERE list_id = :l AND (:all = 1 OR COALESCE(archived, 0) = 0)", {"l": lst["id"], "all": 1 if include_archived else 0})
    return {"job_id": job_id, "list_id": lst["id"], "status": "COMPLETED", "item_count": count, "include_archived": bool(include_archived), "note": EXPORT_NOTE}


def slack_lists_download_get(tk, list_id, job_id):
    """State and address of an export job of a list."""
    actor = _me(tk)
    lst = _list(tk, actor, list_id)
    job = tk.db.one("SELECT * FROM slack_list_export_jobs WHERE id = :id AND list_id = :l", {"id": job_id, "l": lst["id"]}) if isinstance(job_id, str) else None
    if job is None:
        raise _missing("job_not_found", f"List {lst['id']} has no export job {job_id!r}.", field="job_id", id=job_id)
    result = {"job_id": job["id"], "list_id": lst["id"], "status": job.get("status"), "include_archived": _b(job.get("archived")), "created_by": job.get("created_by"), "date_created": _to_epoch(job.get("created_at"))}
    if job.get("download_url"):
        result.update(download_url=job["download_url"], note=EXPORT_NOTE)
    return result


def slack_lists_access_set(tk, list_id, access_level, channel_ids=None, user_ids=None):
    """Give users or conversations access to a list. For an owner of the list."""
    actor = _me(tk)
    lst = _list(tk, actor, list_id, "owner")
    level = _one_of(access_level, LEVELS, "access_level")
    kind, entities = _grantees(tk, actor, channel_ids, user_ids, owner=level == "owner")
    if level != "owner" and lst.get("created_by") in entities:
        raise _denied("restricted_action", "The access of the user who created the list cannot be lowered.", field="user_ids", id=lst.get("created_by"))
    for entity in entities:
        _grant(tk, actor, lst["id"], entity, kind, level)
    return _done(f"{len(entities)} {kind}(s) now have {level} access to list {lst['id']}.", list_id=lst["id"], access_level=level, **{f"{kind}_ids": entities})


def slack_lists_access_delete(tk, list_id, channel_ids=None, user_ids=None):
    """Take access to a list away from users or conversations. For an owner of the list."""
    actor = _me(tk)
    lst = _list(tk, actor, list_id, "owner")
    channels, users = _ids(channel_ids, "channel_ids", required=False), _ids(user_ids, "user_ids", required=False)
    if bool(channels) == bool(users):
        raise _bad("invalid_arguments", "Name either channel_ids or user_ids (one of them, not both).", field="user_ids" if channels else "channel_ids")
    for entity in channels or users:
        if entity == lst.get("created_by"):
            raise _denied("restricted_action", "The user who created the list keeps access.", field="user_ids", id=entity)
        grant = tk.db.one("SELECT id FROM slack_list_access WHERE list_id = :l AND entity_id = :e AND COALESCE(revoked, 0) = 0", {"l": lst["id"], "e": entity})
        if grant is None:
            raise _state("no_access_to_remove", f"{entity} has no access to list {lst['id']}.", field="user_ids" if users else "channel_ids", id=entity)
        tk.db.update("slack_list_access", {"revoked": 1, "revoked_at": _stamp(tk), "updated_at": _stamp(tk)}, {"id": grant["id"]})
    return _done(f"Access to list {lst['id']} was removed for {len(channels or users)} {'conversation' if channels else 'user'}(s).", list_id=lst["id"], channel_ids=channels, user_ids=users)


# ======================================================================================================
# Calls
# ======================================================================================================
CALL_OVER = ("ended", "inactive", "disabled")


def _call(tk, actor: dict[str, Any], call_id: Any, *, running: bool = False) -> dict[str, Any]:
    """A call started by somebody of the organization, or one the acting user started or takes part in."""
    row = tk.db.one("SELECT c.*, u.team_id AS _team FROM slack_calls c LEFT JOIN slack_users u ON u.id = c.created_by WHERE c.id = :id", {"id": call_id}) if isinstance(call_id, str) else None
    if row is not None and row.get("_team") not in actor["teams"] and row.get("created_by") != actor["id"]:
        if not tk.db.exists("SELECT 1 FROM slack_call_participants WHERE call_id = :c AND slack_id = :u AND COALESCE(status, '') != 'removed'", {"c": row["id"], "u": actor["id"]}):
            row = None
    if row is None:
        raise _missing("call_not_found", f"No call {call_id!r} that you can see.", field="id", id=call_id)
    if running and str(row.get("status") or "").lower() in CALL_OVER:
        raise _state("call_ended", f"Call {row['id']} is over (status {row.get('status')}).", field="id", id=row["id"], status=row.get("status"))
    return row


def _participants(tk, call_id: str) -> list[dict[str, Any]]:
    return tk.db.query("SELECT * FROM slack_call_participants WHERE call_id = :c AND COALESCE(status, '') != 'removed' ORDER BY added_at, id", {"c": call_id})


def _call_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    over = str(row.get("status") or "").lower() in CALL_OVER
    people = [{"slack_id": person["slack_id"]} if person.get("slack_id") else {key: person.get(key) for key in ("external_id", "display_name", "avatar_url")} for person in _participants(tk, row["id"])]
    result = {"id": row["id"], "date_start": _to_epoch(row.get("date_start")), "external_unique_id": row.get("external_unique_id"), "join_url": row.get("join_url"), "desktop_app_join_url": row.get("desktop_app_join_url"),
              "external_display_id": row.get("external_display_id"), "title": row.get("title"), "created_by": row.get("created_by"), "status": row.get("status"), "has_ended": over, "users": people}
    if over:
        result.update(date_end=_to_epoch(row.get("ended_at")), duration=_to_epoch(row.get("duration")))
    return result


def _people(tk, actor: dict[str, Any], users: Any, *, required: bool = True) -> list[dict[str, Any]]:
    people = []
    for number, person in enumerate(_json_arg(users, "users") if users is not None else []):
        if not isinstance(person, dict) or not (person.get("slack_id") or person.get("external_id")):
            raise _bad("invalid_arguments", "Every user needs a slack_id or an external_id.", field=f"users[{number}]")
        if person.get("slack_id"):
            entry = {"slack_id": _user(tk, actor, person["slack_id"], f"users[{number}].slack_id")["id"], "external_id": None, "display_name": None, "avatar_url": None}
        else:
            entry = {"slack_id": None, "external_id": _text(person.get("external_id"), f"users[{number}].external_id", limit=255), "display_name": _text(person.get("display_name"), "display_name", required=False, limit=255),
                     "avatar_url": _url(person["avatar_url"], f"users[{number}].avatar_url") if person.get("avatar_url") else None}
        if any((entry["slack_id"], entry["external_id"]) == (other["slack_id"], other["external_id"]) for other in people):
            raise _bad("invalid_arguments", "users names the same participant twice.", field=f"users[{number}]")
        people.append(entry)
    if required and not people:
        raise _bad("invalid_arguments", "users must name at least one participant.", field="users")
    return people


def _participant(tk, call_id: str, person: dict[str, Any]) -> dict[str, Any] | None:
    if person["slack_id"]:
        return tk.db.one("SELECT * FROM slack_call_participants WHERE call_id = :c AND slack_id = :u", {"c": call_id, "u": person["slack_id"]})
    return tk.db.one("SELECT * FROM slack_call_participants WHERE call_id = :c AND slack_id IS NULL AND external_id = :e", {"c": call_id, "e": person["external_id"]})


def _join_call(tk, call_id: str, people: list[dict[str, Any]]) -> None:
    now = _stamp(tk)
    present = [row["slack_id"] for row in _participants(tk, call_id) if row.get("slack_id")]
    _no_barrier(tk, [*present, *[person["slack_id"] for person in people if person["slack_id"] and person["slack_id"] not in present]], "call")
    for person in people:
        old = _participant(tk, call_id, person)
        if old is not None and old.get("status") != "removed":
            raise _clash("already_participant", f"{person['slack_id'] or person['external_id']} takes part in call {call_id} already.", field="users", id=person["slack_id"] or person["external_id"])
        if old is not None:
            tk.db.update("slack_call_participants", {"status": "joined", "joined_at": now, "left_at": None, "removed_at": None, "display_name": person["display_name"] or old.get("display_name"), "avatar_url": person["avatar_url"] or old.get("avatar_url")}, {"id": old["id"]})
        else:
            tk.db.insert("slack_call_participants", {"id": _new_id(tk, "I", "slack_call_participants", length=12), "call_id": call_id, **person, "status": "joined", "added_at": now, "joined_at": now})


def calls_add(tk, external_unique_id, join_url, created_by=None, date_start=None, desktop_app_join_url=None, external_display_id=None, title=None, users=None):
    """calls.add - register a call that takes place at another provider. Nothing is dialled here."""
    actor = _me(tk)
    unique = _text(external_unique_id, "external_unique_id", limit=255)
    if tk.db.exists("SELECT 1 FROM slack_calls WHERE external_unique_id = :e", {"e": unique}):
        raise _clash("external_unique_id_taken", f"A call with external_unique_id {unique!r} is registered already.", field="external_unique_id", value=unique)
    creator = _user(tk, actor, created_by, "created_by")["id"] if created_by not in (None, "") else actor["id"]
    start = _when(date_start, "date_start") if date_start is not None else _epoch(tk)
    people = _people(tk, actor, users, required=False)
    call_id, now = _new_id(tk, "R", "slack_calls"), _stamp(tk)
    tk.db.insert("slack_calls", {"id": call_id, "external_unique_id": unique, "join_url": _url(join_url, "join_url"), "created_by": creator, "date_start": start,
                                 "desktop_app_join_url": _url(desktop_app_join_url, "desktop_app_join_url") if desktop_app_join_url not in (None, "") else None,
                                 "external_display_id": _text(external_display_id, "external_display_id", required=False, limit=255), "title": _text(title, "title", required=False, limit=255), "status": "active",
                                 "created_at": now, "updated_at": now})
    _join_call(tk, call_id, people)
    return {"call": _call_out(tk, _call(tk, actor, call_id))}


def calls_info(tk, id):
    """calls.info."""
    actor = _me(tk)
    return {"call": _call_out(tk, _call(tk, actor, id))}


def calls_update(tk, id, title=None, join_url=None, desktop_app_join_url=None):
    """calls.update - title and join addresses of a call."""
    actor = _me(tk)
    call = _call(tk, actor, id)
    changes: dict[str, Any] = {}
    if title is not None:
        changes["title"] = _text(title, "title", limit=255)
    if join_url is not None:
        changes["join_url"] = _url(join_url, "join_url")
    if desktop_app_join_url is not None:
        changes["desktop_app_join_url"] = _url(desktop_app_join_url, "desktop_app_join_url")
    if not changes:
        raise _bad("invalid_arguments", "Name at least one of title, join_url and desktop_app_join_url.", field="title")
    tk.db.update("slack_calls", {**changes, "updated_at": _stamp(tk)}, {"id": call["id"]})
    return {"call": _call_out(tk, _call(tk, actor, call["id"]))}


def calls_end(tk, id, duration=None):
    """calls.end - a call that is over cannot be ended again. Without a duration it is the time since the call's start."""
    actor = _me(tk)
    call = _call(tk, actor, id, running=True)
    now = _epoch(tk)
    if duration is not None and (isinstance(duration, bool) or not isinstance(duration, int) or duration < 0):
        raise _bad("invalid_arguments", "duration must be a number of seconds, 0 or more.", field="duration", value=duration)
    length = duration if duration is not None else max(0, now - (_to_epoch(call.get("date_start")) or now))
    tk.db.update("slack_calls", {"status": "ended", "duration": length, "ended_at": _stamp(tk), "updated_at": _stamp(tk)}, {"id": call["id"]})
    return {"call": _call_out(tk, _call(tk, actor, call["id"]))}


def calls_participants_add(tk, id, users):
    """calls.participants.add - register people who joined a running call."""
    actor = _me(tk)
    call = _call(tk, actor, id, running=True)
    _join_call(tk, call["id"], _people(tk, actor, users))
    return {"call": _call_out(tk, _call(tk, actor, call["id"]))}


def calls_participants_remove(tk, id, users):
    """calls.participants.remove - register people who left a running call."""
    actor = _me(tk)
    call = _call(tk, actor, id, running=True)
    for person in _people(tk, actor, users):
        old = _participant(tk, call["id"], person)
        if old is None or old.get("status") == "removed":
            raise _state("not_a_participant", f"{person['slack_id'] or person['external_id']} does not take part in call {call['id']}.", field="users", id=person["slack_id"] or person["external_id"])
        tk.db.update("slack_call_participants", {"status": "removed", "left_at": _stamp(tk), "removed_at": _stamp(tk)}, {"id": old["id"]})
    return {"call": _call_out(tk, _call(tk, actor, call["id"]))}


# ======================================================================================================
# Assistant
# ======================================================================================================
def _assistant_thread(tk, actor: dict[str, Any], channel_id: Any, thread_ts: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    """The assistant thread on a message of a conversation the acting user is a member of; it is created on first use."""
    channel = _chan(tk, actor, channel_id, "channel_id", member=True, write=True)
    message = _msg(tk, channel["id"], thread_ts, "thread_ts", word="thread_not_found")
    stamp = float(message["thread_ts"] if message.get("thread_ts") not in (None, "") else message["ts"])
    row = tk.db.one("SELECT * FROM assistant_threads WHERE channel_id = :c AND ABS(CAST(thread_ts AS REAL) - :ts) < 0.00005", {"c": channel["id"], "ts": stamp})
    if row is None:
        thread_id, now = _new_id(tk, "AT", "assistant_threads", length=23), _stamp(tk)
        tk.db.insert("assistant_threads", {"id": thread_id, "channel_id": channel["id"], "thread_ts": _ts(stamp), "created_at": now, "updated_at": now})
        row = tk.db.one("SELECT * FROM assistant_threads WHERE id = :id", {"id": thread_id})
    return channel, row


def _assistant_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    status = tk.db.one("SELECT status FROM assistant_thread_statuses WHERE thread_id = :t ORDER BY updated_at DESC, id DESC", {"t": row["id"]})
    prompts = tk.db.query("SELECT title, message FROM assistant_thread_prompts WHERE thread_id = :t ORDER BY order_number, id", {"t": row["id"]})
    return {"id": row["id"], "channel_id": row["channel_id"], "thread_ts": _ts(row["thread_ts"]), "title": row.get("title"), "status": status["status"] if status else "", "prompts_title": row.get("prompts_title"), "prompts": prompts}


def assistant_threads_set_status(tk, channel_id, thread_ts, status):
    """assistant.threads.setStatus - the status line of an assistant thread; an empty status clears it."""
    actor = _me(tk)
    _, thread = _assistant_thread(tk, actor, channel_id, thread_ts)
    if not isinstance(status, str):
        raise _bad("invalid_arguments", "status must be text (empty to clear it).", field="status")
    if len(status.strip()) > 300:
        raise _bad("too_long", "status must be at most 300 characters long.", field="status", limit=300)
    now = _stamp(tk)
    tk.db.delete("assistant_thread_statuses", {"thread_id": thread["id"]})
    if status.strip():
        tk.db.insert("assistant_thread_statuses", {"id": "ATS" + thread["id"][2:], "thread_id": thread["id"], "status": status.strip(), "created_at": now, "updated_at": now})
    tk.db.update("assistant_threads", {"updated_at": now}, {"id": thread["id"]})
    return _done("The status of the assistant thread was set." if status.strip() else "The status of the assistant thread was cleared.", thread=_assistant_out(tk, tk.db.one("SELECT * FROM assistant_threads WHERE id = :id", {"id": thread["id"]})))


def assistant_threads_set_suggested_prompts(tk, channel_id, thread_ts, prompts, title=None):
    """assistant.threads.setSuggestedPrompts - the prompts given replace the old ones (at most four)."""
    actor = _me(tk)
    _, thread = _assistant_thread(tk, actor, channel_id, thread_ts)
    prompts = _json_arg(prompts, "prompts")
    if not prompts or len(prompts) > 4:
        raise _bad("invalid_arguments", "prompts must hold one to four prompts.", field="prompts")
    rows = []
    for number, prompt in enumerate(prompts):
        if not isinstance(prompt, dict):
            raise _bad("invalid_arguments", "Every prompt must be an object with title and message.", field=f"prompts[{number}]")
        rows.append({"title": _text(prompt.get("title"), f"prompts[{number}].title", limit=255), "message": _text(prompt.get("message"), f"prompts[{number}].message", limit=4000)})
    now = _stamp(tk)
    tk.db.delete("assistant_thread_prompts", {"thread_id": thread["id"]})
    for number, row in enumerate(rows):
        tk.db.insert("assistant_thread_prompts", {"id": f"ATP{thread['id'][2:]}{number + 1:02d}", "thread_id": thread["id"], **row, "order_number": number, "created_at": now})
    changes = {"updated_at": now, **({"prompts_title": _text(title, "title", limit=255)} if title not in (None, "") else {})}
    tk.db.update("assistant_threads", changes, {"id": thread["id"]})
    return _done(f"{len(rows)} suggested prompt(s) were set for the assistant thread.", thread=_assistant_out(tk, tk.db.one("SELECT * FROM assistant_threads WHERE id = :id", {"id": thread["id"]})))


def assistant_threads_set_title(tk, channel_id, thread_ts, title):
    """assistant.threads.setTitle."""
    actor = _me(tk)
    _, thread = _assistant_thread(tk, actor, channel_id, thread_ts)
    tk.db.update("assistant_threads", {"title": _text(title, "title", limit=255), "updated_at": _stamp(tk)}, {"id": thread["id"]})
    return _done("The title of the assistant thread was set.", thread=_assistant_out(tk, tk.db.one("SELECT * FROM assistant_threads WHERE id = :id", {"id": thread["id"]})))


SEARCH_CONTENT = ("messages", "files", "channels", "users")
SEARCH_CHANNELS = ("public_channel", "private_channel", "mpim", "im")


def assistant_search_info(tk):
    """What the assistant search of this environment can do: it matches words, it does not understand meaning."""
    actor = _me(tk)
    return {"team_id": actor["team"], "is_ai_search_enabled": False, "search_mode": "keyword", "content_types": list(SEARCH_CONTENT), "channel_types": list(SEARCH_CHANNELS), "max_limit": 20,
            "note": "Results are found by the words of the query (all of them must occur); there is no semantic search in this environment."}


def assistant_search_context(tk, query, action_token=None, channel_types=None, content_types=None, include_bots=False, before=None, after=None, include_context_messages=False, context_channel_id=None,
                             cursor=None, limit=20, sort="score", sort_dir="desc", include_message_blocks=False, highlight=False, term_clauses=None):
    """assistant.search.context - a word search over what the acting user can read: messages, files, channels and users."""
    actor = _me(tk)
    parsed = _query(tk, actor, query)
    clauses = [str(clause).lower() for clause in _ids(term_clauses, "term_clauses", required=False)]
    kinds = {_one_of(kind, SEARCH_CHANNELS, "channel_types") for kind in (_ids(channel_types, "channel_types", required=False) or ["public_channel"])}
    content = [_one_of(kind, SEARCH_CONTENT, "content_types") for kind in (_ids(content_types, "content_types", required=False) or ["messages"])]
    low = _when(after, "after") if after is not None else None
    high = _when(before, "before") if before is not None else None
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 20:
        raise _bad("invalid_arguments", "limit must be between 1 and 20.", field="limit", value=limit)
    scope = _chan(tk, actor, context_channel_id, "context_channel_id")["id"] if context_channel_id not in (None, "") else None
    reach = _reach(tk, actor)

    def fits(text: str) -> int:
        return _score(parsed, text) if all(clause in text.lower() for clause in clauses) else 0

    hits: list[tuple[int, float, dict[str, Any]]] = []
    if "messages" in content:
        for score, moment, match in _find_messages(tk, actor, parsed, None, False):
            place = reach[match["channel"]["id"]]
            row = tk.db.one("SELECT m.*, u.is_bot AS _bot FROM slack_messages m LEFT JOIN slack_users u ON u.id = m.user WHERE m.channel = :c AND ABS(m.ts - :ts) < 0.00005", {"c": place["id"], "ts": float(match["ts"])}) or {}
            if _kind(place) not in kinds or (scope and place["id"] != scope) or (_b(row.get("_bot")) and not include_bots):
                continue
            if (low is not None and moment <= low) or (high is not None and moment >= high) or not all(clause in str(row.get("text") or "").lower() for clause in clauses):
                continue
            item = {"type": "message", "author_user_id": match["user"], "team_id": match["team"], "channel_id": place["id"], "channel_name": place.get("name"), "message_ts": match["ts"],
                    "content": _marked(parsed, row.get("text") or "") if highlight else row.get("text") or "", "is_author_bot": _b(row.get("_bot")), "permalink": match["permalink"], "iid": "m-" + match["iid"]}
            if include_message_blocks:
                item["blocks"] = _j(row.get("blocks"), []) or []
            if include_context_messages:
                near = tk.db.query("SELECT * FROM slack_messages WHERE channel = :c AND COALESCE(hidden, 0) = 0 AND COALESCE(subtype, '') != 'tombstone' ORDER BY ts", {"c": place["id"]})
                spot = next((index for index, other in enumerate(near) if abs(float(other["ts"]) - float(match["ts"])) < 0.00005), 0)
                item["context_messages"] = {"before": [{"user_id": other.get("user"), "ts": _ts(other["ts"]), "text": other.get("text") or ""} for other in near[max(0, spot - 2):spot]],
                                            "after": [{"user_id": other.get("user"), "ts": _ts(other["ts"]), "text": other.get("text") or ""} for other in near[spot + 1:spot + 3]]}
            hits.append((score, moment, item))
    if "files" in content:
        for score, moment, match in _find_files(tk, actor, parsed, None, highlight):
            if (low is not None and moment <= low) or (high is not None and moment >= high) or (scope and scope not in (match.get("channels") or [])):
                continue
            if not all(clause in f"{match.get('name')} {match.get('title')}".lower() for clause in clauses):
                continue
            hits.append((score, moment, {"type": "file", "file_id": match["id"], "title": match.get("title"), "name": match.get("name"), "filetype": match.get("filetype"), "author_user_id": match.get("user"),
                                         "date_created": match.get("created"), "permalink": match.get("permalink"), "iid": "f-" + match["id"]}))
    if "channels" in content and not (parsed["from"] or parsed["has"] or parsed["type"]):
        for place in reach.values():
            text = " ".join(str(place.get(column) or "") for column in ("name", "topic", "purpose"))
            score = fits(text) if _can_read(place) and _kind(place) in kinds and (not scope or place["id"] == scope) and (not parsed["in"] or {str(place.get("name") or "").lower(), place["id"].lower()} & set(parsed["in"])) else 0
            moment = float(place.get("created") or 0)
            if score and parsed["groups"] and not ((low is not None and moment <= low) or (high is not None and moment >= high)):
                hits.append((score, moment, {"type": "channel", "channel_id": place["id"], "name": place.get("name"), "team_id": place.get("team_id"), "is_private": _kind(place) != "public_channel",
                                             "topic": place.get("topic") or "", "purpose": place.get("purpose") or "", "date_created": int(moment), "iid": "c-" + place["id"]}))
    if "users" in content and not (parsed["in"] or parsed["from"] or parsed["has"] or parsed["type"]) and not scope:
        for row in _org_rows(tk, actor, "slack_users"):
            profile = _profile(row)
            score = fits(" ".join(str(value or "") for value in (row.get("name"), row.get("real_name"), profile.get("display_name"), profile.get("title"))))
            if score and parsed["groups"] and _active(row) and (include_bots or not _b(row.get("is_bot"))):
                hits.append((score, 0.0, {"type": "user", "user_id": row["id"], "name": row.get("name"), "real_name": row.get("real_name"), "title": profile.get("title"), "team_id": row.get("team_id"), "is_bot": _b(row.get("is_bot")), "iid": "u-" + row["id"]}))
    ordered = _order(hits, sort, sort_dir)
    chunk, following = _page(ordered, cursor, limit, default=20, maximum=20)
    results: dict[str, list[dict[str, Any]]] = {kind: [] for kind in content}
    for item in chunk:
        results[item["type"] + "s"].append({key: value for key, value in item.items() if key not in ("iid", "type")})
    return {"results": results, "total": len(ordered), "response_metadata": {"next_cursor": following}}


# ======================================================================================================
# Admin: conversations
# ======================================================================================================
CHANNELS = ("public_channel", "private_channel")
_SF_ID = re.compile(r"^[A-Za-z0-9]{15}([A-Za-z0-9]{3})?$")
PREF_KEYS = ("who_can_post", "can_thread", "can_huddle")
PREF_TYPES = ("everyone", "regular", "ra", "admin", "org_admin", "owner")


def _admin_chan(tk, actor: dict[str, Any], channel_id: Any, field: str = "channel_id", *, own: bool = True, kinds: tuple[str, ...] = CHANNELS) -> dict[str, Any]:
    """A channel for an ``admin_*`` tool: any channel the organization holds; ``own`` - one of its own workspaces."""
    row = _chan(tk, actor, channel_id, field, admin=True, kinds=kinds)
    if own and row.get("team_id") not in actor["teams"]:
        raise _denied("restricted_action", f"Channel {row.get('name') or row['id']} belongs to another organization; only its own admins can do this.", field=field, id=row["id"])
    return row


def _archive_problem(row: dict[str, Any]) -> tuple[str, str] | None:
    if _b(row.get("is_general")):
        return "cant_archive_general", "The general channel of a workspace cannot be archived."
    if _b(row.get("is_archived")):
        return "already_archived", f"Channel {row['name']} is archived already."
    return None


def admin_conversations_archive(tk, channel_id):
    """admin.conversations.archive."""
    actor = _admin(tk, "admin.conversations.archive")
    row = _admin_chan(tk, actor, channel_id)
    problem = _archive_problem(row)
    if problem:
        raise (_denied if problem[0].startswith("cant") else _state)(problem[0], problem[1], field="channel_id", id=row["id"])
    _touch_channel(tk, actor, row["id"], {"is_archived": 1})
    return _done(f"Channel {row['name']} is archived.", channel_id=row["id"], is_archived=True)


def admin_conversations_unarchive(tk, channel_id):
    """admin.conversations.unarchive."""
    actor = _admin(tk, "admin.conversations.unarchive")
    row = _admin_chan(tk, actor, channel_id)
    if not _b(row.get("is_archived")):
        raise _state("not_archived", f"Channel {row['name']} is not archived.", field="channel_id", id=row["id"])
    _touch_channel(tk, actor, row["id"], {"is_archived": 0})
    return _done(f"Channel {row['name']} is open again.", channel_id=row["id"], is_archived=False)


def _bulk(tk, actor: dict[str, Any], channel_ids: Any, problem, change, done: str) -> dict[str, Any]:
    """A bulk action: every id must name a channel of the organization; channels the action cannot apply to are
    skipped and named with the reason. When it applies to none of them the call is refused."""
    rows = [_admin_chan(tk, actor, channel, "channel_ids") for channel in _ids(channel_ids, "channel_ids", maximum=100)]
    changed, skipped = [], []
    for row in rows:
        reason = problem(row)
        if reason:
            skipped.append({"channel_id": row["id"], "error": reason[0]})
        else:
            change(row)
            changed.append(row["id"])
    if not changed:
        raise _state(skipped[0]["error"], f"None of the {len(rows)} channel(s) could be {done}.", field="channel_ids", not_changed=skipped)
    actor.pop("reach", None)
    return _done(f"{len(changed)} channel(s) were {done}" + (f"; {len(skipped)} were skipped." if skipped else "."), channel_ids=changed, not_changed=skipped)


def admin_conversations_bulk_archive(tk, channel_ids):
    """admin.conversations.bulkArchive."""
    actor = _admin(tk, "admin.conversations.bulkArchive")
    return _bulk(tk, actor, channel_ids, _archive_problem, lambda row: _touch_channel(tk, actor, row["id"], {"is_archived": 1}), "archived")


def _delete_channel(tk, actor: dict[str, Any], row: dict[str, Any]) -> None:
    tk.db.update("slack_channels", {"deleted_at": _stamp(tk), "updated": str(_epoch(tk)), "updated_at": _stamp(tk)}, {"id": row["id"]})
    actor.pop("reach", None)


def admin_conversations_delete(tk, channel_id):
    """admin.conversations.delete - the channel and what it holds are out of everybody's reach afterwards."""
    actor = _admin(tk, "admin.conversations.delete")
    row = _admin_chan(tk, actor, channel_id)
    if _b(row.get("is_general")):
        raise _denied("cant_delete_general", "The general channel of a workspace cannot be deleted.", field="channel_id", id=row["id"])
    _delete_channel(tk, actor, row)
    return _done(f"Channel {row['name']} was deleted.", channel_id=row["id"])


def admin_conversations_bulk_delete(tk, channel_ids):
    """admin.conversations.bulkDelete."""
    actor = _admin(tk, "admin.conversations.bulkDelete")
    return _bulk(tk, actor, channel_ids, lambda row: ("cant_delete_general", "") if _b(row.get("is_general")) else None, lambda row: _delete_channel(tk, actor, row), "deleted")


def admin_conversations_bulk_move(tk, channel_ids, target_team_id):
    """admin.conversations.bulkMove - move channels to another workspace of the organization."""
    actor = _admin(tk, "admin.conversations.bulkMove")
    if target_team_id in (None, ""):
        raise _bad("invalid_arguments", "target_team_id must not be empty.", field="target_team_id")
    team = _team(tk, actor, target_team_id, "target_team_id")

    def problem(row):
        if _b(row.get("is_general")):
            return "cant_move_general", ""
        if row.get("team_id") == team:
            return "already_in_team", ""
        _name_free(tk, row["name"], team, but=row["id"])
        return None

    def move(row):
        inside = [item for item in (_j(row.get("internal_team_ids"), []) or []) if item != row.get("team_id")]
        _touch_channel(tk, actor, row["id"], {"team_id": team, "context_team_id": team, "internal_team_ids": _dump(sorted({*inside, team}))})

    return {**_bulk(tk, actor, channel_ids, problem, move, "moved"), "target_team_id": team}


def admin_conversations_convert_to_private(tk, channel_id, name=None):
    """admin.conversations.convertToPrivate - a public channel, or a group direct message (which then needs a name)."""
    actor = _admin(tk, "admin.conversations.convertToPrivate")
    row = _admin_chan(tk, actor, channel_id, kinds=("public_channel", "private_channel", "mpim"))
    if _kind(row) == "private_channel":
        raise _state("already_private", f"Channel {row['name']} is private already.", field="channel_id", id=row["id"])
    if _b(row.get("is_general")):
        raise _denied("cant_convert_general", "The general channel of a workspace cannot be made private.", field="channel_id", id=row["id"])
    values: dict[str, Any] = {"is_private": 1}
    if _kind(row) == "mpim":
        values.update(name=_channel_name(name), is_mpim=0, is_channel=1)
        values["name_normalized"] = values["name"]
        _name_free(tk, values["name"], row["team_id"], but=row["id"])
    for user_id in _members(tk, row["id"]):
        _keep_member(tk, row["id"], user_id)
    row = _touch_channel(tk, actor, row["id"], values)
    return _done(f"Channel {row.get('name')} is private now; its {len(_members(tk, row['id']))} member(s) keep access.", channel_id=row["id"], is_private=True)


def admin_conversations_convert_to_public(tk, channel_id):
    """admin.conversations.convertToPublic."""
    actor = _admin(tk, "admin.conversations.convertToPublic")
    row = _admin_chan(tk, actor, channel_id)
    if _kind(row) == "public_channel":
        raise _state("already_public", f"Channel {row['name']} is public already.", field="channel_id", id=row["id"])
    _touch_channel(tk, actor, row["id"], {"is_private": 0})
    return _done(f"Channel {row['name']} is public now.", channel_id=row["id"], is_private=False)


def admin_conversations_create(tk, name, is_private, description=None, org_wide=False, team_id=None):
    """admin.conversations.create - in a workspace of the organization, or org-wide (held by the acting user's workspace)."""
    actor = _admin(tk, "admin.conversations.create")
    if not org_wide and team_id in (None, ""):
        raise _bad("team_id_or_org_required", "Name the workspace with team_id, or set org_wide to true.", field="team_id")
    if org_wide and team_id not in (None, ""):
        raise _bad("invalid_arguments", "Give either team_id or org_wide, not both.", field="team_id")
    team = _team(tk, actor, team_id)
    name = _channel_name(name)
    for workspace in (actor["teams"] if org_wide else [team]):
        _name_free(tk, name, workspace)
    row = _create_channel(tk, actor, name, team, private=bool(is_private), description=_text(description, "description", required=False, limit=250))
    if org_wide:
        row = _touch_channel(tk, actor, row["id"], {"is_org_shared": 1, "is_shared": 1, "internal_team_ids": _dump(sorted(actor["teams"]))})
    return {"channel_id": row["id"], "name": name, "is_private": bool(is_private), "team_id": team, "org_wide": bool(org_wide)}


def _sf(value: Any, field: str) -> str:
    text = _text(value, field) or ""
    if not _SF_ID.match(text):
        raise _bad("invalid_arguments", f"{field} must be a Salesforce id of 15 or 18 letters and digits.", field=field, value=value)
    return text


def _sf_free(tk, record: str, org: str) -> None:
    taken = tk.db.one("SELECT id FROM slack_channels WHERE is_salesforce_linked = 1 AND salesforce_object_id = :r AND salesforce_org_id = :o AND deleted_at IS NULL", {"r": record, "o": org})
    if taken:
        raise _clash("record_already_linked", f"Salesforce record {record} is linked to channel {taken['id']} already.", field="record_id", channel=taken["id"])


def admin_conversations_create_for_objects(tk, object_id, salesforce_org_id, invite_object_team=None):
    """A private channel for a Salesforce record, in the acting user's workspace. Salesforce itself is not reached:
    the channel is named after the record id, and the "object team" is the workspace whose own Salesforce id it is."""
    actor = _admin(tk, "Creating a Salesforce channel")
    record, org = _sf(object_id, "object_id"), _sf(salesforce_org_id, "salesforce_org_id")
    _sf_free(tk, record, org)
    name = "sf-" + record.lower()
    _name_free(tk, name, actor["team"])
    row = _create_channel(tk, actor, name, actor["team"], private=True)
    _touch_channel(tk, actor, row["id"], {"salesforce_object_id": record, "salesforce_org_id": org, "is_salesforce_linked": 1})
    invited: list[str] = []
    if invite_object_team:
        for team in actor["teams"]:
            if _team_row(tk, team).get("salesforce_object_id") == record:
                invited += [user["id"] for user in _org_rows(tk, actor, "slack_users", team=team) if _active(user) and user["id"] != actor["id"]]
        for user_id in invited:
            _set_member(tk, row["id"], user_id, True, by=actor["id"])
    return {"channel_id": row["id"], "name": name, "salesforce_object_id": record, "salesforce_org_id": org, "invited": invited,
            "note": "Salesforce is not reached from this environment: the record itself was not read." + ("" if invited or not invite_object_team else " No workspace of the organization carries this record id, so nobody was invited.")}


def admin_conversations_link_objects(tk, channel, record_id, salesforce_org_id):
    """Link a Salesforce record to a channel (the link is stored on the channel)."""
    actor = _admin(tk, "Linking a Salesforce record")
    row = _admin_chan(tk, actor, channel, "channel")
    if _b(row.get("is_archived")):
        raise _state("is_archived", f"Channel {row['name']} is archived.", field="channel", id=row["id"])
    if _b(row.get("is_salesforce_linked")):
        raise _clash("channel_already_linked", f"Channel {row['name']} is linked to Salesforce record {row.get('salesforce_object_id')} already.", field="channel", id=row["id"])
    record, org = _sf(record_id, "record_id"), _sf(salesforce_org_id, "salesforce_org_id")
    _sf_free(tk, record, org)
    _touch_channel(tk, actor, row["id"], {"salesforce_object_id": record, "salesforce_org_id": org, "is_salesforce_linked": 1})
    return _done(f"Channel {row['name']} is linked to Salesforce record {record}.", channel=row["id"], record_id=record, salesforce_org_id=org)


def admin_conversations_unlink_objects(tk, channel, new_name):
    """Unlink the Salesforce record from a channel and give the channel a new name."""
    actor = _admin(tk, "Unlinking a Salesforce record")
    row = _admin_chan(tk, actor, channel, "channel")
    if not _b(row.get("is_salesforce_linked")):
        raise _state("channel_not_linked", f"Channel {row['name']} is not linked to a Salesforce record.", field="channel", id=row["id"])
    name = _channel_name(new_name, "new_name")
    record = row.get("salesforce_object_id")
    if name != row.get("name"):
        row = _rename(tk, actor, row, name)
    _touch_channel(tk, actor, row["id"], {"salesforce_object_id": None, "salesforce_org_id": None, "is_salesforce_linked": 0})
    return _done(f"Channel {row['id']} is no longer linked to Salesforce record {record} and is called {name}.", channel=row["id"], name=name, unlinked_record_id=record)


def _channel_teams(actor: dict[str, Any], row: dict[str, Any]) -> list[str]:
    """The workspaces of the organization a channel is connected to."""
    linked = {row.get("team_id"), *(_j(row.get("internal_team_ids"), []) or []), *(_j(row.get("shared_team_ids"), []) or [])}
    return [team for team in sorted(actor["teams"]) if team in linked]


def _disconnect(tk, actor: dict[str, Any], row: dict[str, Any], leaving: list[str]) -> int:
    """Take workspaces out of a channel's sharing; their users lose membership. Returns how many members left."""
    keep = lambda column: [team for team in (_j(row.get(column), []) or []) if team not in leaving]  # noqa: E731
    shared, inside = keep("shared_team_ids"), keep("internal_team_ids")
    ours = set(actor["teams"])
    home_ours = row.get("team_id") in ours
    outside = [team for team in shared if (team in ours) != home_ours]
    removed = 0
    for user_id in _members(tk, row["id"]):
        home = (tk.db.one("SELECT team_id FROM slack_users WHERE id = :id", {"id": user_id}) or {}).get("team_id")
        if home in leaving:
            _set_member(tk, row["id"], user_id, False, by=actor["id"])
            removed += 1
    _touch_channel(tk, actor, row["id"], {"shared_team_ids": _dump(shared), "internal_team_ids": _dump(inside), "is_ext_shared": 1 if outside else 0, "is_org_shared": 1 if len({row.get("team_id"), *inside, *[t for t in shared if t in ours]} & ours) > 1 else 0,
                                          "is_shared": 1 if shared or len(inside) > 1 else 0, "unlinked": str(_epoch(tk)), "original_connected_host_id": row.get("original_connected_host_id") or row.get("team_id"),
                                          "original_connected_channel_id": row.get("original_connected_channel_id") or row["id"],
                                          "external_limited_team_ids": _dump([team for team in (_j(row.get("external_limited_team_ids"), []) or []) if team not in leaving])})
    return removed


def admin_conversations_disconnect_shared(tk, channel_id, leaving_team_ids=None):
    """admin.conversations.disconnectShared - without leaving_team_ids every workspace but the channel's own leaves."""
    actor = _admin(tk, "admin.conversations.disconnectShared")
    row = _admin_chan(tk, actor, channel_id, own=False)
    connected = [team for team in {*(_j(row.get("shared_team_ids"), []) or []), *(_j(row.get("internal_team_ids"), []) or [])} if team != row.get("team_id")]
    if not connected:
        raise _state("not_shared", f"Channel {row['name']} is not shared with another workspace.", field="channel_id", id=row["id"])
    leaving = _ids(leaving_team_ids, "leaving_team_ids", required=False) or sorted(connected)
    for team in leaving:
        if team not in connected:
            raise _state("team_not_connected", f"Workspace {team} is not connected to channel {row['name']}" + (" (it is the channel's own workspace)." if team == row.get("team_id") else "."), field="leaving_team_ids", id=team)
    if row.get("team_id") not in actor["teams"] and not set(leaving) <= set(actor["teams"]):
        raise _denied("restricted_action", "In a channel of another organization you can only disconnect your own workspaces.", field="leaving_team_ids")
    removed = _disconnect(tk, actor, row, leaving)
    return _done(f"{len(leaving)} workspace(s) were disconnected from channel {row['name']}.", channel_id=row["id"], left_team_ids=leaving, members_removed=removed)


def admin_conversations_ekm_list_original_connected_channel_info(tk, channel_ids=None, cursor=None, limit=None, team_ids=None):
    """Channels of the organization that were disconnected, with the ids they had while connected."""
    actor = _admin(tk, "Listing disconnected channels")
    only = _ids(channel_ids, "channel_ids", required=False)
    teams = [_team(tk, actor, team, "team_ids") for team in _ids(team_ids, "team_ids", required=False)]
    found = []
    for row in _reach(tk, actor).values():
        if not row["_org"] or str(row.get("unlinked") or "0") == "0" or (only and row["id"] not in only) or (teams and not set(teams) & set(_channel_teams(actor, row))):
            continue
        found.append({"id": row["id"], "internal_team_ids": _channel_teams(actor, row), "original_connected_host_id": row.get("original_connected_host_id"),
                      "original_connected_channel_id": row.get("original_connected_channel_id"), "date_disconnected": _to_epoch(row.get("unlinked"))})
    return _listed("channels", found, cursor, limit)


def _prefs_arg(tk, actor: dict[str, Any], prefs: Any) -> dict[str, dict[str, list[str]]]:
    """Conversation prefs as JSON text such as {"who_can_post": "type:admin,user:U123", "can_thread": "type:everyone"}."""
    data = prefs
    if isinstance(prefs, str):
        for text in (prefs, prefs.replace("'", '"')):
            try:
                data = json.loads(text)
                break
            except ValueError:
                data = None
    if not isinstance(data, dict) or not data:
        raise _bad("invalid_arguments", 'prefs must be a JSON object such as {"who_can_post": "type:admin,user:U123"}.', field="prefs")
    found: dict[str, dict[str, list[str]]] = {}
    for key, value in data.items():
        if key not in PREF_KEYS:
            raise _bad("invalid_arguments", f"Unknown preference {key!r}; known: {', '.join(PREF_KEYS)}.", field="prefs", value=key)
        rule: dict[str, list[str]] = {"type": [], "user": [], "subteam": []}
        if isinstance(value, dict):
            parts = [f"{kind}:{item}" for kind, items in value.items() for item in (items if isinstance(items, list) else [items])]
        else:
            parts = [part.strip() for part in str(value).split(",") if part.strip()]
        for part in parts:
            kind, _, item = part.partition(":")
            if kind == "type" and item in PREF_TYPES:
                rule["type"].append(item)
            elif kind == "user":
                rule["user"].append(_org_user(tk, actor, item, "prefs")["id"])
            elif kind == "subteam":
                rule["subteam"].append(_group(tk, actor, item)["id"])
            else:
                raise _bad("invalid_arguments", f"{part!r} is not understood; use type:<{'|'.join(PREF_TYPES)}>, user:<id> or subteam:<id>.", field="prefs", value=part)
        found[key] = {kind: items for kind, items in rule.items() if items or kind != "subteam"}
    return found


def _prefs_out(row: dict[str, Any]) -> dict[str, Any]:
    stored = _j(row.get("prefs"), {}) or {}
    return {key: stored.get(key) or {"type": [], "user": []} for key in ("who_can_post", "can_thread", *[extra for extra in stored if extra not in ("who_can_post", "can_thread")])}


def admin_conversations_get_conversation_prefs(tk, channel_id):
    """admin.conversations.getConversationPrefs - an empty rule means everybody may."""
    actor = _admin(tk, "admin.conversations.getConversationPrefs")
    return {"prefs": _prefs_out(_admin_chan(tk, actor, channel_id, own=False))}


def admin_conversations_set_conversation_prefs(tk, channel_id, prefs):
    """admin.conversations.setConversationPrefs - who_can_post and can_thread are enforced when messages are posted."""
    actor = _admin(tk, "admin.conversations.setConversationPrefs")
    row = _admin_chan(tk, actor, channel_id)
    stored = {**(_j(row.get("prefs"), {}) or {}), **_prefs_arg(tk, actor, prefs)}
    row = _touch_channel(tk, actor, row["id"], {"prefs": _dump(stored)})
    return {"channel_id": row["id"], "prefs": _prefs_out(row)}


def admin_conversations_get_custom_retention(tk, channel_id):
    """admin.conversations.getCustomRetention."""
    actor = _admin(tk, "admin.conversations.getCustomRetention")
    row = _admin_chan(tk, actor, channel_id, kinds=("public_channel", "private_channel", "im", "mpim"))
    enabled = _b(row.get("is_policy_enabled"))
    return {"is_policy_enabled": enabled, "duration_days": int(row.get("duration_days") or 0) if enabled else 0}


def admin_conversations_set_custom_retention(tk, channel_id, duration_days):
    """admin.conversations.setCustomRetention - the policy is stored; nothing in this environment purges messages."""
    actor = _admin(tk, "admin.conversations.setCustomRetention")
    row = _admin_chan(tk, actor, channel_id, kinds=("public_channel", "private_channel", "im", "mpim"))
    if isinstance(duration_days, bool) or not isinstance(duration_days, int) or not 1 <= duration_days <= 36500:
        raise _bad("invalid_duration", "duration_days must be a whole number between 1 and 36500.", field="duration_days", value=duration_days)
    _touch_channel(tk, actor, row["id"], {"is_policy_enabled": 1, "duration_days": duration_days})
    return {"channel_id": row["id"], "is_policy_enabled": True, "duration_days": duration_days}


def admin_conversations_remove_custom_retention(tk, channel_id):
    """admin.conversations.removeCustomRetention."""
    actor = _admin(tk, "admin.conversations.removeCustomRetention")
    row = _admin_chan(tk, actor, channel_id, kinds=("public_channel", "private_channel", "im", "mpim"))
    if not _b(row.get("is_policy_enabled")):
        raise _state("no_retention_policy", f"Conversation {row.get('name') or row['id']} has no retention policy of its own.", field="channel_id", id=row["id"])
    _touch_channel(tk, actor, row["id"], {"is_policy_enabled": 0, "duration_days": None})
    return _done(f"The retention policy of {row.get('name') or row['id']} was removed.", channel_id=row["id"], is_policy_enabled=False)


def admin_conversations_get_teams(tk, channel_id, cursor=None, limit=None):
    """admin.conversations.getTeams - the workspaces of the organization a channel is connected to."""
    actor = _admin(tk, "admin.conversations.getTeams")
    return _listed("team_ids", _channel_teams(actor, _admin_chan(tk, actor, channel_id, own=False)), cursor, limit)


def admin_conversations_set_teams(tk, channel_id, org_channel=False, target_team_ids=None, team_id=None):
    """admin.conversations.setTeams - the workspaces given replace the ones the channel is connected to in the organization."""
    actor = _admin(tk, "admin.conversations.setTeams")
    row = _admin_chan(tk, actor, channel_id)
    if team_id not in (None, "") and _team(tk, actor, team_id) != row.get("team_id"):
        raise _bad("invalid_arguments", f"Channel {row['name']} belongs to workspace {row.get('team_id')}, not {team_id}.", field="team_id", value=team_id)
    targets = [_team(tk, actor, team, "target_team_ids") for team in _ids(target_team_ids, "target_team_ids", required=False)]
    if bool(org_channel) == bool(targets):
        raise _bad("invalid_arguments", "Give either target_team_ids or org_channel=true.", field="target_team_ids")
    if _b(row.get("is_general")) and not org_channel and row.get("team_id") not in targets:
        raise _denied("cant_move_general", "The general channel of a workspace stays in that workspace.", field="channel_id", id=row["id"])
    teams = sorted(actor["teams"]) if org_channel else targets
    home = row["team_id"] if row["team_id"] in teams else teams[0]
    for team in teams:
        _name_free(tk, row["name"], team, but=row["id"])
    _touch_channel(tk, actor, row["id"], {"team_id": home, "context_team_id": home, "internal_team_ids": _dump(teams), "is_org_shared": 1 if len(teams) > 1 else 0,
                                          "is_shared": 1 if len(teams) > 1 or (_j(row.get("shared_team_ids"), []) or []) else 0})
    return {"channel_id": row["id"], "team_id": home, "team_ids": teams, "org_channel": bool(org_channel)}


def admin_conversations_invite(tk, channel_id, user_ids):
    """admin.conversations.invite - add users of the organization to a channel the organization holds."""
    actor = _admin(tk, "admin.conversations.invite")
    row = _admin_chan(tk, actor, channel_id, own=False)
    if _b(row.get("is_archived")):
        raise _state("is_archived", f"Channel {row['name']} is archived.", field="channel_id", id=row["id"])
    added, _ = _invite(tk, actor, row, user_ids, False, "user_ids")
    return _done(f"{len(added)} user(s) were added to {row['name']}.", channel_id=row["id"], invited=added)


def admin_conversations_rename(tk, channel_id, name):
    """admin.conversations.rename."""
    actor = _admin(tk, "admin.conversations.rename")
    row = _rename(tk, actor, _admin_chan(tk, actor, channel_id), name)
    return _done(f"The channel is called {row['name']} now.", channel_id=row["id"], name=row["name"])


def _last_activity(tk, channel_id: str) -> float:
    return float(tk.db.scalar("SELECT MAX(ts) FROM slack_messages WHERE channel = :c AND COALESCE(subtype, '') != 'tombstone'", {"c": channel_id}) or 0)


def admin_conversations_lookup(tk, last_message_activity_before, team_ids, cursor=None, limit=None, max_member_count=None):
    """admin.conversations.lookup - public channels of the workspaces named whose latest message is older than the
    moment given (a channel without messages counts), optionally with at most a number of members."""
    actor = _admin(tk, "admin.conversations.lookup")
    before = _when(last_message_activity_before, "last_message_activity_before")
    teams = [_team(tk, actor, team, "team_ids") for team in _ids(team_ids, "team_ids")]
    if max_member_count is not None and (isinstance(max_member_count, bool) or not isinstance(max_member_count, int) or max_member_count < 0):
        raise _bad("invalid_arguments", "max_member_count must be a whole number, 0 or more.", field="max_member_count")
    found = []
    for row in _reach(tk, actor).values():
        if row.get("team_id") not in teams or _kind(row) != "public_channel" or _last_activity(tk, row["id"]) >= before:
            continue
        if max_member_count is not None and len(_members(tk, row["id"])) > max_member_count:
            continue
        found.append(row["id"])
    return _listed("channel_ids", found, cursor, limit, default=1000)


SEARCH_TYPES = ("private", "private_exclude", "archived", "exclude_archived", "multi_workspace", "org_wide", "exclude_org_shared", "external_shared", "external_shared_exclude")


def admin_conversations_search(tk, team_ids=None, connected_team_ids=None, query=None, limit=10, cursor=None, search_channel_types=None, sort="member_count", sort_dir="desc", total_count_only=False):
    """admin.conversations.search - public and private channels the organization holds, by a part of their name."""
    actor = _admin(tk, "admin.conversations.search")
    teams = [_team(tk, actor, team, "team_ids") for team in _ids(team_ids, "team_ids", required=False)]
    outside = _ids(connected_team_ids, "connected_team_ids", required=False)
    kinds = [_one_of(kind, SEARCH_TYPES, "search_channel_types") for kind in _ids(search_channel_types, "search_channel_types", required=False)]
    by = _one_of(sort, ("relevant", "name", "member_count", "created"), "sort", "member_count")
    down = _one_of(sort_dir, ("asc", "desc"), "sort_dir", "desc") == "desc"
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 20:
        raise _bad("invalid_arguments", "limit must be between 1 and 20.", field="limit", value=limit)
    needle = (_text(query, "query", required=False, limit=255) or "").lower()
    ours, found = set(actor["teams"]), []
    for row in _reach(tk, actor).values():
        name = str(row.get("name") or "")
        if not row["_org"] or _kind(row) not in CHANNELS or needle not in name.lower():
            continue
        shared = set(_j(row.get("shared_team_ids"), []) or [])
        inside, external = _channel_teams(actor, row), sorted(({row.get("team_id")} | shared) - ours)
        private, archived, org_wide = _kind(row) == "private_channel", _b(row.get("is_archived")), set(inside) == ours and len(ours) > 1
        flags = {"private": private, "private_exclude": not private, "archived": archived, "exclude_archived": not archived, "multi_workspace": len(inside) > 1, "org_wide": org_wide,
                 "exclude_org_shared": len(inside) <= 1, "external_shared": bool(external), "external_shared_exclude": not external}
        if not all(flags[kind] for kind in kinds) or (teams and not set(teams) & set(inside)) or (outside and not set(outside) & set(external)):
            continue
        found.append({"id": row["id"], "name": name, "purpose": (_j(row.get("purpose"), {}) or {}).get("value", "") if isinstance(_j(row.get("purpose"), {}), dict) else "", "member_count": len(_members(tk, row["id"])),
                      "created": _to_epoch(row.get("created_at")), "creator_id": row.get("creator"), "is_private": private, "is_archived": archived, "is_general": _b(row.get("is_general")),
                      "last_activity_ts": int(_last_activity(tk, row["id"])), "is_ext_shared": bool(external), "is_org_shared": len(inside) > 1, "is_org_wide": org_wide, "team_id": row.get("team_id"),
                      "internal_team_ids": inside, "connected_team_ids": external, "_score": (2 if name.lower() == needle else 1 if name.lower().startswith(needle) else 0) if needle else 0})
    key = {"relevant": lambda item: (item["_score"], item["member_count"]), "name": lambda item: item["name"], "member_count": lambda item: item["member_count"], "created": lambda item: item["created"] or 0}[by]
    found.sort(key=lambda item: item["id"])
    found.sort(key=key, reverse=down)
    for item in found:
        item.pop("_score")
    if total_count_only:
        return {"total_count": len(found)}
    chunk, following = _page(found, cursor, limit, default=10, maximum=20)
    return {"conversations": chunk, "next_cursor": following, "total_count": len(found)}


def _restriction_team(tk, actor: dict[str, Any], row: dict[str, Any], team_id: Any) -> str:
    if team_id not in (None, ""):
        return _team(tk, actor, team_id)
    return row["team_id"] if row.get("team_id") in actor["teams"] else actor["team"]


def _idp_group(tk, actor: dict[str, Any], group_id: Any) -> dict[str, Any]:
    try:
        return _group(tk, actor, group_id)
    except ToolError:
        raise _missing("group_not_found", f"No group {group_id!r} in your organization (a group is a user group here).", field="group_id", id=group_id) from None


def admin_conversations_restrict_access_add_group(tk, channel_id, group_id, team_id=None):
    """Allowlist a group for a channel in one workspace: from then on only members of the allowlisted groups of
    that workspace can join the channel or be invited to it. Members who are in the channel stay."""
    actor = _admin(tk, "admin.conversations.restrictAccess.addGroup")
    row = _admin_chan(tk, actor, channel_id, own=False)
    team, group = _restriction_team(tk, actor, row, team_id), _idp_group(tk, actor, group_id)
    old = tk.db.one("SELECT * FROM slack_channel_restrictions WHERE channel_id = :c AND team_id = :t AND group_id = :g ORDER BY is_active DESC, id", {"c": row["id"], "t": team, "g": group["id"]})
    now = _stamp(tk)
    if old and _b(old.get("is_active")):
        raise _clash("group_already_linked", f"Group {group['id']} is allowlisted for channel {row['name']} in workspace {team} already.", field="group_id", id=group["id"])
    if old:
        tk.db.update("slack_channel_restrictions", {"is_active": 1, "deactivated_at": None, "updated_at": now, "updated_by": actor["id"]}, {"id": old["id"]})
    else:
        tk.db.insert("slack_channel_restrictions", {"id": _new_id(tk, "I", "slack_channel_restrictions", length=12), "channel_id": row["id"], "team_id": team, "enterprise_id": actor["ent"], "is_active": 1,
                                                    "created_at": now, "updated_at": now, "group_id": group["id"], "created_by": actor["id"], "updated_by": actor["id"]})
    return _done(f"Group {group['id']} ({group.get('name')}) is allowlisted for channel {row['name']} in workspace {team}.", channel_id=row["id"], group_id=group["id"], team_id=team)


def admin_conversations_restrict_access_list_groups(tk, channel_id, team_id=None):
    """The groups allowlisted for a channel in one workspace (the channel's own by default)."""
    actor = _admin(tk, "admin.conversations.restrictAccess.listGroups")
    row = _admin_chan(tk, actor, channel_id, own=False)
    team = _restriction_team(tk, actor, row, team_id)
    return {"group_ids": [item["group_id"] for item in tk.db.query("SELECT group_id FROM slack_channel_restrictions WHERE channel_id = :c AND team_id = :t AND is_active = 1 ORDER BY created_at, id", {"c": row["id"], "t": team})],
            "team_id": team}


def admin_conversations_restrict_access_remove_group(tk, channel_id, group_id, team_id):
    """Take a group off the allowlist of a channel in one workspace."""
    actor = _admin(tk, "admin.conversations.restrictAccess.removeGroup")
    row = _admin_chan(tk, actor, channel_id, own=False)
    team = _restriction_team(tk, actor, row, team_id)
    old = tk.db.one("SELECT id FROM slack_channel_restrictions WHERE channel_id = :c AND team_id = :t AND group_id = :g AND is_active = 1", {"c": row["id"], "t": team, "g": group_id})
    if old is None:
        raise _state("group_not_linked", f"Group {group_id!r} is not allowlisted for channel {row['name']} in workspace {team}.", field="group_id", id=group_id)
    tk.db.update("slack_channel_restrictions", {"is_active": 0, "deactivated_at": _stamp(tk), "updated_at": _stamp(tk), "updated_by": actor["id"]}, {"id": old["id"]})
    return _done(f"Group {group_id} is no longer allowlisted for channel {row['name']} in workspace {team}.", channel_id=row["id"], group_id=group_id, team_id=team)


# ======================================================================================================
# Slack Connect invitations
# ======================================================================================================
# status of a row in slack_shared_invites:
#   pending            a member asked for the invitation; an admin of the inviting organization decides
#   active / enabled   the invitation is out; the invited workspace accepts or declines
#   accepted           accepted; an admin approves or declines (not needed with implicit_approval)
#   approved           done, the channel is connected        disabled  declined or denied        inactive  expired
INVITE_OUT, INVITE_OPEN = ("active", "enabled"), ("active", "enabled", "accepted")


def _connect_invite(tk, actor: dict[str, Any], invite_id: Any, *, sides: tuple[str, ...] = ("team_id", "target_team_id")) -> dict[str, Any]:
    row = tk.db.one("SELECT * FROM slack_shared_invites WHERE invite_id = :i OR id = :i ORDER BY id", {"i": invite_id}) if isinstance(invite_id, str) and invite_id.strip() else None
    if row is None or not any(row.get(side) in actor["teams"] for side in sides):
        raise _missing("invite_not_found", f"No Slack Connect invitation {invite_id!r} for your organization.", field="invite_id", id=invite_id)
    return row


def _connect_out(tk, actor: dict[str, Any], row: dict[str, Any]) -> dict[str, Any]:
    channel = tk.db.one("SELECT id, name, is_private FROM slack_channels WHERE id = :id AND deleted_at IS NULL", {"id": row.get("channel_id")})
    teams = {team: tk.db.one("SELECT id, name, domain FROM slack_teams WHERE id = :id", {"id": team}) or {"id": team} for team in (row.get("team_id"), row.get("target_team_id"))}
    ours = set(actor["teams"])
    direction = "internal" if {row.get("team_id"), row.get("target_team_id")} <= ours else "outgoing" if row.get("team_id") in ours else "incoming"
    return {"invite_id": row["invite_id"], "status": row.get("status"), "direction": direction, "implicit_approval": _b(row.get("implicit_approval")), "is_external_limited": _b(row.get("is_external_limited")),
            "channel": {"id": row.get("channel_id"), "name": channel["name"] if channel else row.get("channel_name"), "is_private": _b(channel["is_private"] if channel else row.get("is_private")), "exists": channel is not None},
            "inviting_team": teams[row.get("team_id")], "target_team": teams[row.get("target_team_id")], "inviting_user": row.get("inviter_id"), "accepted_by": row.get("accepted_by"),
            "date_created": _to_epoch(row.get("created_at")), "date_last_updated": _to_epoch(row.get("updated_at"))}


def _set_invite(tk, actor: dict[str, Any], row: dict[str, Any], status: str, **values: Any) -> dict[str, Any]:
    tk.db.update("slack_shared_invites", {"status": status, "updated_at": _stamp(tk), **values}, {"id": row["id"]})
    return _connect_out(tk, actor, tk.db.one("SELECT * FROM slack_shared_invites WHERE id = :id", {"id": row["id"]}))


def _connect_channel(tk, actor: dict[str, Any], invite: dict[str, Any], *, final: bool) -> None:
    """Record the invited workspace on the channel: as pending, or (``final``) as connected."""
    row = tk.db.one("SELECT * FROM slack_channels WHERE id = :id", {"id": invite["channel_id"]})
    target, same = invite["target_team_id"], (_team_row(tk, invite["target_team_id"]) or {}).get("enterprise_id") == (_team_row(tk, row["team_id"]) or {}).get("enterprise_id")
    shared, pending = [team for team in (_j(row.get("shared_team_ids"), []) or []) if team != target], [team for team in (_j(row.get("pending_connected_team_ids"), []) or []) if team != target]
    (shared if final else pending).append(target)
    values = {"shared_team_ids": _dump(shared), "pending_connected_team_ids": _dump(pending), "is_pending_ext_shared": 1 if pending else 0, "updated": str(_epoch(tk)), "updated_at": _stamp(tk)}
    if final:
        values.update({"is_shared": 1, "is_org_shared" if same else "is_ext_shared": 1})
        if _b(invite.get("is_external_limited")):
            values["external_limited_team_ids"] = _dump(sorted({*(_j(row.get("external_limited_team_ids"), []) or []), target}))
        if invite.get("accepted_by"):
            _set_member(tk, row["id"], invite["accepted_by"], True, by=actor["id"])
    tk.db.update("slack_channels", values, {"id": row["id"]})
    actor.pop("reach", None)


def conversations_accept_shared_invite(tk, channel_name, invite_id=None, channel_id=None, free_trial_accepted=None, is_private=None, team_id=None):
    """conversations.acceptSharedInvite - for an invitation that is out to a workspace of the organization. The
    channel is recorded under the name given when it is not known here yet; a known channel keeps its name."""
    actor = _me(tk)
    _no_guest(actor, "accept Slack Connect invitations")
    if (invite_id in (None, "")) == (channel_id in (None, "")):
        raise _bad("invalid_arguments", "Give either invite_id or channel_id.", field="invite_id")
    team = _team(tk, actor, team_id) if team_id not in (None, "") else None
    if invite_id in (None, ""):
        found = [row for row in tk.db.query("SELECT * FROM slack_shared_invites WHERE channel_id = :c ORDER BY id", {"c": channel_id}) if row.get("target_team_id") in actor["teams"] and row.get("status") in INVITE_OUT]
        if not found:
            raise _missing("invite_not_found", f"No open Slack Connect invitation for channel {channel_id!r} to your organization.", field="channel_id", id=channel_id)
        invite = found[0]
    else:
        invite = _connect_invite(tk, actor, invite_id, sides=("target_team_id",))
    if team and invite["target_team_id"] != team:
        raise _missing("invite_not_found", f"Invitation {invite['invite_id']} is not for workspace {team}.", field="team_id", id=invite["invite_id"])
    if invite.get("status") not in INVITE_OUT:
        raise _state("invite_not_open", f"Invitation {invite['invite_id']} cannot be accepted: its status is {invite.get('status')}.", field="invite_id", id=invite["invite_id"], status=invite.get("status"))
    name = _channel_name(channel_name, "channel_name")
    channel = tk.db.one("SELECT * FROM slack_channels WHERE id = :id", {"id": invite["channel_id"]})
    if channel is not None and channel.get("deleted_at"):
        raise _state("channel_deleted", f"The channel of invitation {invite['invite_id']} was deleted.", field="invite_id", id=invite["invite_id"])
    created = channel is None
    if created:
        _name_free(tk, name, invite["team_id"])
        _name_free(tk, name, invite["target_team_id"])
        now, private = _stamp(tk), bool(is_private) if is_private is not None else _b(invite.get("is_private"))
        tk.db.insert("slack_channels", {"id": invite["channel_id"], "name": name, "name_normalized": name, "team_id": invite["team_id"], "context_team_id": invite["team_id"], "is_channel": 1, "is_group": 0, "is_im": 0, "is_mpim": 0,
                                        "is_private": 1 if private else 0, "is_archived": 0, "is_general": 0, "is_shared": 0, "is_org_shared": 0, "is_ext_shared": 0, "is_pending_ext_shared": 0, "pending_shared": "[]",
                                        "shared_team_ids": "[]", "pending_connected_team_ids": "[]", "internal_team_ids": _dump([invite["team_id"]]),
                                        "creator": invite["inviter_id"] if tk.db.exists("SELECT 1 FROM slack_users WHERE id = :id", {"id": invite.get("inviter_id")}) else None,
                                        "topic": _dump(EMPTY_NOTE), "purpose": _dump(EMPTY_NOTE), "previous_names": "[]", "is_policy_enabled": 0, "is_salesforce_linked": 0, "updated": str(_epoch(tk)), "created_at": now, "updated_at": now})
    final = _b(invite.get("implicit_approval"))
    invite["accepted_by"] = actor["id"]
    _connect_channel(tk, actor, invite, final=final)
    shown = _set_invite(tk, actor, invite, "approved" if final else "accepted", accepted_by=actor["id"], free_trial_accepted=1 if free_trial_accepted else _b(invite.get("free_trial_accepted")))
    return {"implicit_approval": final, "channel_id": invite["channel_id"], "invite_id": invite["invite_id"], "channel_created": created, "invite": shown,
            "message": "The invitation is accepted and the channel is connected." if final else "The invitation is accepted; the channel is connected once an admin approves it."}


def conversations_approve_shared_invite(tk, invite_id, target_team=None):
    """conversations.approveSharedInvite - for admins: an accepted invitation becomes a connected channel."""
    actor = _admin(tk, "conversations.approveSharedInvite")
    invite = _connect_invite(tk, actor, invite_id)
    if target_team not in (None, "") and target_team != invite.get("target_team_id"):
        raise _bad("invalid_arguments", f"Invitation {invite['invite_id']} is for workspace {invite.get('target_team_id')}, not {target_team}.", field="target_team", value=target_team)
    if invite.get("status") != "accepted":
        raise _state("invite_not_accepted" if invite.get("status") in INVITE_OUT else "invite_not_open", f"Invitation {invite['invite_id']} cannot be approved: its status is {invite.get('status')}.", field="invite_id", id=invite["invite_id"], status=invite.get("status"))
    if tk.db.one("SELECT id FROM slack_channels WHERE id = :id AND deleted_at IS NULL", {"id": invite["channel_id"]}) is None:
        raise _state("channel_deleted", f"The channel of invitation {invite['invite_id']} does not exist any more.", field="invite_id", id=invite["invite_id"])
    _connect_channel(tk, actor, invite, final=True)
    return {"invite": _set_invite(tk, actor, invite, "approved", decided_by=actor["id"]), "message": f"Invitation {invite['invite_id']} is approved; channel {invite['channel_id']} is connected to workspace {invite['target_team_id']}."}


def conversations_decline_shared_invite(tk, invite_id, target_team=None):
    """conversations.declineSharedInvite - an invitation that is out or accepted and not approved yet."""
    actor = _me(tk)
    _no_guest(actor, "decline Slack Connect invitations")
    invite = _connect_invite(tk, actor, invite_id)
    if target_team not in (None, "") and target_team != invite.get("target_team_id"):
        raise _bad("invalid_arguments", f"Invitation {invite['invite_id']} is for workspace {invite.get('target_team_id')}, not {target_team}.", field="target_team", value=target_team)
    if invite.get("status") not in INVITE_OPEN:
        raise _state("invite_not_open", f"Invitation {invite['invite_id']} cannot be declined: its status is {invite.get('status')}.", field="invite_id", id=invite["invite_id"], status=invite.get("status"))
    channel = tk.db.one("SELECT * FROM slack_channels WHERE id = :id", {"id": invite["channel_id"]})
    if channel is not None:
        pending = [team for team in (_j(channel.get("pending_connected_team_ids"), []) or []) if team != invite["target_team_id"]]
        tk.db.update("slack_channels", {"pending_connected_team_ids": _dump(pending), "is_pending_ext_shared": 1 if pending else 0}, {"id": channel["id"]})
    return {"invite": _set_invite(tk, actor, invite, "disabled", decided_by=actor["id"]), "message": f"Invitation {invite['invite_id']} is declined."}


def conversations_list_connect_invites(tk, count=100, cursor=None, team_id=None):
    """conversations.listConnectInvites - invitations of the organization's workspaces that are out or accepted, not yet approved."""
    actor = _me(tk)
    teams = [_team(tk, actor, team_id)] if team_id not in (None, "") else actor["teams"]
    rows = [row for row in tk.db.query("SELECT * FROM slack_shared_invites ORDER BY created_at DESC, id") if row.get("status") in INVITE_OPEN and ({row.get("team_id"), row.get("target_team_id")} & set(teams))]
    return _listed("invites", [_connect_out(tk, actor, row) for row in rows], cursor, count)


def conversations_request_shared_invite_list(tk, cursor=None, include_approved=None, include_denied=None, include_expired=None, invite_ids=None, limit=200, user_id=None):
    """Requests of the organization's members to invite another organization to a channel: the waiting ones and,
    when asked for, the approved (invitation went out), denied and expired ones."""
    actor = _me(tk)
    wanted = {"pending"} | ({"active", "enabled", "accepted", "approved"} if include_approved else set()) | ({"disabled"} if include_denied else set()) | ({"inactive"} if include_expired else set())
    only = _ids(invite_ids, "invite_ids", required=False)
    requester = _org_user(tk, actor, user_id, "user_id")["id"] if user_id not in (None, "") else None
    rows = [row for row in tk.db.query("SELECT * FROM slack_shared_invites ORDER BY created_at DESC, id")
            if row.get("team_id") in actor["teams"] and row.get("status") in wanted and (not only or row["invite_id"] in only or row["id"] in only) and requester in (None, row.get("inviter_id"))]
    return _listed("invite_requests", [_connect_out(tk, actor, row) for row in rows], cursor, limit, default=200)


def _invite_request(tk, actor: dict[str, Any], invite_id: Any) -> dict[str, Any]:
    invite = _connect_invite(tk, actor, invite_id, sides=("team_id",))
    if invite.get("status") != "pending":
        raise _state("request_not_pending", f"Request {invite['invite_id']} is not waiting for a decision: its status is {invite.get('status')}.", field="invite_id", id=invite["invite_id"], status=invite.get("status"))
    return invite


def conversations_request_shared_invite_approve(tk, invite_id, channel_id=None, is_external_limited=None, message=None):
    """For admins: approve a waiting request. The invitation is then out to the other organization."""
    actor = _admin(tk, "Approving a Slack Connect request")
    invite = _invite_request(tk, actor, invite_id)
    values: dict[str, Any] = {"decided_by": actor["id"]}
    if channel_id not in (None, ""):
        values["channel_id"] = _admin_chan(tk, actor, channel_id)["id"]
    if is_external_limited is not None:
        values["is_external_limited"] = 1 if is_external_limited else 0
    if message not in (None, ""):
        values["message"] = _text(message, "message", limit=4000)
    return {"invite": _set_invite(tk, actor, invite, "active", **values), "message": f"Request {invite['invite_id']} is approved; the invitation is out to workspace {invite.get('target_team_id')}.", "delivery": NOT_SENT}


def conversations_request_shared_invite_deny(tk, invite_id, message=None):
    """For admins: deny a waiting request."""
    actor = _admin(tk, "Denying a Slack Connect request")
    invite = _invite_request(tk, actor, invite_id)
    values = {"decided_by": actor["id"], **({"message": _text(message, "message", limit=4000)} if message not in (None, "") else {})}
    return {"invite": _set_invite(tk, actor, invite, "disabled", **values), "message": f"Request {invite['invite_id']} is denied.", "delivery": NOT_SENT}


def conversations_external_invite_permissions_set(tk, channel, target_team, action):
    """conversations.externalInvitePermissions.set - downgrade: the other organization keeps posting but cannot
    invite people; upgrade: full rights again. For admins of the organization the channel belongs to."""
    actor = _admin(tk, "conversations.externalInvitePermissions.set")
    row = _admin_chan(tk, actor, channel, "channel")
    step = _one_of(action, ("upgrade", "downgrade"), "action")
    if target_team not in (_j(row.get("shared_team_ids"), []) or []):
        raise _missing("team_not_found", f"Workspace {target_team!r} is not connected to channel {row['name']}.", field="target_team", id=target_team)
    limited = [team for team in (_j(row.get("external_limited_team_ids"), []) or [])]
    if (step == "downgrade") == (target_team in limited):
        raise _state("already_limited" if step == "downgrade" else "already_full", f"Workspace {target_team} has {'post-only' if target_team in limited else 'full'} access to {row['name']} already.", field="action", id=target_team)
    limited = sorted({*limited, target_team}) if step == "downgrade" else [team for team in limited if team != target_team]
    _touch_channel(tk, actor, row["id"], {"external_limited_team_ids": _dump(limited)})
    return _done(f"Workspace {target_team} now has {'post-only' if step == 'downgrade' else 'full'} access to {row['name']}.", channel=row["id"], target_team=target_team, is_external_limited=step == "downgrade")


# ======================================================================================================
# Admin: users
# ======================================================================================================
def _team_user(tk, actor: dict[str, Any], user_id: Any, team_id: Any, *, active: bool = True) -> tuple[dict[str, Any], str]:
    """A user of one workspace of the organization (``team_id`` defaults to the user's own workspace)."""
    target = _org_user(tk, actor, user_id, "user_id", active=active)
    team = _team(tk, actor, team_id) if team_id not in (None, "") else target["team_id"]
    if target["team_id"] != team:
        raise _missing("user_not_found", f"User {target['id']} is not in workspace {team}; their workspace is {target['team_id']}.", field="user_id", id=target["id"], team_id=team)
    return target, team


def _admin_user_out(row: dict[str, Any]) -> dict[str, Any]:
    profile = _profile(row)
    return {"id": row["id"], "username": row.get("name"), "full_name": row.get("real_name"), "title": profile.get("title"), "team_id": row.get("team_id"), "is_admin": _b(row.get("is_admin")), "is_owner": _b(row.get("is_owner")),
            "is_primary_owner": _b(row.get("is_primary_owner")), "is_restricted": _b(row.get("is_restricted")), "is_ultra_restricted": _b(row.get("is_ultra_restricted")), "is_bot": _b(row.get("is_bot")),
            "is_active": _active(row), "expiration_ts": _to_epoch(row.get("expiration_date")) or 0, "date_created": _to_epoch(row.get("created_at")), "workspaces": [row.get("team_id")]}


def _set_user(tk, user_id: str, values: dict[str, Any]) -> dict[str, Any]:
    tk.db.update("slack_users", {**values, "updated": str(_epoch(tk))}, {"id": user_id})
    return tk.db.one("SELECT * FROM slack_users WHERE id = :id", {"id": user_id})


def admin_users_list(tk, team_id=None, cursor=None, is_active=True, include_deactivated_user_workspaces=False, only_guests=False, limit=100):
    """admin.users.list - the users of one workspace (the acting user's by default). E-mail addresses are not part of the answer."""
    actor = _admin(tk, "admin.users.list")
    team = _team(tk, actor, team_id)
    users = []
    for row in _org_rows(tk, actor, "slack_users", team=team, order="name, id"):
        if (is_active and not include_deactivated_user_workspaces and not _active(row)) or (only_guests and not (_b(row.get("is_restricted")) or _b(row.get("is_ultra_restricted")))):
            continue
        users.append(_admin_user_out(row))
    return _listed("users", users, cursor, limit)


def admin_users_assign(tk, user_id, channel_ids):
    """Add a user of the organization to channels the organization holds."""
    actor = _admin(tk, "Assigning a user to channels")
    target = _org_user(tk, actor, user_id, "user_id", active=True)
    rows = [_admin_chan(tk, actor, channel, "channel_ids", own=False) for channel in _ids(channel_ids, "channel_ids", maximum=100)]
    for row in rows:
        if _b(row.get("is_archived")):
            raise _state("is_archived", f"Channel {row['name']} is archived.", field="channel_ids", id=row["id"])
        if _is_member(tk, row["id"], target["id"]):
            raise _clash("already_in_channel", f"User {target['id']} is a member of {row['name']} already.", field="channel_ids", id=row["id"])
        if not _allowlist_ok(tk, row["id"], target):
            raise _denied("restricted_action", f"User {target['id']} is in none of the groups allowlisted for {row['name']} in their workspace.", field="channel_ids", id=row["id"])
    for row in rows:
        _set_member(tk, row["id"], target["id"], True, by=actor["id"])
    return _done(f"User {target['id']} was added to {len(rows)} channel(s).", user_id=target["id"], channel_ids=[row["id"] for row in rows])


def admin_users_invite(tk, team_id, email, channel_ids, custom_message=None, real_name=None, resend=None, is_restricted=False, is_ultra_restricted=False, guest_expiration_ts=None, email_password_policy_enabled=None):
    """admin.users.invite - the invitation is recorded; no e-mail leaves this environment."""
    actor = _admin(tk, "admin.users.invite")
    if team_id in (None, ""):
        raise _bad("invalid_arguments", "team_id must not be empty.", field="team_id")
    team = _team(tk, actor, team_id)
    address = (_text(email, "email", limit=320) or "").lower()
    if not _EMAIL.match(address):
        raise _bad("invalid_email", "email must be an e-mail address.", field="email")
    channels = [_admin_chan(tk, actor, channel, "channel_ids", own=False) for channel in _ids(channel_ids, "channel_ids", maximum=100)]
    if is_restricted and is_ultra_restricted:
        raise _bad("invalid_arguments", "A guest is either a multi-channel guest (is_restricted) or a single-channel guest (is_ultra_restricted).", field="is_ultra_restricted")
    if is_ultra_restricted and len(channels) != 1:
        raise _bad("ultra_restricted_needs_one_channel", "A single-channel guest is invited to exactly one channel.", field="channel_ids", given=len(channels))
    expires = None
    if guest_expiration_ts not in (None, ""):
        if not (is_restricted or is_ultra_restricted):
            raise _bad("invalid_arguments", "guest_expiration_ts is for guests only.", field="guest_expiration_ts")
        expires = _when(guest_expiration_ts, "guest_expiration_ts")
        if expires <= _epoch(tk):
            raise _bad("invalid_arguments", "guest_expiration_ts must lie in the future.", field="guest_expiration_ts", value=guest_expiration_ts)
    for row in _org_rows(tk, actor, "slack_users", team=team):
        if _active(row) and str((_j(row.get("profile_data"), {}) or {}).get("email") or "").lower() == address:
            raise _clash("already_in_team", f"A user of workspace {team} has this e-mail address already: {row['id']}.", field="email", user=row["id"])
    now, old = _epoch(tk), tk.db.one("SELECT * FROM slack_invites WHERE team_id = :t AND LOWER(email) = :e AND status = 'pending' ORDER BY id", {"t": team, "e": address})
    if old is not None and not resend:
        raise _clash("already_invited", f"This address has a pending invitation to workspace {team} already ({old['id']}); pass resend=true to send it again.", field="email", invite=old["id"])
    values = {"real_name": _text(real_name, "real_name", required=False, limit=255), "is_restricted": 1 if is_restricted else 0, "is_ultra_restricted": 1 if is_ultra_restricted else 0, "guest_expiration_ts": expires,
              "custom_message": _text(custom_message, "custom_message", required=False, limit=4000), "email_password_policy_enabled": 1 if email_password_policy_enabled else 0, "db_updated_at": _stamp(tk)}
    if old is not None:
        invite_id = old["id"]
        tk.db.update("slack_invites", {**values, "date_resent": str(now)}, {"id": invite_id})
        tk.db.delete("slack_invite_channels", {"invite_id": invite_id})
    else:
        invite_id = _new_id(tk, "I", "slack_invites", length=12)
        tk.db.insert("slack_invites", {"id": invite_id, "team_id": team, "enterprise_id": actor["ent"], "email": address, "inviter_id": actor["id"], "status": "pending", "date_created": str(now),
                                       "date_expires": str(now + 30 * 86400), "is_domain_matched": 0, "is_bouncing": 0, "db_created_at": _stamp(tk), **values})
    for row in channels:
        tk.db.insert("slack_invite_channels", {"id": _new_id(tk, "I", "slack_invite_channels", length=12), "invite_id": invite_id, "channel_id": row["id"], "created_at": _stamp(tk)})
    return {"invite": {"id": invite_id, "team_id": team, "email": address, "status": "pending", "channel_ids": [row["id"] for row in channels], "is_restricted": bool(is_restricted), "is_ultra_restricted": bool(is_ultra_restricted),
                       "real_name": values["real_name"], "guest_expiration_ts": expires, "date_created": _to_epoch(old["date_created"]) if old else now, "date_resent": now if old else None, "inviter_id": actor["id"]},
            "message": "The invitation was recorded again as resent." if old else "The invitation was recorded.", "delivery": NOT_SENT}


def admin_users_remove(tk, team_id, user_id):
    """admin.users.remove - the account is deactivated, its sessions end and it leaves its conversations in the organization."""
    actor = _admin(tk, "admin.users.remove")
    target, team = _team_user(tk, actor, user_id, team_id, active=False)
    if not _active(target):
        raise _state("user_already_deleted", f"User {target['id']} is deactivated already.", field="user_id", id=target["id"])
    if target["id"] == actor["id"]:
        raise _denied("cant_remove_self", "You cannot remove yourself from the workspace.", field="user_id", id=target["id"])
    if _b(target.get("is_primary_owner")) or (_b(target.get("is_owner")) and not actor["primary"]):
        raise _denied("cant_remove_owner", "A primary owner cannot be removed, and an owner only by the primary owner.", field="user_id", id=target["id"])
    left = [row["channel_id"] for row in tk.db.query("SELECT channel_id FROM slack_channel_membership WHERE user_id = :u ORDER BY channel_id", {"u": target["id"]})]
    for channel in left:
        _set_member(tk, channel, target["id"], False, by=actor["id"])
    tk.db.update("slack_user_sessions", {"is_active": 0, "session_status": "invalidated", "updated_at": _stamp(tk)}, {"user_id": target["id"], "is_active": 1})
    _set_user(tk, target["id"], {"deleted": 1, "is_deactivated": 1, "is_admin": 0, "is_owner": 0})
    return _done(f"User {target['id']} was removed from workspace {team} and left {len(left)} conversation(s).", user_id=target["id"], team_id=team, left_channels=left)


def _human(target: dict[str, Any], what: str) -> None:
    if _b(target.get("is_bot")):
        raise _denied("user_is_bot", f"A bot user cannot be made {what}.", field="user_id", id=target["id"])
    if _b(target.get("is_restricted")) or _b(target.get("is_ultra_restricted")):
        raise _denied("user_is_restricted", f"A guest cannot be made {what}.", field="user_id", id=target["id"])


def admin_users_set_admin(tk, user_id, team_id):
    """admin.users.setAdmin."""
    actor = _admin(tk, "admin.users.setAdmin")
    target, team = _team_user(tk, actor, user_id, team_id)
    if _b(target.get("is_admin")):
        raise _state("already_admin", f"User {target['id']} is an admin already.", field="user_id", id=target["id"])
    _human(target, "an admin")
    return {"user": _admin_user_out(_set_user(tk, target["id"], {"is_admin": 1})), "team_id": team}


def admin_users_set_owner(tk, user_id, team_id):
    """admin.users.setOwner - for owners. An owner is an admin as well."""
    actor = _owner(tk, "admin.users.setOwner")
    target, team = _team_user(tk, actor, user_id, team_id)
    if _b(target.get("is_owner")):
        raise _state("already_owner", f"User {target['id']} is an owner already.", field="user_id", id=target["id"])
    _human(target, "an owner")
    return {"user": _admin_user_out(_set_user(tk, target["id"], {"is_admin": 1, "is_owner": 1})), "team_id": team}


def admin_users_set_regular(tk, user_id, team_id):
    """admin.users.setRegular - takes admin and owner rights away (an owner's only by the primary owner)."""
    actor = _admin(tk, "admin.users.setRegular")
    target, team = _team_user(tk, actor, user_id, team_id)
    if target["id"] == actor["id"]:
        raise _denied("cant_demote_self", "You cannot take your own admin rights away.", field="user_id", id=target["id"])
    if _b(target.get("is_primary_owner")) or (_b(target.get("is_owner")) and not actor["primary"]):
        raise _denied("cant_demote_owner", "The primary owner stays; another owner is made regular only by the primary owner.", field="user_id", id=target["id"])
    if not (_b(target.get("is_admin")) or _b(target.get("is_owner"))):
        raise _state("already_regular", f"User {target['id']} is a regular user already.", field="user_id", id=target["id"])
    return {"user": _admin_user_out(_set_user(tk, target["id"], {"is_admin": 0, "is_owner": 0})), "team_id": team}


def admin_users_set_expiration(tk, user_id, expiration_ts, team_id=None):
    """admin.users.setExpiration - the date is stored; no job in this environment deactivates accounts when it passes."""
    actor = _admin(tk, "admin.users.setExpiration")
    target, team = _team_user(tk, actor, user_id, team_id)
    if _b(target.get("is_admin")) or _b(target.get("is_owner")) or _b(target.get("is_primary_owner")):
        raise _denied("cant_expire_admin", "The account of an admin or owner cannot expire.", field="user_id", id=target["id"])
    moment = _when(expiration_ts, "expiration_ts")
    if moment <= _epoch(tk):
        raise _bad("invalid_arguments", "expiration_ts must lie in the future.", field="expiration_ts", value=expiration_ts)
    _set_user(tk, target["id"], {"expiration_date": str(moment)})
    return _done(f"The account of user {target['id']} is set to expire at {_from_epoch(moment)} UTC. The date is on record only: nothing here deactivates the account by itself.", user_id=target["id"], team_id=team, expiration_ts=moment)


# ------------------------------------------------------------------------------------------- sessions
_DEVICES = ("mobile", "web", "desktop")


def _device(row: dict[str, Any]) -> str | None:
    """mobile, web or desktop, when the session's stored type or device says so."""
    info = _j(row.get("device_info"), {}) or {}
    text = " ".join(str(value) for value in (row.get("session_type"), info.get("platform") if isinstance(info, dict) else None, info.get("type") if isinstance(info, dict) else None) if value).lower()
    return next((kind for kind in _DEVICES if kind in text), None)


def _session_out(row: dict[str, Any]) -> dict[str, Any]:
    return {"session_id": row["session_id"], "user_id": row["user_id"], "team_id": row["team_id"], "status": row.get("session_status"), "is_active": _b(row.get("is_active")), "device": _device(row),
            "session_type": row.get("session_type"), "ip_address": row.get("ip_address"), "user_agent": row.get("user_agent"), "created": _to_epoch(row.get("created_at")), "last_activity": _to_epoch(row.get("last_activity")),
            "expires": _to_epoch(row.get("expires_at"))}


def _sessions(tk, user_id: str, team: str, only: list[str]) -> list[dict[str, Any]]:
    rows = tk.db.query("SELECT * FROM slack_user_sessions WHERE user_id = :u AND team_id = :t ORDER BY created_at, id", {"u": user_id, "t": team})
    return [row for row in rows if not only or _device(row) in only]


def _only(**flags: Any) -> list[str]:
    return [kind for kind in _DEVICES if flags.get(kind)]


def admin_users_session_list(tk, user_id, team_id, cursor=None, limit=None):
    """Sessions of a user in a workspace, the active and the ended ones."""
    actor = _admin(tk, "admin.users.session.list")
    target, team = _team_user(tk, actor, user_id, team_id, active=False)
    return _listed("sessions", [_session_out(row) for row in _sessions(tk, target["id"], team, [])], cursor, limit)


def admin_users_session_invalidate(tk, user_id, team_id, mobile_only=False, web_only=False):
    """End the active sessions of a user. With mobile_only / web_only only sessions known to be of that kind."""
    actor = _admin(tk, "admin.users.session.invalidate")
    target, team = _team_user(tk, actor, user_id, team_id, active=False)
    rows = [row for row in _sessions(tk, target["id"], team, _only(mobile=mobile_only, web=web_only)) if _b(row.get("is_active"))]
    if not rows:
        raise _state("no_active_session", f"User {target['id']} has no active session of that kind in workspace {team}.", field="user_id", id=target["id"])
    for row in rows:
        tk.db.update("slack_user_sessions", {"is_active": 0, "session_status": "invalidated", "updated_at": _stamp(tk)}, {"id": row["id"]})
    return _done(f"{len(rows)} session(s) of user {target['id']} were ended.", user_id=target["id"], team_id=team, session_ids=[row["session_id"] for row in rows])


def _reset_sessions(tk, user_id: str, team: str, only: list[str]) -> list[str]:
    rows = [row for row in _sessions(tk, user_id, team, only) if row.get("session_status") != "reset"]
    for row in rows:
        tk.db.update("slack_user_sessions", {"is_active": 0, "session_status": "reset", "device_info": "{}", "location": "{}", "updated_at": _stamp(tk)}, {"id": row["id"]})
    return [row["session_id"] for row in rows]


def admin_users_session_reset(tk, user_id, team_id, mobile_only=False, web_only=False, desktop_only=False):
    """Reset every session of a user: it ends and its device and location data are wiped."""
    actor = _admin(tk, "admin.users.session.reset")
    target, team = _team_user(tk, actor, user_id, team_id, active=False)
    done = _reset_sessions(tk, target["id"], team, _only(mobile=mobile_only, web=web_only, desktop=desktop_only))
    if not done:
        raise _state("no_session", f"User {target['id']} has no session of that kind left to reset in workspace {team}.", field="user_id", id=target["id"])
    return _done(f"{len(done)} session(s) of user {target['id']} were reset.", user_id=target["id"], team_id=team, session_ids=done)


def admin_users_session_reset_bulk(tk, user_ids, team_id, mobile_only=False, web_only=False, desktop_only=False):
    """Reset the sessions of several users of one workspace. Users without a session to reset are named as skipped."""
    actor = _admin(tk, "admin.users.session.resetBulk")
    targets = [_team_user(tk, actor, user, team_id, active=False) for user in _ids(user_ids, "user_ids", maximum=100)]
    only, done, skipped = _only(mobile=mobile_only, web=web_only, desktop=desktop_only), {}, []
    for target, team in targets:
        sessions = _reset_sessions(tk, target["id"], team, only)
        if sessions:
            done[target["id"]] = sessions
        else:
            skipped.append(target["id"])
    if not done:
        raise _state("no_session", "None of the users has a session of that kind left to reset.", field="user_ids", skipped=skipped)
    return _done(f"The sessions of {len(done)} user(s) were reset.", reset=done, skipped=skipped, team_id=targets[0][1])


SESSION_SETTINGS = ("session_timeout", "session_duration", "session_idle_timeout", "session_remember_me", "session_require_reauthentication", "session_max_concurrent")


def admin_users_session_get_settings(tk, user_ids):
    """Session settings of users. Users nothing was set for are listed under no_settings_applied."""
    actor = _admin(tk, "admin.users.session.getSettings")
    found, none = [], []
    for user in _ids(user_ids, "user_ids", maximum=1000):
        target = _org_user(tk, actor, user, "user_ids")
        row = tk.db.one("SELECT * FROM slack_user_session_settings WHERE user_id = :u", {"u": target["id"]})
        if row is None:
            none.append(target["id"])
        else:
            found.append({"user_id": target["id"], "team_id": row.get("team_id"), **{key: (_b(row[key]) if key in ("session_remember_me", "session_require_reauthentication") and row.get(key) is not None else row.get(key)) for key in SESSION_SETTINGS}})
    return {"session_settings": found, "no_settings_applied": none}


def admin_users_session_set_settings(tk, user_id, team_id, session_timeout=None, session_duration=None, session_idle_timeout=None, session_remember_me=None, session_require_reauthentication=None, session_max_concurrent=None):
    """Store session settings for a user. Settings left out keep their value."""
    actor = _admin(tk, "admin.users.session.setSettings")
    target, team = _team_user(tk, actor, user_id, team_id)
    values: dict[str, Any] = {}
    for key, value, top in (("session_timeout", session_timeout, 1440), ("session_duration", session_duration, 1440), ("session_idle_timeout", session_idle_timeout, 1440), ("session_max_concurrent", session_max_concurrent, 10)):
        if value is not None:
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= top:
                raise _bad("invalid_arguments", f"{key} must be between 1 and {top}.", field=key, value=value)
            values[key] = value
    for key, value in (("session_remember_me", session_remember_me), ("session_require_reauthentication", session_require_reauthentication)):
        if value is not None:
            values[key] = 1 if value else 0
    if not values:
        raise _bad("invalid_arguments", "Give at least one session setting.", field="session_timeout")
    stamp = {"team_id": team, "updated_by": actor["id"], "updated_at": _stamp(tk)}
    if tk.db.exists("SELECT 1 FROM slack_user_session_settings WHERE user_id = :u", {"u": target["id"]}):
        tk.db.update("slack_user_session_settings", {**values, **stamp}, {"user_id": target["id"]})
    else:
        tk.db.insert("slack_user_session_settings", {"user_id": target["id"], **values, **stamp})
    return admin_users_session_get_settings(tk, [target["id"]])


def admin_users_session_clear_settings(tk, user_id, team_id):
    """Remove the session settings stored for a user."""
    actor = _admin(tk, "admin.users.session.clearSettings")
    target, team = _team_user(tk, actor, user_id, team_id, active=False)
    if not tk.db.exists("SELECT 1 FROM slack_user_session_settings WHERE user_id = :u", {"u": target["id"]}):
        raise _state("no_session_settings", f"No session settings are stored for user {target['id']}.", field="user_id", id=target["id"])
    tk.db.delete("slack_user_session_settings", {"user_id": target["id"]})
    return _done(f"The session settings of user {target['id']} were cleared.", user_id=target["id"], team_id=team)


def admin_users_unsupported_versions_export(tk, team_id, date=None, cursor=None, limit=100):
    """The stored records of users on unsupported client versions in a workspace; with a date, those last seen on or
    before that day. The records are returned directly, no file is written."""
    actor = _admin(tk, "admin.users.unsupportedVersions.export")
    team = _team(tk, actor, team_id)
    until = None
    if date not in (None, ""):
        if not isinstance(date, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date.strip()):
            raise _bad("invalid_arguments", "date must look like YYYY-MM-DD.", field="date", value=date)
        try:
            until = int(datetime.strptime(date.strip(), "%Y-%m-%d").replace(tzinfo=UTC).timestamp()) + 86400
        except ValueError:
            raise _bad("invalid_arguments", "date is not a day of the calendar.", field="date", value=date) from None
    records = []
    for row in tk.db.query("SELECT * FROM slack_user_unsupported_versions WHERE team_id = :t ORDER BY last_seen DESC, id", {"t": team}):
        seen = _to_epoch(row.get("last_seen")) or 0
        if until is None or seen < until:
            records.append({"user_id": row["user_id"], "team_id": row["team_id"], "client_version": row.get("client_version"), "platform": row.get("platform"), "status": row.get("status"), "last_seen": seen,
                            "recommended_version": row.get("recommended_version"), "security_risk": row.get("security_risk"), "update_required": _b(row.get("update_required")), "compliance_status": row.get("compliance_status")})
    return _listed("records", records, cursor, limit, team_id=team, date=date or None, total=len(records))


# ======================================================================================================
# Admin: workspaces
# ======================================================================================================
DISCOVERABILITY = ("open", "invite_only", "closed", "unlisted")


def _admin_team(tk, team_id: Any, what: str) -> tuple[dict[str, Any], dict[str, Any]]:
    actor = _admin(tk, what)
    if team_id in (None, ""):
        raise _bad("invalid_arguments", "team_id must not be empty.", field="team_id")
    return actor, _team_row(tk, _team(tk, actor, team_id))


def _settings_out(row: dict[str, Any]) -> dict[str, Any]:
    return {**_team_out(row), "default_channels": _j(row.get("default_channels"), []) or []}


def _save_team(tk, row: dict[str, Any], values: dict[str, Any]) -> dict[str, Any]:
    tk.db.update("slack_teams", {**values, "updated_at": _stamp(tk)}, {"id": row["id"]})
    return {"team": _settings_out(_team_row(tk, row["id"]))}


def admin_teams_create(tk, team_domain, team_name, team_description=None, team_discoverability=None):
    """admin.teams.create - a new, empty workspace in the organization."""
    actor = _admin(tk, "admin.teams.create")
    domain = (_text(team_domain, "team_domain", limit=21) or "").lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", domain):
        raise _bad("invalid_domain", "team_domain may hold lowercase letters, digits and hyphens (at most 21 characters).", field="team_domain", value=team_domain)
    if tk.db.exists("SELECT 1 FROM slack_teams WHERE LOWER(domain) = :d", {"d": domain}):
        raise _clash("domain_taken", f"The domain {domain!r} is in use.", field="team_domain", value=domain)
    name = _text(team_name, "team_name", limit=255)
    if tk.db.exists("SELECT 1 FROM slack_teams WHERE enterprise_id = :e AND LOWER(name) = :n", {"e": actor["ent"], "n": name.lower()}):
        raise _clash("name_taken", f"The organization has a workspace called {name!r} already.", field="team_name", value=name)
    team_id, now = _new_id(tk, "T", "slack_teams"), _stamp(tk)
    tk.db.insert("slack_teams", {"id": team_id, "name": name, "domain": domain, "description": _text(team_description, "team_description", required=False, limit=1000), "discoverability": _one_of(team_discoverability, DISCOVERABILITY, "team_discoverability", "closed"),
                                 "icon": "{}", "enterprise_id": actor["ent"], "enterprise_name": actor["team_row"].get("enterprise_name"), "is_verified": 0, "is_paid": 0, "date_created": now, "created_at": now, "updated_at": now, "default_channels": "[]"})
    return {"team": team_id, "name": name, "domain": domain}


def admin_teams_list(tk, cursor=None, limit=None):
    """admin.teams.list - the workspaces of the organization."""
    actor = _admin(tk, "admin.teams.list")
    teams = []
    for team in sorted(actor["teams"], key=lambda item: (str(_team_row(tk, item).get("name")), item)):
        row = _team_row(tk, team)
        primary = tk.db.one("SELECT id FROM slack_users WHERE team_id = :t AND is_primary_owner = 1 ORDER BY id", {"t": team})
        teams.append({"id": row["id"], "name": row.get("name"), "discoverability": row.get("discoverability"), "team_url": WORKSPACE_URL.format(domain=row.get("domain")), "primary_owner": {"user_id": primary["id"] if primary else None},
                      "member_count": tk.db.scalar("SELECT COUNT(*) FROM slack_users WHERE team_id = :t AND COALESCE(deleted, 0) = 0 AND COALESCE(is_deactivated, 0) = 0", {"t": team})})
    return _listed("teams", teams, cursor, limit)


def _flagged(tk, team_id: Any, what: str, where: str, key: str, cursor: Any, limit: Any) -> dict[str, Any]:
    actor, row = _admin_team(tk, team_id, what)
    users = [user["id"] for user in _org_rows(tk, actor, "slack_users", team=row["id"], where=where) if _active(user)]
    return _listed(key, users, cursor, limit)


def admin_teams_owners_list(tk, team_id, cursor=None, limit=None):
    """admin.teams.owners.list - active owners of a workspace."""
    return _flagged(tk, team_id, "admin.teams.owners.list", "is_owner = 1 OR is_primary_owner = 1", "owner_ids", cursor, limit)


def admin_teams_admins_list(tk, team_id, cursor=None, limit=None):
    """admin.teams.admins.list - active admins of a workspace (owners who are admins included)."""
    return _flagged(tk, team_id, "admin.teams.admins.list", "is_admin = 1", "admin_ids", cursor, limit)


def admin_teams_settings_info(tk, team_id):
    """admin.teams.settings.info."""
    _, row = _admin_team(tk, team_id, "admin.teams.settings.info")
    return {"team": _settings_out(row)}


def admin_teams_settings_set_default_channels(tk, team_id, channel_ids):
    """admin.teams.settings.setDefaultChannels - public channels connected to the workspace; the list replaces the old one."""
    actor, row = _admin_team(tk, team_id, "admin.teams.settings.setDefaultChannels")
    channels = []
    for channel in _ids(channel_ids, "channel_ids", maximum=100):
        found = _admin_chan(tk, actor, channel, "channel_ids", own=False, kinds=("public_channel", "private_channel"))
        if _kind(found) != "public_channel" or row["id"] not in _channel_teams(actor, found):
            raise _bad("invalid_channel", f"{found['name']} is not a public channel of workspace {row['id']}.", field="channel_ids", id=found["id"])
        if _b(found.get("is_archived")):
            raise _state("is_archived", f"Channel {found['name']} is archived.", field="channel_ids", id=found["id"])
        channels.append(found["id"])
    return _save_team(tk, row, {"default_channels": _dump(channels)})


def admin_teams_settings_set_description(tk, team_id, description):
    """admin.teams.settings.setDescription."""
    _, row = _admin_team(tk, team_id, "admin.teams.settings.setDescription")
    return _save_team(tk, row, {"description": _text(description, "description", limit=1000)})


def admin_teams_settings_set_discoverability(tk, team_id, discoverability):
    """admin.teams.settings.setDiscoverability - open, invite_only, closed or unlisted."""
    _, row = _admin_team(tk, team_id, "admin.teams.settings.setDiscoverability")
    return _save_team(tk, row, {"discoverability": _one_of(discoverability, DISCOVERABILITY, "discoverability")})


def admin_teams_settings_set_icon(tk, team_id, image_url):
    """admin.teams.settings.setIcon - the address is stored as the icon; the picture itself is not fetched."""
    _, row = _admin_team(tk, team_id, "admin.teams.settings.setIcon")
    return _save_team(tk, row, {"icon": _dump({"image_original": _url(image_url, "image_url"), "image_default": False})})


def admin_teams_settings_set_name(tk, team_id, name):
    """admin.teams.settings.setName."""
    actor, row = _admin_team(tk, team_id, "admin.teams.settings.setName")
    name = _text(name, "name", limit=255)
    if tk.db.exists("SELECT 1 FROM slack_teams WHERE enterprise_id = :e AND LOWER(name) = :n AND id != :id", {"e": actor["ent"], "n": name.lower(), "id": row["id"]}):
        raise _clash("name_taken", f"The organization has a workspace called {name!r} already.", field="name", value=name)
    return _save_team(tk, row, {"name": name})


# ======================================================================================================
# Admin: user groups, roles, invite requests
# ======================================================================================================
def _group_arg(tk, actor: dict[str, Any], usergroup_id: Any) -> dict[str, Any]:
    try:
        return _group(tk, actor, usergroup_id)
    except ToolError:
        raise _missing("usergroup_not_found", f"No user group {usergroup_id!r} in your organization.", field="usergroup_id", id=usergroup_id) from None


def admin_usergroups_add_channels(tk, usergroup_id, channel_ids, team_id=None):
    """admin.usergroups.addChannels - more default channels for a user group."""
    actor = _admin(tk, "admin.usergroups.addChannels")
    group = _group_arg(tk, actor, usergroup_id)
    team = _team(tk, actor, team_id) if team_id not in (None, "") else group["team_id"]
    rows = [_admin_chan(tk, actor, channel, "channel_ids", own=False) for channel in _ids(channel_ids, "channel_ids", maximum=100)]
    for row in rows:
        if tk.db.exists("SELECT 1 FROM slack_usergroup_channels WHERE usergroup_id = :g AND channel_id = :c AND is_default = 1", {"g": group["id"], "c": row["id"]}):
            raise _clash("channel_already_linked", f"{row['name']} is a default channel of user group {group['id']} already.", field="channel_ids", id=row["id"])
    now = _stamp(tk)
    for row in rows:
        tk.db.execute("DELETE FROM slack_usergroup_channels WHERE usergroup_id = :g AND channel_id = :c", {"g": group["id"], "c": row["id"]})
        tk.db.insert("slack_usergroup_channels", {"id": _new_id(tk, "I", "slack_usergroup_channels", length=12), "usergroup_id": group["id"], "channel_id": row["id"], "team_id": team, "is_default": 1, "added_by": actor["id"],
                                                  "added_at": now, "created_at": now, "updated_at": now})
    return _done(f"{len(rows)} default channel(s) were added to user group {group['id']}.", usergroup_id=group["id"], channel_ids=[row["id"] for row in rows], team_id=team)


def admin_usergroups_list_channels(tk, usergroup_id, include_num_members=None, team_id=None):
    """admin.usergroups.listChannels - the channels linked to a user group (default and additional ones)."""
    actor = _admin(tk, "admin.usergroups.listChannels")
    group = _group_arg(tk, actor, usergroup_id)
    team = _team(tk, actor, team_id) if team_id not in (None, "") else None
    channels = []
    for link in tk.db.query("SELECT * FROM slack_usergroup_channels WHERE usergroup_id = :g ORDER BY channel_id", {"g": group["id"]}):
        row = _reach(tk, actor).get(link["channel_id"])
        if row is None or not row["_org"] or (team and link.get("team_id") != team):
            continue
        item = {"id": row["id"], "name": row.get("name"), "team_id": link.get("team_id"), "is_default": _b(link.get("is_default")), "is_private": _kind(row) == "private_channel"}
        if include_num_members:
            item["num_members"] = len(_members(tk, row["id"]))
        channels.append(item)
    return {"channels": channels}


def admin_usergroups_remove_channels(tk, usergroup_id, channel_ids):
    """admin.usergroups.removeChannels - every channel named must be a default channel of the group."""
    actor = _admin(tk, "admin.usergroups.removeChannels")
    group = _group_arg(tk, actor, usergroup_id)
    channels = _ids(channel_ids, "channel_ids", maximum=100)
    for channel in channels:
        if not tk.db.exists("SELECT 1 FROM slack_usergroup_channels WHERE usergroup_id = :g AND channel_id = :c AND is_default = 1", {"g": group["id"], "c": channel}):
            raise _state("channel_not_linked", f"{channel} is not a default channel of user group {group['id']}.", field="channel_ids", id=channel)
    for channel in channels:
        tk.db.execute("DELETE FROM slack_usergroup_channels WHERE usergroup_id = :g AND channel_id = :c AND is_default = 1", {"g": group["id"], "c": channel})
    return _done(f"{len(channels)} default channel(s) were removed from user group {group['id']}.", usergroup_id=group["id"], channel_ids=channels)


def admin_usergroups_add_teams(tk, usergroup_id, team_ids, auto_provision=None):
    """admin.usergroups.addTeams - the user group becomes available in more workspaces of the organization."""
    actor = _admin(tk, "admin.usergroups.addTeams")
    group = _group_arg(tk, actor, usergroup_id)
    teams = [_team(tk, actor, team, "team_ids") for team in _ids(team_ids, "team_ids", maximum=100)]
    for team in teams:
        if team == group["team_id"] or tk.db.exists("SELECT 1 FROM slack_usergroup_teams WHERE usergroup_id = :g AND team_id = :t", {"g": group["id"], "t": team}):
            raise _clash("team_already_linked", f"User group {group['id']} is available in workspace {team} already.", field="team_ids", id=team)
    now = _stamp(tk)
    for team in teams:
        tk.db.insert("slack_usergroup_teams", {"id": _new_id(tk, "I", "slack_usergroup_teams", length=12), "usergroup_id": group["id"], "team_id": team, "enterprise_id": actor["ent"], "auto_provisioned": 1 if auto_provision else 0,
                                               "added_by": actor["id"], "added_at": now, "created_at": now, "updated_at": now})
    return _done(f"User group {group['id']} is now available in {len(teams)} more workspace(s).", usergroup_id=group["id"], team_ids=teams, auto_provision=bool(auto_provision))


def _role_entity(tk, actor: dict[str, Any], entity: str) -> str:
    """What a role is assigned for: a workspace of the organization, the organization, or one of its channels."""
    if entity in actor["teams"]:
        return "team"
    if entity == actor["ent"]:
        return "enterprise"
    row = _reach(tk, actor).get(entity)
    if row is not None and row["_org"]:
        return "channel"
    raise _missing("entity_not_found", f"{entity!r} is no workspace or channel of your organization, nor the organization itself.", field="entity_ids", id=entity)


def _role(tk, role_id: Any) -> dict[str, Any]:
    row = tk.db.one("SELECT * FROM slack_roles WHERE id = :id", {"id": role_id}) if isinstance(role_id, str) else None
    if row is None:
        raise _missing("invalid_role_id", f"No role {role_id!r}.", field="role_id", id=role_id)
    return row


def admin_roles_add_assignments(tk, entity_ids, role_id, user_ids):
    """admin.roles.addAssignments - give users a role for workspaces, channels or the organization. An inactive role
    cannot be assigned; a pair of user and entity that has the role already is refused."""
    actor = _admin(tk, "admin.roles.addAssignments")
    role = _role(tk, role_id)
    if not _b(role.get("is_active")):
        raise _state("role_inactive", f"Role {role['id']} ({role.get('name')}) is not active.", field="role_id", id=role["id"])
    entities = [(entity, _role_entity(tk, actor, entity)) for entity in _ids(entity_ids, "entity_ids", maximum=100)]
    users = [_org_user(tk, actor, user, "user_ids", active=True)["id"] for user in _ids(user_ids, "user_ids", maximum=100)]
    pairs = [(entity, kind, user) for entity, kind in entities for user in users]
    for entity, _, user in pairs:
        if tk.db.exists("SELECT 1 FROM slack_role_assignments WHERE role_id = :r AND entity_id = :e AND user_id = :u AND is_active = 1", {"r": role["id"], "e": entity, "u": user}):
            raise _clash("already_assigned", f"User {user} has role {role['id']} for {entity} already.", field="user_ids", id=user, entity_id=entity)
    now = _stamp(tk)
    for entity, kind, user in pairs:
        old = tk.db.one("SELECT id FROM slack_role_assignments WHERE role_id = :r AND entity_id = :e AND user_id = :u ORDER BY id", {"r": role["id"], "e": entity, "u": user})
        if old:
            tk.db.update("slack_role_assignments", {"is_active": 1, "assigned_by": actor["id"], "date_create": str(_epoch(tk)), "updated_at": now}, {"id": old["id"]})
        else:
            tk.db.insert("slack_role_assignments", {"id": _new_id(tk, "I", "slack_role_assignments", length=12), "role_id": role["id"], "entity_id": entity, "entity_type": kind, "user_id": user, "assigned_by": actor["id"],
                                                    "date_create": str(_epoch(tk)), "is_active": 1, "created_at": now, "updated_at": now, "cursor": int(tk.db.scalar("SELECT COALESCE(MAX(cursor), 0) FROM slack_role_assignments") or 0) + 1})
    return _done(f"Role {role['id']} was assigned in {len(pairs)} case(s).", role_id=role["id"], entity_ids=[entity for entity, _ in entities], user_ids=users)


def admin_roles_list_assignments(tk, cursor=None, entity_ids=None, limit=None, role_ids=None, sort_dir=None):
    """admin.roles.listAssignments - the active role assignments in the organization, newest first by default."""
    actor = _admin(tk, "admin.roles.listAssignments")
    entities = [entity for entity in _ids(entity_ids, "entity_ids", required=False) if _role_entity(tk, actor, entity)]
    roles = [_role(tk, role)["id"] for role in _ids(role_ids, "role_ids", required=False)]
    down = _one_of(sort_dir, ("asc", "desc"), "sort_dir", "desc") == "desc"
    reach, found = _reach(tk, actor), []
    for row in tk.db.query("SELECT * FROM slack_role_assignments WHERE is_active = 1 ORDER BY id"):
        entity = row["entity_id"]
        inside = entity in actor["teams"] or entity == actor["ent"] or (entity in reach and reach[entity]["_org"])
        if inside and (not entities or entity in entities) and (not roles or row["role_id"] in roles):
            found.append({"role_id": row["role_id"], "entity_id": entity, "entity_type": row.get("entity_type"), "user_id": row["user_id"], "date_create": _to_epoch(row.get("date_create")) or 0})
    found.sort(key=lambda item: (item["date_create"], item["role_id"], item["entity_id"], item["user_id"]), reverse=down)
    return _listed("role_assignments", found, cursor, limit)


def admin_roles_remove_assignments(tk, entity_ids, role_id, user_ids):
    """admin.roles.removeAssignments - every pair of user and entity named must have the role."""
    actor = _admin(tk, "admin.roles.removeAssignments")
    role = _role(tk, role_id)
    entities = [entity for entity in _ids(entity_ids, "entity_ids", maximum=100) if _role_entity(tk, actor, entity)]
    users = _ids(user_ids, "user_ids", maximum=100)
    rows = []
    for entity in entities:
        for user in users:
            row = tk.db.one("SELECT id FROM slack_role_assignments WHERE role_id = :r AND entity_id = :e AND user_id = :u AND is_active = 1", {"r": role["id"], "e": entity, "u": user})
            if row is None:
                raise _state("not_assigned", f"User {user} does not have role {role['id']} for {entity}.", field="user_ids", id=user, entity_id=entity)
            rows.append(row["id"])
    for row_id in rows:
        tk.db.update("slack_role_assignments", {"is_active": 0, "updated_at": _stamp(tk)}, {"id": row_id})
    return _done(f"Role {role['id']} was taken away in {len(rows)} case(s).", role_id=role["id"], entity_ids=entities, user_ids=users)


def _request_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    """An invite request. The e-mail address of the person is not shown; the request is known by its id and name."""
    return {"id": row["id"], "team_id": row.get("team_id"), "first_name": row.get("first_name"), "last_name": row.get("last_name"), "message": row.get("message"), "status": row.get("status"),
            "date_created": _to_epoch(row.get("requested_at")), "date_processed": _to_epoch(row.get("processed_at")) if row.get("status") != "pending" else None, "processed_by": row.get("processed_by") if row.get("status") != "pending" else None,
            "requester_ids": [item.strip() for item in str(row.get("requester_ids") or "").split(",") if item.strip()],
            "channel_ids": [item["channel_id"] for item in tk.db.query("SELECT channel_id FROM slack_invite_request_channels WHERE invite_request_id = :r ORDER BY channel_id", {"r": row["id"]})]}


def _requests(tk, status: str, what: str, key: str, cursor: Any, limit: Any, team_id: Any) -> dict[str, Any]:
    actor = _admin(tk, what)
    team = _team(tk, actor, team_id) if team_id not in (None, "") else None
    items = []
    for row in _org_rows(tk, actor, "slack_invite_requests", where="status = :s", params={"s": status}, team=team, order="db_created_at DESC, id"):
        item = _request_out(tk, row)
        if status == "approved":
            invite = tk.db.one("SELECT id, status, inviter_id, date_created FROM slack_invites WHERE invite_request_id = :r ORDER BY id", {"r": row["id"]})
            item["invite"] = {"id": invite["id"], "status": invite.get("status"), "inviter_id": invite.get("inviter_id"), "date_created": _to_epoch(invite.get("date_created"))} if invite else None
        items.append(item)
    return _listed(key, items, cursor, limit)


def admin_invite_requests_list(tk, cursor=None, limit=None, team_id=None):
    """admin.inviteRequests.list - the waiting requests of one workspace, or of all workspaces of the organization."""
    return _requests(tk, "pending", "admin.inviteRequests.list", "invite_requests", cursor, limit, team_id)


def admin_invite_requests_approved_list(tk, cursor=None, limit=None, team_id=None):
    """admin.inviteRequests.approved.list - with the invitation that followed, where one is on record."""
    return _requests(tk, "approved", "admin.inviteRequests.approved.list", "approved_requests", cursor, limit, team_id)


def admin_invite_requests_denied_list(tk, cursor=None, limit=None, team_id=None):
    """admin.inviteRequests.denied.list."""
    return _requests(tk, "denied", "admin.inviteRequests.denied.list", "denied_requests", cursor, limit, team_id)


def _waiting_request(tk, actor: dict[str, Any], invite_request_id: Any, team_id: Any) -> dict[str, Any]:
    row = _org_row(tk, actor, "slack_invite_requests", invite_request_id, "invite_request_not_found", "invite request", field="invite_request_id")
    if team_id not in (None, "") and _team(tk, actor, team_id) != row["team_id"]:
        raise _missing("invite_request_not_found", f"Invite request {row['id']} was not made in workspace {team_id}.", field="invite_request_id", id=row["id"])
    if row.get("status") != "pending":
        raise _state("already_processed", f"Invite request {row['id']} was {row.get('status')} already.", field="invite_request_id", id=row["id"], status=row.get("status"))
    return row


def admin_invite_requests_approve(tk, invite_request_id, team_id=None):
    """admin.inviteRequests.approve - the request is approved and an invitation is recorded; no e-mail is sent."""
    actor = _admin(tk, "admin.inviteRequests.approve")
    row = _waiting_request(tk, actor, invite_request_id, team_id)
    now = _epoch(tk)
    tk.db.update("slack_invite_requests", {"status": "approved", "processed_at": str(now), "processed_by": actor["id"], "invite_sent": 1, "invite_sent_at": str(now), "db_updated_at": _stamp(tk)}, {"id": row["id"]})
    invite_id = _new_id(tk, "I", "slack_invites", length=12)
    tk.db.insert("slack_invites", {"id": invite_id, "team_id": row["team_id"], "enterprise_id": actor["ent"], "email": row.get("email"), "inviter_id": actor["id"], "invite_request_id": row["id"], "status": "pending",
                                   "date_created": str(now), "date_expires": str(now + 30 * 86400), "is_restricted": 0, "is_ultra_restricted": 0, "is_domain_matched": 0,
                                   "real_name": " ".join(part for part in (row.get("first_name"), row.get("last_name")) if part) or None, "is_bouncing": 0, "db_created_at": _stamp(tk), "db_updated_at": _stamp(tk)})
    for link in tk.db.query("SELECT channel_id FROM slack_invite_request_channels WHERE invite_request_id = :r ORDER BY channel_id", {"r": row["id"]}):
        tk.db.insert("slack_invite_channels", {"id": _new_id(tk, "I", "slack_invite_channels", length=12), "invite_id": invite_id, "channel_id": link["channel_id"], "created_at": _stamp(tk)})
    return {"invite_request": _request_out(tk, tk.db.one("SELECT * FROM slack_invite_requests WHERE id = :id", {"id": row["id"]})), "invite_id": invite_id, "message": f"Invite request {row['id']} is approved; invitation {invite_id} is recorded.", "delivery": NOT_SENT}


def admin_invite_requests_deny(tk, invite_request_id, team_id=None):
    """admin.inviteRequests.deny."""
    actor = _admin(tk, "admin.inviteRequests.deny")
    row = _waiting_request(tk, actor, invite_request_id, team_id)
    tk.db.update("slack_invite_requests", {"status": "denied", "processed_at": str(_epoch(tk)), "processed_by": actor["id"], "db_updated_at": _stamp(tk)}, {"id": row["id"]})
    return {"invite_request": _request_out(tk, tk.db.one("SELECT * FROM slack_invite_requests WHERE id = :id", {"id": row["id"]})), "message": f"Invite request {row['id']} is denied.", "delivery": NOT_SENT}


# ======================================================================================================
# Admin: emoji
# ======================================================================================================
_EMOJI_NAME = re.compile(r"^[a-z0-9][a-z0-9_+'-]{0,99}$")


def _emoji_name(value: Any, field: str = "name", *, new: bool = True) -> str:
    """An emoji name without its colons; a new name must have the form Slack asks for."""
    name = (_text(value, field, limit=102) or "").strip().strip(":")
    if new and not _EMOJI_NAME.match(name):
        raise _bad("invalid_name", f"{field} may hold lowercase letters, digits, underscores, hyphens, plus signs and apostrophes.", field=field, value=value)
    return name


def _emoji(tk, actor: dict[str, Any], name: str) -> tuple[str, dict[str, Any]] | None:
    """A custom emoji of the organization by name: ("emoji", row) or ("alias", row)."""
    clause, params = _in_teams(actor)
    row = tk.db.one(f"SELECT * FROM slack_emojis WHERE name = :n AND {clause} ORDER BY id", {"n": name, **params})
    if row is not None:
        return "emoji", row
    row = tk.db.one(f"SELECT * FROM slack_emoji_aliases WHERE alias_name = :n AND {clause} ORDER BY id", {"n": name, **params})
    return ("alias", row) if row is not None else None


def _emoji_free(tk, actor: dict[str, Any], name: str, field: str = "name") -> None:
    if _emoji(tk, actor, name) is not None:
        raise _clash("emoji_name_taken", f"The organization has a custom emoji or alias called :{name}: already.", field=field, value=name)


def admin_emoji_add(tk, name, url):
    """admin.emoji.add - a custom emoji for the organization; the picture is not fetched, its address is stored."""
    actor = _admin(tk, "admin.emoji.add")
    name = _emoji_name(name)
    _emoji_free(tk, actor, name)
    now = _stamp(tk)
    tk.db.insert("slack_emojis", {"id": _new_id(tk, "I", "slack_emojis", length=12), "name": name, "url": _url(url, "url"), "team_id": actor["team"], "enterprise_id": actor["ent"], "is_alias": 0,
                                  "created_by": actor["id"], "created_at": now, "updated_at": now})
    return _done(f"Emoji :{name}: was added.", name=name, url=url)


def admin_emoji_add_alias(tk, name, alias_for):
    """admin.emoji.addAlias - another name for a custom emoji of the organization or for a standard emoji."""
    actor = _admin(tk, "admin.emoji.addAlias")
    name, target = _emoji_name(name), _emoji_name(alias_for, "alias_for", new=False)
    _emoji_free(tk, actor, name)
    found = _emoji(tk, actor, target)
    standard = any(target in (_j(row.get("emoji_names"), []) or []) for row in tk.db.query("SELECT emoji_names FROM slack_emoji_categories"))
    if (found is None or found[0] == "alias") and not standard:
        raise _missing("emoji_not_found", f"No emoji :{target}: to make an alias for" + (" (it is an alias itself)." if found else "."), field="alias_for", id=target)
    now = _stamp(tk)
    tk.db.insert("slack_emoji_aliases", {"id": _new_id(tk, "I", "slack_emoji_aliases", length=12), "alias_name": name, "original_name": target, "team_id": actor["team"], "enterprise_id": actor["ent"],
                                         "created_by": actor["id"], "created_at": now, "updated_at": now})
    return _done(f":{name}: is now an alias for :{target}:.", name=name, alias_for=target)


def admin_emoji_list(tk, cursor=None, limit=100):
    """admin.emoji.list - the custom emoji and aliases of the organization, by name."""
    actor = _admin(tk, "admin.emoji.list")
    items: dict[str, dict[str, Any]] = {}
    for row in _org_rows(tk, actor, "slack_emojis", order="name, id"):
        items.setdefault(row["name"], {"name": row["name"], "url": f"alias:{row.get('alias_for')}" if _b(row.get("is_alias")) else row.get("url"), "is_alias": _b(row.get("is_alias")),
                                       "alias_for": row.get("alias_for") if _b(row.get("is_alias")) else None, "team_id": row.get("team_id"), "uploaded_by": row.get("created_by"), "date_created": _to_epoch(row.get("created_at"))})
    for row in _org_rows(tk, actor, "slack_emoji_aliases", order="alias_name, id"):
        items.setdefault(row["alias_name"], {"name": row["alias_name"], "url": f"alias:{row.get('original_name')}", "is_alias": True, "alias_for": row.get("original_name"), "team_id": row.get("team_id"),
                                             "uploaded_by": row.get("created_by"), "date_created": _to_epoch(row.get("created_at"))})
    return _listed("emoji", [items[name] for name in sorted(items)], cursor, limit, total=len(items))


def admin_emoji_remove(tk, name):
    """admin.emoji.remove - a custom emoji goes together with the aliases that point to it."""
    actor = _admin(tk, "admin.emoji.remove")
    name = _emoji_name(name, new=False)
    found = _emoji(tk, actor, name)
    if found is None:
        raise _missing("emoji_not_found", f"The organization has no custom emoji :{name}:.", field="name", id=name)
    clause, params = _in_teams(actor)
    aliases = []
    if found[0] == "emoji":
        aliases = [row["alias_name"] for row in tk.db.query(f"SELECT alias_name FROM slack_emoji_aliases WHERE original_name = :n AND {clause} ORDER BY alias_name", {"n": name, **params})]
        tk.db.execute(f"DELETE FROM slack_emoji_aliases WHERE original_name = :n AND {clause}", {"n": name, **params})
        tk.db.execute(f"DELETE FROM slack_emojis WHERE name = :n AND {clause}", {"n": name, **params})
    else:
        tk.db.delete("slack_emoji_aliases", {"id": found[1]["id"]})
    return _done(f"Emoji :{name}: was removed" + (f" with {len(aliases)} alias(es)." if aliases else "."), name=name, removed_aliases=aliases)


def admin_emoji_rename(tk, name, new_name):
    """admin.emoji.rename - aliases follow the new name."""
    actor = _admin(tk, "admin.emoji.rename")
    name, fresh = _emoji_name(name, new=False), _emoji_name(new_name, "new_name")
    found = _emoji(tk, actor, name)
    if found is None:
        raise _missing("emoji_not_found", f"The organization has no custom emoji :{name}:.", field="name", id=name)
    _emoji_free(tk, actor, fresh, "new_name")
    clause, params = _in_teams(actor)
    if found[0] == "emoji":
        tk.db.execute(f"UPDATE slack_emojis SET name = :f, updated_at = :now WHERE name = :n AND {clause}", {"f": fresh, "n": name, "now": _stamp(tk), **params})
        tk.db.execute(f"UPDATE slack_emoji_aliases SET original_name = :f, updated_at = :now WHERE original_name = :n AND {clause}", {"f": fresh, "n": name, "now": _stamp(tk), **params})
    else:
        tk.db.update("slack_emoji_aliases", {"alias_name": fresh, "updated_at": _stamp(tk)}, {"id": found[1]["id"]})
    return _done(f"Emoji :{name}: is called :{fresh}: now.", name=fresh, old_name=name)


# ======================================================================================================
# Admin: information barriers, authentication policy, anomaly allow list
# ======================================================================================================
SUBJECTS = ("im", "mpim", "call")


def _barrier_out(row: dict[str, Any]) -> dict[str, Any]:
    names = _j(row.get("barriered_from_usergroup_names"), []) or []
    others = [item for item in (_j(row.get("barriered_from_usergroup_ids"), []) or []) if isinstance(item, str)]
    subjects = _j(row.get("restricted_subjects"), []) or []
    return {"id": row["barrier_id"], "enterprise_id": row.get("enterprise_id"), "primary_usergroup": {"id": row.get("primary_usergroup_id"), "name": row.get("primary_usergroup_name")},
            "barriered_from_usergroups": [{"id": group, "name": names[index] if index < len(names) else None} for index, group in enumerate(others)],
            "restricted_subjects": subjects if isinstance(subjects, list) else [], "enabled": _b(row.get("enabled")), "date_update": _to_epoch(row.get("date_update"))}


def _barrier(tk, actor: dict[str, Any], barrier_id: Any) -> dict[str, Any]:
    row = tk.db.one("SELECT * FROM slack_barriers WHERE (barrier_id = :b OR id = :b) AND enterprise_id = :e ORDER BY id", {"b": barrier_id, "e": actor["ent"]}) if isinstance(barrier_id, str) else None
    if row is None:
        raise _missing("barrier_not_found", f"Your organization has no information barrier {barrier_id!r}.", field="barrier_id", id=barrier_id)
    return row


def _barrier_group(tk, actor: dict[str, Any], group_id: Any, field: str) -> dict[str, Any]:
    try:
        return _group(tk, actor, group_id)
    except ToolError:
        raise _missing("usergroup_not_found", f"No user group {group_id!r} in your organization; a barrier is made between user groups.", field=field, id=group_id) from None


def _no_barrier(tk, users: list[str], subject: str) -> None:
    """Refuse when an enabled information barrier keeps two of these users apart for im, mpim or call."""
    members: dict[str, set[str]] = {}

    def of(group: Any) -> set[str]:
        if group not in members:
            row = tk.db.one("SELECT user_ids FROM slack_user_groups WHERE id = :id", {"id": group})
            members[group] = {user for user in (_j(row.get("user_ids"), []) or []) if isinstance(user, str)} if row else set()
        return members[group]

    for row in tk.db.query("SELECT * FROM slack_barriers WHERE enabled = 1 ORDER BY barrier_id"):
        subjects = _j(row.get("restricted_subjects"), [])
        if not isinstance(subjects, list) or subject not in subjects:
            continue
        primary = of(row.get("primary_usergroup_id")) & set(users)
        others = set().union(*[of(group) for group in (_j(row.get("barriered_from_usergroup_ids"), []) or [])]) & set(users) if row.get("barriered_from_usergroup_ids") else set()
        apart = sorted((first, second) for first in primary for second in others if first != second)
        if apart:
            raise _denied("restricted_action", f"Information barrier {row['barrier_id']} keeps {apart[0][0]} and {apart[0][1]} apart ({subject}).", barrier_id=row["barrier_id"], users=list(apart[0]), subject=subject)


def _barrier_values(tk, actor: dict[str, Any], primary_usergroup_id: Any, barriered_from_usergroup_ids: Any, restricted_subjects: Any, but: str = "") -> dict[str, Any]:
    primary = _barrier_group(tk, actor, primary_usergroup_id, "primary_usergroup_id")
    others = [_barrier_group(tk, actor, group, "barriered_from_usergroup_ids") for group in _ids(barriered_from_usergroup_ids, "barriered_from_usergroup_ids", maximum=50)]
    if primary["id"] in [group["id"] for group in others]:
        raise _bad("invalid_arguments", "A user group cannot be barriered from itself.", field="barriered_from_usergroup_ids", id=primary["id"])
    subjects = sorted({_one_of(subject, SUBJECTS, "restricted_subjects") for subject in _ids(restricted_subjects, "restricted_subjects")})
    if subjects != sorted(SUBJECTS):
        raise _bad("invalid_restricted_subjects", "restricted_subjects must hold im, mpim and call (all three).", field="restricted_subjects", value=restricted_subjects)
    if tk.db.exists("SELECT 1 FROM slack_barriers WHERE enterprise_id = :e AND primary_usergroup_id = :p AND barrier_id != :but", {"e": actor["ent"], "p": primary["id"], "but": but}):
        raise _clash("barrier_already_exists", f"User group {primary['id']} is the primary group of another barrier already.", field="primary_usergroup_id", id=primary["id"])
    return {"primary_usergroup_id": primary["id"], "primary_usergroup_name": primary.get("name"), "barriered_from_usergroup_ids": _dump([group["id"] for group in others]),
            "barriered_from_usergroup_names": _dump([group.get("name") for group in others]), "restricted_subjects": _dump(["im", "mpim", "call"]), "date_update": str(_epoch(tk)), "updated_at": _stamp(tk), "updated_by": actor["id"]}


def admin_barriers_create(tk, barriered_from_usergroup_ids, primary_usergroup_id, restricted_subjects):
    """admin.barriers.create - members of the primary group and of the other groups can no longer open direct
    messages with each other or be put on the same call."""
    actor = _admin(tk, "admin.barriers.create")
    values = _barrier_values(tk, actor, primary_usergroup_id, barriered_from_usergroup_ids, restricted_subjects)
    barrier_id = _new_id(tk, "Ba", "slack_barriers", "barrier_id")
    tk.db.insert("slack_barriers", {"id": _new_id(tk, "I", "slack_barriers", length=12), "barrier_id": barrier_id, "enterprise_id": actor["ent"], "enabled": 1, "created_at": _stamp(tk), "created_by": actor["id"], **values})
    return {"barrier": _barrier_out(_barrier(tk, actor, barrier_id))}


def admin_barriers_list(tk, cursor=None, limit=100):
    """admin.barriers.list - the information barriers of the organization."""
    actor = _admin(tk, "admin.barriers.list")
    rows = tk.db.query("SELECT * FROM slack_barriers WHERE enterprise_id = :e ORDER BY barrier_id", {"e": actor["ent"]})
    return _listed("barriers", [_barrier_out(row) for row in rows], cursor, limit)


def admin_barriers_update(tk, barrier_id, barriered_from_usergroup_ids, primary_usergroup_id, restricted_subjects):
    """admin.barriers.update - the groups and subjects given replace the old ones."""
    actor = _admin(tk, "admin.barriers.update")
    row = _barrier(tk, actor, barrier_id)
    tk.db.update("slack_barriers", _barrier_values(tk, actor, primary_usergroup_id, barriered_from_usergroup_ids, restricted_subjects, row["barrier_id"]), {"id": row["id"]})
    return {"barrier": _barrier_out(_barrier(tk, actor, row["barrier_id"]))}


def admin_barriers_delete(tk, barrier_id):
    """admin.barriers.delete."""
    actor = _admin(tk, "admin.barriers.delete")
    row = _barrier(tk, actor, barrier_id)
    tk.db.delete("slack_barriers", {"id": row["id"]})
    return _done(f"Information barrier {row['barrier_id']} was deleted.", barrier_id=row["barrier_id"])


AUTH_POLICIES = ("email_password",)


def _auth_policy(tk, actor: dict[str, Any], policy_name: Any, entity_type: Any) -> dict[str, Any] | None:
    _one_of(policy_name, AUTH_POLICIES, "policy_name")
    _one_of(entity_type, ("USER",), "entity_type", "USER")
    return tk.db.one("SELECT * FROM slack_audit_policies WHERE policy_name = 'email_password' AND enterprise_id = :e ORDER BY id", {"e": actor["ent"]})


def _policy_users(row: dict[str, Any] | None) -> list[str]:
    found = (_j(row.get("target_entities"), {}) or {}) if row else {}
    return [user for user in (found.get("USER") or [] if isinstance(found, dict) else []) if isinstance(user, str)]


def _save_policy(tk, actor: dict[str, Any], row: dict[str, Any] | None, users: list[str]) -> None:
    now = _stamp(tk)
    if row is not None:
        tk.db.update("slack_audit_policies", {"target_entities": _dump({"USER": users}), "updated_at": now, "updated_by": actor["id"]}, {"id": row["id"]})
    else:
        tk.db.insert("slack_audit_policies", {"id": _new_id(tk, "I", "slack_audit_policies", length=12), "policy_name": "email_password", "policy_type": "authentication", "display_name": "Email and password sign-in",
                                              "description": "Users who may sign in with e-mail address and password.", "enabled": 1, "configuration": "{}", "rules": "{}", "enterprise_id": actor["ent"], "team_id": actor["team"],
                                              "target_entities": _dump({"USER": users}), "version": "1", "tags": "[]", "created_at": now, "updated_at": now, "created_by": actor["id"], "updated_by": actor["id"]})


def admin_auth_policy_get_entities(tk, policy_name="email_password", cursor=None, entity_type="USER", limit=1000):
    """admin.auth.policy.getEntities - the users assigned to the organization's email_password policy."""
    actor = _admin(tk, "admin.auth.policy.getEntities")
    users = _policy_users(_auth_policy(tk, actor, policy_name, entity_type))
    return _listed("entities", [{"entity_id": user, "entity_type": "USER", "date_added": None} for user in users], cursor, limit, default=1000, entity_total_count=len(users))


def admin_auth_policy_assign_entities(tk, entity_ids, entity_type="USER", policy_name="email_password"):
    """admin.auth.policy.assignEntities - users of the organization; one who is assigned already is refused. The
    assignment is on record; this environment has no sign-in that it could change."""
    actor = _admin(tk, "admin.auth.policy.assignEntities")
    row = _auth_policy(tk, actor, policy_name, entity_type)
    users, fresh = _policy_users(row), [_org_user(tk, actor, user, "entity_ids", active=True)["id"] for user in _ids(entity_ids, "entity_ids", maximum=1000)]
    for user in fresh:
        if user in users:
            raise _clash("already_assigned", f"User {user} is assigned to the email_password policy already.", field="entity_ids", id=user)
    _save_policy(tk, actor, row, users + fresh)
    return _done(f"{len(fresh)} user(s) were assigned to the email_password policy.", policy_name="email_password", entity_type="USER", entity_ids=fresh, entity_total_count=len(users) + len(fresh))


def admin_auth_policy_remove_entities(tk, entity_ids, entity_type="USER", policy_name="email_password"):
    """admin.auth.policy.removeEntities - every user named must be assigned to the policy."""
    actor = _admin(tk, "admin.auth.policy.removeEntities")
    row = _auth_policy(tk, actor, policy_name, entity_type)
    users, gone = _policy_users(row), _ids(entity_ids, "entity_ids", maximum=1000)
    for user in gone:
        if user not in users:
            raise _state("not_assigned", f"User {user} is not assigned to the email_password policy.", field="entity_ids", id=user)
    _save_policy(tk, actor, row, [user for user in users if user not in gone])
    return _done(f"{len(gone)} user(s) were removed from the email_password policy.", policy_name="email_password", entity_type="USER", entity_ids=gone, entity_total_count=len(users) - len(gone))


_CIDR = re.compile(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})/(\d{1,2})$")


def _allow_row(tk, actor: dict[str, Any]) -> dict[str, Any] | None:
    """The organization's allow list: the entry of the acting user's workspace, else the first one of the organization."""
    return tk.db.one("SELECT * FROM slack_audit_anomaly_allow WHERE enterprise_id = :e ORDER BY CASE WHEN team_id = :t THEN 0 ELSE 1 END, enabled DESC, id", {"e": actor["ent"], "t": actor["team"]})


def _allow_out(row: dict[str, Any] | None) -> dict[str, Any]:
    cidr, asns = (_j(row.get("trusted_cidr"), []) if row else []), (_j(row.get("trusted_asns"), []) if row else [])
    return {"trusted_cidr": cidr if isinstance(cidr, list) else [], "trusted_asns": asns if isinstance(asns, list) else []}


def admin_audit_anomaly_allow_get_item(tk):
    """The allow list of IP blocks and ASNs of the organization (kept with the acting user's workspace)."""
    actor = _admin(tk, "Reading the anomaly allow list")
    return _allow_out(_allow_row(tk, actor))


def admin_audit_anomaly_allow_update_item(tk, trusted_cidr, trusted_asns):
    """Replace the allow list of IP blocks (IPv4 CIDR) and ASNs of the organization."""
    actor = _admin(tk, "Changing the anomaly allow list")
    blocks = _ids(trusted_cidr, "trusted_cidr", required=False, maximum=500)
    for block in blocks:
        match = _CIDR.match(block)
        if not match or any(int(part) > 255 for part in match.groups()[:4]) or int(match.group(5)) > 32:
            raise _bad("invalid_cidr", f"{block!r} is not an IPv4 block in CIDR notation such as 203.0.113.0/24.", field="trusted_cidr", value=block)
    numbers = _json_arg(trusted_asns, "trusted_asns") if trusted_asns is not None else []
    for number in numbers:
        if isinstance(number, bool) or not isinstance(number, int) or not 1 <= number <= 4294967295:
            raise _bad("invalid_asn", f"{number!r} is not an Autonomous System Number.", field="trusted_asns", value=number)
    numbers = sorted(set(numbers))
    row, now = _allow_row(tk, actor), _stamp(tk)
    values = {"trusted_cidr": _dump(blocks), "trusted_asns": _dump(numbers), "updated_at": now, "last_modified_by": actor["id"]}
    if row is not None:
        tk.db.update("slack_audit_anomaly_allow", values, {"id": row["id"]})
    else:
        tk.db.insert("slack_audit_anomaly_allow", {"id": _new_id(tk, "I", "slack_audit_anomaly_allow", length=12), "enterprise_id": actor["ent"], "team_id": actor["team"], "enabled": 1, "created_at": now, **values})
    return _allow_out(_allow_row(tk, actor))


# ======================================================================================================
# Admin: apps
# ======================================================================================================
REQUEST_OPEN = ("pending", "active", "enabled")


def _app(tk, app_id: Any, field: str = "app_id") -> dict[str, Any]:
    row = tk.db.one("SELECT * FROM slack_apps WHERE id = :id", {"id": app_id}) if isinstance(app_id, str) else None
    if row is None:
        raise _missing("app_not_found", f"No app {app_id!r}.", field=field, id=app_id)
    return row


def _app_out(tk, row: dict[str, Any], *, scopes: bool = False) -> dict[str, Any]:
    result = {"id": row["id"], "name": row.get("name"), "description": row.get("description"), "help_url": row.get("help_url"), "privacy_policy_url": row.get("privacy_policy_url"), "app_homepage_url": row.get("app_homepage_url"),
              "app_directory_url": row.get("app_directory_url"), "is_app_directory_approved": _b(row.get("is_app_directory_approved")), "is_internal": _b(row.get("is_internal")), "additional_info": row.get("additional_info")}
    if scopes:
        result["scopes"] = [{"name": scope.get("name"), "description": scope.get("description"), "is_sensitive": _b(scope.get("is_sensitive")), "token_type": scope.get("token_type")}
                            for scope in tk.db.query("SELECT * FROM slack_app_scopes WHERE app_id = :a ORDER BY name, id", {"a": row["id"]})]
    return result


def _app_scope(tk, actor: dict[str, Any], enterprise_id: Any, team_id: Any, *, default_org: bool = True) -> str | None:
    """Where an app decision applies: a workspace (its id) or the whole organization (``None``)."""
    if enterprise_id not in (None, "") and team_id not in (None, ""):
        raise _bad("invalid_arguments", "Give either team_id or enterprise_id, not both.", field="team_id")
    if team_id not in (None, ""):
        return _team(tk, actor, team_id)
    _enterprise(tk, actor, enterprise_id)
    if enterprise_id in (None, "") and not default_org:
        raise _bad("invalid_arguments", "Give team_id or enterprise_id.", field="team_id")
    return None


def _resolution(tk, actor: dict[str, Any], table: str, app_id: str, team: str | None) -> dict[str, Any] | None:
    if team is None:
        return tk.db.one(f"SELECT * FROM {table} WHERE app_id = :a AND team_id IS NULL AND enterprise_id = :e ORDER BY id", {"a": app_id, "e": actor["ent"]})
    return tk.db.one(f"SELECT * FROM {table} WHERE app_id = :a AND team_id = :t ORDER BY id", {"a": app_id, "t": team})


def _app_request(tk, actor: dict[str, Any], request_id: Any) -> dict[str, Any]:
    row = _org_row(tk, actor, "slack_app_requests", request_id, "request_not_found", "app request", field="request_id")
    if row.get("status") not in REQUEST_OPEN:
        raise _state("request_not_open", f"App request {row['id']} is not open any more: its status is {row.get('status')}.", field="request_id", id=row["id"], status=row.get("status"))
    return row


def _resolve_app(tk, app_id, enterprise_id, request_id, team_id, approve: bool):
    actor = _admin(tk, "admin.apps.approve" if approve else "admin.apps.restrict")
    app = _app(tk, app_id)
    request = None
    if request_id not in (None, ""):
        request = _app_request(tk, actor, request_id)
        if request.get("app_id") != app["id"]:
            raise _bad("invalid_arguments", f"Request {request['id']} is for app {request.get('app_id')}, not {app['id']}.", field="request_id", id=request["id"])
        if team_id not in (None, "") and _team(tk, actor, team_id) != request["team_id"]:
            raise _bad("invalid_arguments", f"Request {request['id']} was made in workspace {request['team_id']}.", field="team_id", value=team_id)
        team = request["team_id"]
    else:
        team = _app_scope(tk, actor, enterprise_id, team_id)
    mine, other = ("slack_approved_apps", "slack_restricted_apps") if approve else ("slack_restricted_apps", "slack_approved_apps")
    word = "approved" if approve else "restricted"
    if _resolution(tk, actor, mine, app["id"], team) is not None:
        raise _clash(f"app_already_{word}", f"App {app['id']} ({app.get('name')}) is {word} {'in workspace ' + team if team else 'for the organization'} already.", field="app_id", id=app["id"])
    undone = _resolution(tk, actor, other, app["id"], team)
    if undone is not None:
        tk.db.delete(other, {"id": undone["id"]})
    now = _stamp(tk)
    tk.db.insert(mine, {"id": _new_id(tk, "I", mine, length=12), "app_id": app["id"], "enterprise_id": actor["ent"], "team_id": team, "date_updated": now, "last_resolved_by_actor_id": actor["id"],
                        "last_resolved_by_actor_type": "user", "created_at": now, "updated_at": now})
    if request is not None:
        tk.db.update("slack_app_requests", {"status": "approved" if approve else "denied", "date_updated": now}, {"id": request["id"]})
    return _done(f"App {app['id']} ({app.get('name')}) is {word} {'in workspace ' + team if team else 'for the whole organization'}.", app_id=app["id"], team_id=team, enterprise_id=actor["ent"] if team is None else None,
                 request_id=request["id"] if request else None, resolution=word, replaced_resolution=("restricted" if approve else "approved") if undone else None)


def admin_apps_approve(tk, app_id, enterprise_id=None, request_id=None, team_id=None):
    """admin.apps.approve - for a workspace, for the organization (the default), or by granting an open request."""
    return _resolve_app(tk, app_id, enterprise_id, request_id, team_id, True)


def admin_apps_restrict(tk, app_id, enterprise_id=None, request_id=None, team_id=None):
    """admin.apps.restrict - for a workspace, for the organization (the default), or by denying an open request."""
    return _resolve_app(tk, app_id, enterprise_id, request_id, team_id, False)


def admin_apps_clear_resolution(tk, app_id, enterprise_id=None, team_id=None):
    """admin.apps.clearResolution - take back the approval or restriction of an app for a workspace or the organization."""
    actor = _admin(tk, "admin.apps.clearResolution")
    app = _app(tk, app_id)
    team = _app_scope(tk, actor, enterprise_id, team_id)
    cleared = []
    for table, word in (("slack_approved_apps", "approved"), ("slack_restricted_apps", "restricted")):
        row = _resolution(tk, actor, table, app["id"], team)
        if row is not None:
            tk.db.delete(table, {"id": row["id"]})
            cleared.append(word)
    if not cleared:
        raise _state("no_resolution", f"App {app['id']} is neither approved nor restricted {'in workspace ' + team if team else 'for the organization as a whole'}.", field="app_id", id=app["id"])
    return _done(f"App {app['id']} ({app.get('name')}) is no longer {' or '.join(cleared)} {'in workspace ' + team if team else 'for the organization'}.", app_id=app["id"], team_id=team, cleared=cleared)


def admin_apps_uninstall(tk, app_id, enterprise_id=None, team_ids=None):
    """admin.apps.uninstall - an app is installed in a workspace where it is approved or has functions. Uninstalling
    removes the approval and disables its functions there; without team_ids, in every workspace of the organization."""
    actor = _admin(tk, "admin.apps.uninstall")
    app = _app(tk, app_id)
    teams = [_team(tk, actor, team, "team_ids") for team in _ids(team_ids, "team_ids", required=False, maximum=100)]
    if teams and enterprise_id not in (None, ""):
        raise _bad("invalid_arguments", "Give either team_ids or enterprise_id, not both.", field="team_ids")
    _enterprise(tk, actor, enterprise_id)
    done = []
    for team in teams or sorted(actor["teams"]):
        approval = _resolution(tk, actor, "slack_approved_apps", app["id"], team)
        functions = tk.db.query("SELECT id FROM slack_functions WHERE app_id = :a AND team_id = :t AND COALESCE(status, '') != 'uninstalled' ORDER BY id", {"a": app["id"], "t": team})
        if approval is None and not functions:
            if teams:
                raise _state("app_not_installed", f"App {app['id']} is not installed in workspace {team}.", field="team_ids", id=team)
            continue
        if approval is not None:
            tk.db.delete("slack_approved_apps", {"id": approval["id"]})
        for function in functions:
            tk.db.update("slack_functions", {"status": "uninstalled", "db_updated_at": _stamp(tk)}, {"id": function["id"]})
        done.append({"team_id": team, "approval_removed": approval is not None, "functions_disabled": [function["id"] for function in functions]})
    if not teams:
        whole = _resolution(tk, actor, "slack_approved_apps", app["id"], None)
        if whole is not None:
            tk.db.delete("slack_approved_apps", {"id": whole["id"]})
            done.append({"team_id": None, "approval_removed": True, "functions_disabled": []})
    if not done:
        raise _state("app_not_installed", f"App {app['id']} is not installed anywhere in the organization.", field="app_id", id=app["id"])
    return _done(f"App {app['id']} ({app.get('name')}) was uninstalled from {len(done)} place(s).", app_id=app["id"], uninstalled=done)


def _resolved_list(tk, table: str, key: str, what: str, certified, cursor, enterprise_id, limit, team_id):
    actor = _admin(tk, what)
    team = _app_scope(tk, actor, enterprise_id, team_id)
    items = []
    for row in tk.db.query(f"SELECT * FROM {table} ORDER BY date_updated DESC, id"):
        inside = row.get("team_id") == team if team else (row.get("team_id") in actor["teams"] or (row.get("team_id") is None and row.get("enterprise_id") == actor["ent"]))
        app = tk.db.one("SELECT * FROM slack_apps WHERE id = :id", {"id": row["app_id"]})
        if not inside or app is None or (certified is not None and _b(app.get("is_app_directory_approved")) != bool(certified)):
            continue
        items.append({"app": _app_out(tk, app, scopes=True), "team_id": row.get("team_id"), "enterprise_id": actor["ent"] if row.get("team_id") is None else None, "date_updated": _to_epoch(row.get("date_updated")),
                      "last_resolved_by": {"actor_id": row.get("last_resolved_by_actor_id"), "actor_type": row.get("last_resolved_by_actor_type")}})
    return _listed(key, items, cursor, limit)


def admin_apps_approved_list(tk, certified=None, cursor=None, enterprise_id=None, limit=None, team_id=None):
    """admin.apps.approved.list - for one workspace, or (without team_id) for all workspaces and the organization."""
    return _resolved_list(tk, "slack_approved_apps", "approved_apps", "admin.apps.approved.list", certified, cursor, enterprise_id, limit, team_id)


def admin_apps_restricted_list(tk, certified=None, cursor=None, enterprise_id=None, limit=None, team_id=None):
    """admin.apps.restricted.list - for one workspace, or (without team_id) for all workspaces and the organization."""
    return _resolved_list(tk, "slack_restricted_apps", "restricted_apps", "admin.apps.restricted.list", certified, cursor, enterprise_id, limit, team_id)


def admin_apps_requests_list(tk, certified=None, cursor=None, enterprise_id=None, limit=None, team_id=None):
    """admin.apps.requests.list - the open requests (pending, active or enabled) to install an app. The requester's e-mail address is not shown."""
    actor = _admin(tk, "admin.apps.requests.list")
    team = _app_scope(tk, actor, enterprise_id, team_id)
    items = []
    for row in _org_rows(tk, actor, "slack_app_requests", team=team, order="date_created DESC, id"):
        app = tk.db.one("SELECT * FROM slack_apps WHERE id = :id", {"id": row["app_id"]})
        if row.get("status") not in REQUEST_OPEN or app is None or (certified is not None and _b(app.get("is_app_directory_approved")) != bool(certified)):
            continue
        items.append({"id": row["id"], "status": row.get("status"), "app": _app_out(tk, app), "user": {"id": row.get("user_id"), "name": row.get("user_name")}, "team": {"id": row.get("team_id"), "name": row.get("team_name"), "domain": row.get("team_domain")},
                      "message": row.get("message"), "is_user_app_collaborator": _b(row.get("is_user_app_collaborator")), "date_created": _to_epoch(row.get("date_created"))})
    return _listed("app_requests", items, cursor, limit)


def admin_apps_requests_cancel(tk, request_id, enterprise_id=None, team_id=None):
    """admin.apps.requests.cancel - an open request of a workspace of the organization."""
    actor = _admin(tk, "admin.apps.requests.cancel")
    team = _app_scope(tk, actor, enterprise_id, team_id)
    row = _app_request(tk, actor, request_id)
    if team and row["team_id"] != team:
        raise _missing("request_not_found", f"App request {row['id']} was not made in workspace {team}.", field="request_id", id=row["id"])
    tk.db.update("slack_app_requests", {"status": "cancelled", "date_updated": _stamp(tk)}, {"id": row["id"]})
    return _done(f"App request {row['id']} was cancelled.", request_id=row["id"], app_id=row.get("app_id"), team_id=row["team_id"], status="cancelled")


def _config_out(row: dict[str, Any]) -> dict[str, Any]:
    """An app config. Addresses in the e-mail restrictions are counted, not shown."""
    split = lambda text: [part.strip() for part in str(text or "").split(",") if part.strip()]  # noqa: E731
    return {"app_id": row["app_id"], "workflow_auth_strategy": row.get("workflow_auth_strategy"), "rich_link_preview_type": row.get("rich_link_preview_type"),
            "domain_restrictions": {"urls": split(row.get("domain_restrictions_urls")), "emails_count": len(split(row.get("domain_restrictions_emails")))}}


def admin_apps_config_lookup(tk, app_ids=None, rich_link_preview_types=None):
    """admin.apps.config.lookup - the stored configs of the apps named (all without app_ids)."""
    _admin(tk, "admin.apps.config.lookup")
    apps = [_app(tk, app, "app_ids")["id"] for app in _ids(app_ids, "app_ids", required=False, maximum=100)]
    kinds = _ids(rich_link_preview_types, "rich_link_preview_types", required=False)
    rows = [row for row in tk.db.query("SELECT * FROM slack_app_configs ORDER BY app_id, id") if (not apps or row["app_id"] in apps) and (not kinds or row.get("rich_link_preview_type") in kinds)]
    return {"configs": [_config_out(row) for row in rows]}


def admin_apps_config_set(tk, app_id, domain_restrictions=None, workflow_auth_strategy=None, rich_link_preview_type=None):
    """admin.apps.config.set - values left out keep what is stored."""
    _admin(tk, "admin.apps.config.set")
    app = _app(tk, app_id)
    values: dict[str, Any] = {}
    if domain_restrictions is not None:
        rules = _json_arg(domain_restrictions, "domain_restrictions", dict)
        if set(rules) - {"urls", "emails"}:
            raise _bad("invalid_arguments", "domain_restrictions takes urls and emails.", field="domain_restrictions")
        urls, emails = _ids(rules.get("urls"), "domain_restrictions.urls", required=False), _ids(rules.get("emails"), "domain_restrictions.emails", required=False)
        for address in emails:
            if not _EMAIL.match(address):
                raise _bad("invalid_email", "domain_restrictions.emails must hold e-mail addresses.", field="domain_restrictions.emails")
        values.update(domain_restrictions_urls=", ".join(urls), domain_restrictions_emails=", ".join(emails))
    for key, value in (("workflow_auth_strategy", workflow_auth_strategy), ("rich_link_preview_type", rich_link_preview_type)):
        if value is not None:
            text = _text(value, key, limit=50) or ""
            if not re.fullmatch(r"[a-z][a-z0-9_]*", text):
                raise _bad("invalid_arguments", f"{key} is a lowercase word such as builder_choice or end_user_only.", field=key, value=value)
            values[key] = text
    if not values:
        raise _bad("invalid_arguments", "Give at least one of domain_restrictions, workflow_auth_strategy and rich_link_preview_type.", field="domain_restrictions")
    old, now = tk.db.one("SELECT id FROM slack_app_configs WHERE app_id = :a ORDER BY id", {"a": app["id"]}), _stamp(tk)
    if old is not None:
        tk.db.update("slack_app_configs", {**values, "updated_at": now}, {"id": old["id"]})
    else:
        tk.db.insert("slack_app_configs", {"id": _new_id(tk, "I", "slack_app_configs", length=12), "app_id": app["id"], **values, "created_at": now, "updated_at": now})
    return {"config": _config_out(tk.db.one("SELECT * FROM slack_app_configs WHERE app_id = :a ORDER BY id", {"a": app["id"]}))}


# ======================================================================================================
# Apps: external sign-in, datastores, connections
# ======================================================================================================
TOKEN_NOTE = "This environment keeps the record of an external sign-in, never the provider's token itself."


def apps_auth_external_get(tk, external_token_id, team_id=None, enterprise_id=None):
    """apps.auth.external.get - the record of an external sign-in of an app. The provider's token is not held here and is never returned."""
    actor = _me(tk)
    _enterprise(tk, actor, enterprise_id)
    team = _team(tk, actor, team_id) if team_id not in (None, "") else None
    row = tk.db.one("SELECT * FROM slack_app_external_auth WHERE id = :id AND revoked_at IS NULL", {"id": external_token_id}) if isinstance(external_token_id, str) else None
    if row is None or row.get("team_id") not in actor["teams"] or (team and row["team_id"] != team) or not (actor["admin"] or row.get("user_id") == actor["id"]):
        raise _missing("token_not_found", f"No external sign-in {external_token_id!r} that you may use.", field="external_token_id", id=external_token_id)
    return {"external_token_id": row["id"], "app_id": row["app_id"], "provider_key": row.get("provider_key"), "team_id": row["team_id"], "user_id": row.get("user_id"), "date_created": _to_epoch(row.get("created_at")),
            "external_token": None, "note": TOKEN_NOTE}


def apps_auth_external_delete(tk, app_id, team_id=None, enterprise_id=None):
    """apps.auth.external.delete - revoke the external sign-ins of an app: the acting user's own, for admins all of the
    workspace (or of the organization). When there is none, nothing changes and the answer says so."""
    actor = _me(tk)
    app = _app(tk, app_id)
    _enterprise(tk, actor, enterprise_id)
    teams = [_team(tk, actor, team_id)] if team_id not in (None, "") else actor["teams"]
    rows = [row for row in tk.db.query("SELECT * FROM slack_app_external_auth WHERE app_id = :a AND revoked_at IS NULL ORDER BY id", {"a": app["id"]}) if row.get("team_id") in teams and (actor["admin"] or row.get("user_id") == actor["id"])]
    for row in rows:
        tk.db.update("slack_app_external_auth", {"revoked_at": _stamp(tk), "revoked_by": actor["id"]}, {"id": row["id"]})
    return _done(f"{len(rows)} external sign-in(s) of app {app['id']} were revoked." if rows else f"App {app['id']} has no external sign-in to revoke here; nothing changed.", app_id=app["id"],
                 revoked=[row["id"] for row in rows])


def apps_connections_open(tk):
    """apps.connections.open - no socket can be opened in this environment; the address is a placeholder made from the workspace domain."""
    actor = _me(tk)
    return {"url": f"wss://{actor['team_row'].get('domain')}.slack.com/link", "note": "No real-time connection exists in this environment; nothing can connect to this address."}


def _store(tk, actor: dict[str, Any], datastore: Any, app_id: Any, *, field: str = "datastore", create: bool = False) -> tuple[str, str]:
    """(app id, datastore name). Without app_id the datastore must belong to exactly one app."""
    _no_guest(actor, "use app datastores")
    name = _text(datastore, field, limit=255) or ""
    if app_id not in (None, ""):
        return _app(tk, app_id)["id"], name
    owners = [row["app_id"] for row in tk.db.query("SELECT DISTINCT app_id FROM slack_app_datastore_entries WHERE datastore_name = :d ORDER BY app_id", {"d": name})]
    if len(owners) != 1:
        if not owners and not create:
            raise _missing("datastore_not_found", f"No app has a datastore called {name!r}.", field=field, id=name)
        raise _bad("app_id_required", f"Give app_id: {'several apps have' if owners else 'no app has'} a datastore called {name!r}.", field="app_id", apps=owners)
    return owners[0], name


def _entry(tk, app: str, name: str, key: str) -> dict[str, Any] | None:
    return tk.db.one("SELECT * FROM slack_app_datastore_entries WHERE app_id = :a AND datastore_name = :d AND key = :k", {"a": app, "d": name, "k": key})


def _item_arg(value: Any, field: str = "item") -> dict[str, Any]:
    item = _json_arg(value, field, dict)
    if not isinstance(item.get("id"), str) or not item["id"].strip():
        raise _bad("invalid_item", f"{field} needs its primary key as the text attribute \"id\".", field=field)
    return item


def _put(tk, app: str, name: str, item: dict[str, Any], *, merge: bool = False) -> dict[str, Any]:
    old, now = _entry(tk, app, name, item["id"]), _stamp(tk)
    if old is not None:
        value = {**(_j(old.get("value"), {}) or {}), **item} if merge else item
        tk.db.update("slack_app_datastore_entries", {"value": _dump(value), "updated_at": now}, {"id": old["id"]})
        return value
    number = tk.ctx.ids.next_int("slack:datastore_entries", table="", start=1)
    digest = hashlib.sha256(f"datastore_entry:{number}:{app}:{name}:{item['id']}".encode()).hexdigest()
    tk.db.insert("slack_app_datastore_entries", {"id": f"{digest[:8]}-{digest[8:12]}-{digest[12:16]}-{digest[16:20]}-{digest[20:32]}", "app_id": app, "datastore_name": name, "key": item["id"], "value": _dump(item),
                                                 "created_at": now, "updated_at": now})
    return item


def apps_datastore_get(tk, datastore, id, app_id=None):
    """apps.datastore.get."""
    actor = _me(tk)
    app, name = _store(tk, actor, datastore, app_id)
    row = _entry(tk, app, name, _text(id, "id") or "")
    if row is None:
        raise _missing("item_not_found", f"Datastore {name} of app {app} has no item {id!r}.", field="id", id=id)
    return {"datastore": name, "app_id": app, "item": _j(row.get("value"), {})}


def apps_datastore_put(tk, datastore, item, app_id=None):
    """apps.datastore.put - create the item or replace the one with the same id."""
    actor = _me(tk)
    app, name = _store(tk, actor, datastore, app_id, create=True)
    return {"datastore": name, "app_id": app, "item": _put(tk, app, name, _item_arg(item))}


def apps_datastore_update(tk, datastore, item, app_id=None):
    """apps.datastore.update - the attributes given are written into the existing item; the others stay."""
    actor = _me(tk)
    app, name = _store(tk, actor, datastore, app_id)
    item = _item_arg(item)
    if _entry(tk, app, name, item["id"]) is None:
        raise _missing("item_not_found", f"Datastore {name} of app {app} has no item {item['id']!r}.", field="item", id=item["id"])
    return {"datastore": name, "app_id": app, "item": _put(tk, app, name, item, merge=True)}


def apps_datastore_delete(tk, datastore, id, app_id=None):
    """apps.datastore.delete."""
    actor = _me(tk)
    app, name = _store(tk, actor, datastore, app_id)
    row = _entry(tk, app, name, _text(id, "id") or "")
    if row is None:
        raise _missing("item_not_found", f"Datastore {name} of app {app} has no item {id!r}.", field="id", id=id)
    tk.db.delete("slack_app_datastore_entries", {"id": row["id"]})
    return _done(f"Item {id} was deleted from datastore {name}.", datastore=name, app_id=app, id=id)


def apps_datastore_bulk_get(tk, datastore, ids, app_id=None):
    """apps.datastore.bulkGet - the items found; keys without an item are listed as not_found."""
    actor = _me(tk)
    app, name = _store(tk, actor, datastore, app_id)
    keys = _ids(ids, "ids", maximum=100)
    rows = {key: _entry(tk, app, name, key) for key in keys}
    return {"datastore": name, "app_id": app, "items": [_j(row.get("value"), {}) for row in rows.values() if row], "not_found": [key for key, row in rows.items() if row is None]}


def apps_datastore_bulk_delete(tk, datastore, ids, app_id=None):
    """apps.datastore.bulkDelete - every key must name an item, or nothing is deleted."""
    actor = _me(tk)
    app, name = _store(tk, actor, datastore, app_id)
    keys = _ids(ids, "ids", maximum=25)
    rows = []
    for key in keys:
        row = _entry(tk, app, name, key)
        if row is None:
            raise _missing("item_not_found", f"Datastore {name} of app {app} has no item {key!r}.", field="ids", id=key)
        rows.append(row["id"])
    for row_id in rows:
        tk.db.delete("slack_app_datastore_entries", {"id": row_id})
    return _done(f"{len(rows)} item(s) were deleted from datastore {name}.", datastore=name, app_id=app, ids=keys)


def apps_datastore_bulk_put(tk, app_id, datastore, items):
    """apps.datastore.bulkPut - up to 25 items, each created or replaced."""
    actor = _me(tk)
    app, name = _store(tk, actor, datastore, app_id, create=True)
    given = _json_arg(items, "items")
    if not given or len(given) > 25:
        raise _over("too_many_items", "items must hold 1 to 25 items.", field="items", given=len(given), limit=25) if given else _bad("invalid_arguments", "items must hold at least one item.", field="items")
    parsed = [_item_arg(item, f"items[{number}]") for number, item in enumerate(given)]
    if len({item["id"] for item in parsed}) != len(parsed):
        raise _bad("invalid_arguments", "items names the same id twice.", field="items")
    return {"datastore": name, "app_id": app, "items": [_put(tk, app, name, item) for item in parsed]}


_CONDITION = re.compile(r"^\s*(?:(attribute_exists|attribute_not_exists)\s*\(\s*([#\w.]+)\s*\)|(begins_with|contains)\s*\(\s*([#\w.]+)\s*,\s*(:\w+)\s*\)|([#\w.]+)\s*(=|<>|<=|>=|<|>)\s*(:\w+))\s*$")


def _expression(expression: Any, names: Any, values: Any):
    """A filter in the style of DynamoDB: conditions joined by AND and OR (AND binds tighter), each one of
    ``attr = :v`` (also <>, <, <=, >, >=), ``begins_with(attr, :v)``, ``contains(attr, :v)``,
    ``attribute_exists(attr)`` and ``attribute_not_exists(attr)``. ``#name`` and ``:value`` are looked up in
    expression_attributes and expression_values."""
    if expression in (None, ""):
        return lambda item: True
    if not isinstance(expression, str):
        raise _bad("invalid_expression", "expression must be text.", field="expression")
    names = _json_arg(names, "expression_attributes", dict) if names is not None else {}
    values = _json_arg(values, "expression_values", dict) if values is not None else {}

    def attribute(token: str) -> str:
        if token.startswith("#"):
            if token not in names:
                raise _bad("invalid_expression", f"{token} is not in expression_attributes.", field="expression_attributes", value=token)
            return str(names[token])
        return token

    def value_of(token: str) -> Any:
        if token not in values:
            raise _bad("invalid_expression", f"{token} is not in expression_values.", field="expression_values", value=token)
        return values[token]

    def condition(text: str):
        match = _CONDITION.match(text)
        if not match:
            raise _bad("invalid_expression", f"Cannot read the condition {text.strip()!r}. Supported: attr = :v, <>, <, <=, >, >=, begins_with(attr, :v), contains(attr, :v), attribute_exists(attr), attribute_not_exists(attr), joined by AND / OR.", field="expression")
        exists, exists_name, function, function_name, function_value, left, operator, right = match.groups()
        if exists:
            name = attribute(exists_name)
            return lambda item: (name in item) == (exists == "attribute_exists")
        if function:
            name, wanted = attribute(function_name), value_of(function_value)
            if function == "begins_with":
                return lambda item: isinstance(item.get(name), str) and item[name].startswith(str(wanted))
            return lambda item: (wanted in item[name]) if isinstance(item.get(name), (str, list)) else False
        name, wanted = attribute(left), value_of(right)

        def compare(item: dict[str, Any]) -> bool:
            have = item.get(name)
            if operator == "=":
                return name in item and have == wanted
            if operator == "<>":
                return have != wanted
            if have is None or isinstance(have, bool) != isinstance(wanted, bool) or not isinstance(have, (int, float, str)) or isinstance(have, str) != isinstance(wanted, str):
                return False
            return {"<": have < wanted, "<=": have <= wanted, ">": have > wanted, ">=": have >= wanted}[operator]

        return compare

    groups = [[condition(part) for part in re.split(r"\s+AND\s+", group, flags=re.IGNORECASE)] for group in re.split(r"\s+OR\s+", expression, flags=re.IGNORECASE)]
    return lambda item: any(all(check(item) for check in group) for group in groups)


def _matching(tk, app: str, name: str, expression: Any, names: Any, values: Any) -> list[dict[str, Any]]:
    fits = _expression(expression, names, values)
    items = [_j(row.get("value"), {}) or {} for row in tk.db.query("SELECT value FROM slack_app_datastore_entries WHERE app_id = :a AND datastore_name = :d ORDER BY key", {"a": app, "d": name})]
    return [item for item in items if isinstance(item, dict) and fits(item)]


def apps_datastore_count(tk, datastore, app_id=None, expression=None, expression_attributes=None, expression_values=None):
    """apps.datastore.count - how many items of a datastore fit the expression (all without one)."""
    actor = _me(tk)
    app, name = _store(tk, actor, datastore, app_id)
    return {"datastore": name, "app_id": app, "count": len(_matching(tk, app, name, expression, expression_attributes, expression_values))}


def apps_datastore_query(tk, app_id, datastore_name, expression=None, expression_attributes=None, expression_values=None, limit=None, cursor=None):
    """apps.datastore.query - the items of a datastore that fit the expression (all without one), by key."""
    actor = _me(tk)
    app, name = _store(tk, actor, datastore_name, app_id, field="datastore_name")
    return _listed("items", _matching(tk, app, name, expression, expression_attributes, expression_values), cursor, limit, datastore=name, app_id=app)


# ======================================================================================================
# Functions
# ======================================================================================================
PERMISSION_TYPES = ("everyone", "app_collaborators", "named_entities", "no_one")
VISIBILITY = {"public": "everyone", "private": "app_collaborators", "named_entities": "named_entities"}


def _function(tk, actor: dict[str, Any], function_id: Any = None, callback_id: Any = None, app_id: Any = None, field: str = "function_id") -> dict[str, Any]:
    """A function of a workspace of the organization, by id or by callback id and app."""
    clause, params = _in_teams(actor)
    if function_id not in (None, ""):
        row = tk.db.one(f"SELECT * FROM slack_functions WHERE id = :id AND {clause}", {"id": function_id, **params}) if isinstance(function_id, str) else None
    elif callback_id not in (None, "") and app_id not in (None, ""):
        row = tk.db.one(f"SELECT * FROM slack_functions WHERE callback_id = :c AND app_id = :a AND {clause} ORDER BY id", {"c": callback_id, "a": app_id, **params})
    else:
        raise _bad("invalid_arguments", "Name the function with function_id, or with function_callback_id and function_app_id.", field=field)
    if row is None:
        raise _missing("function_not_found", f"No function {function_id or callback_id!r} in your organization.", field=field, id=function_id or callback_id)
    return row


def _function_rights(row: dict[str, Any]) -> dict[str, Any]:
    """Who may use a function. Without a stored choice: everyone for a public function, else its app's collaborators."""
    stored = _j(row.get("permissions"), {}) or {}
    stored = stored if isinstance(stored, dict) else {}
    kind = stored.get("permission_type") or ("everyone" if _b(row.get("is_public")) else "app_collaborators")
    return {"permission_type": kind, **{key: list(stored.get(key) or []) if kind == "named_entities" else [] for key in ("user_ids", "team_ids", "org_ids")}}


def _save_rights(tk, row: dict[str, Any], kind: str, **lists: list[str]) -> dict[str, Any]:
    stored = _j(row.get("permissions"), {}) or {}
    stored = {**(stored if isinstance(stored, dict) else {}), "permission_type": kind, **{key: (value if kind == "named_entities" else []) for key, value in lists.items()}}
    tk.db.update("slack_functions", {"permissions": _dump(stored), "is_public": 1 if kind == "everyone" else 0, "db_updated_at": _stamp(tk)}, {"id": row["id"]})
    return _function_rights(tk.db.one("SELECT * FROM slack_functions WHERE id = :id", {"id": row["id"]}))


def _function_manager(actor: dict[str, Any], row: dict[str, Any]) -> None:
    if not actor["admin"] and row.get("created_by") != actor["id"]:
        raise _denied("restricted_action", f"Only the creator of function {row['id']} or an admin of the organization may change who can use it.", field="function_id", id=row["id"])


def _function_out(row: dict[str, Any]) -> dict[str, Any]:
    return {"id": row["id"], "callback_id": row.get("callback_id"), "title": row.get("name"), "description": row.get("description"), "type": "app", "app_id": row.get("app_id"), "team_id": row.get("team_id"),
            "status": row.get("status"), "is_distributed": _b(row.get("is_distributed")), "input_parameters": _j(row.get("input_parameters"), []) or [], "output_parameters": _j(row.get("output_parameters"), []) or [],
            "date_created": _to_epoch(row.get("created_at")), "date_updated": _to_epoch(row.get("updated_at")), "created_by": row.get("created_by")}


def admin_functions_list(tk, app_ids, team_id=None, include_non_distributed_functions=None, cursor=None, limit=100):
    """admin.functions.list - the functions of the apps named, in one workspace or in all workspaces of the organization."""
    actor = _admin(tk, "admin.functions.list")
    apps = [_app(tk, app, "app_ids")["id"] for app in _ids(app_ids, "app_ids", maximum=50)]
    team = _team(tk, actor, team_id) if team_id not in (None, "") else None
    rows = [row for row in _org_rows(tk, actor, "slack_functions", team=team, order="name, id") if row.get("app_id") in apps and (include_non_distributed_functions or _b(row.get("is_distributed")))]
    return _listed("functions", [_function_out(row) for row in rows], cursor, limit)


def admin_functions_permissions_lookup(tk, function_ids):
    """admin.functions.permissions.lookup - who may use each function: public (everyone), private (the app's collaborators) or named users."""
    actor = _admin(tk, "admin.functions.permissions.lookup")
    found = {}
    for function_id in _ids(function_ids, "function_ids", maximum=100):
        rights = _function_rights(_function(tk, actor, function_id, field="function_ids"))
        visibility = next((word for word, kind in VISIBILITY.items() if kind == rights["permission_type"]), "private")
        found[function_id] = {"distribution": {"type": visibility, "permission_type": rights["permission_type"], "user_ids": rights["user_ids"]}}
    return {"permissions": found}


def admin_functions_permissions_set(tk, function_id, visibility, user_ids=None):
    """admin.functions.permissions.set - public, private, or named_entities with the users who may use the function."""
    actor = _admin(tk, "admin.functions.permissions.set")
    row = _function(tk, actor, function_id)
    word = _one_of(visibility, tuple(VISIBILITY), "visibility")
    users = [_org_user(tk, actor, user, "user_ids", active=True)["id"] for user in _ids(user_ids, "user_ids", required=False, maximum=500)]
    if (word == "named_entities") != bool(users):
        raise _bad("invalid_arguments", "user_ids goes with visibility named_entities, and only with it.", field="user_ids")
    rights = _save_rights(tk, row, VISIBILITY[word], user_ids=users)
    return {"function_id": row["id"], "visibility": word, "permission_type": rights["permission_type"], "user_ids": rights["user_ids"]}


def functions_distributions_permissions_list(tk, function_id=None, function_callback_id=None, function_app_id=None):
    """functions.distributions.permissions.list."""
    actor = _me(tk)
    row = _function(tk, actor, function_id, function_callback_id, function_app_id)
    return {"function_id": row["id"], **_function_rights(row)}


def functions_distributions_permissions_set(tk, function_id=None, function_callback_id=None, function_app_id=None, permission_type=None, user_ids=None, team_ids=None, org_ids=None):
    """functions.distributions.permissions.set - everyone, app_collaborators, named_entities (with users, workspaces
    or the organization) or no_one. For the function's creator and for admins."""
    actor = _me(tk)
    row = _function(tk, actor, function_id, function_callback_id, function_app_id)
    _function_manager(actor, row)
    kind = _one_of(permission_type, PERMISSION_TYPES, "permission_type")
    users = [_org_user(tk, actor, user, "user_ids", active=True)["id"] for user in _ids(user_ids, "user_ids", required=False, maximum=500)]
    teams = [_team(tk, actor, team, "team_ids") for team in _ids(team_ids, "team_ids", required=False)]
    orgs = [_enterprise(tk, actor, org, "org_ids") for org in _ids(org_ids, "org_ids", required=False)]
    if kind != "named_entities" and (users or teams or orgs):
        raise _bad("invalid_arguments", "user_ids, team_ids and org_ids go with permission_type named_entities only.", field="permission_type")
    if kind == "named_entities" and not (users or teams or orgs):
        raise _bad("invalid_arguments", "named_entities needs user_ids, team_ids or org_ids.", field="user_ids")
    return {"function_id": row["id"], **_save_rights(tk, row, kind, user_ids=users, team_ids=teams, org_ids=orgs)}


def _named_function(tk, function_id, function_callback_id, function_app_id) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    actor = _me(tk)
    row = _function(tk, actor, function_id, function_callback_id, function_app_id)
    _function_manager(actor, row)
    rights = _function_rights(row)
    if rights["permission_type"] != "named_entities":
        raise _state("not_named_entities", f"Function {row['id']} is open to {rights['permission_type']}; set its permission type to named_entities first.", field="function_id", id=row["id"], permission_type=rights["permission_type"])
    return actor, row, rights


def functions_distributions_permissions_add(tk, function_id=None, function_callback_id=None, function_app_id=None, user_ids=None):
    """functions.distributions.permissions.add - more named users for a function whose permission type is named_entities."""
    actor, row, rights = _named_function(tk, function_id, function_callback_id, function_app_id)
    users = [_org_user(tk, actor, user, "user_ids", active=True)["id"] for user in _ids(user_ids, "user_ids", maximum=500)]
    for user in users:
        if user in rights["user_ids"]:
            raise _clash("already_permitted", f"User {user} may use function {row['id']} already.", field="user_ids", id=user)
    return {"function_id": row["id"], **_save_rights(tk, row, "named_entities", user_ids=rights["user_ids"] + users, team_ids=rights["team_ids"], org_ids=rights["org_ids"])}


def functions_distributions_permissions_remove(tk, function_id=None, function_callback_id=None, function_app_id=None, user_ids=None):
    """functions.distributions.permissions.remove - every user named must be one of the function's named users."""
    actor, row, rights = _named_function(tk, function_id, function_callback_id, function_app_id)
    users = _ids(user_ids, "user_ids", maximum=500)
    for user in users:
        if user not in rights["user_ids"]:
            raise _state("not_permitted", f"User {user} is not one of the named users of function {row['id']}.", field="user_ids", id=user)
    return {"function_id": row["id"], **_save_rights(tk, row, "named_entities", user_ids=[user for user in rights["user_ids"] if user not in users], team_ids=rights["team_ids"], org_ids=rights["org_ids"])}


def _execution(tk, actor: dict[str, Any], execution_id: Any) -> dict[str, Any]:
    clause, params = _in_teams(actor)
    row = tk.db.one(f"SELECT * FROM slack_function_executions WHERE (execution_id = :x OR id = :x) AND {clause} ORDER BY id", {"x": execution_id, **params}) if isinstance(execution_id, str) and execution_id.strip() else None
    if row is None:
        raise _missing("function_execution_not_found", f"No function execution {execution_id!r} in your organization.", field="function_execution_id", id=execution_id)
    if row.get("status") != "running":
        raise _state("execution_not_running", f"Function execution {row['execution_id']} is not running: its status is {row.get('status')}.", field="function_execution_id", id=row["execution_id"], status=row.get("status"))
    return row


def _finish(tk, row: dict[str, Any], status: str, **values: Any) -> dict[str, Any]:
    now = _epoch(tk)
    tk.db.update("slack_function_executions", {"status": status, "end_time": str(now), **values}, {"id": row["id"]})
    return {"function_execution_id": row["execution_id"], "function_id": row.get("function_id"), "status": status, "end_time": now}


def functions_complete_success(tk, function_execution_id, outputs):
    """functions.completeSuccess - a running execution ends as completed with the outputs given."""
    actor = _me(tk)
    row = _execution(tk, actor, function_execution_id)
    result = _json_arg(outputs, "outputs", dict)
    return {**_finish(tk, row, "completed", result=_dump(result), error_message=None), "outputs": result}


def functions_complete_error(tk, function_execution_id, error):
    """functions.completeError - a running execution ends as failed with the error text given."""
    actor = _me(tk)
    row = _execution(tk, actor, function_execution_id)
    text = _text(error, "error", limit=4000)
    return {**_finish(tk, row, "failed", error_message=text), "error": text}


def _workflow(tk, actor: dict[str, Any], workflow_id: Any, field: str = "workflow_id", app_id: Any = None) -> dict[str, Any]:
    """A workflow of a workspace of the organization, by id or by callback id."""
    clause, params = _in_teams(actor)
    row = tk.db.one(f"SELECT * FROM slack_workflows WHERE (id = :w OR callback_id = :w) AND {clause} ORDER BY id", {"w": workflow_id, **params}) if isinstance(workflow_id, str) and workflow_id.strip() else None
    if row is None or (app_id not in (None, "") and row.get("app_id") != app_id):
        raise _missing("workflow_not_found", f"No workflow {workflow_id!r} in your organization" + (f" for app {app_id}." if app_id not in (None, "") else "."), field=field, id=workflow_id)
    return row


def _step_out(row: dict[str, Any]) -> dict[str, Any]:
    return {"id": row["id"], "step_id": row.get("step_id"), "title": row.get("title"), "workflow_id": row.get("workflow_id"), "function_id": row.get("function_id"), "is_deleted": _b(row.get("is_deleted")),
            "workflow_version_created": row.get("workflow_version_created"), "response_count": len(_j(row.get("responses"), []) or [])}


def _workflow_arg(tk, actor: dict[str, Any], workflow_id: Any, workflow: Any, workflow_app_id: Any) -> dict[str, Any] | None:
    if workflow_id not in (None, ""):
        return _workflow(tk, actor, workflow_id, "workflow_id", workflow_app_id)
    if workflow not in (None, ""):
        return _workflow(tk, actor, workflow, "workflow", workflow_app_id)
    return None


def _org_steps(tk, actor: dict[str, Any]) -> list[dict[str, Any]]:
    clause, params = _in_teams(actor, "w.team_id")
    return tk.db.query(f"SELECT s.* FROM slack_workflow_steps s JOIN slack_workflows w ON w.id = s.workflow_id WHERE {clause} ORDER BY s.workflow_id, CAST(s.step_id AS INTEGER), s.id", params)


def functions_workflows_steps_list(tk, function_id, workflow_id=None, workflow=None, workflow_app_id=None):
    """The workflow steps of the organization that use a function, in all its workflows or in one."""
    actor = _me(tk)
    if not isinstance(function_id, str) or not tk.db.exists("SELECT 1 FROM slack_functions WHERE id = :id", {"id": function_id}):
        raise _missing("function_not_found", f"No function {function_id!r}.", field="function_id", id=function_id)
    only = _workflow_arg(tk, actor, workflow_id, workflow, workflow_app_id)
    steps = [_step_out(row) for row in _org_steps(tk, actor) if row.get("function_id") == function_id and (only is None or row["workflow_id"] == only["id"])]
    return {"function_id": function_id, "workflow_id": only["id"] if only else None, "steps": steps}


def functions_workflows_steps_responses_export(tk, step_id, workflow_id=None, workflow=None, workflow_app_id=None):
    """The responses stored for a workflow step. They are returned directly; no export file is written."""
    actor = _me(tk)
    only = _workflow_arg(tk, actor, workflow_id, workflow, workflow_app_id)
    steps = [row for row in _org_steps(tk, actor) if only is None or row["workflow_id"] == only["id"]]
    row = next((item for item in steps if item["id"] == step_id), None) or (next((item for item in steps if str(item.get("step_id")) == str(step_id)), None) if only else None)
    if row is None:
        raise _missing("step_not_found", f"No workflow step {step_id!r} in {'workflow ' + only['id'] if only else 'your organization'}.", field="step_id", id=step_id)
    responses = _j(row.get("responses"), []) or []
    return {"step": _step_out(row), "responses": responses, "total": len(responses), "note": "The responses are returned here; this environment writes no export file."}


# ======================================================================================================
# Workflows
# ======================================================================================================
PUBLISHED = ("active", "enabled", "published")


def _collaborators(tk, workflow_id: str) -> list[str]:
    return [row["user_id"] for row in tk.db.query("SELECT user_id FROM slack_workflow_collaborators WHERE workflow_id = :w AND is_active = 1 ORDER BY user_id", {"w": workflow_id})]


def _triggers_of(tk, workflow_id: str) -> list[dict[str, Any]]:
    return tk.db.query("SELECT * FROM slack_workflow_triggers WHERE workflow_id = :w ORDER BY id", {"w": workflow_id})


def _trigger(tk, actor: dict[str, Any], trigger_id: Any, field: str = "trigger_id") -> dict[str, Any]:
    """A trigger of a workflow of the organization; ``_workflow`` holds that workflow."""
    row = tk.db.one("SELECT * FROM slack_workflow_triggers WHERE id = :id", {"id": trigger_id}) if isinstance(trigger_id, str) else None
    workflow = tk.db.one("SELECT * FROM slack_workflows WHERE id = :id", {"id": row["workflow_id"]}) if row else None
    if row is None or workflow is None or workflow.get("team_id") not in actor["teams"]:
        raise _missing("trigger_not_found", f"No workflow trigger {trigger_id!r} in your organization.", field=field, id=trigger_id)
    row["_workflow"] = workflow
    return row


def _trigger_rights(row: dict[str, Any], workflow: dict[str, Any]) -> dict[str, Any]:
    """Who may run a trigger. Without a stored choice: everyone for a public workflow, else its collaborators."""
    kind = row.get("permission_type") or ("everyone" if _b(workflow.get("is_public")) else "app_collaborators")
    stored = _j(row.get("permitted"), {}) or {}
    return {"permission_type": kind, **{key: list(stored.get(key) or []) if kind == "named_entities" and isinstance(stored, dict) else [] for key in ("user_ids", "channel_ids", "team_ids", "org_ids")}}


def _trigger_manager(tk, actor: dict[str, Any], row: dict[str, Any]) -> None:
    workflow = row["_workflow"]
    if not (actor["admin"] or actor["id"] in (row.get("created_by"), workflow.get("creator_id")) or actor["id"] in _collaborators(tk, workflow["id"])):
        raise _denied("restricted_action", f"Only an admin, the creator or a collaborator of workflow {workflow['id']} may change who can run trigger {row['id']}.", field="trigger_id", id=row["id"])


def _entities(tk, actor: dict[str, Any], user_ids: Any, channel_ids: Any, team_ids: Any, org_ids: Any) -> dict[str, list[str]]:
    return {"user_ids": [_org_user(tk, actor, user, "user_ids", active=True)["id"] for user in _ids(user_ids, "user_ids", required=False, maximum=500)],
            "channel_ids": [_chan(tk, actor, channel, "channel_ids")["id"] for channel in _ids(channel_ids, "channel_ids", required=False, maximum=500)],
            "team_ids": [_team(tk, actor, team, "team_ids") for team in _ids(team_ids, "team_ids", required=False)],
            "org_ids": [_enterprise(tk, actor, org, "org_ids") for org in _ids(org_ids, "org_ids", required=False)]}


def _save_trigger(tk, row: dict[str, Any], kind: str, lists: dict[str, list[str]]) -> dict[str, Any]:
    tk.db.update("slack_workflow_triggers", {"permission_type": kind, "permitted": _dump(lists if kind == "named_entities" else {}), "updated_at": _stamp(tk)}, {"id": row["id"]})
    return {"trigger_id": row["id"], **_trigger_rights(tk.db.one("SELECT * FROM slack_workflow_triggers WHERE id = :id", {"id": row["id"]}), row["_workflow"])}


def workflows_triggers_permissions_list(tk, trigger_id):
    """workflows.triggers.permissions.list."""
    actor = _me(tk)
    row = _trigger(tk, actor, trigger_id)
    return {"trigger_id": row["id"], **_trigger_rights(row, row["_workflow"])}


def workflows_triggers_permissions_set(tk, trigger_id, permission_type, user_ids=None, channel_ids=None, team_ids=None, org_ids=None):
    """workflows.triggers.permissions.set - everyone, app_collaborators, named_entities (the lists given replace the old ones) or no_one."""
    actor = _me(tk)
    row = _trigger(tk, actor, trigger_id)
    _trigger_manager(tk, actor, row)
    kind = _one_of(permission_type, PERMISSION_TYPES, "permission_type")
    lists = _entities(tk, actor, user_ids, channel_ids, team_ids, org_ids)
    if kind != "named_entities" and any(lists.values()):
        raise _bad("invalid_arguments", "user_ids, channel_ids, team_ids and org_ids go with permission_type named_entities only.", field="permission_type")
    if kind == "named_entities" and not any(lists.values()):
        old = _trigger_rights(row, row["_workflow"])
        lists = {key: old[key] for key in lists}
    return _save_trigger(tk, row, kind, lists)


def _named_trigger(tk, trigger_id) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    actor = _me(tk)
    row = _trigger(tk, actor, trigger_id)
    _trigger_manager(tk, actor, row)
    rights = _trigger_rights(row, row["_workflow"])
    if rights["permission_type"] != "named_entities":
        raise _state("not_named_entities", f"Trigger {row['id']} is open to {rights['permission_type']}; set its permission type to named_entities first.", field="trigger_id", id=row["id"], permission_type=rights["permission_type"])
    return actor, row, rights


def workflows_triggers_permissions_add(tk, trigger_id, user_ids=None, channel_ids=None, team_ids=None, org_ids=None):
    """workflows.triggers.permissions.add - more named users, channels, workspaces or organizations for a trigger whose permission type is named_entities."""
    actor, row, rights = _named_trigger(tk, trigger_id)
    more = _entities(tk, actor, user_ids, channel_ids, team_ids, org_ids)
    if not any(more.values()):
        raise _bad("invalid_arguments", "Give user_ids, channel_ids, team_ids or org_ids.", field="user_ids")
    for key, items in more.items():
        for item in items:
            if item in rights[key]:
                raise _clash("already_permitted", f"{item} may run trigger {row['id']} already.", field=key, id=item)
    return _save_trigger(tk, row, "named_entities", {key: rights[key] + more[key] for key in more})


def workflows_triggers_permissions_remove(tk, trigger_id, user_ids=None, channel_ids=None, team_ids=None, org_ids=None):
    """workflows.triggers.permissions.remove - every entity named must be one of the trigger's named entities."""
    _, row, rights = _named_trigger(tk, trigger_id)
    gone = {"user_ids": _ids(user_ids, "user_ids", required=False), "channel_ids": _ids(channel_ids, "channel_ids", required=False), "team_ids": _ids(team_ids, "team_ids", required=False), "org_ids": _ids(org_ids, "org_ids", required=False)}
    if not any(gone.values()):
        raise _bad("invalid_arguments", "Give user_ids, channel_ids, team_ids or org_ids.", field="user_ids")
    for key, items in gone.items():
        for item in items:
            if item not in rights[key]:
                raise _state("not_permitted", f"{item} is not one of the named entities of trigger {row['id']}.", field=key, id=item)
    return _save_trigger(tk, row, "named_entities", {key: [item for item in rights[key] if item not in gone[key]] for key in gone})


def _featured(tk, channel_id: str) -> list[str]:
    return [row["trigger_id"] for row in tk.db.query("SELECT trigger_id FROM slack_featured_workflows WHERE channel_id = :c ORDER BY position, trigger_id", {"c": channel_id})]


def _feature(tk, actor: dict[str, Any], channel_id: str, triggers: list[str]) -> None:
    tk.db.execute("DELETE FROM slack_featured_workflows WHERE channel_id = :c", {"c": channel_id})
    for position, trigger in enumerate(triggers):
        tk.db.insert("slack_featured_workflows", {"channel_id": channel_id, "trigger_id": trigger, "position": position, "added_by": actor["id"], "added_at": _stamp(tk)})


def _featured_out(tk, channel_id: str) -> dict[str, Any]:
    triggers = []
    for trigger_id in _featured(tk, channel_id):
        row = tk.db.one("SELECT t.id, w.name AS title, w.id AS workflow_id FROM slack_workflow_triggers t JOIN slack_workflows w ON w.id = t.workflow_id WHERE t.id = :id", {"id": trigger_id}) or {"id": trigger_id}
        triggers.append({"id": row["id"], "title": row.get("title"), "workflow_id": row.get("workflow_id")})
    return {"channel_id": channel_id, "triggers": triggers}


def _feature_args(tk, channel_id: Any, trigger_ids: Any, *, required: bool = True) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    actor = _me(tk)
    channel = _chan(tk, actor, channel_id, "channel_id", member=True, write=True, kinds=("public_channel", "private_channel"))
    return actor, channel, [_trigger(tk, actor, trigger, "trigger_ids")["id"] for trigger in _ids(trigger_ids, "trigger_ids", required=required, maximum=15)]


def workflows_featured_list(tk, channel_ids):
    """workflows.featured.list - the featured workflow triggers of each channel named, in their order."""
    actor = _me(tk)
    return {"featured_workflows": [_featured_out(tk, _chan(tk, actor, channel, "channel_ids")["id"]) for channel in _ids(channel_ids, "channel_ids", maximum=100)]}


def workflows_featured_add(tk, channel_id, trigger_ids):
    """workflows.featured.add - by a member of the channel; a channel features at most 15 triggers."""
    actor, channel, triggers = _feature_args(tk, channel_id, trigger_ids)
    have = _featured(tk, channel["id"])
    for trigger in triggers:
        if trigger in have:
            raise _clash("already_featured", f"Trigger {trigger} is featured in {channel['name']} already.", field="trigger_ids", id=trigger)
    if len(have) + len(triggers) > 15:
        raise _over("too_many_featured", "A channel features at most 15 workflow triggers.", field="trigger_ids", limit=15, featured=len(have))
    _feature(tk, actor, channel["id"], have + triggers)
    return _featured_out(tk, channel["id"])


def workflows_featured_remove(tk, channel_id, trigger_ids):
    """workflows.featured.remove - every trigger named must be featured in the channel."""
    actor = _me(tk)
    channel = _chan(tk, actor, channel_id, "channel_id", member=True, write=True, kinds=("public_channel", "private_channel"))
    have, gone = _featured(tk, channel["id"]), _ids(trigger_ids, "trigger_ids", maximum=15)
    for trigger in gone:
        if trigger not in have:
            raise _state("not_featured", f"Trigger {trigger} is not featured in {channel['name']}.", field="trigger_ids", id=trigger)
    _feature(tk, actor, channel["id"], [trigger for trigger in have if trigger not in gone])
    return _featured_out(tk, channel["id"])


def workflows_featured_set(tk, channel_id, trigger_ids):
    """workflows.featured.set - the triggers given become the featured ones, in this order; an empty list clears them."""
    actor, channel, triggers = _feature_args(tk, channel_id, trigger_ids, required=False)
    _feature(tk, actor, channel["id"], triggers)
    return _featured_out(tk, channel["id"])


# --------------------------------------------------------------------------------------- admin: workflows
def _workflow_out(tk, row: dict[str, Any], triggers: int = 10) -> dict[str, Any]:
    found = _triggers_of(tk, row["id"])
    return {"id": row["id"], "team_id": row.get("team_id"), "title": row.get("name"), "description": row.get("description"), "creator_id": row.get("creator_id"), "app_id": row.get("app_id"), "callback_id": row.get("callback_id"),
            "source": row.get("workflow_type"), "status": row.get("status"), "is_published": row.get("status") in PUBLISHED, "is_public": _b(row.get("is_public")), "date_created": _to_epoch(row.get("created_at")),
            "date_updated": _to_epoch(row.get("updated_at")), "collaborators": _collaborators(tk, row["id"]), "trigger_ids": [item["id"] for item in found[:triggers]], "trigger_count": len(found),
            "step_function_ids": [item["function_id"] for item in tk.db.query("SELECT function_id FROM slack_workflow_steps WHERE workflow_id = :w AND COALESCE(is_deleted, 0) = 0 ORDER BY CAST(step_id AS INTEGER), id", {"w": row["id"]})]}


def admin_workflows_search(tk, query=None, app_id=None, cursor=None, limit=None, no_collaborators=None, collaborator_ids=None, num_trigger_ids=None, is_sales_elevate=None, source=None, sort=None, sort_dir=None,
                           trigger_type_id=None, publish_status=None, step_function_ids=None):
    """admin.workflows.search - the workflows of the organization. No workflow in this data is marked for Sales
    Elevate, so is_sales_elevate=true finds nothing. A workflow counts as published when its status is active or enabled."""
    actor = _admin(tk, "admin.workflows.search")
    needle = (_text(query, "query", required=False, limit=255) or "").lower()
    people = _ids(collaborator_ids, "collaborator_ids", required=False)
    steps = _ids(step_function_ids, "step_function_ids", required=False)
    status = _one_of(publish_status, ("published", "unpublished", "all"), "publish_status", "all")
    by = _one_of(sort, ("name", "title", "date_created", "date_updated", "created", "updated"), "sort", "name")
    down = _one_of(sort_dir, ("asc", "desc"), "sort_dir", "asc") == "desc"
    shown = 10 if num_trigger_ids is None else num_trigger_ids
    if isinstance(shown, bool) or not isinstance(shown, int) or not 0 <= shown <= 100:
        raise _bad("invalid_arguments", "num_trigger_ids must be between 0 and 100.", field="num_trigger_ids")
    found = []
    for row in _org_rows(tk, actor, "slack_workflows"):
        item = _workflow_out(tk, row, shown)
        if needle and needle not in f"{row.get('name') or ''} {row.get('description') or ''}".lower():
            continue
        if (app_id not in (None, "") and row.get("app_id") != app_id) or (source not in (None, "") and str(row.get("workflow_type") or "").lower() != str(source).lower()) or is_sales_elevate:
            continue
        if (no_collaborators and item["collaborators"]) or (people and not set(people) & set(item["collaborators"])) or (steps and not set(steps) <= set(item["step_function_ids"])):
            continue
        if (status == "published") != item["is_published"] and status != "all":
            continue
        if trigger_type_id not in (None, "") and not any(str(trigger.get("trigger_type_id")) == str(trigger_type_id) for trigger in _triggers_of(tk, row["id"])):
            continue
        found.append(item)
    key = {"name": "title", "title": "title", "date_created": "date_created", "created": "date_created", "date_updated": "date_updated", "updated": "date_updated"}[by]
    found.sort(key=lambda item: item["id"])
    found.sort(key=lambda item: (item[key] or 0) if key != "title" else str(item["title"] or "").lower(), reverse=down)
    return _listed("workflows", found, cursor, limit, default=20, total_found=len(found))


def _workflows_and_users(tk, what: str, workflow_ids: Any, collaborator_ids: Any) -> tuple[dict[str, Any], list[dict[str, Any]], list[str]]:
    actor = _admin(tk, what)
    workflows = [_workflow(tk, actor, workflow, "workflow_ids") for workflow in _ids(workflow_ids, "workflow_ids", maximum=50)]
    return actor, workflows, _ids(collaborator_ids, "collaborator_ids", maximum=50)


def admin_workflows_collaborators_add(tk, workflow_ids, collaborator_ids):
    """admin.workflows.collaborators.add - every user becomes a collaborator of every workflow named; a pair that exists is refused."""
    actor, workflows, users = _workflows_and_users(tk, "admin.workflows.collaborators.add", workflow_ids, collaborator_ids)
    users = [_org_user(tk, actor, user, "collaborator_ids", active=True) for user in users]
    for workflow in workflows:
        for user in users:
            if user["id"] in _collaborators(tk, workflow["id"]):
                raise _clash("already_collaborator", f"User {user['id']} is a collaborator of workflow {workflow['id']} already.", field="collaborator_ids", id=user["id"], workflow_id=workflow["id"])
    now = _stamp(tk)
    for workflow in workflows:
        for user in users:
            old = tk.db.one("SELECT id FROM slack_workflow_collaborators WHERE workflow_id = :w AND user_id = :u ORDER BY id", {"w": workflow["id"], "u": user["id"]})
            if old:
                tk.db.update("slack_workflow_collaborators", {"is_active": 1, "added_by": actor["id"], "updated_at": now}, {"id": old["id"]})
            else:
                tk.db.insert("slack_workflow_collaborators", {"id": _new_id(tk, "I", "slack_workflow_collaborators", length=12), "workflow_id": workflow["id"], "user_id": user["id"], "team_id": workflow.get("team_id"),
                                                              "permission_level": "collaborator", "added_by": actor["id"], "created_at": now, "updated_at": now, "is_active": 1})
    return _done(f"{len(users)} collaborator(s) were added to {len(workflows)} workflow(s).", workflows={workflow["id"]: _collaborators(tk, workflow["id"]) for workflow in workflows})


def admin_workflows_collaborators_remove(tk, workflow_ids, collaborator_ids):
    """admin.workflows.collaborators.remove - every user named must be a collaborator of every workflow named."""
    actor, workflows, users = _workflows_and_users(tk, "admin.workflows.collaborators.remove", workflow_ids, collaborator_ids)
    for workflow in workflows:
        for user in users:
            if user not in _collaborators(tk, workflow["id"]):
                raise _state("not_a_collaborator", f"User {user} is not a collaborator of workflow {workflow['id']}.", field="collaborator_ids", id=user, workflow_id=workflow["id"])
    for workflow in workflows:
        for user in users:
            tk.db.update("slack_workflow_collaborators", {"is_active": 0, "updated_at": _stamp(tk)}, {"workflow_id": workflow["id"], "user_id": user})
    return _done(f"{len(users)} collaborator(s) were removed from {len(workflows)} workflow(s).", workflows={workflow["id"]: _collaborators(tk, workflow["id"]) for workflow in workflows})


def admin_workflows_permissions_lookup(tk, workflow_ids, max_workflow_triggers=None):
    """admin.workflows.permissions.lookup - who may run each workflow, trigger by trigger."""
    actor = _admin(tk, "admin.workflows.permissions.lookup")
    most = 50 if max_workflow_triggers is None else max_workflow_triggers
    if isinstance(most, bool) or not isinstance(most, int) or not 1 <= most <= 1000:
        raise _bad("invalid_arguments", "max_workflow_triggers must be between 1 and 1000.", field="max_workflow_triggers")
    found = {}
    for workflow_id in _ids(workflow_ids, "workflow_ids", maximum=50):
        workflow = _workflow(tk, actor, workflow_id, "workflow_ids")
        triggers = _triggers_of(tk, workflow["id"])
        found[workflow["id"]] = {"is_published": workflow.get("status") in PUBLISHED, "collaborators": _collaborators(tk, workflow["id"]),
                                 "who_can_run": [{"trigger_id": trigger["id"], "is_active": _b(trigger.get("is_active")), **_trigger_rights(trigger, workflow)} for trigger in triggers[:most]], "complete": len(triggers) <= most}
    return {"permissions": found}


def admin_workflows_unpublish(tk, workflow_id):
    """admin.workflows.unpublish - a published workflow (status active or enabled) becomes unpublished and private."""
    actor = _admin(tk, "admin.workflows.unpublish")
    row = _workflow(tk, actor, workflow_id)
    if row.get("status") not in PUBLISHED:
        raise _state("workflow_not_published", f"Workflow {row['id']} is not published: its status is {row.get('status')}.", field="workflow_id", id=row["id"], status=row.get("status"))
    tk.db.update("slack_workflows", {"status": "unpublished", "is_public": 0, "updated_at": _stamp(tk)}, {"id": row["id"]})
    return _done(f"Workflow {row['id']} ({row.get('name')}) is unpublished.", workflow_id=row["id"], status="unpublished", is_public=False)


TYPE_VISIBILITY = ("everyone", "named_entities", "no_one")


def _trigger_type(tk, type_id: Any, field: str) -> dict[str, Any]:
    row = tk.db.one("SELECT * FROM slack_workflow_trigger_types WHERE id = :id", {"id": str(type_id)}) if isinstance(type_id, (str, int)) and not isinstance(type_id, bool) else None
    if row is None:
        raise _missing("trigger_type_not_found", f"No workflow trigger type {type_id!r}.", field=field, id=type_id)
    return row


def _type_rights(tk, actor: dict[str, Any], kind: dict[str, Any]) -> dict[str, Any]:
    """Who may use a trigger type in the acting user's workspace. Without a stored choice: everyone for an enabled type, else nobody."""
    row = tk.db.one("SELECT * FROM slack_workflow_trigger_type_permissions WHERE trigger_type_id = :t AND team_id = :team AND visibility IS NOT NULL ORDER BY id", {"t": kind["id"], "team": actor["team"]})
    visibility = row["visibility"] if row else ("everyone" if _b(kind.get("is_enabled")) else "no_one")
    return {"id": kind["id"], "trigger_type": kind.get("trigger_type"), "name": kind.get("name"), "visibility": visibility, "user_ids": (_j(row.get("user_ids"), []) or []) if row and visibility == "named_entities" else []}


def admin_workflows_triggers_types_permissions_lookup(tk, trigger_type_ids):
    """Who may use each workflow trigger type in the acting user's workspace."""
    actor = _admin(tk, "admin.workflows.triggers.types.permissions.lookup")
    return {"permissions": {str(type_id): _type_rights(tk, actor, _trigger_type(tk, type_id, "trigger_type_ids")) for type_id in _ids(trigger_type_ids, "trigger_type_ids", maximum=100)}}


def admin_workflows_triggers_types_permissions_set(tk, id, visibility, user_ids=None):
    """Set who may use workflow trigger types in the acting user's workspace: everyone, named_entities (with user_ids) or no_one."""
    actor = _admin(tk, "admin.workflows.triggers.types.permissions.set")
    kinds = [_trigger_type(tk, type_id, "id") for type_id in _ids(id, "id", maximum=100)]
    word = _one_of(visibility, TYPE_VISIBILITY, "visibility")
    users = [_org_user(tk, actor, user, "user_ids", active=True)["id"] for user in _ids(user_ids, "user_ids", required=False, maximum=500)]
    if (word == "named_entities") != bool(users):
        raise _bad("invalid_arguments", "user_ids goes with visibility named_entities, and only with it.", field="user_ids")
    now = _stamp(tk)
    for kind in kinds:
        old = tk.db.one("SELECT id FROM slack_workflow_trigger_type_permissions WHERE trigger_type_id = :t AND team_id = :team ORDER BY id", {"t": kind["id"], "team": actor["team"]})
        if old:
            tk.db.update("slack_workflow_trigger_type_permissions", {"visibility": word, "user_ids": _dump(users), "updated_at": now}, {"id": old["id"]})
        else:
            tk.db.insert("slack_workflow_trigger_type_permissions", {"id": _new_id(tk, "I", "slack_workflow_trigger_type_permissions", length=12), "trigger_type_id": kind["id"], "team_id": actor["team"], "requires_scope": "{}",
                                                                     "requires_channel_access": 0, "requires_user_permission": 0, "allowed_channels": "{}", "restricted_channels": "{}", "created_at": now, "updated_at": now,
                                                                     "created_by": actor["id"], "visibility": word, "user_ids": _dump(users)})
    return {"permissions": {kind["id"]: _type_rights(tk, actor, kind) for kind in kinds}}
