"""Tools of the Microsoft Teams gym.

IMPORTANT - how this file came to be: the gym was imported from the *published definitions* of 145 tools
(names, descriptions, parameters) and one seed database. The code of the original tool server was not
available, so what each tool does is a reconstruction from those definitions, from the data and from the
Microsoft Graph API the definitions follow. Where the definitions leave something open, the choice made
here is written down in the README ("How this gym behaves").

House rules that every tool follows
-----------------------------------
* **One organization.** The acting user works inside their own organization (``org_id``); records of other
  organizations do not exist for the tools (``NOT_FOUND``). Tables without ``org_id`` (messages, channel
  members, tags, ...) are reached only through the chat, team or channel they belong to.
* **Who may do what.** Three things are read from the data: the Graph permissions granted to the acting
  user (``user_permissions``), their directory role (``teams_user_roles``) and their memberships (chats,
  teams, channels). A signed-in user reaches the chats, teams and channels they are a member of. A tenant
  administrator (Global Administrator) reaches every team and channel of the organization. The operations
  that Microsoft Graph offers to applications only ask for an application permission among the grants.
* **Results look like Microsoft Graph.** One record is the object itself with an ``@odata.context``; a list
  is ``{"@odata.context", "value": [...]}`` with ``@odata.count`` / ``@odata.nextLink`` where asked for.
  Property names are Graph's (camelCase). An operation that Graph answers with "204 No Content" returns a
  short confirmation that names what was changed.
* **Time.** Moments are stored in UTC without a zone suffix (``2025-01-27T04:12:31.047110``) and returned
  with a ``Z``. "Now" is the episode clock.
* **Soft deletion.** Users, chats, teams, channels, groups and messages are marked as deleted, never erased.
  A deleted record is ``NOT_FOUND`` for every tool except the ones made to restore it.
* **Nothing leaves the environment.** No notification, e-mail, webhook or media stream is sent; what the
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
from urllib.parse import quote_plus

from rlgym_sdk import ToolError, conflict, invalid_transition, not_found, permission_denied, validation_error

GRAPH = "https://graph.microsoft.com/v1.0"
CONTEXT = GRAPH + "/$metadata#"
MEMBER_TYPE = "#microsoft.graph.aadUserConversationMember"
NOT_SENT = "Recorded only: this environment sends no notification, e-mail or webhook and carries no media."
TENANT_ADMIN_ROLES = ("Global Administrator", "Teams Administrator", "Teams Service Administrator")
USER_ADMIN_ROLES = ("Global Administrator", "User Administrator")
GROUP_ADMIN_ROLES = ("Global Administrator", "User Administrator", "Groups Administrator")
WRITE_WORDS = ("ReadWrite", "Create", "Manage", "Send", "Delete", "Submit", "Update", "Initiate", "Join", "AccessMedia", "Migrate", "EnableDisable")

_UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_MOMENT = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:\.(\d{1,7}))?)?)?\s*(Z|z|[+-]\d{2}:?\d{2})?$")
_BIND = re.compile(r"^(?:https?://graph\.microsoft\.com/(?:v1\.0|beta)/)?/?(?:[A-Za-z]+/)*?(?P<kind>[A-Za-z]+)(?:\('(?P<quoted>[^']+)'\)|/(?P<plain>[^/?()]+))$")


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
        return fallback
    return fallback if found is None else found


def _text(value: Any, field: str, *, required: bool = True, limit: int | None = None) -> str | None:
    """A trimmed text argument; an empty one is ``None`` (or an error when it is required)."""
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise validation_error(f"{field} must not be empty.", field=field)
        return None
    if not isinstance(value, str):
        raise validation_error(f"{field} must be text.", field=field)
    text = value.strip()
    if limit is not None and len(text) > limit:
        raise validation_error(f"{field} must be at most {limit} characters long.", field=field, length=len(text))
    return text


def _one_of(value: Any, allowed: tuple[str, ...], field: str) -> str:
    for word in allowed:
        if isinstance(value, str) and value.strip().lower() == word.lower():
            return word
    raise validation_error(f"{field} must be one of: {', '.join(allowed)}.", field=field, value=value, allowed=list(allowed))


def _camel(name: str) -> str:
    parts = name.replace("_datetime", "_date_time").split("_")
    return parts[0] + "".join(part[:1].upper() + part[1:] for part in parts[1:])


def _hex(tk, namespace: str, length: int) -> str:
    return tk.ctx.ids.token(f"teams:{namespace}", length)


def _guid(tk, namespace: str) -> str:
    token = _hex(tk, namespace, 32)
    return f"{token[0:8]}-{token[8:12]}-{token[12:16]}-{token[16:20]}-{token[20:32]}"


def _derived_guid(*parts: Any) -> str:
    """An identifier that follows from stored values (the same input always gives the same id)."""
    token = hashlib.sha256("|".join(str(part) for part in parts).encode("utf-8")).hexdigest()
    return f"{token[0:8]}-{token[8:12]}-{token[12:16]}-{token[16:20]}-{token[20:32]}"


def _b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def _done(message: str, **fields: Any) -> dict[str, Any]:
    """The answer of an operation that Graph answers with "204 No Content"."""
    return {"success": True, "message": message, **fields}


# ---------------------------------------------------------------------------------------------- time
def _moment(value: Any, field: str | None = None) -> datetime | None:
    """An ISO-8601 moment as an aware UTC datetime (no zone is read as UTC). ``field`` makes it mandatory."""
    match = _MOMENT.match(value.strip()) if isinstance(value, str) else None
    if match is None:
        if field is None:
            return None
        raise validation_error(f"{field} must be an ISO-8601 date and time such as 2025-03-30T10:00:00Z.", field=field, value=value)
    year, month, day, hour, minute, second, fraction, zone = match.groups()
    try:
        moment = datetime(int(year), int(month), int(day), int(hour or 0), int(minute or 0), int(second or 0), int((fraction or "0")[:6].ljust(6, "0")), tzinfo=UTC)
    except ValueError:
        if field is None:
            return None
        raise validation_error(f"{field} is not a real date and time.", field=field, value=value) from None
    if zone and zone not in ("Z", "z"):
        digits = zone[1:].replace(":", "")
        shift = timedelta(hours=int(digits[:2]), minutes=int(digits[2:]))
        moment = moment - shift if zone[0] == "+" else moment + shift
    return moment


def _stamp(moment: datetime) -> str:
    """A moment the way the data stores it: UTC, microseconds, no zone suffix."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")


def _now(tk) -> str:
    return _stamp(tk.ctx.now())


def _z(value: Any) -> Any:
    """A stored moment as Graph writes it (with ``Z``)."""
    if isinstance(value, str) and _MOMENT.match(value) and "T" in value and not value.endswith(("Z", "z")) and not re.search(r"[+-]\d{2}:?\d{2}$", value):
        return value + "Z"
    return value


def _obj(tk, table: str, row: dict[str, Any], rename: dict[str, str] | None = None, drop: tuple[str, ...] = ()) -> dict[str, Any]:
    """A stored row with Graph's property names: camelCase, booleans and JSON decoded, hidden columns removed."""
    info = tk.table(table)
    hidden = set(tk.table_options(table).get("hide") or ())
    shown: dict[str, Any] = {}
    for column, value in row.items():
        if column in hidden or column in drop:
            continue
        kind = info.columns[column].kind if column in info.columns else "text"
        if column.endswith("_json") or kind == "json":
            value = _j(value)
        elif kind == "bool" and value is not None:
            value = bool(value)
        elif kind == "datetime":
            value = _z(value)
        name = (rename or {}).get(column) or _camel(column[:-5] if column.endswith("_json") else column)
        shown[name] = value
    return shown


# ======================================================================================================
# OData: $filter, $orderby, $select, $top / $skip, $count
# ======================================================================================================
_TOKEN = re.compile(
    r"\s*(?:(?P<str>'(?:[^']|'')*')"
    r"|(?P<dt>\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|z|[+-]\d{2}:\d{2})?)?)"
    r"|(?P<num>-?\d+(?:\.\d+)?)"
    r"|(?P<name>[A-Za-z_@][\w.@]*(?:/[A-Za-z_@][\w.@]*)*)"
    r"|(?P<punct>[(),:]))"
)
_OPERATORS = ("eq", "ne", "gt", "ge", "lt", "le")


class _Filter:
    """A small OData ``$filter`` reader that tests Graph-shaped objects (dicts) in memory."""

    def __init__(self, text: str, known: set[str] | None, field: str = "_filter") -> None:
        self.field, self.known, self.tokens, self.at = field, known, [], 0
        position, text = 0, text.strip()
        while position < len(text):
            match = _TOKEN.match(text, position)
            if match is None or match.end() == position:
                raise self.error(f"cannot read the expression at: {text[position:position + 20]!r}")
            kind = match.lastgroup or ""
            self.tokens.append((kind, match.group(kind)))
            position = match.end()
        if not self.tokens:
            raise self.error("the expression is empty")
        self.variables: list[str] = []
        self.tree = self.either()
        if self.at != len(self.tokens):
            raise self.error(f"unexpected {self.tokens[self.at][1]!r}")

    def error(self, why: str):  # noqa: ANN201 - ToolError
        return validation_error(f"{self.field} is not a filter this tool can read: {why}.", field=self.field)

    # -- reading
    def peek(self) -> tuple[str, str]:
        return self.tokens[self.at] if self.at < len(self.tokens) else ("end", "")

    def take(self) -> tuple[str, str]:
        token = self.peek()
        if token[0] == "end":
            raise self.error("it ends too early")
        self.at += 1
        return token

    def word(self, *words: str) -> str | None:
        kind, value = self.peek()
        if kind == "name" and value.lower() in words:
            self.at += 1
            return value.lower()
        return None

    def expect(self, symbol: str) -> None:
        if self.take() != ("punct", symbol):
            raise self.error(f"{symbol!r} is missing")

    def either(self) -> tuple:
        node = self.both()
        while self.word("or"):
            node = ("or", node, self.both())
        return node

    def both(self) -> tuple:
        node = self.negation()
        while self.word("and"):
            node = ("and", node, self.negation())
        return node

    def negation(self) -> tuple:
        if self.word("not"):
            return ("not", self.negation())
        if self.peek() == ("punct", "("):
            self.at += 1
            node = self.either()
            self.expect(")")
            return node
        left = self.named(self.operand())
        operator = self.word(*_OPERATORS)
        if operator is None:
            if left[0] not in ("call", "any", "all"):
                raise self.error("a comparison (eq, ne, gt, ge, lt, le) is missing")
            return left
        right = self.operand()
        return ("cmp", operator, left, ("value", right[1]) if right[0] == "word" else right)

    def named(self, node: tuple) -> tuple:
        """The left side of a comparison names a property; a bare word there is a property that does not exist."""
        if node[0] == "word":
            raise self.error(f"{node[1]!r} is not a property that can be filtered" + (f"; properties are: {', '.join(sorted(self.known))}" if self.known else ""))
        return node

    def operand(self) -> tuple:
        kind, value = self.take()
        if kind == "str":
            return ("value", value[1:-1].replace("''", "'"))
        if kind == "dt":
            return ("value", value)
        if kind == "num":
            return ("value", float(value) if "." in value else int(value))
        if kind != "name":
            raise self.error(f"unexpected {value!r}")
        value = re.sub(r"^microsoft\.graph\.\w+/", "", value)  # a type cast in front of a property changes nothing here
        if self.peek() == ("punct", "("):
            self.at += 1
            head, _, last = value.rpartition("/")
            if last.lower() in ("any", "all") and head:
                self.property(head)
                kind, variable = self.take()
                if kind != "name":
                    raise self.error("a lambda needs a variable, as in roles/any(r:r eq 'owner')")
                self.expect(":")
                self.variables.append(variable)
                inner = self.either()
                self.variables.pop()
                self.expect(")")
                return (last.lower(), head, variable, inner)
            if value.lower() not in ("startswith", "endswith", "contains", "tolower", "toupper", "trim"):
                raise self.error(f"the function {value} is not supported (use startswith, endswith, contains, tolower, toupper)")
            arguments = [self.named(self.operand())]
            while self.peek() == ("punct", ","):
                self.at += 1
                following = self.operand()
                arguments.append(("value", following[1]) if following[0] == "word" else following)
            self.expect(")")
            return ("call", value.lower(), arguments)
        if value.lower() in ("true", "false"):
            return ("value", value.lower() == "true")
        if value.lower() == "null":
            return ("value", None)
        first = value.split("/")[0]
        if first in self.variables or self.known is None or first in self.known:
            return ("prop", value)
        if "/" in value:
            raise self.error(f"{first!r} is not a property that can be filtered; properties are: {', '.join(sorted(self.known))}")
        return ("word", value)  # a bare word such as  membershipType eq private

    def property(self, path: str) -> None:
        first = path.split("/")[0]
        if self.known is not None and first not in self.known and first not in self.variables:
            raise self.error(f"{first!r} is not a property that can be filtered; properties are: {', '.join(sorted(self.known))}")

    def comparisons(self, node: tuple | None = None) -> list[tuple[str, str]]:
        """Every ``property operator value`` of the expression as (property, operator); ``and`` / ``or`` appear as ("", "and")."""
        node = self.tree if node is None else node
        if node[0] in ("and", "or"):
            return [("", node[0]), *self.comparisons(node[1]), *self.comparisons(node[2])]
        if node[0] == "not":
            return [("", "not"), *self.comparisons(node[1])]
        if node[0] == "cmp":
            return [(node[2][1] if node[2][0] == "prop" else "", node[1])]
        return [(node[1] if node[0] in ("any", "all") else "", node[0])]

    # -- testing
    def test(self, item: Any) -> bool:
        return bool(self.value(self.tree, item, {}))

    def value(self, node: tuple, item: Any, bound: dict[str, Any]) -> Any:
        kind = node[0]
        if kind == "value":
            return node[1]
        if kind == "prop":
            return _path(item, node[1], bound)
        if kind == "or":
            return bool(self.value(node[1], item, bound)) or bool(self.value(node[2], item, bound))
        if kind == "and":
            return bool(self.value(node[1], item, bound)) and bool(self.value(node[2], item, bound))
        if kind == "not":
            return not self.value(node[1], item, bound)
        if kind == "cmp":
            return _compare(node[1], self.value(node[2], item, bound), self.value(node[3], item, bound))
        if kind in ("any", "all"):
            members = _path(item, node[1], bound)
            members = members if isinstance(members, list) else []
            results = [bool(self.value(node[3], item, {**bound, node[2]: member})) for member in members]
            return any(results) if kind == "any" else all(results)
        name, arguments = node[1], [self.value(argument, item, bound) for argument in node[2]]
        if name in ("tolower", "toupper", "trim"):
            text = arguments[0]
            if not isinstance(text, str):
                return text
            return text.lower() if name == "tolower" else text.upper() if name == "toupper" else text.strip()
        if len(arguments) != 2:
            raise self.error(f"{name} takes two arguments")
        whole, part = arguments
        if isinstance(whole, list):
            return name == "contains" and any(str(member).lower() == str(part).lower() for member in whole)
        if whole is None or part is None:
            return False
        whole, part = str(whole).lower(), str(part).lower()
        return whole.startswith(part) if name == "startswith" else whole.endswith(part) if name == "endswith" else part in whole


def _path(item: Any, path: str, bound: dict[str, Any] | None = None) -> Any:
    parts = path.split("/")
    if bound and parts[0] in bound:
        item, parts = bound[parts[0]], parts[1:]
    for part in parts:
        item = item.get(part) if isinstance(item, dict) else None
    return item


def _compare(operator: str, left: Any, right: Any) -> bool:
    if isinstance(left, list):
        return any(_compare(operator, member, right) for member in left) if operator == "eq" else not any(_compare("eq", member, right) for member in left) if operator == "ne" else False
    if left is None or right is None:
        return (left is None and right is None) if operator == "eq" else (left is not None or right is not None) if operator == "ne" else False
    if isinstance(left, str) and isinstance(right, str):
        first, second = _moment(left), _moment(right)
        if first is not None and second is not None:
            left, right = first, second
        else:
            left, right = left.lower(), right.lower()
    elif isinstance(left, bool) or isinstance(right, bool):
        left, right = str(left).lower(), str(right).lower()
    elif isinstance(left, (int, float)) and isinstance(right, str) or isinstance(left, str) and isinstance(right, (int, float)):
        left, right = str(left), str(right)
    elif isinstance(left, dict) or isinstance(right, dict):
        return False
    try:
        return {"eq": left == right, "ne": left != right, "gt": left > right, "ge": left >= right, "lt": left < right, "le": left <= right}[operator]
    except TypeError:
        return False


def _known(items: list[dict[str, Any]], extra: tuple[str, ...] = ()) -> set[str] | None:
    return ({key for key in items[0] if not key.startswith("@")} | set(extra)) if items else None


def _filtered(items: list[dict[str, Any]], text: Any, *, field: str = "_filter", extra: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    if text in (None, "") or not str(text).strip():
        return items
    reader = _Filter(str(text), _known(items, extra), field)
    return [item for item in items if reader.test(item)]


def _ordered(items: list[dict[str, Any]], text: Any, *, field: str = "_orderby") -> list[dict[str, Any]]:
    if text in (None, "") or not str(text).strip():
        return items
    known = _known(items)
    keys: list[tuple[str, bool]] = []
    for part in str(text).split(","):
        words = part.split()
        if not words or len(words) > 2 or (len(words) == 2 and words[1].lower() not in ("asc", "desc")):
            raise validation_error(f"{field} must be written like 'displayName asc' or 'createdDateTime desc'.", field=field, value=text)
        if known is not None and words[0].split("/")[0] not in known:
            raise validation_error(f"{field}: {words[0]!r} is not a property of these records; properties are: {', '.join(sorted(known))}.", field=field)
        keys.append((words[0], len(words) == 2 and words[1].lower() == "desc"))

    def rank(item: dict[str, Any], name: str) -> tuple:
        value = _path(item, name)
        if value is None:
            return (1, "")
        if isinstance(value, bool):
            return (0, int(value))
        if isinstance(value, (int, float)):
            return (0, value)
        return (0, str(value).lower())

    result = list(items)
    for name, descending in reversed(keys):
        try:
            result.sort(key=lambda item, name=name: rank(item, name), reverse=descending)
        except TypeError:
            result.sort(key=lambda item, name=name: str(rank(item, name)), reverse=descending)
    return result


def _fields(text: Any, field: str = "_select") -> list[str] | None:
    if text in (None, "") or not str(text).strip():
        return None
    names = [name.strip() for name in str(text).split(",") if name.strip()]
    if not names:
        raise validation_error(f"{field} must be a comma-separated list of property names.", field=field)
    return names


def _picked(item: dict[str, Any], names: list[str] | None, *, field: str = "_select", keep: tuple[str, ...] = ()) -> dict[str, Any]:
    """Only the properties ``names`` asks for (plus ``keep``, the ones Graph always returns)."""
    if names is None:
        return item
    unknown = [name for name in names if name not in item]
    if unknown:
        allowed = sorted(key for key in item if not key.startswith("@"))
        raise validation_error(f"{field}: {', '.join(unknown)} is not a property of this record; properties are: {', '.join(allowed)}.", field=field, unknown=unknown)
    return {key: value for key, value in item.items() if key in names or key in keep}


def _expanded(text: Any, allowed: tuple[str, ...], field: str = "_expand") -> list[str]:
    if text in (None, "") or not str(text).strip():
        return []
    names = [re.sub(r"\(.*\)$", "", name.strip()) for name in re.split(r",(?![^(]*\))", str(text)) if name.strip()]
    wrong = [name for name in names if name not in allowed]
    if wrong:
        raise validation_error(f"{field} supports only: {', '.join(allowed) or 'nothing'}.", field=field, value=text, allowed=list(allowed))
    return names


def _listing(
    context: str,
    items: list[dict[str, Any]],
    *,
    top: Any = None,
    skip: Any = None,
    count: Any = None,
    select: Any = None,
    default_top: int | None = None,
    keep: tuple[str, ...] = (),
    link: str | None = None,
    always_count: bool = False,
) -> dict[str, Any]:
    """One page of ``items`` in the shape of a Graph collection."""
    start = int(skip or 0)
    size = int(top) if top is not None else default_top
    page = items[start : start + size] if size is not None else items[start:]
    names = _fields(select)
    result: dict[str, Any] = {"@odata.context": CONTEXT + context}
    if count or always_count:
        result["@odata.count"] = len(items)
    result["value"] = [_picked(item, names, keep=keep) for item in page]
    if size is not None and start + size < len(items) and link:
        result["@odata.nextLink"] = f"{GRAPH}/{link}{'&' if '?' in link else '?'}$skip={start + size}&$top={size}"
    return result


def _single(context: str, item: dict[str, Any], select: Any = None, keep: tuple[str, ...] = ()) -> dict[str, Any]:
    return {"@odata.context": CONTEXT + context, **_picked(item, _fields(select), keep=keep)}


# ======================================================================================================
# Who is acting, and what they may reach
# ======================================================================================================
def _me(tk) -> dict[str, Any]:
    """The acting user: organization, tenant, directory role and granted Graph permissions (read once per call)."""
    cached = getattr(tk, "_teams_actor", None)
    if cached is not None:
        return cached
    user_id = tk.principal_id()
    row = tk.get("teams_users", user_id, scoped=False)
    if row is None or row.get("soft_deleted"):
        raise permission_denied("The signed-in account does not exist or was deleted.")
    if not row.get("account_enabled"):
        raise permission_denied("The signed-in account is disabled.")
    org_id = tk.principal.record.get("org_id") or row.get("org_id")
    org = tk.db.one("SELECT * FROM teams_orgs WHERE org_id = :org", {"org": org_id}) if org_id else None
    if org is None or org.get("soft_deleted"):
        raise permission_denied("The organization of the signed-in account does not exist or was deleted.")
    role = tk.db.one("SELECT role_name FROM teams_user_roles WHERE user_id = :user", {"user": user_id})
    role_name = (role or {}).get("role_name") or "User"
    grants = frozenset(str(item["permission_id"]) for item in tk.db.query("SELECT permission_id FROM user_permissions WHERE user_id = :user", {"user": user_id}))
    actor = {
        "id": user_id,
        "row": row,
        "name": row.get("display_name"),
        "org": org_id,
        "tenant": org.get("tenant_id"),
        "domain": org.get("domain_name"),
        "role": role_name,
        "admin": role_name in TENANT_ADMIN_ROLES and tk.principal.has("tenant:admin"),
        "user_admin": role_name in USER_ADMIN_ROLES and tk.principal.has("directory:users"),
        "group_admin": role_name in GROUP_ADMIN_ROLES and tk.principal.has("directory:groups"),
        "grants": grants,
    }
    tk._teams_actor = actor
    return actor


def _holds(actor: dict[str, Any], families: tuple[str, ...], *, write: bool = False, kind: str | None = None, word: str | None = None) -> bool:
    """Whether the acting user was granted a Graph permission of one of ``families`` (``Chat``, ``TeamMember``, ...)."""
    for grant in actor["grants"]:
        name, _, sort = grant.partition(":")
        if name.split(".")[0] not in families or (kind is not None and sort != kind):
            continue
        if write and not any(part in name for part in WRITE_WORDS):
            continue
        if word is not None and word not in name:
            continue
        return True
    return False


def _need(tk, families: tuple[str, ...], *, write: bool = False, kind: str | None = None, word: str | None = None, what: str | None = None) -> dict[str, Any]:
    """The acting user must hold a matching Graph permission; ``kind`` asks for a delegated or an application one."""
    actor = _me(tk)
    if _holds(actor, families, write=write, kind=kind, word=word):
        return actor
    wanted = [f"{family}.{word or ('ReadWrite' if write else 'Read')}" for family in families]
    sort = f"{kind} " if kind else ""
    if kind == "application" and what:
        raise permission_denied(f"{what} takes application permissions only, and the signed-in user was granted no application permission for it ({', '.join(wanted)}).", required=wanted, permission_type=kind)
    raise permission_denied(f"The signed-in user was granted no {sort}Microsoft Graph permission for this ({', '.join(wanted)}).", required=wanted, permission_type=kind or "any")


def _tenant_admin(tk, what: str) -> dict[str, Any]:
    actor = _me(tk)
    if not actor["admin"]:
        raise permission_denied(f"{what} is reserved for tenant administrators (Global Administrator).", role=actor["role"])
    return actor


# ------------------------------------------------------------------------------------------- references
def _bound(value: Any, kinds: tuple[str, ...], field: str) -> str:
    """The id inside an OData reference: ``https://graph.microsoft.com/v1.0/users('id')``, ``users/id`` or the bare id."""
    text = _text(value, field) or ""
    if "/" not in text and "(" not in text:
        return text
    match = _BIND.match(text.rstrip("/"))
    if match is None or match.group("kind") not in kinds:
        raise validation_error(f"{field} must be a reference such as {GRAPH}/{kinds[0]}('<id>') or the bare id.", field=field, value=value)
    return match.group("quoted") or match.group("plain")


def _user(tk, reference: Any, field: str = "userId", *, deleted: bool = False, missing: str | None = None) -> dict[str, Any]:
    """A user of the acting organization by id or userPrincipalName (deleted users only when asked for)."""
    actor = _me(tk)
    text = _text(reference, field) or ""
    rows = tk.db.query(
        "SELECT * FROM teams_users WHERE org_id = :org AND (user_id = :ref OR LOWER(user_principal_name) = LOWER(:ref)) ORDER BY user_id",
        {"org": actor["org"], "ref": text},
    )
    rows = [row for row in rows if bool(row.get("soft_deleted")) == deleted]
    if not rows:
        raise not_found(missing or ("deleted user" if deleted else "user"), text, field=field)
    return rows[0]


def _user_by_either(tk, user_id: Any, upn: Any, *, deleted: bool = False) -> dict[str, Any]:
    """The user named by ``userId`` and/or ``userPrincipalName`` (both given: they must name the same user)."""
    if user_id in (None, "") and upn in (None, ""):
        raise validation_error("Give userId or userPrincipalName.", field="userId")
    first = _user(tk, user_id, "userId", deleted=deleted) if user_id not in (None, "") else None
    second = _user(tk, upn, "userPrincipalName", deleted=deleted) if upn not in (None, "") else None
    if first is not None and second is not None and first["user_id"] != second["user_id"]:
        raise validation_error("userId and userPrincipalName name two different users.", field="userPrincipalName")
    return first or second  # type: ignore[return-value]


def _bound_user(tk, value: Any, field: str) -> dict[str, Any]:
    return _user(tk, _bound(value, ("users", "directoryObjects"), field), field)


def _app(tk, value: Any, field: str = "teamsApp_odata_bind") -> dict[str, Any]:
    """An app of the organization's catalog, named by a teamsApps reference or its id."""
    app_id = _bound(value, ("teamsApps",), field)
    rows = tk.db.query("SELECT * FROM teams_apps WHERE org_id = :org AND app_id = :app", {"org": _me(tk)["org"], "app": app_id})
    if not rows:
        raise not_found("Teams app", app_id, field=field)
    return rows[0]


def _identity(tk, user: dict[str, Any]) -> dict[str, Any]:
    return {"@odata.type": "#microsoft.graph.identity", "id": user["user_id"], "displayName": user.get("display_name"), "tenantId": _me(tk)["tenant"]}


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _next_row_id(tk, table: str) -> int:
    """The next number of a table that numbers its rows (``id`` INTEGER)."""
    return int(tk.db.scalar(f'SELECT COALESCE(MAX(id), 0) + 1 FROM "{table}"') or 1)


def _flag(value: Any, field: str) -> bool:
    if not isinstance(value, bool):
        raise validation_error(f"{field} must be true or false.", field=field)
    return value


def _strings(value: Any, field: str, *, limit: int | None = None) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise validation_error(f"{field} must be a list of texts.", field=field)
    items = [item.strip() for item in value if item.strip()]
    if limit is not None and len(items) > limit:
        raise validation_error(f"{field} takes at most {limit} entries.", field=field, count=len(items))
    return items


# ======================================================================================================
# Users
# ======================================================================================================
USER_DEFAULT_SELECT = "businessPhones,displayName,givenName,id,jobTitle,mail,mobilePhone,officeLocation,preferredLanguage,surname,userPrincipalName"
USER_RENAME = {"user_id": "id", "created_at": "createdDateTime", "updated_at": "lastModifiedDateTime"}
# argument -> (column, kind, limit)
USER_FIELDS: dict[str, tuple[str, str, int | None]] = {
    "displayName": ("display_name", "text", 256),
    "givenName": ("given_name", "text", 128),
    "surname": ("surname", "text", 128),
    "jobTitle": ("job_title", "text", 128),
    "mail": ("mail", "email", 320),
    "businessPhones": ("business_phones", "list", 10),
    "mobilePhone": ("mobile_phone", "text", 64),
    "officeLocation": ("office_location", "text", 128),
    "preferredLanguage": ("preferred_language", "text", 10),
    "accountEnabled": ("account_enabled", "flag", None),
    "mailNickname": ("mail_nickname", "text", 64),
    "department": ("department", "text", 128),
    "companyName": ("company_name", "text", 128),
    "usageLocation": ("usage_location", "text", 10),
    "city": ("city", "text", 128),
    "state": ("state", "text", 128),
    "country": ("country", "text", 128),
    "streetAddress": ("street_address", "text", 256),
    "postalCode": ("postal_code", "text", 64),
    "employeeId": ("employee_id", "text", 16),
    "employeeType": ("employee_type", "text", 128),
    "userType": ("user_type", "choice", None),
    "employeeHireDate": ("employee_hire_date", "moment", None),
    "otherMails": ("other_mails", "emails", 250),
    "aboutMe": ("about_me", "text", None),
    "birthday": ("birthday", "moment", None),
    "interests": ("interests", "list", None),
    "skills": ("skills", "list", None),
    "mySite": ("my_site", "url", 512),
    "preferredName": ("preferred_name", "text", 128),
    "faxNumber": ("fax_number", "text", 64),
    "ageGroup": ("age_group", "choice", None),
    "isResourceAccount": ("is_resource_account", "flag", None),
    "pastProjects": ("past_projects", "list", None),
    "responsibilities": ("responsibilities", "list", None),
    "schools": ("schools", "list", None),
    "employeeOrgData": ("employee_org_data", "orgdata", None),
}
USER_CHOICES = {"userType": ("Member", "Guest"), "ageGroup": ("Minor", "NotAdult", "Adult")}
USER_REQUIRED = ("displayName", "mailNickname", "accountEnabled", "userType")
USER_ADMIN_ONLY = ("accountEnabled", "userType", "isResourceAccount")


def _user_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    shown = _obj(tk, "teams_users", row, USER_RENAME)
    data = shown.get("employeeOrgData")
    if isinstance(data, dict):
        shown["employeeOrgData"] = {"division": data.get("division"), "costCenter": data.get("cost_center", data.get("costCenter"))}
    return shown


def _user_value(name: str, value: Any) -> Any:
    """One user property as the database stores it (``None`` clears it)."""
    column, kind, limit = USER_FIELDS[name]
    if kind == "flag":
        return int(_flag(value, name))
    if kind in ("list", "emails"):
        items = _strings(value, name, limit=limit)
        if kind == "emails" and any(not _EMAIL.match(item) for item in items):
            raise validation_error(f"{name} must hold e-mail addresses.", field=name)
        return _dump(items)
    if kind == "orgdata":
        if not isinstance(value, dict):
            raise validation_error(f"{name} must be an object with costCenter and division.", field=name)
        if not value:
            return None
        return _dump({"division": _text(value.get("division"), f"{name}.division", required=False), "cost_center": _text(value.get("costCenter"), f"{name}.costCenter", required=False)})
    text = _text(value, name, required=False, limit=limit)
    if text is None:
        return None
    if kind == "choice":
        return _one_of(text, USER_CHOICES[name], name)
    if kind == "email" and not _EMAIL.match(text):
        raise validation_error(f"{name} must be an e-mail address.", field=name, value=value)
    if kind == "url" and not re.match(r"^https?://\S+$", text):
        raise validation_error(f"{name} must be a web address starting with http:// or https://.", field=name, value=value)
    if kind == "moment":
        return _stamp(_moment(text, name))
    return text


def list_users(tk, _top=100, _skip=0, _filter=None, _orderby=None, _select=None, _count=False, **_ignored):
    """GET /users - the users of the acting user's organization (deleted users are left out)."""
    actor = _need(tk, ("User", "Directory"))
    rows = tk.db.query("SELECT * FROM teams_users WHERE org_id = :org AND COALESCE(soft_deleted, 0) = 0 ORDER BY display_name, user_id", {"org": actor["org"]})
    items = _ordered(_filtered([_user_out(tk, row) for row in rows], _filter), _orderby)
    return _listing("users", items, top=_top, skip=_skip, count=_count, select=_select or USER_DEFAULT_SELECT, link="users")


def get_user(tk, userId=None, userPrincipalName=None, _select=None, **_ignored):
    """GET /users/{id | userPrincipalName}."""
    _need(tk, ("User", "Directory"))
    row = _user_by_either(tk, userId, userPrincipalName)
    return _single("users/$entity", _user_out(tk, row), _select)


def create_user(tk, userPrincipalName, displayName, accountEnabled, mailNickname, passwordProfile, **fields):
    """POST /users. The password profile is checked and then dropped: this environment keeps no passwords."""
    actor = _need(tk, ("User", "Directory"), write=True)
    if not actor["user_admin"]:
        raise permission_denied("Only a Global Administrator or User Administrator may create users.", role=actor["role"])
    fields.pop("access_token", None)
    unknown = [name for name in fields if name not in USER_FIELDS or name == "isResourceAccount"]
    if unknown:
        raise validation_error(f"Unknown user properties: {', '.join(sorted(unknown))}.", unknown=sorted(unknown))
    upn = _text(userPrincipalName, "userPrincipalName", limit=320)
    if not _EMAIL.match(upn):
        raise validation_error("userPrincipalName must look like an e-mail address (name@domain).", field="userPrincipalName", value=userPrincipalName)
    if actor["domain"] and upn.split("@", 1)[1].lower() != str(actor["domain"]).lower():
        raise validation_error(f"userPrincipalName must be in the organization's verified domain ({actor['domain']}).", field="userPrincipalName", value=upn, domain=actor["domain"])
    if not isinstance(passwordProfile, dict) or not isinstance(passwordProfile.get("password"), str) or not passwordProfile["password"]:
        raise validation_error("passwordProfile needs a password.", field="passwordProfile")
    values: dict[str, Any] = {"display_name": _text(displayName, "displayName", limit=256), "mail_nickname": _text(mailNickname, "mailNickname", limit=64), "account_enabled": int(_flag(accountEnabled, "accountEnabled")), "user_type": "Member"}
    for name, value in fields.items():
        if value is not None:
            values[USER_FIELDS[name][0]] = _user_value(name, value)
    if not values.get("user_type"):
        values["user_type"] = "Member"
    if tk.db.exists("SELECT 1 FROM teams_users WHERE org_id = :org AND LOWER(user_principal_name) = LOWER(:upn)", {"org": actor["org"], "upn": upn}):
        raise conflict(f"A user with the userPrincipalName {upn} already exists in this organization (deleted users keep their name).", field="userPrincipalName", value=upn)
    now = _now(tk)
    row = {
        "user_id": _guid(tk, "user"),
        "org_id": actor["org"],
        "user_principal_name": upn,
        "business_phones": "[]",
        "other_mails": "[]",
        "on_premises_sync_enabled": 0,
        "identities": _dump([{"signInType": "userPrincipalName", "issuer": upn.split("@", 1)[1], "issuerAssignedId": upn}]),
        "is_resource_account": 0,
        "last_password_change_datetime": now,
        "created_at": now,
        "updated_at": now,
        "soft_deleted": 0,
        **values,
    }
    tk.db.insert("teams_users", row)
    return _single("users/$entity", _user_out(tk, tk.db.get("teams_users", row["user_id"], column="user_id")))


def update_user(tk, userId=None, userPrincipalName=None, **fields):
    """PATCH /users/{id | userPrincipalName}. An empty text clears a property; the userPrincipalName never changes."""
    actor = _need(tk, ("User", "Directory"), write=True)
    fields.pop("access_token", None)
    row = _user_by_either(tk, userId, userPrincipalName)
    unknown = [name for name in fields if name not in USER_FIELDS]
    if unknown:
        raise validation_error(f"Unknown user properties: {', '.join(sorted(unknown))}.", unknown=sorted(unknown))
    if not fields:
        raise validation_error("Give at least one property to change.")
    own = row["user_id"] == actor["id"]
    if not actor["user_admin"] and not own:
        raise permission_denied("Only a Global Administrator or User Administrator may change another user's profile.", role=actor["role"])
    if not actor["user_admin"] and any(name in USER_ADMIN_ONLY for name in fields):
        raise permission_denied(f"Only a Global Administrator or User Administrator may change {', '.join(USER_ADMIN_ONLY)}.", role=actor["role"])
    changes: dict[str, Any] = {}
    for name, value in fields.items():
        stored = None if value is None else _user_value(name, value)
        if stored is None and name in USER_REQUIRED:
            raise validation_error(f"{name} cannot be cleared.", field=name)
        changes[USER_FIELDS[name][0]] = stored
    if own and changes.get("account_enabled") == 0:
        raise conflict("The signed-in user cannot disable their own account.", field="accountEnabled")
    changes["updated_at"] = _now(tk)
    tk.db.update("teams_users", changes, {"user_id": row["user_id"]})
    return _single("users/$entity", _user_out(tk, tk.db.get("teams_users", row["user_id"], column="user_id")))


def delete_user(tk, userId=None, userPrincipalName=None, **_ignored):
    """DELETE /users/{id | userPrincipalName}: a soft delete. Memberships and messages stay as they are."""
    actor = _need(tk, ("User", "Directory"), write=True)
    row = _user_by_either(tk, userId, userPrincipalName)
    if not actor["user_admin"]:
        raise permission_denied("Only a Global Administrator or User Administrator may delete users.", role=actor["role"])
    if row["user_id"] == actor["id"]:
        raise conflict("The signed-in user cannot delete their own account.", field="userId")
    tk.db.update("teams_users", {"soft_deleted": 1, "updated_at": _now(tk)}, {"user_id": row["user_id"]})
    return _done(f"User {row['user_principal_name']} was deleted (soft delete). restore_user brings the account back.", id=row["user_id"], userPrincipalName=row["user_principal_name"], softDeleted=True)


def restore_user(tk, userId=None, userPrincipalName=None, **_ignored):
    """POST /users/{id | userPrincipalName}/restore: only a soft-deleted user can be restored."""
    actor = _need(tk, ("User", "Directory"), write=True)
    if userId in (None, "") and userPrincipalName in (None, ""):
        raise validation_error("Give userId or userPrincipalName.", field="userId")
    if not actor["user_admin"]:
        raise permission_denied("Only a Global Administrator or User Administrator may restore users.", role=actor["role"])
    row = _user_by_either(tk, userId, userPrincipalName, deleted=True)
    tk.db.update("teams_users", {"soft_deleted": 0, "updated_at": _now(tk)}, {"user_id": row["user_id"]})
    return _single("users/$entity", _user_out(tk, tk.db.get("teams_users", row["user_id"], column="user_id")))


# ======================================================================================================
# Chats
# ======================================================================================================
CHAT_READ = ("Chat", "ChatMember", "ChatMessage")
REACTION_LIMIT = 64


def _zdeep(value: Any) -> Any:
    """Stored JSON with every ``...DateTime`` inside it written the Graph way (with ``Z``)."""
    if isinstance(value, list):
        return [_zdeep(item) for item in value]
    if isinstance(value, dict):
        return {key: _z(item) if key.endswith("DateTime") and isinstance(item, str) else _zdeep(item) for key, item in value.items()}
    return value


def _token(payload: dict[str, Any]) -> str:
    return base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")).decode("ascii").rstrip("=")


def _untoken(text: Any, field: str) -> dict[str, Any]:
    try:
        raw = str(text)
        found = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        found = None
    if not isinstance(found, dict):
        raise validation_error(f"{field} is not a token this tool handed out.", field=field)
    return found


def _chat_row(tk, chat_id: Any, *, deleted: bool = False, field: str = "chatId") -> dict[str, Any]:
    text = _text(chat_id, field) or ""
    row = tk.db.one("SELECT * FROM chats WHERE org_id = :org AND chat_id = :chat", {"org": _me(tk)["org"], "chat": text})
    if row is None or bool(row.get("soft_delete")) != deleted:
        raise not_found("deleted chat" if deleted else "chat", text, field=field)
    return row


def _chat_members(tk, chat_id: str) -> list[dict[str, Any]]:
    return tk.db.query("SELECT * FROM chat_members WHERE chat_id = :chat ORDER BY id", {"chat": chat_id})


def _open_chat(tk, chat_id: Any, families: tuple[str, ...] = CHAT_READ, *, write: bool = False, user: Any = None, selector: str | None = None) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """The chat, the acting user and the membership through which it is reached.

    Without ``user`` it is the signed-in user's own chat (delegated permission, membership required). With
    ``user`` the call runs with application permissions in the context of that user, who must be a member.
    """
    actor = _me(tk)
    if user not in (None, ""):
        _need(tk, families, write=write, kind="application")
        subject = _user(tk, user, selector or "userId")["user_id"]
    else:
        _need(tk, families, write=write, kind="delegated")
        subject = actor["id"]
    chat = _chat_row(tk, chat_id)
    member = tk.db.one("SELECT * FROM chat_members WHERE chat_id = :chat AND user_id = :user", {"chat": chat["chat_id"], "user": subject})
    if member is None and user not in (None, ""):
        raise not_found("chat", chat["chat_id"], user=subject, reason="the chat is not one of that user's chats")
    if member is None:
        hint = f" With application permissions, name a member of the chat in {selector}." if selector else ""
        raise permission_denied(f"The signed-in user is not a member of this chat.{hint}", chatId=chat["chat_id"])
    return chat, actor, member


def _chat_member_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    user = tk.db.one("SELECT mail FROM teams_users WHERE user_id = :user", {"user": row["user_id"]}) or {}
    return {
        "@odata.type": MEMBER_TYPE,
        "id": str(row["id"]),
        "roles": _j(row.get("roles"), []),
        "displayName": row.get("display_name"),
        "userId": row["user_id"],
        "email": user.get("mail"),
        "tenantId": row.get("tenant_id"),
        "visibleHistoryStartDateTime": _z(row.get("visible_history_start_datetime")),
    }


def _chat_out(tk, row: dict[str, Any], *, members: bool = True) -> dict[str, Any]:
    tenant = _me(tk)["tenant"]
    shown = {
        "id": row["chat_id"],
        "topic": row.get("topic"),
        "createdDateTime": _z(row.get("created_at")),
        "lastUpdatedDateTime": _z(row.get("updated_at")),
        "chatType": row.get("chat_type"),
        "webUrl": f"https://teams.microsoft.com/l/chat/{row['chat_id']}/0?tenantId={tenant}",
        "tenantId": tenant,
    }
    if members:
        shown["members"] = [_chat_member_out(tk, member) for member in _chat_members(tk, row["chat_id"])]
    return shown


def _message_out(row: dict[str, Any], *, retained: bool = False) -> dict[str, Any]:
    """A chat or channel message as Graph's chatMessage. A deleted message keeps its place but not its content."""

    def one(column: str) -> Any:
        found = _j(row.get(column))
        return _zdeep(found) if isinstance(found, dict) and found else None

    def many(column: str) -> list[Any]:
        found = _j(row.get(column))
        return _zdeep(found) if isinstance(found, list) else []

    hidden = row.get("deleted_datetime") is not None and not retained
    body = one("body_json") or {"content": None, "contentType": "text"}
    in_channel = "channel_id" in row
    return {
        "id": row["message_id"],
        "replyToId": row.get("reply_to_id"),
        "etag": row.get("etag"),
        "messageType": row.get("message_type"),
        "createdDateTime": _z(row.get("created_datetime")),
        "lastModifiedDateTime": _z(row.get("last_modified_datetime")),
        "lastEditedDateTime": _z(row.get("last_edited_datetime")),
        "deletedDateTime": _z(row.get("deleted_datetime")),
        "subject": None if hidden else row.get("subject"),
        "summary": None if hidden else row.get("summary"),
        "chatId": None if in_channel else row.get("chat_id"),
        "importance": row.get("importance"),
        "locale": row.get("locale"),
        "webUrl": row.get("web_url"),
        "channelIdentity": {"teamId": row.get("team_id"), "channelId": row.get("channel_id")} if in_channel else one("channel_identity_json"),
        "policyViolation": one("policy_violation_json"),
        "eventDetail": one("event_detail_json"),
        "from": one("from_json"),
        "body": {"content": "", "contentType": body.get("contentType") or "text"} if hidden else body,
        "attachments": [] if hidden else many("attachments_json"),
        "mentions": [] if hidden else many("mentions_json"),
        "reactions": many("reactions_json"),
        "messageHistory": many("message_history_json"),
        "onBehalfOf": one("on_behalf_of_json"),
    }


def _sender(actor: dict[str, Any]) -> dict[str, Any]:
    return {"id": actor["id"], "displayName": actor["name"], "userIdentityType": "aadUser"}


def _sent_by(row: dict[str, Any]) -> Any:
    return ((_j(row.get("from_json")) or {}).get("user") or {}).get("id")


def _own_ids(tk, actor: dict[str, Any]) -> set[str]:
    """The ids under which the data names the acting user: the user id, and in channel messages the id of a team membership."""
    return {actor["id"]} | {key for key, entry in _memberships(tk).items() if entry.get("userId") == actor["id"]}


def _is_sender(tk, actor: dict[str, Any], message: dict[str, Any]) -> bool:
    return _sent_by(message) in _own_ids(tk, actor)


def _message_body(body: Any, field: str = "body") -> dict[str, Any]:
    if not isinstance(body, dict) or not isinstance(body.get("content"), str) or not body["content"].strip():
        raise validation_error(f"{field}.content must hold the text of the message.", field=f"{field}.content")
    kind = _one_of(body.get("contentType") or "text", ("text", "html"), f"{field}.contentType")
    return {"content": body["content"], "contentType": kind}


def _attachments(tk, value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
        raise validation_error("attachments must be a list of attachment objects.", field="attachments")
    return [{**item, "id": item.get("id") or _guid(tk, "attachment")} for item in value]


def _mentions(tk, value: Any) -> list[dict[str, Any]]:
    """Mentions as given; a mentioned user must be a user of the organization (the display name comes from the directory)."""
    if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
        raise validation_error("mentions must be a list of mention objects.", field="mentions")
    kept = []
    for position, item in enumerate(value):
        mention = {**item, "id": item.get("id", position)}
        target = (item.get("mentioned") or {}).get("user") if isinstance(item.get("mentioned"), dict) else None
        if isinstance(target, dict) and target.get("id"):
            user = _user(tk, target["id"], "mentions.mentioned.user.id")
            mention["mentioned"] = {**item["mentioned"], "user": {"userIdentityType": "aadUser", **target, "id": user["user_id"], "displayName": user.get("display_name")}}
            mention.setdefault("mentionText", user.get("display_name"))
        kept.append(mention)
    return kept


def _policy_violation(tk, value: Any) -> dict[str, Any]:
    """A policy violation is set by a compliance application, never by the sender."""
    if not isinstance(value, dict):
        raise validation_error("policyViolation must be an object.", field="policyViolation")
    actor = _me(tk)
    if not (_holds(actor, ("Chat", "ChannelMessage"), kind="application", word="UpdatePolicyViolation") or _holds(actor, ("Chat",), kind="application", word="ReadWrite.All")):
        raise permission_denied("policyViolation can be set with application permissions only (Chat.UpdatePolicyViolation.All).", required=["Chat.UpdatePolicyViolation.All"])
    return value


def _message_rows_of_user(tk, user_id: str) -> list[dict[str, Any]]:
    return tk.db.query(
        "SELECT m.* FROM chat_messages m JOIN chats c ON c.chat_id = m.chat_id JOIN chat_members cm ON cm.chat_id = c.chat_id AND cm.user_id = :user "
        "WHERE c.org_id = :org AND COALESCE(c.soft_delete, 0) = 0 ORDER BY m.created_datetime, m.id",
        {"org": _me(tk)["org"], "user": user_id},
    )


def _chat_message_row(tk, chat: dict[str, Any], message_id: Any, field: str = "messageId") -> dict[str, Any]:
    text = _text(message_id, field) or ""
    row = tk.db.one("SELECT * FROM chat_messages WHERE chat_id = :chat AND message_id = :message", {"chat": chat["chat_id"], "message": text})
    if row is None:
        raise not_found("chat message", text, field=field, chatId=chat["chat_id"])
    return row


# ----------------------------------------------------------------------------------------- chats
def create_chat(tk, chatType, members, topic=None, installedApps=None, **_ignored):
    """POST /chats. A one-on-one chat that already exists between the two members is returned, not created again."""
    actor = _need(tk, ("Chat",), write=True, kind="delegated")
    kind = _one_of(chatType, ("oneOnOne", "group"), "chatType")
    if not isinstance(members, list) or len(members) < 2:
        raise validation_error("members must list at least two members.", field="members")
    people: list[tuple[dict[str, Any], list[str]]] = []
    for position, member in enumerate(members):
        if not isinstance(member, dict):
            raise validation_error("Each member must be an object.", field=f"members[{position}]")
        if member.get("_odata_type", MEMBER_TYPE) != MEMBER_TYPE:
            raise validation_error(f"members[{position}]._odata_type must be {MEMBER_TYPE}.", field=f"members[{position}]._odata_type")
        user = _bound_user(tk, member.get("user_odata_bind"), f"members[{position}].user_odata_bind")
        if not user.get("account_enabled"):
            raise validation_error(f"{user['display_name']} has a disabled account and cannot be added to a chat.", field=f"members[{position}].user_odata_bind")
        roles = [_one_of(role, ("owner", "guest"), f"members[{position}].roles") for role in (member.get("roles") or [])]
        people.append((user, roles[:1] or ["member"]))
    ids = [user["user_id"] for user, _ in people]
    if len(set(ids)) != len(ids):
        raise validation_error("A user can be a member only once.", field="members")
    if actor["id"] not in ids:
        raise validation_error("The signed-in user must be one of the members of the chat they create.", field="members")
    if kind == "oneOnOne":
        if len(ids) != 2:
            raise validation_error("A oneOnOne chat has exactly two members.", field="members", count=len(ids))
        if topic not in (None, ""):
            raise validation_error("A oneOnOne chat has no topic.", field="topic")
        existing = tk.db.one(
            "SELECT c.* FROM chats c WHERE c.org_id = :org AND c.chat_type = 'oneOnOne' AND COALESCE(c.soft_delete, 0) = 0 "
            "AND EXISTS (SELECT 1 FROM chat_members m WHERE m.chat_id = c.chat_id AND m.user_id = :first) "
            "AND EXISTS (SELECT 1 FROM chat_members m WHERE m.chat_id = c.chat_id AND m.user_id = :second) ORDER BY c.id",
            {"org": actor["org"], "first": ids[0], "second": ids[1]},
        )
        if existing is not None:
            return {"@odata.context": CONTEXT + "chats/$entity", **_chat_out(tk, existing), "alreadyExisted": True}
    apps = []
    for position, entry in enumerate(installedApps or []):
        if not isinstance(entry, dict):
            raise validation_error("Each installed app must be an object.", field=f"installedApps[{position}]")
        apps.append((_app(tk, entry.get("teamsApp_odata_bind"), f"installedApps[{position}].teamsApp_odata_bind"), entry.get("consentedPermissionSet")))
    if len({app["app_id"] for app, _ in apps}) != len(apps):
        raise validation_error("An app can be installed only once.", field="installedApps")
    now = _now(tk)
    chat_id = f"19:{_hex(tk, 'chat', 32)}@thread.v2"
    tk.db.insert("chats", {"id": _next_row_id(tk, "chats"), "chat_id": chat_id, "org_id": actor["org"], "topic": _text(topic, "topic", required=False, limit=255), "chat_type": kind, "created_at": now, "updated_at": now, "soft_delete": 0})
    for user, roles in people:
        if user["user_id"] == actor["id"] and kind == "group" and roles == ["member"]:
            roles = ["owner"]
        _add_chat_member_row(tk, chat_id, user, roles, now, now)
    for app, consent in apps:
        _install_chat_app(tk, chat_id, app, consent, now)
    return {"@odata.context": CONTEXT + "chats/$entity", **_chat_out(tk, _chat_row(tk, chat_id)), "alreadyExisted": False}


def _add_chat_member_row(tk, chat_id: str, user: dict[str, Any], roles: list[str], history_from: str, now: str) -> int:
    actor = _me(tk)
    row_id = _next_row_id(tk, "chat_members")
    tk.db.insert(
        "chat_members",
        {"id": row_id, "chat_id": chat_id, "org_id": actor["org"], "user_id": user["user_id"], "roles": _dump(roles), "tenant_id": actor["tenant"], "display_name": user.get("display_name"),
         "visible_history_start_datetime": history_from, "added_at": now, "is_hidden": 0, "last_message_read_datetime": None},
    )  # fmt: skip
    return row_id


def get_chat(tk, chatId, user_id=None, **_ignored):
    """GET /chats/{chat-id} (or /users/{user}/chats/{chat-id} with application permissions)."""
    chat, _, _ = _open_chat(tk, chatId, user=user_id, selector="user_id")
    return {"@odata.context": CONTEXT + "chats/$entity", **_chat_out(tk, chat)}


def update_chat(tk, chatId, topic, **_ignored):
    """PATCH /chats/{chat-id}: the topic of a group chat (an empty topic removes it)."""
    chat, _, _ = _open_chat(tk, chatId, ("Chat",), write=True)
    if chat["chat_type"] != "group":
        raise validation_error(f"Only group chats have a topic; this is a {chat['chat_type']} chat.", field="chatId", chatType=chat["chat_type"])
    tk.db.update("chats", {"topic": _text(topic, "topic", required=False, limit=255), "updated_at": _now(tk)}, {"id": chat["id"]})
    return {"@odata.context": CONTEXT + "chats/$entity", **_chat_out(tk, _chat_row(tk, chat["chat_id"]))}


def list_chats(tk, top=100, skip=0, **_ignored):
    """GET /chats: the chats of the signed-in user, the most recently updated first."""
    actor = _need(tk, CHAT_READ, kind="delegated")
    rows = tk.db.query(
        "SELECT c.* FROM chats c JOIN chat_members m ON m.chat_id = c.chat_id AND m.user_id = :user WHERE c.org_id = :org AND COALESCE(c.soft_delete, 0) = 0 ORDER BY c.updated_at DESC, c.id",
        {"org": actor["org"], "user": actor["id"]},
    )
    return _listing("chats", [_chat_out(tk, row) for row in rows], top=top, skip=skip, link="chats", always_count=True)


def delete_chat(tk, chatId, **_ignored):
    """DELETE /chats/{chat-id}: a soft delete, for tenant administrators only."""
    _need(tk, ("Chat",), write=True, word="ManageDeletion")
    _tenant_admin(tk, "Deleting a chat")
    chat = _chat_row(tk, chatId)
    now = _now(tk)
    tk.db.update("chats", {"soft_delete": 1, "updated_at": now}, {"id": chat["id"]})
    return _done("The chat was deleted (soft delete). undo_delete_chat restores it.", deletedChatId=chat["chat_id"], deletedDateTime=_z(now))


def _deleted_chat_out(row: dict[str, Any]) -> dict[str, Any]:
    return {"@odata.context": CONTEXT + "teamwork/deletedChats/$entity", "id": row["chat_id"], "deletedDateTime": _z(row.get("updated_at")), "chatType": row.get("chat_type"), "topic": row.get("topic")}


def get_deleted_chat(tk, deletedChatId, **_ignored):
    """GET /teamwork/deletedChats/{id}. The id of a deleted chat is the id the chat had."""
    _need(tk, ("Chat",), write=True, word="ManageDeletion")
    _tenant_admin(tk, "Reading deleted chats")
    return _deleted_chat_out(_chat_row(tk, deletedChatId, deleted=True, field="deletedChatId"))


def undo_delete_chat(tk, deletedChatId, **_ignored):
    """POST /teamwork/deletedChats/{id}/undoDelete."""
    _need(tk, ("Chat",), write=True, word="ManageDeletion")
    _tenant_admin(tk, "Restoring a deleted chat")
    chat = _chat_row(tk, deletedChatId, deleted=True, field="deletedChatId")
    tk.db.update("chats", {"soft_delete": 0, "updated_at": _now(tk)}, {"id": chat["id"]})
    return _done("The chat was restored with its members and messages.", chatId=chat["chat_id"])


# ----------------------------------------------------------------------------------------- chat members
def add_chat_member(tk, chatId, roles, _odata_type=MEMBER_TYPE, visibleHistoryStartDateTime=None, **more):
    """POST /chats/{chat-id}/members: one member per call."""
    chat, actor, _ = _open_chat(tk, chatId, ("Chat", "ChatMember"), write=True)
    if _odata_type != MEMBER_TYPE:
        raise validation_error(f"_odata_type must be {MEMBER_TYPE}.", field="_odata_type")
    reference = more.get("user_odata.bind", more.get("user_odata_bind"))
    user = _bound_user(tk, reference, "user_odata.bind")
    if not isinstance(roles, list):
        raise validation_error("roles must be a list: ['owner'], ['guest'] or [] for an ordinary member.", field="roles")
    named = [_one_of(role, ("owner", "guest"), "roles") for role in roles]
    if len(named) > 1:
        raise validation_error("A member has one role: owner or guest.", field="roles")
    if chat["chat_type"] == "oneOnOne":
        raise validation_error("Members cannot be added to a oneOnOne chat; create a group chat instead.", field="chatId", chatType="oneOnOne")
    if not user.get("account_enabled"):
        raise validation_error(f"{user['display_name']} has a disabled account and cannot be added to a chat.", field="user_odata.bind")
    if tk.db.exists("SELECT 1 FROM chat_members WHERE chat_id = :chat AND user_id = :user", {"chat": chat["chat_id"], "user": user["user_id"]}):
        raise conflict(f"{user['display_name']} is already a member of this chat.", userId=user["user_id"])
    now = _now(tk)
    history = _stamp(_moment(visibleHistoryStartDateTime, "visibleHistoryStartDateTime")) if visibleHistoryStartDateTime not in (None, "") else now
    row_id = _add_chat_member_row(tk, chat["chat_id"], user, named or ["member"], history, now)
    tk.db.update("chats", {"updated_at": now}, {"id": chat["id"]})
    member = tk.db.one("SELECT * FROM chat_members WHERE id = :id", {"id": row_id})
    return {"@odata.context": f"{CONTEXT}chats('{chat['chat_id']}')/members/$entity", **_chat_member_out(tk, member)}


def _chat_membership(tk, chat: dict[str, Any], membership_id: Any) -> dict[str, Any]:
    text = _text(membership_id, "membershipId") or ""
    row = tk.db.one("SELECT * FROM chat_members WHERE chat_id = :chat AND CAST(id AS TEXT) = :id", {"chat": chat["chat_id"], "id": text})
    if row is None:
        raise not_found("chat member", text, field="membershipId", chatId=chat["chat_id"])
    return row


def get_chat_member(tk, chatId, membershipId, user_id=None, **_ignored):
    """GET /chats/{chat-id}/members/{membership-id}."""
    chat, _, _ = _open_chat(tk, chatId, user=user_id, selector="user_id")
    return {"@odata.context": f"{CONTEXT}chats('{chat['chat_id']}')/members/$entity", **_chat_member_out(tk, _chat_membership(tk, chat, membershipId))}


def remove_chat_member(tk, chatId, membershipId, **_ignored):
    """DELETE /chats/{chat-id}/members/{membership-id}. An owner removes anyone; other members can only leave."""
    chat, actor, own = _open_chat(tk, chatId, ("Chat", "ChatMember"), write=True)
    member = _chat_membership(tk, chat, membershipId)
    if chat["chat_type"] == "oneOnOne":
        raise validation_error("Members cannot be removed from a oneOnOne chat.", field="chatId", chatType="oneOnOne")
    if member["user_id"] != actor["id"] and "owner" not in _j(own.get("roles"), []):
        raise permission_denied("Only an owner of the chat removes other members; other members can remove themselves.", roles=_j(own.get("roles"), []))
    if len(_chat_members(tk, chat["chat_id"])) <= 1:
        raise conflict("The last member of a chat cannot be removed.", chatId=chat["chat_id"])
    tk.db.delete("chat_members", {"id": member["id"]})
    tk.db.update("chats", {"updated_at": _now(tk)}, {"id": chat["id"]})
    return _done(f"{member['display_name']} was removed from the chat.", chatId=chat["chat_id"], membershipId=str(member["id"]), userId=member["user_id"])


# ----------------------------------------------------------------------------------------- chat messages
def _range_filter(text: Any, order_property: str) -> _Filter | None:
    """The date-range filter of a message list: used only when it is on the property the list is ordered by."""
    if text in (None, "") or not str(text).strip():
        return None
    reader = _Filter(str(text), {"lastModifiedDateTime", "createdDateTime"})
    allowed = {"lastModifiedDateTime": ("gt", "lt"), "createdDateTime": ("lt",)}
    used = set()
    for name, operator in reader.comparisons():
        if name == "" and operator == "and":
            continue
        if name not in allowed or operator not in allowed[name]:
            raise validation_error("_filter takes a date range only: lastModifiedDateTime gt/lt, or createdDateTime lt.", field="_filter", value=text)
        used.add(name)
    return reader if used == {order_property} else None


def list_chat_messages(tk, chatId, userId=None, _top=20, _orderby="lastModifiedDateTime desc", _filter=None, **_ignored):
    """GET /chats/{chat-id}/messages, newest first. A date filter on another property than the ordering is ignored."""
    chat, _, _ = _open_chat(tk, chatId, user=userId, selector="userId")
    order = _one_of(_orderby or "lastModifiedDateTime desc", ("lastModifiedDateTime desc", "createdDateTime desc"), "_orderby").split()[0]
    reader = _range_filter(_filter, order)
    rows = tk.db.query("SELECT * FROM chat_messages WHERE chat_id = :chat ORDER BY id", {"chat": chat["chat_id"]})
    items = [item for item in (_message_out(row) for row in rows) if reader is None or reader.test(item)]
    items = _ordered(items, f"{order} desc")
    result = _listing(f"chats('{chat['chat_id']}')/messages", items, top=_top, always_count=True)
    if _filter not in (None, "") and reader is None:
        result["@filter.ignored"] = f"_filter was ignored: it must be on {order}, the property of _orderby."
    return result


def get_chat_message(tk, chatId, messageId, userId=None, **_ignored):
    """GET /chats/{chat-id}/messages/{message-id}."""
    chat, _, _ = _open_chat(tk, chatId, user=userId, selector="userId")
    return {"@odata.context": f"{CONTEXT}chats('{chat['chat_id']}')/messages/$entity", **_message_out(_chat_message_row(tk, chat, messageId))}


def _all_messages(tk, tool: str, userId: Any) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    _need(tk, ("Chat", "ChatMessage"), kind="application", what=tool)
    if userId in (None, ""):
        raise validation_error("userId is required: name the user whose chats are read.", field="userId")
    user = _user(tk, userId, "userId")
    return user, _message_rows_of_user(tk, user["user_id"])


def get_all_messages(tk, userId=None, _top=50, model=None, _filter=None, **_ignored):
    """GET /users/{id}/chats/getAllMessages: every message of the chats that user is in, oldest first."""
    user, rows = _all_messages(tk, "getAllMessages", userId)
    if model not in (None, ""):
        _one_of(model, ("A", "B"), "model")
    items = _filtered([_message_out(row) for row in rows], _filter, extra=("from", "body"))
    return _listing(f"users('{user['user_id']}')/chats/getAllMessages", items, top=_top, always_count=True)


def get_all_retained_messages(tk, userId=None, _top=50, model=None, _filter=None, **_ignored):
    """GET /users/{id}/chats/getAllRetainedMessages: like getAllMessages, but deleted messages keep their content."""
    user, rows = _all_messages(tk, "getAllRetainedMessages", userId)
    if model not in (None, ""):
        _one_of(model, ("A", "B"), "model")
    items = _filtered([_message_out(row, retained=True) for row in rows], _filter, extra=("from", "body"))
    return _listing(f"users('{user['user_id']}')/chats/getAllRetainedMessages", items, top=_top, always_count=True)


DELTA_FILTERS = {"lastModifiedDateTime": "gt", "from/user/userIdentityType": "eq", "from/application/applicationIdentityType": "eq", "from/user/id": "eq", "messageType": "ne"}


def get_all_messages_delta(tk, userId=None, _top=50, _deltatoken=None, _skiptoken=None, _filter=None, **_ignored):
    """GET /users/{id}/chats/getAllMessages/delta: messages changed in the last eight months, oldest change first.

    The last page carries ``@odata.deltaLink``; its ``$deltatoken`` later returns only what changed since.
    """
    user, rows = _all_messages(tk, "getAllMessages/delta", userId)
    if _deltatoken not in (None, "") and _skiptoken not in (None, ""):
        raise validation_error("Give _deltatoken or _skiptoken, not both.", field="_skiptoken")
    state: dict[str, Any] = {"user": user["user_id"], "since": None, "filter": None, "skip": 0}
    if _skiptoken not in (None, ""):
        state.update(_untoken(_skiptoken, "_skiptoken"))
    elif _deltatoken not in (None, ""):
        state.update(_untoken(_deltatoken, "_deltatoken"))
        state["skip"] = 0
    if state.get("user") != user["user_id"]:
        raise validation_error("The token was handed out for another user.", field="_skiptoken" if _skiptoken else "_deltatoken")
    if _filter not in (None, "") and str(_filter).strip():
        if state.get("filter") not in (None, _filter):
            raise validation_error("A token continues the query it came from; the filter cannot change.", field="_filter")
        state["filter"] = str(_filter)
    reader = None
    if state.get("filter"):
        reader = _Filter(state["filter"], None)
        for name, operator in reader.comparisons():
            if DELTA_FILTERS.get(name) != operator:
                raise validation_error(
                    "Delta supports only: lastModifiedDateTime gt, from/user/userIdentityType eq, from/application/applicationIdentityType eq, from/user/id eq, messageType ne (no 'and').",
                    field="_filter", value=state["filter"],
                )  # fmt: skip
    now = tk.ctx.now()
    year, month = (now.year, now.month - 8) if now.month > 8 else (now.year - 1, now.month + 4)
    earliest = _stamp(now.replace(year=year, month=month, day=min(now.day, 28)))
    since = state.get("since")
    changed = [row for row in rows if (row.get("last_modified_datetime") or "") >= earliest and (since is None or (row.get("last_modified_datetime") or "") > since)]
    changed.sort(key=lambda row: (row.get("last_modified_datetime") or "", row["id"]))
    items = [item for item in (_message_out(row) for row in changed) if reader is None or reader.test(item)]
    start, size = int(state.get("skip") or 0), int(_top or 50)
    link = f"{GRAPH}/users('{user['user_id']}')/chats/getAllMessages/delta"
    result: dict[str, Any] = {"@odata.context": CONTEXT + "Collection(chatMessage)", "value": items[start : start + size]}
    if start + size < len(items):
        result["@odata.nextLink"] = f"{link}?$skiptoken={_token({**state, 'skip': start + size})}"
    else:
        result["@odata.deltaLink"] = f"{link}?$deltatoken={_token({'user': user['user_id'], 'since': _stamp(now), 'filter': state.get('filter')})}"
    return result


def send_chat_message(tk, chatId, body, replyToId=None, subject=None, summary=None, importance="normal", locale="en-us", attachments=None, mentions=None, channelIdentity=None, policyViolation=None, messageType="message", **_ignored):
    """POST /chats/{chat-id}/messages: the signed-in user says something in one of their chats."""
    chat, actor, _ = _open_chat(tk, chatId, ("Chat", "ChatMessage"), write=True)
    content = _message_body(body)
    if _one_of(messageType or "message", ("message", "chatEvent", "typing", "unknownFutureValue", "systemEventMessage"), "messageType") != "message":
        raise validation_error("Only messages of the type 'message' can be sent; event and system messages are written by the service.", field="messageType", value=messageType)
    if channelIdentity:
        raise validation_error("channelIdentity belongs to messages in a channel; a chat message has none.", field="channelIdentity")
    level = _one_of(importance or "normal", ("normal", "high", "urgent"), "importance")
    parent = _chat_message_row(tk, chat, replyToId, "replyToId")["message_id"] if replyToId not in (None, "") else None
    violation = _policy_violation(tk, policyViolation) if policyViolation else None
    files, named = _attachments(tk, attachments or []), _mentions(tk, mentions or [])
    now = _now(tk)
    message_id = _hex(tk, "message", 16)
    tk.db.insert(
        "chat_messages",
        {
            "id": _next_row_id(tk, "chat_messages"), "message_id": message_id, "chat_id": chat["chat_id"], "reply_to_id": parent, "etag": _hex(tk, "etag", 16), "message_type": "message",
            "created_datetime": now, "last_modified_datetime": now, "last_edited_datetime": None, "deleted_datetime": None,
            "subject": _text(subject, "subject", required=False), "summary": _text(summary, "summary", required=False), "importance": level, "locale": _text(locale, "locale", required=False) or "en-us",
            "web_url": f"https://teams.microsoft.com/l/message/{chat['chat_id']}/{message_id}?tenantId={actor['tenant']}",
            "body_json": _dump(content), "from_json": _dump({"application": None, "device": None, "user": _sender(actor)}), "attachments_json": _dump(files), "mentions_json": _dump(named),
            "reactions_json": "[]", "message_history_json": "[]", "event_detail_json": None, "channel_identity_json": "[]", "policy_violation_json": _dump(violation) if violation else "[]", "on_behalf_of_json": "[]",
        },
    )  # fmt: skip
    tk.db.update("chats", {"updated_at": now}, {"id": chat["id"]})
    return {"@odata.context": f"{CONTEXT}chats('{chat['chat_id']}')/messages/$entity", **_message_out(_chat_message_row(tk, chat, message_id))}


def _own_message(tk, actor: dict[str, Any], message: dict[str, Any], doing: str) -> None:
    if not _is_sender(tk, actor, message):
        raise permission_denied(f"Only the user who sent a message can {doing} it.", sender=_sent_by(message))


def soft_delete_chat_message(tk, chatId, messageId, **_ignored):
    """POST .../messages/{id}/softDelete: the sender takes their message back. The message stays, marked as deleted."""
    chat, actor, _ = _open_chat(tk, chatId, ("Chat", "ChatMessage"), write=True)
    message = _chat_message_row(tk, chat, messageId)
    _own_message(tk, actor, message, "delete")
    if message.get("deleted_datetime") is not None:
        raise invalid_transition("This message is already deleted.", messageId=message["message_id"], deletedDateTime=_z(message["deleted_datetime"]))
    now = _now(tk)
    tk.db.update("chat_messages", {"deleted_datetime": now, "last_modified_datetime": now}, {"id": message["id"]})
    return _done("The message was deleted (soft delete). undo_soft_delete_chat_message brings it back.", chatId=chat["chat_id"], messageId=message["message_id"], deletedDateTime=_z(now))


def undo_soft_delete_chat_message(tk, chatId, messageId, **_ignored):
    """POST .../messages/{id}/undoSoftDelete."""
    chat, actor, _ = _open_chat(tk, chatId, ("Chat", "ChatMessage"), write=True)
    message = _chat_message_row(tk, chat, messageId)
    _own_message(tk, actor, message, "restore")
    if message.get("deleted_datetime") is None:
        raise invalid_transition("This message is not deleted.", messageId=message["message_id"])
    tk.db.update("chat_messages", {"deleted_datetime": None, "last_modified_datetime": _now(tk)}, {"id": message["id"]})
    return _done("The message was restored.", chatId=chat["chat_id"], messageId=message["message_id"], deletedDateTime=None)


def _message_changes(tk, actor: dict[str, Any], message: dict[str, Any], fields: dict[str, Any]) -> dict[str, Any]:
    """The column changes of a message update (shared by chat and channel messages)."""
    given = {name: value for name, value in fields.items() if value is not None}
    if not given:
        raise validation_error("Give at least one property to change.")
    content = {name for name in given if name != "policyViolation"}
    if content:
        _own_message(tk, actor, message, "change")
    if message.get("deleted_datetime") is not None:
        raise invalid_transition("A deleted message cannot be changed; restore it first.", messageId=message["message_id"])
    changes: dict[str, Any] = {}
    for name, value in given.items():
        if name == "body":
            changes["body_json"] = _dump(_message_body(value))
        elif name in ("subject", "summary", "locale"):
            changes[name] = _text(value, name, required=False)
        elif name == "importance":
            changes["importance"] = _one_of(value, ("normal", "high", "urgent"), "importance")
        elif name == "attachments":
            changes["attachments_json"] = _dump(_attachments(tk, value))
        elif name == "mentions":
            changes["mentions_json"] = _dump(_mentions(tk, value))
        elif name in ("reactions", "messageHistory"):
            if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
                raise validation_error(f"{name} must be a list of objects.", field=name)
            changes["reactions_json" if name == "reactions" else "message_history_json"] = _dump(value)
        elif name == "policyViolation":
            changes["policy_violation_json"] = _dump(_policy_violation(tk, value))
    now = _now(tk)
    changes["last_modified_datetime"] = now
    if content & {"body", "subject", "summary", "attachments", "mentions"}:
        changes["last_edited_datetime"] = now
    changes["etag"] = _hex(tk, "etag", 16)
    return changes


def update_chat_message(tk, chatId, messageId, body=None, subject=None, importance=None, attachments=None, mentions=None, reactions=None, messageHistory=None, policyViolation=None, **_ignored):
    """PATCH /chats/{chat-id}/messages/{message-id}: the sender edits their message; policyViolation is for applications."""
    chat, actor, _ = _open_chat(tk, chatId, ("Chat", "ChatMessage"), write=True)
    message = _chat_message_row(tk, chat, messageId)
    changes = _message_changes(tk, actor, message, {"body": body, "subject": subject, "importance": importance, "attachments": attachments, "mentions": mentions, "reactions": reactions, "messageHistory": messageHistory, "policyViolation": policyViolation})
    tk.db.update("chat_messages", changes, {"id": message["id"]})
    return {"@odata.context": f"{CONTEXT}chats('{chat['chat_id']}')/messages/$entity", **_message_out(_chat_message_row(tk, chat, message["message_id"]))}


def _react(tk, table: str, actor: dict[str, Any], message: dict[str, Any], reaction: Any, *, add: bool, identity: dict[str, Any] | None = None) -> dict[str, Any]:
    """Set or unset the acting user's reaction on a message (shared by chat and channel messages)."""
    kind = _text(reaction, "reactionType", limit=REACTION_LIMIT)
    if message.get("deleted_datetime") is not None:
        raise invalid_transition("A deleted message takes no reactions.", messageId=message["message_id"])
    reactions = _j(message.get("reactions_json"), [])
    own = _own_ids(tk, actor)
    mine = [item for item in reactions if item.get("reactionType") == kind and (item.get("user") or {}).get("id") in own]
    now = _now(tk)
    if add:
        if mine:
            raise conflict(f"The signed-in user already reacted to this message with {kind}.", reactionType=kind)
        entry = {"reactionType": kind, "createdDateTime": now, "user": identity or _sender(actor)}
        reactions.append(entry)
    else:
        if not mine:
            raise not_found("reaction", kind, field="reactionType", reason="the signed-in user has no such reaction on this message")
        entry = mine[0]
        reactions = [item for item in reactions if item is not entry]
    history = _j(message.get("message_history_json"), [])
    history.append({"modifiedDateTime": now, "actions": "reactionAdded" if add else "reactionRemoved", "reaction": entry})
    tk.db.update(table, {"reactions_json": _dump(reactions), "message_history_json": _dump(history), "last_modified_datetime": now}, {"id": message["id"]})
    return {"messageId": message["message_id"], "reactionType": kind, "reactions": _zdeep(reactions)}


def set_chat_message_reaction(tk, chatId, messageId, reactionType, **_ignored):
    """POST .../messages/{id}/setReaction."""
    chat, actor, _ = _open_chat(tk, chatId, ("Chat", "ChatMessage"), write=True)
    return _done("The reaction was set.", chatId=chat["chat_id"], **_react(tk, "chat_messages", actor, _chat_message_row(tk, chat, messageId), reactionType, add=True))


def unset_chat_message_reaction(tk, chatId, messageId, reactionType, **_ignored):
    """POST .../messages/{id}/unsetReaction."""
    chat, actor, _ = _open_chat(tk, chatId, ("Chat", "ChatMessage"), write=True)
    return _done("The reaction was removed.", chatId=chat["chat_id"], **_react(tk, "chat_messages", actor, _chat_message_row(tk, chat, messageId), reactionType, add=False))


def get_chat_message_hosted_content(tk, chatId, messageId, hostedContentId, **_ignored):
    """GET .../messages/{id}/hostedContents/{id}: the content a message hosts is what is attached to it."""
    chat, _, _ = _open_chat(tk, chatId)
    message = _chat_message_row(tk, chat, messageId)
    wanted = _text(hostedContentId, "hostedContentId")
    if message.get("deleted_datetime") is not None or not any(item.get("id") == wanted for item in _j(message.get("attachments_json"), [])):
        raise not_found("hosted content", wanted, field="hostedContentId", messageId=message["message_id"])
    return {"@odata.context": f"{CONTEXT}chats('{chat['chat_id']}')/messages('{message['message_id']}')/hostedContents/$entity", "id": wanted, "contentBytes": None, "contentType": None}


# ----------------------------------------------------------------------------------------- pinned messages
def list_pinned_chat_messages(tk, chatId, _expand=None, **_ignored):
    """GET /chats/{chat-id}/pinnedMessages. Without ``_expand=message`` only the ids come back."""
    chat, _, _ = _open_chat(tk, chatId)
    full = bool(_expanded(_expand, ("message",)))
    items = []
    for pin in tk.db.query("SELECT * FROM pinned_chat_messages WHERE chat_id = :chat ORDER BY created_datetime, id", {"chat": chat["chat_id"]}):
        item: dict[str, Any] = {"@odata.type": "#microsoft.graph.pinnedChatMessageInfo", "id": pin["pinned_message_id"]}
        if full:
            message = tk.db.one("SELECT * FROM chat_messages WHERE chat_id = :chat AND message_id = :message", {"chat": chat["chat_id"], "message": pin["message_id"]})
            item["message"] = _message_out(message) if message else None
        items.append(item)
    return {"@odata.context": f"{CONTEXT}chats('{chat['chat_id']}')/pinnedMessages", "@odata.count": len(items), "value": items}


def pin_chat_message(tk, chatId, messageId, **_ignored):
    """POST /chats/{chat-id}/pinnedMessages."""
    chat, _, _ = _open_chat(tk, chatId, ("Chat",), write=True)
    message = _chat_message_row(tk, chat, messageId)
    if message.get("deleted_datetime") is not None:
        raise invalid_transition("A deleted message cannot be pinned.", messageId=message["message_id"])
    if tk.db.exists("SELECT 1 FROM pinned_chat_messages WHERE chat_id = :chat AND message_id = :message", {"chat": chat["chat_id"], "message": message["message_id"]}):
        raise conflict("This message is already pinned in the chat.", messageId=message["message_id"])
    pin_id = _guid(tk, "pin")
    tk.db.insert("pinned_chat_messages", {"id": _next_row_id(tk, "pinned_chat_messages"), "pinned_message_id": pin_id, "chat_id": chat["chat_id"], "message_id": message["message_id"], "created_datetime": _now(tk)})
    return {
        "@odata.context": f"{CONTEXT}chats('{chat['chat_id']}')/pinnedMessages/$entity",
        "@odata.type": "#microsoft.graph.pinnedChatMessageInfo",
        "id": pin_id,
        "message@odata.bind": f"{GRAPH}/chats/{chat['chat_id']}/messages/{message['message_id']}",
    }


def unpin_chat_message(tk, chatId, pinnedMessageId, **_ignored):
    """DELETE /chats/{chat-id}/pinnedMessages/{id}."""
    chat, _, _ = _open_chat(tk, chatId, ("Chat",), write=True)
    wanted = _text(pinnedMessageId, "pinnedMessageId")
    pin = tk.db.one("SELECT * FROM pinned_chat_messages WHERE chat_id = :chat AND pinned_message_id = :pin", {"chat": chat["chat_id"], "pin": wanted})
    if pin is None:
        raise not_found("pinned message", wanted, field="pinnedMessageId", chatId=chat["chat_id"])
    tk.db.delete("pinned_chat_messages", {"id": pin["id"]})
    return _done("The message is no longer pinned.", chatId=chat["chat_id"], pinnedMessageId=wanted, messageId=pin["message_id"])


# ----------------------------------------------------------------------------------------- tabs in a chat
def _app_out(app: dict[str, Any] | None) -> dict[str, Any] | None:
    if app is None:
        return None
    return {"id": app["app_id"], "externalId": app.get("external_id"), "displayName": app.get("display_name"), "distributionMethod": app.get("distribution_method")}


def _app_definition_out(app: dict[str, Any] | None) -> dict[str, Any] | None:
    if app is None:
        return None
    return {
        "id": _b64(app["app_id"]), "teamsAppId": app["app_id"], "displayName": app.get("display_name"), "version": app.get("version"), "publishingState": app.get("publishing_state"),
        "description": app.get("description"), "azureADAppId": app.get("azure_ad_app_id"), "createdBy": app.get("developer_name"), "lastModifiedDateTime": _z(app.get("updated_at")),
    }  # fmt: skip


def _catalog_app(tk, app_id: Any) -> dict[str, Any] | None:
    return tk.db.one("SELECT * FROM teams_apps WHERE org_id = :org AND app_id = :app", {"org": _me(tk)["org"], "app": app_id})


def _tab_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["tab_id"],
        "displayName": row.get("display_name"),
        "webUrl": row.get("web_url"),
        "sortOrderIndex": row.get("sort_order_index"),
        "configuration": _j(row.get("configuration_json")) or {"entityId": None, "contentUrl": None, "removeUrl": None, "websiteUrl": None},
        "createdDateTime": _z(row.get("created_at")),
        "teamsAppId": row.get("app_id"),
        "teamsApp": _app_out(_catalog_app(tk, row.get("app_id"))) or {"id": row.get("app_id")},
    }


def _tab_configuration(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise validation_error("configuration must be an object with entityId, contentUrl, removeUrl and websiteUrl.", field="configuration")
    unknown = sorted(set(value) - {"entityId", "contentUrl", "removeUrl", "websiteUrl"})
    if unknown:
        raise validation_error(f"configuration takes entityId, contentUrl, removeUrl and websiteUrl, not {', '.join(unknown)}.", field="configuration")
    return {name: value.get(name) for name in ("entityId", "contentUrl", "removeUrl", "websiteUrl") if name in value}


def _tabs_listing(context: str, items: list[dict[str, Any]], *, top=None, skip=None, count=None, select=None, expand=None, filter=None, orderby=None) -> dict[str, Any]:
    full = bool(_expanded(expand, ("teamsApp",)))
    items = _ordered(_filtered(items, filter), orderby)
    if not full:
        items = [{key: value for key, value in item.items() if key != "teamsApp"} for item in items]
    return _listing(context, items, top=top, skip=skip, count=count, select=select)


def _tab_single(context: str, item: dict[str, Any], select: Any = None, expand: Any = None) -> dict[str, Any]:
    if not _expanded(expand, ("teamsApp",)):
        item = {key: value for key, value in item.items() if key != "teamsApp"}
    return _single(context, item, select)


def _tab_url(app_id: str, entity: str, where: dict[str, str]) -> str:
    """The deep link of a tab, built the way the stored ones are."""
    return f"https://teams.microsoft.com/l/entity/{app_id}/{entity}?context={quote_plus(json.dumps({'subEntityId': entity, **where}))}"


def add_tab_to_chat(tk, chatId, displayName, teamsApp_odata_bind, configuration=None, **_ignored):
    """POST /chats/{chat-id}/tabs. The app of the tab must be installed in the chat first."""
    chat, actor, _ = _open_chat(tk, chatId, ("TeamsTab", "Chat"), write=True)
    app = _app(tk, teamsApp_odata_bind)
    name = _text(displayName, "displayName", limit=256)
    settings = _tab_configuration(configuration) if configuration is not None else {}
    if not tk.db.exists("SELECT 1 FROM chat_app_installations WHERE chat_id = :chat AND app_id = :app", {"chat": chat["chat_id"], "app": app["app_id"]}):
        raise validation_error(f"The app {app['display_name']} is not installed in this chat; install it first (install_app_in_chat).", field="teamsApp_odata_bind", appId=app["app_id"])
    now = _now(tk)
    tab_id = _guid(tk, "tab")
    position = tk.db.scalar("SELECT COUNT(*) FROM teams_chat_tabs WHERE chat_id = :chat", {"chat": chat["chat_id"]})
    tk.db.insert(
        "teams_chat_tabs",
        {"org_id": actor["org"], "chat_id": chat["chat_id"], "tab_id": tab_id, "display_name": name, "web_url": _tab_url(app["app_id"], settings.get("entityId") or tab_id, {"chatId": chat["chat_id"]}),
         "app_id": app["app_id"], "sort_order_index": str(position), "message_id": None, "configuration_json": _dump(settings), "created_at": now, "updated_at": now},
    )  # fmt: skip
    return _tab_single(f"chats('{chat['chat_id']}')/tabs/$entity", _tab_out(tk, _chat_tab_row(tk, chat, tab_id)), expand="teamsApp")


def _chat_tab_row(tk, chat: dict[str, Any], tab_id: Any) -> dict[str, Any]:
    text = _text(tab_id, "tabId") or ""
    row = tk.db.one("SELECT * FROM teams_chat_tabs WHERE chat_id = :chat AND tab_id = :tab", {"chat": chat["chat_id"], "tab": text})
    if row is None:
        raise not_found("tab", text, field="tabId", chatId=chat["chat_id"])
    return row


def get_chat_tab(tk, chatId, tabId, _select=None, _expand=None, **_ignored):
    """GET /chats/{chat-id}/tabs/{tab-id}."""
    chat, _, _ = _open_chat(tk, chatId, ("TeamsTab", "Chat"))
    return _tab_single(f"chats('{chat['chat_id']}')/tabs/$entity", _tab_out(tk, _chat_tab_row(tk, chat, tabId)), _select, _expand)


def list_chat_tabs(tk, chatId, _top=50, _skip=0, _filter=None, _orderby=None, _select=None, _count=False, _expand=None, **_ignored):
    """GET /chats/{chat-id}/tabs."""
    chat, _, _ = _open_chat(tk, chatId, ("TeamsTab", "Chat"))
    rows = tk.db.query("SELECT * FROM teams_chat_tabs WHERE chat_id = :chat ORDER BY CAST(COALESCE(sort_order_index, '999') AS INTEGER), created_at, tab_id", {"chat": chat["chat_id"]})
    return _tabs_listing(f"chats('{chat['chat_id']}')/tabs", [_tab_out(tk, row) for row in rows], top=_top, skip=_skip, count=_count, select=_select, expand=_expand, filter=_filter, orderby=_orderby)


def _tab_changes(tk, displayName: Any, configuration: Any) -> dict[str, Any]:
    if displayName is None and configuration is None:
        raise validation_error("Give displayName or configuration to change.")
    changes: dict[str, Any] = {"updated_at": _now(tk)}
    if displayName is not None:
        changes["display_name"] = _text(displayName, "displayName", limit=256)
    if configuration is not None:
        changes["configuration_json"] = _dump(_tab_configuration(configuration))
    return changes


def update_chat_tab(tk, chatId, tabId, displayName=None, configuration=None, **_ignored):
    """PATCH /chats/{chat-id}/tabs/{tab-id}: the name and the configuration (which is replaced as a whole)."""
    chat, _, _ = _open_chat(tk, chatId, ("TeamsTab", "Chat"), write=True)
    tab = _chat_tab_row(tk, chat, tabId)
    tk.db.update("teams_chat_tabs", _tab_changes(tk, displayName, configuration), {"tab_id": tab["tab_id"]})
    return _tab_single(f"chats('{chat['chat_id']}')/tabs/$entity", _tab_out(tk, _chat_tab_row(tk, chat, tab["tab_id"])))


def remove_tab_from_chat(tk, chatId, tabId, **_ignored):
    """DELETE /chats/{chat-id}/tabs/{tab-id}."""
    chat, _, _ = _open_chat(tk, chatId, ("TeamsTab", "Chat"), write=True)
    tab = _chat_tab_row(tk, chat, tabId)
    tk.db.delete("teams_chat_tabs", {"tab_id": tab["tab_id"]})
    return _done(f"The tab {tab['display_name']} was removed from the chat.", chatId=chat["chat_id"], tabId=tab["tab_id"])


# ----------------------------------------------------------------------------------------- apps in a chat
APP_FAMILIES = ("TeamsAppInstallation", "Chat")


def _consent(value: Any) -> str | None:
    if value is None:
        return None
    permissions = value.get("resourceSpecificPermissions") if isinstance(value, dict) else None
    if not isinstance(permissions, list) or any(not isinstance(item, dict) or not item.get("permissionValue") or item.get("permissionType") not in ("Delegated", "Application") for item in permissions):
        raise validation_error("consentedPermissionSet must hold resourceSpecificPermissions: a list of {permissionValue, permissionType: Delegated | Application}.", field="consentedPermissionSet")
    return _dump({"resourceSpecificPermissions": [{"permissionValue": item["permissionValue"], "permissionType": item["permissionType"]} for item in permissions]})


def _install_chat_app(tk, chat_id: str, app: dict[str, Any], consent: Any, now: str) -> str:
    actor = _me(tk)
    installation_id = _b64(f"{_guid(tk, 'installation')}##{app['app_id']}")
    tk.db.insert(
        "chat_app_installations",
        {"installation_id": installation_id, "chat_id": chat_id, "org_id": actor["org"], "app_id": app["app_id"], "app_display_name": app.get("display_name"), "app_external_id": app.get("external_id"),
         "app_distribution_method": app.get("distribution_method"), "installed_by_user_id": actor["id"], "installed_at": now, "consented_permission_set": _consent(consent), "teams_app_definition_id": _b64(app["app_id"])},
    )  # fmt: skip
    return installation_id


def _installation_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    app = _catalog_app(tk, row["app_id"])
    return {
        "id": row["installation_id"],
        "consentedPermissionSet": _j(row.get("consented_permission_set")),
        "teamsApp": _app_out(app) or {"id": row["app_id"], "externalId": row.get("app_external_id"), "displayName": row.get("app_display_name"), "distributionMethod": row.get("app_distribution_method")},
        "teamsAppDefinition": _app_definition_out(app) or {"id": row.get("teams_app_definition_id"), "teamsAppId": row["app_id"], "displayName": row.get("app_display_name")},
    }


def _chat_installation(tk, chat: dict[str, Any], installation_id: Any) -> dict[str, Any]:
    text = _text(installation_id, "appInstallationId") or ""
    row = tk.db.one("SELECT * FROM chat_app_installations WHERE chat_id = :chat AND installation_id = :id", {"chat": chat["chat_id"], "id": text})
    if row is None:
        raise not_found("app installation", text, field="appInstallationId", chatId=chat["chat_id"])
    return row


def list_chat_installed_apps(tk, chatId, _select=None, _expand=None, _filter=None, **_ignored):
    """GET /chats/{chat-id}/installedApps. The app and its definition come with ``_expand``; the consent with ``_select``."""
    chat, _, _ = _open_chat(tk, chatId, APP_FAMILIES)
    shown = set(_expanded(_expand, ("teamsApp", "teamsAppDefinition")))
    rows = tk.db.query("SELECT * FROM chat_app_installations WHERE chat_id = :chat ORDER BY installed_at, installation_id", {"chat": chat["chat_id"]})
    items = _filtered([_installation_out(tk, row) for row in rows], _filter)
    names = _fields(_select)
    value = []
    for item in items:
        chosen = _picked(item, names) if names else {"id": item["id"]}
        value.append({**chosen, **{name: item[name] for name in ("teamsApp", "teamsAppDefinition") if name in shown}})
    return {"@odata.context": f"{CONTEXT}chats('{chat['chat_id']}')/installedApps", "@odata.count": len(value), "value": value}


def install_app_in_chat(tk, chatId, teamsApp_odata_bind, consentedPermissionSet=None, **_ignored):
    """POST /chats/{chat-id}/installedApps."""
    chat, _, _ = _open_chat(tk, chatId, APP_FAMILIES, write=True)
    app = _app(tk, teamsApp_odata_bind)
    _consent(consentedPermissionSet)
    if tk.db.exists("SELECT 1 FROM chat_app_installations WHERE chat_id = :chat AND app_id = :app", {"chat": chat["chat_id"], "app": app["app_id"]}):
        raise conflict(f"The app {app['display_name']} is already installed in this chat.", appId=app["app_id"])
    installation_id = _install_chat_app(tk, chat["chat_id"], app, consentedPermissionSet, _now(tk))
    return _done(f"The app {app['display_name']} was installed in the chat.", chatId=chat["chat_id"], id=installation_id, teamsApp=_app_out(app))


def upgrade_chat_installed_app(tk, chatId, appInstallationId, consentedPermissionSet=None, **_ignored):
    """POST /chats/{chat-id}/installedApps/{id}/upgrade.

    The catalog of this environment holds one version of each app, so an installation always runs it; what an
    upgrade can change is the set of permissions consented to.
    """
    chat, _, _ = _open_chat(tk, chatId, APP_FAMILIES, write=True)
    installation = _chat_installation(tk, chat, appInstallationId)
    app = _catalog_app(tk, installation["app_id"])
    replaced = consentedPermissionSet is not None
    if replaced:
        tk.db.update("chat_app_installations", {"consented_permission_set": _consent(consentedPermissionSet)}, {"installation_id": installation["installation_id"]})
    return _done(
        f"The installation runs version {(app or {}).get('version')} of {installation['app_display_name']}, the version in the app catalog. " + ("The consented permissions were replaced." if replaced else "Nothing else was changed."),
        chatId=chat["chat_id"], id=installation["installation_id"], version=(app or {}).get("version"), consentedPermissionSetReplaced=replaced,
    )  # fmt: skip


def get_specific_chat_installed_app(tk, chatId, appInstallationId, _select=None, **_ignored):
    """GET /chats/{chat-id}/installedApps/{id}: only the id unless ``_select`` asks for more."""
    chat, _, _ = _open_chat(tk, chatId, APP_FAMILIES)
    item = _installation_out(tk, _chat_installation(tk, chat, appInstallationId))
    item = {"id": item["id"], "consentedPermissionSet": item["consentedPermissionSet"]}
    return _single(f"chats('{chat['chat_id']}')/installedApps/$entity", item, _select or "id")


def uninstall_app_from_chat(tk, chatId, appInstallationId, **_ignored):
    """DELETE /chats/{chat-id}/installedApps/{id}. The tabs of the app in this chat go with it."""
    chat, _, _ = _open_chat(tk, chatId, APP_FAMILIES, write=True)
    installation = _chat_installation(tk, chat, appInstallationId)
    tabs = tk.db.delete("teams_chat_tabs", {"chat_id": chat["chat_id"], "app_id": installation["app_id"]})
    tk.db.delete("chat_app_installations", {"installation_id": installation["installation_id"]})
    return _done(f"The app {installation['app_display_name']} was uninstalled from the chat.", chatId=chat["chat_id"], id=installation["installation_id"], tabsRemoved=int(tabs or 0))


def list_chat_permission_grants(tk, chatId, **_ignored):
    """GET /chats/{chat-id}/permissionGrants: what the apps installed in the chat were given consent for."""
    chat, _, _ = _open_chat(tk, chatId, APP_FAMILIES)
    grants = []
    for row in tk.db.query("SELECT * FROM chat_app_installations WHERE chat_id = :chat ORDER BY installed_at, installation_id", {"chat": chat["chat_id"]}):
        app = _catalog_app(tk, row["app_id"]) or {}
        for permission in (_j(row.get("consented_permission_set")) or {}).get("resourceSpecificPermissions") or []:
            grants.append(
                {"id": _derived_guid(row["installation_id"], permission.get("permissionValue"), permission.get("permissionType")), "clientAppId": app.get("azure_ad_app_id"), "teamsAppId": row["app_id"],
                 "permissionType": permission.get("permissionType"), "permission": permission.get("permissionValue")}
            )  # fmt: skip
    return {"@odata.context": CONTEXT + "Collection(microsoft.graph.resourceSpecificPermissionGrant)", "value": grants}


def get_chat_between_user_app(tk, appInstallationId, userId=None, _select=None, **_ignored):
    """GET /users/{id}/teamwork/installedApps/{id}/chat: the chat an app installation lives in, for a member of it."""
    actor = _me(tk)
    if userId not in (None, ""):
        _need(tk, APP_FAMILIES, kind="application")
        subject = _user(tk, userId, "userId")["user_id"]
    else:
        _need(tk, APP_FAMILIES, kind="delegated")
        subject = actor["id"]
    wanted = _text(appInstallationId, "appInstallationId")
    chat = tk.db.one(
        "SELECT c.* FROM chat_app_installations i JOIN chats c ON c.chat_id = i.chat_id AND c.org_id = i.org_id JOIN chat_members m ON m.chat_id = c.chat_id AND m.user_id = :user "
        "WHERE i.org_id = :org AND i.installation_id = :id AND COALESCE(c.soft_delete, 0) = 0",
        {"org": actor["org"], "id": wanted, "user": subject},
    )
    if chat is None:
        raise not_found("app installation", wanted, field="appInstallationId", user=subject, reason="that user has no chat with this app installation")
    return _single("chats/$entity", _chat_out(tk, chat), _select)


# ======================================================================================================
# Teams and channels: who reaches what
# ======================================================================================================
TEAM_READ = ("Team", "TeamSettings", "TeamMember", "Group", "Directory")
CHANNEL_READ = ("Channel", "ChannelSettings", "ChannelMember", "ChannelMessage", "Group")
MESSAGE_FAMILIES = ("ChannelMessage", "Group")


def _team_row(tk, team_id: Any, field: str = "teamId") -> dict[str, Any]:
    text = _text(team_id, field) or ""
    row = tk.db.one("SELECT * FROM teams WHERE org_id = :org AND team_id = :team", {"org": _me(tk)["org"], "team": text})
    if row is None or row.get("soft_delete"):
        raise not_found("team", text, field=field)
    return row


def _team_people(team: dict[str, Any]) -> list[dict[str, Any]]:
    return [entry for entry in _j(team.get("members"), []) if isinstance(entry, dict)]


def _memberships(tk) -> dict[str, dict[str, Any]]:
    """Every team membership of the organization by its membership id (channel members are stored under that id)."""
    cached = getattr(tk, "_teams_memberships", None)
    if cached is None:
        cached = {}
        for team in tk.db.query("SELECT team_id, members FROM teams WHERE org_id = :org", {"org": _me(tk)["org"]}):
            for entry in _team_people(team):
                cached[str(entry.get("id"))] = {**entry, "teamId": team["team_id"]}
        tk._teams_memberships = cached
    return cached


def _setting(team: dict[str, Any], group: str, name: str, default: bool = False) -> bool:
    return bool((_j(team.get(f"{group}_settings")) or {}).get(name, default))


def _open_team(tk, team_id: Any, families: tuple[str, ...] = TEAM_READ, *, write: bool = False, owner: str | None = None, frozen: str | None = None) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """The team, the acting user and how they stand in it.

    A team is reached by its members and by tenant administrators. ``owner`` names an action kept for owners of
    the team (and tenant administrators); ``frozen`` names an action an archived team refuses.
    """
    actor = _need(tk, families, write=write)
    team = _team_row(tk, team_id)
    entry = next((item for item in _team_people(team) if item.get("userId") == actor["id"]), None)
    if entry is None and not actor["admin"]:
        raise permission_denied("The signed-in user is not a member of this team.", teamId=team["team_id"])
    access = {
        "entry": entry,
        "admin": actor["admin"],
        "team_owner": actor["admin"] or (entry is not None and "owner" in (entry.get("roles") or [])),
        "guest": actor["row"].get("user_type") == "Guest",
    }
    if owner and not access["team_owner"]:
        raise permission_denied(f"Only an owner of the team or a tenant administrator may {owner}.", teamId=team["team_id"], roles=(entry or {}).get("roles") or [])
    if frozen and team.get("is_archived"):
        raise invalid_transition(f"The team {team['display_name']} is archived and read-only: {frozen} is not possible until it is unarchived.", teamId=team["team_id"])
    return team, actor, access


def _allowed(team: dict[str, Any], access: dict[str, Any], flag: str) -> bool:
    """Whether the team's settings let this member do something that owners may always do."""
    if access["team_owner"]:
        return True
    return _setting(team, "guest", flag) if access["guest"] else _setting(team, "member", flag)


def _channel_row(tk, team: dict[str, Any], channel_id: Any, field: str = "channelId") -> dict[str, Any]:
    """A channel of the team, or a channel of another team that is shared with it."""
    text = _text(channel_id, field) or ""
    row = tk.db.one(
        "SELECT c.* FROM channels c WHERE c.org_id = :org AND c.channel_id = :channel AND COALESCE(c.soft_delete, 0) = 0 AND (c.team_id = :team OR EXISTS "
        "(SELECT 1 FROM shared_with_channel_teams s WHERE s.channel_id = c.channel_id AND s.team_id = :team AND COALESCE(s.soft_delete, 0) = 0))",
        {"org": _me(tk)["org"], "channel": text, "team": team["team_id"]},
    )
    if row is None:
        raise not_found("channel", text, field=field, teamId=team["team_id"])
    return row


def _open_channel(tk, team_id: Any, channel_id: Any, families: tuple[str, ...] = CHANNEL_READ, *, write: bool = False, level: str = "content", frozen: str | None = None) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    """The team, the channel, the acting user and how they stand in the channel.

    ``level``: ``see`` (know the channel), ``content`` (read what is in it), ``post`` (write in it as a member).
    A standard channel belongs to every member of the team. A private or shared channel belongs to its own
    members; owners of the team can see it, tenant administrators can also read it. Posting needs membership.
    """
    team, actor, access = _open_team(tk, team_id, families, write=write)
    channel = _channel_row(tk, team, channel_id)
    key = (access["entry"] or {}).get("id")
    row = tk.db.one("SELECT * FROM channel_members WHERE channel_id = :channel AND user_id IN (:key, :user)", {"channel": channel["channel_id"], "key": key or "", "user": actor["id"]})
    restricted = channel.get("membership_type") in ("private", "shared")
    access = {
        **access,
        "row": row,
        "restricted": restricted,
        "channel_member": row is not None or (not restricted and access["entry"] is not None),
        "channel_owner": actor["admin"] or (row is not None and "owner" in _j(row.get("roles"), [])) or (not restricted and access["team_owner"]),
    }
    name, kind = channel["display_name"], channel.get("membership_type")
    if level == "post" and not access["channel_member"]:
        raise permission_denied(f"Only members of the channel {name} can write in it.", channelId=channel["channel_id"], membershipType=kind)
    if restricted and not access["channel_member"] and not actor["admin"] and not (level == "see" and access["team_owner"]):
        raise permission_denied(f"{name} is a {kind} channel and the signed-in user is not a member of it.", channelId=channel["channel_id"], membershipType=kind)
    if frozen and (channel.get("is_archived") or team.get("is_archived")):
        what = "channel" if channel.get("is_archived") else "team"
        raise invalid_transition(f"The {what} is archived and read-only: {frozen} is not possible until it is unarchived.", channelId=channel["channel_id"], teamId=team["team_id"])
    return team, channel, actor, access


def _channel_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["channel_id"],
        "createdDateTime": _z(row.get("created_date_time")),
        "displayName": row.get("display_name"),
        "description": row.get("description"),
        "isFavoriteByDefault": bool(row.get("is_favorite_by_default")),
        "email": row.get("email"),
        "tenantId": _me(tk)["tenant"],
        "webUrl": row.get("web_url"),
        "membershipType": row.get("membership_type"),
        "isArchived": bool(row.get("is_archived")),
    }


def _visible_channels(tk, team: dict[str, Any], actor: dict[str, Any], access: dict[str, Any], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Private and shared channels show up for their members, for owners of the team and for tenant administrators."""
    if access["team_owner"]:
        return rows
    key = (access["entry"] or {}).get("id") or ""
    mine = {item["channel_id"] for item in tk.db.query("SELECT channel_id FROM channel_members WHERE user_id IN (:key, :user)", {"key": key, "user": actor["id"]})}
    return [row for row in rows if row.get("membership_type") == "standard" or row["channel_id"] in mine]


def _team_channels(tk, team: dict[str, Any]) -> list[dict[str, Any]]:
    return tk.db.query("SELECT * FROM channels WHERE team_id = :team AND COALESCE(soft_delete, 0) = 0 ORDER BY id", {"team": team["team_id"]})


def _incoming_channels(tk, team: dict[str, Any]) -> list[dict[str, Any]]:
    return tk.db.query(
        "SELECT c.* FROM channels c JOIN shared_with_channel_teams s ON s.channel_id = c.channel_id AND s.team_id = :team AND COALESCE(s.soft_delete, 0) = 0 "
        "WHERE c.org_id = :org AND c.team_id != :team AND COALESCE(c.soft_delete, 0) = 0 GROUP BY c.id ORDER BY c.id",
        {"team": team["team_id"], "org": _me(tk)["org"]},
    )


def _channel_url(tk, team: dict[str, Any], channel_id: str, name: str) -> str:
    return f"https://teams.microsoft.com/l/channel/{channel_id}/{quote_plus(name)}?groupId={team.get('group_id') or team['team_id']}&tenantId={_me(tk)['tenant']}"


# ======================================================================================================
# Channels
# ======================================================================================================
def _channel_name(tk, team: dict[str, Any], value: Any, *, skip: Any = None) -> str:
    name = _text(value, "displayName", limit=50)
    clash = tk.db.one("SELECT channel_id FROM channels WHERE team_id = :team AND COALESCE(soft_delete, 0) = 0 AND LOWER(display_name) = LOWER(:name)", {"team": team["team_id"], "name": name})
    if clash is not None and clash["channel_id"] != skip:
        raise conflict(f"The team already has a channel named {name}.", field="displayName", channelId=clash["channel_id"])
    return name


def _add_channel_member_row(tk, channel_id: str, key: str, user: dict[str, Any], roles: list[str], now: str) -> None:
    tk.db.insert(
        "channel_members",
        {"id": _next_row_id(tk, "channel_members"), "channel_id": channel_id, "user_id": key, "roles": _dump(roles), "display_name": user.get("display_name"), "email": user.get("mail"),
         "tenant_id": _me(tk)["tenant"], "visible_history_start_datetime": now, "added_at": now},
    )  # fmt: skip


def _member_key(team: dict[str, Any], user_id: str) -> str | None:
    entry = next((item for item in _team_people(team) if item.get("userId") == user_id), None)
    return str(entry["id"]) if entry else None


def create_channel(tk, teamId, displayName, description=None, membershipType="standard", members=None, isFavoriteByDefault=False, **more):
    """POST /teams/{team-id}/channels."""
    team, actor, access = _open_team(tk, teamId, ("Channel", "Group"), write=True, frozen="creating a channel")
    kind = _one_of(membershipType or "standard", ("standard", "private", "shared"), "membershipType")
    if not _allowed(team, access, "allowCreatePrivateChannels" if kind == "private" else "allowCreateUpdateChannels"):
        raise permission_denied(f"The settings of this team do not let its members create {'private ' if kind == 'private' else ''}channels; an owner can.", teamId=team["team_id"])
    mode = more.get("_microsoft_graph_channelCreationMode")
    if mode not in (None, ""):
        _one_of(mode, ("migration",), "_microsoft_graph_channelCreationMode")
        _need(tk, ("Teamwork",), write=True, kind="application", word="Migrate", what="Creating a channel in migration mode")
    name = _channel_name(tk, team, displayName)
    people: list[tuple[str, dict[str, Any], list[str]]] = []
    for position, member in enumerate(members or []):
        if not isinstance(member, dict):
            raise validation_error("Each member must be an object.", field=f"members[{position}]")
        user = _bound_user(tk, member.get("user_odata_bind"), f"members[{position}].user_odata_bind")
        key = _member_key(team, user["user_id"])
        if key is None and kind != "shared":
            raise validation_error(f"{user['display_name']} is not a member of the team; only members of the team can be in its {kind} channels.", field=f"members[{position}].user_odata_bind")
        roles = [_one_of(role, ("owner", "member"), f"members[{position}].roles") for role in (member.get("roles") or ["member"])]
        people.append((key or user["user_id"], user, ["owner"] if "owner" in roles else ["member"]))
    if len({key for key, _, _ in people}) != len(people):
        raise validation_error("A user can be a member only once.", field="members")
    if kind == "standard" and people:
        raise validation_error("A standard channel has no members of its own: every member of the team is in it.", field="members")
    own = (access["entry"] or {}).get("id")
    if kind != "standard" and not any(roles == ["owner"] for _, _, roles in people):
        if own is None:
            raise validation_error(f"A {kind} channel needs an owner: name one in members.", field="members")
        people = [(str(own), actor["row"], ["owner"])] + [item for item in people if item[0] != str(own)]
    elif kind == "standard" and own is not None:
        people = [(str(own), actor["row"], ["owner"])]
    now = _now(tk)
    channel_id = f"19:{_hex(tk, 'channel', 32)}@thread.tacv2"
    tk.db.insert(
        "channels",
        {"id": _next_row_id(tk, "channels"), "org_id": actor["org"], "channel_id": channel_id, "team_id": team["team_id"], "display_name": name, "description": _text(description, "description", required=False, limit=1024),
         "email": None, "web_url": _channel_url(tk, team, channel_id, name), "membership_type": kind, "is_favorite_by_default": int(_flag(isFavoriteByDefault, "isFavoriteByDefault")), "is_archived": 0,
         "created_date_time": now, "soft_delete": 0, "migration_mode": "migration" if mode else None},
    )  # fmt: skip
    for key, user, roles in people:
        _add_channel_member_row(tk, channel_id, key, user, roles, now)
    if kind == "shared":
        tk.db.insert(
            "shared_with_channel_teams",
            {"id": _next_row_id(tk, "shared_with_channel_teams"), "shared_team_id": _guid(tk, "shared"), "channel_id": channel_id, "team_id": team["team_id"], "tenant_id": actor["tenant"],
             "display_name": team.get("display_name"), "is_host_team": 1, "created_at": now, "updated_at": now, "soft_delete": 0},
        )  # fmt: skip
    return _single(f"teams('{team['team_id']}')/channels/$entity", _channel_out(tk, _channel_row(tk, team, channel_id)))


def _may_manage_channel(team: dict[str, Any], channel: dict[str, Any], access: dict[str, Any], flag: str, doing: str) -> None:
    if access["channel_owner"] or access["team_owner"]:
        return
    if not access["restricted"] and _allowed(team, access, flag):
        return
    raise permission_denied(f"Only an owner may {doing} the channel {channel['display_name']} (the settings of the team do not leave it to members).", channelId=channel["channel_id"])


def _is_general(tk, team: dict[str, Any], channel: dict[str, Any]) -> bool:
    primary = _primary_channel(tk, team)
    return primary is not None and primary["channel_id"] == channel["channel_id"]


def _primary_channel(tk, team: dict[str, Any]) -> dict[str, Any] | None:
    """The first channel of a team: General, unless the team was created with another name for it."""
    return tk.db.one("SELECT * FROM channels WHERE team_id = :team AND display_name = :name AND COALESCE(soft_delete, 0) = 0 ORDER BY id", {"team": team["team_id"], "name": team.get("first_channel_name") or "General"})


def update_channel(tk, teamId, channelId, displayName=None, description=None, isFavoriteByDefault=None, **_ignored):
    """PATCH /teams/{team-id}/channels/{channel-id}."""
    team, channel, _, access = _open_channel(tk, teamId, channelId, ("Channel", "ChannelSettings", "Group"), write=True, level="see", frozen="changing a channel")
    if displayName is None and description is None and isFavoriteByDefault is None:
        raise validation_error("Give displayName, description or isFavoriteByDefault to change.")
    _may_manage_channel(team, channel, access, "allowCreateUpdateChannels", "change")
    changes: dict[str, Any] = {}
    if displayName is not None:
        name = _channel_name(tk, team, displayName, skip=channel["channel_id"])
        if name != channel["display_name"] and _is_general(tk, team, channel):
            raise validation_error("The General channel cannot be renamed.", field="displayName")
        changes.update(display_name=name, web_url=_channel_url(tk, team, channel["channel_id"], name))
    if description is not None:
        changes["description"] = _text(description, "description", required=False, limit=1024)
    if isFavoriteByDefault is not None:
        changes["is_favorite_by_default"] = int(_flag(isFavoriteByDefault, "isFavoriteByDefault"))
    tk.db.update("channels", changes, {"id": channel["id"]})
    return _single(f"teams('{team['team_id']}')/channels/$entity", _channel_out(tk, _channel_row(tk, team, channel["channel_id"])))


def delete_channel(tk, teamId, channelId, **_ignored):
    """DELETE /teams/{team-id}/channels/{channel-id}: a soft delete. The General channel stays."""
    team, channel, _, access = _open_channel(tk, teamId, channelId, ("Channel", "Group"), write=True, level="see")
    if channel["team_id"] != team["team_id"]:
        raise validation_error("This channel belongs to another team and is only shared with this one; unshare it instead.", field="channelId")
    _may_manage_channel(team, channel, access, "allowDeleteChannels", "delete")
    if _is_general(tk, team, channel):
        raise validation_error("The General channel of a team cannot be deleted.", field="channelId")
    tk.db.update("channels", {"soft_delete": 1}, {"id": channel["id"]})
    return _done(f"The channel {channel['display_name']} was deleted (soft delete).", teamId=team["team_id"], channelId=channel["channel_id"])


def _channels_listing(tk, context: str, rows: list[dict[str, Any]], *, top=None, skip=None, filter=None, select=None, team: dict[str, Any] | None = None, basic: bool = False) -> dict[str, Any]:
    items = _filtered([_channel_out(tk, row) for row in rows], filter)
    if basic:
        items = [{"displayName": item["displayName"], "description": item["description"], "id": item["id"]} for item in items]
    if team is not None:
        owner = {row["channel_id"]: row["team_id"] for row in rows}
        tenant = _me(tk)["tenant"]
        items = [{"@odata.id": f"{GRAPH}/tenants/{tenant}/teams/{owner[item['id']]}/channels/{item['id']}", **item} for item in items]
        if basic:
            items = [{key: value for key, value in item.items() if key != "id"} for item in items]
    return _listing(context, items, top=top, skip=skip, select=select, keep=("@odata.id",), always_count=True)


def list_channels(tk, teamId, _top=50, _skip=0, _filter=None, _select=None, **_ignored):
    """GET /teams/{team-id}/channels."""
    team, actor, access = _open_team(tk, teamId, CHANNEL_READ)
    rows = _visible_channels(tk, team, actor, access, _team_channels(tk, team))
    return _channels_listing(tk, f"teams('{team['team_id']}')/channels", rows, top=_top, skip=_skip, filter=_filter, select=_select)


def list_all_channels(tk, teamId, _filter=None, _select=None, **_ignored):
    """GET /teams/{team-id}/allChannels: the team's own channels and the channels other teams share with it."""
    team, actor, access = _open_team(tk, teamId, CHANNEL_READ)
    rows = _visible_channels(tk, team, actor, access, _team_channels(tk, team) + _incoming_channels(tk, team))
    basic = not _holds(actor, ("ChannelSettings", "Group"))
    return _channels_listing(tk, f"teams('{team['team_id']}')/allChannels", rows, filter=_filter, select=_select, team=team, basic=basic)


def list_incoming_channels(tk, teamId, _filter=None, _select=None, **_ignored):
    """GET /teams/{team-id}/incomingChannels: channels of other teams that are shared with this team."""
    team, actor, access = _open_team(tk, teamId, CHANNEL_READ)
    rows = _visible_channels(tk, team, actor, access, _incoming_channels(tk, team))
    return _channels_listing(tk, f"teams('{team['team_id']}')/incomingChannels", rows, filter=_filter, select=_select, team=team)


def get_primary_channel(tk, teamId, _filter=None, _select=None, _expand=None, **_ignored):
    """GET /teams/{team-id}/primaryChannel: the General channel."""
    team, _, _ = _open_team(tk, teamId, CHANNEL_READ)
    shown = _expanded(_expand, ("members", "tabs"))
    row = _primary_channel(tk, team)
    if row is None:
        raise not_found("primary channel", team["team_id"], field="teamId", reason="this team has no General channel")
    item = _channel_out(tk, row)
    if not _filtered([item], _filter):
        raise not_found("primary channel", team["team_id"], field="_filter", reason="the General channel does not match the filter")
    result = _single(f"teams('{team['team_id']}')/primaryChannel/$entity", item, _select)
    if "members" in shown:
        result["members"] = [_channel_member_out(tk, member) for member in _channel_member_rows(tk, row)]
    if "tabs" in shown:
        result["tabs"] = [{key: value for key, value in _tab_out(tk, tab).items() if key != "teamsApp"} for tab in _channel_tab_rows(tk, row)]
    return result


def archive_channel(tk, teamId, channelId, **_ignored):
    """POST /teams/{team-id}/channels/{channel-id}/archive."""
    team, channel, _, access = _open_channel(tk, teamId, channelId, ("Channel", "ChannelSettings", "Group"), write=True, level="see")
    if not access["channel_owner"] and not access["team_owner"]:
        raise permission_denied("Only an owner may archive a channel.", channelId=channel["channel_id"])
    if _is_general(tk, team, channel):
        raise validation_error("The General channel cannot be archived.", field="channelId")
    if channel.get("is_archived"):
        raise invalid_transition(f"The channel {channel['display_name']} is already archived.", channelId=channel["channel_id"])
    tk.db.update("channels", {"is_archived": 1}, {"id": channel["id"]})
    return _done(f"The channel {channel['display_name']} was archived and is now read-only.", teamId=team["team_id"], channelId=channel["channel_id"], isArchived=True)


def unarchive_channel(tk, teamId, channelId, **_ignored):
    """POST /teams/{team-id}/channels/{channel-id}/unarchive."""
    team, channel, _, access = _open_channel(tk, teamId, channelId, ("Channel", "ChannelSettings", "Group"), write=True, level="see")
    if not access["channel_owner"] and not access["team_owner"]:
        raise permission_denied("Only an owner may unarchive a channel.", channelId=channel["channel_id"])
    if not channel.get("is_archived"):
        raise invalid_transition(f"The channel {channel['display_name']} is not archived.", channelId=channel["channel_id"])
    tk.db.update("channels", {"is_archived": 0}, {"id": channel["id"]})
    return _done(f"The channel {channel['display_name']} was unarchived; its members can write in it again.", teamId=team["team_id"], channelId=channel["channel_id"], isArchived=False)


def complete_channel_migration(tk, teamId, channelId, **_ignored):
    """POST /teams/{team-id}/channels/{channel-id}/completeMigration: once, for a channel in migration mode."""
    _need(tk, ("Teamwork",), write=True, kind="application", word="Migrate", what="completeMigration")
    team, channel, _, _ = _open_channel(tk, teamId, channelId, ("Teamwork",), write=True, level="see")
    if channel.get("migration_mode") != "migration":
        state = "its migration was completed before" if channel.get("migration_mode") == "completed" else "it was never in migration mode"
        raise invalid_transition(f"The channel {channel['display_name']} is not in migration mode: {state}.", channelId=channel["channel_id"], migrationMode=channel.get("migration_mode"))
    tk.db.update("channels", {"migration_mode": "completed"}, {"id": channel["id"]})
    return _done(f"The migration of the channel {channel['display_name']} was completed; it is an ordinary channel now.", teamId=team["team_id"], channelId=channel["channel_id"], migrationMode="completed")


def provision_channel_email(tk, teamId, channelId, **_ignored):
    """POST .../provisionEmail: gives the channel an e-mail address, or returns the one it has. No mailbox exists behind it."""
    _need(tk, ("ChannelSettings",), write=True, kind="delegated")
    team, channel, _, access = _open_channel(tk, teamId, channelId, ("ChannelSettings",), write=True, level="content")
    email = channel.get("email")
    if not email:
        if not access["channel_owner"] and not access["team_owner"] and not access["channel_member"]:
            raise permission_denied("Only members of the channel can give it an e-mail address.", channelId=channel["channel_id"])
        if channel.get("is_archived") or team.get("is_archived"):
            raise invalid_transition("An archived channel is read-only and takes no new e-mail address.", channelId=channel["channel_id"])
        email = f"{_hex(tk, 'channel-email', 8)}.{_me(tk)['domain']}@amer.teams.ms"
        tk.db.update("channels", {"email": email}, {"id": channel["id"]})
    return {"@odata.context": CONTEXT + "microsoft.graph.provisionChannelEmailResult", "@odata_type": "#microsoft.graph.provisionChannelEmailResult", "email": email}


def remove_channel_email(tk, teamId, channelId, **_ignored):
    """POST .../removeEmail."""
    _need(tk, ("ChannelSettings",), write=True, kind="delegated")
    team, channel, _, access = _open_channel(tk, teamId, channelId, ("ChannelSettings",), write=True, level="content")
    if not channel.get("email"):
        raise validation_error(f"The channel {channel['display_name']} has no e-mail address to remove.", field="channelId")
    tk.db.update("channels", {"email": None}, {"id": channel["id"]})
    return _done(f"The e-mail address of the channel {channel['display_name']} was removed.", teamId=team["team_id"], channelId=channel["channel_id"], removedEmail=channel["email"])


def get_files_folder(tk, teamId, channelId, **_ignored):
    """GET .../filesFolder: the folder that holds the files of the channel (it exists once a file was uploaded)."""
    team, channel, _, _ = _open_channel(tk, teamId, channelId, ("Files", "Sites", "Group", "ChannelSettings"))
    row = tk.db.one("SELECT * FROM channel_files_folders WHERE channel_id = :channel ORDER BY id", {"channel": channel["channel_id"]})
    if row is None:
        raise not_found("files folder", channel["channel_id"], field="channelId", reason="no file was ever uploaded to this channel, so it has no folder yet")
    return {
        "@odata.context": f"{CONTEXT}teams('{team['team_id']}')/channels('{channel['channel_id']}')/filesFolder/$entity",
        "id": row["drive_item_id"], "createdDateTime": _z(row.get("created_date_time")), "lastModifiedDateTime": _z(row.get("last_modified_date_time")), "name": row.get("name"),
        "webUrl": row.get("web_url"), "size": row.get("size"), "eTag": row.get("e_tag"), "cTag": row.get("c_tag"), "description": row.get("description"), "webDavUrl": row.get("web_dav_url"),
        "createdBy": _j(row.get("created_by_json")), "lastModifiedBy": _j(row.get("last_modified_by_json")),
        "parentReference": {"driveId": row.get("drive_id"), "driveType": row.get("drive_type"), "id": row.get("parent_id"), "path": row.get("parent_path"), "name": row.get("parent_name"), "siteId": row.get("parent_site_id")},
        "fileSystemInfo": {"createdDateTime": _z(row.get("fs_created_date_time")), "lastModifiedDateTime": _z(row.get("fs_last_modified_date_time"))},
        "folder": {"childCount": row.get("child_count")},
    }  # fmt: skip


# ----------------------------------------------------------------------------------------- channel members
def _channel_member_rows(tk, channel: dict[str, Any]) -> list[dict[str, Any]]:
    return tk.db.query("SELECT * FROM channel_members WHERE channel_id = :channel ORDER BY id", {"channel": channel["channel_id"]})


def _channel_member_out(tk, row: dict[str, Any], *, full: bool = True) -> dict[str, Any]:
    entry = _memberships(tk).get(str(row["user_id"]))
    shown = {
        "@odata_type": MEMBER_TYPE,
        "id": str(row["user_id"]),
        "roles": _j(row.get("roles"), []),
        "displayName": row.get("display_name"),
        "userId": entry.get("userId") if entry else row["user_id"],
        "email": row.get("email"),
    }
    if full:
        shown.update(tenantId=row.get("tenant_id"), visibleHistoryStartDateTime=_z(row.get("visible_history_start_datetime")))
    return shown


def _channel_membership(tk, channel: dict[str, Any], membership_id: Any) -> dict[str, Any]:
    text = _text(membership_id, "membershipId") or ""
    row = tk.db.one("SELECT * FROM channel_members WHERE channel_id = :channel AND user_id = :key", {"channel": channel["channel_id"], "key": text})
    if row is None:
        raise not_found("channel member", text, field="membershipId", channelId=channel["channel_id"])
    return row


def list_channel_members(tk, teamId, channelId, _top=100, _filter=None, _select=None, **_ignored):
    """GET .../channels/{channel-id}/members: the members the channel has of its own."""
    team, channel, _, _ = _open_channel(tk, teamId, channelId, ("ChannelMember", "Group"))
    items = _filtered([_channel_member_out(tk, row) for row in _channel_member_rows(tk, channel)], _filter)
    return _listing(f"teams('{team['team_id']}')/channels('{channel['channel_id']}')/members", items, top=_top, select=_select, keep=("@odata_type",), always_count=True)


def list_all_channel_members(tk, teamId, channelId, _filter=None, _select=None, **_ignored):
    """GET .../channels/{channel-id}/allMembers: its own members and, in a standard channel, every member of the team."""
    team, channel, _, _ = _open_channel(tk, teamId, channelId, ("ChannelMember", "Group"))
    items = [_channel_member_out(tk, row, full=False) for row in _channel_member_rows(tk, channel)]
    if channel.get("membership_type") == "standard":
        known = {item["id"] for item in items}
        host = tk.db.one("SELECT * FROM teams WHERE team_id = :team", {"team": channel["team_id"]}) or team
        for entry in _team_people(host):
            if str(entry.get("id")) not in known:
                items.append({"@odata_type": MEMBER_TYPE, "id": str(entry.get("id")), "roles": entry.get("roles") or [], "displayName": entry.get("displayName"), "userId": entry.get("userId"), "email": entry.get("email")})
    return _listing(f"teams('{team['team_id']}')/channels('{channel['channel_id']}')/allMembers", _filtered(items, _filter), select=_select, keep=("@odata_type",), always_count=True)


def _own_members_only(channel: dict[str, Any], doing: str) -> None:
    if channel.get("membership_type") not in ("private", "shared"):
        raise validation_error(f"Members can be {doing} only in private and shared channels; {channel['display_name']} is a standard channel, which every member of the team is in.", field="channelId", membershipType=channel.get("membership_type"))


def _channel_owner_only(access: dict[str, Any], channel: dict[str, Any], doing: str) -> None:
    if not access["channel_owner"]:
        raise permission_denied(f"Only an owner of the channel {channel['display_name']} may {doing}.", channelId=channel["channel_id"])


def add_channel_member(tk, teamId, channelId, user_odata_bind, _odata_type=MEMBER_TYPE, roles=None, **_ignored):
    """POST .../channels/{channel-id}/members (private and shared channels)."""
    team, channel, _, access = _open_channel(tk, teamId, channelId, ("ChannelMember", "Group"), write=True, level="see")
    if _odata_type != MEMBER_TYPE:
        raise validation_error(f"_odata_type must be {MEMBER_TYPE}.", field="_odata_type")
    _own_members_only(channel, "added")
    _channel_owner_only(access, channel, "add members")
    named = [_one_of(role, ("owner", "member"), "roles") for role in (roles or [])]
    user = _bound_user(tk, user_odata_bind, "user_odata_bind")
    if not user.get("account_enabled"):
        raise not_found("user", user["user_id"], field="user_odata_bind", reason="the account is disabled")
    host = tk.db.one("SELECT * FROM teams WHERE team_id = :team", {"team": channel["team_id"]}) or team
    key = _member_key(host, user["user_id"]) or _member_key(team, user["user_id"])
    if key is None and channel.get("membership_type") == "private":
        raise validation_error(f"{user['display_name']} is not a member of the team; only members of the team can be in its private channels.", field="user_odata_bind")
    key = key or user["user_id"]
    if tk.db.exists("SELECT 1 FROM channel_members WHERE channel_id = :channel AND user_id = :key", {"channel": channel["channel_id"], "key": key}):
        raise conflict(f"{user['display_name']} is already a member of the channel {channel['display_name']}.", membershipId=key)
    _add_channel_member_row(tk, channel["channel_id"], key, user, ["owner"] if "owner" in named else ["member"], _now(tk))
    return {"@odata.context": f"{CONTEXT}teams('{team['team_id']}')/channels('{channel['channel_id']}')/members/$entity", **_channel_member_out(tk, _channel_membership(tk, channel, key))}


def get_channel_member(tk, teamId, channelId, membershipId, **_ignored):
    """GET .../channels/{channel-id}/members/{membership-id}."""
    team, channel, _, _ = _open_channel(tk, teamId, channelId, ("ChannelMember", "Group"))
    return {"@odata.context": f"{CONTEXT}teams('{team['team_id']}')/channels('{channel['channel_id']}')/members/$entity", **_channel_member_out(tk, _channel_membership(tk, channel, membershipId))}


def _other_owners(tk, channel: dict[str, Any], member: dict[str, Any]) -> int:
    return sum(1 for row in _channel_member_rows(tk, channel) if row["id"] != member["id"] and "owner" in _j(row.get("roles"), []))


def update_channel_member(tk, teamId, channelId, membershipId, _odata_type, roles, **_ignored):
    """PATCH .../channels/{channel-id}/members/{membership-id}: owner or member (private and shared channels)."""
    team, channel, _, access = _open_channel(tk, teamId, channelId, ("ChannelMember", "Group"), write=True, level="see")
    if _odata_type != MEMBER_TYPE:
        raise validation_error(f"_odata_type must be {MEMBER_TYPE}.", field="_odata_type")
    if not isinstance(roles, list):
        raise validation_error("roles must be a list: ['owner'] or ['member'].", field="roles")
    named = [_one_of(role, ("owner", "member"), "roles") for role in roles]
    member = _channel_membership(tk, channel, membershipId)
    _own_members_only(channel, "changed")
    _channel_owner_only(access, channel, "change the roles of its members")
    new = ["owner"] if "owner" in named else ["member"]
    if new == ["member"] and "owner" in _j(member.get("roles"), []) and _other_owners(tk, channel, member) == 0:
        raise conflict(f"{member['display_name']} is the only owner of the channel; make someone else an owner first.", membershipId=str(member["user_id"]))
    tk.db.update("channel_members", {"roles": _dump(new)}, {"id": member["id"]})
    shown = _channel_member_out(tk, _channel_membership(tk, channel, member["user_id"]))
    shown.pop("visibleHistoryStartDateTime", None)
    return {"@odata.context": f"{CONTEXT}teams('{team['team_id']}')/channels('{channel['channel_id']}')/members/$entity", **shown}


def remove_channel_member(tk, teamId, channelId, membershipId, **_ignored):
    """DELETE .../channels/{channel-id}/members/{membership-id} (private and shared channels). A member may leave."""
    team, channel, actor, access = _open_channel(tk, teamId, channelId, ("ChannelMember", "Group"), write=True, level="see")
    member = _channel_membership(tk, channel, membershipId)
    _own_members_only(channel, "removed")
    if not (access["row"] is not None and access["row"]["id"] == member["id"]):
        _channel_owner_only(access, channel, "remove other members")
    if "owner" in _j(member.get("roles"), []) and _other_owners(tk, channel, member) == 0:
        raise conflict(f"{member['display_name']} is the only owner of the channel; make someone else an owner first.", membershipId=str(member["user_id"]))
    tk.db.delete("channel_members", {"id": member["id"]})
    return _done(f"{member['display_name']} was removed from the channel {channel['display_name']}.", teamId=team["team_id"], channelId=channel["channel_id"], membershipId=str(member["user_id"]))


# ----------------------------------------------------------------------------------------- channel messages
def _channel_message_row(tk, channel: dict[str, Any], message_id: Any, reply_id: Any = None) -> dict[str, Any]:
    text = _text(message_id, "messageId") or ""
    row = tk.db.one("SELECT * FROM channel_messages WHERE channel_id = :channel AND message_id = :message", {"channel": channel["channel_id"], "message": text})
    if row is None:
        raise not_found("channel message", text, field="messageId", channelId=channel["channel_id"])
    if reply_id in (None, ""):
        return row
    reply = tk.db.one("SELECT * FROM channel_messages WHERE channel_id = :channel AND message_id = :reply AND reply_to_id = :message", {"channel": channel["channel_id"], "reply": str(reply_id).strip(), "message": text})
    if reply is None:
        raise not_found("reply", str(reply_id).strip(), field="replyId", messageId=text)
    return reply


def _named(tk, person: Any) -> Any:
    """A person of a channel message as Graph names them: the data keeps the team membership id, the result shows the user id."""
    if isinstance(person, dict) and (entry := _memberships(tk).get(str(person.get("id")))) is not None:
        return {**person, "id": entry.get("userId")}
    return person


def _named_reactions(tk, reactions: list[Any]) -> list[Any]:
    return [{**item, "user": _named(tk, item.get("user"))} if isinstance(item, dict) else item for item in reactions]


def _channel_message_out(tk, row: dict[str, Any], *, retained: bool = False) -> dict[str, Any]:
    item = _message_out(row, retained=retained)
    if isinstance(item.get("from"), dict):
        item["from"] = {**item["from"], "user": _named(tk, item["from"].get("user"))}
    item["reactions"] = _named_reactions(tk, item["reactions"])
    item["mentions"] = [
        {**mention, "mentioned": {**mention["mentioned"], "user": _named(tk, mention["mentioned"]["user"])} if isinstance(mention["mentioned"].get("user"), dict) else _named(tk, mention["mentioned"])}
        if isinstance(mention, dict) and isinstance(mention.get("mentioned"), dict) else mention
        for mention in item["mentions"]
    ]
    item["messageHistory"] = [{**entry, "reaction": {**entry["reaction"], "user": _named(tk, entry["reaction"].get("user"))}} if isinstance(entry, dict) and isinstance(entry.get("reaction"), dict) else entry for entry in item["messageHistory"]]
    return item


def _channel_sender(actor: dict[str, Any], access: dict[str, Any]) -> dict[str, Any]:
    """The acting user as channel messages store people: under the id of their membership in the team."""
    return {**_sender(actor), "id": str((access.get("entry") or {}).get("id") or actor["id"])}


def _message_context(team: dict[str, Any], channel: dict[str, Any], row: dict[str, Any] | None = None) -> str:
    base = f"{CONTEXT}teams('{team['team_id']}')/channels('{channel['channel_id']}')/messages"
    if row is not None and row.get("reply_to_id"):
        return f"{base}('{row['reply_to_id']}')/replies/$entity"
    return base + "/$entity"


def list_channel_messages(tk, teamId, channelId, _top=20, _expand=None, **_ignored):
    """GET .../channels/{channel-id}/messages: the messages that start a conversation, newest first (``_expand=replies``)."""
    team, channel, _, _ = _open_channel(tk, teamId, channelId, MESSAGE_FAMILIES)
    with_replies = bool(_expanded(_expand, ("replies",)))
    rows = tk.db.query("SELECT * FROM channel_messages WHERE channel_id = :channel ORDER BY created_datetime DESC, id DESC", {"channel": channel["channel_id"]})
    items = []
    for row in rows:
        if row.get("reply_to_id"):
            continue
        item = _channel_message_out(tk, row)
        if with_replies:
            item["replies"] = [_channel_message_out(tk, reply) for reply in reversed(rows) if reply.get("reply_to_id") == row["message_id"]]
        items.append(item)
    return _listing(f"teams('{team['team_id']}')/channels('{channel['channel_id']}')/messages", items, top=_top, always_count=True)


def get_all_channel_messages(tk, teamId, _top=50, model=None, _filter=None, **_ignored):
    """GET /teams/{team-id}/channels/getAllMessages: every message and reply of every channel of the team, oldest first."""
    _need(tk, ("ChannelMessage",), kind="application", what="getAllMessages")
    team = _team_row(tk, teamId)
    if model not in (None, ""):
        _one_of(model, ("A", "B"), "model")
    rows = tk.db.query(
        "SELECT m.* FROM channel_messages m JOIN channels c ON c.channel_id = m.channel_id AND COALESCE(c.soft_delete, 0) = 0 WHERE c.team_id = :team ORDER BY m.created_datetime, m.id", {"team": team["team_id"]}
    )
    items = _filtered([_channel_message_out(tk, row) for row in rows], _filter, extra=("from", "body"))
    return _listing(f"teams('{team['team_id']}')/channels/getAllMessages", items, top=_top, always_count=True)


def get_channel_message(tk, teamId, channelId, messageId, replyId=None, **_ignored):
    """GET .../messages/{message-id} or .../messages/{message-id}/replies/{reply-id}."""
    team, channel, _, _ = _open_channel(tk, teamId, channelId, MESSAGE_FAMILIES)
    row = _channel_message_row(tk, channel, messageId, replyId)
    return {"@odata.context": _message_context(team, channel, row), **_channel_message_out(tk, row)}


def list_channel_message_replies(tk, teamId, channelId, messageId, _top=50, _skip=0, _filter=None, _orderby=None, **_ignored):
    """GET .../messages/{message-id}/replies, oldest first."""
    team, channel, _, _ = _open_channel(tk, teamId, channelId, MESSAGE_FAMILIES)
    parent = _channel_message_row(tk, channel, messageId)
    rows = tk.db.query("SELECT * FROM channel_messages WHERE channel_id = :channel AND reply_to_id = :message ORDER BY created_datetime, id", {"channel": channel["channel_id"], "message": parent["message_id"]})
    items = _ordered(_filtered([_channel_message_out(tk, row) for row in rows], _filter, extra=("from", "body")), _orderby)
    return _listing(f"teams('{team['team_id']}')/channels('{channel['channel_id']}')/messages('{parent['message_id']}')/replies", items, top=_top, skip=_skip, always_count=True)


def send_channel_message(tk, teamId, channelId, body, subject=None, attachments=None, mentions=None, importance="normal", **_ignored):
    """POST .../channels/{channel-id}/messages: a member of the channel starts a conversation."""
    team, channel, actor, access = _open_channel(tk, teamId, channelId, MESSAGE_FAMILIES, write=True, level="post", frozen="sending a message")
    content = _message_body(body)
    level = _one_of(importance or "normal", ("normal", "high", "urgent"), "importance")
    files, named = _attachments(tk, attachments or []), _mentions(tk, mentions or [])
    now = _now(tk)
    message_id = _hex(tk, "message", 16)
    tk.db.insert(
        "channel_messages",
        {
            "id": _next_row_id(tk, "channel_messages"), "message_id": message_id, "channel_id": channel["channel_id"], "team_id": channel["team_id"], "reply_to_id": None, "etag": _hex(tk, "etag", 16),
            "message_type": "message", "created_datetime": now, "last_modified_datetime": now, "last_edited_datetime": None, "deleted_datetime": None, "subject": _text(subject, "subject", required=False, limit=255),
            "summary": None, "importance": level, "locale": "en-us", "web_url": f"https://teams.microsoft.com/l/message/{channel['channel_id']}/{message_id}?tenantId={actor['tenant']}",
            "channel_identity_json": _dump({"teamId": channel["team_id"], "channelId": channel["channel_id"]}), "policy_violation_json": None, "on_behalf_of_json": None, "event_detail_json": None,
            "from_json": _dump({"application": None, "device": None, "user": _channel_sender(actor, access)}), "body_json": _dump(content), "attachments_json": _dump(files), "mentions_json": _dump(named),
            "reactions_json": "[]", "message_history_json": "[]",
        },
    )  # fmt: skip
    row = _channel_message_row(tk, channel, message_id)
    return {"@odata.context": _message_context(team, channel), **_channel_message_out(tk, row)}


def _may_remove_message(team: dict[str, Any], actor: dict[str, Any], access: dict[str, Any], message: dict[str, Any], doing: str) -> None:
    owner = access["channel_owner"] or access["team_owner"]
    if _sent_by(message) in ({actor["id"], str((access.get("entry") or {}).get("id"))}):
        if owner or _setting(team, "messaging", "allowUserDeleteMessages", True):
            return
        raise permission_denied(f"The settings of this team do not let members {doing} their own messages.", setting="allowUserDeleteMessages")
    if owner and _setting(team, "messaging", "allowOwnerDeleteMessages", True):
        return
    raise permission_denied(f"Only the sender can {doing} this message, or an owner where the settings of the team allow it.", setting="allowOwnerDeleteMessages", sender=_sent_by(message))


def soft_delete_channel_message(tk, teamId, channelId, messageId, replyId=None, **_ignored):
    """POST .../messages/{message-id}[/replies/{reply-id}]/softDelete."""
    team, channel, actor, access = _open_channel(tk, teamId, channelId, MESSAGE_FAMILIES, write=True, frozen="deleting a message")
    message = _channel_message_row(tk, channel, messageId, replyId)
    _may_remove_message(team, actor, access, message, "delete")
    if message.get("deleted_datetime") is not None:
        raise invalid_transition("This message is already deleted.", messageId=message["message_id"], deletedDateTime=_z(message["deleted_datetime"]))
    now = _now(tk)
    tk.db.update("channel_messages", {"deleted_datetime": now, "last_modified_datetime": now}, {"id": message["id"]})
    return _done("The message was deleted (soft delete). undo_soft_delete_channel_message brings it back.", teamId=team["team_id"], channelId=channel["channel_id"], messageId=message["message_id"], deletedDateTime=_z(now))


def undo_soft_delete_channel_message(tk, teamId, channelId, messageId, replyId=None, **_ignored):
    """POST .../messages/{message-id}[/replies/{reply-id}]/undoSoftDelete."""
    team, channel, actor, access = _open_channel(tk, teamId, channelId, MESSAGE_FAMILIES, write=True, frozen="restoring a message")
    message = _channel_message_row(tk, channel, messageId, replyId)
    _may_remove_message(team, actor, access, message, "restore")
    if message.get("deleted_datetime") is None:
        raise invalid_transition("This message is not deleted.", messageId=message["message_id"])
    tk.db.update("channel_messages", {"deleted_datetime": None, "last_modified_datetime": _now(tk)}, {"id": message["id"]})
    return _done("The message was restored.", teamId=team["team_id"], channelId=channel["channel_id"], messageId=message["message_id"], deletedDateTime=None)


def update_channel_message(tk, teamId, channelId, messageId, replyId=None, model=None, messageType=None, subject=None, summary=None, importance=None, locale=None, body=None, attachments=None, mentions=None, reactions=None, messageHistory=None, policyViolation=None, **more):
    """PATCH .../messages/{message-id}[/replies/{reply-id}]: the sender edits their message; policyViolation is for applications."""
    team, channel, actor, access = _open_channel(tk, teamId, channelId, MESSAGE_FAMILIES, write=True, frozen="changing a message")
    message = _channel_message_row(tk, channel, messageId, replyId)
    if messageType not in (None, "") and messageType != message.get("message_type"):
        raise validation_error("The type of a message cannot be changed.", field="messageType")
    sender = more.get("from")
    if sender is not None and ((sender.get("user") or {}).get("id") if isinstance(sender, dict) else None) not in (_sent_by(message), _named(tk, {"id": _sent_by(message)})["id"]):
        raise validation_error("The sender of a message cannot be changed.", field="from")
    fields = {"body": body, "subject": subject, "summary": summary, "importance": importance, "locale": locale, "attachments": attachments, "mentions": mentions, "reactions": reactions, "messageHistory": messageHistory, "policyViolation": policyViolation}
    if any(value is not None for name, value in fields.items() if name != "policyViolation") and _is_sender(tk, actor, message):
        if not (access["channel_owner"] or access["team_owner"] or _setting(team, "messaging", "allowUserEditMessages", True)):
            raise permission_denied("The settings of this team do not let members edit their messages.", setting="allowUserEditMessages")
    changes = _message_changes(tk, actor, message, fields)
    tk.db.update("channel_messages", changes, {"id": message["id"]})
    row = tk.db.one("SELECT * FROM channel_messages WHERE id = :id", {"id": message["id"]})
    return {"@odata.context": _message_context(team, channel, row), **_channel_message_out(tk, row)}


def set_channel_message_reaction(tk, teamId, channelId, messageId, reactionType, replyId=None, **_ignored):
    """POST .../messages/{message-id}[/replies/{reply-id}]/setReaction."""
    team, channel, actor, access = _open_channel(tk, teamId, channelId, MESSAGE_FAMILIES, write=True, level="post", frozen="reacting to a message")
    message = _channel_message_row(tk, channel, messageId, replyId)
    result = _react(tk, "channel_messages", actor, message, reactionType, add=True, identity=_channel_sender(actor, access))
    return _done("The reaction was set.", teamId=team["team_id"], channelId=channel["channel_id"], **{**result, "reactions": _named_reactions(tk, result["reactions"])})


def unset_channel_message_reaction(tk, teamId, channelId, messageId, reactionType, replyId=None, **_ignored):
    """POST .../messages/{message-id}[/replies/{reply-id}]/unsetReaction."""
    team, channel, actor, _ = _open_channel(tk, teamId, channelId, MESSAGE_FAMILIES, write=True, level="post", frozen="reacting to a message")
    message = _channel_message_row(tk, channel, messageId, replyId)
    result = _react(tk, "channel_messages", actor, message, reactionType, add=False)
    return _done("The reaction was removed.", teamId=team["team_id"], channelId=channel["channel_id"], **{**result, "reactions": _named_reactions(tk, result["reactions"])})


# ----------------------------------------------------------------------------------------- tabs in a channel
def _channel_tab_rows(tk, channel: dict[str, Any]) -> list[dict[str, Any]]:
    return tk.db.query("SELECT * FROM teams_channel_tabs WHERE channel_id = :channel ORDER BY CAST(COALESCE(sort_order_index, '999') AS INTEGER), created_at, tab_id", {"channel": channel["channel_id"]})


def _channel_tab_row(tk, channel: dict[str, Any], tab_id: Any) -> dict[str, Any]:
    text = _text(tab_id, "tabId") or ""
    row = tk.db.one("SELECT * FROM teams_channel_tabs WHERE channel_id = :channel AND tab_id = :tab", {"channel": channel["channel_id"], "tab": text})
    if row is None:
        raise not_found("tab", text, field="tabId", channelId=channel["channel_id"])
    return row


def _may_edit_tabs(team: dict[str, Any], channel: dict[str, Any], access: dict[str, Any]) -> None:
    if access["channel_owner"] or access["team_owner"] or (access["channel_member"] and _allowed(team, access, "allowCreateUpdateRemoveTabs")):
        return
    raise permission_denied(f"The settings of this team leave the tabs of the channel {channel['display_name']} to its owners.", setting="allowCreateUpdateRemoveTabs")


def list_tabs_in_channel(tk, teamId, channelId, _filter=None, _select=None, _expand=None, **_ignored):
    """GET .../channels/{channel-id}/tabs."""
    team, channel, _, _ = _open_channel(tk, teamId, channelId, ("TeamsTab", "Group"))
    items = [_tab_out(tk, row) for row in _channel_tab_rows(tk, channel)]
    return _tabs_listing(f"teams('{team['team_id']}')/channels('{channel['channel_id']}')/tabs", items, select=_select, expand=_expand, filter=_filter)


def add_tabs_to_channels(tk, teamId, channelId, displayName, teamsApp_odata_bind, configuration=None, **_ignored):
    """POST .../channels/{channel-id}/tabs. The app of the tab must be installed in the team."""
    team, channel, actor, access = _open_channel(tk, teamId, channelId, ("TeamsTab", "Group"), write=True, frozen="adding a tab")
    _may_edit_tabs(team, channel, access)
    app = _app(tk, teamsApp_odata_bind)
    name = _text(displayName, "displayName", limit=256)
    settings = _tab_configuration(configuration) if configuration is not None else {}
    if not tk.db.exists("SELECT 1 FROM installed_apps WHERE team_id = :team AND teams_app_id = :app AND COALESCE(soft_delete, 0) = 0", {"team": channel["team_id"], "app": app["app_id"]}):
        raise validation_error(f"The app {app['display_name']} is not installed in this team, so it cannot back a tab (get_team with _expand=installedApps lists the installed apps).", field="teamsApp_odata_bind", appId=app["app_id"])
    now = _now(tk)
    tab_id = _guid(tk, "tab")
    position = tk.db.scalar("SELECT COUNT(*) FROM teams_channel_tabs WHERE channel_id = :channel", {"channel": channel["channel_id"]})
    tk.db.insert(
        "teams_channel_tabs",
        {"org_id": actor["org"], "team_id": channel["team_id"], "channel_id": channel["channel_id"], "tab_id": tab_id, "display_name": name,
         "web_url": _tab_url(app["app_id"], settings.get("entityId") or tab_id, {"channelId": channel["channel_id"]}), "app_id": app["app_id"], "sort_order_index": str(position),
         "configuration_json": _dump(settings), "created_at": now, "updated_at": now},
    )  # fmt: skip
    return _tab_single(f"teams('{team['team_id']}')/channels('{channel['channel_id']}')/tabs/$entity", _tab_out(tk, _channel_tab_row(tk, channel, tab_id)), expand="teamsApp")


def get_channel_tab(tk, teamId, channelId, tabId, _expand=None, _select=None, **_ignored):
    """GET .../channels/{channel-id}/tabs/{tab-id}."""
    team, channel, _, _ = _open_channel(tk, teamId, channelId, ("TeamsTab", "Group"))
    return _tab_single(f"teams('{team['team_id']}')/channels('{channel['channel_id']}')/tabs/$entity", _tab_out(tk, _channel_tab_row(tk, channel, tabId)), _select, _expand)


def update_channel_tab(tk, teamId, channelId, tabId, displayName=None, configuration=None, **_ignored):
    """PATCH .../channels/{channel-id}/tabs/{tab-id}: the name and the configuration (which is replaced as a whole)."""
    team, channel, _, access = _open_channel(tk, teamId, channelId, ("TeamsTab", "Group"), write=True, frozen="changing a tab")
    tab = _channel_tab_row(tk, channel, tabId)
    _may_edit_tabs(team, channel, access)
    if displayName is not None:
        _text(displayName, "displayName", limit=128)
    tk.db.update("teams_channel_tabs", _tab_changes(tk, displayName, configuration), {"tab_id": tab["tab_id"]})
    return _tab_single(f"teams('{team['team_id']}')/channels('{channel['channel_id']}')/tabs/$entity", _tab_out(tk, _channel_tab_row(tk, channel, tab["tab_id"])))


def delete_channel_tab(tk, teamId, channelId, tabId, **_ignored):
    """DELETE .../channels/{channel-id}/tabs/{tab-id}: the tab goes, the app stays installed."""
    team, channel, _, access = _open_channel(tk, teamId, channelId, ("TeamsTab", "Group"), write=True, frozen="removing a tab")
    tab = _channel_tab_row(tk, channel, tabId)
    _may_edit_tabs(team, channel, access)
    tk.db.delete("teams_channel_tabs", {"tab_id": tab["tab_id"]})
    return _done(f"The tab {tab['display_name']} was removed from the channel {channel['display_name']}.", teamId=team["team_id"], channelId=channel["channel_id"], tabId=tab["tab_id"])


# ----------------------------------------------------------------------------------------- shared channels
def _shared_only(channel: dict[str, Any]) -> None:
    if channel.get("membership_type") != "shared":
        raise validation_error(f"{channel['display_name']} is a {channel.get('membership_type')} channel; only shared channels are shared with other teams.", field="channelId", membershipType=channel.get("membership_type"))


def _shared_out(row: dict[str, Any]) -> dict[str, Any]:
    return {"@odata_type": "#microsoft.graph.sharedWithChannelTeamInfo", "id": row["shared_team_id"], "tenantId": row.get("tenant_id"), "displayName": row.get("display_name"), "isHostTeam": bool(row.get("is_host_team")), "team": {"id": row.get("team_id")}}


def _shared_row(tk, channel: dict[str, Any], info_id: Any) -> dict[str, Any]:
    text = _text(info_id, "sharedWithChannelTeamInfoId") or ""
    row = tk.db.one("SELECT * FROM shared_with_channel_teams WHERE channel_id = :channel AND shared_team_id = :id AND COALESCE(soft_delete, 0) = 0", {"channel": channel["channel_id"], "id": text})
    if row is None:
        raise not_found("shared-with team", text, field="sharedWithChannelTeamInfoId", channelId=channel["channel_id"])
    return row


def list_shared_with_teams(tk, teamId, channelId, _filter=None, _select=None, **_ignored):
    """GET .../channels/{channel-id}/sharedWithTeams (shared channels only)."""
    team, channel, _, _ = _open_channel(tk, teamId, channelId, ("Channel", "ChannelSettings", "ChannelMember", "Group"), level="see")
    _shared_only(channel)
    rows = tk.db.query("SELECT * FROM shared_with_channel_teams WHERE channel_id = :channel AND COALESCE(soft_delete, 0) = 0 ORDER BY is_host_team DESC, id", {"channel": channel["channel_id"]})
    return _listing(f"teams('{team['team_id']}')/channels('{channel['channel_id']}')/sharedWithTeams", _filtered([_shared_out(row) for row in rows], _filter), select=_select, keep=("@odata_type",), always_count=True)


def get_shared_with_team(tk, teamId, channelId, sharedWithChannelTeamInfoId, **_ignored):
    """GET .../channels/{channel-id}/sharedWithTeams/{id} (shared channels only)."""
    team, channel, _, _ = _open_channel(tk, teamId, channelId, ("Channel", "ChannelSettings", "ChannelMember", "Group"), level="see")
    _shared_only(channel)
    return {"@odata.context": f"{CONTEXT}teams('{team['team_id']}')/channels('{channel['channel_id']}')/sharedWithTeams/$entity", **_shared_out(_shared_row(tk, channel, sharedWithChannelTeamInfoId))}


def delete_shared_with_team(tk, teamId, channelId, sharedWithChannelTeamInfoId, **_ignored):
    """DELETE .../channels/{channel-id}/sharedWithTeams/{id}: the channel is no longer shared with that team (soft delete)."""
    team, channel, _, access = _open_channel(tk, teamId, channelId, ("Channel", "ChannelSettings", "ChannelMember", "Group"), write=True, level="see")
    _shared_only(channel)
    row = _shared_row(tk, channel, sharedWithChannelTeamInfoId)
    _channel_owner_only(access, channel, "stop sharing it")
    if row.get("is_host_team"):
        raise validation_error("A channel cannot be unshared from the team that hosts it.", field="sharedWithChannelTeamInfoId")
    tk.db.update("shared_with_channel_teams", {"soft_delete": 1, "updated_at": _now(tk)}, {"id": row["id"]})
    return _done(f"The channel {channel['display_name']} is no longer shared with the team {row['display_name']}.", teamId=team["team_id"], channelId=channel["channel_id"], sharedWithChannelTeamInfoId=row["shared_team_id"])


# ----------------------------------------------------------------------------------------- change notifications
SUBSCRIPTION_MINUTES = 4230
_RESOURCES = (
    (re.compile(r"^teams/(?P<team>[^/]+)/channels/(?P<channel>[^/]+)/messages$"), "channel"),
    (re.compile(r"^teams/getAllMessages$"), "all"),
    (re.compile(r"^teams/(?P<team>[^/]+)/channels$"), "team"),
    (re.compile(r"^teams/getAllChannels$"), "all"),
)


def create_channel_subscription(tk, changeType, notificationUrl, resource, expirationDateTime, clientState=None, latestSupportedTlsVersion="v1_2", **_ignored):
    """POST /subscriptions for channels and channel messages. The subscription is recorded; nothing is ever sent to the URL."""
    actor = _need(tk, ("Channel", "ChannelMessage", "ChannelSettings", "Group"))
    kinds = [_one_of(part, ("created", "updated", "deleted"), "changeType") for part in str(changeType or "").split(",") if part.strip()]
    if not kinds or len(set(kinds)) != len(kinds):
        raise validation_error("changeType must be created, updated or deleted, or several of them separated by commas.", field="changeType", value=changeType)
    change = ",".join(word for word in ("created", "updated", "deleted") if word in kinds)
    url = _text(notificationUrl, "notificationUrl")
    if not re.match(r"^https://[^\s/]+\S*$", url):
        raise validation_error("notificationUrl must be an https address.", field="notificationUrl", value=notificationUrl)
    path, _, query = (_text(resource, "resource") or "").lstrip("/").partition("?")
    if query and not re.match(r"^model=[AB]$", query):
        raise validation_error("The only query a resource takes is model=A or model=B.", field="resource", value=resource)
    found = next(((pattern.match(path), scope) for pattern, scope in _RESOURCES if pattern.match(path)), None)
    if found is None:
        raise validation_error(
            "resource must be /teams/{team-id}/channels/{channel-id}/messages, /teams/getAllMessages, /teams/{team-id}/channels or /teams/getAllChannels.", field="resource", value=resource
        )
    match, scope = found
    if scope == "all":
        _need(tk, ("ChannelMessage", "Channel", "ChannelSettings"), kind="application", what=f"A subscription to /{path}")
    elif scope == "team":
        _open_team(tk, match.group("team"), CHANNEL_READ)
    else:
        _open_channel(tk, match.group("team"), match.group("channel"), MESSAGE_FAMILIES)
    now = tk.ctx.now()
    expires = _moment(expirationDateTime, "expirationDateTime")
    if expires <= now:
        raise validation_error("expirationDateTime must lie in the future.", field="expirationDateTime", now=_z(_stamp(now)))
    if expires > now + timedelta(minutes=SUBSCRIPTION_MINUTES):
        raise validation_error(f"A subscription to channel resources lasts at most {SUBSCRIPTION_MINUTES} minutes.", field="expirationDateTime", latest=_z(_stamp(now + timedelta(minutes=SUBSCRIPTION_MINUTES))))
    tls = _one_of(latestSupportedTlsVersion or "v1_2", ("v1_0", "v1_1", "v1_2", "v1_3"), "latestSupportedTlsVersion")
    stored = "/" + path + (f"?{query}" if query else "")
    clash = tk.db.one(
        "SELECT id FROM subscriptions WHERE org_id = :org AND resource = :resource AND change_type = :change AND expiration_date_time > :now", {"org": actor["org"], "resource": stored, "change": change, "now": _stamp(now)}
    )
    if clash is not None:
        raise conflict(f"A subscription to {stored} for {change} exists already.", subscriptionId=clash["id"])
    subscription_id = _guid(tk, "subscription")
    tk.db.insert(
        "subscriptions",
        {"id": subscription_id, "org_id": actor["org"], "resource": stored, "change_type": change, "notification_url": url, "expiration_date_time": _stamp(expires),
         "client_state": clientState if clientState not in (None, "") else None, "latest_supported_tls_version": tls, "creator_id": actor["id"], "created_at": _stamp(now)},
    )  # fmt: skip
    return {
        "@odata.context": CONTEXT + "subscriptions/$entity", "id": subscription_id, "resource": stored, "changeType": change, "notificationUrl": url, "expirationDateTime": _z(_stamp(expires)),
        "creatorId": actor["id"], "latestSupportedTlsVersion": tls, "clientStateSet": clientState not in (None, ""), "note": NOT_SENT,
    }  # fmt: skip


# ======================================================================================================
# Teams
# ======================================================================================================
TEAM_SETTINGS = {
    "memberSettings": ("member_settings", {"allowCreateUpdateChannels": True, "allowCreatePrivateChannels": True, "allowDeleteChannels": True, "allowAddRemoveApps": True, "allowCreateUpdateRemoveTabs": True, "allowCreateUpdateRemoveConnectors": True}),
    "guestSettings": ("guest_settings", {"allowCreateUpdateChannels": False, "allowDeleteChannels": False}),
    "messagingSettings": ("messaging_settings", {"allowUserEditMessages": True, "allowUserDeleteMessages": True, "allowOwnerDeleteMessages": True, "allowTeamMentions": True, "allowChannelMentions": True}),
    "funSettings": ("fun_settings", {"allowGiphy": True, "giphyContentRating": "moderate", "allowStickersAndMemes": True, "allowCustomMemes": True}),
    "discoverySettings": ("discovery_settings", {"showInTeamsSearchAndSuggestions": False}),
}  # fmt: skip
SPECIALIZATIONS = ("none", "educationStandard", "educationClass", "educationProfessionalLearningCommunity", "educationSpecialInterest", "healthcareStandard", "healthcareCareCoordination", "unknownFutureValue")
TEAM_TEMPLATES = ("standard", "educationClass", "educationStaff", "educationProfessionalLearningCommunity", "retailStore", "retailManagerCollaboration", "healthcareWard", "healthcareHospital")


def _team_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    people = _team_people(row)
    owners = sum(1 for entry in people if "owner" in (entry.get("roles") or []))
    guests = sum(1 for entry in people if "guest" in (entry.get("roles") or []))
    return {
        "id": row["team_id"],
        "createdDateTime": _z(row.get("created_date_time")),
        "displayName": row.get("display_name"),
        "description": row.get("description"),
        "internalId": row.get("internal_id"),
        "classification": row.get("classification"),
        "specialization": row.get("specialization"),
        "visibility": row.get("visibility"),
        "webUrl": row.get("web_url"),
        "isArchived": bool(row.get("is_archived")),
        "tenantId": _me(tk)["tenant"],
        "groupId": row.get("group_id"),
        "firstChannelName": row.get("first_channel_name"),
        "memberSettings": _j(row.get("member_settings")),
        "guestSettings": _j(row.get("guest_settings")),
        "messagingSettings": _j(row.get("messaging_settings")),
        "funSettings": _j(row.get("fun_settings")),
        "discoverySettings": _j(row.get("discovery_settings")),
        "classSettings": _j(row.get("class_settings")),
        "summary": {"ownersCount": owners, "membersCount": len(people) - owners - guests, "guestsCount": guests},
    }


def _team_member_out(tk, entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "@odata.type": MEMBER_TYPE,
        "id": str(entry.get("id")),
        "roles": entry.get("roles") or [],
        "displayName": entry.get("displayName"),
        "userId": entry.get("userId"),
        "email": entry.get("email"),
        "tenantId": entry.get("tenantId"),
        "visibleHistoryStartDateTime": _z(entry.get("visibleHistoryStartDateTime")),
    }


def _team_app_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["installation_id"],
        "consentedPermissionSet": _j(row.get("consented_permission_set")),
        "teamsApp": {"id": row.get("teams_app_id"), "externalId": row.get("teams_app_external_id"), "displayName": row.get("teams_app_display_name"), "distributionMethod": row.get("teams_app_distribution_method")},
        "teamsAppDefinition": {"id": row.get("teams_app_definition_id"), "teamsAppId": row.get("teams_app_id"), "displayName": row.get("teams_app_display_name"), "version": row.get("teams_app_definition_version"),
                               "publishingState": row.get("publishing_state"), "description": row.get("description"), "azureADAppId": row.get("azure_ad_app_id")},
    }  # fmt: skip


def _settings_value(name: str, value: Any, current: dict[str, Any]) -> dict[str, Any]:
    """A settings object of a team: the given switches laid over the current ones."""
    known = TEAM_SETTINGS[name][1]
    if not isinstance(value, dict):
        raise validation_error(f"{name} must be an object.", field=name)
    unknown = sorted(set(value) - set(known))
    if unknown:
        raise validation_error(f"{name} has no setting named {', '.join(unknown)}; settings are: {', '.join(known)}.", field=name)
    merged = {**current}
    for key, item in value.items():
        if key == "giphyContentRating":
            merged[key] = _one_of(item, ("strict", "moderate"), f"{name}.{key}")
        else:
            merged[key] = _flag(item, f"{name}.{key}")
    return merged


def _team_group(tk, team: dict[str, Any]) -> dict[str, Any] | None:
    return tk.db.one("SELECT * FROM groups WHERE group_id = :group", {"group": team.get("group_id")}) if team.get("group_id") else None


def _directory_entry(user: dict[str, Any]) -> dict[str, Any]:
    return {"@odata.type": "microsoft.graph.user", "id": user["user_id"], "displayName": user.get("display_name")}


def _sync_group(tk, group_id: Any, user: dict[str, Any], *, member: bool | None = None, owner: bool | None = None) -> None:
    """Keep the member and owner lists of a group in step with a change (``None`` leaves a list alone)."""
    group = tk.db.one("SELECT * FROM groups WHERE group_id = :group", {"group": group_id}) if group_id else None
    if group is None:
        return
    changes: dict[str, Any] = {}
    for column, wanted in (("members", member), ("owners", owner)):
        if wanted is None:
            continue
        people = [entry for entry in _j(group.get(column), []) if isinstance(entry, dict)]
        present = any(entry.get("id") == user["user_id"] for entry in people)
        if wanted and not present:
            changes[column] = _dump([*people, _directory_entry(user)])
        elif not wanted and present:
            changes[column] = _dump([entry for entry in people if entry.get("id") != user["user_id"]])
    if changes:
        tk.db.update("groups", {**changes, "updated_date_time": _now(tk)}, {"group_id": group["group_id"]})


def _save_team_people(tk, team: dict[str, Any], people: list[dict[str, Any]]) -> None:
    tk.db.update("teams", {"members": _dump(people), "updated_date_time": _now(tk)}, {"team_id": team["team_id"]})
    team["members"] = _dump(people)
    tk._teams_memberships = None


def _team_roles(roles: Any, field: str = "roles") -> list[str]:
    if roles is None:
        return ["member"]
    if not isinstance(roles, list):
        raise validation_error(f"{field} must be a list: ['owner'], ['member'] or ['guest'].", field=field)
    named = [_one_of(role, ("owner", "member", "guest"), field) for role in roles]
    return ["owner"] if "owner" in named else ["guest"] if "guest" in named else ["member"]


def _join_team(tk, team: dict[str, Any], user: dict[str, Any], roles: list[str], history: str | None = None) -> dict[str, Any]:
    key = _hex(tk, "membership", 8)
    while key in _memberships(tk):
        key = _hex(tk, "membership", 8)
    entry = {"@odata.type": "microsoft.graph.user", "id": key, "userId": user["user_id"], "displayName": user.get("display_name"), "tenantId": _me(tk)["tenant"], "email": user.get("mail"), "roles": roles}
    if history:
        entry["visibleHistoryStartDateTime"] = history
    _save_team_people(tk, team, [*_team_people(team), entry])
    _sync_group(tk, team.get("group_id"), user, member=True, owner=True if "owner" in roles else None)
    return entry


def _leave_team(tk, team: dict[str, Any], entry: dict[str, Any]) -> None:
    """Take a member out of a team: out of its channels, its tags and its group as well."""
    _save_team_people(tk, team, [item for item in _team_people(team) if str(item.get("id")) != str(entry.get("id"))])
    tk.db.execute("DELETE FROM channel_members WHERE user_id = :key AND channel_id IN (SELECT channel_id FROM channels WHERE team_id = :team)", {"key": str(entry.get("id")), "team": team["team_id"]})
    tk.db.execute('DELETE FROM teamwork_tag_members WHERE "teamId" = :team AND "userId" = :user', {"team": team["team_id"], "user": entry.get("userId")})
    _sync_group(tk, team.get("group_id"), {"user_id": entry.get("userId"), "display_name": entry.get("displayName")}, member=False, owner=False)


def _set_team_roles(tk, team: dict[str, Any], entry: dict[str, Any], roles: list[str]) -> dict[str, Any]:
    changed = {**entry, "roles": roles}
    _save_team_people(tk, team, [changed if str(item.get("id")) == str(entry.get("id")) else item for item in _team_people(team)])
    _sync_group(tk, team.get("group_id"), {"user_id": entry.get("userId"), "display_name": entry.get("displayName")}, owner="owner" in roles)
    return changed


def _team_membership(team: dict[str, Any], membership_id: Any, field: str = "membershipId") -> dict[str, Any]:
    text = _text(membership_id, field) or ""
    entry = next((item for item in _team_people(team) if str(item.get("id")) == text), None)
    if entry is None:
        raise not_found("team member", text, field=field, teamId=team["team_id"])
    return entry


def _last_owner(team: dict[str, Any], entry: dict[str, Any]) -> bool:
    return "owner" in (entry.get("roles") or []) and not any("owner" in (item.get("roles") or []) for item in _team_people(team) if str(item.get("id")) != str(entry.get("id")))


def _unique_nickname(tk, wanted: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", wanted.lower()).strip("-")[:56] or "team"
    name, number = base, 1
    while tk.db.exists("SELECT 1 FROM groups WHERE org_id = :org AND LOWER(mail_nickname) = :name", {"org": _me(tk)["org"], "name": name}):
        number += 1
        name = f"{base}-{number}"
    return name


def create_team(tk, template_odata_bind, group_odata_bind=None, members=None, displayName=None, description=None, classification=None, tenantId=None, visibility=None, specialization=None, createdDateTime=None,
                classSettings=None, firstChannelName=None, channels=None, installedApps=None, memberSettings=None, guestSettings=None, messagingSettings=None, funSettings=None, discoverySettings=None, **more):  # fmt: skip
    """POST /teams: a team with a new Microsoft 365 group, or a team for an existing group that has none."""
    actor = _need(tk, ("Team", "Group", "Directory"), write=True)
    if actor["row"].get("user_type") == "Guest" and not actor["admin"]:
        raise permission_denied("Guests cannot create teams.", userType="Guest")
    match = re.search(r"teamsTemplates\('([^']+)'\)\s*$", str(template_odata_bind or ""))
    template = match.group(1) if match else (template_odata_bind if isinstance(template_odata_bind, str) and "/" not in template_odata_bind else None)
    if not template or not (template in TEAM_TEMPLATES or template.startswith("com.microsoft.teams.template.")):
        raise validation_error(f"template_odata_bind must name a team template, as in {GRAPH}/teamsTemplates('standard'). Templates: {', '.join(TEAM_TEMPLATES)}.", field="template_odata_bind", value=template_odata_bind)
    if tenantId not in (None, "") and tenantId != actor["tenant"]:
        raise validation_error("tenantId must be the tenant of the signed-in user.", field="tenantId")
    mode = more.get("_microsoft_graph_teamCreationMode")
    if mode not in (None, ""):
        _one_of(mode, ("migration",), "_microsoft_graph_teamCreationMode")
        _need(tk, ("Teamwork",), write=True, kind="application", word="Migrate", what="Creating a team in migration mode")
    if createdDateTime not in (None, "") and not mode:
        raise validation_error("createdDateTime can be set only for a team created in migration mode.", field="createdDateTime")
    kind = _one_of(specialization or "none", SPECIALIZATIONS, "specialization")
    if classSettings is not None:
        if kind != "educationClass":
            raise validation_error("classSettings exist only for a team with the specialization educationClass.", field="classSettings")
        if not isinstance(classSettings, dict) or set(classSettings) - {"notifyGuardiansAboutAssignments"}:
            raise validation_error("classSettings takes notifyGuardiansAboutAssignments.", field="classSettings")
    settings = {column: _settings_value(name, given if given is not None else {}, defaults) for (name, (column, defaults)), given in zip(TEAM_SETTINGS.items(), (memberSettings, guestSettings, messagingSettings, funSettings, discoverySettings), strict=True)}

    group = None
    if group_odata_bind not in (None, ""):
        group = _group_row(tk, _bound(group_odata_bind, ("groups",), "group_odata_bind"), "group_odata_bind")
        if "Unified" not in _j(group.get("group_types"), []):
            raise validation_error("Only a Microsoft 365 group (groupTypes: Unified) can get a team.", field="group_odata_bind")
        if tk.db.exists("SELECT 1 FROM teams WHERE group_id = :group AND COALESCE(soft_delete, 0) = 0", {"group": group["group_id"]}):
            raise conflict(f"The group {group['display_name']} already has a team.", groupId=group["group_id"])
        if not actor["group_admin"] and not any(entry.get("id") == actor["id"] for entry in _j(group.get("owners"), [])):
            raise permission_denied("Only an owner of the group can create its team.", groupId=group["group_id"])
    name = _text(displayName, "displayName", required=group is None, limit=255) or group["display_name"]
    look = _one_of(visibility, ("private", "public"), "visibility") if visibility not in (None, "") else ((group.get("visibility") or "private").lower() if group else "private")
    look = look if look in ("private", "public") else "private"

    people: dict[str, tuple[dict[str, Any], list[str], str | None]] = {}
    if group is not None:
        owners = {entry.get("id") for entry in _j(group.get("owners"), [])}
        for entry in [*_j(group.get("owners"), []), *_j(group.get("members"), [])]:
            user = tk.db.one("SELECT * FROM teams_users WHERE user_id = :user AND org_id = :org AND COALESCE(soft_deleted, 0) = 0", {"user": entry.get("id"), "org": actor["org"]})
            if user is not None:
                people[user["user_id"]] = (user, ["owner"] if user["user_id"] in owners else ["member"], None)
    for position, member in enumerate(members or []):
        if not isinstance(member, dict):
            raise validation_error("Each member must be an object.", field=f"members[{position}]")
        user = _bound_user(tk, member.get("user_odata_bind"), f"members[{position}].user_odata_bind")
        if user["user_id"] in people and group is None:
            raise validation_error("A user can be a member only once.", field="members")
        history = _stamp(_moment(member["visibleHistoryStartDateTime"], f"members[{position}].visibleHistoryStartDateTime")) if member.get("visibleHistoryStartDateTime") else None
        people[user["user_id"]] = (user, _team_roles(member.get("roles"), f"members[{position}].roles"), history)
    if actor["id"] not in people or not any(roles == ["owner"] for _, roles, _ in people.values()):
        people[actor["id"]] = (actor["row"], ["owner"], None)

    apps = []
    for position, entry in enumerate(installedApps or []):
        if not isinstance(entry, dict):
            raise validation_error("Each installed app must be an object.", field=f"installedApps[{position}]")
        apps.append(_app(tk, entry.get("teamsApp_odata_bind"), f"installedApps[{position}].teamsApp_odata_bind"))
    if len({app["app_id"] for app in apps}) != len(apps):
        raise validation_error("An app can be installed only once.", field="installedApps")
    first = _text(firstChannelName, "firstChannelName", required=False, limit=50)
    plan: list[tuple[str, Any, bool, list[tuple[dict[str, Any], str, dict[str, Any]]]]] = [(first or "General", None, True, [])]
    for position, channel in enumerate(channels or []):
        if not isinstance(channel, dict):
            raise validation_error("Each channel must be an object.", field=f"channels[{position}]")
        title = _text(channel.get("displayName"), f"channels[{position}].displayName", limit=50)
        tabs = []
        for index, tab in enumerate(channel.get("tabs") or []):
            app = _app(tk, (tab or {}).get("teamsApp_odata_bind"), f"channels[{position}].tabs[{index}].teamsApp_odata_bind")
            if app["app_id"] not in {item["app_id"] for item in apps}:
                raise validation_error(f"The app {app['display_name']} of a tab must be listed in installedApps.", field=f"channels[{position}].tabs[{index}].teamsApp_odata_bind")
            tabs.append((app, _text(tab.get("displayName"), f"channels[{position}].tabs[{index}].displayName", limit=256), _tab_configuration(tab.get("configuration") or {})))
        favourite = _flag(channel["isFavoriteByDefault"], f"channels[{position}].isFavoriteByDefault") if channel.get("isFavoriteByDefault") is not None else False
        plan.append((title, _text(channel.get("description"), f"channels[{position}].description", required=False, limit=1024), favourite, tabs))
    if len({title.lower() for title, _, _, _ in plan}) != len(plan):
        raise validation_error("Channel names must differ from each other and from the first channel.", field="channels")

    now = _now(tk)
    created = _stamp(_moment(createdDateTime, "createdDateTime")) if createdDateTime not in (None, "") else now
    summary = _text(description, "description", required=False, limit=1024)
    if group is None:
        group = _insert_group(tk, {"display_name": name, "description": summary, "mail_nickname": _unique_nickname(tk, name), "mail_enabled": 1, "security_enabled": 0, "group_types": ["Unified"],
                                   "visibility": look.capitalize(), "classification": classification, "resource_provisioning_options": ["Team"]}, now)  # fmt: skip
    else:
        options = _j(group.get("resource_provisioning_options"), [])
        tk.db.update("groups", {"resource_provisioning_options": _dump(options if "Team" in options else [*options, "Team"]), "updated_date_time": now}, {"group_id": group["group_id"]})
    team_id = _guid(tk, "team")
    tk.db.insert(
        "teams",
        {"team_id": team_id, "org_id": actor["org"], "group_id": group["group_id"], "template_id": None, "display_name": name, "description": summary if summary is not None else group.get("description"), "visibility": look,
         "specialization": kind, "classification": _text(classification, "classification", required=False) or group.get("classification"), "internal_id": team_id, "template": template, "first_channel_name": first,
         "channels": "[]", "installed_apps": "[]", **{column: _dump(value) for column, value in settings.items()}, "members": "[]", "incoming_channels": "[]", "is_archived": 0,
         "web_url": f"https://teams.microsoft.com/l/team/{team_id}", "migration_mode": 1 if mode else 0, "migration_started_date_time": now if mode else None, "migration_completed_date_time": None,
         "created_date_time": created, "updated_date_time": now, "soft_delete": 0, "class_settings": _dump(classSettings) if classSettings is not None else None},
    )  # fmt: skip
    team = _team_row(tk, team_id)
    for user, roles, history in people.values():
        _join_team(tk, team, user, roles, history)
    for app in apps:
        tk.db.insert(
            "installed_apps",
            {"org_id": actor["org"], "team_id": team_id, "installation_id": _b64(f"{team_id}##{app['app_id']}"), "teams_app_id": app["app_id"], "teams_app_external_id": app.get("external_id"),
             "teams_app_display_name": app.get("display_name"), "teams_app_distribution_method": app.get("distribution_method"), "teams_app_definition_id": _b64(app["app_id"]), "teams_app_definition_version": app.get("version"),
             "azure_ad_app_id": app.get("azure_ad_app_id"), "publishing_state": app.get("publishing_state"), "description": app.get("description"), "required_resource_specific_permissions": "[]",
             "created_date_time": now, "last_modified_date_time": now, "created_by": _dump({"user": _sender(actor)}), "soft_delete": 0},
        )  # fmt: skip
    creator = next(entry for entry in _team_people(team) if entry.get("userId") == actor["id"])
    for title, text, favourite, tabs in plan:
        channel_id = f"19:{_hex(tk, 'channel', 32)}@thread.tacv2"
        tk.db.insert(
            "channels",
            {"id": _next_row_id(tk, "channels"), "org_id": actor["org"], "channel_id": channel_id, "team_id": team_id, "display_name": title, "description": text, "email": None, "web_url": _channel_url(tk, team, channel_id, title),
             "membership_type": "standard", "is_favorite_by_default": int(favourite), "is_archived": 0, "created_date_time": created, "soft_delete": 0, "migration_mode": "migration" if mode else None},
        )  # fmt: skip
        _add_channel_member_row(tk, channel_id, str(creator["id"]), actor["row"], ["owner"], now)
        for position, (app, label, configuration) in enumerate(tabs):
            tab_id = _guid(tk, "tab")
            tk.db.insert(
                "teams_channel_tabs",
                {"org_id": actor["org"], "team_id": team_id, "channel_id": channel_id, "tab_id": tab_id, "display_name": label, "web_url": _tab_url(app["app_id"], configuration.get("entityId") or tab_id, {"channelId": channel_id}),
                 "app_id": app["app_id"], "sort_order_index": str(position), "configuration_json": _dump(configuration), "created_at": now, "updated_at": now},
            )  # fmt: skip
    return _single("teams/$entity", _team_out(tk, _team_row(tk, team_id)))


def list_teams(tk, _top=50, _skip=0, _skiptoken=None, _filter=None, _select=None, _count=False, **_ignored):
    """GET /teams: the teams of the organization (id, displayName and description unless ``_select`` asks for more)."""
    actor = _need(tk, TEAM_READ)
    start = int(_skip or 0)
    if _skiptoken not in (None, ""):
        start = int(_untoken(_skiptoken, "_skiptoken").get("skip") or 0)
    rows = tk.db.query("SELECT * FROM teams WHERE org_id = :org AND COALESCE(soft_delete, 0) = 0 ORDER BY display_name, team_id", {"org": actor["org"]})
    items = _filtered([_team_out(tk, row) for row in rows], _filter)
    result = _listing("teams", items, top=_top, skip=start, count=_count, select=_select or "id,displayName,description")
    size = int(_top or 50)
    if start + size < len(items):
        result["@odata.nextLink"] = f"{GRAPH}/teams?$top={size}&$skiptoken={_token({'skip': start + size})}"
    return result


def get_team(tk, teamId, _select=None, _expand=None, **_ignored):
    """GET /teams/{team-id}. What is inside the team (``_expand``: members, channels, installedApps) is for its members."""
    actor = _need(tk, TEAM_READ)
    team = _team_row(tk, teamId)
    shown = _expanded(_expand, ("members", "channels", "installedApps"))
    result = _single("teams/$entity", _team_out(tk, team), _select)
    if shown:
        team, actor, access = _open_team(tk, teamId)
        if "members" in shown:
            result["members"] = [_team_member_out(tk, entry) for entry in _team_people(team)]
        if "channels" in shown:
            result["channels"] = [_channel_out(tk, row) for row in _visible_channels(tk, team, actor, access, _team_channels(tk, team))]
        if "installedApps" in shown:
            result["installedApps"] = [_team_app_out(tk, row) for row in tk.db.query("SELECT * FROM installed_apps WHERE team_id = :team AND COALESCE(soft_delete, 0) = 0 ORDER BY created_date_time, installation_id", {"team": team["team_id"]})]
    return result


def update_team(tk, teamId, displayName=None, description=None, visibility=None, specialization=None, memberSettings=None, guestSettings=None, messagingSettings=None, funSettings=None, discoverySettings=None, **_ignored):
    """PATCH /teams/{team-id}. Name, description and visibility are those of the team's group as well."""
    team, _, _ = _open_team(tk, teamId, ("Team", "TeamSettings", "Group", "Directory"), write=True, owner="change the team", frozen="changing the team")
    changes: dict[str, Any] = {}
    shared: dict[str, Any] = {}
    if displayName is not None:
        changes["display_name"] = shared["display_name"] = _text(displayName, "displayName", limit=255)
    if description is not None:
        changes["description"] = shared["description"] = _text(description, "description", required=False, limit=1024)
    if visibility is not None:
        changes["visibility"] = _one_of(visibility, ("private", "public"), "visibility")
        shared["visibility"] = changes["visibility"].capitalize()
    if specialization is not None:
        changes["specialization"] = _one_of(specialization, SPECIALIZATIONS, "specialization")
    for (name, (column, _)), given in zip(TEAM_SETTINGS.items(), (memberSettings, guestSettings, messagingSettings, funSettings, discoverySettings), strict=True):
        if given is not None:
            changes[column] = _dump(_settings_value(name, given, _j(team.get(column)) or {}))
    if not changes:
        raise validation_error("Give at least one property to change.")
    now = _now(tk)
    tk.db.update("teams", {**changes, "updated_date_time": now}, {"team_id": team["team_id"]})
    if shared and team.get("group_id"):
        tk.db.update("groups", {**shared, "updated_date_time": now}, {"group_id": team["group_id"]})
    return _single("teams/$entity", _team_out(tk, _team_row(tk, team["team_id"])))


def delete_team(tk, teamId, **_ignored):
    """DELETE /groups/{group-id} for a team: the team and its Microsoft 365 group are deleted (soft delete)."""
    team, _, _ = _open_team(tk, teamId, ("Team", "Group", "Directory"), write=True, owner="delete the team")
    now = _now(tk)
    tk.db.update("teams", {"soft_delete": 1, "updated_date_time": now}, {"team_id": team["team_id"]})
    if team.get("group_id"):
        tk.db.update("groups", {"soft_delete": 1, "deleted_date_time": now, "updated_date_time": now}, {"group_id": team["group_id"]})
    return _done(f"The team {team['display_name']} and its group were deleted (soft delete).", teamId=team["team_id"], groupId=team.get("group_id"))


def archive_team(tk, teamId, shouldSetSpoSiteReadOnlyForMembers=False, **_ignored):
    """POST /teams/{team-id}/archive: the team becomes read-only."""
    team, _, _ = _open_team(tk, teamId, ("Team", "TeamSettings", "Group", "Directory"), write=True, owner="archive the team")
    readonly = _flag(shouldSetSpoSiteReadOnlyForMembers, "shouldSetSpoSiteReadOnlyForMembers") if shouldSetSpoSiteReadOnlyForMembers is not None else False
    if team.get("is_archived"):
        raise invalid_transition(f"The team {team['display_name']} is already archived.", teamId=team["team_id"])
    tk.db.update("teams", {"is_archived": 1, "spo_site_read_only_for_members": int(readonly), "updated_date_time": _now(tk)}, {"team_id": team["team_id"]})
    return _done(f"The team {team['display_name']} was archived: its channels are read-only until it is unarchived.", teamId=team["team_id"], isArchived=True, shouldSetSpoSiteReadOnlyForMembers=readonly)


def unarchive_team(tk, teamId, **_ignored):
    """POST /teams/{team-id}/unarchive."""
    team, _, _ = _open_team(tk, teamId, ("Team", "TeamSettings", "Group", "Directory"), write=True, owner="unarchive the team")
    if not team.get("is_archived"):
        raise invalid_transition(f"The team {team['display_name']} is not archived.", teamId=team["team_id"])
    tk.db.update("teams", {"is_archived": 0, "spo_site_read_only_for_members": 0, "updated_date_time": _now(tk)}, {"team_id": team["team_id"]})
    return _done(f"The team {team['display_name']} was unarchived.", teamId=team["team_id"], isArchived=False)


# ----------------------------------------------------------------------------------------- team members
MEMBER_FAMILIES = ("TeamMember", "Group", "Directory")


def list_team_members(tk, teamId, _filter=None, _select=None, _top=50, **_ignored):
    """GET /teams/{team-id}/members."""
    team, _, _ = _open_team(tk, teamId, MEMBER_FAMILIES)
    items = _filtered([_team_member_out(tk, entry) for entry in _team_people(team)], _filter)
    return _listing(f"teams('{team['team_id']}')/members", items, top=_top, select=_select, keep=("@odata.type",), always_count=True)


def get_team_member(tk, teamId, membershipId, **_ignored):
    """GET /teams/{team-id}/members/{membership-id}."""
    team, _, _ = _open_team(tk, teamId, MEMBER_FAMILIES)
    return {"@odata.context": f"{CONTEXT}teams('{team['team_id']}')/members/$entity", **_team_member_out(tk, _team_membership(team, membershipId))}


def _new_team_member(tk, team: dict[str, Any], member: dict[str, Any], field: str) -> dict[str, Any]:
    if member.get("_odata_type", MEMBER_TYPE) != MEMBER_TYPE:
        raise validation_error(f"_odata_type must be {MEMBER_TYPE}.", field=f"{field}_odata_type")
    user = _bound_user(tk, member.get("user_odata_bind"), f"{field}user_odata_bind")
    roles = _team_roles(member.get("roles"), f"{field}roles")
    history = _stamp(_moment(member["visibleHistoryStartDateTime"], f"{field}visibleHistoryStartDateTime")) if member.get("visibleHistoryStartDateTime") else None
    if not user.get("account_enabled"):
        raise validation_error(f"{user['display_name']} has a disabled account and cannot join a team.", field=f"{field}user_odata_bind")
    if any(entry.get("userId") == user["user_id"] for entry in _team_people(team)):
        raise conflict(f"{user['display_name']} is already a member of the team {team['display_name']}.", userId=user["user_id"])
    return _join_team(tk, team, user, roles, history)


def add_team_member(tk, teamId, user_odata_bind, _odata_type=MEMBER_TYPE, roles=None, visibleHistoryStartDateTime=None, **_ignored):
    """POST /teams/{team-id}/members."""
    team, _, _ = _open_team(tk, teamId, MEMBER_FAMILIES, write=True, owner="add members")
    entry = _new_team_member(tk, team, {"_odata_type": _odata_type, "user_odata_bind": user_odata_bind, "roles": roles, "visibleHistoryStartDateTime": visibleHistoryStartDateTime}, "")
    return {"@odata.context": f"{CONTEXT}teams('{team['team_id']}')/members/$entity", **_team_member_out(tk, entry)}


def add_team_members_in_bulk(tk, teamId, values, **_ignored):
    """POST /teams/{team-id}/members/add: each member is added on its own; the result says what happened to each."""
    team, _, _ = _open_team(tk, teamId, MEMBER_FAMILIES, write=True, owner="add members")
    if not isinstance(values, list) or not values:
        raise validation_error("values must list at least one member.", field="values")
    results = []
    for position, member in enumerate(values):
        try:
            if not isinstance(member, dict):
                raise validation_error("Each member must be an object.", field=f"values[{position}]")
            entry = _new_team_member(tk, team, member, f"values[{position}].")
            results.append({"@odata.type": "#microsoft.graph.aadUserConversationMemberResult", "userId": entry["userId"], "membershipId": entry["id"], "error": None})
        except ToolError as problem:  # reported per member, as Graph does
            results.append({"@odata.type": "#microsoft.graph.aadUserConversationMemberResult", "userId": None, "reference": member.get("user_odata_bind") if isinstance(member, dict) else None,
                            "error": {"code": problem.code, "message": problem.message}})  # fmt: skip
    return {"@odata.context": CONTEXT + "Collection(microsoft.graph.aadUserConversationMemberResult)", "added": sum(1 for item in results if item["error"] is None), "value": results}


def update_team_member(tk, teamId, membershipId, roles, **_ignored):
    """PATCH /teams/{team-id}/members/{membership-id}: owner, member or guest."""
    team, _, _ = _open_team(tk, teamId, MEMBER_FAMILIES, write=True, owner="change the roles of members")
    entry = _team_membership(team, membershipId)
    new = _team_roles(roles)
    if new != ["owner"] and _last_owner(team, entry):
        raise conflict(f"{entry.get('displayName')} is the only owner of the team; make someone else an owner first.", membershipId=str(entry.get("id")))
    return {"@odata.context": f"{CONTEXT}teams('{team['team_id']}')/members/$entity", **_team_member_out(tk, _set_team_roles(tk, team, entry, new))}


def _may_remove_from_team(team: dict[str, Any], actor: dict[str, Any], access: dict[str, Any], entry: dict[str, Any]) -> None:
    if not access["team_owner"] and entry.get("userId") != actor["id"]:
        raise permission_denied("Only an owner of the team or a tenant administrator may remove other members; a member can leave.", teamId=team["team_id"])
    if _last_owner(team, entry):
        raise conflict(f"{entry.get('displayName')} is the only owner of the team; make someone else an owner first.", membershipId=str(entry.get("id")))


def remove_team_member(tk, teamId, membershipId, **_ignored):
    """DELETE /teams/{team-id}/members/{membership-id}. The member also leaves the team's channels, tags and group."""
    team, actor, access = _open_team(tk, teamId, MEMBER_FAMILIES, write=True)
    entry = _team_membership(team, membershipId)
    _may_remove_from_team(team, actor, access, entry)
    _leave_team(tk, team, entry)
    return _done(f"{entry.get('displayName')} was removed from the team {team['display_name']}.", teamId=team["team_id"], membershipId=str(entry.get("id")), userId=entry.get("userId"))


def remove_team_members_in_bulk(tk, teamId, values, **_ignored):
    """POST /teams/{team-id}/members/remove: each member is removed on its own; the result says what happened to each."""
    team, actor, access = _open_team(tk, teamId, MEMBER_FAMILIES, write=True, owner="remove members")
    if not isinstance(values, list) or not values:
        raise validation_error("values must list at least one membership id.", field="values")
    results = []
    for value in values:
        try:
            entry = _team_membership(team, value, "values")
            _may_remove_from_team(team, actor, access, entry)
            _leave_team(tk, team, entry)
            results.append({"@odata.type": "#microsoft.graph.aadUserConversationMemberResult", "membershipId": str(entry.get("id")), "userId": entry.get("userId"), "error": None})
        except ToolError as problem:  # reported per member, as Graph does
            results.append({"@odata.type": "#microsoft.graph.aadUserConversationMemberResult", "membershipId": value, "userId": None, "error": {"code": problem.code, "message": problem.message}})
    return {"@odata.context": CONTEXT + "Collection(microsoft.graph.aadUserConversationMemberResult)", "removed": sum(1 for item in results if item["error"] is None), "value": results}


# ----------------------------------------------------------------------------------------- tags
TAG_FAMILIES = ("TeamworkTag",)
TAG_MEMBER_LIMIT = 25


def _tag_row(tk, team: dict[str, Any], tag_id: Any) -> dict[str, Any]:
    text = _text(tag_id, "tag_id") or ""
    row = tk.db.one("SELECT * FROM teamwork_tags WHERE team_id = :team AND id = :tag", {"team": team["team_id"], "tag": text})
    if row is None:
        raise not_found("tag", text, field="tag_id", teamId=team["team_id"])
    return row


def _tag_member_rows(tk, tag: dict[str, Any]) -> list[dict[str, Any]]:
    return tk.db.query('SELECT * FROM teamwork_tag_members WHERE "tagId" = :tag ORDER BY "displayName", id', {"tag": tag["id"]})


def _tag_out(tk, row: dict[str, Any], *, members: bool = False) -> dict[str, Any]:
    people = _tag_member_rows(tk, row)
    shown = {"id": row["id"], "teamId": row.get("team_id"), "displayName": row.get("display_name"), "description": row.get("description"), "memberCount": len(people), "tagType": row.get("tag_type")}
    if members:
        shown["members"] = [{"id": item["id"], "displayName": item.get("displayName"), "tenantId": item.get("tenantId"), "userId": item.get("userId")} for item in people]
    return shown


def _tag_name(tk, team: dict[str, Any], value: Any, *, skip: Any = None) -> str:
    name = _text(value, "displayName", limit=40)
    clash = tk.db.one("SELECT id FROM teamwork_tags WHERE team_id = :team AND LOWER(display_name) = LOWER(:name)", {"team": team["team_id"], "name": name})
    if clash is not None and clash["id"] != skip:
        raise conflict(f"The team already has a tag named {name}.", field="displayName", tagId=clash["id"])
    return name


def _tag_people(team: dict[str, Any], members: Any) -> list[dict[str, Any]]:
    """The team members named for a tag (each must be in the team, each only once, at most 25)."""
    if not isinstance(members, list) or any(not isinstance(item, dict) for item in members):
        raise validation_error("members must be a list of {userId}.", field="members")
    if len(members) > TAG_MEMBER_LIMIT:
        raise validation_error(f"A tag has at most {TAG_MEMBER_LIMIT} members.", field="members", count=len(members))
    people = []
    for position, item in enumerate(members):
        wanted = _text(item.get("userId"), f"members[{position}].userId")
        entry = next((found for found in _team_people(team) if found.get("userId") == wanted), None)
        if entry is None:
            raise validation_error(f"The user {wanted} is not a member of the team {team['display_name']}; a tag is given to members of its team.", field=f"members[{position}].userId")
        people.append(entry)
    if len({entry["userId"] for entry in people}) != len(people):
        raise validation_error("A user can carry a tag only once.", field="members")
    return people


def _add_tag_member(tk, team: dict[str, Any], tag_id: str, entry: dict[str, Any]) -> str:
    member_id = _guid(tk, "tag-member")
    tk.db.insert("teamwork_tag_members", {"id": member_id, "displayName": entry.get("displayName"), "tenantId": entry.get("tenantId"), "userId": entry.get("userId"), "teamId": team["team_id"], "tagId": tag_id})
    return member_id


def create_teamwork_tag(tk, team_id, displayName, description=None, members=None, **_ignored):
    """POST /teams/{team-id}/tags."""
    team, _, _ = _open_team(tk, team_id, TAG_FAMILIES, write=True, owner="create tags", frozen="creating a tag")
    name = _tag_name(tk, team, displayName)
    people = _tag_people(team, members or [])
    now = _now(tk)
    tag_id = _guid(tk, "tag")
    tk.db.insert("teamwork_tags", {"id": tag_id, "display_name": name, "description": _text(description, "description", required=False), "tag_type": "standard", "team_id": team["team_id"], "created_at": now, "updated_at": now})
    for entry in people:
        _add_tag_member(tk, team, tag_id, entry)
    return _single(f"teams('{team['team_id']}')/tags/$entity", _tag_out(tk, _tag_row(tk, team, tag_id), members=True))


def list_teamwork_tags(tk, team_id, _filter=None, _top=None, **_ignored):
    """GET /teams/{team-id}/tags. Each tag comes with its members: no other tool shows who carries a tag."""
    team, _, _ = _open_team(tk, team_id, TAG_FAMILIES)
    rows = tk.db.query("SELECT * FROM teamwork_tags WHERE team_id = :team ORDER BY display_name, id", {"team": team["team_id"]})
    return _listing(f"teams('{team['team_id']}')/tags", _filtered([_tag_out(tk, row, members=True) for row in rows], _filter), top=_top, always_count=True)


def update_teamwork_tag(tk, team_id, tag_id, displayName=None, description=None, members=None, **_ignored):
    """PATCH /teams/{team-id}/tags/{tag-id}. A list of members replaces the members the tag has."""
    team, _, _ = _open_team(tk, team_id, TAG_FAMILIES, write=True, owner="change tags", frozen="changing a tag")
    tag = _tag_row(tk, team, tag_id)
    if displayName is None and description is None and members is None:
        raise validation_error("Give displayName, description or members to change.")
    changes: dict[str, Any] = {"updated_at": _now(tk)}
    if displayName is not None:
        changes["display_name"] = _tag_name(tk, team, displayName, skip=tag["id"])
    if description is not None:
        changes["description"] = _text(description, "description", required=False)
    people = _tag_people(team, members) if members is not None else None
    tk.db.update("teamwork_tags", changes, {"id": tag["id"]})
    if people is not None:
        current = {item["userId"]: item for item in _tag_member_rows(tk, tag)}
        wanted = {entry["userId"] for entry in people}
        for user_id, item in current.items():
            if user_id not in wanted:
                tk.db.delete("teamwork_tag_members", {"id": item["id"]})
        for entry in people:
            if entry["userId"] not in current:
                _add_tag_member(tk, team, tag["id"], entry)
    return _single(f"teams('{team['team_id']}')/tags/$entity", _tag_out(tk, _tag_row(tk, team, tag["id"]), members=True))


def create_teamwork_tag_member(tk, team_id, tag_id, userId, **_ignored):
    """POST /teams/{team-id}/tags/{tag-id}/members."""
    team, _, _ = _open_team(tk, team_id, TAG_FAMILIES, write=True, owner="give tags to members", frozen="changing a tag")
    tag = _tag_row(tk, team, tag_id)
    entry = _tag_people(team, [{"userId": userId}])[0]
    current = _tag_member_rows(tk, tag)
    if any(item.get("userId") == entry["userId"] for item in current):
        raise conflict(f"{entry.get('displayName')} already carries the tag {tag['display_name']}.", userId=entry["userId"])
    if len(current) >= TAG_MEMBER_LIMIT:
        raise validation_error(f"A tag has at most {TAG_MEMBER_LIMIT} members.", field="userId", count=len(current))
    member_id = _add_tag_member(tk, team, tag["id"], entry)
    tk.db.update("teamwork_tags", {"updated_at": _now(tk)}, {"id": tag["id"]})
    return {"@odata.context": f"{CONTEXT}teams('{team['team_id']}')/tags('{tag['id']}')/members/$entity", "id": member_id, "displayName": entry.get("displayName"), "tenantId": entry.get("tenantId"), "userId": entry["userId"]}


# ======================================================================================================
# Groups
# ======================================================================================================
GROUP_READ = ("Group", "GroupMember", "Directory")
GROUP_RENAME = {"group_id": "id"}
GROUP_DROP = ("members", "owners", "soft_delete")
GROUP_VISIBILITY = ("Private", "Public", "HiddenMembership")
GROUP_THEMES = ("Teal", "Purple", "Green", "Blue", "Pink", "Orange", "Red")
DIRECTORY_USER = "userPrincipalName,displayName,givenName,surname,jobTitle,mail,mobilePhone,officeLocation,preferredLanguage,businessPhones,id"


def _group_row(tk, group_id: Any, field: str = "groupId") -> dict[str, Any]:
    text = _text(group_id, field) or ""
    row = tk.db.one("SELECT * FROM groups WHERE org_id = :org AND group_id = :group", {"org": _me(tk)["org"], "group": text})
    if row is None or row.get("soft_delete"):
        raise not_found("group", text, field=field)
    return row


def _group_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    return _obj(tk, "groups", row, GROUP_RENAME, GROUP_DROP)


def _group_people(tk, row: dict[str, Any], column: str) -> list[dict[str, Any]]:
    """The members or owners of a group as directory objects (users that were deleted are left out)."""
    people = []
    for entry in _j(row.get(column), []):
        user = tk.db.one("SELECT * FROM teams_users WHERE user_id = :user AND COALESCE(soft_deleted, 0) = 0", {"user": (entry or {}).get("id")})
        if user is not None:
            shown = _user_out(tk, user)
            people.append({"@odata.type": "#microsoft.graph.user", **{name: shown.get(name) for name in DIRECTORY_USER.split(",")}})
    return people


def _is_group_owner(row: dict[str, Any], actor: dict[str, Any]) -> bool:
    return any((entry or {}).get("id") == actor["id"] for entry in _j(row.get("owners"), []))


def _group_manager(tk, row: dict[str, Any], doing: str) -> dict[str, Any]:
    actor = _me(tk)
    if not actor["group_admin"] and not _is_group_owner(row, actor):
        raise permission_denied(f"Only an owner of the group {row['display_name']} or a group administrator may {doing}.", groupId=row["group_id"], role=actor["role"])
    return actor


def _security_identifier(group_id: str) -> str:
    """The security identifier of a directory object follows from its id (four 32-bit numbers)."""
    raw = bytes.fromhex(group_id.replace("-", ""))
    parts = [int.from_bytes(raw[index : index + 4], "big" if index == 0 else "little") for index in range(0, 16, 4)]
    return "S-1-12-1-" + "-".join(str(part) for part in parts)


def _insert_group(tk, values: dict[str, Any], now: str) -> dict[str, Any]:
    actor = _me(tk)
    group_id = _guid(tk, "group")
    mail = f"{values['mail_nickname']}@{actor['domain']}" if values.get("mail_enabled") else None
    row = {
        "org_id": actor["org"], "group_id": group_id, "display_name": values["display_name"], "description": values.get("description"), "mail_nickname": values["mail_nickname"], "mail": mail,
        "visibility": values.get("visibility"), "group_types": _dump(values.get("group_types") or []), "security_enabled": int(bool(values.get("security_enabled"))), "mail_enabled": int(bool(values.get("mail_enabled"))),
        "classification": values.get("classification"), "membership_rule": values.get("membership_rule"), "membership_rule_processing_state": values.get("membership_rule_processing_state"),
        "members": _dump(values.get("members") or []), "owners": _dump(values.get("owners") or []), "proxy_addresses": _dump([f"SMTP:{mail}"] if mail else []), "allow_external_senders": 0, "auto_subscribe_new_members": 0,
        "assigned_labels": _dump(values.get("assigned_labels") or []), "assigned_licenses": "[]", "renewed_date_time": now, "expiration_date_time": None, "deleted_date_time": None,
        "is_assignable_to_role": int(bool(values.get("is_assignable_to_role"))), "on_premises_sync_enabled": 0, "on_premises_provisioning_errors": "[]", "preferred_data_location": values.get("preferred_data_location"),
        "preferred_language": values.get("preferred_language"), "resource_behavior_options": _dump(values.get("resource_behavior_options") or []), "resource_provisioning_options": _dump(values.get("resource_provisioning_options") or []),
        "security_identifier": _security_identifier(group_id), "service_provisioning_errors": "[]", "theme": values.get("theme"), "hide_from_address_lists": 0, "hide_from_outlook_clients": 0, "is_subscribed_by_mail": 0,
        "unseen_count": 0, "is_management_restricted": int(bool(values.get("is_management_restricted"))), "is_archived": 0, "has_members_with_license_errors": 0, "created_date_time": now, "updated_date_time": now, "soft_delete": 0,
    }  # fmt: skip
    tk.db.insert("groups", row)
    return tk.db.one("SELECT * FROM groups WHERE group_id = :group", {"group": group_id})


def _bound_users(tk, values: Any, field: str) -> list[dict[str, Any]]:
    if values is None:
        return []
    if not isinstance(values, list):
        raise validation_error(f"{field} must be a list of user references.", field=field)
    users = [_bound_user(tk, value, f"{field}[{position}]") for position, value in enumerate(values)]
    if len({user["user_id"] for user in users}) != len(users):
        raise validation_error(f"{field} names a user twice.", field=field)
    return users


def create_group(tk, displayName, mailEnabled, mailNickname, securityEnabled, description=None, groupTypes=None, visibility=None, classification=None, assignedLabels=None, membershipRule=None, membershipRuleProcessingState=None,
                 isAssignableToRole=None, isManagementRestricted=None, preferredDataLocation=None, preferredLanguage=None, resourceBehaviorOptions=None, resourceProvisioningOptions=None, theme=None,
                 owners_odata_bind=None, members_odata_bind=None, **_ignored):  # fmt: skip
    """POST /groups: a Microsoft 365 group (groupTypes: Unified, mail-enabled) or a security group."""
    actor = _need(tk, ("Group", "Directory"), write=True)
    if actor["row"].get("user_type") == "Guest" and not actor["group_admin"]:
        raise permission_denied("Guests cannot create groups.", userType="Guest")
    name = _text(displayName, "displayName", limit=256)
    nickname = _text(mailNickname, "mailNickname", limit=64)
    if not re.match(r"^[A-Za-z0-9._-]+$", nickname):
        raise validation_error("mailNickname takes letters, digits, dots, hyphens and underscores only.", field="mailNickname", value=mailNickname)
    mail, security = _flag(mailEnabled, "mailEnabled"), _flag(securityEnabled, "securityEnabled")
    kinds = [_one_of(kind, ("Unified", "DynamicMembership"), "groupTypes") for kind in _strings(groupTypes or [], "groupTypes")]
    unified, dynamic = "Unified" in kinds, "DynamicMembership" in kinds
    if unified and not mail:
        raise validation_error("A Microsoft 365 group (groupTypes: Unified) is mail-enabled: set mailEnabled to true.", field="mailEnabled")
    if not unified and mail:
        raise validation_error("Only Microsoft 365 groups (groupTypes: Unified) can be created mail-enabled.", field="mailEnabled")
    if not unified and not security:
        raise validation_error("A group that is not a Microsoft 365 group must be a security group: set securityEnabled to true.", field="securityEnabled")
    rule = _text(membershipRule, "membershipRule", required=False)
    if dynamic != (rule is not None):
        raise validation_error("membershipRule and the group type DynamicMembership go together.", field="membershipRule")
    state = _one_of(membershipRuleProcessingState, ("On", "Paused"), "membershipRuleProcessingState") if membershipRuleProcessingState not in (None, "") else ("On" if dynamic else None)
    if state and not dynamic:
        raise validation_error("membershipRuleProcessingState is for groups with dynamic membership.", field="membershipRuleProcessingState")
    look = _one_of(visibility, GROUP_VISIBILITY, "visibility") if visibility not in (None, "") else ("Public" if unified else None)
    if look == "HiddenMembership" and not unified:
        raise validation_error("HiddenMembership is for Microsoft 365 groups only.", field="visibility")
    assignable = _flag(isAssignableToRole, "isAssignableToRole") if isAssignableToRole is not None else False
    if assignable:
        if not actor["admin"]:
            raise permission_denied("Only a Global Administrator creates groups that can be assigned to roles.", role=actor["role"])
        if not security or dynamic or look not in (None, "Private"):
            raise validation_error("A role-assignable group is a security-enabled group with assigned membership and Private visibility.", field="isAssignableToRole")
        look = "Private"
    labels = assignedLabels or []
    if not isinstance(labels, list) or any(not isinstance(item, dict) or not item.get("labelId") for item in labels):
        raise validation_error("assignedLabels must be a list of {labelId, displayName}.", field="assignedLabels")
    colour = _one_of(theme, GROUP_THEMES, "theme") if theme not in (None, "") else None
    behaviour = [_one_of(item, ("AllowOnlyMembersToPost", "HideGroupInOutlook", "SubscribeNewGroupMembers", "WelcomeEmailDisabled"), "resourceBehaviorOptions") for item in _strings(resourceBehaviorOptions or [], "resourceBehaviorOptions")]
    provisioning = _strings(resourceProvisioningOptions or [], "resourceProvisioningOptions")
    if "Team" in provisioning:
        raise validation_error("A group gets a team through create_team (group_odata_bind), not through resourceProvisioningOptions.", field="resourceProvisioningOptions")
    owners, members = _bound_users(tk, owners_odata_bind, "owners_odata_bind"), _bound_users(tk, members_odata_bind, "members_odata_bind")
    if dynamic and members:
        raise validation_error("A group with dynamic membership takes no members: its rule decides.", field="members_odata_bind")
    if not any(user["user_id"] == actor["id"] for user in owners):
        owners.append(actor["row"])
    if tk.db.exists("SELECT 1 FROM groups WHERE org_id = :org AND LOWER(mail_nickname) = LOWER(:name)", {"org": actor["org"], "name": nickname}):
        raise conflict(f"A group with the mailNickname {nickname} exists already (deleted groups keep theirs).", field="mailNickname", value=nickname)
    row = _insert_group(
        tk,
        {"display_name": name, "description": _text(description, "description", required=False), "mail_nickname": nickname, "mail_enabled": mail, "security_enabled": security, "group_types": kinds, "visibility": look,
         "classification": _text(classification, "classification", required=False), "membership_rule": rule, "membership_rule_processing_state": state, "members": [_directory_entry(user) for user in members],
         "owners": [_directory_entry(user) for user in owners], "assigned_labels": [{"labelId": item["labelId"], "displayName": item.get("displayName")} for item in labels], "is_assignable_to_role": assignable,
         "is_management_restricted": _flag(isManagementRestricted, "isManagementRestricted") if isManagementRestricted is not None else False, "preferred_data_location": _text(preferredDataLocation, "preferredDataLocation", required=False),
         "preferred_language": _text(preferredLanguage, "preferredLanguage", required=False), "resource_behavior_options": behaviour, "resource_provisioning_options": provisioning, "theme": colour},
        _now(tk),
    )  # fmt: skip
    return _single("groups/$entity", _group_out(tk, row))


def get_group(tk, groupId, _select=None, **_ignored):
    """GET /groups/{id}."""
    _need(tk, GROUP_READ)
    return _single("groups/$entity", _group_out(tk, _group_row(tk, groupId)), _select)


def _searched(items: list[dict[str, Any]], text: Any, *, contains: bool = False) -> list[dict[str, Any]]:
    """OData ``$search``: clauses like "displayName:word", joined by AND / OR. Without a property, displayName and description are searched."""
    if text in (None, "") or not str(text).strip():
        return items
    parts = re.split(r"\s+(AND|OR)\s+", str(text).strip())
    clauses: list[tuple[str | None, str]] = []
    for part in parts[::2]:
        clause = part.strip().strip('"').strip()
        name, colon, value = clause.partition(":")
        if colon and re.match(r"^[A-Za-z]+$", name.strip()):
            clauses.append((name.strip(), value.strip().strip('"').lower()))
        else:
            clauses.append((None, clause.lower()))
        if not clauses[-1][1]:
            raise validation_error('_search must look like "displayName:word".', field="_search", value=text)

    def hit(item: dict[str, Any], clause: tuple[str | None, str]) -> bool:
        name, value = clause
        for prop in [name] if name else ["displayName", "description"]:
            found = item.get(prop)
            if not isinstance(found, str):
                continue
            if contains and value in found.lower():
                return True
            if prop in ("displayName", "description") and any(word.startswith(value) for word in re.split(r"[^\w]+", found.lower())):
                return True
            if found.lower().startswith(value):
                return True
        return False

    def matches(item: dict[str, Any]) -> bool:
        result = hit(item, clauses[0])
        for joiner, clause in zip(parts[1::2], clauses[1:], strict=False):
            result = (result and hit(item, clause)) if joiner == "AND" else (result or hit(item, clause))
        return result

    return [item for item in items if matches(item)]


def list_groups(tk, _top=100, _filter=None, _select=None, _orderby=None, _search=None, _count=None, _expand=None, **_ignored):
    """GET /groups: the groups of the organization (``_expand``: members, owners)."""
    actor = _need(tk, GROUP_READ)
    shown = _expanded(_expand, ("members", "owners"))
    rows = tk.db.query("SELECT * FROM groups WHERE org_id = :org AND COALESCE(soft_delete, 0) = 0 ORDER BY display_name, group_id", {"org": actor["org"]})
    by_id = {row["group_id"]: row for row in rows}
    items = _ordered(_filtered(_search_groups([_group_out(tk, row) for row in rows], _search), _filter), _orderby)
    result = _listing("groups", items, top=_top, count=_count, select=_select)
    for item, full in zip(result["value"], items[: len(result["value"])], strict=True):
        for name in shown:
            row = by_id[full["id"]]
            item[name] = [] if _hidden_membership(row, actor) else _group_people(tk, row, name)
    return result


def _search_groups(items: list[dict[str, Any]], text: Any) -> list[dict[str, Any]]:
    return _searched(items, text)


def _hidden_membership(row: dict[str, Any], actor: dict[str, Any]) -> bool:
    if (row.get("visibility") or "").lower() != "hiddenmembership" or actor["group_admin"]:
        return False
    return not any((entry or {}).get("id") == actor["id"] for entry in [*_j(row.get("members"), []), *_j(row.get("owners"), [])])


def update_group(tk, groupId, allowExternalSenders=None, assignedLabels=None, autoSubscribeNewMembers=None, description=None, displayName=None, mailNickname=None, preferredDataLocation=None, securityEnabled=None, uniqueName=None, visibility=None, **_ignored):
    """PATCH /groups/{id}. Name, description and visibility are those of the group's team as well."""
    actor = _need(tk, ("Group", "Directory"), write=True)
    row = _group_row(tk, groupId)
    _group_manager(tk, row, "change it")
    unified = "Unified" in _j(row.get("group_types"), [])
    changes: dict[str, Any] = {}
    shared: dict[str, Any] = {}
    if allowExternalSenders is not None:
        changes["allow_external_senders"] = int(_flag(allowExternalSenders, "allowExternalSenders"))
    if autoSubscribeNewMembers is not None:
        changes["auto_subscribe_new_members"] = int(_flag(autoSubscribeNewMembers, "autoSubscribeNewMembers"))
    if (allowExternalSenders is not None or autoSubscribeNewMembers is not None) and not unified:
        raise validation_error("allowExternalSenders and autoSubscribeNewMembers exist for Microsoft 365 groups only.", field="allowExternalSenders")
    if assignedLabels is not None:
        if not isinstance(assignedLabels, list) or any(not isinstance(item, dict) or not item.get("labelId") for item in assignedLabels):
            raise validation_error("assignedLabels must be a list of {labelId, displayName}.", field="assignedLabels")
        changes["assigned_labels"] = _dump([{"labelId": item["labelId"], "displayName": item.get("displayName")} for item in assignedLabels])
    if description is not None:
        changes["description"] = shared["description"] = _text(description, "description", required=False)
    if displayName is not None:
        changes["display_name"] = shared["display_name"] = _text(displayName, "displayName", limit=255)
    if mailNickname is not None:
        nickname = _text(mailNickname, "mailNickname", limit=64)
        if not re.match(r"^[A-Za-z0-9._-]+$", nickname):
            raise validation_error("mailNickname takes letters, digits, dots, hyphens and underscores only.", field="mailNickname", value=mailNickname)
        if tk.db.exists("SELECT 1 FROM groups WHERE org_id = :org AND LOWER(mail_nickname) = LOWER(:name) AND group_id != :group", {"org": actor["org"], "name": nickname, "group": row["group_id"]}):
            raise conflict(f"A group with the mailNickname {nickname} exists already.", field="mailNickname", value=nickname)
        changes["mail_nickname"] = nickname
        if row.get("mail_enabled"):
            changes["mail"] = f"{nickname}@{actor['domain']}"
            changes["proxy_addresses"] = _dump([f"SMTP:{changes['mail']}"])
    if preferredDataLocation is not None:
        changes["preferred_data_location"] = _text(preferredDataLocation, "preferredDataLocation", required=False)
    if securityEnabled is not None:
        changes["security_enabled"] = int(_flag(securityEnabled, "securityEnabled"))
        if not changes["security_enabled"] and not unified:
            raise validation_error("A security group stays security-enabled; only a Microsoft 365 group can drop it.", field="securityEnabled")
    if uniqueName is not None:
        unique = _text(uniqueName, "uniqueName")
        if row.get("unique_name") and row["unique_name"] != unique:
            raise validation_error("uniqueName cannot be changed once it is set.", field="uniqueName")
        if tk.db.exists("SELECT 1 FROM groups WHERE org_id = :org AND LOWER(unique_name) = LOWER(:name) AND group_id != :group", {"org": actor["org"], "name": unique, "group": row["group_id"]}):
            raise conflict(f"Another group has the uniqueName {unique}.", field="uniqueName", value=unique)
        changes["unique_name"] = unique
    if visibility is not None:
        look = _one_of(visibility, GROUP_VISIBILITY, "visibility")
        if look == "HiddenMembership" and (row.get("visibility") or "") != "HiddenMembership":
            raise validation_error("HiddenMembership can be chosen only when a group is created.", field="visibility")
        if (row.get("visibility") or "") == "HiddenMembership" and look != "HiddenMembership":
            raise validation_error("A group with hidden membership keeps it.", field="visibility")
        changes["visibility"] = look
        if look in ("Private", "Public"):
            shared["visibility"] = look.lower()
    if not changes:
        raise validation_error("Give at least one property to change.")
    now = _now(tk)
    tk.db.update("groups", {**changes, "updated_date_time": now}, {"group_id": row["group_id"]})
    if shared:
        tk.db.execute(
            "UPDATE teams SET " + ", ".join(f"{column} = :{column}" for column in shared) + ", updated_date_time = :now WHERE group_id = :group AND COALESCE(soft_delete, 0) = 0", {**shared, "now": now, "group": row["group_id"]}
        )
    return _single("groups/$entity", _group_out(tk, tk.db.one("SELECT * FROM groups WHERE group_id = :group", {"group": row["group_id"]})))


def delete_group(tk, groupId, **_ignored):
    """DELETE /groups/{id}. A Microsoft 365 group (and a group with a team) is soft-deleted; a plain security group is gone for good."""
    _need(tk, ("Group",), write=True, kind="delegated", word="ReadWrite.All")
    row = _group_row(tk, groupId)
    _group_manager(tk, row, "delete it")
    now = _now(tk)
    has_team = tk.db.exists("SELECT 1 FROM teams WHERE group_id = :group", {"group": row["group_id"]})
    if "Unified" in _j(row.get("group_types"), []) or has_team:
        tk.db.update("groups", {"soft_delete": 1, "deleted_date_time": now, "updated_date_time": now}, {"group_id": row["group_id"]})
        teams = tk.db.execute("UPDATE teams SET soft_delete = 1, updated_date_time = :now WHERE group_id = :group AND COALESCE(soft_delete, 0) = 0", {"now": now, "group": row["group_id"]})
        return _done(f"The group {row['display_name']} was deleted (soft delete)" + (" together with its team." if teams else "."), groupId=row["group_id"], permanent=False, deletedDateTime=_z(now), teamsDeleted=int(teams or 0))
    tk.db.delete("groups", {"group_id": row["group_id"]})
    return _done(f"The security group {row['display_name']} was deleted permanently.", groupId=row["group_id"], permanent=True)


def get_groups_delta(tk, _deltatoken=None, _skiptoken=None, _select=None, _filter=None, **_ignored):
    """GET /groups/delta: all groups first, then (with the ``$deltatoken`` of the last page) only what changed since."""
    actor = _need(tk, GROUP_READ)
    if _deltatoken not in (None, "") and _skiptoken not in (None, ""):
        raise validation_error("Give _deltatoken or _skiptoken, not both.", field="_skiptoken")
    state: dict[str, Any] = {"since": None, "filter": None, "skip": 0}
    if _skiptoken not in (None, ""):
        state.update(_untoken(_skiptoken, "_skiptoken"))
    elif _deltatoken not in (None, ""):
        state.update(_untoken(_deltatoken, "_deltatoken"))
        state["skip"] = 0
    if _filter not in (None, "") and str(_filter).strip():
        state["filter"] = str(_filter)
    wanted = None
    if state.get("filter"):
        reader = _Filter(state["filter"], {"id"})
        if any((name, operator) not in (("id", "eq"), ("", "or")) for name, operator in reader.comparisons()):
            raise validation_error("Delta supports only the filter id eq '<group id>' (several joined by or).", field="_filter", value=state["filter"])
        wanted = reader
    since = state.get("since")
    rows = tk.db.query("SELECT * FROM groups WHERE org_id = :org ORDER BY created_date_time, group_id", {"org": actor["org"]})
    items = []
    for row in rows:
        if since is not None and (row.get("updated_date_time") or "") <= since:
            continue
        if row.get("soft_delete"):
            if since is None:
                continue
            item = {"id": row["group_id"], "@removed": {"reason": "changed"}}
        else:
            item = _group_out(tk, row)
        if wanted is None or wanted.test(item):
            items.append(item)
    names = _fields(_select)
    start, size = int(state.get("skip") or 0), 100
    value = [item if "@removed" in item else _picked(item, names, keep=("id",)) for item in items[start : start + size]]
    result: dict[str, Any] = {"@odata.context": CONTEXT + "groups", "value": value}
    if start + size < len(items):
        result["@odata.nextLink"] = f"{GRAPH}/groups/delta?$skiptoken={_token({**state, 'skip': start + size})}"
    else:
        result["@odata.deltaLink"] = f"{GRAPH}/groups/delta?$deltatoken={_token({'since': _now(tk), 'filter': state.get('filter')})}"
    return result


def _visible_members(tk, row: dict[str, Any]) -> dict[str, Any]:
    actor = _need(tk, GROUP_READ)
    if _hidden_membership(row, actor):
        raise permission_denied(f"The membership of the group {row['display_name']} is hidden from users who are not in it.", groupId=row["group_id"])
    return actor


def list_group_members(tk, groupId, _top=100, _skip=0, _filter=None, _count=None, _select=None, _search=None, ConsistencyLevel=None, **_ignored):
    """GET /groups/{id}/members. ``_filter``, ``_search`` and ``_count`` are advanced queries: they need ConsistencyLevel: eventual."""
    row = _group_row(tk, groupId)
    _visible_members(tk, row)
    advanced = [name for name, value in (("_filter", _filter), ("_search", _search), ("_count", _count)) if value not in (None, "", False)]
    if ConsistencyLevel not in (None, ""):
        _one_of(ConsistencyLevel, ("eventual",), "ConsistencyLevel")
    elif advanced:
        raise validation_error(f"{', '.join(advanced)} is an advanced query: set ConsistencyLevel to 'eventual'.", field="ConsistencyLevel")
    items = _filtered(_searched(_group_people(tk, row, "members"), _search, contains=True), _filter)
    return _listing(f"groups('{row['group_id']}')/members", items, top=_top, skip=_skip, count=_count, select=_select, keep=("@odata.type",), link=f"groups/{row['group_id']}/members")


def list_group_owners(tk, groupId, _top=100, _skip=0, **_ignored):
    """GET /groups/{id}/owners."""
    row = _group_row(tk, groupId)
    _visible_members(tk, row)
    return _listing(f"groups('{row['group_id']}')/owners", _group_people(tk, row, "owners"), top=_top, skip=_skip, link=f"groups/{row['group_id']}/owners", always_count=True)


def _group_team(tk, row: dict[str, Any]) -> dict[str, Any] | None:
    return tk.db.one("SELECT * FROM teams WHERE group_id = :group AND COALESCE(soft_delete, 0) = 0 ORDER BY team_id", {"group": row["group_id"]})


def _static_membership(row: dict[str, Any]) -> None:
    if "DynamicMembership" in _j(row.get("group_types"), []):
        raise validation_error(f"The membership of the group {row['display_name']} is decided by its rule and cannot be changed by hand.", field="groupId")


def add_group_member(tk, groupId, _odata_id, **_ignored):
    """POST /groups/{id}/members/$ref. In a group with a team the new member joins the team."""
    _need(tk, ("GroupMember", "Group", "Directory"), write=True, kind="application", what="Adding a member to a group")
    row = _group_row(tk, groupId)
    _group_manager(tk, row, "add members")
    user = _bound_user(tk, _odata_id, "_odata_id")
    _static_membership(row)
    if any((entry or {}).get("id") == user["user_id"] for entry in _j(row.get("members"), [])):
        raise conflict(f"{user['display_name']} is already a member of the group {row['display_name']}.", userId=user["user_id"])
    team = _group_team(tk, row)
    if team is not None and not any(entry.get("userId") == user["user_id"] for entry in _team_people(team)):
        _join_team(tk, team, user, ["member"])
    _sync_group(tk, row["group_id"], user, member=True)
    return _done(f"{user['display_name']} was added to the group {row['display_name']}" + (" and to its team." if team else "."), groupId=row["group_id"], memberId=user["user_id"])


def remove_group_member(tk, groupId, memberId, **_ignored):
    """DELETE /groups/{id}/members/{id}/$ref. In a group with a team the member leaves the team."""
    actor = _need(tk, ("GroupMember", "Group", "Directory"), write=True)
    row = _group_row(tk, groupId)
    wanted = _text(memberId, "memberId")
    entry = next((item for item in _j(row.get("members"), []) if (item or {}).get("id") == wanted), None)
    if entry is None:
        raise not_found("group member", wanted, field="memberId", groupId=row["group_id"])
    if wanted != actor["id"]:
        _group_manager(tk, row, "remove its members")
    _static_membership(row)
    team = _group_team(tk, row)
    seat = next((item for item in _team_people(team) if item.get("userId") == wanted), None) if team else None
    if seat is not None:
        if _last_owner(team, seat):
            raise conflict(f"{entry.get('displayName')} is the only owner of the group's team; make someone else an owner first.", memberId=wanted)
        _leave_team(tk, team, seat)
    else:
        owners = [item for item in _j(row.get("owners"), []) if (item or {}).get("id") != wanted]
        if len(owners) != len(_j(row.get("owners"), [])) and not owners and "Unified" in _j(row.get("group_types"), []):
            raise conflict(f"{entry.get('displayName')} is the only owner of the group; make someone else an owner first.", memberId=wanted)
        _sync_group(tk, row["group_id"], {"user_id": wanted, "display_name": entry.get("displayName")}, member=False, owner=False)
    return _done(f"{entry.get('displayName')} was removed from the group {row['display_name']}" + (" and from its team." if seat else "."), groupId=row["group_id"], memberId=wanted)


def add_group_owner(tk, groupId, _odata_id, **_ignored):
    """POST /groups/{id}/owners/$ref. In a group with a team the new owner becomes an owner of the team."""
    _need(tk, ("Group", "Directory"), write=True)
    row = _group_row(tk, groupId)
    _group_manager(tk, row, "name its owners")
    user = _bound_user(tk, _odata_id, "_odata_id")
    if any((entry or {}).get("id") == user["user_id"] for entry in _j(row.get("owners"), [])):
        raise conflict(f"{user['display_name']} is already an owner of the group {row['display_name']}.", userId=user["user_id"])
    team = _group_team(tk, row)
    if team is not None:
        seat = next((item for item in _team_people(team) if item.get("userId") == user["user_id"]), None)
        if seat is None:
            _join_team(tk, team, user, ["owner"])
        else:
            _set_team_roles(tk, team, seat, ["owner"])
    _sync_group(tk, row["group_id"], user, owner=True)
    return _done(f"{user['display_name']} is now an owner of the group {row['display_name']}" + (" and of its team." if team else "."), groupId=row["group_id"], ownerId=user["user_id"])


def remove_group_owner(tk, groupId, ownerId, **_ignored):
    """DELETE /groups/{id}/owners/{id}/$ref. The last owner stays; in a group with a team the owner becomes a member."""
    actor = _need(tk, ("Group", "Directory"), write=True)
    row = _group_row(tk, groupId)
    wanted = _text(ownerId, "ownerId")
    owners = [item for item in _j(row.get("owners"), []) if isinstance(item, dict)]
    entry = next((item for item in owners if item.get("id") == wanted), None)
    if entry is None:
        raise not_found("group owner", wanted, field="ownerId", groupId=row["group_id"])
    if wanted != actor["id"]:
        _group_manager(tk, row, "remove its owners")
    if len(owners) == 1:
        raise conflict(f"{entry.get('displayName')} is the only owner of the group; a group keeps at least one owner.", ownerId=wanted)
    team = _group_team(tk, row)
    seat = next((item for item in _team_people(team) if item.get("userId") == wanted), None) if team else None
    if seat is not None and "owner" in (seat.get("roles") or []):
        if _last_owner(team, seat):
            raise conflict(f"{entry.get('displayName')} is the only owner of the group's team; make someone else an owner first.", ownerId=wanted)
        _set_team_roles(tk, team, seat, ["member"])
    _sync_group(tk, row["group_id"], {"user_id": wanted, "display_name": entry.get("displayName")}, owner=False)
    return _done(f"{entry.get('displayName')} is no longer an owner of the group {row['display_name']}.", groupId=row["group_id"], ownerId=wanted)


# ======================================================================================================
# Calls and call records
# ======================================================================================================
# Calls are the business of applications (bots) in Microsoft Graph: every tool here needs an application
# permission. The data keeps calls, not call records: the record of a call is what the call row says once the
# call has ended (state "terminated").
CALL_FAMILIES = ("Calls",)
RECORD_FAMILIES = ("CallRecords",)
ENDED_STATES = ("terminated", "terminating")
PSTN_DAYS = 90


def _call_row(tk, call_id: Any, field: str = "call_id", *, active: str | None = None) -> dict[str, Any]:
    """A call of the organization. ``active`` names an action that a call which has ended refuses with NOT_FOUND."""
    text = _text(call_id, field) or ""
    row = tk.db.one("SELECT * FROM calls WHERE org_id = :org AND id = :call", {"org": _me(tk)["org"], "call": text})
    if row is None or row.get("soft_delete"):
        raise not_found("call", text, field=field)
    if active and row.get("state") in ENDED_STATES:
        raise not_found("call", text, field=field, state=row.get("state"), reason=f"the call has ended, so {active} is no longer possible")
    return row


def _identity_user(info: Any) -> dict[str, Any]:
    return ((info or {}).get("identity") or {}).get("user") or {}


def _call_people(row: dict[str, Any]) -> list[dict[str, Any]]:
    """The people in a call: the one who started it and the ones it was placed to. A participant's id is their user id."""
    people, seen = [], set()
    for info in [_j(row.get("source")) or {}, *(_j(row.get("targets")) or [])]:
        user = _identity_user(info)
        if user.get("id") and user["id"] not in seen:
            seen.add(user["id"])
            people.append(user)
    return people


def _is_group_call(row: dict[str, Any]) -> bool:
    return len(_j(row.get("targets")) or []) > 1 or bool(_j(row.get("meeting_info")))


def _call_out(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "state": row.get("state"),
        "direction": row.get("direction"),
        "subject": row.get("subject"),
        "callbackUri": row.get("callback_uri"),
        "callChainId": row.get("call_chain_id"),
        "myParticipantId": row.get("my_participant_id"),
        "source": _j(row.get("source")),
        "targets": _j(row.get("targets"), []),
        "requestedModalities": _j(row.get("requested_modalities"), []),
        "mediaConfig": _j(row.get("media_config")),
        "mediaState": _j(row.get("media_state")),
        "callOptions": _j(row.get("call_options")),
        "chatInfo": _j(row.get("chat_info")),
        "meetingInfo": _j(row.get("meeting_info")),
        "resultInfo": _j(row.get("result_info")),
        "tenantId": None,
        "createdDateTime": _z(row.get("created_at")),
        "lastModifiedDateTime": _z(row.get("updated_at")),
    }


def _participant(tk, row: dict[str, Any], participant_id: Any, field: str = "participant_id") -> dict[str, Any]:
    text = _text(participant_id, field) or ""
    found = next((user for user in _call_people(row) if user.get("id") == text), None)
    if found is None:
        raise not_found("participant", text, field=field, callId=row["id"], reason="participants of a call are named by their user id")
    return found


def _operation(tk, call: dict[str, Any], kind: str, *, participant: str | None = None, status: str = "completed", context: Any = None, details: dict[str, Any] | None = None) -> dict[str, Any]:
    """Write down what was asked of a call (this environment carries no media, so that is all that happens)."""
    actor = _me(tk)
    text = _text(context, "clientContext", required=False, limit=256)
    operation_id = _guid(tk, "operation")
    tk.db.insert(
        "call_operations",
        {"id": operation_id, "org_id": actor["org"], "call_id": call["id"], "kind": kind, "participant_id": participant, "status": status, "client_context": text,
         "details": _dump(details or {}), "created_by": actor["id"], "created_at": _now(tk)},
    )  # fmt: skip
    return {"id": operation_id, "status": status, "clientContext": text, "resultInfo": None}


def _last_operation(tk, call: dict[str, Any], kinds: tuple[str, ...], participant: str | None = None) -> dict[str, Any] | None:
    marks = ", ".join(f"'{kind}'" for kind in kinds)
    return tk.db.one(
        f"SELECT * FROM call_operations WHERE call_id = :call AND kind IN ({marks}) AND (:participant IS NULL OR participant_id = :participant) ORDER BY created_at DESC, rowid DESC",
        {"call": call["id"], "participant": participant},
    )


# ----------------------------------------------------------------------------------------- call records
def _endpoint(tk, user: dict[str, Any]) -> dict[str, Any]:
    found = tk.db.one("SELECT user_principal_name FROM teams_users WHERE user_id = :user", {"user": user.get("id")}) or {}
    return {"id": user.get("id"), "displayName": user.get("displayName"), "tenantId": user.get("tenantId"), "userPrincipalName": found.get("user_principal_name")}


def _record_out(tk, row: dict[str, Any]) -> dict[str, Any]:
    organizer = _endpoint(tk, _identity_user(_j(row.get("source"))))
    return {
        "id": row["id"],
        "version": 1,
        "type": "groupCall" if _is_group_call(row) else "peerToPeer",
        "modalities": _j(row.get("requested_modalities"), []),
        "lastModifiedDateTime": _z(row.get("updated_at")),
        "startDateTime": _z(row.get("created_at")),
        "endDateTime": _z(row.get("updated_at")),
        "organizer": {"application": None, "device": None, "user": {"id": organizer["id"], "displayName": organizer["displayName"], "tenantId": organizer["tenantId"]}},
        "organizer_v2": {"id": organizer["id"], "identity": {"@odata.type": "#microsoft.graph.callRecords.userIdentity", **organizer}},
    }


def _record_participants(tk, row: dict[str, Any]) -> list[dict[str, Any]]:
    return [{"id": user.get("id"), "identity": {"@odata.type": "#microsoft.graph.callRecords.userIdentity", **_endpoint(tk, user)}} for user in _call_people(row)]


def _record_sessions(tk, row: dict[str, Any], *, segments: bool) -> list[dict[str, Any]]:
    """One session per person the call was placed to (the data keeps no media measurements)."""
    people = _call_people(row)
    result = _j(row.get("result_info")) or {}
    failure = {"stage": "unknown", "reason": result.get("message")} if result and result.get("code") not in (None, 200) else None
    sessions = []
    for callee in people[1:] or people[:1]:
        ends = {"caller": {"@odata.type": "#microsoft.graph.callRecords.participantEndpoint", "identity": {"user": _endpoint(tk, people[0])}},
                "callee": {"@odata.type": "#microsoft.graph.callRecords.participantEndpoint", "identity": {"user": _endpoint(tk, callee)}}}  # fmt: skip
        session = {"id": _derived_guid("session", row["id"], callee.get("id")), **ends, "failureInfo": failure, "modalities": _j(row.get("requested_modalities"), []),
                   "startDateTime": _z(row.get("created_at")), "endDateTime": _z(row.get("updated_at"))}  # fmt: skip
        if segments:
            session["segments"] = [{"id": _derived_guid("segment", row["id"], callee.get("id")), **ends, "startDateTime": _z(row.get("created_at")), "endDateTime": _z(row.get("updated_at")), "failureInfo": failure, "media": []}]
        sessions.append(session)
    return sessions


def _record_row(tk, record_id: Any) -> dict[str, Any]:
    _need(tk, RECORD_FAMILIES, kind="application", what="Reading call records")
    row = _call_row(tk, record_id, "id")
    if row.get("state") != "terminated":
        raise not_found("call record", row["id"], field="id", state=row.get("state"), reason="a call record exists once the call has ended")
    return row


def list_call_records(tk, _filter=None, _select=None, **_ignored):
    """GET /communications/callRecords: one record per call that has ended, the latest first."""
    actor = _need(tk, RECORD_FAMILIES, kind="application", what="Reading call records")
    rows = tk.db.query("SELECT * FROM calls WHERE org_id = :org AND state = 'terminated' AND COALESCE(soft_delete, 0) = 0 ORDER BY created_at DESC, id", {"org": actor["org"]})
    items = [{**_record_out(tk, row), "participants_v2": _record_participants(tk, row)} for row in rows]
    if _filter not in (None, "") and str(_filter).strip():
        reader = _Filter(str(_filter), {"startDateTime", "participants_v2"})
        for name, operator in reader.comparisons():
            if not ((name == "startDateTime" and operator in ("lt", "le", "gt", "ge")) or (name == "participants_v2" and operator == "any") or (name == "" and operator == "and")):
                raise validation_error("_filter supports startDateTime with lt, le, gt, ge and participants_v2/any(p:p/id eq '<user id>').", field="_filter", value=_filter)
        items = [item for item in items if reader.test(item)]
    items = [{key: value for key, value in item.items() if key != "participants_v2"} for item in items]
    return _listing("communications/callRecords", items, select=_select, default_top=60, link="communications/callRecords", always_count=True)


def get_call_record(tk, id, _select=None, _expand=None, **_ignored):  # noqa: A002 - the parameter is named id
    """GET /communications/callRecords/{id} (``_expand``: participants_v2, sessions, sessions(_expand=segments))."""
    row = _record_row(tk, id)
    shown = _expanded(_expand, ("participants_v2", "sessions"))
    result = _single("communications/callRecords/$entity", _record_out(tk, row), _select)
    if "participants_v2" in shown:
        result["participants_v2"] = _record_participants(tk, row)
    if "sessions" in shown:
        result["sessions"] = _record_sessions(tk, row, segments="segments" in str(_expand))
    return result


def list_call_participants_v2(tk, id, _select=None, **_ignored):  # noqa: A002
    """GET /communications/callRecords/{id}/participants_v2."""
    row = _record_row(tk, id)
    return _listing(f"communications/callRecords('{row['id']}')/participants_v2", _record_participants(tk, row), select=_select, always_count=True)


def list_call_sessions(tk, id, _select=None, _expand=None, **_ignored):  # noqa: A002
    """GET /communications/callRecords/{id}/sessions (``_expand=segments``)."""
    row = _record_row(tk, id)
    shown = _expanded(_expand, ("segments",))
    return _listing(f"communications/callRecords('{row['id']}')/sessions", _record_sessions(tk, row, segments=bool(shown)), select=_select, keep=("segments",) if shown else (), always_count=True)


def get_pstn_calls(tk, fromDateTime, toDateTime, **_ignored):
    """GET .../callRecords/getPstnCalls. The calls of this environment run between users of the organization: none goes over the telephone network."""
    actor = _need(tk, RECORD_FAMILIES, kind="application", what="Reading PSTN call logs")
    start, end = _moment(fromDateTime, "fromDateTime"), _moment(toDateTime, "toDateTime")
    if end < start:
        raise validation_error("toDateTime must not lie before fromDateTime.", field="toDateTime")
    if end - start > timedelta(days=PSTN_DAYS):
        raise validation_error(f"The range between fromDateTime and toDateTime is at most {PSTN_DAYS} days.", field="toDateTime", days=(end - start).days)
    rows = tk.db.query(
        "SELECT id FROM calls WHERE org_id = :org AND state = 'terminated' AND COALESCE(soft_delete, 0) = 0 AND created_at >= :start AND created_at <= :end AND (source LIKE '%\"phone\"%' OR targets LIKE '%\"phone\"%')",
        {"org": actor["org"], "start": _stamp(start), "end": _stamp(end)},
    )
    return {"@odata.context": CONTEXT + "Collection(microsoft.graph.callRecords.pstnCallLogRow)", "@odata.count": len(rows), "value": [{"id": row["id"], "callId": row["id"]} for row in rows]}


# ----------------------------------------------------------------------------------------- calls
def _https(value: Any, field: str) -> str:
    text = _text(value, field) or ""
    if not re.match(r"^https://[^\s/]+\S*$", text):
        raise validation_error(f"{field} must be an https address.", field=field, value=value)
    return text


def create_call(tk, callbackUri, requestedModalities, mediaConfig, source=None, targets=None, callOptions=None, chatInfo=None, meetingInfo=None, subject=None, tenantId=None, **_ignored):
    """POST /communications/calls. The call is recorded as "establishing"; nobody is rung and no media flows here."""
    actor = _need(tk, CALL_FAMILIES, write=True, kind="application", what="Placing a call")
    callback = _https(callbackUri, "callbackUri")
    modalities = [_one_of(item, ("audio", "video", "videoBasedScreenSharing", "data"), "requestedModalities") for item in _strings(requestedModalities, "requestedModalities")]
    if not modalities or len(set(modalities)) != len(modalities):
        raise validation_error("requestedModalities must name at least one modality, each once.", field="requestedModalities")
    if not isinstance(mediaConfig, dict):
        raise validation_error("mediaConfig must be an object with _odata_type.", field="mediaConfig")
    media_type = _one_of(mediaConfig.get("_odata_type"), ("#microsoft.graph.serviceHostedMediaConfig", "#microsoft.graph.appHostedMediaConfig"), "mediaConfig._odata_type")
    if media_type.endswith("appHostedMediaConfig") and not _holds(actor, CALL_FAMILIES, kind="application", word="AccessMedia"):
        raise permission_denied("App-hosted media needs the application permission Calls.AccessMedia.All.", required=["Calls.AccessMedia.All"])
    if tenantId not in (None, "") and tenantId != actor["tenant"]:
        raise validation_error("tenantId must be the tenant of the signed-in user.", field="tenantId")
    if bool(targets) == bool(meetingInfo):
        raise validation_error("Give targets (to call people) or meetingInfo (to join a meeting): one of the two.", field="targets")
    application = ((source or {}).get("identity") or {}).get("applicationInstance") if isinstance(source, dict) else None
    invited = []
    for position, target in enumerate(targets or []):
        identity = (target or {}).get("identity") if isinstance(target, dict) else None
        if not isinstance(identity, dict) or not (identity.get("user") or identity.get("phone")):
            raise validation_error("Each target needs an identity with a user or a phone.", field=f"targets[{position}].identity")
        if identity.get("user"):
            user = _user(tk, (identity["user"] or {}).get("id"), f"targets[{position}].identity.user.id")
            if not user.get("account_enabled"):
                raise validation_error(f"{user['display_name']} has a disabled account and cannot be called.", field=f"targets[{position}].identity.user.id")
            who = {"@odata.type": "#microsoft.graph.identitySet", "user": _identity(tk, user)}
        else:
            if not isinstance(application, dict) or not application.get("id"):
                raise validation_error("A call to a phone number needs source.identity.applicationInstance (an application instance with a number).", field="source")
            who = {"@odata.type": "#microsoft.graph.identitySet", "phone": {"@odata.type": "#microsoft.graph.identity", "id": _text((identity["phone"] or {}).get("id"), f"targets[{position}].identity.phone.id")}}
        invited.append({"@odata.type": "#microsoft.graph.invitationParticipantInfo", "identity": who})
    if len(invited) > 5:
        raise validation_error("A call is placed to at most 5 targets.", field="targets", count=len(invited))
    if len({_dump(item["identity"]) for item in invited}) != len(invited):
        raise validation_error("A target can be named only once.", field="targets")
    meeting = None
    if meetingInfo:
        if not isinstance(meetingInfo, dict):
            raise validation_error("meetingInfo must be an object.", field="meetingInfo")
        meeting_type = _one_of(meetingInfo.get("_odata_type") or "#microsoft.graph.organizerMeetingInfo", ("#microsoft.graph.organizerMeetingInfo", "#microsoft.graph.joinMeetingIdMeetingInfo", "#microsoft.graph.tokenMeetingInfo"), "meetingInfo._odata_type")
        meeting = {"@odata.type": meeting_type}
        if meeting_type.endswith("organizerMeetingInfo"):
            organizer = _user(tk, ((meetingInfo.get("organizer") or {}).get("user") or {}).get("id"), "meetingInfo.organizer.user.id")
            meeting["organizer"] = {"@odata.type": "#microsoft.graph.identitySet", "user": _identity(tk, organizer)}
            if meetingInfo.get("allowConversationWithoutHost") is not None:
                meeting["allowConversationWithoutHost"] = _flag(meetingInfo["allowConversationWithoutHost"], "meetingInfo.allowConversationWithoutHost")
        elif meeting_type.endswith("joinMeetingIdMeetingInfo"):
            meeting["joinMeetingId"] = _text(meetingInfo.get("joinMeetingId"), "meetingInfo.joinMeetingId")
            if not tk.db.exists("SELECT 1 FROM online_meetings WHERE org_id = :org AND REPLACE(json_extract(join_meeting_id_settings, '$.joinMeetingId'), ' ', '') = REPLACE(:id, ' ', '')", {"org": actor["org"], "id": meeting["joinMeetingId"]}):
                raise not_found("meeting", meeting["joinMeetingId"], field="meetingInfo.joinMeetingId")
        need = "JoinGroupCall"
    else:
        need = "InitiateGroupCall" if len(invited) > 1 else "Initiate"
    if not _holds(actor, CALL_FAMILIES, kind="application", word=need):
        raise permission_denied(f"This call needs the application permission Calls.{need}.All.", required=[f"Calls.{need}.All"])
    chat = None
    if chatInfo:
        thread = _text((chatInfo or {}).get("threadId"), "chatInfo.threadId") if isinstance(chatInfo, dict) else None
        if thread is None:
            raise validation_error("chatInfo needs a threadId.", field="chatInfo")
        if not tk.db.exists("SELECT 1 FROM chats WHERE org_id = :org AND chat_id = :chat AND COALESCE(soft_delete, 0) = 0", {"org": actor["org"], "chat": thread}):
            raise not_found("chat", thread, field="chatInfo.threadId")
        chat = {"threadId": thread, "messageId": chatInfo.get("messageId"), "replyChainMessageId": None}
    options = {"@odata.type": "#microsoft.graph.outgoingCallOptions", "hideBotAfterEscalation": False, "isContentSharingNotificationEnabled": False, "isDeltaRosterEnabled": False, "isInteractiveRosterEnabled": False}
    for name, value in (callOptions or {}).items() if isinstance(callOptions, dict) else ():
        if name not in options or name == "@odata.type":
            raise validation_error(f"callOptions has no option named {name}.", field="callOptions")
        options[name] = _flag(value, f"callOptions.{name}")
    caller = {"@odata.type": "#microsoft.graph.identitySet", "user": _identity(tk, actor["row"])}
    if isinstance(application, dict) and application.get("id"):
        caller["applicationInstance"] = {"@odata.type": "#microsoft.graph.identity", "id": application["id"], "displayName": application.get("displayName")}
    now = _now(tk)
    call_id = _guid(tk, "call")
    tk.db.insert(
        "calls",
        {"id": call_id, "org_id": actor["org"], "callback_uri": callback, "call_chain_id": _guid(tk, "call-chain"), "call_options": _dump(options), "call_routes": "{}", "chat_info": _dump(chat), "direction": "outgoing",
         "incoming_context": None, "media_config": _dump({"@odata.type": media_type, **{key: value for key, value in mediaConfig.items() if key != "_odata_type"}}), "media_state": _dump({"audio": "inactive"}),
         "meeting_info": _dump(meeting), "my_participant_id": _guid(tk, "participant"), "requested_modalities": _dump(modalities), "result_info": None,
         "source": _dump({"@odata.type": "#microsoft.graph.participantInfo", "identity": caller, "languageId": actor["row"].get("preferred_language"), "region": actor["row"].get("usage_location")}),
         "state": "establishing", "subject": _text(subject, "subject", required=False), "targets": _dump(invited), "tone_info": None, "transcription": None, "created_at": now, "updated_at": now, "soft_delete": 0},
    )  # fmt: skip
    shown = _call_out(_call_row(tk, call_id))
    shown["tenantId"] = actor["tenant"]
    return {"@odata.context": CONTEXT + "communications/calls/$entity", **shown, "note": "The call is recorded as establishing. " + NOT_SENT}


def update_recording_status(tk, id, status, clientContext=None, **_ignored):  # noqa: A002
    """POST /communications/calls/{id}/updateRecordingStatus: says whether the application records the call. Nothing is recorded here."""
    _need(tk, CALL_FAMILIES, write=True, kind="application", what="Updating the recording status of a call")
    call = _call_row(tk, id, "id", active="updating its recording status")
    state = _one_of(status, ("recording", "notRecording", "failed"), "status")
    previous = _last_operation(tk, call, ("recordingStatus",))
    before = (_j(previous.get("details")) or {}).get("recordingStatus") if previous else "notRecording"
    if state == before:
        raise conflict(f"The recording status of this call is already {state}.", recordingStatus=state)
    operation = _operation(tk, call, "recordingStatus", context=clientContext, details={"recordingStatus": state})
    return {"@odata.context": CONTEXT + "microsoft.graph.updateRecordingStatusOperation", "@odata.type": "#microsoft.graph.updateRecordingStatusOperation", **operation, "recordingStatus": state, "note": NOT_SENT}


def log_teleconference_device_quality(tk, quality, **_ignored):
    """POST /communications/calls/logTeleconferenceDeviceQuality: stores the quality figures a video device reported for a call."""
    actor = _need(tk, CALL_FAMILIES, write=True, kind="application", word="AccessMedia", what="Logging device quality")
    if not isinstance(quality, dict):
        raise validation_error("quality must be an object.", field="quality")
    ids = {name: _text(quality.get(name), f"quality.{name}") for name in ("callChainId", "participantId", "mediaLegId")}
    for name, value in ids.items():
        if not _UUID.match(value):
            raise validation_error(f"quality.{name} must be a UUID.", field=f"quality.{name}", value=value)
    device = _text(quality.get("deviceName"), "quality.deviceName")
    measurements = quality.get("mediaQualityList")
    kinds = ("#microsoft.graph.teleconferenceDeviceAudioQuality", "#microsoft.graph.teleconferenceDeviceVideoQuality", "#microsoft.graph.teleconferenceDeviceScreenSharingQuality")
    if not isinstance(measurements, list) or not measurements:
        raise validation_error("quality.mediaQualityList must hold at least one measurement.", field="quality.mediaQualityList")
    for position, item in enumerate(measurements):
        if not isinstance(item, dict):
            raise validation_error("Each measurement must be an object.", field=f"quality.mediaQualityList[{position}]")
        _one_of(item.get("_odata_type"), kinds, f"quality.mediaQualityList[{position}]._odata_type")
        if not isinstance(item.get("channelIndex"), int) or isinstance(item.get("channelIndex"), bool):
            raise validation_error("Each measurement needs a channelIndex (a whole number).", field=f"quality.mediaQualityList[{position}].channelIndex")
    call = tk.db.one("SELECT * FROM calls WHERE org_id = :org AND call_chain_id = :chain AND COALESCE(soft_delete, 0) = 0 ORDER BY created_at", {"org": actor["org"], "chain": ids["callChainId"]})
    if call is None:
        raise not_found("call chain", ids["callChainId"], field="quality.callChainId")
    log_id = _guid(tk, "quality-log")
    tk.db.insert(
        "teleconference_device_quality",
        {"id": log_id, "org_id": actor["org"], "call_id": call["id"], "call_chain_id": ids["callChainId"], "participant_id": ids["participantId"], "media_leg_id": ids["mediaLegId"], "device_name": device,
         "device_description": _text(quality.get("deviceDescription"), "quality.deviceDescription", required=False), "media_quality_list": _dump(measurements), "logged_by": actor["id"], "logged_at": _now(tk)},
    )  # fmt: skip
    return _done(f"The quality data of the device {device} was logged for the call {call['id']}.", id=log_id, callId=call["id"], callChainId=ids["callChainId"], measurements=len(measurements))


def _sharing_sessions(row: dict[str, Any]) -> list[dict[str, Any]]:
    """A call that is under way with screen sharing among its modalities has one content sharing session."""
    if row.get("state") in ENDED_STATES or "videoBasedScreenSharing" not in _j(row.get("requested_modalities"), []):
        return []
    digits = str(row["id"]).replace("-", "")
    digits = digits[8:] + digits[:8]  # the session's id is the call's id with its first group moved to the end
    return [{"@odata.type": "#microsoft.graph.contentSharingSession", "id": f"{digits[:8]}-{digits[8:12]}-{digits[12:16]}-{digits[16:20]}-{digits[20:]}"}]


def list_content_sharing_sessions(tk, call_id, **_ignored):
    """GET /communications/calls/{id}/contentSharingSessions."""
    _need(tk, CALL_FAMILIES, kind="application", what="Reading the content sharing of a call")
    row = _call_row(tk, call_id)
    return {"@odata.context": f"{CONTEXT}communications/calls('{row['id']}')/contentSharingSessions", "value": _sharing_sessions(row)}


def get_content_sharing_session(tk, call_id, content_sharing_session_id, **_ignored):
    """GET /communications/calls/{id}/contentSharingSessions/{id}."""
    _need(tk, CALL_FAMILIES, kind="application", what="Reading the content sharing of a call")
    row = _call_row(tk, call_id)
    wanted = _text(content_sharing_session_id, "content_sharing_session_id")
    session = next((item for item in _sharing_sessions(row) if item["id"] == wanted), None)
    if session is None:
        raise not_found("content sharing session", wanted, field="content_sharing_session_id", callId=row["id"])
    return {"@odata.context": f"{CONTEXT}communications/calls('{row['id']}')/contentSharingSessions/$entity", **session}


def create_audio_routing_group(tk, call_id, routingMode, sources, receivers, **_ignored):
    """POST /communications/calls/{id}/audioRoutingGroups: a private audio route from the application to some participants."""
    actor = _need(tk, CALL_FAMILIES, write=True, kind="application", what="Routing the audio of a call")
    call = _call_row(tk, call_id, active="routing its audio")
    mode = _one_of(routingMode, ("oneToOne", "multicast"), "routingMode")
    origin, listeners = _strings(sources, "sources"), _strings(receivers, "receivers")
    if len(origin) != 1:
        raise validation_error("sources must hold exactly one participant id: the application's own.", field="sources", count=len(origin))
    if origin[0] != call.get("my_participant_id"):
        raise validation_error("The source must be the application's own participant in this call (myParticipantId of the call).", field="sources", myParticipantId=call.get("my_participant_id"))
    if not listeners or len(set(listeners)) != len(listeners):
        raise validation_error("receivers must hold at least one participant id, each once.", field="receivers")
    for listener in listeners:
        _participant(tk, call, listener, "receivers")
    if (mode == "oneToOne") != (len(listeners) == 1):
        raise validation_error("One receiver means routingMode oneToOne; two or more mean multicast.", field="routingMode", receivers=len(listeners))
    group_id = _guid(tk, "routing-group")
    tk.db.insert("audio_routing_groups", {"id": group_id, "org_id": actor["org"], "call_id": call["id"], "routing_mode": mode, "sources": _dump(origin), "receivers": _dump(listeners), "created_by": actor["id"], "created_at": _now(tk)})
    return {"@odata.context": f"{CONTEXT}communications/calls('{call['id']}')/audioRoutingGroups/$entity", "id": group_id, "routingMode": mode, "sources": origin, "receivers": listeners, "note": NOT_SENT}


def delete_audio_routing_group(tk, call_id, routing_group_id, **_ignored):
    """DELETE /communications/calls/{id}/audioRoutingGroups/{id}."""
    _need(tk, CALL_FAMILIES, write=True, kind="application", what="Routing the audio of a call")
    call = _call_row(tk, call_id)
    wanted = _text(routing_group_id, "routing_group_id")
    group = tk.db.one("SELECT * FROM audio_routing_groups WHERE call_id = :call AND id = :group", {"call": call["id"], "group": wanted})
    if group is None:
        raise not_found("audio routing group", wanted, field="routing_group_id", callId=call["id"])
    tk.db.delete("audio_routing_groups", {"id": group["id"]})
    return _done("The audio routing group was deleted; its participants are back on the ordinary audio of the call.", callId=call["id"], routingGroupId=group["id"])


def _group_call_only(call: dict[str, Any], doing: str) -> None:
    if not _is_group_call(call):
        raise validation_error(f"{doing} is possible in group calls only; this is a call between two people.", field="call_id", type="peerToPeer")


def mute_participant(tk, call_id, participant_id, clientContext=None, **_ignored):
    """POST /communications/calls/{id}/participants/{id}/mute (group calls). The mute is recorded; there is no audio to drop."""
    _need(tk, CALL_FAMILIES, write=True, kind="application", what="Muting a participant")
    call = _call_row(tk, call_id, active="muting a participant")
    person = _participant(tk, call, participant_id)
    _group_call_only(call, "Muting a participant")
    if _last_operation(tk, call, ("mute",), person["id"]) is not None:
        raise conflict(f"{person.get('displayName')} is already muted in this call.", participantId=person["id"])
    operation = _operation(tk, call, "mute", participant=person["id"], context=clientContext)
    return {"@odata.context": CONTEXT + "microsoft.graph.muteParticipantOperation", "@odata.type": "#microsoft.graph.muteParticipantOperation", **operation, "participantId": person["id"], "isMuted": True, "note": NOT_SENT}


def reject_call(tk, call_id, reason, callbackUri=None, **_ignored):
    """POST /communications/calls/{id}/reject: an incoming call is turned down and ends."""
    _need(tk, CALL_FAMILIES, write=True, kind="application", what="Rejecting a call")
    call = _call_row(tk, call_id)
    why = _one_of(reason, ("None", "Busy", "Forbidden"), "reason")
    callback = _https(callbackUri, "callbackUri") if callbackUri not in (None, "") else None
    if call.get("state") != "incoming":
        raise invalid_transition(f"Only an incoming call can be rejected; this call is {call.get('state')}.", callId=call["id"], state=call.get("state"))
    result = {"code": 603, "subcode": 6030, "message": "Decline - call rejected by participant" + ("" if why == "None" else f" ({why})")}
    changes = {"state": "terminated", "result_info": _dump(result), "media_state": _dump({"audio": "inactive"}), "updated_at": _now(tk)}
    if callback:
        changes["callback_uri"] = callback
    tk.db.update("calls", changes, {"id": call["id"]})
    _operation(tk, call, "reject", details={"reason": why})
    return _done("The incoming call was rejected and has ended.", callId=call["id"], state="terminated", reason=why, resultInfo=result, note=NOT_SENT)


def keep_alive_call(tk, id, **_ignored):  # noqa: A002
    """POST /communications/calls/{id}/keepAlive: marks a call that is under way as still wanted."""
    _need(tk, CALL_FAMILIES, write=True, kind="application", what="Keeping a call alive")
    call = _call_row(tk, id, "id", active="keeping it alive")
    now = _now(tk)
    tk.db.update("calls", {"updated_at": now}, {"id": call["id"]})
    return _done("The call was marked as alive.", callId=call["id"], state=call.get("state"), lastKeepAliveDateTime=_z(now))


def _hold(tk, call_id: Any, participant_id: Any, clientContext: Any, prompt: Any, *, start: bool) -> dict[str, Any]:
    _need(tk, CALL_FAMILIES, write=True, kind="application", what="Hold music")
    call = _call_row(tk, call_id, active="hold music")
    person = _participant(tk, call, participant_id)
    _group_call_only(call, "Hold music")
    details: dict[str, Any] = {}
    if prompt is not None:
        uri = ((prompt or {}).get("mediaInfo") or {}).get("uri") if isinstance(prompt, dict) else None
        if not isinstance(uri, str) or not re.match(r"^https?://\S+$", uri):
            raise validation_error("customPrompt.mediaInfo.uri must be the http(s) address of the music.", field="customPrompt")
        details["customPrompt"] = {"@odata.type": "#microsoft.graph.mediaPrompt", "mediaInfo": {"@odata.type": "#microsoft.graph.mediaInfo", "uri": uri, "resourceId": prompt["mediaInfo"].get("resourceId")}}
    if call.get("state") != "established":
        raise invalid_transition(f"Hold music needs an established call; this call is {call.get('state')}.", callId=call["id"], state=call.get("state"))
    last = _last_operation(tk, call, ("startHoldMusic", "stopHoldMusic"), person["id"])
    on_hold = last is not None and last["kind"] == "startHoldMusic"
    if start and on_hold:
        raise invalid_transition(f"{person.get('displayName')} is already on hold in this call.", participantId=person["id"])
    if not start and not on_hold:
        raise invalid_transition(f"{person.get('displayName')} is not on hold in this call.", participantId=person["id"])
    kind = "startHoldMusic" if start else "stopHoldMusic"
    operation = _operation(tk, call, kind, participant=person["id"], context=clientContext, details=details)
    return {"@odata.context": f"{CONTEXT}microsoft.graph.{kind}Operation", "@odata.type": f"#microsoft.graph.{kind}Operation", **operation, "participantId": person["id"], "onHold": start, "note": NOT_SENT}


def start_hold_music(tk, call_id, participant_id, customPrompt=None, clientContext=None, **_ignored):
    """POST .../participants/{id}/startHoldMusic (group calls): the participant is put on hold. No music plays here."""
    return _hold(tk, call_id, participant_id, clientContext, customPrompt, start=True)


def stop_hold_music(tk, call_id, participant_id, clientContext=None, **_ignored):
    """POST .../participants/{id}/stopHoldMusic (group calls): the participant comes back from hold."""
    return _hold(tk, call_id, participant_id, clientContext, None, start=False)


# ======================================================================================================
# Presence
# ======================================================================================================
def set_user_status_message(tk, user_id, statusMessage, **_ignored):
    """POST /users/{id}/presence/setStatusMessage. An empty message clears the one the user has."""
    actor = _me(tk)
    user = _user(tk, user_id, "user_id")
    if user["user_id"] == actor["id"]:
        if not (_holds(actor, ("Presence",), write=True, kind="delegated") or _holds(actor, ("Presence",), write=True, kind="application", word="ReadWrite.All")):
            raise permission_denied("The signed-in user was granted no permission to set a status message (Presence.ReadWrite).", required=["Presence.ReadWrite"])
    elif not _holds(actor, ("Presence",), write=True, kind="application", word="ReadWrite.All"):
        raise permission_denied("Setting the status message of another user needs the application permission Presence.ReadWrite.All.", required=["Presence.ReadWrite.All"])
    if not isinstance(statusMessage, dict):
        raise validation_error("statusMessage must be an object with a message.", field="statusMessage")
    message = statusMessage.get("message")
    content = (message or {}).get("content") if isinstance(message, dict) else None
    if message is not None and not isinstance(message, dict) or content is not None and not isinstance(content, str):
        raise validation_error("statusMessage.message must be {content, contentType: 'text'}.", field="statusMessage.message")
    text = (content or "").strip()
    if len(text) > 280:
        raise validation_error("A status message is at most 280 characters long.", field="statusMessage.message.content", length=len(text))
    if text and (message.get("contentType") or "text") != "text":
        raise validation_error("statusMessage.message.contentType must be 'text'.", field="statusMessage.message.contentType")
    expiry = statusMessage.get("expiryDateTime")
    moment = zone = None
    if expiry is not None and text:
        if not isinstance(expiry, dict):
            raise validation_error("statusMessage.expiryDateTime must be {dateTime, timeZone}.", field="statusMessage.expiryDateTime")
        moment, zone = _local_moment(expiry, "statusMessage.expiryDateTime")
        if _utc_of(moment, zone) <= tk.ctx.now():
            raise validation_error("statusMessage.expiryDateTime must lie in the future.", field="statusMessage.expiryDateTime", now=_z(_now(tk)))
    had = tk.db.exists("SELECT 1 FROM user_status_messages WHERE user_id = :user", {"user": user["user_id"]})
    if had:
        tk.db.delete("user_status_messages", {"user_id": user["user_id"]})
    if not text:
        return _done(f"The status message of {user['display_name']} was cleared." if had else f"{user['display_name']} had no status message; nothing changed.", userId=user["user_id"], statusMessage=None)
    now = _now(tk)
    tk.db.insert(
        "user_status_messages",
        {"user_id": user["user_id"], "org_id": actor["org"], "content": text, "content_type": "text", "expiry_date_time": _stamp(moment) if moment else None, "expiry_time_zone": zone, "published_date_time": now, "set_by": actor["id"]},
    )
    shown = {"message": {"content": text, "contentType": "text"}, "publishedDateTime": _z(now), "expiryDateTime": {"dateTime": _stamp(moment), "timeZone": zone} if moment else None}
    return _done(f"The status message of {user['display_name']} was set.", userId=user["user_id"], statusMessage=shown)


# ======================================================================================================
# Virtual events: webinars and town halls
# ======================================================================================================
EVENT_FAMILIES = ("VirtualEvent",)
EVENT_LIMIT = 100
# Hours ahead of UTC (standard time) for the Windows time zone names; used only to compare two moments.
ZONE_HOURS = {
    "UTC": 0, "GMT Standard Time": 0, "Greenwich Standard Time": 0, "W. Europe Standard Time": 1, "Central Europe Standard Time": 1, "Central European Standard Time": 1, "Romance Standard Time": 1,
    "E. Europe Standard Time": 2, "FLE Standard Time": 2, "GTB Standard Time": 2, "Israel Standard Time": 2, "South Africa Standard Time": 2, "Russian Standard Time": 3, "Turkey Standard Time": 3,
    "Arab Standard Time": 3, "Arabian Standard Time": 4, "Pakistan Standard Time": 5, "India Standard Time": 5.5, "Bangladesh Standard Time": 6, "SE Asia Standard Time": 7, "China Standard Time": 8,
    "Singapore Standard Time": 8, "W. Australia Standard Time": 8, "Tokyo Standard Time": 9, "Korea Standard Time": 9, "Cen. Australia Standard Time": 9.5, "AUS Eastern Standard Time": 10,
    "E. Australia Standard Time": 10, "New Zealand Standard Time": 12, "Hawaiian Standard Time": -10, "Alaskan Standard Time": -9, "Pacific Standard Time": -8, "Mountain Standard Time": -7,
    "US Mountain Standard Time": -7, "Central Standard Time": -6, "Canada Central Standard Time": -6, "Central America Standard Time": -6, "Central Standard Time (Mexico)": -6, "Eastern Standard Time": -5,
    "SA Pacific Standard Time": -5, "Atlantic Standard Time": -4, "Pacific SA Standard Time": -4, "Newfoundland Standard Time": -3.5, "E. South America Standard Time": -3, "Brasilia Standard Time": -3,
    "Argentina Standard Time": -3,
}  # fmt: skip
EVENTS = {
    "webinar": {"table": "virtual_event_webinars", "people": "virtual_event_webinar_coorganizers", "key": "webinar_id", "path": "solutions/virtualEvents/webinars", "type": "#microsoft.graph.virtualEventWebinar", "word": "webinar"},
    "townhall": {"table": "virtual_event_townhalls", "people": "virtual_event_townhall_coorganizers", "key": "townhall_id", "path": "solutions/virtualEvents/townhalls", "type": "#microsoft.graph.virtualEventTownhall", "word": "town hall"},
}


def _local_moment(value: Any, field: str) -> tuple[datetime, str]:
    """A Graph dateTimeTimeZone: the wall-clock moment and the name of its time zone."""
    if not isinstance(value, dict):
        raise validation_error(f"{field} must be an object with dateTime and timeZone.", field=field)
    zone = _text(value.get("timeZone"), f"{field}.timeZone", limit=64)
    if not re.match(r"^[A-Za-z][A-Za-z0-9 ./()+_-]*$", zone):
        raise validation_error(f"{field}.timeZone must be the name of a time zone such as 'Pacific Standard Time' or 'UTC'.", field=f"{field}.timeZone", value=zone)
    text = value.get("dateTime")
    text = text.strip().removesuffix("Z") if isinstance(text, str) else None  # the zone is the one named in timeZone
    moment = _moment(text[:26] if text and re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?$", text) else None)
    if moment is None:
        raise validation_error(f"{field}.dateTime must be a local date and time such as 2025-09-30T10:00:00 (the zone goes into timeZone).", field=f"{field}.dateTime", value=text)
    return moment, zone


def _utc_of(moment: datetime, zone: str | None) -> datetime:
    """The moment in UTC as far as the zone is known (an unknown zone is read as UTC)."""
    return moment - timedelta(hours=ZONE_HOURS.get(zone or "UTC", 0))


def _event_row(tk, kind: str, event_id: Any) -> dict[str, Any]:
    spec = EVENTS[kind]
    text = _text(event_id, spec["key"]) or ""
    row = tk.db.one(f"SELECT * FROM {spec['table']} WHERE org_id = :org AND id = :id", {"org": _me(tk)["org"], "id": text})
    if row is None:
        raise not_found(spec["word"], text, field=spec["key"])
    return row


def _coorganizers(tk, kind: str, row: dict[str, Any]) -> list[dict[str, Any]]:
    spec = EVENTS[kind]
    return tk.db.query(
        f"SELECT u.user_id, u.display_name FROM {spec['people']} c JOIN teams_users u ON u.user_id = c.user_id WHERE c.{spec['key']} = :id AND c.org_id = :org ORDER BY c.added_at, u.user_id", {"id": row["id"], "org": row["org_id"]}
    )


def _event_role(tk, kind: str, row: dict[str, Any], user_id: str) -> str | None:
    if row.get("created_by_user_id") == user_id:
        return "organizer"
    return "coorganizer" if any(person["user_id"] == user_id for person in _coorganizers(tk, kind, row)) else None


def _event_out(tk, kind: str, row: dict[str, Any], viewer: str | None = None) -> dict[str, Any]:
    tenant = _me(tk)["tenant"]
    shown: dict[str, Any] = {
        "@odata.type": EVENTS[kind]["type"],
        "id": row["id"],
        "status": row.get("status"),
        "displayName": row.get("display_name"),
        "description": {"contentType": row.get("description_content_type") or "text", "content": row.get("description_content")},
        "startDateTime": {"dateTime": row.get("start_date_time"), "timeZone": row.get("start_time_zone")},
        "endDateTime": {"dateTime": row.get("end_date_time"), "timeZone": row.get("end_time_zone")},
        "audience": row.get("audience"),
    }
    if kind == "townhall":
        shown["isInviteOnly"] = bool(row.get("is_invite_only"))
        shown["invitedAttendees"] = [
            {"@odata.type": f"#microsoft.graph.{item['identity_type']}", "id": item["identity_id"], "displayName": item.get("display_name"), "tenantId": item.get("tenant_id"), **({"email": item["guest_email"]} if item.get("guest_email") else {})}
            for item in tk.db.query("SELECT * FROM virtual_event_townhall_invited_attendees WHERE townhall_id = :id AND org_id = :org ORDER BY added_at, identity_id", {"id": row["id"], "org": row["org_id"]})
        ]
    shown["createdBy"] = {"application": None, "device": None, "user": {"@odata.type": "#microsoft.graph.communicationsUserIdentity", "id": row.get("created_by_user_id"), "displayName": row.get("created_by_display_name"), "tenantId": row.get("created_by_tenant_id")}}
    shown["coOrganizers"] = [{"@odata.type": "#microsoft.graph.communicationsUserIdentity", "id": person["user_id"], "displayName": person["display_name"], "tenantId": tenant} for person in _coorganizers(tk, kind, row)]
    shown["settings"] = {"isAttendeeEmailNotificationEnabled": bool(row.get("is_attendee_email_notification_enabled"))}
    if viewer is not None and _event_role(tk, kind, row, viewer) is not None:
        shown["externalEventInformation"] = _j(row.get("external_event_information"), [])
    return shown


def _event_times(start: tuple[datetime, str], end: tuple[datetime, str]) -> None:
    if _utc_of(*end) <= _utc_of(*start):
        raise validation_error("endDateTime must be after startDateTime.", field="endDateTime")


def _event_people(tk, values: Any, creator: str) -> list[dict[str, Any]]:
    if not isinstance(values, list) or any(not isinstance(item, dict) for item in values):
        raise validation_error("coOrganizers must be a list of {id}.", field="coOrganizers")
    users = [_user(tk, item.get("id"), f"coOrganizers[{position}].id") for position, item in enumerate(values)]
    if len({user["user_id"] for user in users}) != len(users):
        raise validation_error("A user can be a co-organizer only once.", field="coOrganizers")
    if any(user["user_id"] == creator for user in users):
        raise validation_error("The organizer of an event is not also one of its co-organizers.", field="coOrganizers")
    return users


def _event_guests(tk, values: Any) -> list[dict[str, Any]]:
    """Invited attendees: a user id of the organization, or an e-mail address for a guest."""
    if not isinstance(values, list) or any(not isinstance(item, dict) for item in values):
        raise validation_error("invitedAttendees must be a list of {id}.", field="invitedAttendees")
    tenant, people = _me(tk)["tenant"], []
    for position, item in enumerate(values):
        wanted = _text(item.get("email") or item.get("id"), f"invitedAttendees[{position}].id")
        if _EMAIL.match(wanted) and not tk.db.exists("SELECT 1 FROM teams_users WHERE org_id = :org AND user_id = :id", {"org": _me(tk)["org"], "id": wanted}):
            people.append({"identity_id": wanted.lower(), "identity_type": "communicationsGuestIdentity", "display_name": _text(item.get("displayName"), f"invitedAttendees[{position}].displayName", required=False), "tenant_id": None, "guest_email": wanted.lower()})
        else:
            user = _user(tk, wanted, f"invitedAttendees[{position}].id")
            people.append({"identity_id": user["user_id"], "identity_type": "communicationsUserIdentity", "display_name": user.get("display_name"), "tenant_id": tenant, "guest_email": None})
    if len({person["identity_id"] for person in people}) != len(people):
        raise validation_error("An attendee can be invited only once.", field="invitedAttendees")
    return people


def _save_event_people(tk, kind: str, event_id: str, users: list[dict[str, Any]] | None, guests: list[dict[str, Any]] | None) -> None:
    spec, org, now = EVENTS[kind], _me(tk)["org"], _now(tk)
    if users is not None:
        tk.db.execute(f"DELETE FROM {spec['people']} WHERE {spec['key']} = :id AND org_id = :org", {"id": event_id, "org": org})
        for user in users:
            tk.db.insert(spec["people"], {"org_id": org, spec["key"]: event_id, "user_id": user["user_id"], "added_at": now})
    if guests is not None:
        tk.db.execute("DELETE FROM virtual_event_townhall_invited_attendees WHERE townhall_id = :id AND org_id = :org", {"id": event_id, "org": org})
        for guest in guests:
            tk.db.insert("virtual_event_townhall_invited_attendees", {"org_id": org, "townhall_id": event_id, **guest, "added_at": now})


def _event_text(description: Any) -> tuple[str, str]:
    if not isinstance(description, dict) or not isinstance(description.get("content"), str):
        raise validation_error("description must be {contentType: text | html, content}.", field="description")
    return _one_of(description.get("contentType") or "text", ("text", "html"), "description.contentType"), description["content"]


def _notify(settings: Any) -> bool | None:
    if settings is None:
        return None
    if not isinstance(settings, dict) or set(settings) - {"isAttendeeEmailNotificationEnabled"}:
        raise validation_error("settings takes isAttendeeEmailNotificationEnabled.", field="settings")
    value = settings.get("isAttendeeEmailNotificationEnabled")
    return None if value is None else _flag(value, "settings.isAttendeeEmailNotificationEnabled")


def _create_event(tk, kind: str, displayName, description, startDateTime, endDateTime, audience, coOrganizers, settings, isInviteOnly=None, invitedAttendees=None) -> dict[str, Any]:
    spec = EVENTS[kind]
    actor = _need(tk, EVENT_FAMILIES, write=True, kind="delegated")
    name = _text(displayName, "displayName", limit=500)
    content_type, content = _event_text(description)
    start, end = _local_moment(startDateTime, "startDateTime"), _local_moment(endDateTime, "endDateTime")
    _event_times(start, end)
    reach = _one_of(audience, ("everyone", "organization", "unknownFutureValue"), "audience")
    users = _event_people(tk, coOrganizers or [], actor["id"])
    notify = _notify(settings)
    values: dict[str, Any] = {}
    guests = None
    if kind == "townhall":
        closed = _flag(isInviteOnly, "isInviteOnly") if isInviteOnly is not None else False
        if closed and reach != "organization":
            raise validation_error("isInviteOnly can be true only when the audience is 'organization'.", field="isInviteOnly", audience=reach)
        guests = _event_guests(tk, invitedAttendees or [])
        values["is_invite_only"] = int(closed)
    now = _now(tk)
    event_id = f"{_guid(tk, kind)}@{actor['tenant']}"
    tk.db.insert(
        spec["table"],
        {"org_id": actor["org"], "id": event_id, "display_name": name, "description_content_type": content_type, "description_content": content, "start_date_time": _stamp(start[0]), "start_time_zone": start[1],
         "end_date_time": _stamp(end[0]), "end_time_zone": end[1], "audience": reach, **values, "status": "draft", "created_by_user_id": actor["id"], "created_by_display_name": actor["name"],
         "created_by_tenant_id": actor["tenant"], "is_attendee_email_notification_enabled": int(bool(notify)), "external_event_information": None, "created_at": now, "updated_at": now},
    )  # fmt: skip
    _save_event_people(tk, kind, event_id, users, guests)
    return {"@odata.context": f"{CONTEXT}{spec['path']}/$entity", **_event_out(tk, kind, _event_row(tk, kind, event_id), actor["id"])}


def _update_event(tk, kind: str, event_id: Any, fields: dict[str, Any]) -> dict[str, Any]:
    spec = EVENTS[kind]
    actor = _need(tk, EVENT_FAMILIES, write=True, kind="delegated")
    row = _event_row(tk, kind, event_id)
    if _event_role(tk, kind, row, actor["id"]) is None:
        raise permission_denied(f"Only the organizer and the co-organizers of a {spec['word']} can change it.", organizer=row.get("created_by_user_id"))
    given = {name: value for name, value in fields.items() if value is not None}
    if not given:
        raise validation_error("Give at least one property to change.")
    if row.get("status") == "canceled":
        raise invalid_transition(f"A canceled {spec['word']} cannot be changed.", status="canceled")
    changes: dict[str, Any] = {}
    if "displayName" in given:
        changes["display_name"] = _text(given["displayName"], "displayName", limit=500)
    if "description" in given:
        changes["description_content_type"], changes["description_content"] = _event_text(given["description"])
    start = _local_moment(given["startDateTime"], "startDateTime") if "startDateTime" in given else (_moment(row["start_date_time"]), row.get("start_time_zone"))
    end = _local_moment(given["endDateTime"], "endDateTime") if "endDateTime" in given else (_moment(row["end_date_time"]), row.get("end_time_zone"))
    if "startDateTime" in given or "endDateTime" in given:
        _event_times(start, end)
        changes.update(start_date_time=_stamp(start[0]), start_time_zone=start[1], end_date_time=_stamp(end[0]), end_time_zone=end[1])
    users = _event_people(tk, given["coOrganizers"], row.get("created_by_user_id")) if "coOrganizers" in given else None
    guests = _event_guests(tk, given["invitedAttendees"]) if "invitedAttendees" in given else None
    notify = _notify(given.get("settings"))
    if notify is not None:
        changes["is_attendee_email_notification_enabled"] = int(notify)
    tk.db.update(spec["table"], {**changes, "updated_at": _now(tk)}, {"id": row["id"]})
    _save_event_people(tk, kind, row["id"], users, guests)
    return {"@odata.context": f"{CONTEXT}{spec['path']}/$entity", **_event_out(tk, kind, _event_row(tk, kind, row["id"]), actor["id"])}


def _get_event(tk, kind: str, event_id: Any) -> dict[str, Any]:
    actor = _need(tk, EVENT_FAMILIES)
    return {"@odata.context": f"{CONTEXT}{EVENTS[kind]['path']}/$entity", **_event_out(tk, kind, _event_row(tk, kind, event_id), actor["id"])}


def _list_events(tk, kind: str, count: Any) -> dict[str, Any]:
    spec = EVENTS[kind]
    actor = _need(tk, EVENT_FAMILIES, kind="application", what=f"Listing all {spec['word']}s of the organization")
    rows = tk.db.query(f"SELECT * FROM {spec['table']} WHERE org_id = :org ORDER BY start_date_time, id", {"org": actor["org"]})
    result: dict[str, Any] = {"@odata.context": CONTEXT + spec["path"]}
    if count:
        result["@odata.count"] = len(rows)
    result["value"] = [_event_out(tk, kind, row, actor["id"]) for row in rows[:EVENT_LIMIT]]
    return result


def _set_event_status(tk, kind: str, event_id: Any, status: str) -> dict[str, Any]:
    spec = EVENTS[kind]
    actor = _need(tk, EVENT_FAMILIES, write=True, kind="delegated")
    row = _event_row(tk, kind, event_id)
    doing = "publish" if status == "published" else "cancel"
    if row.get("created_by_user_id") != actor["id"]:
        raise permission_denied(f"Only the organizer of a {spec['word']} can {doing} it; co-organizers cannot.", organizer=row.get("created_by_user_id"))
    if row.get("status") == status:
        return _done(f"The {spec['word']} was already {status}; nothing changed.", id=row["id"], status=status, changed=False)
    if status == "published" and row.get("status") != "draft":
        raise invalid_transition(f"Only a draft can be published; this {spec['word']} is {row.get('status')}.", status=row.get("status"))
    tk.db.update(spec["table"], {"status": status, "updated_at": _now(tk)}, {"id": row["id"]})
    return _done(f"The {spec['word']} {row['display_name']} is now {status}." + (" " + NOT_SENT if row.get("is_attendee_email_notification_enabled") else ""), id=row["id"], status=status, changed=True)


def _events_by_role(tk, kind: str, user_id: str, role: Any, path: str) -> dict[str, Any]:
    spec = EVENTS[kind]
    wanted = _one_of(role, ("organizer", "coorganizer"), "role")
    actor = _me(tk)
    rows = tk.db.query(f"SELECT * FROM {spec['table']} WHERE org_id = :org ORDER BY start_date_time, id", {"org": actor["org"]})
    rows = [row for row in rows if _event_role(tk, kind, row, user_id) == wanted]
    return {"@odata.context": f"{CONTEXT}Collection({spec['type'][1:]})", "@odata.count": len(rows), "value": [_event_out(tk, kind, row, actor["id"]) for row in rows[:EVENT_LIMIT]]}


# ----------------------------------------------------------------------------------------- webinars
def create_virtual_event_webinar(tk, displayName, description, startDateTime, endDateTime, audience, coOrganizers=None, settings=None, **_ignored):
    """POST /solutions/virtualEvents/webinars: a webinar as a draft, organized by the signed-in user."""
    return _create_event(tk, "webinar", displayName, description, startDateTime, endDateTime, audience, coOrganizers, settings)


def get_virtual_event_webinar(tk, webinar_id, **_ignored):
    """GET /solutions/virtualEvents/webinars/{id}."""
    return _get_event(tk, "webinar", webinar_id)


def list_virtual_event_webinars(tk, _count=None, **_ignored):
    """GET /solutions/virtualEvents/webinars: all webinars of the organization (application permission)."""
    return _list_events(tk, "webinar", _count)


def update_virtual_event_webinar(tk, webinar_id, displayName=None, description=None, startDateTime=None, endDateTime=None, coOrganizers=None, settings=None, **_ignored):
    """PATCH /solutions/virtualEvents/webinars/{id}: by its organizer or a co-organizer; a list of co-organizers replaces the old one."""
    return _update_event(tk, "webinar", webinar_id, {"displayName": displayName, "description": description, "startDateTime": startDateTime, "endDateTime": endDateTime, "coOrganizers": coOrganizers, "settings": settings})


def publish_virtual_event_webinar(tk, webinar_id, **_ignored):
    """POST /solutions/virtualEvents/webinars/{id}/publish: draft to published, by the organizer."""
    return _set_event_status(tk, "webinar", webinar_id, "published")


def cancel_virtual_event_webinar(tk, webinar_id, **_ignored):
    """POST /solutions/virtualEvents/webinars/{id}/cancel: canceled for good, by the organizer."""
    return _set_event_status(tk, "webinar", webinar_id, "canceled")


def get_webinars_by_user_role(tk, role, **_ignored):
    """GET .../webinars/getByUserRole(role=...): the webinars the signed-in user organizes or co-organizes."""
    actor = _need(tk, EVENT_FAMILIES, kind="delegated")
    return _events_by_role(tk, "webinar", actor["id"], role, "getByUserRole")


def get_webinars_by_user_id_and_role(tk, userId, role, **_ignored):
    """GET .../webinars/getByUserIdAndRole(userId=..., role=...)."""
    _need(tk, EVENT_FAMILIES)
    return _events_by_role(tk, "webinar", _user(tk, userId, "userId")["user_id"], role, "getByUserIdAndRole")


# ----------------------------------------------------------------------------------------- town halls
def create_virtual_event_townhall(tk, displayName, description, startDateTime, endDateTime, audience, isInviteOnly=False, invitedAttendees=None, coOrganizers=None, settings=None, **_ignored):
    """POST /solutions/virtualEvents/townhalls: a town hall as a draft, organized by the signed-in user."""
    return _create_event(tk, "townhall", displayName, description, startDateTime, endDateTime, audience, coOrganizers, settings, isInviteOnly, invitedAttendees)


def update_virtual_event_townhall(tk, townhall_id, displayName=None, description=None, startDateTime=None, endDateTime=None, coOrganizers=None, invitedAttendees=None, settings=None, **_ignored):
    """PATCH /solutions/virtualEvents/townhalls/{id}: by its organizer or a co-organizer; lists replace the old ones."""
    fields = {"displayName": displayName, "description": description, "startDateTime": startDateTime, "endDateTime": endDateTime, "coOrganizers": coOrganizers, "invitedAttendees": invitedAttendees, "settings": settings}
    return _update_event(tk, "townhall", townhall_id, fields)


def get_virtual_event_townhall(tk, townhall_id, **_ignored):
    """GET /solutions/virtualEvents/townhalls/{id}."""
    return _get_event(tk, "townhall", townhall_id)


def list_virtual_event_townhalls(tk, _count=None, **_ignored):
    """GET /solutions/virtualEvents/townhalls: all town halls of the organization (application permission)."""
    return _list_events(tk, "townhall", _count)


def publish_virtual_event_townhall(tk, townhall_id, **_ignored):
    """POST /solutions/virtualEvents/townhalls/{id}/publish: draft to published, by the organizer."""
    return _set_event_status(tk, "townhall", townhall_id, "published")


def cancel_virtual_event_townhall(tk, townhall_id, **_ignored):
    """POST /solutions/virtualEvents/townhalls/{id}/cancel: canceled for good, by the organizer."""
    return _set_event_status(tk, "townhall", townhall_id, "canceled")


def get_townhalls_by_user_role(tk, role, **_ignored):
    """GET .../townhalls/getByUserRole(role=...): the town halls the signed-in user organizes or co-organizes."""
    actor = _need(tk, EVENT_FAMILIES, kind="delegated")
    return _events_by_role(tk, "townhall", actor["id"], role, "getByUserRole")


def get_townhalls_by_user_id_and_role(tk, userId, role, **_ignored):
    """GET .../townhalls/getByUserIdAndRole(userId=..., role=...)."""
    _need(tk, EVENT_FAMILIES)
    return _events_by_role(tk, "townhall", _user(tk, userId, "userId")["user_id"], role, "getByUserIdAndRole")
