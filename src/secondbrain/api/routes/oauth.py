"""OAuth callback for Google Calendar and Gmail."""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy import select

from secondbrain.branding import APP_NAME
from secondbrain.db.models.user import User
from secondbrain.db.session import async_session_factory
from secondbrain.integrations.google_oauth import exchange_code

logger = logging.getLogger(__name__)

router = APIRouter(tags=["oauth"])


@router.get("/oauth/google/callback")
async def google_oauth_callback(code: str, state: str) -> HTMLResponse:
    if ":" not in state:
        raise HTTPException(status_code=400, detail="Invalid OAuth state")

    telegram_id_str, service = state.split(":", 1)
    try:
        telegram_id = int(telegram_id_str)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid user in state") from exc

    if service not in ("gmail", "calendar"):
        raise HTTPException(status_code=400, detail="Unknown OAuth service")

    try:
        token_data = await exchange_code(code)
    except Exception as exc:
        logger.exception("Google OAuth exchange failed")
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    access_token = token_data.get("access_token", "")
    refresh_token = token_data.get("refresh_token", "")
    if not refresh_token and not access_token:
        raise HTTPException(status_code=400, detail="No tokens returned from Google")

    async with async_session_factory() as session:
        result = await session.execute(select(User).where(User.telegram_id == telegram_id))
        user = result.scalar_one_or_none()
        if user is None:
            raise HTTPException(status_code=404, detail="Telegram user not found — send /start first")

        prefs = dict(user.preferences or {})
        if service == "gmail":
            gmail = dict(prefs.get("gmail") or {})
            gmail.update(
                {
                    "enabled": True,
                    "access_token": access_token,
                    "refresh_token": refresh_token or gmail.get("refresh_token", ""),
                }
            )
            prefs["gmail"] = gmail
        else:
            calendar = dict(prefs.get("google_calendar") or {})
            calendar.update(
                {
                    "enabled": True,
                    "access_token": access_token,
                    "refresh_token": refresh_token or calendar.get("refresh_token", ""),
                    "calendar_id": calendar.get("calendar_id", "primary"),
                }
            )
            prefs["google_calendar"] = calendar

        user.preferences = prefs
        await session.commit()

    label = "Gmail" if service == "gmail" else "Google Calendar"
    return HTMLResponse(
        f"<html><body><h2>{APP_NAME}</h2><p>{label} connected.</p>"
        "<p>You can close this tab and return to Telegram.</p></body></html>"
    )
