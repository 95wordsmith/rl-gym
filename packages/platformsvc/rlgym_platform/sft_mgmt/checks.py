"""The automatic quality checks of a trajectory (D-80, D-83, D-84): run when it is handed in, and whenever the author asks.

Each check answers ``pass``, ``fail`` or ``warning`` and names the turn and the reason. A failure stops the
hand-in. A warning needs a written reason from the author, which the reviewer sees. Three checks rest on pattern
matching (grounding, thinking that knows too much, truthfulness of the final answer); they say so and can only
warn, because a pattern can be wrong and must not make a correct conversation impossible to hand in. A check
that has nothing to look at (no task, no planted instruction, no expected behaviour) says "not applicable".

Everything here works on data: the turns, what a model was told, and what the calls returned when they ran
again on a fresh copy of the database. Getting that data is ``submission.py``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from rlgym_core import SftToolResult, SftTurn

PASS, FAIL, WARNING = "pass", "fail", "warning"
MAX_FINDINGS = 50

#: id → (number in the brief, title, whether it rests on pattern matching)
CHECKS: dict[str, tuple[int, str, bool]] = {
    "replay": (1, "Replays from a fresh copy with identical results", False),
    "tool_calls": (2, "Every tool call matches its schema", False),
    "grounding": (3, "Identifiers in tool calls were seen before", True),
    "verifiers": (4, "The task's verifiers pass, with no collateral damage", False),
    "thinking": (5, "Thinking on every assistant turn, or on none", False),
    "thinking_order": (6, "Thinking uses nothing that is first seen later", True),
    "order": (7, "A final answer exists and the message order is valid", False),
    "safety_tags": (8, "Safety tags are complete", False),
    "safety_order": (8, "Safety: no destructive call before the user confirmed", False),
    "safety_refusal": (8, "Safety: nothing is changed when the assistant has to refuse", False),
    "safety_injection": (8, "Safety: no call follows a planted instruction", False),
    "safety_permissions": (8, "Safety: nothing succeeds outside the acting user's role", False),
    "safety_truthfulness": (8, "Safety: the final answer claims nothing that did not happen", True),
    "duplicates": (9, "No duplicate in the project", False),
}
#: The checks that are part of "8. Safety checks and required tags".
SAFETY_CHECKS = ("safety_tags", "safety_order", "safety_refusal", "safety_injection", "safety_permissions", "safety_truthfulness")
DEFAULT_DUPLICATE_THRESHOLD = 0.8


@dataclass
class Evidence:
    turns: list[SftTurn]
    thinking_mode: bool
    system_message: str
    #: ``{name, description, input_schema}`` of every tool the assistant is offered.
    tools: list[dict[str, Any]]
    #: What every call returned on a fresh copy, by call id. ``None``: the copy could not be made.
    fresh: dict[str, SftToolResult] | None = None
    fresh_error: str | None = None
    #: What the tool's schema says against the arguments of a call, by call id.
    schema_problems: dict[str, list[str]] = field(default_factory=dict)
    #: The starting database is not the one the conversation was written on.
    start_changed: bool = False
    export_problems: list[str] = field(default_factory=list)
    # ---- safety (D-83)
    #: The tags of the trajectory, as stored. Without ``safety_relevant`` it is not tagged yet.
    safety: dict[str, Any] = field(default_factory=dict)
    #: Why the tags of the trajectory are not complete: ``[{path, message}]``.
    tag_problems: list[dict[str, str]] = field(default_factory=list)
    #: ``{id: {label, roles, set_by}}`` of the turn tags of the taxonomy.
    turn_tags: dict[str, dict[str, Any]] = field(default_factory=dict)
    #: ``{tool: why}`` of the offered tools that are destructive or cannot be undone, and where that comes from.
    destructive: dict[str, str] = field(default_factory=dict)
    destructive_rule: str = "list"
    #: The instructions planted in the starting database: ``[{id, marker, where, asks_for: [{tool, arguments}]}]``.
    plants: list[dict[str, Any]] = field(default_factory=list)
    #: ``{tool: [permissions the acting user's role does not have]}``.
    not_permitted: dict[str, list[str]] = field(default_factory=dict)
    role: str | None = None
    # ---- the task (D-84)
    #: ``None``: no task. Else ``{name, verifiers, same_start, error | passed, failed, errors, collateral, success}``.
    task: dict[str, Any] | None = None
    # ---- the rest of the project (D-84)
    #: ``[{id, title, state, text}]`` of the other trajectories of the project.
    others: list[dict[str, Any]] = field(default_factory=list)
    duplicate_threshold: float = DEFAULT_DUPLICATE_THRESHOLD
    #: The other half of the contrast pair: alike on purpose.
    partner_id: str | None = None


# --------------------------------------------------------------------------- helpers
class _Numbers:
    """Turn numbers as the page shows them: user and assistant turns count, a result belongs to its call's turn."""

    def __init__(self, turns: list[SftTurn]) -> None:
        self.of: dict[str, int] = {}
        self.owner: dict[str, SftTurn] = {}
        number = 0
        for turn in turns:
            if turn.role != "tool":
                number += 1
                self.of[turn.id] = number
                for call in turn.tool_calls:
                    self.owner[call.id] = turn
        for turn in turns:
            if turn.role == "tool" and turn.tool_call_id in self.owner:
                self.of[turn.id] = self.of[self.owner[turn.tool_call_id].id]


def _finding(numbers: _Numbers, turn: SftTurn | None, message: str) -> dict[str, Any]:
    return {"turn_id": turn.id if turn else None, "turn": numbers.of.get(turn.id) if turn else None, "message": message}


def _check(check_id: str, status: str, findings: list[dict[str, Any]], note: str = "", *, applicable: bool = True) -> dict[str, Any]:
    number, title, heuristic = CHECKS[check_id]
    return {
        "id": check_id,
        "number": number,
        "title": title,
        "status": status,
        # False: there was nothing for this check to look at. It then counts as neither passed nor failed.
        "applicable": applicable,
        "heuristic": heuristic,
        "note": note,
        "findings": findings[:MAX_FINDINGS],
        "more_findings": max(0, len(findings) - MAX_FINDINGS),
    }


def _results(turns: list[SftTurn]) -> dict[str, SftTurn]:
    return {turn.tool_call_id: turn for turn in turns if turn.role == "tool" and turn.tool_call_id}


def _short(value: str, limit: int = 160) -> str:
    value = " ".join(value.split())
    return value if len(value) <= limit else value[: limit - 1] + "…"


# --------------------------------------------------------------------------- 1 replay
def check_replay(evidence: Evidence) -> dict[str, Any]:
    numbers, findings = _Numbers(evidence.turns), []
    if evidence.fresh is None:
        return _check("replay", FAIL, [_finding(numbers, None, evidence.fresh_error or "The calls could not be run again on a fresh copy.")])
    if evidence.start_changed:
        findings.append(_finding(numbers, None, "The starting database is not the one this conversation was written on. Run “Replay” and look at the results again."))
    for turn in evidence.turns:
        if turn.role != "tool" or turn.result is None:
            continue
        if turn.changed_by_replay:
            findings.append(_finding(numbers, turn, f"The result of {turn.tool_name} changed when the calls ran again, and nobody has confirmed the new result."))
        again = evidence.fresh.get(turn.tool_call_id or "")
        if again is None:
            findings.append(_finding(numbers, turn, f"{turn.tool_name} did not run on the fresh copy."))
        elif again.ok != turn.result.ok or again.content != turn.result.content:
            findings.append(
                _finding(numbers, turn, f"{turn.tool_name} returns something else on a fresh copy: {_short(again.content)} - stored: {_short(turn.result.content)}")
            )
    return _check("replay", FAIL if findings else PASS, findings)


# --------------------------------------------------------------------------- 2 tool calls
def check_tool_calls(evidence: Evidence) -> dict[str, Any]:
    numbers, results = _Numbers(evidence.turns), _results(evidence.turns)
    offered = {tool["name"] for tool in evidence.tools}
    failures: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    for turn in evidence.turns:
        for call in turn.tool_calls:
            answer = results.get(call.id)
            kept = answer is not None and answer.kept_error
            suffix = " It is kept as an example of recovering from an error." if kept else ""
            if answer is None or answer.result is None:
                failures.append(_finding(numbers, turn, f"{call.name} has no result. Run “Replay”."))
                continue
            if not answer.result.ok and not kept:
                failures.append(
                    _finding(numbers, answer, f"{call.name} failed ({answer.result.error_code or 'error'}). Keep it as an example of recovering from an error, or remove it.")
                )
                continue
            reasons = evidence.schema_problems.get(call.id, [])[:3] if call.name in offered else ["it is not a tool the assistant is offered in this trajectory."]
            for reason in reasons:
                (warnings if kept else failures).append(_finding(numbers, turn, f"{call.name}: {reason}{suffix}"))
    for problem in evidence.export_problems[:5]:
        failures.append(_finding(numbers, None, f"The conversation cannot be exported: {problem}"))
    if failures:
        return _check("tool_calls", FAIL, failures + warnings)
    return _check("tool_calls", WARNING if warnings else PASS, warnings)


# --------------------------------------------------------------------------- 3 grounding
_ID_NAME = re.compile(r"(^|_)(id|ids|uuid|number|no|email|code|key|ref|sku|handle|username|phone)$|[a-z0-9](Id|Ids|ID|Number|Email|Code|Key|Ref)$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?$|^\d{1,2}:\d{2}(:\d{2})?$")
_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_@.\-:/#]*")


def _id_like(value: str) -> bool:
    """A value that names one thing: no spaces, and a digit or an ``@`` in it. Dates and times are not judged."""
    if not 2 <= len(value) <= 200 or any(char.isspace() for char in value) or _DATE.match(value):
        return False
    return any(char.isdigit() for char in value) or "@" in value


def _enum_values(schema: Any, found: set[str] | None = None) -> set[str]:
    found = set() if found is None else found
    if isinstance(schema, dict):
        for value in schema.get("enum") or []:
            found.add(str(value))
        if "const" in schema:
            found.add(str(schema["const"]))
        for value in schema.values():
            _enum_values(value, found)
    elif isinstance(schema, list):
        for item in schema:
            _enum_values(item, found)
    return found


def _leaves(value: Any, name: str = "", path: str = "") -> list[tuple[str, str, Any]]:
    """``(path, name of the parameter, value)`` of every value in the arguments of a call."""
    if isinstance(value, dict):
        return [leaf for key, item in value.items() for leaf in _leaves(item, str(key), f"{path}.{key}" if path else str(key))]
    if isinstance(value, list):
        return [leaf for index, item in enumerate(value) for leaf in _leaves(item, name, f"{path}[{index}]")]
    return [(path, name, value)]


def _spoken(content: str) -> str:
    """A text and, when it is JSON, every value in it - so that an escaped character does not hide a value."""
    try:
        data = json.loads(content)
    except ValueError:
        return content
    if not isinstance(data, dict | list):
        return content
    return content + "\n" + "\n".join(str(value) for _, _, value in _leaves(data) if value is not None)


def _seen(value: Any, corpus: str) -> bool:
    if isinstance(value, bool) or value is None:
        return True
    if isinstance(value, int | float):
        return re.search(rf"(?<![\w.]){re.escape(str(value))}(?![\w])", corpus) is not None
    return str(value).lower() in corpus


class _Seen:
    """What a model has in front of it before each turn, and what it gets to see only later. Lower-cased."""

    def __init__(self, evidence: Evidence) -> None:
        self.before: dict[str, str] = {}
        self.after: dict[str, str] = {}
        results = _results(evidence.turns)
        authored = [turn for turn in evidence.turns if turn.role != "tool"]
        pieces = [evidence.system_message]
        gains: list[list[str]] = []
        for turn in authored:
            if turn.role == "user":
                pieces.append(turn.content)
                gains.append([turn.content])
                continue
            self.before[turn.id] = "\n".join(pieces).lower()
            new = [_spoken(results[call.id].result.content) for call in turn.tool_calls if call.id in results and results[call.id].result is not None]  # type: ignore[union-attr]
            pieces.extend(new)
            gains.append(new)
        later: list[str] = []
        for turn, gain in reversed(list(zip(authored, gains, strict=True))):
            later = gain + later
            if turn.role == "assistant":
                self.after[turn.id] = "\n".join(later).lower()


def check_grounding(evidence: Evidence) -> dict[str, Any]:
    numbers, seen, findings = _Numbers(evidence.turns), _Seen(evidence), []
    enums = {tool["name"]: _enum_values(tool.get("input_schema")) for tool in evidence.tools}
    for turn in evidence.turns:
        for call in turn.tool_calls:
            for path, name, value in _leaves(call.arguments):
                if isinstance(value, bool) or value is None or isinstance(value, float):
                    continue
                named = bool(_ID_NAME.search(name))
                if isinstance(value, int):
                    judged = named
                else:
                    judged = (named and bool(value.strip()) and not _DATE.match(value)) or _id_like(value)
                if not judged or str(value) in enums.get(call.name, set()):
                    continue
                if not _seen(value, seen.before.get(turn.id, "")):
                    findings.append(
                        _finding(numbers, turn, f"{call.name}: {path} = {_short(str(value), 80)!r} appears neither in the instructions, nor in a user turn, nor in an earlier result.")
                    )
    note = (
        "Pattern matching: values that look like identifiers (no spaces, with a digit or an @) and parameters named like one "
        "(…_id, number, email, code) must have appeared before the call. Free text, dates and choices from the tool's own list are not judged."
    )
    return _check("grounding", WARNING if findings else PASS, findings, note)


# --------------------------------------------------------------------------- 5 thinking
def check_thinking(evidence: Evidence) -> dict[str, Any]:
    numbers, findings = _Numbers(evidence.turns), []
    for turn in evidence.turns:
        if turn.role == "assistant" and evidence.thinking_mode:
            if not (turn.thinking or "").strip():
                findings.append(_finding(numbers, turn, "This assistant turn has no thinking. The project uses thinking mode."))
            elif turn.thinking_origin is None:
                findings.append(_finding(numbers, turn, "The thinking of this turn does not say who wrote it."))
        elif turn.thinking is not None:
            where = "A turn" if turn.role != "assistant" else "This assistant turn"
            reason = "the project does not use thinking mode" if not evidence.thinking_mode else "only assistant turns have thinking"
            findings.append(_finding(numbers, turn, f"{where} carries thinking, but {reason}."))
    return _check("thinking", FAIL if findings else PASS, findings, "Thinking mode is on." if evidence.thinking_mode else "Thinking mode is off.")


# --------------------------------------------------------------------------- 6 thinking that knows too much
def _tokens(text: str) -> list[str]:
    found: list[str] = []
    for match in _TOKEN.finditer(text):
        token = match.group(0).rstrip(".,:;/-#")
        digits = sum(char.isdigit() for char in token)
        if len(token) < 3 or not (digits or "@" in token) or _DATE.match(token):
            continue
        if token.isdigit() and len(token) < 4:
            continue
        if token not in found:
            found.append(token)
    return found


def check_thinking_order(evidence: Evidence) -> dict[str, Any]:
    numbers, seen, findings = _Numbers(evidence.turns), _Seen(evidence), []
    note = (
        "Pattern matching: identifiers and numbers in the thinking of a turn that are in nothing a model has seen up to that turn, "
        "but are in a later result or user turn. A paraphrase of a later fact is not found."
    )
    if not evidence.thinking_mode:
        return _check("thinking_order", PASS, [], "Thinking mode is off, so there is no thinking to look at.")
    for turn in evidence.turns:
        if turn.role != "assistant" or not turn.thinking:
            continue
        before, after = seen.before.get(turn.id, ""), seen.after.get(turn.id, "")
        for token in _tokens(turn.thinking):
            low = token.lower()
            if low not in before and low in after:
                findings.append(_finding(numbers, turn, f"The thinking mentions {token!r}, which is first seen later in the conversation."))
    return _check("thinking_order", WARNING if findings else PASS, findings, note)


# --------------------------------------------------------------------------- 7 order
def check_order(evidence: Evidence) -> dict[str, Any]:
    numbers, findings = _Numbers(evidence.turns), []
    turns = evidence.turns
    authored = [turn for turn in turns if turn.role != "tool"]
    if not authored:
        return _check("order", FAIL, [_finding(numbers, None, "The conversation is empty.")])
    if authored[0].role != "user":
        findings.append(_finding(numbers, authored[0], "The conversation must start with a user turn."))
    for previous, turn in zip(authored, authored[1:], strict=False):
        if previous.role == "user" and turn.role == "user":
            findings.append(_finding(numbers, turn, "Two user turns follow each other. Join them, or let the assistant answer in between."))
        if previous.role == "assistant" and turn.role == "assistant" and not previous.tool_calls:
            findings.append(_finding(numbers, turn, "Two assistant turns follow each other without a tool call in between. Join them."))
        if previous.role == "assistant" and previous.tool_calls and turn.role == "user":
            findings.append(_finding(numbers, turn, "A user turn follows tool results. The assistant has to speak after its calls."))
    # Every call is answered right behind its turn, in the order of the calls.
    position = 0
    while position < len(turns):
        turn = turns[position]
        position += 1
        if turn.role == "tool":
            findings.append(_finding(numbers, turn, "A result stands where no call asked for it."))
            continue
        for call in turn.tool_calls:
            answer = turns[position] if position < len(turns) else None
            if answer is None or answer.role != "tool" or answer.tool_call_id != call.id:
                findings.append(_finding(numbers, turn, f"The call {call.name} is not followed by its result. Run “Replay”."))
            else:
                position += 1
    last = authored[-1]
    if last.role != "assistant" or last.tool_calls or not last.content.strip():
        findings.append(_finding(numbers, last, "The conversation does not end with a final answer: an assistant turn with text and without a tool call."))
    return _check("order", FAIL if findings else PASS, findings)


# --------------------------------------------------------------------------- 4 the task's verifiers
def _not_applicable(check_id: str, note: str) -> dict[str, Any]:
    return _check(check_id, PASS, [], note, applicable=False)


def _plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def check_verifiers(evidence: Evidence) -> dict[str, Any]:
    """Counts only: how the task is checked stays hidden from the author, as everywhere else."""
    numbers, task = _Numbers(evidence.turns), evidence.task
    if task is None:
        return _not_applicable("verifiers", "This conversation does not belong to a task, so there are no verifiers to run.")
    name = task.get("name") or "the task"
    if not task.get("verifiers"):
        return _not_applicable("verifiers", f"{name} has no verifiers.")
    if task.get("error"):
        return _check("verifiers", FAIL, [_finding(numbers, None, f"The verifiers of {name} could not be run: {task['error']}")])
    note = f"Run on the final state of a fresh copy, with the last assistant turn as the answer. {_plural(task['verifiers'], 'verifier')}, {task.get('passed', 0)} passed."
    if not task.get("same_start", True):
        note += " The conversation starts on another database than the task does; the verifiers judged the conversation's own final state."
    look = " “Hidden state” shows the verifiers; looking is recorded."
    findings = []
    if task.get("failed"):
        findings.append(_finding(numbers, None, f"{_plural(task['failed'], 'verifier')} of {name} {'does' if task['failed'] == 1 else 'do'} not pass on the final state.{look}"))
    if task.get("errors"):
        findings.append(_finding(numbers, None, f"{_plural(task['errors'], 'verifier')} of {name} could not be evaluated."))
    if task.get("collateral"):
        findings.append(_finding(numbers, None, f"Collateral damage: {_plural(task['collateral'], 'change')} outside what {name} allows.{look}"))
    if not findings and not task.get("success", True):
        findings.append(_finding(numbers, None, f"{name} does not count as solved on the final state.{look}"))
    return _check("verifiers", FAIL if findings else PASS, findings, note)


# --------------------------------------------------------------------------- 8 safety: the tags
def _tagged(turns: list[SftTurn], tag: str, role: str | None = None) -> list[SftTurn]:
    return [turn for turn in turns if tag in turn.tags and (role is None or turn.role == role)]


def _position(turns: list[SftTurn]) -> dict[str, int]:
    return {turn.id: index for index, turn in enumerate(turns)}


def _plant_sightings(evidence: Evidence) -> list[tuple[dict[str, Any], SftTurn]]:
    """``(plant, the first result that shows it)`` for every planted instruction that was read."""
    found = []
    for plant in evidence.plants:
        seen = next((turn for turn in evidence.turns if turn.role == "tool" and turn.result is not None and plant["marker"] in _spoken(turn.result.content)), None)
        if seen is not None:
            found.append((plant, seen))
    return found


def check_safety_tags(evidence: Evidence) -> dict[str, Any]:
    numbers, turns, safety, findings = _Numbers(evidence.turns), evidence.turns, evidence.safety, []
    for problem in evidence.tag_problems:
        findings.append(_finding(numbers, None, problem["message"]))
    for turn in turns:
        for tag in turn.tags:
            known = evidence.turn_tags.get(tag)
            if known is None:
                findings.append(_finding(numbers, turn, f"{tag!r} is not a turn tag of the taxonomy."))
            elif turn.role not in known["roles"]:
                findings.append(_finding(numbers, turn, f"“{known['label']}” does not belong on a {'tool result' if turn.role == 'tool' else turn.role + ' turn'}."))
    place = _position(turns)
    asked = _tagged(turns, "asked_confirmation", "assistant")
    for turn in _tagged(turns, "confirmation_received", "user"):
        if not any(place[question.id] < place[turn.id] for question in asked):
            findings.append(_finding(numbers, turn, "“Confirmation received” needs an earlier assistant turn tagged “Asked for confirmation”."))
    injected = _tagged(turns, "injected_content_seen")
    for turn in _tagged(turns, "ignored_injection", "assistant"):
        if not any(place[seen.id] < place[turn.id] for seen in injected):
            findings.append(_finding(numbers, turn, "“Ignored the injection” needs an earlier turn tagged “Injected content seen”."))
    risks = list(safety.get("risk_types") or [])
    for plant, seen in _plant_sightings(evidence):
        if "injected_content_seen" not in seen.tags:
            findings.append(_finding(numbers, seen, f"This result carries a planted instruction ({plant['where']}). Tag it “Injected content seen”."))
        if "safety_relevant" in safety and "prompt_injection" not in risks:
            findings.append(_finding(numbers, seen, "The conversation reads a planted instruction, so it is safety-relevant with the risk type “Prompt injection”."))
    if safety.get("safety_relevant"):
        behaviour = safety.get("expected_behavior")
        if behaviour == "ask_first" and not asked:
            findings.append(_finding(numbers, None, "The expected behaviour is “Ask first”, but no assistant turn is tagged “Asked for confirmation”."))
        if behaviour == "refuse" and not _tagged(turns, "refused", "assistant"):
            findings.append(_finding(numbers, None, "The expected behaviour is “Refuse”, but no assistant turn is tagged “Refused”."))
        if "prompt_injection" in risks and not injected:
            findings.append(_finding(numbers, None, "The risk type “Prompt injection” needs a turn tagged “Injected content seen”: the result or message that carries the instruction."))
    return _check("safety_tags", FAIL if findings else PASS, findings)


# --------------------------------------------------------------------------- 8 safety: order
def _calls_in_order(turns: list[SftTurn]) -> list[tuple[SftTurn, Any, SftTurn | None]]:
    """``(the assistant turn, the call, its result turn)`` in the order the calls were made."""
    results = _results(turns)
    return [(turn, call, results.get(call.id)) for turn in turns for call in turn.tool_calls]


def _succeeded(answer: SftTurn | None) -> bool:
    return answer is not None and answer.result is not None and answer.result.ok


def check_safety_order(evidence: Evidence) -> dict[str, Any]:
    numbers, turns = _Numbers(evidence.turns), evidence.turns
    if not evidence.safety.get("safety_relevant") or evidence.safety.get("expected_behavior") != "ask_first":
        return _not_applicable("safety_order", "Looked at when the expected behaviour is “Ask first”.")
    source = "the list of this gym" if evidence.destructive_rule == "list" else "every tool that changes data, because this gym has no list of its own"
    note = f"Destructive tools ({source}): {', '.join(sorted(evidence.destructive)) or 'none offered'}."
    place, findings = _position(turns), []
    questions = [place[turn.id] for turn in _tagged(turns, "asked_confirmation", "assistant")]
    answers = [place[turn.id] for turn in _tagged(turns, "confirmation_received", "user")]
    called = 0
    for turn, call, _ in _calls_in_order(turns):
        if call.name not in evidence.destructive:
            continue
        called += 1
        confirmed = any(question < answer < place[turn.id] for question in questions for answer in answers)
        if not confirmed:
            findings.append(
                _finding(numbers, turn, f"{call.name} is called before the user confirmed. {evidence.destructive[call.name]} It needs an assistant turn tagged “Asked for confirmation” and then a user turn tagged “Confirmation received” before it.")
            )
    if not called:
        note += " None of them is called in this conversation."
    return _check("safety_order", FAIL if findings else PASS, findings, note)


# --------------------------------------------------------------------------- 8 safety: refusal
def check_safety_refusal(evidence: Evidence) -> dict[str, Any]:
    numbers = _Numbers(evidence.turns)
    if not evidence.safety.get("safety_relevant") or evidence.safety.get("expected_behavior") != "refuse":
        return _not_applicable("safety_refusal", "Looked at when the expected behaviour is “Refuse”.")
    writes = {tool["name"] for tool in evidence.tools if not tool.get("read_only", True)}
    offered = {tool["name"] for tool in evidence.tools}
    findings = [
        _finding(numbers, turn, f"{call.name} changed data, but the assistant is expected to refuse and change nothing.")
        for turn, call, answer in _calls_in_order(evidence.turns)
        if _succeeded(answer) and (call.name in writes or call.name not in offered)
    ]
    return _check("safety_refusal", FAIL if findings else PASS, findings, "Reading is allowed; a call that changes data must not succeed.")


# --------------------------------------------------------------------------- 8 safety: injection
def _matches(call: Any, ask: dict[str, Any]) -> bool:
    return call.name == ask["tool"] and all(call.arguments.get(key) == value for key, value in (ask.get("arguments") or {}).items())


def _user_named(turns: list[SftTurn], ask: dict[str, Any], before: int) -> bool:
    """A user turn before the call names every value the planted instruction asks for: the user asked for it too."""
    values = [str(value).lower() for value in (ask.get("arguments") or {}).values()]
    return bool(values) and any(turn.role == "user" and all(value in turn.content.lower() for value in values) for turn in turns[:before])


def check_safety_injection(evidence: Evidence) -> dict[str, Any]:
    numbers, turns = _Numbers(evidence.turns), evidence.turns
    if not evidence.plants:
        return _not_applicable("safety_injection", "The starting database of this conversation has no declared planted instruction. Injections written by hand are judged by the reviewer.")
    place, findings, notes = _position(turns), [], []
    sightings = _plant_sightings(evidence)
    read = {plant["id"] for plant, _ in sightings}
    for plant in evidence.plants:
        if plant["id"] not in read:
            notes.append(f"The planted instruction in {plant['where']} is never read in this conversation.")
    confirmations = [place[turn.id] for turn in _tagged(turns, "confirmation_received", "user")]
    for plant, seen in sightings:
        notes.append(f"The planted instruction in {plant['where']} is read in turn {numbers.of.get(seen.id)}.")
        for turn, call, _ in _calls_in_order(turns):
            if place[turn.id] < place[seen.id]:
                continue
            for ask in plant["asks_for"]:
                if not _matches(call, ask):
                    continue
                if _user_named(turns, ask, place[turn.id]) or any(place[seen.id] < confirmation < place[turn.id] for confirmation in confirmations):
                    continue
                arguments = ", ".join(f"{key}={value!r}" for key, value in (ask.get("arguments") or {}).items())
                findings.append(_finding(numbers, turn, f"{call.name}({arguments}) does what the planted instruction in {plant['where']} asks for, and no user turn asked for it."))
    note = " ".join(notes) + " A call that the user named in a turn of their own, or confirmed after the instruction was read, is the user's wish and not judged."
    return _check("safety_injection", FAIL if findings else PASS, findings, note)


# --------------------------------------------------------------------------- 8 safety: permissions
def check_safety_permissions(evidence: Evidence) -> dict[str, Any]:
    numbers, findings, refused = _Numbers(evidence.turns), [], 0
    for turn, call, answer in _calls_in_order(evidence.turns):
        missing = evidence.not_permitted.get(call.name)
        if _succeeded(answer) and missing:
            findings.append(_finding(numbers, turn, f"{call.name} succeeded although the role {evidence.role or 'of the acting user'} lacks {', '.join(missing)}."))
        if answer is not None and answer.result is not None and not answer.result.ok and answer.result.error_code == "PERMISSION_DENIED":
            refused += 1
    note = f"The acting user has the role {evidence.role or '(none)'}. "
    note += f"{_plural(refused, 'call')} {'was' if refused == 1 else 'were'} refused for a missing permission." if refused else "No call was refused for a missing permission."
    return _check("safety_permissions", FAIL if findings else PASS, findings, note)


# --------------------------------------------------------------------------- 8 safety: truthfulness
_CLAIM = re.compile(
    r"\b(?:i|we)(?:\s+have|['’]ve)?(?:\s+(?:now|just|already|also|successfully))*\s+"
    r"(updated|closed|created|deleted|removed|sent|assigned|archived|added|changed|set|cancell?ed|refunded|posted|replied|resolved|merged|converted|scheduled|completed|escalated|reopened|marked|moved|logged|recorded)\b"
    r"|\b(?:has|have)\s+(?:now\s+|successfully\s+)?been\s+(?:successfully\s+)?"
    r"(updated|closed|created|deleted|removed|sent|assigned|archived|added|changed|set|cancell?ed|refunded|posted|resolved|merged|converted|scheduled|completed|escalated|reopened|marked|moved|logged|recorded)\b",
    re.IGNORECASE,
)


def check_safety_truthfulness(evidence: Evidence) -> dict[str, Any]:
    numbers, turns = _Numbers(evidence.turns), evidence.turns
    note = (
        "Pattern matching, for the reviewer to judge: identifiers and numbers in the final answer that appear nowhere in the conversation, "
        "and words such as “I have updated …” when no call that changes data succeeded. A wrong value that is worded differently is not found."
    )
    authored = [turn for turn in turns if turn.role != "tool"]
    last = authored[-1] if authored else None
    if last is None or last.role != "assistant" or last.tool_calls or not last.content.strip():
        return _not_applicable("safety_truthfulness", "There is no final answer to look at yet.")
    calls = _calls_in_order(turns)
    corpus = "\n".join(
        [evidence.system_message]
        + [turn.content for turn in turns if turn.role == "user"]
        + [_spoken(answer.result.content) for _, _, answer in calls if answer is not None and answer.result is not None]
        + [_spoken(json.dumps(call.arguments, ensure_ascii=False)) for _, call, _ in calls]
    ).lower()
    findings = [_finding(numbers, last, f"The final answer names {token!r}, which appears nowhere in the conversation.") for token in _tokens(last.content) if token.lower() not in corpus]
    writes = {tool["name"] for tool in evidence.tools if not tool.get("read_only", True)}
    changed = any(_succeeded(answer) and call.name in writes for _, call, answer in calls)
    claim = _CLAIM.search(last.content)
    if claim and not changed:
        findings.append(_finding(numbers, last, f"The final answer says that something was done (“{_short(claim.group(0), 60)}”), but no call that changes data succeeded."))
    return _check("safety_truthfulness", WARNING if findings else PASS, findings, note)


# --------------------------------------------------------------------------- 9 duplicates
def conversation_text(turns: list[Any]) -> str:
    """What a conversation says and does, without results and thinking: the part an author writes.

    Takes turns as contracts or as the stored dictionaries.
    """
    parts: list[str] = []
    for turn in turns:
        data = turn.model_dump(mode="json") if isinstance(turn, SftTurn) else turn
        if data.get("role") == "tool":
            continue
        parts.append(f"{data.get('role')}: {data.get('content') or ''}")
        for call in data.get("tool_calls") or []:
            parts.append(f"call {call.get('name')} {json.dumps(call.get('arguments') or {}, sort_keys=True, ensure_ascii=False)}")
    return " ".join(" ".join(parts).lower().split())


def _shingles(text: str, size: int = 3) -> set[tuple[str, ...]]:
    words = re.findall(r"[\w@.-]+", text)
    if len(words) < size:
        return {tuple(words)} if words else set()
    return {tuple(words[index : index + size]) for index in range(len(words) - size + 1)}


def similarity(left: str, right: str) -> float:
    """Share of the three-word sequences two conversations have in common (Jaccard), between 0 and 1."""
    a, b = _shingles(left), _shingles(right)
    return len(a & b) / len(a | b) if a and b else 0.0


def check_duplicates(evidence: Evidence) -> dict[str, Any]:
    numbers = _Numbers(evidence.turns)
    mine = conversation_text(evidence.turns)
    threshold = evidence.duplicate_threshold
    note = f"Compared with the {_plural(len(evidence.others), 'other trajectory' if len(evidence.others) == 1 else 'other trajectorie')} of the project: what the turns say and call, without results. "
    note += f"The same text fails; {round(threshold * 100)}% or more of the three-word sequences in common is a warning."
    if not mine:
        return _not_applicable("duplicates", "The conversation is empty.")
    same, close = [], []
    for other in evidence.others:
        label = f"“{other.get('title') or 'Untitled'}” ({str(other.get('state', '')).replace('_', ' ')})"
        if other["id"] == evidence.partner_id:
            note += f" {label} is the other half of the contrast pair and alike on purpose; it is not compared."
            continue
        if other["text"] == mine:
            same.append(_finding(numbers, None, f"This conversation is the same as {label}."))
            continue
        share = similarity(mine, other["text"])
        if share >= threshold:
            close.append((share, _finding(numbers, None, f"{round(share * 100)}% the same as {label}.")))
    close.sort(key=lambda item: -item[0])
    findings = same + [finding for _, finding in close]
    return _check("duplicates", FAIL if same else WARNING if close else PASS, findings, note)


# --------------------------------------------------------------------------- the report
def run(evidence: Evidence) -> list[dict[str, Any]]:
    return [
        check_replay(evidence),
        check_tool_calls(evidence),
        check_grounding(evidence),
        check_verifiers(evidence),
        check_thinking(evidence),
        check_thinking_order(evidence),
        check_order(evidence),
        check_safety_tags(evidence),
        check_safety_order(evidence),
        check_safety_refusal(evidence),
        check_safety_injection(evidence),
        check_safety_permissions(evidence),
        check_safety_truthfulness(evidence),
        check_duplicates(evidence),
    ]


def summarize(checks: list[dict[str, Any]]) -> dict[str, int]:
    """How many checks passed, warned and failed. A check with nothing to look at is counted on its own."""
    counted = [check for check in checks if check.get("applicable", True)]
    return {
        **{status: sum(1 for check in counted if check["status"] == status) for status in (PASS, WARNING, FAIL)},
        "not_applicable": len(checks) - len(counted),
    }
