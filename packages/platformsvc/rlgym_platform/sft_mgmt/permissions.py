"""Who may do what with training data (D-85).

The roles of the platform are a ladder: viewer < researcher < admin. The two roles added for training data do
not fit on it: an annotator must see *less* than a viewer, who can open every database. So training data has
named permissions, and the ladder stays what it is for everything else.
"""

from __future__ import annotations

#: Read projects, guidelines and the conversations one may see.
READ = "sft.read"
#: Write trajectories of one's own and hand them in.
WRITE = "sft.write"
#: Review what others handed in. A researcher holds it only in projects in solo mode (``review.problem``).
REVIEW = "sft.review"
#: Create and change projects, add adversarial seed databases, delete trajectories.
MANAGE = "sft.manage"
#: Read what is known about the whole body of work: the review dashboard, datasets and coverage.
DATA = "sft.data"

GRANTS: dict[str, frozenset[str]] = {
    "annotator": frozenset({READ, WRITE}),
    "reviewer": frozenset({READ, WRITE, REVIEW, DATA}),
    "viewer": frozenset({READ, DATA}),
    "researcher": frozenset({READ, WRITE, REVIEW, MANAGE, DATA}),
    "admin": frozenset({READ, WRITE, REVIEW, MANAGE, DATA}),
}

_REFUSALS = {
    READ: "This needs an account that may read training data.",
    WRITE: "Writing trajectories needs the annotator, reviewer, researcher or admin role.",
    REVIEW: "Reviewing needs the reviewer or admin role (a researcher may review in a project in solo mode).",
    MANAGE: "This action requires the researcher role.",
    DATA: "This is not open to annotators.",
}


def allows(role: str, permission: str) -> bool:
    return permission in GRANTS.get(role, frozenset())


def held_by(role: str) -> list[str]:
    return sorted(GRANTS.get(role, frozenset()))


def refusal(permission: str) -> str:
    return _REFUSALS.get(permission, "You are not allowed to do this.")


def sees_only_own(role: str) -> bool:
    """An annotator sees the conversations they wrote themselves, and nobody else's."""
    return not allows(role, DATA) and not allows(role, REVIEW)
