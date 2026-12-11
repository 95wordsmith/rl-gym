# Sandbox image: the only place where uploaded gym code and Python verifiers ever execute.
# Build from the repository root:   docker build -f sandbox/image/Dockerfile -t rlgym-sandbox:latest .
FROM python:3.12-slim

ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1

# The engine packages the harness needs. No platform code, no credentials, no network tooling.
COPY packages/core /src/core
COPY packages/sdk /src/sdk
COPY packages/toolexec /src/toolexec
COPY packages/envruntime /src/envruntime
COPY packages/evaluation /src/evaluation
COPY packages/providers /src/providers
COPY packages/agent /src/agent
COPY sandbox/harness /src/harness

RUN pip install /src/core /src/sdk /src/toolexec /src/envruntime /src/evaluation /src/providers /src/agent /src/harness \
    && rm -rf /src /root/.cache \
    && python -c "import rlgym_sandbox_harness.ops, rlgym_agent.gymcheck"

# Containers are started with --user 65534:65534 --read-only --network none (see sandbox/runner).
USER 65534:65534
WORKDIR /work
ENTRYPOINT []
CMD ["python", "-I", "-m", "rlgym_sandbox_harness"]
