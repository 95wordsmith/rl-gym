"""Domain errors. Routers map these to HTTP responses; services never raise HTTP exceptions."""

from __future__ import annotations

from typing import Any


class DomainError(Exception):
    status_code = 400
    code = "BAD_REQUEST"

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        self.message = message
        self.details = details or {}
        super().__init__(message)


class NotFound(DomainError):
    status_code = 404
    code = "NOT_FOUND"


class Conflict(DomainError):
    status_code = 409
    code = "CONFLICT"


class Invalid(DomainError):
    status_code = 422
    code = "VALIDATION_ERROR"


class Forbidden(DomainError):
    status_code = 403
    code = "FORBIDDEN"


class Unauthorized(DomainError):
    status_code = 401
    code = "UNAUTHORIZED"


class RateLimited(DomainError):
    status_code = 429
    code = "RATE_LIMITED"


class Unavailable(DomainError):
    """A dependency (sandbox, Redis, model provider) is not available."""

    status_code = 503
    code = "UNAVAILABLE"
