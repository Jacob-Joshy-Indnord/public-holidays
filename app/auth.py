"""Signed session tokens identifying the signed-in user (RE-001).

This file is the seam between the referral endpoints and the product's sign-in
system. It has one exception class and three functions. issue_session_token()
creates a token of the form v1.<user id>.<expiry>.<signature>, signed with
HMAC-SHA256 under the session secret. verify_session_token() checks the
format, recomputes the signature in constant time, checks the expiry, and
returns the user id; any defect raises InvalidSessionError. current_user_id()
builds the FastAPI dependency that reads the token from the Authorization
bearer header or the session cookie and answers 401 when it is missing or
invalid, so referral data is only served to an authenticated user.
"""

import base64
import binascii
import hashlib
import hmac
import time

from fastapi import HTTPException, Request, status

TOKEN_VERSION = "v1"
DEFAULT_TTL_SECONDS = 3600


class InvalidSessionError(Exception):
    """The session token is missing, malformed, forged or expired."""


def _sign(payload: str, secret: str) -> str:
    return hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()


def issue_session_token(
    user_id: str,
    secret: str,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
    now: float | None = None,
) -> str:
    expires_at = int((time.time() if now is None else now) + ttl_seconds)
    encoded_user = base64.urlsafe_b64encode(user_id.encode()).decode().rstrip("=")
    payload = f"{TOKEN_VERSION}.{encoded_user}.{expires_at}"
    return f"{payload}.{_sign(payload, secret)}"


def verify_session_token(token: str | None, secret: str, now: float | None = None) -> str:
    if not isinstance(token, str):
        raise InvalidSessionError("no session token")
    parts = token.split(".")
    if len(parts) != 4 or parts[0] != TOKEN_VERSION:
        raise InvalidSessionError("malformed session token")
    _, encoded_user, expires_at, signature = parts
    expected = _sign(f"{TOKEN_VERSION}.{encoded_user}.{expires_at}", secret)
    if not hmac.compare_digest(signature.encode(), expected.encode()):
        raise InvalidSessionError("bad session signature")
    try:
        padding = "=" * (-len(encoded_user) % 4)
        user_id = base64.urlsafe_b64decode(encoded_user + padding).decode()
        expiry = int(expires_at)
    except (binascii.Error, UnicodeDecodeError, ValueError) as error:
        raise InvalidSessionError("malformed session token") from error
    if (time.time() if now is None else now) >= expiry:
        raise InvalidSessionError("session expired")
    if not user_id:
        raise InvalidSessionError("malformed session token")
    return user_id


def current_user_id(secret: str, cookie_name: str):
    def dependency(request: Request) -> str:
        header = request.headers.get("authorization", "")
        scheme, _, bearer = header.partition(" ")
        token = bearer if scheme.lower() == "bearer" and bearer else None
        if token is None:
            token = request.cookies.get(cookie_name)
        try:
            return verify_session_token(token, secret)
        except InvalidSessionError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Sign in to see your referral link.",
                headers={"WWW-Authenticate": "Bearer"},
            ) from None

    return dependency
