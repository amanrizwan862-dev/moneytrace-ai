import hashlib
import secrets

from pwdlib import PasswordHash


SESSION_COOKIE = "moneytrace_session"
BROWSER_SESSION_SECONDS = 12 * 60 * 60
REMEMBERED_SESSION_SECONDS = 7 * 24 * 60 * 60
password_hash = PasswordHash.recommended()
dummy_hash = password_hash.hash(secrets.token_urlsafe(32))


def digest_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
