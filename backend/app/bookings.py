"""Manual booking operations. The session lock also serializes Matchday registration."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from sqlalchemy import text

from app.matchday import session_scope
from app.membership import DB, Actor, find_member, require_admin

router = APIRouter(prefix="/api/v1/booking")
ACTIVE = ("PENDING_ASSIGNMENT", "ASSIGNED", "IN_PROGRESS")


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Slot(Input):
    field: Literal["POLO 1", "POLO 2", "POLO 3", "POLO 4"]
    start_at: AwareDatetime
    minutes: int = Field(gt=0, le=1440)


class TaskRequest(Input):
    candidate: UUID | None
    prior_booking: UUID | None


class TaskAction(Input):
    revision: int = Field(ge=0)
    action: Literal["assign", "start", "confirmed", "failed", "unreachable"]
    assignee: UUID | None = None
    note: str = Field(default="", max_length=500)
    released: bool = False


def task_kind(prior, slot):
    if prior is None:
        if slot is None:
            raise HTTPException(422, "Choose a candidate")
        return "BOOK"
    if slot is None:
        return "CANCEL"
    if (prior["start_at"], prior["field"]) != (slot["start_at"], slot["field"]):
        return "CHANGE_SLOT"
    if prior["minutes"] == slot["minutes"]:
        raise HTTPException(409, "Slot already confirmed")
    return "EXTEND" if slot["minutes"] > prior["minutes"] else "REDUCE"


async def rows(conn, sql, **params):
    return list((await conn.execute(text(sql), params)).mappings())


async def actual(conn, sid):
    records = await rows(
        conn,
        """SELECT * FROM football_ops.field_bookings
        WHERE session_id=:sid AND status='CONFIRMED'""",
        sid=sid,
    )
    return records[0] if records else None


async def candidate(conn, sid, cid):
    if cid is None:
        return None
    records = await rows(
        conn,
        """SELECT * FROM football_ops.booking_candidates
        WHERE session_id=:sid AND id=:cid""",
        sid=sid,
        cid=cid,
    )
    if not records:
        raise HTTPException(404, "Unknown candidate")
    return records[0]


@router.get("/current")
async def workspace(actor: Actor, db: DB):
    async with session_scope(db, actor) as (conn, session):
        member = await find_member(conn, actor.id)
        admin = member.role == "ADMIN"
        if not admin and not member.is_avatar:
            raise HTTPException(403)
        if not session:
            return None
        sid = session["id"]
        tasks = await rows(
            conn,
            """SELECT t.*, u.display_name AS assignee_name,
            c.field,c.start_at,c.minutes, b.field AS prior_field,b.start_at AS prior_start,
            b.minutes AS prior_minutes FROM football_ops.booking_tasks t
            LEFT JOIN football_ops.booking_candidates c ON c.id=t.candidate_id
            LEFT JOIN football_ops.field_bookings b ON b.id=t.prior_booking
            LEFT JOIN football_ops.users u ON u.id=t.assignee
            WHERE t.session_id=:sid AND (:admin OR t.assignee=:uid)
            ORDER BY t.created_at DESC,t.id""",
            sid=sid,
            admin=admin,
            uid=actor.id,
        )
        return dict(
            session=session,
            actual=await actual(conn, sid),
            tasks=tasks,
            players=await conn.scalar(
                text("""SELECT count(*) FROM football_ops.participants
                WHERE session_id=:sid AND seat IS NOT NULL AND withdrawn_at IS NULL"""),
                {"sid": sid},
            ),
            pending_members=await conn.scalar(
                text("SELECT count(*) FROM football_ops.users WHERE membership_status='PENDING'")
            )
            if admin
            else None,
            candidates=await rows(
                conn,
                """SELECT * FROM football_ops.booking_candidates
                WHERE session_id=:sid AND start_at>now() ORDER BY start_at,field,minutes""",
                sid=sid,
            )
            if admin
            else [],
            eligible=await rows(
                conn,
                """SELECT id,display_name FROM football_ops.users
                WHERE membership_status='APPROVED' AND (role='ADMIN' OR is_avatar)
                ORDER BY display_name,id""",
            )
            if admin
            else [],
        )


async def check_open(conn, session, slot=None):
    now = await conn.scalar(text("SELECT clock_timestamp()"))
    if session["status"] not in ("SEARCHING", "REGISTRATION_OPEN", "BOOKED") or (
        slot and slot["start_at"] <= now
    ):
        raise HTTPException(409, "Session or slot unavailable")


@router.post("/{sid}/candidates")
async def propose(sid: UUID, body: Slot, actor: Actor, db: DB):
    async with session_scope(db, actor, sid, write=True) as (conn, session):
        require_admin(await find_member(conn, actor.id))
        await check_open(conn, session, body.model_dump())
        await conn.execute(
            text("""INSERT INTO football_ops.booking_candidates
            (session_id,field,start_at,minutes) VALUES (:sid,:field,:start_at,:minutes)
            ON CONFLICT DO NOTHING"""),
            dict(sid=sid, **body.model_dump()),
        )
        return {"ok": True}


@router.post("/{sid}/tasks")
async def create_task(sid: UUID, body: TaskRequest, actor: Actor, db: DB):
    async with session_scope(db, actor, sid, write=True) as (conn, session):
        require_admin(await find_member(conn, actor.id))
        slot = await candidate(conn, sid, body.candidate)
        await check_open(conn, session, slot)
        prior = await actual(conn, sid)
        if (prior["id"] if prior else None) != body.prior_booking:
            raise HTTPException(409, "Booking changed")
        kind = task_kind(prior, slot)
        tid = await conn.scalar(
            text("""INSERT INTO football_ops.booking_tasks
            (session_id,kind,candidate_id,prior_booking)
            VALUES(:sid,:kind,:candidate,:prior_booking)
            ON CONFLICT DO NOTHING RETURNING id"""),
            dict(sid=sid, kind=kind, **body.model_dump()),
        )
        if not tid:
            raise HTTPException(409, "Contact task already open")
        if kind == "BOOK" and slot is not None:
            await conn.execute(
                text("""UPDATE football_ops.football_sessions SET
                status='REGISTRATION_OPEN',field=:field,proposed_start=:start_at,
                duration_minutes=:minutes
                        WHERE id=:sid"""),
                dict(slot, sid=sid),
            )
        return {"id": tid}


@router.post("/{sid}/tasks/{tid}")
async def advance(sid: UUID, tid: UUID, body: TaskAction, actor: Actor, db: DB):
    async with session_scope(db, actor, sid, write=True) as (conn, session):
        member = await find_member(conn, actor.id)
        records = await rows(
            conn,
            "SELECT * FROM football_ops.booking_tasks WHERE id=:tid AND session_id=:sid",
            tid=tid,
            sid=sid,
        )
        if not records:
            raise HTTPException(404)
        task = records[0]
        if body.action == "assign":
            require_admin(member)
        elif task["assignee"] != member.id or not (member.role == "ADMIN" or member.is_avatar):
            raise HTTPException(403)
        outcome = {"confirmed": "COMPLETED", "failed": "FAILED"}.get(body.action)
        if (
            outcome
            and task["status"] == outcome
            and task["revision"] == body.revision + 1
            and task["note"] == body.note
        ):
            return {"status": outcome}
        if task["revision"] != body.revision or task["status"] not in ACTIVE:
            raise HTTPException(409, "Stale task")
        assignee = task["assignee"]
        result = None
        if body.action == "assign":
            if task["status"] == "IN_PROGRESS":
                raise HTTPException(409, "Contact in progress")
            eligible = await conn.scalar(
                text("""SELECT id FROM football_ops.users WHERE id=:uid
                AND membership_status='APPROVED' AND (role='ADMIN' OR is_avatar) FOR SHARE"""),
                {"uid": body.assignee},
            )
            if not eligible:
                raise HTTPException(422, "Ineligible assignee")
            assignee = eligible
            status = "ASSIGNED"
        elif body.action == "start":
            if task["status"] != "ASSIGNED":
                raise HTTPException(409, "Task is not assigned")
            status = "IN_PROGRESS"
        else:
            if task["status"] != "IN_PROGRESS":
                raise HTTPException(409, "Start task first")
            status = outcome or "IN_PROGRESS"
            if body.action == "confirmed":
                prior = await actual(conn, sid)
                if (prior["id"] if prior else None) != task["prior_booking"]:
                    raise HTTPException(409, "Booking changed")
                slot = await candidate(conn, sid, task["candidate_id"])
                await check_open(conn, session, slot)
                if task["kind"] == "CHANGE_SLOT" and not body.released:
                    raise HTTPException(422, "Confirm old slot release")
                if prior:
                    await conn.execute(
                        text("UPDATE football_ops.field_bookings SET status=:status WHERE id=:id"),
                        {"id": prior["id"], "status": "REPLACED" if slot else "CANCELLED"},
                    )
                if slot:
                    result = await conn.scalar(
                        text("""INSERT INTO football_ops.field_bookings
                        (session_id,field,start_at,minutes,status)
                        VALUES(:sid,:field,:start_at,:minutes,'CONFIRMED') RETURNING id"""),
                        dict(slot, sid=sid),
                    )
                    await conn.execute(
                        text("""UPDATE football_ops.football_sessions SET status='BOOKED',
                        field=:field,confirmed_start=:start_at,duration_minutes=:minutes
                        WHERE id=:sid"""),
                        dict(slot, sid=sid),
                    )
                else:
                    await conn.execute(
                        text("""UPDATE football_ops.football_sessions SET status='CANCELLED',
                        confirmed_start=NULL WHERE id=:sid"""),
                        {"sid": sid},
                    )
        await conn.execute(
            text("""UPDATE football_ops.booking_tasks SET status=:status,
            assignee=:assignee,revision=revision+1,note=:note,result_booking=:result,
            finished_at=CASE WHEN :done THEN now() END WHERE id=:tid"""),
            dict(
                status=status,
                assignee=assignee,
                note=body.note,
                result=result,
                done=bool(outcome),
                tid=tid,
            ),
        )
        return {"status": status}
