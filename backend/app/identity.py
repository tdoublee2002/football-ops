from typing import Annotated, NamedTuple
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.username_auth import USERNAME_DOMAIN

Bearer = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]


class Identity(NamedTuple):
    id: UUID
    display_name: str


def authenticated_subject(request: Request, credentials: Bearer) -> Identity:
    unauthorized = HTTPException(
        401, "Invalid access token", headers={"WWW-Authenticate": "Bearer"}
    )
    if not credentials:
        raise unauthorized
    keys: jwt.PyJWKClient | None = request.app.state.jwks
    if keys is None:
        raise HTTPException(503, "Authentication unavailable")
    token = credentials.credentials
    try:
        header = jwt.get_unverified_header(token)
        if header.get("alg") != "ES256" or not isinstance(header.get("kid"), str):
            raise unauthorized
        key = keys.get_signing_key(header["kid"])
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["ES256"],
            issuer=request.app.state.issuer,
            audience=request.app.state.audience,
            options={"require": ["exp", "sub", "iss", "aud"]},
        )
        metadata = claims.get("app_metadata")
        if claims.get("role") != "authenticated" or not isinstance(metadata, dict):
            raise unauthorized
        if metadata.get("provider") != "facebook":
            email = claims.get("email")
            methods = claims.get("amr")
            if not (
                metadata.get("provider") == "email"
                and metadata.get("football_login") == "username"
                and isinstance(email, str)
                and email.endswith("@" + USERNAME_DOMAIN)
                and isinstance(methods, list)
                and any(isinstance(m, dict) and m.get("method") == "password" for m in methods)
            ):
                raise unauthorized
        user_meta = claims.get("user_metadata")
        name = user_meta.get("full_name") if isinstance(user_meta, dict) else None
        uid = UUID(claims["sub"])
        display = name.replace("\x00", "").strip()[:80] if isinstance(name, str) else ""
        return Identity(uid, display or f"สมาชิก {str(uid)[:8]}")
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(503, "Authentication unavailable") from None
    except jwt.PyJWTError, ValueError, TypeError, OverflowError:
        raise unauthorized from None
