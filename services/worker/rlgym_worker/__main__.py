"""``python -m rlgym_worker`` — start one worker process."""

from __future__ import annotations

from arq.worker import run_worker

from .main import WorkerSettings


def main() -> None:
    run_worker(WorkerSettings)


if __name__ == "__main__":
    main()
