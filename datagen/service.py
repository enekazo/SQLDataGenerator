"""PID-file based start / stop / status for the background worker."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

PID_FILE = Path(__file__).parent.parent / ".datagen.pid"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def start(profile: dict) -> None:
    if is_running():
        pid = _read_pid()
        print(f"Worker already running (PID {pid}).")
        return

    # Launch a detached background Python process that runs the worker
    cmd = [
        sys.executable, "-c",
        (
            "import json, sys; "
            f"profile = json.loads(sys.stdin.read()); "
            "from datagen.worker import run_worker; "
            "run_worker(profile)"
        ),
    ]

    import json
    profile_json = json.dumps(profile)

    kwargs: dict = dict(
        stdin=subprocess.PIPE,
        stdout=open(_log_file(), "a"),
        stderr=subprocess.STDOUT,
    )

    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
    else:
        kwargs["start_new_session"] = True

    proc = subprocess.Popen(cmd, **kwargs)
    proc.stdin.write(profile_json.encode())
    proc.stdin.close()

    _write_pid(proc.pid)
    print(f"Worker started (PID {proc.pid}). Log: {_log_file()}")


def stop() -> None:
    if not is_running():
        print("No worker is running.")
        _remove_pid()
        return

    pid = _read_pid()
    _kill(pid)
    _remove_pid()
    print(f"Worker stopped (PID {pid}).")


def status() -> None:
    if is_running():
        pid = _read_pid()
        print(f"Worker is RUNNING (PID {pid}). Log: {_log_file()}")
    else:
        print("Worker is STOPPED.")
        _remove_pid()


def is_running() -> bool:
    pid = _read_pid()
    if pid is None:
        return False
    return _pid_alive(pid)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _write_pid(pid: int) -> None:
    PID_FILE.write_text(str(pid))


def _read_pid() -> int | None:
    if not PID_FILE.exists():
        return None
    try:
        return int(PID_FILE.read_text().strip())
    except ValueError:
        return None


def _remove_pid() -> None:
    if PID_FILE.exists():
        PID_FILE.unlink()


def _pid_alive(pid: int) -> bool:
    if sys.platform == "win32":
        import ctypes
        SYNCHRONIZE = 0x100000
        handle = ctypes.windll.kernel32.OpenProcess(SYNCHRONIZE, False, pid)
        if handle == 0:
            return False
        ctypes.windll.kernel32.CloseHandle(handle)
        return True
    else:
        try:
            os.kill(pid, 0)
            return True
        except (ProcessLookupError, PermissionError):
            return False


def _kill(pid: int) -> None:
    if sys.platform == "win32":
        subprocess.call(["taskkill", "/F", "/PID", str(pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        import signal
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass


def _log_file() -> Path:
    return PID_FILE.parent / "datagen-worker.log"
