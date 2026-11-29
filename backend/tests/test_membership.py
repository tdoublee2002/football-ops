import os
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import UUID

import jwt
import psycopg
import pytest
from auth_fixture import ADMIN, PLAYER, token
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import Settings, postgres_url
from app.main import create_app

ME = "/api/v1/me"
MEMBERS = "/api/v1/admin/members"


def test_token_rejections(issuer):
    with TestClient(create_app(Settings(database_url=None, supabase_url=issuer))) as api:
        cases: tuple[dict[str, Any], ...] = (
            {"aud": "wrong"},
            {"iss": issuer},
            {"exp": 0},
            {"subject": "bad"},
            {"kid": "unknown"},
            {"key": ec.generate_private_key(ec.SECP256R1())},
            {"app_metadata": {"provider": "email"}},
            {
                "app_metadata": {"provider": "email"},
                "user_metadata": {"football_login": "username"},
                "amr": [{"method": "password"}],
                "email": "x@players.football-ops.invalid",
            },
            {
                "app_metadata": {"provider": "email", "football_login": "username"},
                "email": "admin@example.org",
                "amr": [{"method": "password"}],
            },
            {
                "app_metadata": {"provider": "email", "football_login": "username"},
                "email": "x@players.football-ops.invalid",
                "amr": [{"method": "otp"}],
            },
            {"role": "service_role"},
        )
        for args in cases:
            assert api.get(ME, headers=token(issuer, **args)).status_code == 401
        for value in (
            "bad",
            jwt.encode({"sub": PLAYER}, "local-test-secret" * 3, algorithm="HS256"),
        ):
            assert api.get(ME, headers={"Authorization": "Bearer " + value}).status_code == 401
        assert api.get(ME).status_code == 401


@pytest.mark.skipif("TEST_RUNTIME_URL" not in os.environ, reason="use make test-postgres")
def test_membership_lifecycle(issuer):
    runtime = os.environ["TEST_RUNTIME_URL"]
    migration = os.environ["MIGRATION_DATABASE_URL"]
    for url in [runtime, migration]:
        parsed = postgres_url(url)
        assert parsed.host == "127.0.0.1" and parsed.database == "football_ops_test"
    with TestClient(
        create_app(Settings(database_url=SecretStr(runtime), supabase_url=issuer))
    ) as api:
        admin = token(issuer, ADMIN)
        player = token(issuer)
        with ThreadPoolExecutor(2) as pool:
            first_logins = list(pool.map(lambda _: api.get(ME, headers=player), range(2)))
        assert all(response.status_code == 200 for response in first_logins)
        assert first_logins[0].json() == first_logins[1].json()
        for row in [first_logins[0].json(), api.get(ME, headers=admin).json()]:
            assert (row["role"], row["membership_status"]) == ("PLAYER", "PENDING")

        def patch(bearer, uid, **values):
            return api.patch(MEMBERS + "/" + uid, headers=bearer, json=values)

        def rename():
            return api.patch(ME, headers=player, json={"display_name": "New name"})

        assert rename().status_code == 403
        assert api.get(MEMBERS, headers=admin).status_code == 403
        assert patch(player, PLAYER, role="ADMIN").status_code == 403
        with psycopg.connect(migration) as conn:
            conn.execute(
                "UPDATE football_ops.users SET role='ADMIN',membership_status='APPROVED' "
                "WHERE id=%s",
                (UUID(ADMIN),),
            )
        assert api.get(ME, headers=admin).json()["role"] == "ADMIN"
        assert len(api.get(MEMBERS, headers=admin).json()) == 2
        assert patch(admin, ADMIN, role="PLAYER").status_code == 409
        assert patch(admin, ADMIN, membership_status="SUSPENDED").status_code == 409
        for status in ["REJECTED", "APPROVED", "SUSPENDED", "APPROVED"]:
            assert patch(admin, PLAYER, membership_status=status).status_code == 200
            assert api.get(ME, headers=player).json()["membership_status"] == status
            assert rename().status_code == (200 if status == "APPROVED" else 403)
            assert api.get(MEMBERS, headers=player).status_code == 403
        assert api.get(ME, headers=player).json()["display_name"] == "New name"
        assert patch(admin, PLAYER, role="ADMIN").status_code == 200
        with ThreadPoolExecutor(2) as pool:
            results = list(
                pool.map(
                    lambda item: patch(*item, role="PLAYER").status_code,
                    [(admin, ADMIN), (player, PLAYER)],
                )
            )
        assert sorted(results) == [200, 409]
