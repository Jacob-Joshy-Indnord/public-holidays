"""Table models for the Referral Engine backend (RE-001).

This file defines the two tables behind the personal referral code. It has two
classes and one function. ReferralCode holds one row per user: the opaque user
id as primary key, the 8-character code under a unique index, and the creation
time; nothing else about the person is stored. ReferralCodeAudit is an
append-only trail with one time-stamped row for each action that creates a
referral code record. _block_referral_code_update() is a SQLAlchemy listener
that refuses any update of an existing ReferralCode row, because a code is
permanent once issued; the PostgreSQL migration enforces the same rule with a
trigger.
"""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, String, event, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

USER_ID_MAX_LENGTH = 64


class ReferralCode(Base):
    __tablename__ = "referral_codes"
    __table_args__ = (
        CheckConstraint("length(code) = 8", name="ck_referral_codes_code_length"),
    )

    user_id: Mapped[str] = mapped_column(String(USER_ID_MAX_LENGTH), primary_key=True)
    code: Mapped[str] = mapped_column(String(8), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ReferralCodeAudit(Base):
    __tablename__ = "referral_code_audit"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(USER_ID_MAX_LENGTH), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


@event.listens_for(ReferralCode, "before_update")
def _block_referral_code_update(mapper, connection, target):
    raise ValueError("a referral code is permanent and cannot be changed")
