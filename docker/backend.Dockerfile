# Backend image: API, worker and the migration/CLI commands (one image, different commands).
# Build context: the repository root.
FROM python:3.12-slim AS build

COPY --from=ghcr.io/astral-sh/uv:0.12.5 /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never
WORKDIR /app

# Workspace manifests first, so dependency layers are cached until a pyproject or the lock file changes.
COPY pyproject.toml uv.lock ./
COPY packages ./packages
COPY services ./services
COPY sandbox ./sandbox
RUN uv sync --frozen --no-dev --all-packages

FROM python:3.12-slim

RUN groupadd --gid 10001 rlgym && useradd --uid 10001 --gid 10001 --create-home rlgym \
    && mkdir -p /data && chown rlgym:rlgym /data
WORKDIR /app
COPY --from=build --chown=rlgym:rlgym /app /app
COPY --chown=rlgym:rlgym examples ./examples
COPY --chown=rlgym:rlgym schemas ./schemas

ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    RLGYM_DATA_DIR=/data \
    RLGYM_BUILTIN_GYMS_DIR=/app/packages/gyms \
    RLGYM_EXAMPLES_DIR=/app/examples \
    RLGYM_API_HOST=0.0.0.0 \
    RLGYM_API_PORT=8000

USER rlgym
VOLUME ["/data"]
EXPOSE 8000
CMD ["python", "-m", "rlgym_api"]
