"""Run a single ZEIKAN development stack. No scheduled jobs or machine-wide services."""

import argparse
import contextlib
import fcntl
import json
import os
import signal
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "backend"))
from zeikan.config import STATE, database_url, settings  # noqa: E402
from zeikan.storage import store  # noqa: E402

os.umask(0o077)
STATE.mkdir(exist_ok=True, mode=0o700, parents=True)
LOCK = STATE / "stack.lock"
STATUS = STATE / "stack.json"
LOG = STATE / "stack.log"
TOKEN = STATE / "zeikan-tunnel.token"
URL = "http://127.0.0.1:8021"
SCRIPT = Path(__file__).resolve()
EXIT = False


def running():
    with LOCK.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return None
        except BlockingIOError:
            pass
    try:
        data = json.loads(STATUS.read_text())
        cmd = subprocess.run(
            ["ps", "-p", str(data["pid"]), "-o", "command="], capture_output=True, text=True
        ).stdout
        if str(SCRIPT) in cmd and data["tag"] in cmd:
            return data
    except (OSError, ValueError, KeyError):
        pass
    return {"state": "starting"}


def update(tag, tunnel, state):
    staging = STATE / "stack.json.tmp"
    staging.write_text(
        json.dumps({"pid": os.getpid(), "tag": tag, "tunnel": tunnel, "state": state})
    )
    staging.replace(STATUS)


def probe():
    try:
        with httpx.Client(trust_env=False, timeout=1) as http:
            res = http.get(URL + "/health")
        return res.status_code == 200 and res.json().get("service") == "zeikan-api"
    except (httpx.HTTPError, ValueError):
        return False


def assert_port(port):
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            raise SystemExit(f"Cổng {port} đang được sử dụng.") from None


def halt(*_):
    global EXIT
    EXIT = True


def run(tag, tunnel):
    with LOCK.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Máy chủ đang chạy.") from None
        signal.signal(signal.SIGTERM, halt)
        signal.signal(signal.SIGINT, halt)
        update(tag, tunnel, "starting")
        children = []
        env = {
            **os.environ,
            "PYTHONPATH": str(ROOT / "backend"),
            "ZEIKAN_VPC": "1" if tunnel else "0",
        }

        def start(name, *args):
            # The Node binding and tunnel never need access to the database,
            # API login or any globally exported cloud credentials.
            child_env = env
            if name in ("Storage", "Tunnel"):
                child_env = {
                    key: env[key]
                    for key in (
                        "PATH",
                        "HOME",
                        "LANG",
                        "LC_ALL",
                        "TMPDIR",
                        "ZEIKAN_STATE",
                        "ZEIKAN_R2_PORT",
                    )
                    if key in env
                }
            p = subprocess.Popen(
                args, cwd=ROOT, stdin=subprocess.DEVNULL, env=child_env, start_new_session=True
            )
            children.append((name, p))
            print(name, "started", flush=True)

        def check():
            for name, p in children:
                if p.poll() is not None:
                    raise SystemExit(f"{name} đã dừng ({p.returncode}).")

        try:
            if tunnel:
                if not TOKEN.is_file() or TOKEN.stat().st_mode & 0o077:
                    raise SystemExit("Thiếu token Tunnel riêng tư.")
                if not (database_url().host or "").endswith(".neon.tech") or os.getenv(
                    "ZEIKAN_TEST_MODE"
                ):
                    raise SystemExit("Chỉ được mở Tunnel cho cấu hình Neon dev đã ghim.")
            if not (ROOT / "node_modules/swagger-ui-dist/swagger-ui-bundle.js").is_file():
                raise SystemExit("Chưa cài tài nguyên cho tài liệu API.")
            assert_port(8021)
            from sqlalchemy import text
            from zeikan.db import session

            with session() as db:
                if db.scalar(text("SELECT version_num FROM alembic_version")) != "0002":
                    raise SystemExit("Chạy Alembic trước khi mở dịch vụ.")
                if not db.scalar(text("SELECT EXISTS (SELECT 1 FROM app_users WHERE active)")):
                    raise SystemExit("Chưa có tài khoản cho API.")
            if settings().get("ZEIKAN_STORAGE", "local-r2") == "local-r2":
                assert_port(int(os.environ.get("ZEIKAN_R2_PORT", "18091")))
                start("Storage", "node", "infra/r2-local.mjs")
            for _ in range(80):
                check()
                if EXIT:
                    return
                try:
                    store().ready()
                    break
                except httpx.HTTPError:
                    time.sleep(0.2)
            else:
                raise SystemExit("Kho tệp chưa sẵn sàng.")
            pulse = STATE / "worker.pulse"
            pulse.unlink(missing_ok=True)
            start("Worker", sys.executable, "-m", "zeikan.worker")
            start(
                "API",
                sys.executable,
                "-m",
                "uvicorn",
                "zeikan.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                "8021",
                "--no-access-log",
                "--no-proxy-headers",
                "--no-server-header",
                "--no-use-colors",
                "--limit-concurrency",
                "32",
                "--timeout-keep-alive",
                "5",
                "--ws",
                "none",
            )
            for _ in range(100):
                check()
                if EXIT:
                    return
                if pulse.exists() and probe():
                    break
                time.sleep(0.2)
            else:
                raise SystemExit("Dịch vụ chưa sẵn sàng.")
            if tunnel:
                assert_port(20248)
                start(
                    "Tunnel",
                    "cloudflared",
                    "tunnel",
                    "--no-autoupdate",
                    "--metrics",
                    "127.0.0.1:20248",
                    "--loglevel",
                    "warn",
                    "--grace-period",
                    "3s",
                    "run",
                    "--token-file",
                    str(TOKEN),
                )
                with httpx.Client(timeout=1, trust_env=False) as http:
                    for _ in range(90):
                        check()
                        if EXIT:
                            return
                        try:
                            if http.get("http://127.0.0.1:20248/ready").status_code == 200:
                                break
                        except httpx.HTTPError:
                            pass
                        time.sleep(0.2)
                    else:
                        raise SystemExit("Tunnel chưa kết nối được Cloudflare.")
            update(tag, tunnel, "running")
            print(URL + "/docs", flush=True)
            while not EXIT:
                check()
                time.sleep(0.4)
        finally:
            for _, p in reversed(children):
                if p.poll() is None:
                    with contextlib.suppress(ProcessLookupError):
                        p.terminate()
            for _, p in reversed(children):
                try:
                    p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
            STATUS.unlink(missing_ok=True)
            print("Stack stopped.", flush=True)


def status():
    data = running()
    if not data:
        print("ZEIKAN đã dừng.")
        return False
    api = probe()
    print(
        "ZEIKAN",
        data["state"],
        "· API",
        URL + "/docs" if api else "unavailable",
        "· Tunnel",
        "enabled" if data.get("tunnel") else "disabled",
    )
    if api and data.get("tunnel"):
        try:
            with httpx.Client(timeout=2, trust_env=False) as http:
                print("Cloudflare connector", http.get("http://127.0.0.1:20248/ready").status_code)
        except httpx.HTTPError:
            print("Cloudflare connector unavailable")
    return api


def launch(tunnel):
    if running():
        status()
        raise SystemExit("Đã có tiến trình. Dừng trước khi đổi cấu hình.")
    if LOG.exists() and LOG.stat().st_size > 2000000:
        LOG.replace(STATE / "stack.previous.log")
    tag = uuid.uuid4().hex
    with LOG.open("ab") as log:
        child = subprocess.Popen(
            [sys.executable, str(SCRIPT), "run", "--tag", tag] + (["--tunnel"] if tunnel else []),
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    for _ in range(300):
        if child.poll() is not None:
            raise SystemExit("Khởi động lỗi. Xem nhật ký riêng tại .local/stack.log.")
        state = running()
        if state and state.get("tag") == tag and state["state"] == "running":
            status()
            return
        time.sleep(0.2)
    raise SystemExit("Chưa khởi động xong. Xem nhật ký riêng tại .local/stack.log.")


def stop():
    info = running()
    if not info:
        return
    if not info.get("pid"):
        raise SystemExit("Chưa nhận diện được tiến trình, giữ nguyên.")
    os.kill(info["pid"], signal.SIGTERM)
    for _ in range(125):
        if not running():
            print("Đã dừng ZEIKAN.")
            return
        time.sleep(0.2)
    raise SystemExit("Chưa dừng xong.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "start", "status", "stop"))
    parser.add_argument("--tunnel", action="store_true")
    parser.add_argument("--tag", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.command == "run":
        if not args.tag:
            os.execv(
                sys.executable,
                [sys.executable, str(SCRIPT), *sys.argv[1:], "--tag", uuid.uuid4().hex],
            )
        run(args.tag, args.tunnel)
    elif args.command == "start":
        launch(args.tunnel)
    elif args.command == "status":
        sys.exit(0 if status() else 1)
    else:
        stop()
