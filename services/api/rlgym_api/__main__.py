"""``python -m rlgym_api`` — run the API with uvicorn."""

from __future__ import annotations

import os

import uvicorn


def main() -> None:
    uvicorn.run(
        "rlgym_api.main:app",
        host=os.environ.get("RLGYM_API_HOST", "127.0.0.1"),
        port=int(os.environ.get("RLGYM_API_PORT", "8000")),
        log_config=None,  # logging is configured by the application (structured JSON with redaction)
        proxy_headers=os.environ.get("RLGYM_TRUST_PROXY", "").lower() in ("1", "true", "yes"),
        forwarded_allow_ips=os.environ.get("RLGYM_FORWARDED_ALLOW_IPS", "127.0.0.1"),
    )


if __name__ == "__main__":
    main()
