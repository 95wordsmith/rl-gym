"""HTTP routers. Routers hold no business logic: they authenticate, call a service, and shape the response."""

from . import (
    analytics,
    auth,
    batches,
    chat,
    databases,
    envs,
    gyms,
    models,
    projects,
    reviews,
    runs,
    sft,
    system,
    tasks,
)

#: Mounted under ``/api`` in this order (static paths are declared before parameterised ones inside each router).
ROUTERS = [
    system.router,
    auth.router,
    gyms.router,
    envs.router,
    databases.router,
    models.router,
    tasks.router,
    reviews.router,
    runs.router,
    batches.router,
    projects.router,
    chat.router,
    sft.router,
    analytics.router,
]

__all__ = ["ROUTERS", "envs"]
