import asyncio
import base64
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import UUID, uuid4

import http_ece
import httpx
import jwt
import pytest
from auth_fixture import ADMIN, PLAYER
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import create_async_engine
from test_automation import auto  # noqa: F401
from test_booking_rules import CUTOFF, REVIEW, START
from test_matchday import SID, game  # noqa: F401

from app import webpush
from app.config import postgres_url
from app.inbox import POLICY, cleanup, publish
from app.push import next_retry

INBOX = "/api/v1/notifications"
PUSH = "/api/v1/push/subscriptions"


def b64(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode()


def public(key):
    return key.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )


def device():
    return dict(
        installation=str(uuid4()),
        endpoint="https://fcm.googleapis.com/fcm/send/" + uuid4().hex,
        p256dh=b64(public(ec.generate_private_key(ec.SECP256R1()))),
        auth=b64(os.urandom(16)),
    )


@pytest.fixture
def club(auto):  # noqa: F811
    api, sql, *_ = auto
    sql.execute(
        "TRUNCATE football_ops.notification_receipts,football_ops.push_subscriptions CASCADE"
    )
    return auto


def test_subscriptions_and_role_changes(club):
    api, sql, a, b, *_ = club
    one, two = device(), device()

    def bind(who, data, code=200):
        res = api.post(PUSH, headers=who, json=data)
        assert res.status_code == code, res.text
        return res.json().get("binding")

    x = bind(a, one)
    assert bind(a, one) == x
    y = bind(a, two)
    assert bind(b, dict(one, installation=str(uuid4())), 409) is None
    z = bind(b, one)
    assert x != z and not api.get(PUSH + "/" + x, headers=a).json()["active"]
    assert api.get(PUSH + "/" + y, headers=a).json()["active"]
    api.delete(PUSH + "/" + z, headers=a)
    assert api.get(PUSH + "/" + z, headers=b).json()["active"]
    for status in ("PENDING", "REJECTED", "SUSPENDED"):
        sql.execute(
            "UPDATE football_ops.users SET membership_status=%s WHERE id=%s", (status, PLAYER)
        )
        bind(b, device(), 403)
        assert api.get(INBOX, headers=b).status_code == 403
    sql.execute("UPDATE football_ops.users SET membership_status='APPROVED' WHERE id=%s", (PLAYER,))
    assert api.patch(
        "/api/v1/admin/members/" + PLAYER, headers=a, json={"is_avatar": False}
    ).is_success
    bind(b, device(), 403)
    assert not api.get(PUSH + "/" + z, headers=b).json()["active"]
    assert api.delete(PUSH + "/" + y, headers=a).is_success
    assert not api.get(PUSH + "/" + y, headers=a).json()["active"]


def transact(fn):
    async def run():
        url = postgres_url(os.environ["TEST_RUNTIME_URL"])
        assert url.host == "127.0.0.1" and url.database == "football_ops_test"
        engine = create_async_engine(url)
        try:
            async with engine.begin() as conn:
                return await fn(conn)
        finally:
            await engine.dispose()

    return asyncio.run(run())


def test_matrix_reads_retention_replay_and_rollback(club):
    api, sql, a, b, state, now, job, board, _ = club
    job("weekly-initialization")
    tid = board()["tasks"][0]["id"]
    sid = board()["session"]["id"]
    sql.execute("UPDATE football_ops.booking_tasks SET assignee=%s WHERE id=%s", (PLAYER, tid))

    def emit(conn, kind):
        facts = {
            "previous": {"start_at": START, "minutes": 90, "field": "A"},
            "new": {"start_at": START, "minutes": 150, "field": "B"},
            "name": "Guest",
            "start": START,
            "field": "A",
            "minutes": 90,
        }
        ts = now[0]
        if kind == "booking_confirmed":
            facts["previous"] = None
        if kind == "session_cancelled":
            facts["new"] = None
        stages = {
            "urgent_cancel": 0,
            "reminder": 15,
            "urgent": 60,
            "final": 105,
            "missed_cutoff": 120,
        }
        if kind in stages:
            ts = REVIEW + timedelta(minutes=stages[kind])
            facts["cutoff"] = CUTOFF
        return publish(
            conn,
            "fixture:" + kind,
            "booking_changed" if kind in ("booking_confirmed", "session_cancelled") else kind,
            ts,
            sid=sid,
            tid=tid,
            subject=PLAYER,
            details=facts,
        )

    async def abort(conn):
        await emit(conn, "assigned")
        raise RuntimeError

    with pytest.raises(RuntimeError):
        transact(abort)
    for kind in POLICY:
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda _, k=kind: transact(lambda c: emit(c, k)), range(2)))
    rows = sql.execute("""SELECT kind,recipient FROM football_ops.notifications
        WHERE source LIKE '%:fixture:%'""").fetchall()
    for kind, (audience, _, _) in POLICY.items():
        wanted = (
            [ADMIN, PLAYER]
            if audience in ("members", "admin_assignee")
            else [PLAYER]
            if audience in ("owner", "assignee")
            else [ADMIN]
        )
        assert sorted(str(uid) for k, uid in rows if k == kind) == sorted(wanted), kind
    admin = api.get(INBOX, headers=a).json()["items"]
    player = api.get(INBOX, headers=b).json()["items"]
    assert "→" in next(n["message"] for n in admin if n["kind"] == "booking_changed")
    n = next(n for n in admin if n["kind"] == "membership_request")
    assert api.patch(INBOX + f"/{n['id']}/read", headers=b).status_code == 404
    assert api.patch(INBOX + f"/{n['id']}/read", headers=a).is_success
    assert api.get(INBOX + "/unread-count", headers=a).json()["count"] == len(admin) - 1
    assert api.post(INBOX + "/read-all", headers=a).is_success
    assert api.get(INBOX + "/unread-count", headers=a).json() == {"count": 0}
    assert api.get(INBOX + "/unread-count", headers=b).json() == {"count": len(player)}
    first = api.get(INBOX + "?limit=3", headers=a).json()
    rest = api.get(INBOX + "?before=" + str(first["next"]), headers=a).json()
    assert [n["id"] for n in first["items"] + rest["items"]] == [n["id"] for n in admin]
    sql.execute("UPDATE football_ops.booking_tasks SET assignee=NULL WHERE id=%s", (tid,))
    assert "assigned" not in [n["kind"] for n in api.get(INBOX, headers=b).json()["items"]]
    now[0] += timedelta(days=90)
    assert "membership_request" not in [
        n["kind"] for n in api.get(INBOX, headers=a).json()["items"]
    ]
    transact(lambda c: cleanup(c, now[0]))
    transact(lambda c: cleanup(c, now[0]))
    transact(lambda c: emit(c, "membership_request"))
    assert not sql.execute(
        "SELECT id FROM football_ops.notifications WHERE kind='membership_request'"
    ).fetchall()
    assert sql.execute("SELECT count(*) FROM football_ops.automation_events").fetchone()[0] > 0


def test_promotion_only_existing_waiter_gets_inbox(game):  # noqa: F811
    api, sql, (a, b) = game
    url = f"/api/v1/sessions/{SID}/my-registration"
    guests = [{"id": str(uuid4()), "name": "เพื่อน"} for _ in range(21)]
    assert api.put(url, headers=a, json=dict(revision=0, attending=False, guests=guests)).is_success
    guest = {"id": str(uuid4()), "name": "รอคิว"}
    assert api.put(
        url, headers=b, json=dict(revision=0, attending=False, guests=[guest])
    ).is_success
    assert api.put(
        url, headers=a, json=dict(revision=1, attending=False, guests=guests[1:])
    ).is_success
    assert sql.execute(
        "SELECT recipient,message FROM football_ops.notifications WHERE kind='promoted'"
    ).fetchall() == [(UUID(PLAYER), "เลื่อนจากคิวสำรองเป็นตัวจริง · รอคิว")]


def test_delivery_budget_concurrency_and_interrupted_claim(club):
    api, sql, a, b, state, now, job, board, act = club
    assert api.post(PUSH, headers=a, json=device()).is_success
    job("weekly-initialization")
    assert job("notification-delivery") == {"handled": 0}
    hits = []

    async def provider(settings, row, at, ttl):
        assert ttl > 0
        hits.append(at)
        await asyncio.sleep(0.03)
        return 503, None

    state.push_provider = provider
    initial = now[0]
    for mins in [0, 1, 5, 15, 16]:
        now[0] = initial + timedelta(minutes=mins)
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(job, ["notification-delivery"] * 2))
    assert hits == [initial + timedelta(minutes=m) for m in (0, 1, 5, 15)]
    assert sql.execute("SELECT count(*) FROM football_ops.push_attempts").fetchone() == (4,)
    assert api.get(INBOX + "/unread-count", headers=a).json()["count"] >= 1
    assert api.post(PUSH, headers=b, json=device()).is_success
    act("assign", a, assignee=PLAYER)
    sql.execute("""UPDATE football_ops.push_deliveries SET state='sending',attempts=1,
        initial_at=due_at-interval '1 minute' WHERE state='queued'""")
    sql.execute("""INSERT INTO football_ops.push_attempts SELECT id,1,initial_at,'sending'
        FROM football_ops.push_deliveries WHERE state='sending'""")
    job("notification-delivery")
    assert sql.execute(
        "SELECT count(*) FROM football_ops.push_attempts WHERE outcome='unknown'"
    ).fetchone() == (1,)
    act("start")
    now[0] += timedelta(minutes=6)
    calls = len(hits)
    job("notification-delivery")
    assert len(hits) == calls
    assert sql.execute("SELECT count(*) FROM football_ops.field_bookings").fetchone() == (0,)


@pytest.mark.parametrize(
    ("code", "state", "active"),
    [
        (201, "accepted", True),
        (410, "failed", False),
        (404, "failed", False),
        (403, "failed", True),
        (307, "failed", True),
        (429, "queued", True),
    ],
)
def test_delivery_results(club, code, state, active):
    api, sql, a, b, app, now, job, _, _ = club
    data = device()
    binding = api.post(PUSH, headers=a, json=data).json()["binding"]
    job("weekly-initialization")

    async def provider(*args):
        return code, "600"

    app.push_provider = provider
    job("notification-delivery")
    value = sql.execute(
        "SELECT state,due_at,notification_id FROM football_ops.push_deliveries"
    ).fetchone()
    assert value[0] == state
    if code == 429:
        assert value[1] == now[0] + timedelta(minutes=10)
    assert api.get(PUSH + "/" + binding, headers=a).json()["active"] == active
    url = PUSH + f"/{binding}/messages/{value[2]}"
    assert api.get(url, headers=b).status_code == 404
    if active:
        assert "?view=tasks" in api.get(url, headers=a).json()["href"]
    sql.execute("UPDATE football_ops.users SET role='PLAYER',is_avatar=false WHERE id=%s", (ADMIN,))
    assert api.get(url, headers=a).status_code == 404
    now[0] += timedelta(minutes=10)
    assert job("notification-delivery") == {"handled": 0}


def test_recovered_escalation_conflict_reassignment_and_resolution(club):
    api, sql, a, b, state, now, job, board, act = club
    job("weekly-initialization")
    act("assign", a, assignee=PLAYER)
    act("start")
    act("confirmed")
    for who in [a, b]:
        assert api.post(PUSH, headers=who, json=device()).is_success
    now[0] = REVIEW + timedelta(minutes=65)
    job("wednesday-review")

    def critical():
        return sql.execute(
            "SELECT kind,recipient FROM football_ops.notifications WHERE urgent"
        ).fetchall()

    assert [k for k, _ in critical()] == ["urgent"]
    act("assign", a, assignee=PLAYER)
    now[0] = REVIEW + timedelta(minutes=105)
    job()
    assert sum(k == "final" for k, _ in critical()) == 2
    now[0] = CUTOFF
    job("daily-review")
    sent = []

    async def fail(settings, row, *_):
        sent.append(row["kind"])
        return 503, None

    state.push_provider = fail
    job("notification-delivery")
    assert sent == ["missed_cutoff"] * 2
    assert board()["actual"] is not None
    assert sum(k == "missed_cutoff" for k, _ in critical()) == 2


def test_retry_after_date():
    assert next_retry(REVIEW, 1, REVIEW, "Wed, 06 Jan 2027 16:00:00 GMT") == REVIEW + timedelta(
        hours=1
    )
    assert next_retry(REVIEW, 2, REVIEW, "bad") == REVIEW + timedelta(minutes=5)


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://fcm.googleapis.com/fcm/send/test",
        "https://localhost/test",
        "https://127.0.0.1/test",
        "https://fcm.googleapis.com.example.org/test",
        "https://user@web.push.apple.com/test",
        "https://web.push.apple.com:8443/test",
        "https://web.push.apple.com/test?q=1",
    ],
)
def test_endpoint_policy(endpoint):
    with pytest.raises(ValueError):
        webpush.destination(endpoint)


async def test_encrypted_provider_request(monkeypatch):
    from app.config import Settings

    receiver = ec.generate_private_key(ec.SECP256R1())
    signing = ec.generate_private_key(ec.SECP256R1())
    auth = os.urandom(16)
    settings = Settings(
        vapid_subject="mailto:qa@example.org",
        vapid_public_key=b64(public(signing)),
        vapid_private_key=SecretStr(
            b64(signing.private_numbers().private_value.to_bytes(32, "big"))
        ),
    )
    ip = ["127.0.0.1"]

    async def resolve(*args, **kwargs):
        return [(2, 1, 6, "", (ip[0], 443))]

    monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", resolve)
    calls = []

    async def provider(_, req):
        assert (
            req.url.host == ip[0]
            and req.headers["host"] == req.extensions["sni_hostname"] == "web.push.apple.com"
        )
        claims = jwt.decode(
            req.headers["authorization"].split("t=")[1].split(",")[0],
            signing.public_key(),
            algorithms=["ES256"],
            audience="https://web.push.apple.com",
            options={"verify_exp": False},
        )
        assert claims["sub"] == settings.vapid_subject and req.headers["ttl"] == "55"
        calls.append(
            json.loads(
                http_ece.decrypt(
                    req.content, private_key=receiver, auth_secret=auth, version="aes128gcm"
                )
            )
        )
        return httpx.Response(201)

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", provider)
    row = dict(
        endpoint="https://web.push.apple.com/test",
        auth=b64(auth),
        p256dh=b64(public(receiver)),
        subscription_id=uuid4(),
        notification_id=24,
        urgent=True,
    )
    with pytest.raises(ValueError):
        await webpush.send(settings, row, REVIEW, 55)
    ip[0] = "8.8.8.8"
    assert await webpush.send(settings, row, REVIEW, 55) == (201, None)
    assert calls == [{"binding": str(row["subscription_id"]), "id": 24}]


def test_first_login_only_notifies_admin_and_approval_stops_delivery(club):
    api, sql, a, b, state, now, job, _, _ = club
    sql.execute("DELETE FROM football_ops.users WHERE id=%s", (PLAYER,))
    assert api.post(PUSH, headers=a, json=device()).is_success
    with ThreadPoolExecutor(3) as pool:
        assert all(
            r.json()["membership_status"] == "PENDING"
            for r in pool.map(lambda _: api.get("/api/v1/me", headers=b), range(3))
        )
    notices = api.get(INBOX, headers=a).json()["items"]
    assert len(notices) == 1 and notices[0]["kind"] == "membership_request"
    assert api.patch(
        "/api/v1/admin/members/" + PLAYER, headers=a, json={"membership_status": "APPROVED"}
    ).is_success

    async def unexpected(*_):
        pytest.fail("Resolved membership request was sent")

    state.push_provider = unexpected
    assert job("notification-delivery") == {"handled": 0}


def test_business_escalation_survives_failed_push_and_conflicting_contact(club):
    api, sql, a, b, state, now, job, board, act = club
    job("weekly-initialization")
    act("assign", a, assignee=PLAYER)
    act("start")
    act("confirmed")
    data = board()
    url = f"/api/v1/booking/{data['session']['id']}/tasks"
    assert api.post(
        url,
        headers=a,
        json=dict(
            candidate=None,
            prior_booking=data["actual"]["id"],
            decision_key=data["session"]["recommendation"]["key"],
        ),
    ).is_success
    act("assign", a, assignee=PLAYER)
    act("start")
    for who in (a, b):
        assert api.post(PUSH, headers=who, json=device()).is_success
    calls = []

    async def temporary_failure(settings, row, *_):
        calls.append(row["kind"])
        raise TimeoutError()

    state.push_provider = temporary_failure
    now[0] = REVIEW
    job()
    job("notification-delivery")
    assert calls.count("urgent_cancel") == 2 and board()["tasks"][0]["status"] == "IN_PROGRESS"
    now[0] += timedelta(minutes=15)
    job()
    job("notification-delivery")
    assert calls.count("reminder") == 1 and calls.count("urgent_cancel") == 2
    act("ceased")
    act("assign", a, assignee=PLAYER)
    act("start")
    act("confirmed")
    now[0] = CUTOFF
    job()
    job("notification-delivery")
    assert board()["actual"] is None
    kinds = [n["kind"] for n in api.get(INBOX, headers=a).json()["items"]]
    assert "session_cancelled" in kinds
    assert "final" not in kinds and "missed_cutoff" not in kinds


def test_retry_after_outside_event_lifetime_and_retention_job(club):
    api, sql, a, b, state, now, job, board, act = club
    assert api.post(PUSH, headers=a, json=device()).is_success
    job("weekly-initialization")

    async def slow_down(*_):
        return 429, "90000"

    state.push_provider = slow_down
    job("notification-delivery")
    assert sql.execute("SELECT state FROM football_ops.push_deliveries").fetchone() == ("stopped",)
    assert api.post("/internal/jobs/notification-cleanup").status_code == 403
    now[0] += timedelta(days=90)
    job("notification-cleanup")
    job("notification-cleanup")
    assert sql.execute("SELECT count(*) FROM football_ops.notifications").fetchone() == (0,)
    assert sql.execute("SELECT count(*) FROM football_ops.notification_receipts").fetchone()[0] > 0


def test_scheduler_plan_is_independent_and_safe_by_default(club):
    from pathlib import Path
    from typing import LiteralString, cast

    api, sql, *_ = club
    plan = cast(LiteralString, Path("ops/notification-schedules.sql").read_text())
    schedules = sql.execute(plan).fetchall()
    assert [row[1] for row in schedules] == ["* * * * *", "10 18 * * *"]
    for name, _, path in schedules:
        assert path == "/internal/jobs/" + name
        assert api.post(path).status_code == 403
        res = api.post(path, headers={"X-Cron-Secret": "local-fixture"})
        assert res.is_success
        if name == "notification-delivery":
            assert res.json() == {"handled": 0}
