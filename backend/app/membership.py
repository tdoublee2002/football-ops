from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from app.identity import Identity, authenticated_subject

router = APIRouter(prefix="/api/v1")
Status = Literal["PENDING", "APPROVED", "REJECTED", "SUSPENDED"]
Role = Literal["PLAYER", "ADMIN"]


class Member(BaseModel):
    id: UUID
    display_name: str
    membership_status: Status
    role: Role
    is_avatar: bool


class NameChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[^\x00]+$"
        ),
    ]


class AdminChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    membership_status: Status | None = None
    role: Role | None = None
    is_avatar: bool | None = None


def database(request: Request) -> AsyncEngine:
    if request.app.state.engine is None:
        raise HTTPException(503, "Database unavailable")
    return request.app.state.engine


DB = Annotated[AsyncEngine, Depends(database)]


async def lookup_member(conn: AsyncConnection, uid: UUID) -> Member | None:
    row = (
        (await conn.execute(text("SELECT * FROM football_ops.users WHERE id=:id"), {"id": uid}))
        .mappings()
        .one_or_none()
    )
    return Member.model_validate(row) if row is not None else None


async def find_member(conn: AsyncConnection, uid: UUID) -> Member:
    member = await lookup_member(conn, uid)
    if member is None:
        raise HTTPException(404, "Member unavailable")
    return member


async def provision(
    request: Request, identity: Annotated[Identity, Depends(authenticated_subject)], db: DB
) -> Member:
    try:
        async with db.begin() as conn:
            member = await lookup_member(conn, identity.id)
            if member is not None:
                return member
            inserted = await conn.execute(
                text(
                    "INSERT INTO football_ops.users(id,display_name) VALUES (:id,:name) "
                    "ON CONFLICT (id) DO NOTHING RETURNING id"
                ),
                {"id": identity.id, "name": identity.display_name},
            )
            if inserted.first():
                from app.automation import timestamp
                from app.inbox import publish

                await publish(
                    conn,
                    "member:" + str(identity.id),
                    "membership_request",
                    timestamp(request.app.state),
                    subject=identity.id,
                )
            return await find_member(conn, identity.id)
    except IntegrityError as exc:
        if getattr(exc.orig, "sqlstate", None) == "23503":
            raise HTTPException(401, "Unknown identity") from None
        raise


Actor = Annotated[Member, Depends(provision)]


def require_admin(actor: Member) -> None:
    if actor.role != "ADMIN" or actor.membership_status != "APPROVED":
        raise HTTPException(403, "Approved admin required")


@router.get("/me")
async def me(actor: Actor) -> Member:
    return actor


@router.patch("/me")
async def profile(change: NameChange, actor: Actor, db: DB) -> Member:
    async with db.begin() as conn:
        row = await conn.execute(
            text(
                "UPDATE football_ops.users SET display_name=:name "
                "WHERE id=:id AND membership_status='APPROVED' RETURNING *"
            ),
            {"name": change.display_name, "id": actor.id},
        )
        member = row.mappings().one_or_none()
        if member is None:
            raise HTTPException(403, "Approved membership required")
        return Member.model_validate(member)


@router.get("/admin/members")
async def members(actor: Actor, db: DB) -> list[Member]:
    require_admin(actor)
    async with db.begin() as conn:
        await conn.execute(
            text("SELECT id FROM football_ops.users WHERE id=:id FOR SHARE"), {"id": actor.id}
        )
        require_admin(await find_member(conn, actor.id))
        rows = await conn.execute(text("SELECT * FROM football_ops.users ORDER BY display_name,id"))
        return [Member.model_validate(row) for row in rows.mappings()]


@router.patch("/admin/members/{uid}")
async def manage(uid: UUID, change: AdminChange, actor: Actor, db: DB) -> Member:
    require_admin(actor)
    changes = change.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(422, "A membership change is required")
    async with db.begin() as conn:
        # Rare admin edits serialize before checking both the actor and the last-admin invariant.
        await conn.execute(text("SELECT pg_advisory_xact_lock(46001, 1)"))
        require_admin(await find_member(conn, actor.id))
        target = await find_member(conn, uid)
        updated = target.model_copy(update=changes)
        if (
            target.role == "ADMIN"
            and target.membership_status == "APPROVED"
            and (updated.role != "ADMIN" or updated.membership_status != "APPROVED")
        ):
            other = await conn.scalar(
                text(
                    "SELECT EXISTS(SELECT 1 FROM football_ops.users "
                    "WHERE role='ADMIN' AND membership_status='APPROVED' AND id<>:id)"
                ),
                {"id": uid},
            )
            if not other:
                raise HTTPException(409, "Last approved admin")
        await conn.execute(
            text(
                "UPDATE football_ops.users SET role=:role, "
                "membership_status=:membership_status,is_avatar=:is_avatar WHERE id=:id"
            ),
            updated.model_dump(),
        )
        if updated.membership_status != "APPROVED" or not (
            updated.is_avatar or updated.role == "ADMIN"
        ):
            await conn.execute(
                text(
                    "UPDATE football_ops.push_subscriptions SET active=false,updated_at=now() "
                    "WHERE owner_id=:id AND active"
                ),
                {"id": uid},
            )
        return updated
