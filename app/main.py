"""FastAPI application for the Referral Engine backend (RE-001).

This file wires the modules into the running service. It has one response
model and two functions. ReferralLinkResponse is the JSON body with the code
and the link. create_app() builds the application for the given settings and
engine and registers two routes, both limited to the signed-in user and both
answering only for that user's own code: GET /api/v1/referral-link returns the
code and link as JSON, and GET /referral returns the referral screen with the
copy action, sent with a strict content security policy and no-store caching.
_referral_link_for() looks up or creates the user's permanent code and builds
the link from it.
"""

import secrets

from fastapi import Depends, FastAPI, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.auth import current_user_id
from app.config import Settings, get_settings
from app.db import create_db_engine, session_dependency
from app.referral_codes import get_or_create_referral_code
from app.referral_links import build_referral_link
from app.referral_screen import content_security_policy, render_referral_screen


class ReferralLinkResponse(BaseModel):
    code: str
    link: str


def _referral_link_for(session: Session, user_id: str, base_url: str) -> ReferralLinkResponse:
    code = get_or_create_referral_code(session, user_id)
    return ReferralLinkResponse(code=code, link=build_referral_link(base_url, code))


def create_app(settings: Settings | None = None, engine: Engine | None = None) -> FastAPI:
    settings = settings or get_settings()
    engine = engine or create_db_engine(settings.database_url)
    get_session = session_dependency(engine)
    get_user_id = current_user_id(settings.session_secret, settings.session_cookie_name)

    app = FastAPI(title="Referral Engine", version="0.1.0")

    @app.get(
        "/api/v1/referral-link",
        response_model=ReferralLinkResponse,
        summary="Get the signed-in user's permanent referral code and link",
        responses={401: {"description": "Not signed in"}},
    )
    def get_referral_link(
        response: Response,
        user_id: str = Depends(get_user_id),
        session: Session = Depends(get_session),
    ) -> ReferralLinkResponse:
        response.headers["Cache-Control"] = "no-store"
        return _referral_link_for(session, user_id, settings.referral_link_base_url)

    @app.get(
        "/referral",
        response_class=HTMLResponse,
        summary="Referral screen showing the link with a copy action",
        responses={401: {"description": "Not signed in"}},
    )
    def referral_screen(
        user_id: str = Depends(get_user_id),
        session: Session = Depends(get_session),
    ) -> HTMLResponse:
        link = _referral_link_for(session, user_id, settings.referral_link_base_url).link
        nonce = secrets.token_urlsafe(16)
        return HTMLResponse(
            render_referral_screen(link, nonce),
            headers={
                "Content-Security-Policy": content_security_policy(nonce),
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
            },
        )

    return app
