"""Hash password, token acak, dan pembatas percobaan login."""

import hashlib
import hmac
import secrets
import time
from threading import Lock

SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**14, 8, 1
# Tanpa huruf/angka yang mudah tertukar (0/O, 1/l/I).
PASSWORD_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"
MIN_PASSWORD_LENGTH = 8


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${_scrypt(password, salt).hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    salt_hex, digest_hex = stored_hash.split("$")
    digest = _scrypt(password, bytes.fromhex(salt_hex))
    return hmac.compare_digest(digest, bytes.fromhex(digest_hex))


def generate_password(length: int = 10) -> str:
    return "".join(secrets.choice(PASSWORD_ALPHABET) for _ in range(length))


def generate_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class LoginLimiter:
    """Mengunci sementara pasangan username + alamat IP yang gagal berulang kali."""

    def __init__(self, max_attempts: int, lock_seconds: int) -> None:
        self._max_attempts = max_attempts
        self._lock_seconds = lock_seconds
        self._failures: dict[str, list[float]] = {}
        self._lock = Lock()

    def is_locked(self, key: str) -> bool:
        with self._lock:
            return len(self._recent(key)) >= self._max_attempts

    def record_failure(self, key: str) -> None:
        with self._lock:
            self._failures[key] = [*self._recent(key), time.monotonic()]

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def _recent(self, key: str) -> list[float]:
        cutoff = time.monotonic() - self._lock_seconds
        recent = [moment for moment in self._failures.get(key, []) if moment > cutoff]
        if not recent:
            self._failures.pop(key, None)
        return recent
