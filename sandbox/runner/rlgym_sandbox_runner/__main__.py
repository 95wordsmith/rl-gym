"""``python -m rlgym_sandbox_runner`` — start the runner service."""

from __future__ import annotations

import logging
import os

import uvicorn

from .app import create_app


def main() -> None:
    logging.basicConfig(level=os.environ.get("RLGYM_LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s %(message)s")
    uvicorn.run(create_app(), host=os.environ.get("RLGYM_SANDBOX_HOST", "0.0.0.0"), port=int(os.environ.get("RLGYM_SANDBOX_PORT", "8070")), log_level="info")  # noqa: S104


if __name__ == "__main__":
    main()
