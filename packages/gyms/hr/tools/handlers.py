"""Hand-written tools of the HR gym (everything else is data-driven, see ``bindings.json``)."""

from __future__ import annotations

import re
from typing import Any

from rlgym_sdk import conflict, not_found, validation_error


# --------------------------------------------------------------------------- HR criteria
def _user_ids(tk, value: Any) -> list[int] | None:
    """``"1,2,3"`` (or a list) → ``[1, 2, 3]``; every id must be an existing user."""
    if value is None or value == "":
        return None
    parts = value if isinstance(value, (list, tuple)) else str(value).split(",")
    ids: list[int] = []
    for part in parts:
        text = str(part).strip()
        if not text:
            continue
        if not text.isdigit():
            raise validation_error("users must be user ids separated by commas, for example '1,2,3'.", field="users", value=value)
        tk.require("user", int(text))
        ids.append(int(text))
    return ids


def register_hr_criteria(tk, **arguments: Any) -> dict[str, Any]:
    """Create an HR criteria; ``users`` arrives as comma-separated ids and is stored as a list."""
    if "users" in arguments:
        arguments["users"] = _user_ids(tk, arguments["users"])
    return tk.default(arguments)


def update_hr_criteria(tk, **arguments: Any) -> dict[str, Any]:
    """Update an HR criteria (same ``users`` format as when registering one)."""
    if "users" in arguments:
        arguments["users"] = _user_ids(tk, arguments["users"])
    return tk.default(arguments)


# --------------------------------------------------------------------------- HR profiles
def _tax_id(org_id: Any, value: Any) -> Any:
    """A bare number becomes ``TAX-<organisation>-<number>``; anything already formatted is kept."""
    text = str(value).strip()
    return f"TAX-{org_id}-{text}" if re.fullmatch(r"\d+", text) else text


def _check_manager(tk, manager: Any, own_profile_id: Any = None) -> None:
    profile = tk.require("hr_profile", manager, label="manager HR profile")
    if own_profile_id is not None and str(profile["hr_profile_id"]) == str(own_profile_id):
        raise validation_error("A person cannot be their own manager.", field="manager")
    user = tk.get("user", profile["user_id"])
    if user is None or user.get("role") != "manager":
        raise validation_error("The manager's user account must have the role 'manager'.", field="manager", manager=manager)


def onboard_new_hr_profile(tk, **arguments: Any) -> dict[str, Any]:
    """Create the one HR profile of a user (profile number and tax id format are generated)."""
    user = tk.require("user", arguments.get("user_id"))
    if tk.first("hr_profile", {"user_id": user["user_id"]}) is not None:
        raise conflict("This user already has an HR profile.", fields=["user_id"])
    if arguments.get("national_tax_id") is not None:
        arguments["national_tax_id"] = _tax_id(user.get("org_id"), arguments["national_tax_id"])
    if arguments.get("manager") not in (None, ""):
        _check_manager(tk, arguments["manager"])
    result = tk.default(arguments)
    created = result["hr_profile"]
    if created.get("org_id") != user.get("org_id"):  # a profile lives in its user's organisation
        result["hr_profile"] = tk.out("hr_profile", tk.update("hr_profile", created["hr_profile_id"], {"org_id": user.get("org_id")}, touch=False))
    return result


def update_hr_profile(tk, **arguments: Any) -> dict[str, Any]:
    """Update a profile found by id, number or user id — or by personal e-mail when none of those is given."""
    identifiers = [name for name in ("hr_profile_id", "number", "user_id") if arguments.get(name) not in (None, "")]
    if not identifiers:
        email = arguments.pop("personal_email", None)
        if not email:
            raise validation_error("Identify the profile by hr_profile_id, number, user_id or personal_email.")
        profile = tk.first("hr_profile", {"personal_email": email})
        if profile is None:
            raise not_found("hr_profile", email)
        arguments["hr_profile_id"] = profile["hr_profile_id"]
        if len(arguments) == 1:
            raise validation_error("Give at least one field to change.")
    else:
        profile = tk.first("hr_profile", {name: arguments[name] for name in identifiers})
        if profile is None:
            raise not_found("hr_profile", {name: arguments[name] for name in identifiers})
    if arguments.get("national_tax_id") not in (None, ""):
        arguments["national_tax_id"] = _tax_id(profile.get("org_id"), arguments["national_tax_id"])
    if arguments.get("manager") not in (None, ""):
        _check_manager(tk, arguments["manager"], profile["hr_profile_id"])
    return tk.default(arguments)


def offboard_hr_profiles(tk, **filters: Any) -> dict[str, Any]:
    """Set today's date as the employment end of every matching profile that is still employed.

    Profiles that already ended are skipped, and so is the acting user's own profile.
    """
    today = tk.today()
    own = tk.principal_id()
    done = []
    for profile in tk.matching({"table": "hr_profile"}, filters):
        ended = profile.get("employment_end_date")
        if (ended and str(ended)[:10] <= str(today)[:10]) or str(profile.get("user_id")) == str(own):
            continue
        done.append(tk.out("hr_profile", tk.update("hr_profile", profile["hr_profile_id"], {"employment_end_date": today})))
    return {"offboarded": len(done), "hr_profiles": done}


# --------------------------------------------------------------------------- statistics
def avg_notifications_by_case(tk, case_ids: list[int] | None = None) -> dict[str, Any]:
    """Average number of notifications per HR case (all cases, or the ones listed)."""
    cases = tk.matching({"table": "hr_case"}, {"hr_case_id": case_ids} if case_ids else {})
    if not cases:
        return {"average": 0.0, "cases": 0, "notifications": 0}
    notifications = tk.count("notification", {"hr_case_id": [case["hr_case_id"] for case in cases]})
    return {"average": round(notifications / len(cases), 2), "cases": len(cases), "notifications": notifications}
