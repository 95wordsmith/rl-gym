"""Container entrypoint: read one JSON-RPC request from stdin, write one JSON response to stdout.

    python -I -m rlgym_sandbox_harness < request.json > response.json

Before any package code runs, the process's stdout is pointed at stderr and the real stdout is kept on a
private descriptor, so ``print()`` in a tool cannot corrupt the response.
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any


def _respond(channel: Any, response: dict[str, Any]) -> None:
    channel.write(json.dumps(response, default=str).encode("utf-8"))
    channel.flush()


def main() -> int:
    channel = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    try:
        request = json.loads(sys.stdin.buffer.read())
        if not isinstance(request, dict):
            raise ValueError("the request must be a JSON object")
        from .ops import OPERATIONS

        operation = OPERATIONS.get(str(request.get("op")))
        if operation is None:
            response: dict[str, Any] = {"ok": False, "error": {"kind": "unknown_operation", "message": f"unknown operation {request.get('op')!r}"}}
        else:
            response = operation(request)
    except MemoryError:
        response = {"ok": False, "error": {"kind": "memory_limit", "message": "the sandbox ran out of memory"}}
    except BaseException as exc:  # noqa: BLE001 - always answer, whatever package code did (including SystemExit)
        response = {"ok": False, "error": {"kind": "harness_error", "message": f"{type(exc).__name__}: {exc}"[:4000]}}
    _respond(channel, response)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
