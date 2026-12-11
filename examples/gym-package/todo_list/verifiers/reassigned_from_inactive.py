"""Example Python verifier.

Python verifiers are for checks that are awkward to express as SQL or a state diff. They run ONLY inside the
platform's sandbox (no network, read-only file system, time and memory limits) and receive:

    initial_db   read-only database as it was when the episode started
    final_db     read-only database as the agent left it
    trajectory   list of the episode's steps (tool calls with arguments and results)
    task         the task definition as a dict

Return ``rlgym_sdk.verifier_result(passed, expected=..., actual=..., explanation=...)``.
"""

from rlgym_sdk import verifier_result


def verify(initial_db, final_db, trajectory, task):
    """No unfinished task may still be assigned to someone who has left the team."""
    before = initial_db.scalar(
        "SELECT COUNT(*) FROM tasks t JOIN users u ON u.id = t.assignee_id WHERE u.active = 0 AND t.status != 'done'"
    )
    stranded = final_db.query(
        "SELECT t.id, u.name FROM tasks t JOIN users u ON u.id = t.assignee_id WHERE u.active = 0 AND t.status != 'done' ORDER BY t.id"
    )
    return verifier_result(
        not stranded,
        expected=0,
        actual=len(stranded),
        explanation=(
            f"All {before} unfinished task(s) of former team members were handed over."
            if not stranded
            else "Still assigned to former team members: " + ", ".join(f"{row['id']} ({row['name']})" for row in stranded)
        ),
    )
