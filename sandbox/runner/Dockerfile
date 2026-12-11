# Sandbox runner: the only service that may talk to the Docker daemon. It starts one locked-down,
# network-less container per request (see docs/SECURITY.md). Build context: the repository root.
FROM python:3.12-slim

# Only the Docker *client*; the daemon is the host's, reached through the mounted socket.
COPY --from=docker:27-cli /usr/local/bin/docker /usr/local/bin/docker

WORKDIR /app
COPY packages/core ./packages/core
COPY packages/sdk ./packages/sdk
COPY packages/toolexec ./packages/toolexec
COPY packages/envruntime ./packages/envruntime
COPY sandbox/runner ./sandbox/runner
RUN pip install --no-cache-dir ./packages/core ./packages/sdk ./packages/toolexec ./packages/envruntime ./sandbox/runner

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 RLGYM_SANDBOX_HOST=0.0.0.0 RLGYM_SANDBOX_PORT=8070
EXPOSE 8070
CMD ["python", "-m", "rlgym_sandbox_runner"]
