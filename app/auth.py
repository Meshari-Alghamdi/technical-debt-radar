"""Login, roles, and password hashing (stdlib only — no extra dependency)."""
import hashlib
import os
from typing import Optional

from fastapi import HTTPException, Request
from sqlmodel import select

from .models import User, get_session

ROLES = ("developer", "lead", "manager")


def hash_password(password: str) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256 and a fresh random salt."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
    return salt.hex() + ":" + digest.hex()


def verify_password(password: str, stored: str) -> bool:
    """Check a password against a stored salt-and-hash pair."""
    salt_hex, digest_hex = stored.split(":", 1)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), 200_000)
    return digest.hex() == digest_hex


def current_user(request: Request) -> Optional[User]:
    """Return the signed-in user, or None when there is no valid session."""
    uid = request.session.get("user_id")
    if not uid:
        return None
    with get_session() as db:
        return db.get(User, uid)


def require_user(request: Request) -> User:
    """Return the signed-in user, or raise a redirect to the sign-in page."""
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=303, headers={"Location": "/login"})
    return user


def require_role(request: Request, *roles: str) -> User:
    """Return the signed-in user's role, enforcing the check on the server."""
    user = require_user(request)
    if user.role not in roles:
        raise HTTPException(status_code=403, detail=f"This action needs role: {', '.join(roles)}")
    return user


def create_user(username: str, name: str, password: str, role: str) -> User:
    """Create an account, refusing a username that is already taken."""
    if role not in ROLES:
        raise ValueError("unknown role")
    with get_session() as db:
        if db.exec(select(User).where(User.username == username)).first():
            raise ValueError("username already taken")
        user = User(username=username, name=name, password_hash=hash_password(password), role=role)
        db.add(user); db.commit(); db.refresh(user)
        return user


def authenticate(username: str, password: str) -> Optional[User]:
    """Return the user when the credentials are right, otherwise None."""
    with get_session() as db:
        user = db.exec(select(User).where(User.username == username)).first()
    if user and verify_password(password, user.password_hash):
        return user
    return None
