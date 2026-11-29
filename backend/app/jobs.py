import hmac
from datetime import datetime, time, timedelta
from typing import Literal

from fastapi import APIRouter, Header, HTTPException, Request

from app.automation import change, evaluate, records, rollover, timestamp
from app.availability import AvailabilityUnknown
from app.booking_rules import BANGKOK, week_at
from app.membership import DB

router = APIRouter(prefix="/internal/jobs")
Job = Literal[
    "weekly-initialization",
    "daily-review",
    "availability-check",
    "wednesday-review",
    "notification-delivery",
    "notification-cleanup",
]


@router.post("/{job}")
async def run(job: Job, request: Request, db: DB, x_cron_secret: str | None = Header(None)):
    state = request.app.state
    configured = state.settings.cron_secret
    if (
        not configured
        or not x_cron_secret
        or not configured.get_secret_value()
        or not hmac.compare_digest(configured.get_secret_value().encode(), x_cron_secret.encode())
    ):
        raise HTTPException(403)
    now = timestamp(state)
    if job == "notification-delivery":
        from app.push import dispatch

        return {"handled": await dispatch(db, state)}
    if job == "notification-cleanup":
        from app.inbox import cleanup

        async with db.begin() as conn:
            await cleanup(conn, now)
        return {"status": "COMPLETED"}
    key = now.replace(minute=now.minute // 15 * 15, second=0, microsecond=0)
    p = dict(job=job, key=key, now=now)
    async with db.begin() as conn:
        await change(
            conn,
            """INSERT INTO football_ops.job_execution_logs(job,run_key,status)
            VALUES(:job,:key,'ACCEPTED') ON CONFLICT DO NOTHING""",
            **p,
        )
    failure = None
    async with db.begin() as conn:
        locked = await records(
            conn,
            """SELECT status FROM football_ops.job_execution_logs
            WHERE job=:job AND run_key=:key FOR UPDATE SKIP LOCKED""",
            **p,
        )
        if not locked:
            return {"status": "RUNNING"}
        if locked[0]["status"] == "COMPLETED":
            return {"status": "COMPLETED", "replayed": True}
        await change(
            conn,
            """UPDATE football_ops.job_execution_logs SET attempts=attempts+1,
            started_at=:now WHERE job=:job AND run_key=:key""",
            **p,
        )
        try:
            async with conn.begin_nested():
                await rollover(conn, now, job == "weekly-initialization")
                sessions = await records(
                    conn,
                    """SELECT id FROM football_ops.football_sessions
                    WHERE week_key IS NOT NULL AND status NOT IN ('CANCELLED','COMPLETED')
                    ORDER BY week_key FOR UPDATE""",
                )
                for s in sessions:
                    # A provider error for next week cannot erase this week's critical review.
                    try:
                        async with conn.begin_nested():
                            if await evaluate(conn, s["id"], state) is False:
                                failure = "availability_unverified"
                    except AvailabilityUnknown, HTTPException:
                        failure = "availability_unverified"
        except Exception:
            failure = "evaluation_failed"
        await change(
            conn,
            """UPDATE football_ops.job_execution_logs SET status=:status,
            finished_at=:end,error_summary=:err WHERE job=:job AND run_key=:key""",
            **p,
            status="FAILED" if failure else "COMPLETED",
            end=timestamp(state),
            err=failure,
        )
        if not failure:
            # A crashed worker releases both row and advisory locks. A later successful
            # evaluation reconciles the outstanding receipt using the actual recovery time.
            await change(
                conn,
                """WITH abandoned AS (SELECT job,run_key FROM football_ops.job_execution_logs
                WHERE job=:job AND run_key<:key AND status IN ('ACCEPTED','FAILED')
                AND (job <> 'weekly-initialization' OR run_key>=:week_open)
                FOR UPDATE SKIP LOCKED)
                UPDATE football_ops.job_execution_logs j SET status='RECOVERED',finished_at=:end
                FROM abandoned a WHERE (j.job,j.run_key)=(a.job,a.run_key)""",
                job=job,
                key=key,
                week_open=datetime.combine(week_at(now) - timedelta(days=6), time(9), BANGKOK),
                end=timestamp(state),
            )
    if failure:
        raise HTTPException(503, failure)
    return {"status": "COMPLETED"}
