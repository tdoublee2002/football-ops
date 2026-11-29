"""Transactional M4 shell. Only an offline observation source is supported."""

import json
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from hashlib import sha256

from fastapi import HTTPException
from sqlalchemy import text

from app.availability import AvailabilityUnknown
from app.booking_rules import (
    Action,
    Slot,
    band,
    deadlines,
    decide,
    eligible_kickoff,
    local,
    week_at,
)


async def records(conn, sql, **params):
    return (await conn.execute(text(sql), params)).mappings().all()


async def change(conn, sql, **params):
    return await conn.execute(text(sql), params)


def encode(value):
    return json.dumps(value, default=str, sort_keys=True)


def slot_of(row):
    return Slot(row["field"], row["start_at"], row["minutes"]) if row else None


def timestamp(state):
    return state.clock() if state.clock else datetime.now(UTC)


async def event(conn, sid, key, kind, audience, now, details, *, tid=None):
    from app.inbox import publish

    inserted = await change(
        conn,
        """INSERT INTO football_ops.automation_events
        VALUES(:sid,:key,:kind,:audience,CAST(:details AS jsonb),:now)
        ON CONFLICT DO NOTHING RETURNING event_key""",
        sid=sid,
        key=key,
        kind=kind,
        audience=audience,
        now=now,
        details=encode(details),
    )

    if inserted.first():
        await publish(conn, key, kind, now, sid=sid, tid=tid, details=details)


async def save_slot(conn, sid, slot, until=None):
    return await conn.scalar(
        text("""INSERT INTO football_ops.booking_candidates
        (session_id,field,start_at,minutes,available_until)
        VALUES(:sid,:field,:start,:minutes,:until)
        ON CONFLICT(session_id,field,start_at,minutes) DO UPDATE SET
        available_until=coalesce(excluded.available_until,football_ops.booking_candidates.available_until)
        RETURNING id"""),
        dict(sid=sid, until=until, **asdict(slot)),
    )


def observe(state, week):
    try:
        return state.availability.observe(week)
    except OSError as exc:
        raise AvailabilityUnknown("Observation failed") from exc


def revalidate(state, week, slot, prior=None):
    try:
        windows = observe(state, week)
    except AvailabilityUnknown as exc:
        raise HTTPException(503, "Availability unknown") from exc
    if not eligible_kickoff(slot, week, timestamp(state), state.settings.lead_minutes):
        raise HTTPException(409, "Slot outside booking window")
    needed = (
        prior.end
        if prior and prior.field == slot.field and prior.start == slot.start
        else slot.start
    )
    if needed >= slot.end:
        return windows
    if not any(w.field == slot.field and w.start <= needed and w.end >= slot.end for w in windows):
        raise HTTPException(409, "Availability changed")
    return windows


async def opened(conn, sid, cid, slot, now):
    await change(
        conn,
        """UPDATE football_ops.football_sessions SET status='REGISTRATION_OPEN',
        field=:field,proposed_start=:start,duration_minutes=:minutes WHERE id=:sid""",
        sid=sid,
        **asdict(slot),
    )
    await event(
        conn,
        sid,
        "opening:" + str(cid),
        "registration_open",
        "members",
        now,
        dict(**asdict(slot), confirmed=False),
    )


async def evaluate(conn, sid, state, windows=None):
    """Called inside the session's mutation or job transaction, after taking its lock."""
    s = (
        await records(
            conn, "SELECT * FROM football_ops.football_sessions WHERE id=:sid FOR UPDATE", sid=sid
        )
    )[0]
    week = s["week_key"]
    if not week:
        return
    now = timestamp(state)
    bookings = await records(
        conn,
        """SELECT * FROM football_ops.field_bookings
        WHERE session_id=:sid AND status='CONFIRMED'""",
        sid=sid,
    )
    actual = bookings[0] if bookings else None
    prior = slot_of(actual)
    bid = actual["id"] if actual else None
    n = await conn.scalar(
        text("""SELECT count(*) FROM football_ops.participants WHERE session_id=:sid
        AND seat IS NOT NULL AND withdrawn_at IS NULL"""),
        {"sid": sid},
    )
    keep_key = f"{bid}:{band(n)}"
    keep = s["keep_key"] == keep_key
    if s["keep_key"] and not keep:
        await change(
            conn, "UPDATE football_ops.football_sessions SET keep_key=NULL WHERE id=:sid", sid=sid
        )
    review, cutoff = deadlines(week)
    critical = s["critical_booking"]
    if now >= review and s["reviewed_at"] is None:
        critical = bid if n < 12 and bid else None
        await change(
            conn,
            """UPDATE football_ops.football_sessions SET
            reviewed_at=:now,critical_booking=:critical WHERE id=:sid""",
            now=now,
            critical=critical,
            sid=sid,
        )
    tasks = await records(
        conn,
        """SELECT * FROM football_ops.booking_tasks WHERE session_id=:sid
        AND status IN ('PENDING_ASSIGNMENT','ASSIGNED','IN_PROGRESS')""",
        sid=sid,
    )
    task = tasks[0] if tasks else None
    incident = critical
    critical = bool(incident and bid and s["status"] not in ("CANCELLED", "COMPLETED"))
    if critical:
        incident_task = (
            task["id"]
            if task
            else await conn.scalar(
                text(
                    """SELECT id FROM football_ops.booking_tasks
                    WHERE session_id=:sid AND prior_booking=:bid AND assignee IS NOT NULL
                    ORDER BY created_at DESC,id DESC LIMIT 1"""
                ),
                {"sid": sid, "bid": incident},
            )
        )
        for minute, label in [
            (0, "urgent_cancel"),
            (15, "reminder"),
            (60, "urgent"),
            (105, "final"),
            (120, "missed_cutoff"),
        ]:
            if now >= review + timedelta(minutes=minute) and (minute == 120 or now < cutoff):
                await event(
                    conn,
                    sid,
                    f"{incident}:{label}",
                    label,
                    "admin" if minute < 60 else "admin_assignee",
                    now,
                    {"assignee": task["assignee"] if task else None, "cutoff": cutoff},
                    tid=incident_task,
                )

    def policy(windows=None):
        return decide(
            windows=windows,
            week=week,
            now=now,
            count=n,
            booking=prior,
            status=s["status"],
            critical=critical,
            keep=keep,
            increment=state.settings.booking_increment,
            target_time=state.settings.target_start,
            lead=state.settings.lead_minutes,
        )

    decision = policy()
    if decision.action == Action.SEARCH:
        try:
            decision = policy(observe(state, week) if windows is None else windows)
        except AvailabilityUnknown:
            # Keep the independent Wednesday receipt and all existing booking facts.
            # A missing observation cannot authorize another venue call.
            await event(
                conn, sid, f"unknown:{now.date()}", "availability_unknown", "admin", now, {}
            )
            if (
                task
                and task["status"] == "IN_PROGRESS"
                and (s["recommendation"] or {}).get("keep_key") != keep_key
            ):
                await change(
                    conn,
                    "UPDATE football_ops.booking_tasks SET review_reason='conditions_changed' "
                    "WHERE id=:tid",
                    tid=task["id"],
                )
                await event(
                    conn,
                    sid,
                    f"review:{task['id']}:{keep_key}",
                    "contact_review",
                    "admin_assignee",
                    now,
                    {"assignee": task["assignee"], "decision_key": "conditions_changed"},
                    tid=task["id"],
                )
            return False
    ids = []
    for slot in decision.slots:
        until = (
            None
            if decision.reason == "reduce_or_keep"
            else now + timedelta(minutes=state.settings.candidate_ttl)
        )
        ids.append(await save_slot(conn, sid, slot, until))
    basis = "early_unbooked" if not prior and now < review else keep_key
    key = sha256(encode([decision.action, decision.reason, ids, basis]).encode()).hexdigest()
    rec = dict(
        action=decision.action,
        reason=decision.reason,
        choices=ids,
        target=decision.target,
        count=n,
        key=key,
        keep_key=keep_key,
        critical=critical,
        cutoff=cutoff,
    )
    old = s["recommendation"] or {}
    await change(
        conn,
        "UPDATE football_ops.football_sessions SET recommendation=CAST(:rec AS jsonb) "
        "WHERE id=:sid",
        rec=encode(rec),
        sid=sid,
    )
    if now >= review and not critical and decision.action == Action.REVIEW:
        await event(
            conn, sid, "wednesday:" + key, "wednesday_review", "admin", now, {"decision_key": key}
        )
    if task:
        # A human-approved choice among tied options is still valid on reevaluation.
        same = (
            (
                decision.action == Action.CANCEL
                and task["kind"] == "CANCEL"
                and task["prior_booking"] == bid
            )
            or task["decision_key"] == key
            or (
                task["candidate_id"] in ids
                and task["prior_booking"] == bid
                and old.get("reason") == decision.reason
                and old.get("keep_key") == keep_key
            )
        )
        if same and not task["review_reason"]:
            if task["decision_key"] != key:
                await change(
                    conn,
                    "UPDATE football_ops.booking_tasks SET decision_key=:key WHERE id=:id",
                    key=key,
                    id=task["id"],
                )
            return
        if task["status"] == "IN_PROGRESS":
            await change(
                conn,
                "UPDATE football_ops.booking_tasks SET review_reason=:reason WHERE id=:tid",
                reason=decision.reason,
                tid=task["id"],
            )
            await event(
                conn,
                sid,
                f"review:{task['id']}:{key}",
                "contact_review",
                "admin_assignee",
                now,
                {
                    "assignee": task["assignee"],
                    "reason": decision.reason,
                    "decision_key": key,
                },
                tid=task["id"],
            )
            return
        await change(
            conn,
            """UPDATE football_ops.booking_tasks SET status='CANCELLED',
            review_reason=:reason,revision=revision+1 WHERE id=:tid""",
            tid=task["id"],
            reason=decision.reason,
        )
    if decision.action not in (Action.BOOK, Action.EXTEND, Action.CHANGE_SLOT, Action.CANCEL):
        return
    failed = await conn.scalar(
        text("""SELECT 1 FROM football_ops.booking_tasks WHERE session_id=:sid
        AND decision_key=:key AND status='FAILED' LIMIT 1"""),
        {"sid": sid, "key": key},
    )
    if failed and old.get("key") == key:
        return
    if ids:
        revalidate(state, week, decision.slots[0], prior)
    inserted = await change(
        conn,
        """INSERT INTO football_ops.booking_tasks(session_id,kind,candidate_id,
        prior_booking,decision_key) VALUES(:sid,:kind,:cid,:bid,:key) RETURNING id""",
        sid=sid,
        kind=decision.action,
        cid=ids[0] if ids else None,
        bid=bid,
        key=key,
    )
    tid = inserted.scalar_one()
    await event(conn, sid, "new:" + str(tid), "awaiting_assignment", "admin", now, {}, tid=tid)
    if decision.action == Action.BOOK:
        await opened(conn, sid, ids[0], decision.slots[0], now)
        if s["status"] == "SEARCHING":
            await evaluate(conn, sid, state)


async def on_facts(conn, sid, state):
    # Venue outages must not roll back real roster/contact facts.
    try:
        async with conn.begin_nested():
            await evaluate(conn, sid, state)
    except AvailabilityUnknown, HTTPException:
        now = timestamp(state)
        await event(
            conn, sid, "deferred:" + str(now.date()), "evaluation_deferred", "admin", now, {}
        )


async def rollover(conn, now, initialize):
    # Shared by all jobs; selected in deterministic week order.
    await conn.execute(text("SELECT pg_advisory_xact_lock(46001,4)"))
    week = week_at(now)
    if initialize:
        legacy = await records(
            conn,
            """SELECT id FROM football_ops.football_sessions
            WHERE week_key IS NULL AND (coalesce(confirmed_start,proposed_start)
            AT TIME ZONE 'Asia/Bangkok')::date BETWEEN :week AND :sunday FOR UPDATE""",
            week=week,
            sunday=week + timedelta(days=1),
        )
        if len(legacy) > 1:
            raise HTTPException(409, "Ambiguous legacy match week")
        if legacy:
            await change(
                conn,
                "UPDATE football_ops.football_sessions SET week_key=:week WHERE id=:id",
                week=week,
                id=legacy[0]["id"],
            )
        await change(
            conn,
            """INSERT INTO football_ops.football_sessions
            (week_key,status,venue,field) VALUES(:week,'SEARCHING','Polo Football Park','')
            ON CONFLICT(week_key) DO NOTHING""",
            week=week,
        )
    current = await records(
        conn, "SELECT * FROM football_ops.football_sessions WHERE current_match FOR UPDATE"
    )
    if current:
        old = current[0]
        kickoff = old["confirmed_start"] or old["proposed_start"]
        if old["status"] not in ("COMPLETED", "CANCELLED") and (
            not old["week_key"]
            or old["week_key"] >= week
            or (kickoff and local(kickoff).weekday() == 6)
        ):
            return
    await select_next(conn, week, current[0]["week_key"] if current else None)


async def select_next(conn, week, previous):
    pending = await records(
        conn,
        """SELECT id FROM football_ops.football_sessions
        WHERE week_key<=:week AND week_key>coalesce(CAST(:previous AS date),'-infinity'::date)
        AND NOT current_match AND status NOT IN ('COMPLETED','CANCELLED')
        ORDER BY week_key LIMIT 1 FOR UPDATE""",
        week=week,
        previous=previous,
    )
    if pending:
        await change(
            conn,
            "UPDATE football_ops.football_sessions SET current_match=false WHERE current_match",
        )
        await change(
            conn,
            "UPDATE football_ops.football_sessions SET current_match=true WHERE id=:id",
            id=pending[0]["id"],
        )


async def refresh_policy(conn, session, state, windows=None):
    if not session["week_key"]:
        return session
    try:
        if await evaluate(conn, session["id"], state, windows) is False:
            raise AvailabilityUnknown("Observation missing")
    except AvailabilityUnknown as exc:
        raise HTTPException(503, "Availability unknown") from exc
    return (
        await records(
            conn, "SELECT * FROM football_ops.football_sessions WHERE id=:sid", sid=session["id"]
        )
    )[0]


async def review_before_mutation(conn, session, state):
    # Capture Wednesday facts before a roster or contact write crosses the review boundary.
    if (
        session["week_key"]
        and session["reviewed_at"] is None
        and timestamp(state) >= deadlines(session["week_key"])[0]
    ):
        await on_facts(conn, session["id"], state)


async def promote_after_terminal(conn, sid, now):
    current = await records(
        conn,
        "SELECT week_key FROM football_ops.football_sessions WHERE id=:sid AND current_match",
        sid=sid,
    )
    if current:
        await select_next(conn, week_at(now), current[0]["week_key"])
