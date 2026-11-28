import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import Any
from uuid import UUID

import jwt
import psycopg
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
from jwt.algorithms import ECAlgorithm
from pydantic import SecretStr

from app.config import Settings, postgres_url
from app.main import create_app

ADMIN = "00000000-0000-4000-8000-000000000001"
PLAYER = "00000000-0000-4000-8000-000000000002"
ME = "/api/v1/me"
MEMBERS = "/api/v1/admin/members"
PRIVATE = ec.generate_private_key(ec.SECP256R1())


@pytest.fixture(scope="module")
def issuer():
    public = json.loads(ECAlgorithm.to_jwk(PRIVATE.public_key()))
    public.update(kid="fixture", alg="ES256", use="sig")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            assert self.path == "/auth/v1/.well-known/jwks.json"
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"keys": [public]}).encode())

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


def token(issuer, subject=PLAYER, *, key=PRIVATE, kid="fixture", **overrides):
    claims = dict(
        iss=issuer + "/auth/v1",
        aud="authenticated",
        sub=subject,
        exp=int(time.time()) + 600,
        role="authenticated",
        app_metadata={"provider": "facebook"},
        user_metadata={"full_name": "Player", "role": "ADMIN"},
    )
    claims.update(overrides)
    signed = jwt.encode(claims, key, algorithm="ES256", headers={"kid": kid})
    return {"Authorization": "Bearer " + signed}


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
        for bearer in [admin, player, player]:
            row = api.get(ME, headers=bearer).json()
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
