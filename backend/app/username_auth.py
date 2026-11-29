"""Password accounts use an internal Auth identifier separate from the contact address."""

import hashlib
import re
from collections import deque
from time import monotonic
from typing import Annotated

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, SecretStr, StringConstraints

router = APIRouter(prefix="/api/v1/auth")
USERNAME_DOMAIN = "players.football-ops.invalid"
HANDLE = re.compile(r"[a-zA-Z0-9ก-ฮเ-ไ][a-zA-Z0-9ก-ฺเ-๙._-]{2,31}")
Contact = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=254)]


class Signup(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str
    password: SecretStr
    contact_email: Contact


def login_address(username: str) -> str:
    digest = hashlib.sha256(username.lower().encode()).hexdigest()
    return f"{digest}@{USERNAME_DOMAIN}"


@router.post("/signup", status_code=201)
async def signup(body: Signup, request: Request):
    settings = request.app.state.settings
    secret = settings.supabase_secret_key
    if not secret or not settings.supabase_url:
        raise HTTPException(503, "Signup unavailable")
    name = body.username.strip()
    password = body.password.get_secret_value()
    if (
        not HANDLE.fullmatch(name)
        or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", body.contact_email)
        or len(password) < 8
        or len(password.encode()) > 72
    ):
        raise HTTPException(422, "Invalid registration details")

    # Admin creation bypasses Auth's public signup quota. Bound calls per API worker.
    attempts: deque[float] = request.app.state.signup_attempts
    now = monotonic()
    while attempts and attempts[0] <= now - 60:
        attempts.popleft()
    if len(attempts) >= 15:
        raise HTTPException(429, "Try again later", headers={"Retry-After": "60"})
    attempts.append(now)

    key = secret.get_secret_value()
    headers = {"apikey": key, "X-Supabase-Api-Version": "2024-01-01"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            result = await client.post(
                settings.supabase_url.rstrip("/") + "/auth/v1/admin/users",
                headers=headers,
                json={
                    "email": login_address(name),
                    "password": password,
                    "email_confirm": True,  # Only the non-deliverable internal identifier.
                    "app_metadata": {"football_login": "username"},
                    "user_metadata": {"full_name": name, "contact_email": body.contact_email},
                },
            )
    except httpx.RequestError:
        raise HTTPException(503, "Signup unavailable") from None
    if not result.is_success:
        code = (
            result.json().get("error_code") or result.json().get("code")
            if "application/json" in result.headers.get("content-type", "")
            else None
        )
        if code in {"email_exists", "user_already_exists"}:
            raise HTTPException(409, "Username unavailable")
        if code in {"weak_password", "validation_failed"}:
            raise HTTPException(422, "Invalid registration details")
        raise HTTPException(503, "Signup unavailable")
    return Response(status_code=201)
