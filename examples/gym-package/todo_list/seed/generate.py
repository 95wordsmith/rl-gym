"""Deterministic seed for the example gym.

The platform calls ``seed(db, rng, initial_time)`` once per package version to build the immutable template
database. Use only ``rng`` for randomness and ``initial_time`` for dates, so every build is identical.

Layout: a few hand-written *fixtures* that the oracle tasks rely on (including deliberate look-alikes),
plus generated bulk so that an agent has to search instead of guessing.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from rlgym_sdk import to_iso

SEED = 20260302

# (id, name, email, role, active) — note the two near-identical names: a deliberate distractor.
USERS = [
    ("user_ana", "Ana Lima", "ana.lima@northwind.example", "member", 1),
    ("user_ben", "Ben Okoro", "ben.okoro@northwind.example", "member", 1),
    ("user_sam_rivera", "Sam Rivera", "sam.rivera@northwind.example", "member", 1),
    ("user_sam_riviera", "Sam Riviera", "sam.riviera@northwind.example", "member", 1),
    ("user_ivy", "Ivy Chen", "ivy.chen@northwind.example", "admin", 1),
    ("user_omar", "Omar Haddad", "omar.haddad@northwind.example", "member", 1),
    ("user_lea", "Lea Novak", "lea.novak@northwind.example", "viewer", 1),
    ("user_tom", "Tom Becker", "tom.becker@northwind.example", "member", 0),  # left the team
]

# (id, name, description, owner, archived)
LISTS = [
    ("list_launch", "Website Launch", "Everything needed to ship the new marketing site.", "user_ivy", 0),
    ("list_ops", "Office Operations", "Recurring chores and supplies.", "user_ben", 0),
    ("list_hiring", "Hiring", "Interview loops and onboarding steps.", "user_ivy", 0),
    ("list_support", "Customer Follow-ups", "Promises made to customers that need a reply.", "user_ana", 0),
    ("list_2025", "2025 Retrospective", "Closed out. Kept for reference.", "user_ivy", 1),
]

# Fixtures used by the oracle tasks. (id, list, title, status, priority, assignee, due in days, notes)
FIXTURES = [
    ("TD-101", "list_launch", "Write the launch announcement", "open", "high", "user_ana", 2, "Draft is in the shared folder."),
    ("TD-102", "list_launch", "Write the launch announcement for partners", "open", "normal", "user_ben", 5, "Separate, shorter version."),
    ("TD-103", "list_launch", "Fix broken links on the pricing page", "in_progress", "high", "user_omar", 1, ""),
    ("TD-104", "list_ops", "Renew the domain certificate", "open", "high", "user_tom", -1, "Tom started this before he left."),
    ("TD-105", "list_ops", "Order printer toner", "open", "low", None, 7, ""),
    ("TD-106", "list_support", "Call back Harbor Foods about their invoice", "open", "normal", "user_sam_rivera", 0, "They asked for a call before Friday."),
    ("TD-107", "list_support", "Call back Harbor Freight about delivery", "open", "normal", "user_sam_riviera", 0, "Different customer, similar name."),
    ("TD-108", "list_2025", "Archive the 2025 planning documents", "done", "low", "user_ivy", -40, ""),
]

VERBS = ["Review", "Draft", "Update", "Schedule", "Prepare", "Send", "Check", "Clean up", "Collect", "Confirm"]
OBJECTS = [
    "the onboarding checklist", "the vendor contract", "the quarterly numbers", "the meeting notes", "the travel booking",
    "the newsletter", "the interview feedback", "the support macros", "the analytics dashboard", "the office seating plan",
    "the expense report", "the release notes", "the brand guidelines", "the backup schedule", "the customer survey",
]


def seed(db, rng, initial_time: datetime) -> None:
    def at(days: float) -> str:
        return to_iso(initial_time + timedelta(days=days))

    def due(days: int | None) -> str | None:
        return None if days is None else (initial_time + timedelta(days=days)).date().isoformat()

    db.insert_many("users", [dict(zip(("id", "name", "email", "role", "active"), row)) for row in USERS])
    db.insert_many(
        "lists",
        [{"id": i, "name": n, "description": d, "owner_id": o, "archived": a, "created_at": at(-120 + index)} for index, (i, n, d, o, a) in enumerate(LISTS)],
    )

    tasks: list[dict] = []
    events: list[dict] = []

    def add_task(task_id, list_id, title, status, priority, assignee, due_days, notes, created_days):
        created = at(created_days)
        completed = at(created_days / 2) if status == "done" else None
        tasks.append(
            {
                "id": task_id, "list_id": list_id, "title": title, "notes": notes, "status": status, "priority": priority,
                "assignee_id": assignee, "due_date": due(due_days), "created_by": "user_ivy", "created_at": created,
                "updated_at": completed or created, "completed_at": completed,
            }
        )
        events.append({"id": len(events) + 1, "task_id": task_id, "actor_id": "user_ivy", "event_type": "created", "old_value": None, "new_value": title, "created_at": created})
        if status != "open":
            events.append({"id": len(events) + 1, "task_id": task_id, "actor_id": assignee or "user_ivy", "event_type": "status_changed", "old_value": "open", "new_value": status, "created_at": completed or created})

    for index, (task_id, list_id, title, status, priority, assignee, due_days, notes) in enumerate(FIXTURES):
        add_task(task_id, list_id, title, status, priority, assignee, due_days, notes, -20 + index)

    active_members = [user[0] for user in USERS if user[4] == 1 and user[3] != "viewer"]
    open_lists = [row[0] for row in LISTS if row[4] == 0]
    for number in range(109, 259):  # 150 generated tasks
        archived = rng.random() < 0.12
        status = "done" if archived else rng.choices(["open", "in_progress", "done"], weights=[5, 2, 4])[0]
        add_task(
            f"TD-{number}",
            "list_2025" if archived else rng.choice(open_lists),
            f"{rng.choice(VERBS)} {rng.choice(OBJECTS)}",
            status,
            rng.choices(["low", "normal", "high"], weights=[3, 5, 2])[0],
            rng.choice(active_members) if rng.random() < 0.8 else None,
            None if rng.random() < 0.3 else rng.randint(-10, 30),
            "",
            -rng.randint(1, 90),
        )

    db.insert_many("tasks", tasks)
    db.insert_many("task_events", events)
