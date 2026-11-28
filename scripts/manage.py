"""WSL/Linux process control. State is private to this checkout; no process-name kills."""

import argparse
import fcntl
import json
import logging
import os
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from logging.handlers import RotatingFileHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Backend"))
from app.config import Config  # noqa: E402

STATE = ROOT / ".run"
SERVICES = ("backend", "frontend", "admin")


def identity(pid):
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        if fields[0] == "Z":
            return None
        return {
            "start": fields[19],
            "boot": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
        }
    except (FileNotFoundError, ProcessLookupError):
        return None


def owned(state):
    if identity(state["pid"]) != state["identity"]:
        return False
    try:
        args = Path(f"/proc/{state['pid']}/cmdline").read_bytes().split(b"\0")
        return (
            str(Path(__file__).resolve()).encode() in args
            and state["token"].encode() in args
            and b"_supervise" in args
            and os.getpgid(state["pid"]) == state["pid"]
        )
    except ProcessLookupError:
        return False


def load(service):
    try:
        return json.loads((STATE / f"{service}.json").read_text())
    except FileNotFoundError:
        return None


def save(service, data):
    target = STATE / f"{service}.json"
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(data))
    temporary.chmod(0o600)
    temporary.replace(target)


@contextmanager
def locked():
    STATE.mkdir(mode=0o700, exist_ok=True)
    with (STATE / "control.lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def specification(service, config):
    port = config.get_int(
        {"backend": "BACKEND_PORT", "frontend": "FRONTEND_PORT", "admin": "ADMIN_PORT"}[service]
    )
    if service == "backend":
        command = [
            str(ROOT / "Backend/.venv/bin/python"),
            "-m",
            "uvicorn",
            "app.main:app",
            "--reload",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--no-access-log",
        ]
        cwd = ROOT / "Backend"
        url = f"http://127.0.0.1:{port}/api/health/live"
    else:
        cwd = ROOT / ("Frontend" if service == "frontend" else "Admin/Frontend")
        node = shutil.which("node")
        if not node:
            raise RuntimeError("Linux Node.js is required. Activate nvm first.")
        command = [
            node,
            str(cwd / "node_modules/vite/bin/vite.js"),
            "--host",
            "localhost",
            "--port",
            str(port),
            "--strictPort",
        ]
        url = f"http://localhost:{port}/"
    return command, cwd, port, url


def port_busy(port):
    for family, address in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        try:
            with socket.socket(family) as sock:
                sock.settimeout(0.2)
                if sock.connect_ex((address, port)) == 0:
                    return True
        except OSError:
            pass
    return False


def reachable(url):
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(url, timeout=0.5) as response:
            return response.status == 200
    except (OSError, urllib.error.URLError):
        return False


def group_alive(group):
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            fields = (entry / "stat").read_text().rsplit(")", 1)[1].split()
            if int(fields[2]) == group and fields[0] != "Z":
                return True
        except (FileNotFoundError, ProcessLookupError):
            continue
    return False


def stop(service):
    state = load(service)
    if not state:
        print(f"{service}: stopped")
        return
    if not owned(state):
        if identity(state["pid"]) == state["identity"]:
            raise RuntimeError(
                f"{service}: state does not match a project supervisor; refusing to signal it"
            )
        (STATE / f"{service}.json").unlink(missing_ok=True)
        print(f"{service}: removed stale state; no process was signaled")
        return
    group = state["pid"]
    try:
        os.killpg(group, signal.SIGTERM)
    except ProcessLookupError:
        pass
    deadline = time.monotonic() + 8
    while group_alive(group) and time.monotonic() < deadline:
        time.sleep(0.1)
    if group_alive(group):
        os.killpg(group, signal.SIGKILL)
    (STATE / f"{service}.json").unlink(missing_ok=True)
    print(f"{service}: stopped")


def start(service, config):
    previous = load(service)
    command, _cwd, port, url = specification(service, config)
    if previous and owned(previous):
        if previous["port"] != port:
            raise RuntimeError(f"{service}: port changed; stop it before restarting")
        if not reachable(previous["url"]):
            raise RuntimeError(
                f"{service}: process exists but is unresponsive; inspect logs and stop it"
            )
        print(f"{service}: already running at {url}")
        return False
    if previous:
        stop(service)
    if port_busy(port):
        raise RuntimeError(
            f"{service}: port {port} is in use; existing processes were left untouched"
        )
    if not Path(command[0]).exists() or (service != "backend" and not Path(command[1]).exists()):
        raise RuntimeError("Dependencies are missing. Run bash scripts/setup.sh first.")
    token = secrets.token_hex(16)
    process = subprocess.Popen(
        [sys.executable, str(Path(__file__).resolve()), "_supervise", service, token],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    signature = identity(process.pid)
    if not signature:
        raise RuntimeError(f"{service}: supervisor failed to start")
    state = {"pid": process.pid, "identity": signature, "token": token, "port": port, "url": url}
    save(service, state)
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        if not owned(state):
            break
        if reachable(url):
            print(f"{service}: started at {url} (logs/{service}.log)")
            return True
        time.sleep(0.2)
    stop(service)
    raise RuntimeError(f"{service}: startup failed. See logs/{service}.log")


def supervise(service):
    config = Config()
    command, cwd, _, _ = specification(service, config)
    logs = ROOT / "logs"
    logs.mkdir(mode=0o700, exist_ok=True)
    log = logging.getLogger(f"process.{service}")
    log.setLevel(logging.INFO)
    handler = RotatingFileHandler(
        logs / f"{service}.log",
        maxBytes=config.get_int("LOG_MAX_BYTES"),
        backupCount=config.get_int("LOG_BACKUP_COUNT"),
        encoding="utf-8",
    )
    handler.setFormatter(logging.Formatter("[%(asctime)s] %(message)s"))
    log.addHandler(handler)
    child = None

    def terminate(signum, frame):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        os.killpg(os.getpgrp(), signal.SIGTERM)

    signal.signal(signal.SIGTERM, terminate)
    signal.signal(signal.SIGINT, terminate)
    try:
        environment = dict(os.environ, PYTHONUNBUFFERED="1", NO_COLOR="1")
        child = subprocess.Popen(
            command,
            cwd=cwd,
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
        )
        for line in child.stdout:
            log.info(line.rstrip())
        return child.wait()
    except (OSError, ValueError) as exc:
        log.error("Process supervisor failed (%s)", type(exc).__name__)
        return 1
    finally:
        if child and child.poll() is None:
            child.terminate()
        # Clean up reloader descendants if the parent exits unexpectedly.
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        os.killpg(os.getpgrp(), signal.SIGTERM)
        handler.close()


def main():
    if sys.platform != "linux":
        raise RuntimeError("Use these scripts inside WSL/Linux")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["start", "stop", "status", "_supervise"])
    parser.add_argument("service", nargs="?", default="all", choices=[*SERVICES, "all"])
    parser.add_argument("token", nargs="?")
    args = parser.parse_args()
    if args.action == "_supervise":
        if not args.token or os.getsid(0) != os.getpid() or os.getpgrp() != os.getpid():
            raise RuntimeError("Supervisor must be launched by the process manager")
        return supervise(args.service)
    config = Config()
    with locked():
        targets = SERVICES if args.service == "all" else (args.service,)
        if args.action == "start":
            newly_started = []
            try:
                for service in targets:
                    if start(service, config):
                        newly_started.append(service)
            except Exception:
                for service in reversed(newly_started):
                    stop(service)
                raise
        elif args.action == "stop":
            for service in reversed(targets):
                stop(service)
        else:
            for service in targets:
                state = load(service)
                if state and owned(state):
                    health = "ready" if reachable(state["url"]) else "unresponsive"
                    print(f"{service}: running ({health}) {state['url']} pid={state['pid']}")
                else:
                    print(f"{service}: stopped")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, ValueError, OSError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
