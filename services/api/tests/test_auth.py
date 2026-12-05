from app.auth import create_oauth_state, safe_return_path, validate_oauth_state, with_auth_result
from app.config import Settings


def auth_settings() -> Settings:
    return Settings(
        auth_session_secret="s" * 40,
        google_oauth_client_id="client-id",
        google_oauth_client_secret="client-secret",
        google_oauth_redirect_uri="https://veda.example/api/v1/auth/google/callback",
    )


def test_oauth_state_is_signed_expiring_and_keeps_safe_return_path():
    settings = auth_settings()
    state = create_oauth_state("/workspace?view=profiles", settings, now=1_000)

    verified = validate_oauth_state(state, settings, now=1_001)

    assert verified is not None
    assert verified["return_to"] == "/workspace?view=profiles"
    assert validate_oauth_state(state, settings, now=1_601) is None


def test_oauth_state_rejects_tampering_and_open_redirects():
    settings = auth_settings()
    state = create_oauth_state("https://attacker.example", settings, now=1_000)

    assert validate_oauth_state(state, settings, now=1_001)["return_to"] == "/workspace"
    assert validate_oauth_state(f"{state}x", settings, now=1_001) is None
    assert safe_return_path("//attacker.example") == "/workspace"
    assert safe_return_path("\\\\attacker.example") == "/workspace"


def test_google_configuration_requires_all_secrets():
    assert auth_settings().google_auth_configured is True
    assert Settings(auth_session_secret="s" * 40).google_auth_configured is False


def test_auth_result_preserves_the_existing_workspace_query():
    assert with_auth_result("/workspace?view=profiles", "auth", "google") == "/workspace?view=profiles&auth=google"
