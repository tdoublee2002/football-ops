"""Manual booking operations. The session lock also serializes Matchday registration."""

from datetime import timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from sqlalchemy import text

from app.automation import (
    change,
    encode,
    event,
    on_facts,
    opened,
    promote_after_terminal,
    refresh_policy,
    revalidate,
    review_before_mutation,
    save_slot,
    slot_of,
    timestamp,
)
from app.booking_rules import Slot as RuleSlot
from app.booking_rules import deadlines, eligible_kickoff, local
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
    decision_key: str | None = None


class TaskAction(Input):
    revision: int = Field(ge=0)
    action: Literal[
        "assign",
        "start",
        "confirmed",
        "failed",
        "unreachable",
        "alternative",
        "reported_confirmed",
        "approve_offer",
        "reject_offer",
        "reconcile",
        "ceased",
    ]
    assignee: UUID | None = None
    note: str = Field(default="", max_length=500)
    released: bool = False
    offered: Slot | None = None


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


class Opening(Slot):
    booking_status: Literal["proposed", "confirmed"]


def finished(session, now):
    kickoff = session["confirmed_start"] or session["proposed_start"]
    return session["status"] in ("COMPLETED", "CANCELLED") or bool(
        kickoff
        and session["duration_minutes"]
        and kickoff + timedelta(minutes=session["duration_minutes"]) <= now
    )


async def store_confirmed_booking(conn, sid, slot):
    bid = await conn.scalar(
        text("""INSERT INTO football_ops.field_bookings(session_id,field,start_at,minutes,status)
        VALUES(:sid,:field,:start_at,:minutes,'CONFIRMED') RETURNING id"""),
        dict(slot, sid=sid),
    )
    await change(
        conn,
        """UPDATE football_ops.football_sessions SET status='BOOKED',
        field=:field,confirmed_start=:start_at,duration_minutes=:minutes WHERE id=:sid""",
        sid=sid,
        **slot,
    )
    return bid


async def record_first_confirmation(conn, sid, cid, slot, actor_id, now):
    bid = await store_confirmed_booking(conn, sid, slot)
    tid = await conn.scalar(
        text("""INSERT INTO football_ops.booking_tasks
        (session_id,kind,candidate_id,assignee,status,result_booking,finished_at)
        VALUES(:sid,'BOOK',:cid,:actor,'COMPLETED',:bid,:now) RETURNING id"""),
        dict(sid=sid, cid=cid, actor=actor_id, bid=bid, now=now),
    )
    await event(
        conn,
        sid,
        "actual:" + str(tid),
        "booking_changed",
        "members",
        now,
        {"previous": None, "new": slot},
        tid=tid,
    )


@router.post("/open-registration")
async def open_registration(body: Opening, actor: Actor, db: DB, request: Request):
    state = request.app.state
    async with db.begin() as conn:
        # Use the weekly rollover lock even when there is no current session to lock.
        await conn.execute(text("SELECT pg_advisory_xact_lock(46001,4)"))
        await conn.execute(
            text("SELECT id FROM football_ops.users WHERE id=:id FOR SHARE"), {"id": actor.id}
        )
        require_admin(await find_member(conn, actor.id))
        now = timestamp(state)
        slot = RuleSlot(body.field, body.start_at, body.minutes)
        day = local(slot.start).date()
        week = day - timedelta(days=(day.weekday() - 5) % 7)
        if not eligible_kickoff(slot, week, now, state.settings.lead_minutes):
            raise HTTPException(422, "Choose a future weekend slot within 12:00–18:00 Bangkok")
        sessions = await rows(
            conn,
            """SELECT * FROM football_ops.football_sessions
            WHERE current_match OR week_key=:week ORDER BY id FOR UPDATE""",
            week=week,
        )
        current = next((s for s in sessions if s["current_match"]), None)
        target = next((s for s in sessions if s["week_key"] == week), None)
        if target and target["status"] != "SEARCHING":
            raise HTTPException(409, "This week already has a session")
        if current and (not target or current["id"] != target["id"]):
            if not finished(current, now):
                raise HTTPException(409, "Another session is current")
            await change(
                conn,
                "UPDATE football_ops.football_sessions SET current_match=false WHERE id=:id",
                id=current["id"],
            )
        if target:
            sid = target["id"]
            if await conn.scalar(
                text("""SELECT EXISTS(SELECT FROM football_ops.booking_tasks
                WHERE session_id=:sid AND status IN ('PENDING_ASSIGNMENT','ASSIGNED','IN_PROGRESS'))
                """),
                {"sid": sid},
            ):
                raise HTTPException(409, "Contact task already open")
            await change(
                conn,
                "UPDATE football_ops.football_sessions SET current_match=true WHERE id=:sid",
                sid=sid,
            )
        else:
            sid = await conn.scalar(
                text("""INSERT INTO football_ops.football_sessions
                (week_key,current_match,status,venue,field)
                VALUES(:week,true,'SEARCHING','Polo Football Park','') RETURNING id"""),
                {"week": week},
            )
        cid = await save_slot(conn, sid, slot)
        if body.booking_status == "confirmed":
            # Capture the pre-opening facts if this week's Wednesday cutoff has passed.
            if now >= deadlines(week)[0]:
                await on_facts(conn, sid, state)
            await record_first_confirmation(
                conn, sid, cid, body.model_dump(exclude={"booking_status"}), actor.id, now
            )
        else:
            await opened(conn, sid, cid, slot, now)
        await event(
            conn,
            sid,
            "manual-opening",
            "manual_opening",
            "admin",
            now,
            {"actor": str(actor.id), "candidate": str(cid)},
        )
        await on_facts(conn, sid, state)
        return {"id": sid}


async def manual_proposal(conn, session):
    if session["status"] != "REGISTRATION_OPEN":
        return None
    return await conn.scalar(
        text("""SELECT c.id FROM football_ops.automation_events e
        JOIN football_ops.booking_candidates c ON c.session_id=e.session_id
          AND c.id::text=e.details->>'candidate'
        WHERE e.session_id=:sid AND e.event_key='manual-opening'
          AND c.start_at=:start AND c.field=:field AND c.minutes=:minutes"""),
        dict(
            sid=session["id"],
            start=session["proposed_start"],
            field=session["field"],
            minutes=session["duration_minutes"],
        ),
    )


@router.post("/{sid}/confirm-proposal/{cid}")
async def confirm_proposal(sid: UUID, cid: UUID, actor: Actor, db: DB, request: Request):
    state = request.app.state
    async with session_scope(db, actor, state, sid, write=True) as (conn, session):
        require_admin(await find_member(conn, actor.id))
        if cid != await manual_proposal(conn, session) or await actual(conn, sid):
            raise HTTPException(409, "Proposal changed")
        slot = await candidate(conn, sid, cid)
        if slot is None:
            raise HTTPException(409, "Proposal unavailable")
        now = timestamp(state)
        check_open(session, now, slot)
        await review_before_mutation(conn, session, state)
        active = await conn.scalar(
            text("""SELECT EXISTS(SELECT FROM football_ops.booking_tasks
            WHERE session_id=:sid AND status IN ('PENDING_ASSIGNMENT','ASSIGNED','IN_PROGRESS'))
            """),
            {"sid": sid},
        )
        if active:
            raise HTTPException(409, "Record the result through the active contact task")
        await record_first_confirmation(
            conn, sid, cid, {k: slot[k] for k in ("field", "start_at", "minutes")}, actor.id, now
        )
        await on_facts(conn, sid, state)
        return {"id": sid}


@router.get("/current")
async def workspace(actor: Actor, db: DB, request: Request, sid: UUID | None = None):
    async with session_scope(db, actor, request.app.state, sid) as (conn, session):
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
            manual_proposal=await manual_proposal(conn, session) if admin else None,
            can_open=admin
            and (
                finished(session, timestamp(request.app.state))
                or (
                    session["status"] == "SEARCHING"
                    and not any(t["status"] in ACTIVE for t in tasks)
                )
            ),
            session={k: v for k, v in session.items() if k not in ("critical_booking", "keep_key")},
            weeks=await rows(
                conn,
                """SELECT id,week_key,current_match FROM football_ops.football_sessions
                WHERE week_key IS NOT NULL AND status NOT IN ('CANCELLED','COMPLETED')
                ORDER BY week_key""",
            ),
            alerts=await rows(
                conn,
                """SELECT kind,details,created_at FROM football_ops.automation_events
                WHERE session_id=:sid AND (audience='members' OR :admin OR
                (audience='admin_assignee' AND details->>'assignee'=:uid))
                ORDER BY created_at DESC LIMIT 20""",
                sid=sid,
                admin=admin,
                uid=str(actor.id),
            ),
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
                WHERE session_id=:sid AND start_at>:now ORDER BY start_at,field,minutes""",
                sid=sid,
                now=timestamp(request.app.state),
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


def check_open(session, now, slot=None):
    if session["status"] not in ("SEARCHING", "REGISTRATION_OPEN", "BOOKED") or (
        slot and slot["start_at"] <= now
    ):
        raise HTTPException(409, "Session or slot unavailable")


@router.post("/{sid}/candidates")
async def propose(sid: UUID, body: Slot, actor: Actor, db: DB, request: Request):
    async with session_scope(db, actor, request.app.state, sid, write=True) as (conn, session):
        require_admin(await find_member(conn, actor.id))
        check_open(session, timestamp(request.app.state), body.model_dump())
        await conn.execute(
            text("""INSERT INTO football_ops.booking_candidates
            (session_id,field,start_at,minutes) VALUES (:sid,:field,:start_at,:minutes)
            ON CONFLICT DO NOTHING"""),
            dict(sid=sid, **body.model_dump()),
        )
        return {"ok": True}


@router.post("/{sid}/tasks")
async def create_task(sid: UUID, body: TaskRequest, actor: Actor, db: DB, request: Request):
    async with session_scope(db, actor, request.app.state, sid, write=True) as (conn, session):
        require_admin(await find_member(conn, actor.id))
        slot = await candidate(conn, sid, body.candidate)
        check_open(session, timestamp(request.app.state), slot)
        prior = await actual(conn, sid)
        if (prior["id"] if prior else None) != body.prior_booking:
            raise HTTPException(409, "Booking changed")
        windows = None
        if session["week_key"] and slot and slot["available_until"]:
            windows = revalidate(
                request.app.state, session["week_key"], slot_of(slot), slot_of(prior)
            )
        session = await refresh_policy(conn, session, request.app.state, windows)
        rec = session["recommendation"] or {}
        if session["week_key"] and (
            body.decision_key != rec.get("key")
            or (slot and str(slot["id"]) not in rec.get("choices", []))
        ):
            raise HTTPException(409, "Decision changed")
        kind = task_kind(prior, slot)
        tid = await conn.scalar(
            text("""INSERT INTO football_ops.booking_tasks
            (session_id,kind,candidate_id,prior_booking,decision_key)
            VALUES(:sid,:kind,:candidate,:prior_booking,:decision_key)
            ON CONFLICT DO NOTHING RETURNING id"""),
            dict(sid=sid, kind=kind, **body.model_dump()),
        )
        if not tid:
            raise HTTPException(409, "Contact task already open")
        await event(
            conn,
            sid,
            "new:" + str(tid),
            "awaiting_assignment",
            "admin",
            timestamp(request.app.state),
            {},
            tid=tid,
        )
        if kind == "BOOK" and slot is not None:
            await opened(conn, sid, slot["id"], slot_of(slot), timestamp(request.app.state))
            await on_facts(conn, sid, request.app.state)
        return {"id": tid}


@router.post("/{sid}/tasks/{tid}")
async def advance(sid: UUID, tid: UUID, body: TaskAction, actor: Actor, db: DB, request: Request):
    state = request.app.state
    admin_actions = ("assign", "approve_offer", "reject_offer", "reconcile")
    async with session_scope(db, actor, request.app.state, sid, write=True) as (conn, session):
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
        if body.action in admin_actions:
            require_admin(member)
        elif task["assignee"] != member.id or not (member.role == "ADMIN" or member.is_avatar):
            raise HTTPException(403)
        outcome = {
            "confirmed": "COMPLETED",
            "reconcile": "COMPLETED",
            "ceased": "CANCELLED",
            "failed": "FAILED",
        }.get(body.action)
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
        prior = None
        slot = None
        now = timestamp(state)
        offer = task["offer"]
        if body.action in ("alternative", "reported_confirmed"):
            if task["status"] != "IN_PROGRESS" or not body.offered or task["offer_state"]:
                raise HTTPException(409, "Active contact and new offer required")
            details = body.offered.model_dump()
            await change(
                conn,
                """UPDATE football_ops.booking_tasks SET offer=CAST(:offer AS jsonb),
                offer_state=:action,revision=revision+1,note=:note,review_reason='venue_response'
                WHERE id=:tid""",
                tid=tid,
                offer=encode(details),
                action=body.action,
                note=body.note,
            )
            await event(
                conn,
                sid,
                "offer:" + str(tid),
                body.action,
                "admin_assignee",
                now,
                dict(**details, assignee=assignee, note=body.note),
                tid=tid,
            )
            return {"status": "IN_PROGRESS"}
        if task["offer_state"] in ("alternative", "reported_confirmed"):
            allowed = (
                ("approve_offer", "reject_offer")
                if task["offer_state"] == "alternative"
                else ("reconcile",)
            )
            if body.action not in allowed:
                raise HTTPException(409, "Admin resolution required")
        if body.action in ("approve_offer", "reject_offer", "reconcile"):
            if not offer or task["status"] != "IN_PROGRESS":
                raise HTTPException(409, "No open offer")
            if body.action != "reconcile":
                if task["offer_state"] != "alternative":
                    raise HTTPException(409, "Confirmed facts require reconciliation")
                if body.action == "approve_offer" and session["week_key"]:
                    session = await refresh_policy(conn, session, state)
                await change(
                    conn,
                    """UPDATE football_ops.booking_tasks SET status='CANCELLED',
                    offer_state=:resolution,revision=revision+1,finished_at=:now WHERE id=:tid""",
                    tid=tid,
                    resolution=body.action,
                    now=now,
                )
                if body.action == "approve_offer":
                    proposed = Slot.model_validate(offer)
                    slot = RuleSlot(proposed.field, proposed.start_at, proposed.minutes)
                    check_open(
                        session, timestamp(request.app.state), offer | {"start_at": slot.start}
                    )
                    if session["week_key"]:
                        rec = session["recommendation"]
                        if rec["critical"] or (
                            task["prior_booking"] is None and rec["reason"] == "insufficient_count"
                        ):
                            raise HTTPException(409, "Booking conditions changed")
                        if not eligible_kickoff(
                            slot, session["week_key"], timestamp(state), state.settings.lead_minutes
                        ):
                            raise HTTPException(409, "Offer outside booking window")
                    cid = await save_slot(conn, sid, slot)
                    prior = await actual(conn, sid)
                    kind = task_kind(prior, offer | {"start_at": slot.start})
                    inserted = await change(
                        conn,
                        """INSERT INTO football_ops.booking_tasks(
                        session_id,kind,
                        candidate_id,prior_booking,decision_key)
                        VALUES(:sid,:kind,:cid,:bid,:key) RETURNING id""",
                        sid=sid,
                        kind=kind,
                        cid=cid,
                        bid=task["prior_booking"],
                        key=(session["recommendation"] or {}).get("key"),
                    )
                    next_tid = inserted.scalar_one()
                    await event(
                        conn,
                        sid,
                        "new:" + str(next_tid),
                        "awaiting_assignment",
                        "admin",
                        now,
                        {},
                        tid=next_tid,
                    )
                else:
                    await on_facts(conn, sid, state)
                return {"status": "CANCELLED"}
            if task["offer_state"] != "reported_confirmed":
                raise HTTPException(409, "No confirmed facts to reconcile")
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
            slot = await candidate(conn, sid, task["candidate_id"])
            windows = None
            if session["week_key"] and slot and slot["available_until"]:
                windows = revalidate(
                    state, session["week_key"], slot_of(slot), slot_of(await actual(conn, sid))
                )
            session = await refresh_policy(conn, session, state, windows)
            task = (
                await rows(conn, "SELECT * FROM football_ops.booking_tasks WHERE id=:tid", tid=tid)
            )[0]
            if task["status"] != "ASSIGNED":
                raise HTTPException(409, "Task is not assigned")
            rec = session["recommendation"] or {}
            if task["review_reason"] or (
                task["decision_key"] and rec.get("key") != task["decision_key"]
            ):
                raise HTTPException(409, "Review before further contact")
            if (
                task["kind"] == "CANCEL"
                and rec.get("critical")
                and rec.get("reason") != "missed_cutoff"
            ):
                from app.booking_rules import deadlines

                if now >= deadlines(session["week_key"])[1]:
                    raise HTTPException(409, "Cutoff passed; admin review required")
            check_open(session, timestamp(request.app.state), slot)
            selected_slot = slot_of(slot)
            if (
                session["week_key"]
                and selected_slot
                and not eligible_kickoff(
                    selected_slot,
                    session["week_key"],
                    timestamp(state),
                    state.settings.lead_minutes,
                )
            ):
                raise HTTPException(409, "Slot outside booking window")
            status = "IN_PROGRESS"
        else:
            if task["status"] != "IN_PROGRESS":
                raise HTTPException(409, "Start task first")
            status = outcome or "IN_PROGRESS"
            if body.action in ("confirmed", "reconcile"):
                await review_before_mutation(conn, session, state)
                prior = await actual(conn, sid)
                if (prior["id"] if prior else None) != task["prior_booking"]:
                    raise HTTPException(409, "Booking changed")
                slot = await candidate(conn, sid, task["candidate_id"])
                if body.action == "reconcile":
                    reported = Slot.model_validate(offer)
                    slot = {
                        "field": reported.field,
                        "start_at": reported.start_at,
                        "minutes": reported.minutes,
                    }
                if (
                    prior
                    and slot
                    and (prior["field"], prior["start_at"]) != (slot["field"], slot["start_at"])
                    and not body.released
                ):
                    raise HTTPException(422, "Confirm old slot release")
                if prior:
                    await conn.execute(
                        text("UPDATE football_ops.field_bookings SET status=:status WHERE id=:id"),
                        {"id": prior["id"], "status": "REPLACED" if slot else "CANCELLED"},
                    )
                if slot:
                    result = await store_confirmed_booking(conn, sid, slot)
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
        if body.action == "assign" and assignee != task["assignee"]:
            await event(
                conn,
                sid,
                f"assigned:{tid}:{task['revision']}",
                "assigned",
                "assignee",
                now,
                {},
                tid=tid,
            )
        if outcome:
            if status == "COMPLETED":
                await event(
                    conn,
                    sid,
                    "actual:" + str(tid),
                    "booking_changed",
                    "members",
                    now,
                    {
                        "previous": dict(prior) if prior else None,
                        "new": dict(slot) if slot else None,
                    },
                )
            await on_facts(conn, sid, state)
            if status == "COMPLETED" and slot is None:
                await promote_after_terminal(conn, sid, now)
        return {"status": status}


class Keep(Input):
    key: str


@router.post("/{sid}/keep")
async def keep_booking(sid: UUID, body: Keep, actor: Actor, db: DB, request: Request):
    async with session_scope(db, actor, request.app.state, sid, write=True) as (conn, session):
        require_admin(await find_member(conn, actor.id))
        session = await refresh_policy(conn, session, request.app.state)
        rec = session["recommendation"] or {}
        if body.key != rec.get("key") or rec.get("reason") != "reduce_or_keep":
            raise HTTPException(409, "Review changed")
        await change(
            conn,
            "UPDATE football_ops.football_sessions SET keep_key=:key WHERE id=:sid",
            key=rec["keep_key"],
            sid=sid,
        )
        await on_facts(conn, sid, request.app.state)
        return {"status": "KEEP"}
