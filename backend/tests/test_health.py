from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import Settings
from app.main import create_app


def test_health_and_readiness_without_database() -> None:
    with TestClient(create_app(Settings(database_url=None))) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/ready").status_code == 503


def test_unreachable_database_does_not_break_liveness() -> None:
    url = SecretStr("postgresql://fixture@127.0.0.1:1/football_ops_test")
    with TestClient(create_app(Settings(database_url=url))) as client:
        response = client.get("/ready")
        assert response.status_code == 503
        assert response.json() == {"detail": "Database unavailable"}
        assert client.get("/health").status_code == 200


def test_cors_allows_only_configured_origin() -> None:
    settings = Settings(database_url=None, cors_allowed_origins=["http://localhost:3000"])
    with TestClient(create_app(settings)) as client:
        for origin, allowed in [("http://localhost:3000", True), ("https://elsewhere.test", False)]:
            response = client.options(
                "/ready",
                headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
            )
            assert (response.headers.get("access-control-allow-origin") == origin) == allowed
