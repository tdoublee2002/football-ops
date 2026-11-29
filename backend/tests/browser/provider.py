"""Loopback-only fake OAuth provider for the M5 browser acceptance suite."""

import base64
import hashlib
import json
import time
from uuid import uuid4

import jwt
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from jwt.algorithms import ECAlgorithm

app = FastAPI()
key = ec.generate_private_key(ec.SECP256R1())
jwk = json.loads(ECAlgorithm.to_jwk(key.public_key())) | {
    "kid": "fixture",
    "alg": "ES256",
    "use": "sig",
}
codes = {}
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


@app.post("/auth/v1/token")
async def exchange(req: Request, grant_type: str):
    body = await req.json()
    challenge, index = codes.pop(body["auth_code"])
    digest = hashlib.sha256(body["code_verifier"].encode()).digest()
    if grant_type != "pkce" or base64.urlsafe_b64encode(digest).decode().rstrip("=") != challenge:
        raise HTTPException(400)
    now = int(time.time())
    uid = f"00000000-0000-4000-8000-{index:012}"
    app_meta = {"provider": "facebook"}
    claims = dict(
        iss="http://127.0.0.1:4822/auth/v1",
        aud="authenticated",
        iat=now,
        exp=now + 3600,
        sub=uid,
        role="authenticated",
        app_metadata=app_meta,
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
