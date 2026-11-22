from datetime import datetime, timezone
from hashlib import sha256
from hmac import compare_digest, digest
from secrets import token_bytes, token_urlsafe
import re

from cryptography.exceptions import InvalidKey
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

SESSION_COOKIE = "eah_session"
SESSION_TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def hash_password(password: str) -> str:
    return Argon2id(
        salt=token_bytes(16), length=32, iterations=2, lanes=1, memory_cost=19456,
    ).derive_phc_encoded(password.encode("utf-8"))


# Verify an equal-cost hash when the username is unknown.
DUMMY_PASSWORD_HASH = hash_password(token_urlsafe(32))


def verify_password(password: str, password_hash: str) -> bool:
    try:
        Argon2id.verify_phc_encoded(password.encode("utf-8"), password_hash)
        return True
    except (InvalidKey, ValueError):
        return False


def make_session_token() -> str:
    return token_urlsafe(32)


def token_digest(token: str | None) -> str | None:
    if token is None or SESSION_TOKEN.fullmatch(token) is None:
        return None
    return sha256(token.encode("ascii")).hexdigest()


def csrf_token(token: str) -> str:
    return digest(token.encode("ascii"), b"enterprise-ai-hub/csrf/v1", "sha256").hex()


def csrf_matches(token: str, received: str | None) -> bool:
    return bool(received and received.isascii() and compare_digest(csrf_token(token), received))
