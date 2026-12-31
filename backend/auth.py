import os
import secrets
from datetime import datetime, timezone, timedelta
from uuid import UUID, uuid4

import jwt
import psycopg
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer
from pydantic import BaseModel, Field, SecretStr
from .db import connect

router = APIRouter(prefix="/auth")
bearer = HTTPBearer(auto_error=False)
hasher = PasswordHasher()
dummy = hasher.hash(secrets.token_urlsafe())
# Single-process local demo. Restarting invalidates all access tokens.
key = os.environ.get("RESOLVE_JWT_SECRET") or secrets.token_urlsafe(48)
if len(key) < 32:
    raise RuntimeError("Use at least 32 random bytes for RESOLVE_JWT_SECRET")


class Credentials(BaseModel):
    username: str = Field(pattern=r"^[a-zA-Z0-9_]{3,32}$")
    password: SecretStr = Field(min_length=12, max_length=128)


class Registration(Credentials):
    invite: SecretStr | None = Field(default=None, max_length=256)


def unauthorized():
    return HTTPException(401, "Sign in again", headers={"WWW-Authenticate": "Bearer"})


def identity(credentials=Depends(bearer)):
    if not credentials:
        raise unauthorized()
    try:
        payload = jwt.decode(credentials.credentials, key, algorithms=["HS256"],
                             issuer="resolveai", audience="case-api",
                             options={"require": ["exp", "iat", "sub", "jti"]})
        uid, sid = UUID(payload["sub"]), UUID(payload["jti"])
    except (jwt.InvalidTokenError, ValueError, TypeError, AttributeError):
        raise unauthorized()
    with connect() as conn:
        row = conn.execute("""
            SELECT a.id,a.username,s.id AS session_id FROM accounts a
            JOIN sessions s ON s.account_id=a.id
            WHERE a.id=%s AND s.id=%s AND s.expires_at>now()
        """, (uid, sid)).fetchone()
    if not row:
        raise unauthorized()
    return row


@router.post("/register", status_code=201)
def register(data: Registration):
    if os.getenv("RESOLVE_HOSTED") == "1" or os.getenv("RENDER") == "true":
        expected = os.getenv("RESOLVE_INVITE", "")
        supplied = data.invite.get_secret_value() if data.invite else ""
        if len(expected) < 32 or not secrets.compare_digest(expected.encode(), supplied.encode()):
            raise HTTPException(403, "A valid invitation is required")
    username = data.username.lower()
    hashed = hasher.hash(data.password.get_secret_value())
    try:
        with connect() as conn:
            conn.execute("INSERT INTO accounts(id,username,password_hash) VALUES (%s,%s,%s)",
                         (uuid4(), username, hashed))
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "Username unavailable")
    return {"username": username}


@router.post("/login")
def login(data: Credentials):
    from .guard import limits
    wait=limits.take(("login",data.username.lower()),5)
    if wait:
        raise HTTPException(429,"Please wait before signing in again.",headers={"Retry-After":str(wait)})
    with connect() as conn:
        user = conn.execute("SELECT * FROM accounts WHERE username=%s",
                            (data.username.lower(),)).fetchone()
        try:
            hasher.verify(user["password_hash"] if user else dummy, data.password.get_secret_value())
        except VerifyMismatchError:
            raise HTTPException(401, "Invalid username or password")
        if not user:
            raise HTTPException(401, "Invalid username or password")
        sid = uuid4()
        now = datetime.now(timezone.utc)
        expiration = now + timedelta(minutes=30)
        conn.execute("DELETE FROM sessions WHERE expires_at<=now()")
        conn.execute("INSERT INTO sessions(id,account_id,expires_at) VALUES (%s,%s,%s)",
                     (sid, user["id"], expiration))
        token = jwt.encode(dict(sub=str(user["id"]), jti=str(sid), iat=now, exp=expiration,
                                iss="resolveai", aud="case-api"), key, algorithm="HS256")
        return dict(access_token=token, token_type="bearer", expires_in=1800, username=user["username"])


@router.get("/me")
def me(user=Depends(identity)):
    return {"username": user["username"], "id": user["id"]}


@router.post("/logout")
def logout(user=Depends(identity)):
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE id=%s", (user["session_id"],))
    return {"signed_out": True}


@router.get("/sessions")
def sessions(user=Depends(identity)):
    with connect() as conn:
        return conn.execute('''SELECT id=%s AS current,expires_at FROM sessions
                WHERE account_id=%s AND expires_at>now() ORDER BY current DESC, expires_at DESC''',
                (user["session_id"],user["id"])).fetchall()


@router.post("/logout-others")
def logout_others(user=Depends(identity)):
    with connect() as conn:
        count=conn.execute('''DELETE FROM sessions WHERE account_id=%s AND id<>%s AND expires_at>now()''',
                           (user["id"],user["session_id"])).rowcount
    return {"revoked":count}
