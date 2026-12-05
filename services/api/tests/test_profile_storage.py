from datetime import datetime

from cryptography.fernet import Fernet

from app.config import Settings
from app.profile_storage import _encrypt, _payload_from_input
from app.schemas import AccountProfileInput


def test_account_profile_payload_is_encrypted_before_database_storage():
    key = Fernet.generate_key().decode("ascii")
    settings = Settings(field_encryption_key=key)
    profile = AccountProfileInput(
        name="Private Person",
        relationship="Self",
        birth_datetime=datetime(1995, 8, 15, 10, 30),
        timezone="Asia/Kolkata",
        latitude=28.6139,
        longitude=77.2090,
    )

    token = _encrypt(_payload_from_input(profile), settings)

    assert "Private Person" not in token
    plaintext = Fernet(key.encode("ascii")).decrypt(token.encode("ascii")).decode("utf-8")
    assert '"name":"Private Person"' in plaintext
    assert '"birth_datetime":"1995-08-15T10:30:00"' in plaintext
