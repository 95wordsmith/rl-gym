"""Sandbox runner: launches locked-down containers for untrusted gym code and Python verifiers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .docker import ALLOWED_OPERATIONS, DockerSandbox, SandboxLimits, SandboxUnavailable

__all__ = ["ALLOWED_OPERATIONS", "DockerSandbox", "SandboxLimits", "SandboxUnavailable", "validate_package_in_sandbox"]


def validate_package_in_sandbox(path: str | Path, *, strict: bool = False, image: str | None = None, timeout: float = 900.0) -> Any:
    """``gymctl validate --sandbox``: validate a package exactly the way an upload is validated.

    The package code runs only inside a container. Returns a ``GymValidationReport``.
    """
    import os

    from rlgym_core import GymValidationReport, ValidationCheck
    from rlgym_envruntime import GymPackage, GymPackageError
    from rlgym_envruntime.sandboxed import SandboxError, SandboxGym

    def failed(check_id: str, label: str, detail: str) -> GymValidationReport:
        return GymValidationReport(valid=False, checks=[ValidationCheck(id=check_id, label=label, status="error", detail=detail)])

    try:
        package = GymPackage.load(path, trusted=False)
    except GymPackageError as exc:
        return GymValidationReport(
            valid=False,
            checks=[ValidationCheck(id="manifest", label="Manifest and file layout are valid", status="fail", detail="; ".join(exc.problems), data={"problems": exc.problems})],
        )
    sandbox = DockerSandbox(image or os.environ.get("RLGYM_SANDBOX_IMAGE", "rlgym-sandbox:latest"))
    try:
        sandbox.require()
    except SandboxUnavailable as exc:
        return failed("sandbox", "Sandbox is available", str(exc))
    try:
        result = SandboxGym(sandbox, package).validate(strict=strict, timeout=timeout)
    except SandboxError as exc:
        return failed("sandbox", "Validation ran inside the sandbox", exc.message)
    return GymValidationReport.model_validate(result["report"])
