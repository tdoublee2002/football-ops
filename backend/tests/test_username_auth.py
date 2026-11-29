from time import monotonic

from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import Settings
from app.main import create_app
from app.username_auth import login_address

FORM = {"username": "บอลClub", "password": "password-fixture", "contact_email": "admin@example.org"}


def test_login_identifier_is_case_insensitive_and_separate_from_contact():
    assert login_address("บอลClub") == login_address("บอลclub")
    assert login_address("บอลClub").endswith("@players.football-ops.invalid")
    assert login_address("บอลClub") != login_address("บอลclub2")


def test_signup_unavailable_without_configuration():
    with TestClient(create_app(Settings(supabase_url="", supabase_secret_key=None))) as api:
        assert api.post("/api/v1/auth/signup", json=FORM).status_code == 503


def test_signup_validation_and_worker_limit_precede_admin_request():
    app = create_app(
        Settings(supabase_url="http://127.0.0.1", supabase_secret_key=SecretStr("fixture"))
    )
    with TestClient(app) as api:
        for invalid in [
            {"username": "admin@example.org"},
            {"password": "short"},
            {"password": "ก" * 25},
            {"contact_email": "invalid"},
            {"role": "ADMIN"},
        ]:
            assert api.post("/api/v1/auth/signup", json=FORM | invalid).status_code == 422
        assert not app.state.signup_attempts
        app.state.signup_attempts.extend([monotonic()] * 15)
        assert api.post("/api/v1/auth/signup", json=FORM).status_code == 429
