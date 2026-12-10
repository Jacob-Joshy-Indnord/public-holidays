"""Tests for task-22zWGrim6ls "Generate referral code" (RE-001).

Each test group maps to one acceptance scenario of the task. The format tests
(test_generated_code_*) check that a code is exactly 8 characters from the
unambiguous alphabet and that the alphabet leaves out look-alike characters.
The guessability tests (test_codes_for_sequential_user_ids_*,
test_generator_*) check that codes for sequential user ids are not ordered by,
correlated with, or reproducible from the user id, and that the generator
draws from the operating system CSPRNG. The permanence tests
(test_same_code_*, test_no_two_users_*, test_collision_*, test_code_cannot_*,
test_concurrent_*) check repeat requests, uniqueness, collision retry and
immutability. A final test checks the creation audit event.
"""

import inspect
import threading

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import referral_codes
from app.models import ReferralCode, ReferralCodeAudit
from app.referral_codes import (
    CODE_ALPHABET,
    CODE_LENGTH,
    ReferralCodeGenerationError,
    generate_code,
    get_or_create_referral_code,
)

AMBIGUOUS_CHARACTERS = set("0O1IL")


def _spearman(values):
    """Rank correlation between position (the user id order) and value."""
    n = len(values)
    order = sorted(range(n), key=lambda i: values[i])
    ranks = [0] * n
    for rank, index in enumerate(order):
        ranks[index] = rank
    d_squared = sum((i - ranks[i]) ** 2 for i in range(n))
    return 1 - (6 * d_squared) / (n * (n * n - 1))


# --- Scenario: Code format is valid -----------------------------------------


def test_generated_code_is_exactly_eight_characters():
    for _ in range(500):
        assert len(generate_code()) == CODE_LENGTH == 8


def test_generated_code_uses_only_the_unambiguous_alphabet():
    for _ in range(500):
        assert set(generate_code()) <= set(CODE_ALPHABET)


def test_alphabet_has_no_look_alike_characters():
    assert not AMBIGUOUS_CHARACTERS & set(CODE_ALPHABET)
    assert CODE_ALPHABET == CODE_ALPHABET.upper()
    assert len(set(CODE_ALPHABET)) == len(CODE_ALPHABET)
    assert CODE_ALPHABET.isalnum()


def test_persisted_code_for_a_user_has_valid_format(db_session):
    code = get_or_create_referral_code(db_session, "user-1")
    assert len(code) == 8
    assert set(code) <= set(CODE_ALPHABET)


# --- Scenario: Code is not guessable from user id ---------------------------


def test_generator_takes_no_user_input():
    assert list(inspect.signature(generate_code).parameters) == []


def test_generator_draws_from_the_system_csprng(monkeypatch):
    calls = []

    def fake_choice(sequence):
        calls.append(sequence)
        return sequence[0]

    monkeypatch.setattr(referral_codes.secrets, "choice", fake_choice)
    assert generate_code() == CODE_ALPHABET[0] * 8
    assert calls == [CODE_ALPHABET] * 8


def test_codes_for_sequential_user_ids_are_not_ordered_by_user_id(db_session):
    codes = [get_or_create_referral_code(db_session, str(n)) for n in range(1, 501)]
    assert codes != sorted(codes)
    assert codes != sorted(codes, reverse=True)
    # A code derived from or ordered by the id would give |rho| close to 1.
    # For independent random codes rho has a standard deviation of ~0.045.
    assert abs(_spearman(codes)) < 0.25


def test_codes_for_sequential_user_ids_cannot_be_derived_from_user_id(
    settings,
):
    from sqlalchemy.orm import sessionmaker

    from app.db import create_db_engine, create_schema

    def codes_in_fresh_database():
        engine = create_db_engine(settings.database_url)
        create_schema(engine)
        with sessionmaker(bind=engine)() as session:
            return [get_or_create_referral_code(session, str(n)) for n in range(1, 51)]

    first, second = codes_in_fresh_database(), codes_in_fresh_database()
    # A deterministic function of the user id would reproduce the same codes.
    assert all(a != b for a, b in zip(first, second))


# --- Scenario: Code is permanent and unique ---------------------------------


def test_same_code_is_returned_on_repeated_requests(db_session, session_factory):
    first = get_or_create_referral_code(db_session, "user-1")
    for _ in range(5):
        assert get_or_create_referral_code(db_session, "user-1") == first
    # Also across a separate session, i.e. it was persisted, not cached.
    with session_factory() as other_session:
        assert get_or_create_referral_code(other_session, "user-1") == first
        rows = other_session.scalars(select(ReferralCode)).all()
    assert [(row.user_id, row.code) for row in rows] == [("user-1", first)]


def test_no_two_users_share_a_code(db_session):
    codes = [get_or_create_referral_code(db_session, f"user-{n}") for n in range(300)]
    assert len(set(codes)) == 300


def test_database_rejects_a_duplicate_code(db_session):
    code = get_or_create_referral_code(db_session, "user-1")
    db_session.add(ReferralCode(user_id="user-2", code=code))
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_collision_with_another_users_code_is_retried(db_session, monkeypatch):
    taken = get_or_create_referral_code(db_session, "user-1")
    candidates = iter([taken, taken, "ZZZZ2222"])
    monkeypatch.setattr(referral_codes, "generate_code", lambda: next(candidates))
    assert get_or_create_referral_code(db_session, "user-2") == "ZZZZ2222"
    assert get_or_create_referral_code(db_session, "user-1") == taken


def test_collision_retries_are_bounded(db_session, monkeypatch):
    taken = get_or_create_referral_code(db_session, "user-1")
    monkeypatch.setattr(referral_codes, "generate_code", lambda: taken)
    with pytest.raises(ReferralCodeGenerationError):
        get_or_create_referral_code(db_session, "user-2")
    assert db_session.scalars(select(ReferralCode)).all()[0].user_id == "user-1"


def test_code_cannot_be_changed_once_persisted(db_session):
    original = get_or_create_referral_code(db_session, "user-1")
    row = db_session.get(ReferralCode, "user-1")
    row.code = "AAAA2222"
    with pytest.raises(ValueError):
        db_session.commit()
    db_session.rollback()
    assert get_or_create_referral_code(db_session, "user-1") == original


def test_concurrent_first_requests_yield_one_code(tmp_path):
    from sqlalchemy.orm import sessionmaker

    from app.db import create_db_engine, create_schema

    engine = create_db_engine(f"sqlite:///{tmp_path / 'referrals.db'}")
    create_schema(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    results, errors = [], []
    barrier = threading.Barrier(8)

    def request_code():
        try:
            barrier.wait()
            with factory() as session:
                results.append(get_or_create_referral_code(session, "user-1"))
        except Exception as error:  # pragma: no cover - reported below
            errors.append(error)

    threads = [threading.Thread(target=request_code) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    assert len(results) == 8 and len(set(results)) == 1
    with factory() as session:
        assert len(session.scalars(select(ReferralCode)).all()) == 1
    engine.dispose()


@pytest.mark.parametrize("bad_user_id", ["", "   ", None, "x" * 65])
def test_invalid_user_id_is_rejected(db_session, bad_user_id):
    with pytest.raises(ValueError):
        get_or_create_referral_code(db_session, bad_user_id)


# --- Audit trail -------------------------------------------------------------


def test_code_creation_writes_exactly_one_audit_event(db_session):
    get_or_create_referral_code(db_session, "user-1")
    get_or_create_referral_code(db_session, "user-1")
    events = db_session.scalars(select(ReferralCodeAudit)).all()
    assert len(events) == 1
    assert events[0].user_id == "user-1"
    assert events[0].action == "referral_code.created"
    assert events[0].occurred_at is not None
