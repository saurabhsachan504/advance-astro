import pytest
from fastapi import HTTPException

from app import admin_access
from app.config import Settings


def test_admin_access_requires_authenticated_allow_listed_google_email(monkeypatch):
    settings = Settings(admin_google_emails="owner@example.com")
    monkeypatch.setattr(admin_access, "current_user", lambda request: {"id": "a", "email": "owner@example.com"})
    assert admin_access.require_admin(object(), settings)["id"] == "a"

    monkeypatch.setattr(admin_access, "current_user", lambda request: {"id": "b", "email": "visitor@example.com"})
    with pytest.raises(HTTPException) as forbidden:
        admin_access.require_admin(object(), settings)
    assert forbidden.value.status_code == 403

    monkeypatch.setattr(admin_access, "current_user", lambda request: None)
    with pytest.raises(HTTPException) as signed_out:
        admin_access.require_admin(object(), settings)
    assert signed_out.value.status_code == 401
