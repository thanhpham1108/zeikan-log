"""Prepare local private files, pin the non-default endpoint and provision the first user."""

import json
import os
import secrets
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values
from sqlalchemy import select

from zeikan.config import ROOT, STATE


def private_file(path: Path, data: str):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        f.write(data)


def init_files():
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not (STATE / "r2.token").exists():
        private_file(STATE / "r2.token", secrets.token_urlsafe(40))
    if "DATABASE_URL" in os.environ or (STATE / "settings.env").exists():
        return
    env = dotenv_values(ROOT / ".env.local")
    ctx = json.loads((ROOT / ".neon").read_text())
    if env.get("NEON_BRANCH") != "zeikan-dev" or ctx["branch"] not in (
        env["NEON_BRANCH_ID"],
        env["NEON_BRANCH"],
    ):
        raise SystemExit("Chọn nhánh Neon zeikan-dev trước khi khởi tạo.")

    def neon(*args):
        return json.loads(subprocess.check_output(["neon", *args, "-o", "json"], cwd=ROOT))

    if neon("orgs", "get", ctx["orgId"]).get("plan") != "free":
        raise SystemExit("Bản phát triển chỉ tự cấu hình trên Neon Free.")
    branch = neon("branches", "get", ctx["branch"], "--project-id", ctx["projectId"])
    if (
        branch["default"]
        or branch.get("protected")
        or branch["name"] != env["NEON_BRANCH"]
        or branch["id"] != env["NEON_BRANCH_ID"]
    ):
        raise SystemExit("Từ chối sử dụng nhánh chính hoặc được bảo vệ.")
    endpoints = neon(
        "postgres", "computes", "list", "--branch", ctx["branch"], "--project-id", ctx["projectId"]
    )
    host = urlsplit(env["DATABASE_URL_UNPOOLED"]).hostname
    if not any(i["host"] == host and i["branch_id"] == branch["id"] for i in endpoints):
        raise SystemExit("Sai endpoint phát triển.")
    private_file(
        STATE / "settings.env",
        f"ZEIKAN_DEV_BRANCH_ID={branch['id']}\nZEIKAN_DEV_ENDPOINT={host.split('.')[0]}\nZEIKAN_DEV_HOST={host}\n",
    )


def init_account():
    from argon2 import PasswordHasher

    from zeikan.db import session
    from zeikan.models import Organization, User

    path = STATE / "login.json"
    with session() as db:
        org = db.scalar(select(Organization).where(Organization.slug == "zeikan"))
        if org is None:
            org = Organization(slug="zeikan", name="ZEIKAN")
            db.add(org)
            db.flush()
        account = db.scalar(select(User).where(User.org_id == org.id, User.username == "manager"))
        if account:
            print("Existing account unchanged.")
            return
        if not path.exists():
            private_file(
                path,
                json.dumps(
                    {
                        "workspace": org.slug,
                        "username": "manager",
                        "password": secrets.token_urlsafe(28),
                    },
                    indent=2,
                )
                + "\n",
            )
        creds = json.loads(path.read_text())
        db.add(
            User(
                org_id=org.id,
                username="manager",
                password_hash=PasswordHasher().hash(creds["password"]),
            )
        )
        db.commit()
    print("Private login file written to the local state directory.")


if __name__ == "__main__":
    if sys.argv[1:] == ["files"]:
        init_files()
    elif sys.argv[1:] == ["user"]:
        init_account()
    else:
        raise SystemExit("Use files or user.")
