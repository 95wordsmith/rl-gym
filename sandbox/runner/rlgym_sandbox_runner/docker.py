"""One short-lived, locked-down container per sandbox operation (spec §21, D-08).

Every container is started with:

* ``--network none``                      no network access at all
* ``--read-only``                         read-only root filesystem
* ``--tmpfs /work`` and ``--tmpfs /tmp``  the only writable paths, both size-limited, gone with the container
* ``--user 65534:65534``                  non-root
* ``--cap-drop ALL``                      no capabilities
* ``--security-opt no-new-privileges``    no privilege escalation
* ``--memory`` / ``--cpus`` / ``--pids-limit``   resource limits
* a wall-clock timeout after which the container is killed
* no volume mounts — the request (package + database) arrives on stdin, the response leaves on stdout

Callers cannot influence any of these flags: a request only selects an operation and carries data.
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import threading
import uuid
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger("rlgym.sandbox.runner")

ALLOWED_OPERATIONS = frozenset({"ping", "discover", "build_template", "init_hook", "call_tool", "run_verifier", "validate_gym"})
SANDBOX_UID = "65534:65534"
_STDERR_KEEP = 16_384


class SandboxUnavailable(RuntimeError):
    """Docker or the sandbox image is missing."""


@dataclass
class SandboxLimits:
    memory: str = "512m"
    cpus: float = 1.0
    pids: int = 128
    work_tmpfs: str = "512m"
    tmp_tmpfs: str = "64m"
    #: Hard ceiling for any single operation, whatever the caller asks for.
    max_timeout_seconds: float = 900.0
    #: Time allowed for the container to start before the operation's own clock matters.
    startup_grace_seconds: float = 15.0
    max_response_bytes: int = 768 * 1024 * 1024


def _error(kind: str, message: str) -> dict[str, Any]:
    return {"ok": False, "error": {"kind": kind, "message": message}}


class _Reader(threading.Thread):
    """Drains a pipe into memory up to ``limit`` bytes (the rest is discarded, never buffered)."""

    def __init__(self, stream: Any, limit: int) -> None:
        super().__init__(daemon=True)
        self.stream = stream
        self.limit = limit
        self.chunks: list[bytes] = []
        self.size = 0
        self.overflow = False

    def run(self) -> None:
        try:
            while True:
                chunk = self.stream.read(65536)
                if not chunk:
                    return
                if self.size + len(chunk) > self.limit:
                    self.overflow = True
                    keep = self.limit - self.size
                    if keep > 0:
                        self.chunks.append(chunk[:keep])
                        self.size += keep
                    continue
                self.chunks.append(chunk)
                self.size += len(chunk)
        except (OSError, ValueError):
            return

    def data(self) -> bytes:
        return b"".join(self.chunks)


class DockerSandbox:
    """``SandboxTransport`` that talks to the local Docker daemon through the ``docker`` CLI."""

    def __init__(self, image: str = "rlgym-sandbox:latest", *, limits: SandboxLimits | None = None, docker: str | None = None) -> None:
        self.image = image
        self.limits = limits or SandboxLimits()
        self.docker = docker or shutil.which("docker") or "docker"

    # ------------------------------------------------------------------ availability
    def status(self) -> dict[str, Any]:
        """Is Docker reachable and is the sandbox image present?"""
        try:
            daemon = subprocess.run([self.docker, "version", "--format", "{{.Server.Version}}"], capture_output=True, text=True, timeout=15)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return {"docker": False, "image": self.image, "image_present": False, "detail": f"docker is not available: {exc}"}
        if daemon.returncode != 0:
            return {"docker": False, "image": self.image, "image_present": False, "detail": (daemon.stderr or daemon.stdout).strip()[:500]}
        image = subprocess.run([self.docker, "image", "inspect", self.image, "--format", "{{.Id}}"], capture_output=True, text=True, timeout=15)
        return {
            "docker": True,
            "docker_version": daemon.stdout.strip(),
            "image": self.image,
            "image_present": image.returncode == 0,
            "detail": "" if image.returncode == 0 else f"sandbox image {self.image!r} is not built (run `make sandbox-image`)",
        }

    def require(self) -> None:
        status = self.status()
        if not status["docker"] or not status["image_present"]:
            raise SandboxUnavailable(status["detail"] or "the sandbox is not available")

    # ------------------------------------------------------------------ execution
    def command(self, name: str) -> list[str]:
        limits = self.limits
        return [
            self.docker, "run", "--rm", "-i",
            "--name", name,
            "--label", "rlgym.sandbox=1",
            "--network", "none",
            "--read-only",
            "--user", SANDBOX_UID,
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            "--pids-limit", str(limits.pids),
            "--memory", limits.memory,
            "--memory-swap", limits.memory,
            "--cpus", str(limits.cpus),
            "--tmpfs", f"/tmp:rw,nosuid,nodev,noexec,size={limits.tmp_tmpfs}",
            "--tmpfs", f"/work:rw,nosuid,nodev,noexec,size={limits.work_tmpfs},uid=65534,gid=65534,mode=0700",
            "--workdir", "/work",
            "--env", "HOME=/work",
            "--env", "PYTHONDONTWRITEBYTECODE=1",
            "--env", "RLGYM_SANDBOX_WORKDIR=/work",
            "--log-driver", "none",
            self.image,
            "python", "-I", "-m", "rlgym_sandbox_harness",
        ]  # fmt: skip

    def call(self, request: dict[str, Any], *, timeout: float) -> dict[str, Any]:
        operation = request.get("op")
        if operation not in ALLOWED_OPERATIONS:
            return _error("unknown_operation", f"unknown operation {operation!r}")
        limits = self.limits
        budget = min(max(float(timeout), 1.0), limits.max_timeout_seconds)
        name = f"rlgym-sbx-{uuid.uuid4().hex[:20]}"
        payload = json.dumps(request).encode("utf-8")
        try:
            process = subprocess.Popen(self.command(name), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except OSError as exc:
            return _error("sandbox_unavailable", f"docker could not be started: {exc}")
        assert process.stdin is not None and process.stdout is not None and process.stderr is not None
        stdout = _Reader(process.stdout, limits.max_response_bytes)
        stderr = _Reader(process.stderr, _STDERR_KEEP)
        stdout.start()
        stderr.start()

        def feed() -> None:
            try:
                process.stdin.write(payload)
                process.stdin.close()
            except (OSError, ValueError):
                pass

        writer = threading.Thread(target=feed, daemon=True)
        writer.start()
        timed_out = False
        try:
            process.wait(timeout=budget + limits.startup_grace_seconds)
        except subprocess.TimeoutExpired:
            timed_out = True
            self._kill(name)
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
        stdout.join(timeout=10)
        stderr.join(timeout=10)
        diagnostics = stderr.data().decode("utf-8", "replace").strip()
        if timed_out:
            logger.warning("sandbox operation %s exceeded %.0f s and was killed", operation, budget)
            return _error("timeout", f"the operation exceeded its time limit of {budget:g} s and was terminated")
        if stdout.overflow:
            return _error("output_too_large", "the sandbox produced more output than allowed")
        code = process.returncode
        output = stdout.data()
        if code in (125, 126, 127) and not output:
            # Docker itself failed (image missing, daemon down, bad flags) — not the code inside.
            logger.error("docker failed to run the sandbox: %s", diagnostics[:500])
            return _error("sandbox_unavailable", f"the sandbox container could not be started: {diagnostics[:500]}")
        if code == 137 and not output:
            return _error("memory_limit", f"the sandbox was killed (memory limit {limits.memory} exceeded)")
        try:
            response = json.loads(output)
        except ValueError:
            logger.warning("sandbox operation %s returned no valid response (exit code %s): %s", operation, code, diagnostics[-500:])
            return _error("bad_response", f"the sandbox exited with code {code} without a valid response" + (f": {diagnostics[-800:]}" if diagnostics else ""))
        if not isinstance(response, dict):
            return _error("bad_response", "the sandbox returned a malformed response")
        return response

    def _kill(self, name: str) -> None:
        try:
            subprocess.run([self.docker, "kill", name], capture_output=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            logger.error("could not kill sandbox container %s", name)
