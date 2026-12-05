"""Google-only account authentication with opaque, revocable sessions.

No password, browser token, or Google access token is persisted.  Google
returns an OpenID Connect identity; this module stores the verified profile
facts needed for an account and keeps only a SHA-256 digest of the app session.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
import uuid
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx
from fastapi import HTTPException, Request, Response
from sqlalchemy import select

from .config import Settings
from .database import SessionLocal
from .models import AccountSession, AccountUser

GOOGLE_AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
OAUTH_STATE_COOKIE = "veda_google_oauth_state"
# The browser reaches FastAPI through Next's same-origin `/api` rewrite.  The
# cookie path must therefore use the browser-visible path, not FastAPI's
# internal `/v1` path, otherwise it would not return on the OAuth callback.
OAUTH_STATE_COOKIE_PATH = "/api/v1/auth/google"
OAUTH_STATE_TTL_SECONDS = 10 * 60


def _urlsafe_encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _urlsafe_decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _require_secret(settings: Settings) -> str:
    secret = settings.effective_auth_secret
    if not secret or len(secret) < 32:
        raise HTTPException(status_code=503, detail="Google sign-in is not configured yet")
    return secret


def safe_return_path(value: str | None) -> str:
    """Only permit an in-app relative navigation after a login redirect."""
    candidate = (value or "/workspace").strip()
    if not candidate.startswith("/") or candidate.startswith("//") or "\\" in candidate:
        return "/workspace"
    return candidate


def with_auth_result(return_to: str, key: str, value: str) -> str:
    """Add a status parameter without corrupting an existing query string."""
    parsed = urlsplit(safe_return_path(return_to))
    params = [(item_key, item_value) for item_key, item_value in parse_qsl(parsed.query, keep_blank_values=True) if item_key not in {"auth", "auth_error"}]
    params.append((key, value))
    return urlunsplit(("", "", parsed.path, urlencode(params), ""))


def create_oauth_state(return_to: str, settings: Settings, now: int | None = None) -> str:
    issued_at = int(time.time()) if now is None else now
    payload = {
        "return_to": safe_return_path(return_to),
        "nonce": secrets.token_urlsafe(24),
        "expires_at": issued_at + OAUTH_STATE_TTL_SECONDS,
    }
    encoded = _urlsafe_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signature = hmac.new(
        _require_secret(settings).encode("utf-8"), encoded.encode("ascii"), hashlib.sha256
    ).digest()
    return f"{encoded}.{_urlsafe_encode(signature)}"


def validate_oauth_state(value: str | None, settings: Settings, now: int | None = None) -> dict[str, Any] | None:
    if not value or "." not in value:
        return None
    encoded, supplied_signature = value.rsplit(".", 1)
    try:
        expected_signature = hmac.new(
            _require_secret(settings).encode("utf-8"), encoded.encode("ascii"), hashlib.sha256
        ).digest()
        if not hmac.compare_digest(_urlsafe_encode(expected_signature), supplied_signature):
            return None
        payload = json.loads(_urlsafe_decode(encoded))
        if not isinstance(payload, dict) or not isinstance(payload.get("nonce"), str):
            return None
        if int(payload.get("expires_at", 0)) < (int(time.time()) if now is None else now):
            return None
        payload["return_to"] = safe_return_path(payload.get("return_to"))
        return payload
    except (ValueError, TypeError, json.JSONDecodeError, UnicodeDecodeError):
        return None


def google_authorize_url(state: str, settings: Settings) -> str:
    if not settings.google_auth_configured:
        raise HTTPException(status_code=503, detail="Google sign-in is not configured yet")
    params = {
        'client_id': settings.google_oauth_client_id,
        'redirect_uri': settings.google_oauth_redirect_uri,
        'response_type': 'code',
        'scope': 'openid email profile',
        'state': state,
        'prompt': 'select_account',
    }
    return f"{GOOGLE_AUTHORIZE_URL}?{urlencode(params)}"


async def google_identity_from_code(code: str, settings: Settings) -> dict[str, str]:
    """Exchange a single-use authorization code and read Google userinfo.

    The code exchange is authenticated with our confidential client secret and
    the returned bearer token is sent only to Google's OpenID userinfo service.
    Neither token is sent to the browser or stored by this application.
    """
    if not settings.google_auth_configured:
        raise HTTPException(status_code=503, detail="Google sign-in is not configured yet")
    payload = {
        "code": code,
        "client_id": settings.google_oauth_client_id,
        "client_secret": settings.google_oauth_client_secret,
        "redirect_uri": settings.google_oauth_redirect_uri,
        "grant_type": "authorization_code",
    }
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            token_response = await client.post(GOOGLE_TOKEN_URL, data=payload)
            if token_response.status_code != 200:
                raise HTTPException(status_code=401, detail="Google sign-in could not be verified")
            access_token = token_response.json().get("access_token")
            if not isinstance(access_token, str) or not access_token:
                raise HTTPException(status_code=401, detail="Google sign-in could not be verified")
            userinfo_response = await client.get(
                GOOGLE_USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"}
            )
            if userinfo_response.status_code != 200:
                raise HTTPException(status_code=401, detail="Google sign-in could not be verified")
            userinfo = userinfo_response.json()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="Google sign-in is temporarily unavailable") from exc

    subject = userinfo.get("sub")
    email = userinfo.get("email")
    if not isinstance(subject, str) or not subject or not isinstance(email, str) or not email:
        raise HTTPException(status_code=401, detail="Google did not provide a usable account identity")
    if userinfo.get("email_verified") is not True:
        raise HTTPException(status_code=401, detail="Please verify this Google email before continuing")
    return {
        "subject": subject,
        "email": email.strip().lower(),
        "name": str(userinfo.get("name") or "").strip(),
        "picture": str(userinfo.get("picture") or "").strip(),
    }


def _user_payload(user: AccountUser) -> dict[str, Any]:
    return {
        "id": user.id,
        "email": user.email,
        "name": user.display_name or user.email.split("@", 1)[0],
        "picture": user.avatar_url,
        "provider": "google",
    }


def upsert_google_user(identity: dict[str, str]) -> AccountUser:
    now = datetime.utcnow()
    with SessionLocal() as db:
        user = db.scalar(select(AccountUser).where(AccountUser.google_subject == identity["subject"]))
        if user is None:
            # Google subject is the immutable identity key.  The email unique
            # constraint prevents a second account for the same verified email.
            existing_email = db.scalar(select(AccountUser).where(AccountUser.email == identity["email"]))
            if existing_email is not None:
                # Do not silently link a different Google identity just because
                # an email matches.  The immutable Google subject is the
                # account key and changing it would weaken account ownership.
                raise HTTPException(status_code=409, detail="This email is already linked to another Google account")
            else:
                user = AccountUser(
                    id=str(uuid.uuid4()),
                    google_subject=identity["subject"],
                    email=identity["email"],
                )
                db.add(user)
        user.email = identity["email"]
        user.display_name = identity["name"] or None
        user.avatar_url = identity["picture"] or None
        user.email_verified = True
        user.last_signed_in_at = now
        db.commit()
        db.refresh(user)
        db.expunge(user)
        return user


def _token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(user_id: str, settings: Settings) -> str:
    raw_token = secrets.token_urlsafe(48)
    now = datetime.utcnow()
    with SessionLocal() as db:
        db.add(
            AccountSession(
                id=str(uuid.uuid4()),
                user_id=user_id,
                token_digest=_token_digest(raw_token),
                expires_at=now + timedelta(days=settings.auth_session_days),
            )
        )
        db.commit()
    return raw_token


def current_user(request: Request) -> dict[str, Any] | None:
    settings: Settings = request.app.state.settings
    raw_token = request.cookies.get(settings.auth_cookie_name)
    if not raw_token:
        return None
    now = datetime.utcnow()
    with SessionLocal() as db:
        session = db.scalar(
            select(AccountSession).where(
                AccountSession.token_digest == _token_digest(raw_token),
                AccountSession.revoked_at.is_(None),
                AccountSession.expires_at > now,
            )
        )
        if session is None:
            return None
        user = db.get(AccountUser, session.user_id)
        if user is None:
            return None
        session.last_seen_at = now
        db.commit()
        return _user_payload(user)


def revoke_current_session(request: Request) -> None:
    settings: Settings = request.app.state.settings
    raw_token = request.cookies.get(settings.auth_cookie_name)
    if not raw_token:
        return
    with SessionLocal() as db:
        session = db.scalar(select(AccountSession).where(AccountSession.token_digest == _token_digest(raw_token)))
        if session and session.revoked_at is None:
            session.revoked_at = datetime.utcnow()
            db.commit()


def set_session_cookie(response: Response, raw_token: str, settings: Settings) -> None:
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=raw_token,
        max_age=settings.auth_session_days * 24 * 60 * 60,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(key=settings.auth_cookie_name, path="/", httponly=True, secure=settings.auth_cookie_secure, samesite="lax")


def set_oauth_state_cookie(response: Response, state: str, settings: Settings) -> None:
    response.set_cookie(
        key=OAUTH_STATE_COOKIE,
        value=state,
        max_age=OAUTH_STATE_TTL_SECONDS,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        path=OAUTH_STATE_COOKIE_PATH,
    )


def clear_oauth_state_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(key=OAUTH_STATE_COOKIE, path=OAUTH_STATE_COOKIE_PATH, httponly=True, secure=settings.auth_cookie_secure, samesite="lax")
