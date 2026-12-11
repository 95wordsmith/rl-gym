"""Client side of the sandbox (spec §21): the API and workers never run uploaded code themselves.

Two transports implement the same one-request / one-response protocol:

* :class:`HttpSandboxTransport` — talks to the sandbox runner service (every deployment).
* ``rlgym_sandbox_runner.DockerSandbox`` — starts the containers directly through the local Docker CLI.
  Used by ``gymctl validate --sandbox`` and, when ``RLGYM_SANDBOX_LOCAL_DOCKER=true``, by local
  development and the integration tests so that no extra service is needed.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any

import httpx
from rlgym_envruntime import GymPackage
from rlgym_envruntime.sandboxed import (
    SandboxError,
    SandboxGym,
    SandboxPythonRunner,
    SandboxTransport,
    install_template,
    sandbox_env_factory,
)

logger = logging.getLogger("rlgym.platform.sandbox")


class HttpSandboxTransport:
    def __init__(self, url: str, *, token: str) -> None:
        self.url = url.rstrip("/")
        self._client = httpx.Client(headers={"Authorization": f"Bearer {token}"}, timeout=None)

    def call(self, request: dict[str, Any], *, timeout: float) -> dict[str, Any]:
        try:
            response = self._client.post(f"{self.url}/v1/run", json={"request": request, "timeout": timeout}, timeout=httpx.Timeout(timeout + 60.0, connect=10.0))
        except httpx.HTTPError as exc:
            return {"ok": False, "error": {"kind": "sandbox_unavailable", "message": f"the sandbox runner is not reachable: {type(exc).__name__}"}}
        if response.status_code != 200:
            return {"ok": False, "error": {"kind": "sandbox_unavailable", "message": f"the sandbox runner answered with HTTP {response.status_code}"}}
        try:
            return response.json()
        except ValueError:
            return {"ok": False, "error": {"kind": "bad_response", "message": "the sandbox runner returned a malformed response"}}

    def status(self) -> dict[str, Any]:
        try:
            response = self._client.get(f"{self.url}/health", timeout=10.0)
            return response.json()
        except (httpx.HTTPError, ValueError) as exc:
            return {"status": "unavailable", "docker": False, "image_present": False, "detail": f"the sandbox runner is not reachable: {type(exc).__name__}"}

    def close(self) -> None:
        self._client.close()


class SandboxClient:
    """What the platform needs from the sandbox. Also acts as the Python-verifier runner."""

    def __init__(self, transport: SandboxTransport, *, mode: str) -> None:
        self.transport = transport
        self.mode = mode
        self._verifiers = SandboxPythonRunner(transport)

    @classmethod
    def from_url(cls, url: str, *, token: str) -> SandboxClient:
        return cls(HttpSandboxTransport(url, token=token), mode="runner")

    @classmethod
    def local_docker(cls, image: str) -> SandboxClient:
        from rlgym_sandbox_runner import DockerSandbox

        return cls(DockerSandbox(image), mode="local_docker")

    # ---- environment manager hook
    @property
    def env_factory(self) -> Any:
        return sandbox_env_factory(self.transport)

    # ---- PythonVerifierRunner
    def run_verifier(self, **kwargs: Any) -> dict[str, Any]:
        return self._verifiers.run_verifier(**kwargs)

    # ---- platform operations (blocking work happens in threads)
    async def status(self) -> dict[str, Any]:
        raw = await asyncio.to_thread(self.transport.status) if hasattr(self.transport, "status") else {}
        available = bool(raw.get("docker")) and bool(raw.get("image_present"))
        return {"configured": True, "mode": self.mode, "available": available, "detail": raw.get("detail") or "", "image": raw.get("image")}

    async def discover(self, package: GymPackage) -> dict[str, Any]:
        return await asyncio.to_thread(SandboxGym(self.transport, package).discover)

    async def validate_package(self, package: GymPackage, *, strict: bool = False, template: bytes | None = None) -> dict[str, Any]:
        """Full validation in one container: ``{"report": dict, "template": bytes | None}``."""
        return await asyncio.to_thread(SandboxGym(self.transport, package).validate, strict=strict, template=template)

    async def build_template(self, manager: Any, package: GymPackage, *, force: bool = False, data: bytes | None = None) -> Path:
        return await asyncio.to_thread(install_template, manager, package, self.transport, force=force, data=data)

    async def aclose(self) -> None:
        close = getattr(self.transport, "close", None)
        if callable(close):
            await asyncio.to_thread(close)


__all__ = ["HttpSandboxTransport", "SandboxClient", "SandboxError"]
