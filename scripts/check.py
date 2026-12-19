"""Repeatable PostgreSQL and local R2 integration tests, without using the installed Neon account."""

import argparse
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def postgres_tools():
    choices = [
        os.getenv("PG_BIN"),
        "/opt/homebrew/opt/postgresql@17/bin",
        "/usr/local/opt/postgresql@17/bin",
    ]
    init = shutil.which("initdb")
    if init:
        choices.append(Path(init).parent)
    for folder in choices:
        if folder and (Path(folder) / "initdb").is_file():
            return Path(folder)
    raise SystemExit("Cần PostgreSQL 17. Có thể chỉ định biến PG_BIN.")


def local_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def run(samples):
    os.umask(0o077)
    pg = postgres_tools()
    with tempfile.TemporaryDirectory(prefix="zeikan-check-", dir="/tmp") as tmp:
        state = Path(tmp) / "state"
        cluster = Path(tmp) / "pg"
        url = "postgresql:///zeikan_test?host=" + tmp
        port = local_port()
        env = {
            k: os.environ[k]
            for k in ("HOME", "PATH", "LANG", "TMPDIR", "TESSDATA_PREFIX", "LC_ALL")
            if k in os.environ
        }
        env.update(
            PYTHONPATH=str(ROOT / "backend"),
            ZEIKAN_STATE=str(state),
            ZEIKAN_STORAGE="local-r2",
            ZEIKAN_TEST_MODE="local",
            ZEIKAN_SAMPLES="1" if samples else "0",
            ZEIKAN_R2_PORT=str(port),
            DATABASE_URL=url,
            DATABASE_URL_UNPOOLED=url,
        )

        def command(*args, quiet=False):
            return subprocess.run(
                args, cwd=ROOT, env=env, check=True, stdout=subprocess.DEVNULL if quiet else None
            )

        def python(*args):
            return command(sys.executable, "-m", *args)

        python("zeikan.bootstrap", "files")
        command(
            pg / "initdb",
            "-D",
            cluster,
            "--locale=C",
            "--encoding=UTF8",
            "--auth=trust",
            quiet=True,
        )
        command(
            pg / "pg_ctl",
            "-D",
            cluster,
            "-o",
            f"-k {tmp} -c listen_addresses='' -c unix_socket_permissions=0700",
            "-l",
            Path(tmp) / "postgres.log",
            "-w",
            "start",
            quiet=True,
        )
        mf = None
        try:
            command(pg / "createdb", "-h", tmp, "zeikan_test")
            python("alembic", "upgrade", "head")
            python("alembic", "check")
            mf = subprocess.Popen(["node", "infra/r2-local.mjs"], cwd=ROOT, env=env)
            with httpx.Client(
                timeout=1,
                trust_env=False,
                headers={"Authorization": "Bearer " + (state / "r2.token").read_text().strip()},
            ) as client:
                for _ in range(60):
                    if mf.poll() is not None:
                        raise SystemExit("Kho tệp thử nghiệm đã dừng.")
                    try:
                        response = client.get(f"http://127.0.0.1:{port}/health")
                        if response.status_code == 204:
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(0.2)
                else:
                    raise SystemExit("Không kết nối được kho tệp thử nghiệm.")
            python(
                "pytest",
                "-q",
                "--tb=short",
                *(["-s"] if samples else ["--ignore=backend/tests/test_samples.py"]),
            )
            command("node", "--test", "infra/gateway.test.mjs")
        finally:
            if mf and mf.poll() is None:
                mf.terminate()
                try:
                    mf.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    mf.kill()
                    mf.wait()
            command(pg / "pg_ctl", "-D", cluster, "-m", "fast", "-w", "stop", quiet=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--samples",
        action="store_true",
        help="Đọc thêm hai thư mục INPUTS trên máy, chỉ in số lượng.",
    )
    try:
        run(parser.parse_args().samples)
    except subprocess.CalledProcessError as ex:
        sys.exit(ex.returncode)
