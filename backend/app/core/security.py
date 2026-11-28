"""Password hashing and signed sign-in tokens (standard library only).

MVC role: infrastructure. Passwords are stored as salted scrypt hashes and are
never returned by the API. Tokens are standard HS256 JWTs, so no extra Python
package is needed and existing installs keep working without reinstalling.
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from functools import lru_cache

from app.core.config import BACKEND_DIR, settings

_N, _R, _P = 2**14, 8, 1
_MAXMEM = 64 * 1024 * 1024
SECRET_FILE = BACKEND_DIR / ".secret_key"


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64d(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


# --------------------------------------------------------------------------- #
# Passwords
# --------------------------------------------------------------------------- #
def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=_N, r=_R, p=_P, maxmem=_MAXMEM, dklen=32
    )
    return f"scrypt${_N}${_R}${_P}${_b64e(salt)}${_b64e(digest)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = _b64d(digest)
        candidate = hashlib.scrypt(
            password.encode("utf-8"),
            salt=_b64d(salt),
            n=int(n),
            r=int(r),
            p=int(p),
            maxmem=_MAXMEM,
            dklen=len(expected),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(candidate, expected)


@lru_cache(maxsize=1)
def dummy_hash() -> str:
    """Checked when an email is unknown so both failures take the same time."""
    return hash_password(secrets.token_urlsafe(12))


# --------------------------------------------------------------------------- #
# Tokens
# --------------------------------------------------------------------------- #
@lru_cache(maxsize=1)
def _secret() -> bytes:
    if settings.secret_key.strip():
        return settings.secret_key.strip().encode("utf-8")
    if SECRET_FILE.is_file():
        stored = SECRET_FILE.read_text(encoding="utf-8").strip()
        if stored:
            return stored.encode("utf-8")
    generated = secrets.token_urlsafe(48)
    SECRET_FILE.write_text(generated, encoding="utf-8")
    return generated.encode("utf-8")


def _sign(signing_input: str) -> str:
    return _b64e(hmac.new(_secret(), signing_input.encode("ascii"), hashlib.sha256).digest())


def create_access_token(user_id: int) -> str:
    now = int(time.time())
    header = _b64e(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _b64e(
        json.dumps(
            {"sub": str(user_id), "iat": now, "exp": now + settings.token_ttl_minutes * 60}
        ).encode()
    )
    signing_input = f"{header}.{payload}"
    return f"{signing_input}.{_sign(signing_input)}"


def decode_access_token(token: str) -> int | None:
    """Return the user id inside a valid, unexpired token, otherwise None."""
    try:
        header, payload, signature = token.split(".")
        if not hmac.compare_digest(_sign(f"{header}.{payload}"), signature):
            return None
        if json.loads(_b64d(header)).get("alg") != "HS256":
            return None
        claims = json.loads(_b64d(payload))
        if int(claims["exp"]) < time.time():
            return None
        return int(claims["sub"])
    except (ValueError, KeyError, TypeError):
        return None
