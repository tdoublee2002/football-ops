from contextlib import asynccontextmanager
from datetime import datetime
from hashlib import sha256
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.membership import DB, Actor

router = APIRouter(prefix="/api/v1/sessions")
Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[^\x00]+$"),
]


class Guest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    name: Name


class Desired(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int = Field(ge=0)
    attending: bool
    guests: list[Guest]

    @model_validator(mode="after")
    def unique_guests(self):
        if len({g.id for g in self.guests}) != len(self.guests):
            raise ValueError("Duplicate guest identifier")
        return self


class Entry(BaseModel):
    id: UUID
    name: str
    owned: bool
    is_self: bool
    sponsor_name: str | None
    status: Literal["CONFIRMED", "WAITLISTED"]
    waiting_position: int | None


class Registration(BaseModel):
    revision: int
    participants: list[Entry]


class Match(BaseModel):
    id: UUID
    status: str
    venue: str
    field: str
    confirmed_booking: bool
    kickoff: datetime | None
    duration_minutes: int | None
    registration_open: bool
    registration: Registration
    participants: list[Entry]


@asynccontextmanager
async def session_scope(db, actor, sid=None, *, write=False):
    async with db.begin() as conn:
        # Keep the membership decision valid for this transaction.
        approved = await conn.scalar(
            text("SELECT membership_status FROM football_ops.users WHERE id=:uid FOR SHARE"),
            {"uid": actor.id},
        )
        if approved != "APPROVED":
            raise HTTPException(403, "Approved membership required")
        where = "id=:sid" if sid is not None else "current_match"
        lock = "FOR UPDATE" if write else "FOR SHARE"
        session = (
            (
                await conn.execute(
                    text(f"SELECT * FROM football_ops.football_sessions WHERE {where} {lock}"),
                    {"sid": sid},
                )
            )
            .mappings()
            .one_or_none()
        )
        if not session and sid is not None:
            raise HTTPException(404, "Session unavailable")
        yield conn, session


def can_register(session, now):
    kickoff = session["confirmed_start"] or session["proposed_start"]
    return bool(
        kickoff
        and kickoff > now
        and session["status"] in {"REGISTRATION_OPEN", "BOOKED"}
        and (session["status"] != "BOOKED" or session["confirmed_start"])
    )


async def snapshot(conn, session, uid):
    params = {"sid": session["id"], "uid": uid}
    rows = (
        await conn.execute(
            text("""
        SELECT p.id,p.name,p.is_self,p.responsible_id=:uid AS owned,
               CASE WHEN NOT p.is_self THEN u.display_name END AS sponsor_name,
               CASE WHEN seat IS NULL THEN 'WAITLISTED' ELSE 'CONFIRMED' END AS status,
               CASE WHEN seat IS NULL THEN row_number() OVER
                 (PARTITION BY seat IS NULL ORDER BY queue_order) END AS waiting_position
        FROM football_ops.participants p JOIN football_ops.users u ON u.id=p.responsible_id
        WHERE session_id=:sid AND withdrawn_at IS NULL
        ORDER BY seat IS NULL,queue_order
    """),
            params,
        )
    ).mappings()
    entries = [Entry.model_validate(r) for r in rows]
    version = await conn.scalar(
        text(
            "SELECT revision FROM football_ops.registration_versions "
            "WHERE session_id=:sid AND responsible_id=:uid"
        ),
        params,
    )
    return Match(
        **session,
        confirmed_booking=session["confirmed_start"] is not None,
        kickoff=session["confirmed_start"] or session["proposed_start"],
        registration_open=can_register(
            session, await conn.scalar(text("SELECT clock_timestamp()"))
        ),
        participants=entries,
        registration=Registration(
            revision=version or 0, participants=[p for p in entries if p.owned]
        ),
    )


@router.get("/current")
async def current(actor: Actor, db: DB) -> Match | None:
    async with session_scope(db, actor) as (conn, session):
        return await snapshot(conn, session, actor.id) if session else None


@router.get("/{sid}/participants")
async def roster(sid: UUID, actor: Actor, db: DB) -> list[Entry]:
    async with session_scope(db, actor, sid) as (conn, session):
        return (await snapshot(conn, session, actor.id)).participants


@router.get("/{sid}/my-registration")
async def registration(sid: UUID, actor: Actor, db: DB) -> Registration:
    async with session_scope(db, actor, sid) as (conn, session):
        return (await snapshot(conn, session, actor.id)).registration


async def allocate_seats(conn, sid):
    # Seats are unique within the session. Pair free seats with eligible waiters in FIFO order.
    await conn.execute(
        text("""
        WITH free AS (
            SELECT n,row_number() OVER(ORDER BY n) AS rank FROM generate_series(1,21) n
            WHERE NOT EXISTS(SELECT FROM football_ops.participants WHERE session_id=:sid AND seat=n)
        ), waiting AS (
            SELECT p.id,row_number() OVER(ORDER BY p.queue_order) AS rank
            FROM football_ops.participants p JOIN football_ops.users u ON u.id=p.responsible_id
            WHERE session_id=:sid AND withdrawn_at IS NULL AND seat IS NULL
              AND u.membership_status='APPROVED' ORDER BY p.queue_order LIMIT 21
        )
        UPDATE football_ops.participants p SET seat=f.n FROM free f JOIN waiting w USING(rank)
        WHERE p.id=w.id
    """),
        {"sid": sid},
    )


@router.put("/{sid}/my-registration")
async def reconcile(sid: UUID, body: Desired, actor: Actor, db: DB) -> Match:
    async with session_scope(db, actor, sid, write=True) as (conn, session):
        if not can_register(session, await conn.scalar(text("SELECT clock_timestamp()"))):
            raise HTTPException(409, "registration_closed")
        params = {"sid": sid, "uid": actor.id}
        version = (
            await conn.execute(
                text(
                    "SELECT revision,last_digest FROM football_ops.registration_versions "
                    "WHERE session_id=:sid AND responsible_id=:uid"
                ),
                params,
            )
        ).first()
        revision = version[0] if version else 0
        digest = sha256(body.model_dump_json().encode()).hexdigest()
        if body.revision != revision:
            if version and body.revision + 1 == revision and version[1] == digest:
                return await snapshot(conn, session, actor.id)
            raise HTTPException(409, "stale_registration")

        rows = (
            (
                await conn.execute(
                    text(
                        "SELECT id,is_self,name FROM football_ops.participants "
                        "WHERE session_id=:sid AND responsible_id=:uid AND withdrawn_at IS NULL"
                    ),
                    params,
                )
            )
            .mappings()
            .all()
        )
        guests = {g.id: g.name for g in body.guests}
        keep_self = False
        for row in rows:
            pid = row["id"]
            if row["is_self"] and body.attending:
                keep_self = True
            elif not row["is_self"] and pid in guests:
                name = guests.pop(pid)
                if name != row["name"]:
                    await conn.execute(
                        text("UPDATE football_ops.participants SET name=:name WHERE id=:id"),
                        {"id": pid, "name": name},
                    )
            else:
                await conn.execute(
                    text(
                        "UPDATE football_ops.participants SET withdrawn_at=clock_timestamp(),"
                        "seat=NULL WHERE id=:id"
                    ),
                    {"id": pid},
                )

        new = [(pid, name, False) for pid, name in guests.items()]
        if body.attending and not keep_self:
            new.insert(0, (uuid4(), actor.display_name, True))
        for pid, name, is_self in new:
            try:
                await conn.execute(
                    text(
                        "INSERT INTO football_ops.participants "
                        "(id,session_id,responsible_id,is_self,name) "
                        "VALUES (:id,:sid,:uid,:self,:name)"
                    ),
                    {**params, "id": pid, "name": name, "self": is_self},
                )
            except IntegrityError as exc:
                if getattr(exc.orig, "sqlstate", None) == "23505":
                    raise HTTPException(409, "guest_identifier_unavailable") from None
                raise
        await allocate_seats(conn, sid)
        await conn.execute(
            text("""
            INSERT INTO football_ops.registration_versions
                (session_id,responsible_id,revision,last_digest)
            VALUES (:sid,:uid,:revision,:digest) ON CONFLICT(session_id,responsible_id)
            DO UPDATE SET revision=excluded.revision,last_digest=excluded.last_digest
        """),
            {**params, "revision": revision + 1, "digest": digest},
        )
        return await snapshot(conn, session, actor.id)
