import asyncio
from datetime import timedelta
from email.utils import parsedate_to_datetime
from uuid import UUID

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import text

from app import webpush
from app.automation import timestamp
from app.inbox import ACCESS, STAGES, destination_for
from app.membership import DB, Actor

router = APIRouter(prefix="/api/v1/push")
ACTIVE = "s.active AND s.owner_id=u.id AND (u.role='ADMIN' OR u.is_avatar)"
RETRY = (1, 5, 15)


class Subscription(BaseModel):
    installation: UUID
    endpoint: str = Field(max_length=2048)
    p256dh: str = Field(max_length=96)
    auth: str = Field(max_length=32)


@router.post("/subscriptions")
async def subscribe(body: Subscription, actor: Actor, db: DB):
    try:
        webpush.validate_subscription(body.endpoint, body.p256dh, body.auth)
    except ValueError:
        raise HTTPException(422, "Unsupported push subscription") from None
    p = dict(body.model_dump(), uid=actor.id)
    async with db.begin() as conn:
        if not await conn.scalar(
            text("""SELECT true FROM football_ops.users WHERE id=:uid
            AND membership_status='APPROVED' AND (role='ADMIN' OR is_avatar) FOR SHARE"""),
            p,
        ):
            raise HTTPException(403)
        await conn.execute(text("SELECT pg_advisory_xact_lock(46001,5)"))
        old = (
            (
                await conn.execute(
                    text("""SELECT * FROM football_ops.push_subscriptions
            WHERE active AND (installation=:installation OR endpoint=:endpoint) FOR UPDATE"""),
                    p,
                )
            )
            .mappings()
            .all()
        )
        for row in old:
            if row["installation"] != body.installation:
                raise HTTPException(409, "Subscription already in use")
            if row["owner_id"] == actor.id and all(
                row[k] == p[k] for k in ("endpoint", "p256dh", "auth")
            ):
                return {"binding": row["id"]}
        await conn.execute(
            text("""UPDATE football_ops.push_subscriptions SET active=false,updated_at=now()
            WHERE active AND installation=:installation"""),
            p,
        )
        binding = await conn.scalar(
            text("""INSERT INTO football_ops.push_subscriptions
            (owner_id,installation,endpoint,p256dh,auth)
            VALUES(:uid,:installation,:endpoint,:p256dh,:auth)
            RETURNING id"""),
            p,
        )
        return {"binding": binding}


class RevokeBinding(BaseModel):
    installation: UUID


@router.delete("/subscriptions/{binding}")
async def unsubscribe(binding: UUID, actor: Actor, db: DB, proof: RevokeBinding | None = None):
    async with db.begin() as conn:
        await conn.execute(
            text("""UPDATE football_ops.push_subscriptions SET active=false,updated_at=now()
            WHERE id=:bid AND active AND (owner_id=:uid OR installation=CAST(:install AS uuid))"""),
            {"uid": actor.id, "bid": binding, "install": proof.installation if proof else None},
        )
    return {"ok": True}


@router.get("/subscriptions/{binding}")
async def subscription_status(binding: UUID, actor: Actor, db: DB):
    async with db.connect() as conn:
        active = await conn.scalar(
            text(f"""SELECT true FROM football_ops.push_subscriptions s
          JOIN football_ops.users u ON u.id=s.owner_id WHERE s.id=:bid AND u.id=:uid
          AND u.membership_status='APPROVED' AND {ACTIVE}"""),
            {"uid": actor.id, "bid": binding},
        )
    return {"active": bool(active)}


FACTS = f"""SELECT d.*,u.role,n.kind,n.urgent,n.expires_at,n.decision_key,n.source,n.session_id,
    s.endpoint,s.p256dh,s.auth,({ACCESS} AND {ACTIVE}) authorized,
    t.status task_status,t.kind task_kind,t.review_reason,t.offer_state,
    f.week_key,f.critical_booking,f.recommendation,f.status session_status,
    f.confirmed_start,f.proposed_start,
    EXISTS(SELECT FROM football_ops.field_bookings b WHERE b.session_id=f.id
           AND b.status='CONFIRMED') booked,
    person.membership_status subject_status
    FROM football_ops.push_deliveries d
    JOIN football_ops.notifications n ON n.id=d.notification_id
    JOIN football_ops.users u ON u.id=n.recipient
    JOIN football_ops.push_subscriptions s ON s.id=d.subscription_id
    LEFT JOIN football_ops.football_sessions f ON f.id=n.session_id
    LEFT JOIN football_ops.booking_tasks t ON t.id=n.task_id
    LEFT JOIN football_ops.users person ON person.id=n.subject_id"""


def lifetime(r, now):
    from app.booking_rules import deadlines

    kind = r["kind"]
    end = r["expires_at"]
    if not r["authorized"] or r["session_status"] in ("COMPLETED", "CANCELLED"):
        return 0
    if kind in STAGES:
        if (
            not r["critical_booking"]
            or str(r["critical_booking"]) not in r["source"]
            or not r["booked"]
        ):
            return 0
    elif kind == "membership_request":
        if r["subject_status"] != "PENDING":
            return 0
    elif kind == "wednesday_review":
        if (r["recommendation"] or {}).get("key") != r["decision_key"]:
            return 0
    else:
        if r["task_status"] != {
            "awaiting_assignment": "PENDING_ASSIGNMENT",
            "assigned": "ASSIGNED",
        }.get(kind, "IN_PROGRESS"):
            return 0
        if kind in ("alternative", "reported_confirmed") and r["offer_state"] != kind:
            return 0
        if kind == "contact_review":
            current_key = (
                "conditions_changed"
                if r["review_reason"] == "conditions_changed"
                else (r["recommendation"] or {}).get("key")
            )
            if not r["review_reason"] or r["offer_state"] or current_key != r["decision_key"]:
                return 0
        if r["week_key"] and r["critical_booking"]:
            end = min(end, deadlines(r["week_key"])[1])
    if kickoff := r["confirmed_start"] or r["proposed_start"]:
        end = min(end, kickoff)
    return max(0, int((end - now).total_seconds()))


@router.get("/subscriptions/{binding}/messages/{nid}")
async def verify(binding: UUID, nid: int, actor: Actor, db: DB, request: Request):
    async with db.connect() as conn:
        row = (
            (
                await conn.execute(
                    text(FACTS + " WHERE u.id=:uid AND s.id=:bid AND n.id=:nid"),
                    {"uid": actor.id, "bid": binding, "nid": nid},
                )
            )
            .mappings()
            .first()
        )
        if not row or not lifetime(row, timestamp(request.app.state)):
            raise HTTPException(404)
        return {"href": destination_for(row)}


def next_retry(first, attempt, now, header):
    when = first + timedelta(minutes=RETRY[attempt - 1])
    if header:
        try:
            after = (
                now + timedelta(seconds=min(int(header.strip()[:10]), 315360000))
                if header.strip().isdigit()
                else parsedate_to_datetime(header)
            )
            when = max(when, after)
        except ValueError, TypeError, OverflowError:
            pass
    return when


async def dispatch(db, state, limit=100):
    provider = getattr(state, "push_provider", None)
    if not provider and not state.settings.push_delivery_enabled:
        return 0
    handled = 0
    for _ in range(limit):
        now = timestamp(state)
        async with db.begin() as conn:
            row = (
                (
                    await conn.execute(
                        text(
                            FACTS
                            + """ WHERE d.state IN ('queued','sending') AND d.due_at<=:now
                ORDER BY d.due_at,d.id LIMIT 1 FOR UPDATE OF d SKIP LOCKED"""
                        ),
                        {"now": now},
                    )
                )
                .mappings()
                .first()
            )
            if not row:
                break
            did = row["id"]
            attempt = row["attempts"] + 1
            if row["state"] == "sending":
                await conn.execute(
                    text("""UPDATE football_ops.push_attempts SET outcome='unknown'
                    WHERE delivery_id=:did AND attempt=:attempt"""),
                    {"did": did, "attempt": attempt - 1},
                )
                if attempt <= 4:
                    earliest = next_retry(row["initial_at"], attempt - 1, now, None)
                    if now < earliest:
                        await conn.execute(
                            text("""UPDATE football_ops.push_deliveries
                            SET state='queued',due_at=:when WHERE id=:id"""),
                            dict(id=did, when=earliest),
                        )
                        continue
            ttl = lifetime(row, now)
            if not ttl or attempt > 4:
                await conn.execute(
                    text("UPDATE football_ops.push_deliveries SET state='stopped' WHERE id=:id"),
                    {"id": did},
                )
                continue
            first = row["initial_at"] or now
            await conn.execute(
                text("""UPDATE football_ops.push_deliveries SET state='sending',attempts=:a,
                initial_at=:first,due_at=:lease WHERE id=:id"""),
                dict(a=attempt, first=first, lease=now + timedelta(minutes=1), id=did),
            )
            await conn.execute(
                text("""INSERT INTO football_ops.push_attempts VALUES(:id,:a,:now,'sending')"""),
                dict(id=did, a=attempt, now=now),
            )
        header = None
        try:
            async with asyncio.timeout(12):
                status, header = await (provider or webpush.send)(state.settings, row, now, ttl)
        except httpx.TransportError, OSError, TimeoutError:
            status = 503
        except Exception:
            status = 400
        finished = timestamp(state)
        due = finished
        if 200 <= status < 300:
            result = "accepted"
        elif (status == 429 or status >= 500) and attempt < 4:
            due = next_retry(first, attempt, finished, header)
            if due <= finished:
                due = finished + timedelta(minutes=1)
            result = "queued" if due < now + timedelta(seconds=ttl) else "stopped"
        else:
            result = "failed"
        async with db.begin() as conn:
            p = dict(
                id=did,
                a=attempt,
                state=result,
                due=due,
                bid=row["subscription_id"],
                now=finished,
                status=str(status),
            )
            updated = await conn.scalar(
                text("""UPDATE football_ops.push_deliveries SET state=:state,due_at=:due
                WHERE id=:id AND state='sending' AND attempts=:a RETURNING true"""),
                p,
            )
            if updated:
                await conn.execute(
                    text("""UPDATE football_ops.push_attempts SET outcome=:status
                    WHERE delivery_id=:id AND attempt=:a"""),
                    p,
                )
                if status in (404, 410):
                    await conn.execute(
                        text("""UPDATE football_ops.push_subscriptions SET active=false,
                        updated_at=:now WHERE id=:bid"""),
                        p,
                    )
                elif result == "accepted":
                    await conn.execute(
                        text(
                            "UPDATE football_ops.push_subscriptions SET accepted_at=:now "
                            "WHERE id=:bid"
                        ),
                        p,
                    )
        handled += 1
    return handled
