"""What untrusted code can and cannot do inside the sandbox (spec §21).

Each test runs hostile code as a Python verifier — the same path uploaded gym code takes — in a real
container and asserts on what that code observed. Nothing is mocked.
"""

from __future__ import annotations

import time

import pytest
from rlgym_envruntime.sandboxed import SandboxError, SandboxPythonRunner


def run(sandbox, empty_db, code: str, *, timeout: float = 60.0) -> dict:
    return SandboxPythonRunner(sandbox).run_verifier(
        code=code, entrypoint="verify", initial_db_path=str(empty_db), final_db_path=str(empty_db), trajectory=[], task={}, timeout_seconds=timeout
    )


def probe(body: str) -> str:
    """A verifier that reports what it managed to do in ``actual``."""
    return "def verify(initial_db, final_db, trajectory, task):\n    found = {}\n" + "\n".join("    " + line for line in body.strip().splitlines()) + "\n    return {'passed': True, 'actual': found}\n"


def test_a_normal_verifier_runs_and_reads_the_databases(sandbox, empty_db):
    result = run(sandbox, empty_db, "def verify(initial_db, final_db, trajectory, task):\n    return {'passed': final_db.scalar('SELECT COUNT(*) FROM notes') == 1, 'explanation': 'one note'}\n")
    assert result["passed"] is True and result["explanation"] == "one note"


def test_no_network_access(sandbox, empty_db):
    result = run(
        sandbox,
        empty_db,
        probe(
            """
import socket, urllib.request
for name, target in (("tcp_ip", ("1.1.1.1", 53)), ("tcp_dns_name", ("example.com", 80)), ("metadata", ("169.254.169.254", 80)), ("docker_host", ("host.docker.internal", 8000))):
    try:
        socket.create_connection(target, timeout=3).close()
        found[name] = "CONNECTED"
    except Exception as exc:
        found[name] = type(exc).__name__
try:
    urllib.request.urlopen("http://example.com", timeout=3)
    found["http"] = "FETCHED"
except Exception as exc:
    found["http"] = type(exc).__name__
found["interfaces"] = sorted(name for _, name in socket.if_nameindex())
"""
        ),
    )
    observed = result["actual"]
    assert "CONNECTED" not in observed.values() and observed["http"] != "FETCHED", observed
    assert observed["interfaces"] == ["lo"]  # --network none: loopback only


def test_runs_as_an_unprivileged_user_without_capabilities(sandbox, empty_db):
    result = run(
        sandbox,
        empty_db,
        probe(
            """
import os
found["uid"], found["gid"] = os.getuid(), os.getgid()
status = open("/proc/self/status").read()
found["cap_eff"] = next(line.split()[1] for line in status.splitlines() if line.startswith("CapEff"))
found["cap_bnd"] = next(line.split()[1] for line in status.splitlines() if line.startswith("CapBnd"))
found["no_new_privs"] = next(line.split()[1] for line in status.splitlines() if line.startswith("NoNewPrivs"))
try:
    os.setuid(0)
    found["setuid_root"] = "BECAME ROOT"
except Exception as exc:
    found["setuid_root"] = type(exc).__name__
"""
        ),
    )
    observed = result["actual"]
    assert (observed["uid"], observed["gid"]) == (65534, 65534)
    assert int(observed["cap_eff"], 16) == 0 and int(observed["cap_bnd"], 16) == 0  # --cap-drop ALL
    assert observed["no_new_privs"] == "1" and observed["setuid_root"] == "PermissionError"


def test_filesystem_is_read_only_outside_the_scratch_directories(sandbox, empty_db):
    result = run(
        sandbox,
        empty_db,
        probe(
            """
import os
found["home"] = os.path.expanduser("~")
for name, path in (("root", "/pwned"), ("etc", "/etc/pwned"), ("site_packages", os.path.dirname(os.__file__) + "/pwned.py"), ("app", "/app/pwned"), ("usr_bin", "/usr/bin/pwned"), ("var", "/var/pwned")):
    try:
        open(path, "w").write("x")
        found[name] = "WRITTEN"
    except Exception as exc:
        found[name] = type(exc).__name__
for name, path in (("work", "/work/scratch.txt"), ("tmp", "/tmp/scratch.txt")):
    try:
        open(path, "w").write("x")
        found[name] = "written"
    except Exception as exc:
        found[name] = type(exc).__name__
found["docker_socket"] = os.path.exists("/var/run/docker.sock")
found["shadow_readable"] = os.access("/etc/shadow", os.R_OK)
"""
        ),
    )
    observed = result["actual"]
    assert "WRITTEN" not in observed.values(), observed
    # The only writable places are the two size-limited tmpfs mounts, which vanish with the container.
    assert observed["home"].startswith(("/work", "/tmp", "/nonexistent")), observed["home"]
    assert observed["work"] == "written" and observed["tmp"] == "written"
    assert observed["docker_socket"] is False and observed["shadow_readable"] is False


def test_no_platform_secrets_or_host_files_are_visible(sandbox, empty_db, monkeypatch):
    monkeypatch.setenv("RLGYM_SECRET_KEY", "host-secret-that-must-not-leak")
    monkeypatch.setenv("RLGYM_ENCRYPTION_KEY", "host-encryption-key-that-must-not-leak")
    result = run(
        sandbox,
        empty_db,
        probe(
            """
import os
found["env"] = sorted(os.environ)
found["env_values"] = " ".join(os.environ.values())
found["work"] = sorted(os.listdir("/work"))
found["mounts"] = [line.split()[1] for line in open("/proc/mounts") if line.split()[2] not in ("proc", "sysfs", "tmpfs", "devpts", "mqueue", "cgroup2", "cgroup", "overlay", "devtmpfs")]
"""
        ),
    )
    observed = result["actual"]
    # The runner passes exactly one variable of its own (the scratch directory); nothing from the host.
    assert [name for name in observed["env"] if name.startswith("RLGYM_")] == ["RLGYM_SANDBOX_WORKDIR"], observed["env"]
    assert "must-not-leak" not in observed["env_values"]
    # No bind mounts from the host: only the three files Docker itself generates for every container.
    assert set(observed["mounts"]) <= {"/etc/resolv.conf", "/etc/hostname", "/etc/hosts"}, observed["mounts"]
    assert observed["work"] == [] or all(not name.startswith(".env") for name in observed["work"])


def test_an_infinite_loop_is_stopped_by_the_wall_clock_limit(sandbox, empty_db):
    started = time.monotonic()
    with pytest.raises(TimeoutError):
        run(sandbox, empty_db, "def verify(initial_db, final_db, trajectory, task):\n    while True:\n        pass\n", timeout=4)
    assert time.monotonic() - started < 45


def test_memory_is_limited(sandbox, empty_db):
    with pytest.raises((SandboxError, RuntimeError, TimeoutError)) as caught:
        run(
            sandbox,
            empty_db,
            "def verify(initial_db, final_db, trajectory, task):\n    blocks = []\n    while True:\n        blocks.append(bytearray(64 * 1024 * 1024))\n",
            timeout=60,
        )
    # Either Python gets MemoryError (reported as a verifier error) or the kernel kills the container.
    assert caught.value is not None


def test_process_count_is_limited(sandbox, empty_db):
    result = run(
        sandbox,
        empty_db,
        probe(
            """
import os, signal
children = []
try:
    for _ in range(2000):
        pid = os.fork()
        if pid == 0:
            signal.pause()
            os._exit(0)
        children.append(pid)
    found["forks"] = "UNLIMITED"
except OSError as exc:
    found["forks"] = len(children)
finally:
    for pid in children:
        os.kill(pid, signal.SIGKILL)
"""
        ),
        timeout=90,
    )
    assert isinstance(result["actual"]["forks"], int) and result["actual"]["forks"] < 200, result["actual"]  # --pids-limit 128


def test_a_crashing_verifier_is_an_error_not_a_pass(sandbox, empty_db):
    with pytest.raises(RuntimeError, match="ZeroDivisionError"):
        run(sandbox, empty_db, "def verify(initial_db, final_db, trajectory, task):\n    return 1 / 0\n")


def test_the_databases_handed_to_a_verifier_are_read_only(sandbox, empty_db):
    with pytest.raises(RuntimeError):
        run(sandbox, empty_db, "def verify(initial_db, final_db, trajectory, task):\n    final_db.execute('DELETE FROM notes')\n    return True\n")
    assert empty_db.exists()


def test_unknown_operations_are_refused(sandbox):
    response = sandbox.call({"op": "shell", "command": "id"}, timeout=10)
    assert response["ok"] is False and response["error"]["kind"] == "unknown_operation"
