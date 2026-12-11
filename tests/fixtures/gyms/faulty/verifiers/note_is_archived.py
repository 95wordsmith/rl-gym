"""Python verifier source (referenced as ``{"type": "python", "source": "note_is_archived.py"}``).

Python verifiers run only inside the sandbox, on read-only copies of the initial and final state.
"""

from rlgym_sdk import verifier_result

NOTE_ID = "N-008"


def verify(initial_db, final_db, trajectory, task):
    before = initial_db.one("SELECT status FROM notes WHERE id = :id", id=NOTE_ID)
    after = final_db.one("SELECT status FROM notes WHERE id = :id", id=NOTE_ID)
    actual = after["status"] if after else None
    return verifier_result(
        before is not None and actual == "archived",
        expected="archived",
        actual=actual,
        explanation=f"note {NOTE_ID} is {actual}",
    )
