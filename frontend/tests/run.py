"""Run the web journeys against a disposable, loopback-only API, PG cluster and R2."""

import os
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
sys.path.insert(0, str(ROOT))
from scripts.check import local_port, postgres_tools  # noqa: E402


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def wait_ready(port, path, child, headers=None):
    with httpx.Client(timeout=1, trust_env=False, headers=headers) as client:
        for _ in range(100):
            if child.poll() is not None:
                raise SystemExit(f"Test server stopped on port {port}")
            try:
                if client.get(f"http://127.0.0.1:{port}{path}").is_success:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.15)
    raise SystemExit(f"Test server unavailable on port {port}")


def run():
    os.umask(0o077)
    pg = postgres_tools()
    with tempfile.TemporaryDirectory(prefix="zeikan-web-", dir="/tmp") as tmp, ExitStack() as stack:
        state, cluster = Path(tmp) / "state", Path(tmp) / "pg"
        url = "postgresql:///zeikan_web_test?host=" + tmp
        r2, api, web = local_port(), local_port(), local_port()
        env = {
            k: os.environ[k]
            for k in ("HOME", "PATH", "LANG", "TMPDIR", "LC_ALL", "TESSDATA_PREFIX")
            if k in os.environ
        }
        env.update(
            PYTHONPATH=str(ROOT / "backend"),
            ZEIKAN_STATE=str(state),
            ZEIKAN_STORAGE="local-r2",
            ZEIKAN_TEST_MODE="local",
            ZEIKAN_R2_PORT=str(r2),
            DATABASE_URL=url,
            DATABASE_URL_UNPOOLED=url,
        )

        def command(*args):
            subprocess.run(args, env=env, cwd=ROOT, check=True, stdout=subprocess.DEVNULL)

        def service(*args, cwd=ROOT, variables=env):
            proc = subprocess.Popen(args, cwd=cwd, env=variables, stdout=subprocess.DEVNULL)
            stack.callback(stop, proc)
            return proc

        command(sys.executable, "-m", "zeikan.bootstrap", "files")
        command(pg / "initdb", "-D", cluster, "--locale=C", "--encoding=UTF8", "--auth=trust")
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
        )
        stack.callback(command, pg / "pg_ctl", "-D", cluster, "-m", "fast", "-w", "stop")
        command(pg / "createdb", "-h", tmp, "zeikan_web_test")
        command(sys.executable, "-m", "alembic", "upgrade", "head")
        command(sys.executable, "-m", "zeikan.bootstrap", "user")
        mf = service("node", "infra/r2-local.mjs")
        auth = "Bearer " + (state / "r2.token").read_text().strip()
        wait_ready(r2, "/health", mf, {"Authorization": auth})
        service(sys.executable, "-m", "zeikan.worker")
        server = service(
            sys.executable,
            "-m",
            "uvicorn",
            "zeikan.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(api),
            "--log-level",
            "warning",
        )
        wait_ready(api, "/health", server)
        browser_env = {k: env[k] for k in ("HOME", "PATH", "LANG", "TMPDIR", "LC_ALL") if k in env}
        bin_dir = FRONTEND / "node_modules" / ".bin"
        vite = service(
            bin_dir / "vite",
            "--host",
            "127.0.0.1",
            "--port",
            str(web),
            "--strictPort",
            "--bypass-lock",
            cwd=FRONTEND,
            variables={**browser_env, "ZEIKAN_E2E_API_PORT": str(api)},
        )
        wait_ready(web, "/", vite)
        browser_env.update(
            ZEIKAN_E2E_URL=f"http://127.0.0.1:{web}",
            ZEIKAN_E2E_LOGIN=str(state / "login.json"),
        )
        return subprocess.call(
            [bin_dir / "playwright", "test", *sys.argv[1:]],
            cwd=FRONTEND,
            env=browser_env,
        )


if __name__ == "__main__":
    sys.exit(run())
