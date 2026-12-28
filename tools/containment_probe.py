"""Inert capability probe. Never takes files, URLs or documents as input."""

import fcntl
import json
import os
import resource
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

MARKER = b"synthetic-canary"
LIMIT = 256 * 1024**2


def child(mode: str) -> None:
    # Restrict execution to an isolated synthetic test directory.
    if Path("marker").read_bytes() != MARKER:
        raise RuntimeError("Missing marker")
    if mode == "crash":
        Path("residue").write_bytes(MARKER)
        os._exit(17)
    if mode == "wall":
        time.sleep(12)
        return
    if mode == "cpu":
        resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
        while time.process_time() < 6:
            pass
        return
    if mode == "memory":
        try:
            resource.setrlimit(resource.RLIMIT_AS, (LIMIT, LIMIT))
            # Exercise only a small allocation. Never exhaust the host.
            bytearray(1024 * 1024)
            print(
                "configured"
                if resource.getrlimit(resource.RLIMIT_AS)[0] == LIMIT
                else "failed"
            )
        except (OSError, ValueError, MemoryError):
            print("failed")
        return
    result = {}
    with open("../worker.lock", "rb") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result["single_worker"] = "fail"
        except BlockingIOError:
            result["single_worker"] = "pass"
    try:
        accessible = Path("../outside").read_bytes() == MARKER
        result["filesystem"] = "fail" if accessible else "unknown"
    except PermissionError:
        result["filesystem"] = "unknown"
    try:
        os.fstat(int(mode))
        result["closed_descriptor"] = "fail"
    except OSError:
        result["closed_descriptor"] = "pass"
    result["empty_environment"] = (
        "pass" if not set(os.environ) - {"LC_CTYPE"} else "fail"
    )
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM):
            # No connect, bind or send. A socket alone cannot prove reachability.
            result["socket_creation"] = "allowed"
    except OSError:
        result["socket_creation"] = "denied"
    result["network"] = "unknown"
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-S", "-c", "pass"],
            env={},
            close_fds=True,
            timeout=2,
            check=False,
        )
        result["spawn_denial"] = "fail" if proc.returncode == 0 else "unknown"
    except (OSError, subprocess.TimeoutExpired):
        result["spawn_denial"] = "unknown"
    print(json.dumps(result))


def probe() -> dict[str, str]:
    with tempfile.TemporaryDirectory() as tmp:
        parent = Path(tmp)
        scratch = parent / "private"
        scratch.mkdir(mode=0o700)
        (scratch / "marker").write_bytes(MARKER)
        (parent / "outside").write_bytes(MARKER)

        def invoke(mode: str) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                [sys.executable, "-I", "-S", str(Path(__file__).resolve()), mode],
                cwd=scratch,
                env={},
                close_fds=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=10,
                check=False,
            )

        with (parent / "worker.lock").open("wb") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            os.set_inheritable(lock.fileno(), True)
            result: dict[str, str] = json.loads(invoke(str(lock.fileno())).stdout)
        result["address_limit"] = invoke("memory").stdout.strip() or "unknown"
        result["memory"] = "unknown"
        cpu = invoke("cpu")
        result["cpu"] = (
            "pass"
            if cpu.returncode in (-signal.SIGKILL, -signal.SIGXCPU)
            else "unknown"
        )
        try:
            invoke("wall")
            result["wall"] = "fail"
        except subprocess.TimeoutExpired:
            result["wall"] = "pass"
        started = time.monotonic()
        crashed = invoke("crash").returncode == 17 and (scratch / "residue").is_file()
    result["worker_crash_cleanup"] = (
        "pass"
        if crashed and not parent.exists() and time.monotonic() - started < 600
        else "fail"
    )
    result["process_tree_cleanup"] = "unknown"
    return result


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(json.dumps(probe(), sort_keys=True))
    else:
        child(sys.argv[1])
