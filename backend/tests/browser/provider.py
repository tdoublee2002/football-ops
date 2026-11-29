"""Loopback-only fake OAuth provider for the M5 browser acceptance suite."""

import base64
import hashlib
import json
import time
from uuid import uuid4

import jwt
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from jwt.algorithms import ECAlgorithm

app = FastAPI()
key = ec.generate_private_key(ec.SECP256R1())
jwk = json.loads(ECAlgorithm.to_jwk(key.public_key())) | {
    "kid": "fixture",
    "alg": "ES256",
    "use": "sig",
}
codes = {}
password_users = {}
logins = 0


@app.get("/auth/v1/.well-known/jwks.json")
def keys():
    return {"keys": [jwk]}


@app.get("/auth/v1/authorize")
def authorize(
    request: Request,
    provider: str,
    redirect_to: str,
    code_challenge: str,
    code_challenge_method: str,
):
    global logins
    if (
        provider != "facebook"
        or code_challenge_method.lower() != "s256"
        or redirect_to != "http://127.0.0.1:4821/auth/callback"
    ):
        raise HTTPException(400)
    logins += 1
    code = uuid4().hex
    index = {"admin": 1, "player": 2}.get(
        request.cookies.get("fixture_persona", ""), min(logins, 2)
    )
    codes[code] = (code_challenge, index)
    return RedirectResponse(redirect_to + "?code=" + code)


@app.post("/auth/v1/admin/users")
async def create_password_user(req: Request):
    assert req.headers["apikey"] == "sb_secret_fixture"
    data = await req.json()
    email = data["email"]
    assert email.endswith("@players.football-ops.invalid") and data["email_confirm"]
    if email in password_users:
        return JSONResponse({"error_code": "email_exists", "code": 422}, status_code=422)
    password_users[email] = data
    return {"id": "00000000-0000-4000-8000-000000000003"}


@app.post("/auth/v1/token")
async def exchange(req: Request, grant_type: str):
    body = await req.json()
    if grant_type == "password":
        email = body["email"]
        account = password_users.get(email)
        if not account or account["password"] != body["password"]:
            raise HTTPException(400)
        return session(
            3,
            {"provider": "email", **account["app_metadata"]},
            {
                "email": email,
                "amr": [{"method": "password", "timestamp": int(time.time())}],
                "user_metadata": account["user_metadata"],
            },
        )
    challenge, index = codes.pop(body["auth_code"])
    digest = hashlib.sha256(body["code_verifier"].encode()).digest()
    if grant_type != "pkce" or base64.urlsafe_b64encode(digest).decode().rstrip("=") != challenge:
        raise HTTPException(400)
    return session(index, {"provider": "facebook"}, {})


def session(index, app_meta, extra_claims):
    now = int(time.time())
    uid = f"00000000-0000-4000-8000-{index:012}"
    claims = dict(
        iss="http://127.0.0.1:4822/auth/v1",
        aud="authenticated",
        iat=now,
        exp=now + 3600,
        sub=uid,
        role="authenticated",
        app_metadata=app_meta,
        **extra_claims,
    )
    return dict(
        access_token=jwt.encode(claims, key, algorithm="ES256", headers={"kid": "fixture"}),
        refresh_token="fixture",
        token_type="bearer",
        expires_in=3600,
        user=dict(
            id=uid,
            aud="authenticated",
            app_metadata=app_meta,
            user_metadata={},
            created_at="2026-01-01T00:00:00Z",
        ),
    )


@app.post("/auth/v1/logout")
def logout():
    return Response(status_code=204)
