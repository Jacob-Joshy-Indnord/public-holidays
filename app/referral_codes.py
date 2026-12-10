"""Referral code generation and lookup (task-22zWGrim6ls, RE-001).

This file creates the permanent personal referral code. It has one exception
class and two functions. generate_code() returns 8 characters drawn one by one
from the operating system CSPRNG out of an unambiguous alphabet (digits 2-9
and capital letters without I, L and O); it takes no arguments, so a code can
never be derived from a user id. get_or_create_referral_code() returns the
user's stored code, or on first request stores a new one together with an
audit event and commits; the unique index guards against shared codes, a
collision is retried a bounded number of times, and a concurrent first request
resolves to the one stored row. ReferralCodeGenerationError signals exhausted
retries.
"""

import secrets

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import USER_ID_MAX_LENGTH, ReferralCode, ReferralCodeAudit

# No 0/O, 1/I/L: characters that are easily confused when read or typed.
CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
CODE_LENGTH = 8
MAX_GENERATION_ATTEMPTS = 10
AUDIT_ACTION_CREATED = "referral_code.created"


class ReferralCodeGenerationError(RuntimeError):
    """No free code was found within the allowed number of attempts."""


def generate_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


def get_or_create_referral_code(session: Session, user_id: str) -> str:
    """Return the user's permanent code, creating and committing it if absent."""
    if (
        not isinstance(user_id, str)
        or not user_id.strip()
        or len(user_id) > USER_ID_MAX_LENGTH
    ):
        raise ValueError("user_id must be a non-empty string of at most 64 characters")

    existing = session.get(ReferralCode, user_id)
    if existing is not None:
        return existing.code

    for _ in range(MAX_GENERATION_ATTEMPTS):
        code = generate_code()
        session.add(ReferralCode(user_id=user_id, code=code))
        session.add(ReferralCodeAudit(user_id=user_id, action=AUDIT_ACTION_CREATED))
        try:
            session.commit()
            return code
        except IntegrityError:
            session.rollback()
            # Either a concurrent request stored this user's code first, or the
            # candidate collided with another user's code and we try again.
            existing = session.get(ReferralCode, user_id)
            if existing is not None:
                return existing.code

    raise ReferralCodeGenerationError(
        f"no unique referral code found after {MAX_GENERATION_ATTEMPTS} attempts"
    )
