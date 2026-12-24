"""Record the data the Vercel demo replays.

Runs locally against the real platform packages (no AI model is ever loaded) and writes everything the demo
needs to ``demo/public/data``:

* every gym's seed database (gzipped SQLite, opened in the browser with sql.js),
* every gym's tools with their schemas and a few recorded calls per tool (real results and row-level diffs),
* the gym's tool-test report (the real data-driven tool tests, run here),
* every ready-made task with its reference solution replayed through the real environment and scored by the
  real evaluator,
* the scripted chat sessions in ``chat_scripts.py``: the assistant text is scripted, every tool call is real.

    uv run python demo/scripts/record_demo_data.py            # everything
    uv run python demo/scripts/record_demo_data.py helpdesk   # one gym
"""

from __future__ import annotations

import gzip
import json
import re
import shutil
import sqlite3
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from rlgym_agent.prompts import episode_config_for
from rlgym_core import EpisodeConfig, Limits
from rlgym_envruntime.diff import is_internal
from rlgym_envruntime.environment import principal_summary
from rlgym_envruntime.manager import EnvManager
from rlgym_envruntime.package import GymPackage
from rlgym_envruntime.registry import GymRegistry
from rlgym_envruntime.testing import resolve_lookups, run_tool_suite
from rlgym_evaluation import make_task_evaluator

sys.path.insert(0, str(Path(__file__).parent))
from chat_scripts import CHATS  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "demo" / "public" / "data"

BUILT_IN = ["helpdesk", "crm", "ecommerce", "projects", "messaging"]
IMPORTED = ["itsm", "hr", "freshdesk", "jibble", "doordash", "paypal", "workday"]
SAMPLES_PER_TOOL = 3
MAX_JSON_CHARS = 12_000


def dump(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str), encoding="utf-8")


def clip(value: Any) -> Any:
    """Keep recorded tool results small enough for the browser."""
    text = json.dumps(value, ensure_ascii=False, default=str)
    if len(text) <= MAX_JSON_CHARS:
        return value
    if isinstance(value, dict) and isinstance(value.get("data"), dict):
        data = dict(value["data"])
        for key, item in list(data.items()):
            if isinstance(item, list) and len(item) > 5:
                data[key] = item[:5]
                data[f"_{key}_clipped"] = f"{len(item) - 5} more item(s) not shown in the demo"
        clipped = {**value, "data": data}
        if len(json.dumps(clipped, ensure_ascii=False, default=str)) <= MAX_JSON_CHARS * 2:
            return clipped
    return {"_clipped": True, "preview": text[:MAX_JSON_CHARS]}


def diff_dict(env: Any) -> dict[str, Any]:
    d = env.diff(max_rows=200).model_dump(mode="json")
    return {"changes": d["changes"], "summary": d["summary"], "truncated": d["truncated"]}


def step_changes(previous: dict[tuple[str, str], Any], cumulative: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict]:
    """The changes of one step: cumulative entries that differ from the previous cumulative diff."""
    current = {(c["table"], json.dumps(c["pk"], default=str)): c for c in cumulative}
    new = [c for key, c in current.items() if previous.get(key) != c]
    return new, current


_REF = re.compile(r"\$\{steps\.(\d+)\.([^}]+)\}")


def _walk(value: Any, path: str) -> Any:
    for part in path.split("."):
        value = value[int(part)] if isinstance(value, list) else value[part]
    return value


def resolve_refs(value: Any, wires: list[Any]) -> Any:
    """``${steps.N.data.x}`` in a reference solution: a value from the result of step N."""
    if isinstance(value, dict):
        return {k: resolve_refs(v, wires) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve_refs(v, wires) for v in value]
    if isinstance(value, str):
        whole = _REF.fullmatch(value)
        if whole:
            return _walk(wires[int(whole.group(1))], whole.group(2))
        return _REF.sub(lambda m: str(_walk(wires[int(m.group(1))], m.group(2))), value)
    return value


class Recorder:
    def __init__(self, gym_id: str, data_dir: Path) -> None:
        self.package = GymPackage.load(ROOT / "packages" / "gyms" / gym_id, trusted=True)
        self.registry = GymRegistry(None, None)
        self.registry.add(self.package)
        self.manager = EnvManager(data_dir, self.registry)
        self.gym_id = gym_id

    def env(self, evaluator: Any = None) -> Any:
        return self.manager.create(self.gym_id, evaluator=evaluator)

    def discard(self, env: Any) -> None:
        try:
            env.close()
        finally:
            self.manager.delete(env.instance_id)

    # ------------------------------------------------------------------ database
    def task_seed(self) -> str | None:
        for task in self.package.oracle_tasks():
            if task.initial_state.type == "seed_database":
                return task.initial_state.seed_id
        return None

    def ship_database(self) -> dict[str, Any]:
        seed_id = self.task_seed()
        template = self.manager.rebuild_template(self.package, seed_id)
        work = Path(tempfile.mkdtemp()) / "db.sqlite"
        shutil.copy(template, work)
        con = sqlite3.connect(work)
        con.execute("VACUUM")
        tables = []
        for (name,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
            if name.startswith("sqlite_"):
                continue
            count = con.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
            tables.append({"name": name, "rows": count, "internal": is_internal(name)})
        con.close()
        raw = work.read_bytes()
        target = OUT / "db" / f"{self.gym_id}.sqlite.gz"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(gzip.compress(raw, 9))
        return {"seed_id": seed_id or "default", "bytes": len(raw), "gz_bytes": target.stat().st_size, "tables": tables}

    # ------------------------------------------------------------------ tools
    def tools(self) -> list[dict[str, Any]]:
        out = []
        for tool in self.package.tools_file.tools:
            out.append(
                {
                    "name": tool.name,
                    "description": tool.description,
                    "input_schema": tool.input_schema,
                    "read_only": tool.read_only,
                    "paginated": tool.paginated,
                    "permissions": tool.permissions,
                }
            )
        return out

    def samples(self) -> dict[str, list[dict[str, Any]]]:
        by_tool: dict[str, list[dict[str, Any]]] = {}
        for case in self.package.tool_cases():
            if case.get("setup") or case.get("principal") or case.get("policy") or case.get("seed"):
                continue
            by_tool.setdefault(case["tool"], []).append(case)
        out: dict[str, list[dict[str, Any]]] = {}
        for tool, cases in by_tool.items():
            ok = [c for c in cases if (c.get("expect") or {}).get("ok", True)]
            errors = [c for c in cases if not (c.get("expect") or {}).get("ok", True)]
            chosen = ok[: SAMPLES_PER_TOOL - (1 if errors else 0)] + errors[:1]
            for case in chosen:
                env = self.env()
                try:
                    env.reset(seed=0, episode_config=EpisodeConfig(limits=Limits(max_steps=100, max_tool_calls=100), enforce_step_limit=False))
                    arguments = resolve_lookups(case.get("arguments") or {}, env)
                    result = env.step({"tool_name": tool, "arguments": arguments})
                    wire = result.observation.data or {}
                    out.setdefault(tool, []).append(
                        {
                            "id": case["id"],
                            "description": case.get("description") or "",
                            "arguments": arguments,
                            "ok": bool(wire.get("ok")),
                            "result": clip(wire),
                            "diff": diff_dict(env),
                        }
                    )
                except Exception as exc:  # a look-up without a row: leave the case out
                    print(f"    sample {case['id']} skipped: {exc}", file=sys.stderr)
                finally:
                    self.discard(env)
        return out

    def tool_tests(self) -> dict[str, Any]:
        report = run_tool_suite(self.package, lambda: self.env(), cleanup=self.discard)
        per_tool: dict[str, dict[str, int]] = {}
        for r in report.results:
            entry = per_tool.setdefault(r.tool, {"passed": 0, "failed": 0, "skipped": 0})
            entry["skipped" if r.skipped else "passed" if r.passed else "failed"] += 1
        return {
            "total": len(report.results),
            "passed": report.passed,
            "failed": report.failed,
            "skipped": report.skipped,
            "duration_ms": round(report.duration_ms),
            "per_tool": per_tool,
            "cases": [
                {"id": r.case_id, "tool": r.tool, "passed": r.passed, "skipped": r.skipped, "outcome": r.outcome, "ms": round(r.duration_ms, 1)}
                for r in report.results
            ],
        }

    # ------------------------------------------------------------------ episodes
    def replay(self, task: Any, script: list[dict[str, Any]], final_answer: str) -> dict[str, Any]:
        """Replay tool calls through the real environment; the task's verifiers score the final state."""
        env = self.env(evaluator=make_task_evaluator(task))
        try:
            obs = env.reset(seed=task.episode.seed, initial_state=task.initial_state, episode_config=episode_config_for(task))
            steps = []
            previous: dict = {}
            wires: list[Any] = []
            for call in script:
                started = time.perf_counter()
                arguments = resolve_refs(call.get("arguments") or {}, wires)
                result = env.step({"tool_name": call["tool_name"], "arguments": arguments})
                ms = (time.perf_counter() - started) * 1000
                wire = result.observation.data or {}
                wires.append(wire)
                changes, previous = step_changes(previous, env.diff(max_rows=200).model_dump(mode="json")["changes"])
                steps.append(
                    {
                        "tool_name": call["tool_name"],
                        "arguments": arguments,
                        "ok": bool(wire.get("ok")),
                        "result": clip(wire),
                        "changes": changes,
                        "duration_ms": round(ms, 1),
                        **({"say": call["say"]} if call.get("say") else {}),
                    }
                )
            final_diff = diff_dict(env)
            done = env.step({"type": "final_answer", "content": final_answer})
            evaluation = done.info.evaluation if done.info else None
            principal = principal_summary(env.principal)
            return {
                "initial_observation": obs.text,
                "principal": principal,
                "steps": steps,
                "final_answer": final_answer,
                "diff": final_diff,
                "evaluation": evaluation,
            }
        finally:
            self.discard(env)

    def tasks(self) -> list[dict[str, Any]]:
        out = []
        for path, task in zip(self.package.oracle_task_files(), self.package.oracle_tasks(), strict=True):
            raw = json.loads(path.read_text(encoding="utf-8"))
            record = self.replay(task, raw.get("oracle_solution") or [], "Done: the request was carried out as asked.")
            task_id = f"{self.gym_id}.{path.stem}"
            dump(OUT / "tasks" / f"{task_id}.json", {"id": task_id, "file": path.stem, "definition": raw, "oracle_run": record})
            ev = record["evaluation"] or {}
            print(f"    task {path.stem}: success={ev.get('success')} reward={ev.get('reward')}")
            out.append(
                {
                    "id": task_id,
                    "gym_id": self.gym_id,
                    "name": raw["name"],
                    "description": raw.get("description", ""),
                    "difficulty": raw.get("difficulty"),
                    "category": raw.get("category"),
                    "tags": raw.get("tags", []),
                    "user_prompt": raw["user_prompt"],
                    "verifiers": len(raw.get("verifiers", [])),
                    "verifier_types": sorted({v["type"] for v in raw.get("verifiers", [])}),
                    "solution_steps": len(raw.get("oracle_solution") or []),
                    "validated": bool(ev.get("success")),
                }
            )
        return out


def record_gym(gym_id: str, data_dir: Path) -> dict[str, Any]:
    started = time.time()
    rec = Recorder(gym_id, data_dir)
    m = rec.package.manifest
    print(f"[{gym_id}] database…")
    database = rec.ship_database()
    print(f"[{gym_id}] tool samples…")
    samples = rec.samples()
    print(f"[{gym_id}] tool tests…")
    tests = rec.tool_tests()
    print(f"[{gym_id}] {tests['passed']}/{tests['total']} tool tests passed; tasks…")
    tasks = rec.tasks()
    env_cfg = m.environment
    detail = {
        "id": gym_id,
        "name": m.name,
        "version": m.version,
        "description": m.description,
        "domain": m.domain,
        "author": m.author,
        "kind": "built-in" if gym_id in BUILT_IN else "imported",
        "initial_time": env_cfg.initial_time.isoformat().replace("+00:00", "Z") if env_cfg and env_cfg.initial_time else None,
        "acting_principal": env_cfg.acting_principal.model_dump(mode="json") if env_cfg and env_cfg.acting_principal else None,
        "roles": (env_cfg.roles if env_cfg else None) or {},
        "instructions": rec.package.instructions,
        "system_message": rec.package.system_message,
        "readme": rec.package.readme,
        "database": database,
        "tools": rec.tools(),
        "samples": samples,
        "tool_tests": tests,
        "tasks": tasks,
    }
    dump(OUT / "gyms" / f"{gym_id}.json", detail)
    print(f"[{gym_id}] done in {time.time() - started:.1f}s")
    return {
        "id": gym_id,
        "name": m.name,
        "version": m.version,
        "description": m.description,
        "domain": m.domain,
        "kind": detail["kind"],
        "tools": len(detail["tools"]),
        "tables": len([t for t in database["tables"] if not t["internal"]]),
        "rows": sum(t["rows"] for t in database["tables"] if not t["internal"]),
        "tasks": len(tasks),
        "tool_tests": tests["total"],
        "tool_tests_passed": tests["passed"],
        "db_gz_bytes": database["gz_bytes"],
    }


def record_chats(data_dir: Path, only: set[str]) -> None:
    from rlgym_core import TaskDefinition

    index = []
    for chat in CHATS:
        if only and chat["gym_id"] not in only:
            continue
        rec = Recorder(chat["gym_id"], data_dir)
        turns = []
        # One episode for the whole session: follow-up messages see the changes of earlier ones.
        all_calls = [dict(c, _turn=i) for i, turn in enumerate(chat["turns"]) for c in turn["calls"]]
        task = TaskDefinition.model_validate(
            {
                "name": chat["title"],
                "gym": {"id": chat["gym_id"]},
                "user_prompt": chat["turns"][0]["user"],
                "initial_state": chat.get("initial_state") or {"type": "gym_default"},
                "limits": {"max_steps": 60, "max_tool_calls": 60},
                "tool_policy": {"allow_writes": True},
                "verifiers": [{"id": "noop", "type": "sql", "query": "SELECT 1 AS n", "expect": {"values": {"n": 1}}}],
            }
        )
        record = rec.replay(task, all_calls, chat["turns"][-1]["answer"])
        failed = [s for s in record["steps"] if not s["ok"]]
        for i, turn in enumerate(chat["turns"]):
            turns.append(
                {
                    "user": turn["user"],
                    "thinking": turn.get("thinking", ""),
                    "answer": turn["answer"],
                    "steps": [s for s, c in zip(record["steps"], all_calls, strict=True) if c["_turn"] == i],
                }
            )
        dump(
            OUT / "chats" / f"{chat['id']}.json",
            {
                "id": chat["id"],
                "title": chat["title"],
                "gym_id": chat["gym_id"],
                "model": chat.get("model", "Scripted demo model"),
                "principal": record["principal"],
                "turns": turns,
                "diff": record["diff"],
            },
        )
        index.append({"id": chat["id"], "title": chat["title"], "gym_id": chat["gym_id"], "first_message": chat["turns"][0]["user"], "turns": len(turns), "tool_calls": len(all_calls)})
        print(f"  chat {chat['id']}: {len(all_calls)} calls, {len(failed)} returned an error" + (f" ({[s['tool_name'] for s in failed]})" if failed else ""))
    if not only:
        dump(OUT / "chats.json", index)


def main() -> None:
    only = set(sys.argv[1:])
    OUT.mkdir(parents=True, exist_ok=True)
    data_dir = Path(tempfile.mkdtemp(prefix="rlgym-demo-"))
    try:
        catalog_path = OUT / "catalog.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8")) if catalog_path.exists() else {"gyms": []}
        gyms = {g["id"]: g for g in catalog["gyms"]}
        for gym_id in BUILT_IN + IMPORTED:
            if only and gym_id not in only:
                continue
            gyms[gym_id] = record_gym(gym_id, data_dir)
        ordered = [gyms[g] for g in BUILT_IN + IMPORTED if g in gyms]
        task_index = []
        for g in ordered:
            detail = json.loads((OUT / "gyms" / f"{g['id']}.json").read_text(encoding="utf-8"))
            task_index.extend(detail["tasks"])
        dump(
            catalog_path,
            {
                "recorded_at": time.strftime("%Y-%m-%d"),
                "gyms": ordered,
                "totals": {
                    "gyms": len(ordered),
                    "tools": sum(g["tools"] for g in ordered),
                    "tables": sum(g["tables"] for g in ordered),
                    "rows": sum(g["rows"] for g in ordered),
                    "tasks": sum(g["tasks"] for g in ordered),
                    "tool_tests": sum(g["tool_tests"] for g in ordered),
                },
            },
        )
        dump(OUT / "tasks.json", task_index)
        print("chats…")
        record_chats(data_dir, only)
    finally:
        shutil.rmtree(data_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
