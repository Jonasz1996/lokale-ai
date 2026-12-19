"""Password hashing (scrypt), session tokens and TOTP (RFC 6238), standard library only."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import threading
import time

_N, _R, _P = 2**14, 8, 1
# Each scrypt hash needs 128*N*r bytes (16 MiB). Limit how many run at once, so a burst of login
# attempts cannot push the service over its memory limit.
_HASH_SLOTS = threading.BoundedSemaphore(3)


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    with _HASH_SLOTS:
        return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, dklen=32, maxmem=256 * 1024 * 1024)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = _scrypt(password, salt, _N, _R, _P)
    return f"scrypt${_N}${_R}${_P}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, n, r, p, salt_b64, dk_b64 = stored.split("$")
        if algo != "scrypt":
            return False
        dk = _scrypt(password, base64.b64decode(salt_b64), int(n), int(r), int(p))
        return hmac.compare_digest(dk, base64.b64decode(dk_b64))
    except (ValueError, TypeError):
        return False


def token_hash(token: str) -> str:
    """Sessions are stored by hash: a copy of the database does not hand out live sessions."""
    return hashlib.sha256(token.encode()).hexdigest()


def new_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _hotp(secret: str, counter: int, digits: int = 6) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % (10**digits)
    return str(code).zfill(digits)


def totp_now(secret: str, at: float | None = None) -> str:
    return _hotp(secret, int((at or time.time()) // 30))


def totp_counter(secret: str, code: str, window: int = 1, after: int = 0) -> int | None:
    """The time step a code belongs to, or None. Steps at or before `after` are refused (replay)."""
    code = (code or "").strip().replace(" ", "")
    if len(code) != 6 or not code.isascii() or not code.isdigit():
        return None
    now = int(time.time() // 30)
    for step in range(now - window, now + window + 1):
        if step > after and hmac.compare_digest(_hotp(secret, step), code):
            return step
    return None


def verify_totp(secret: str, code: str, window: int = 1) -> bool:
    return totp_counter(secret, code, window) is not None


def totp_uri(secret: str, username: str, issuer: str = "Lokale AI") -> str:
    from urllib.parse import quote

    return f"otpauth://totp/{quote(issuer)}:{quote(username)}?secret={secret}&issuer={quote(issuer)}"
