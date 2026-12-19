import secrets
from collections import defaultdict, deque
from datetime import timedelta
from hashlib import sha256
from ipaddress import ip_address
from threading import Lock
from time import monotonic
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from zeikan.config import settings
from zeikan.contracts import LoginIn, LoginOut
from zeikan.db import get_db
from zeikan.models import Login, Organization, User, now
from zeikan.responses import Account

router = APIRouter(prefix="/auth", tags=["Phiên làm việc"])
DB = Annotated[Session, Depends(get_db)]
Credential = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]
hasher = PasswordHasher()
dummy_password = hasher.hash(secrets.token_urlsafe())
attempts = defaultdict(deque)
lock = Lock()
TTL = 8 * 60 * 60


def digest(s: str):
    return sha256(s.encode()).hexdigest()


def deny():
    raise HTTPException(
        401, "Phiên không hợp lệ hoặc đã hết hạn.", headers={"WWW-Authenticate": "Bearer"}
    )


def current_user(db: DB, token: Credential) -> User:
    if not token or len(token.credentials) != 54 or not token.credentials.isascii():
        deny()
    user = db.scalar(
        select(User)
        .join(Login)
        .where(
            Login.token_hash == digest(token.credentials),
            Login.expires_at > now(),
            User.active.is_(True),
        )
    )
    if not user:
        deny()
    # Release pooled connections before parsing uploads or waiting on object storage.
    db.commit()
    return user


Actor = Annotated[User, Depends(current_user)]


def editor(actor: Actor):
    if actor.role != "editor":
        raise HTTPException(403, "Cần quyền chỉnh sửa hồ sơ.")
    return actor


Editor = Annotated[User, Depends(editor)]


def throttle(key: str, limit: int, period: float):
    t = monotonic()
    with lock:
        if key not in attempts and len(attempts) >= 4096:
            expired = [k for k, values in attempts.items() if not values or t - values[-1] >= 60]
            for k in expired:
                del attempts[k]
            if len(attempts) >= 4096:
                raise HTTPException(429, "Vui lòng thử lại sau.")
        bucket = attempts[key]
        while bucket and t - bucket[0] >= period:
            bucket.popleft()
        if len(bucket) >= limit:
            raise HTTPException(
                429, "Vui lòng thử lại sau.", headers={"Retry-After": str(int(period))}
            )
        bucket.append(t)


@router.post("/login", response_model=LoginOut)
def login(req: LoginIn, request: Request, db: DB):
    client = request.client.host if request.client else "local"
    if client == "127.0.0.1" and settings().get("ZEIKAN_VPC") == "1":
        try:
            client = str(ip_address(request.headers.get("x-zeikan-client", "")))
        except ValueError:
            pass
    throttle("login:" + client, 12, 60)
    throttle("logins", 60, 60)
    user = db.scalar(
        select(User)
        .join(Organization)
        .where(
            Organization.slug == req.workspace, User.username == req.username, User.active.is_(True)
        )
    )
    try:
        hasher.verify(
            user.password_hash if user else dummy_password, req.password.get_secret_value()
        )
    except (VerificationError, InvalidHashError):
        raise HTTPException(401, "Sai thông tin đăng nhập.") from None
    if user is None:
        deny()
    value = secrets.token_urlsafe(40)
    db.execute(delete(Login).where(Login.expires_at <= now()))
    db.add(
        Login(token_hash=digest(value), user_id=user.id, expires_at=now() + timedelta(seconds=TTL))
    )
    db.commit()
    return LoginOut(access_token=value, expires_in=TTL)


@router.get("/me", response_model=Account)
def profile(actor: Actor):
    return dict(id=actor.id, username=actor.username, organization_id=actor.org_id, role=actor.role)


@router.post("/logout", status_code=204)
def logout(actor: Actor, token: Credential, db: DB):
    db.execute(
        delete(Login).where(
            Login.token_hash == digest(token.credentials), Login.user_id == actor.id
        )
    )
    db.commit()
