#!/usr/bin/env python3
"""Developer commands for the platform. Works the same on Linux, macOS and Windows.

    uv run python scripts/dev.py <command>        (or `make <command>` where make is installed)

Commands: help, env, setup, migrate, seed, dev, api, worker, test, test-fast, test-sandbox, test-web, lint,
schemas, reset-gyms, clean.

Only the standard library is used here, so `setup` can run before anything is installed.
"""

from __future__ import annotations

import base64
import os
import secrets
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "apps" / "web"
SANDBOX_IMAGE = "rlgym-sandbox:latest"
SECRET_KEYS = ("RLGYM_SECRET_KEY", "RLGYM_ENCRYPTION_KEY", "RLGYM_SANDBOX_TOKEN", "RLGYM_POSTGRES_PASSWORD")


# --------------------------------------------------------------------------------------------- helpers
def say(message: str) -> None:
    print(f"\033[36m[dev]\033[0m {message}", flush=True)


def fail(message: str) -> int:
    print(f"\033[31m[dev] {message}\033[0m", file=sys.stderr, flush=True)
    return 1


def read_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def host_env() -> dict[str, str]:
    """Environment for processes started on the host: .env plus the addresses of the compose services."""
    env = dict(os.environ)
    file_values = read_env_file(ROOT / ".env")
    for key, value in file_values.items():
        env.setdefault(key, value)
    # 127.0.0.1, not localhost: on Windows "localhost" can resolve to IPv6, where the ports are not published.
    password = env.get("RLGYM_POSTGRES_PASSWORD", "")
    if not env.get("RLGYM_DATABASE_URL") and password:
        env["RLGYM_DATABASE_URL"] = f"postgresql://rlgym:{password}@127.0.0.1:{env.get('RLGYM_POSTGRES_PORT', '5433')}/rlgym"
    env.setdefault("RLGYM_REDIS_URL", f"redis://127.0.0.1:{env.get('RLGYM_REDIS_PORT', '6379')}/0")
    if "host.docker.internal" in env.get("RLGYM_OLLAMA_URL", ""):
        env["RLGYM_OLLAMA_URL"] = "http://localhost:11434"  # the .env value is for containers
    if not env.get("RLGYM_SANDBOX_RUNNER_URL"):
        env.setdefault("RLGYM_SANDBOX_LOCAL_DOCKER", "true" if shutil.which("docker") else "false")
    env["RLGYM_ENV"] = "dev" if env.get("RLGYM_ENV", "prod") == "prod" else env["RLGYM_ENV"]
    env.setdefault("RLGYM_LOG_JSON", "false")
    env.setdefault("PYTHONUTF8", "1")
    return env


def run(command: list[str], *, env: dict[str, str] | None = None, cwd: Path = ROOT, check: bool = True) -> int:
    say("$ " + " ".join(command))
    executable = shutil.which(command[0]) or command[0]
    code = subprocess.run([executable, *command[1:]], cwd=cwd, env=env).returncode
    if check and code != 0:
        raise SystemExit(code)
    return code


def py(*args: str, env: dict[str, str] | None = None, check: bool = True) -> int:
    return run([sys.executable, *args], env=env or host_env(), check=check)


def docker_available() -> bool:
    if not shutil.which("docker"):
        return False
    return subprocess.run(["docker", "info"], capture_output=True).returncode == 0


def package_manager() -> str | None:
    """npm (the web app ships a package-lock.json); a candidate only counts if it actually runs."""
    for candidate in ("npm", "pnpm"):
        executable = shutil.which(candidate)
        if not executable:
            continue
        try:
            if subprocess.run([executable, "--version"], capture_output=True, timeout=30).returncode == 0:
                return candidate
        except (OSError, subprocess.TimeoutExpired):
            continue
    return None


def ensure_env_file() -> None:
    target = ROOT / ".env"
    if target.is_file():
        missing = [key for key in SECRET_KEYS if not read_env_file(target).get(key)]
        if missing:
            say(f".env exists but these values are empty: {', '.join(missing)} — fill them in (see .env.example).")
        return
    generated = {
        "RLGYM_SECRET_KEY": secrets.token_urlsafe(48),
        "RLGYM_ENCRYPTION_KEY": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
        "RLGYM_SANDBOX_TOKEN": secrets.token_urlsafe(32),
        "RLGYM_POSTGRES_PASSWORD": secrets.token_urlsafe(18),
    }
    lines = []
    for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        key = line.split("=", 1)[0]
        lines.append(f"{key}={generated[key]}" if key in generated and line.startswith(f"{key}=") else line)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    say("created .env with freshly generated secrets (it is git-ignored; set RLGYM_ADMIN_EMAIL / RLGYM_ADMIN_PASSWORD in it).")


def start_infra() -> None:
    """Postgres + Redis from docker compose, waiting until both are healthy."""
    if not docker_available():
        raise SystemExit(fail("Docker is not running. Start Docker, or point RLGYM_DATABASE_URL / RLGYM_REDIS_URL at your own services."))
    run(["docker", "compose", "up", "-d", "postgres", "redis"])
    deadline = time.time() + 120
    while time.time() < deadline:
        output = subprocess.run(["docker", "compose", "ps", "--format", "{{.Service}}={{.Health}}"], cwd=ROOT, capture_output=True, text=True).stdout
        states = dict(line.split("=", 1) for line in output.split() if "=" in line)
        if states.get("postgres") == "healthy" and states.get("redis") == "healthy":
            return
        time.sleep(1)
    raise SystemExit(fail("Postgres / Redis did not become healthy in time (docker compose logs postgres redis)."))


# -------------------------------------------------------------------------------------------- commands
def cmd_help() -> int:
    print(__doc__)
    return 0


def cmd_env() -> int:
    """Create .env from .env.example with freshly generated secrets (needs nothing but Python)."""
    ensure_env_file()
    return 0


def cmd_setup() -> int:
    run(["uv", "sync", "--all-packages"])
    ensure_env_file()
    if (WEB / "package.json").is_file():
        manager = package_manager()
        if manager:
            run([manager, "install"], cwd=WEB)
        else:
            say("Node.js is not installed: skipped the web UI dependencies (install Node 20+ and run setup again).")
    if docker_available():
        run(["docker", "build", "-f", "sandbox/image/Dockerfile", "-t", SANDBOX_IMAGE, "."])
    else:
        say("Docker is not running: skipped building the sandbox image. Uploaded gyms and Python verifiers need it.")
    say("setup finished. Next: `make seed` (or `uv run python scripts/dev.py seed`), then `make dev`.")
    return 0


def cmd_migrate() -> int:
    if "RLGYM_DATABASE_URL" not in os.environ:
        start_infra()
    return py("-m", "rlgym_platform.cli", "migrate")


def cmd_seed() -> int:
    cmd_migrate()
    code = py("-m", "rlgym_platform.cli", "seed", "--validate", check=False)
    env = host_env()
    if env.get("RLGYM_ADMIN_EMAIL") and env.get("RLGYM_ADMIN_PASSWORD"):
        py("-m", "rlgym_platform.cli", "create-admin", env["RLGYM_ADMIN_EMAIL"], check=False)
    else:
        say("no administrator was created: set RLGYM_ADMIN_EMAIL and RLGYM_ADMIN_PASSWORD in .env, or run")
        say("    uv run python -m rlgym_platform.cli create-admin you@example.com")
    return code


def cmd_reset_gyms() -> int:
    return py("-m", "rlgym_platform.cli", "reset-gyms", *sys.argv[2:])


def cmd_schemas() -> int:
    return py("-m", "rlgym_platform.cli", "export-schemas", "schemas")


def cmd_api() -> int:
    return py("-m", "rlgym_api")


def cmd_worker() -> int:
    return py("-m", "rlgym_worker")


def cmd_dev() -> int:
    """Infrastructure in Docker; API, worker and web UI on the host, each line prefixed with its source."""
    start_infra()
    env = host_env()
    py("-m", "rlgym_platform.cli", "migrate", env=env)
    commands: dict[str, tuple[list[str], Path]] = {
        "api": ([sys.executable, "-m", "uvicorn", "rlgym_api.main:app", "--host", "127.0.0.1", "--port", env.get("RLGYM_API_PORT", "8000"), "--reload", "--reload-dir", "packages", "--reload-dir", "services"], ROOT),
        "worker": ([sys.executable, "-m", "rlgym_worker"], ROOT),
    }
    manager = package_manager()
    if (WEB / "package.json").is_file() and manager and (WEB / "node_modules").is_dir():
        commands["web"] = ([shutil.which(manager) or manager, "run", "dev"], WEB)
    else:
        say("web UI not started (run `make setup` to install its dependencies).")

    colours = {"api": "32", "worker": "35", "web": "34"}
    processes: dict[str, subprocess.Popen[str]] = {}

    def pump(name: str, process: subprocess.Popen[str]) -> None:
        assert process.stdout is not None
        for line in process.stdout:
            print(f"\033[{colours[name]}m{name:>6} |\033[0m {line.rstrip()}", flush=True)

    flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    for name, (command, cwd) in commands.items():
        process = subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=flags)
        processes[name] = process
        threading.Thread(target=pump, args=(name, process), daemon=True).start()
    say(f"API http://localhost:{env.get('RLGYM_API_PORT', '8000')}/api/docs · UI http://localhost:{env.get('RLGYM_WEB_PORT', '3000')} · Ctrl+C stops everything")

    code = 0
    try:
        while True:
            for name, process in processes.items():
                if process.poll() is not None:
                    code = process.returncode or 0
                    say(f"{name} exited with code {code}; stopping the others.")
                    raise KeyboardInterrupt
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        for process in processes.values():
            if process.poll() is None:
                if os.name == "nt":
                    process.send_signal(signal.CTRL_BREAK_EVENT)
                else:
                    process.terminate()
        deadline = time.time() + 25
        for process in processes.values():
            try:
                process.wait(timeout=max(0.1, deadline - time.time()))
            except subprocess.TimeoutExpired:
                process.kill()
    say("stopped. Postgres and Redis keep running in Docker (`docker compose down` stops them).")
    return code


def test_workers() -> str:
    """Parallel test workers: one per core, but at most 8.

    Every worker holds its own copy of the platform and the gyms (roughly 180 MB). One per core on a machine
    with many cores takes several GB for little gain. Override with ``-n <number>`` after the command.
    """
    return str(min(os.cpu_count() or 4, 8))


def cmd_test() -> int:
    extra = sys.argv[2:]
    return py("-m", "pytest", "tests/unit", "tests/gyms", "tests/integration", "tests/security", "-n", test_workers(), *extra, check=False)


def cmd_test_fast() -> int:
    return py("-m", "pytest", "tests/unit", "-n", test_workers(), *sys.argv[2:], check=False)


def cmd_test_sandbox() -> int:
    if not docker_available():
        return fail("Docker is not running: the sandbox tests cannot run (they are skipped in `make test`).")
    env = host_env()
    env["RLGYM_TEST_SANDBOX"] = "1"
    return py("-m", "pytest", "tests/sandbox", *sys.argv[2:], env=env, check=False)


def cmd_test_web() -> int:
    manager = package_manager()
    if not manager or not (WEB / "package.json").is_file():
        return fail("the web UI or Node.js is missing.")
    for script in ("typecheck", "lint", "test"):
        code = run([manager, "run", script], cwd=WEB, check=False)
        if code:
            return code
    return 0


def cmd_lint() -> int:
    return py("-m", "ruff", "check", ".", check=False)


def cmd_clean() -> int:
    removed = 0
    for pattern in ("**/__pycache__", "**/.pytest_cache", "**/.ruff_cache"):
        for path in ROOT.glob(pattern):
            if ".venv" in path.parts or "node_modules" in path.parts:
                continue
            shutil.rmtree(path, ignore_errors=True)
            removed += 1
    say(f"removed {removed} cache directories (data is untouched).")
    return 0


COMMANDS = {
    "help": cmd_help,
    "env": cmd_env,
    "setup": cmd_setup,
    "migrate": cmd_migrate,
    "seed": cmd_seed,
    "dev": cmd_dev,
    "api": cmd_api,
    "worker": cmd_worker,
    "test": cmd_test,
    "test-fast": cmd_test_fast,
    "test-sandbox": cmd_test_sandbox,
    "test-web": cmd_test_web,
    "lint": cmd_lint,
    "schemas": cmd_schemas,
    "reset-gyms": cmd_reset_gyms,
    "clean": cmd_clean,
}


def main() -> int:
    name = sys.argv[1] if len(sys.argv) > 1 else "help"
    command = COMMANDS.get(name)
    if command is None:
        return fail(f"unknown command {name!r}. Try: {', '.join(COMMANDS)}")
    return command() or 0


if __name__ == "__main__":
    sys.exit(main())
