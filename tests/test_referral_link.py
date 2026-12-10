"""Tests for task-e7yufaACzKM "Build referral link" (RE-001).

The link tests (test_link_is_built_*, test_link_builder_rejects_*) check the
pure link builder. The screen and API tests (test_referral_screen_*,
test_referral_link_api_*) cover the scenario "Link contains the code": a
signed-in user opening the referral screen sees a link built from their own
permanent code, and requests without a valid session are refused. The session
tests (test_session_token_*) check that forged, expired and malformed tokens
are rejected. The browser test (test_clicking_copy_places_link_on_clipboard)
covers "Link can be copied" by clicking the copy button in headless Chromium
and reading the system clipboard back. live_server() and browser_page() are
its fixtures.
"""

import re
import socket
import threading
import time

import pytest
import uvicorn
from sqlalchemy import select

from app.auth import InvalidSessionError, issue_session_token, verify_session_token
from app.models import ReferralCode
from app.referral_codes import CODE_ALPHABET
from app.referral_links import build_referral_link
from tests.conftest import TEST_LINK_BASE_URL, TEST_SESSION_SECRET

LINK_PATTERN = re.compile(
    re.escape(TEST_LINK_BASE_URL) + r"/r/([" + CODE_ALPHABET + r"]{8})"
)


def _stored_code(session_factory, user_id):
    with session_factory() as session:
        return session.scalars(
            select(ReferralCode.code).where(ReferralCode.user_id == user_id)
        ).one()


# --- Link builder ------------------------------------------------------------


def test_link_is_built_from_base_url_and_code():
    assert (
        build_referral_link("https://app.example.test", "ABCD2345")
        == "https://app.example.test/r/ABCD2345"
    )


def test_link_is_built_without_double_slash():
    assert (
        build_referral_link("https://app.example.test/", "ABCD2345")
        == "https://app.example.test/r/ABCD2345"
    )


@pytest.mark.parametrize(
    "bad_code", ["", "ABC", "ABCD23456", "abcd2345", "ABCD234O", "ABCD/345", "ABCD 345"]
)
def test_link_builder_rejects_a_malformed_code(bad_code):
    with pytest.raises(ValueError):
        build_referral_link("https://app.example.test", bad_code)


# --- Scenario: Link contains the code ---------------------------------------


def test_referral_screen_shows_link_built_from_the_users_code(
    client, auth_headers, session_factory
):
    response = client.get("/referral", headers=auth_headers("user-1"))
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    match = LINK_PATTERN.search(response.text)
    assert match is not None
    assert match.group(1) == _stored_code(session_factory, "user-1")
    assert 'id="copy-referral-link"' in response.text


def test_referral_screen_shows_the_same_link_every_time(client, auth_headers):
    first = LINK_PATTERN.search(client.get("/referral", headers=auth_headers("user-1")).text)
    second = LINK_PATTERN.search(client.get("/referral", headers=auth_headers("user-1")).text)
    assert first.group(0) == second.group(0)


def test_referral_screen_accepts_the_session_cookie(client, settings):
    token = issue_session_token("user-1", settings.session_secret)
    client.cookies.set(settings.session_cookie_name, token)
    response = client.get("/referral")
    assert response.status_code == 200
    assert LINK_PATTERN.search(response.text)


def test_each_user_sees_only_their_own_link(client, auth_headers, session_factory):
    link_1 = client.get("/api/v1/referral-link", headers=auth_headers("user-1")).json()
    link_2 = client.get("/api/v1/referral-link", headers=auth_headers("user-2")).json()
    assert link_1["code"] != link_2["code"]
    assert link_1["code"] == _stored_code(session_factory, "user-1")
    assert link_2["code"] == _stored_code(session_factory, "user-2")


def test_referral_link_api_returns_code_and_link(client, auth_headers):
    response = client.get("/api/v1/referral-link", headers=auth_headers("user-1"))
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"code", "link"}
    assert body["link"] == f"{TEST_LINK_BASE_URL}/r/{body['code']}"
    assert "user-1" not in body["link"]
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("path", ["/referral", "/api/v1/referral-link"])
def test_referral_link_requires_a_signed_in_user(client, session_factory, path):
    assert client.get(path).status_code == 401
    forged = {"Authorization": "Bearer v1.dXNlci0x.9999999999." + "0" * 64}
    assert client.get(path, headers=forged).status_code == 401
    with session_factory() as session:
        assert session.scalars(select(ReferralCode)).all() == []


def test_referral_screen_sends_protective_headers(client, auth_headers):
    response = client.get("/referral", headers=auth_headers("user-1"))
    policy = response.headers["content-security-policy"]
    assert "default-src 'none'" in policy
    assert "'unsafe-inline'" not in policy
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"


# --- Session tokens ----------------------------------------------------------


def test_session_token_round_trip():
    token = issue_session_token("user-1", TEST_SESSION_SECRET)
    assert verify_session_token(token, TEST_SESSION_SECRET) == "user-1"


def test_session_token_signed_with_another_secret_is_rejected():
    token = issue_session_token("user-1", "another-secret-that-is-long-enough-000")
    with pytest.raises(InvalidSessionError):
        verify_session_token(token, TEST_SESSION_SECRET)


def test_session_token_with_swapped_user_is_rejected():
    token_1 = issue_session_token("user-1", TEST_SESSION_SECRET).split(".")
    token_2 = issue_session_token("user-2", TEST_SESSION_SECRET).split(".")
    tampered = ".".join([token_1[0], token_2[1], token_1[2], token_1[3]])
    with pytest.raises(InvalidSessionError):
        verify_session_token(tampered, TEST_SESSION_SECRET)


def test_session_token_expires():
    token = issue_session_token("user-1", TEST_SESSION_SECRET, ttl_seconds=60, now=1_000)
    assert verify_session_token(token, TEST_SESSION_SECRET, now=1_059) == "user-1"
    with pytest.raises(InvalidSessionError):
        verify_session_token(token, TEST_SESSION_SECRET, now=1_060)


@pytest.mark.parametrize("garbage", ["", "abc", "v1.a.b", "v1.@@.1.zz", "v2.dXNlci0x.1.00", None])
def test_session_token_garbage_is_rejected(garbage):
    with pytest.raises(InvalidSessionError):
        verify_session_token(garbage, TEST_SESSION_SECRET)


# --- Scenario: Link can be copied -------------------------------------------


@pytest.fixture
def live_server(settings, tmp_path):
    from app.db import create_db_engine, create_schema
    from app.main import create_app

    engine = create_db_engine(f"sqlite:///{tmp_path / 'referrals.db'}")
    create_schema(engine)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = uvicorn.Server(
        uvicorn.Config(
            create_app(settings=settings, engine=engine),
            host="127.0.0.1",
            port=port,
            log_level="warning",
        )
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 10
    while not server.started:
        assert time.time() < deadline, "test server did not start"
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=10)
    engine.dispose()


@pytest.fixture
def browser_page(live_server, settings):
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch()
        except sync_api.Error as error:
            pytest.skip(f"headless Chromium is not available: {error}")
        context = browser.new_context()
        context.grant_permissions(["clipboard-read", "clipboard-write"], origin=live_server)
        context.add_cookies(
            [
                {
                    "name": settings.session_cookie_name,
                    "value": issue_session_token("user-1", settings.session_secret),
                    "url": live_server,
                }
            ]
        )
        page = context.new_page()
        page.console_errors = []
        page.on("console", lambda m: m.type == "error" and page.console_errors.append(m.text))
        page.on("pageerror", lambda e: page.console_errors.append(str(e)))
        yield page
        browser.close()


@pytest.mark.browser
def test_clicking_copy_places_link_on_clipboard(browser_page, live_server):
    page = browser_page
    page.goto(f"{live_server}/referral")
    shown_link = page.input_value("#referral-link")
    assert LINK_PATTERN.fullmatch(shown_link)

    page.evaluate("navigator.clipboard.writeText('something else')")
    page.click("#copy-referral-link")
    page.wait_for_function(
        "document.getElementById('copy-status').textContent.trim() !== ''"
    )

    assert page.evaluate("navigator.clipboard.readText()") == shown_link
    assert "copied" in page.text_content("#copy-status").lower()
    assert page.console_errors == []
