from concurrent.futures import CancelledError, ThreadPoolExecutor
from datetime import timedelta
from uuid import uuid4

import pytest
from auth_fixture import ADMIN, PLAYER
from pydantic import SecretStr
from test_booking_rules import CUTOFF, REVIEW, START, WEEK
from test_matchday import game  # noqa: F401

from app.booking_rules import Slot


@pytest.fixture
def auto(game):  # noqa: F811
    api, sql, (admin, avatar) = game
    sql.execute("TRUNCATE football_ops.football_sessions,football_ops.job_execution_logs CASCADE")
    sql.execute("UPDATE football_ops.users SET role='ADMIN' WHERE id=%s", (ADMIN,))
    sql.execute("UPDATE football_ops.users SET is_avatar=true WHERE id=%s", (PLAYER,))
    state = api.app.state
    now = [REVIEW - timedelta(days=2)]
    state.clock = lambda: now[0]
    state.settings.cron_secret = SecretStr("local-fixture")
    state.availability.weeks[WEEK] = (Slot("POLO 1", START, 150),)

    def job(name="availability-check", expect=200):
        r = api.post("/internal/jobs/" + name, headers={"X-Cron-Secret": "local-fixture"})
        assert r.status_code == expect, r.text
        return r.json()

    def board():
        return api.get("/api/v1/booking/current", headers=admin).json()

    def action(kind, who=None, expect=200, **extras):
        data = board()
        t = data["tasks"][0]
        res = api.post(
            "/api/v1/booking/" + data["session"]["id"] + "/tasks/" + t["id"],
            headers=who or avatar,
            json=dict(action=kind, revision=t["revision"], **extras),
        )
        assert res.status_code == expect, res.text
        return res.json()

    return api, sql, admin, avatar, state, now, job, board, action


def test_job_recovery_contact_and_deadlines(auto):
    api, sql, admin, avatar, state, now, job, board, act = auto
    for secret in ["", "wrong"]:
        assert (
            api.post("/internal/jobs/daily-review", headers={"X-Cron-Secret": secret}).status_code
            == 403
        )
    state.availability.weeks.clear()
    job("weekly-initialization", 503)
    state.availability.weeks[WEEK] = (Slot("POLO 1", START, 150),)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(job, ["weekly-initialization", "weekly-initialization", "daily-review"]))
    data = board()
    sid = data["session"]["id"]
    assert len(data["tasks"]) == 1 and data["tasks"][0]["kind"] == "BOOK"
    assert data["session"]["status"] == "REGISTRATION_OPEN" and data["actual"] is None
    opening = next(e for e in data["alerts"] if e["kind"] == "registration_open")
    assert opening["details"]["confirmed"] is False
    act("assign", admin, assignee=PLAYER)
    state.availability.weeks[WEEK] = ()
    act("start", expect=409)
    state.availability.weeks.pop(WEEK)
    act("start", expect=503)
    state.availability.weeks[WEEK] = (Slot("POLO 1", START, 150),)
    act("start")
    act("confirmed")
    assert board()["actual"]["minutes"] == 150
    before = state.availability.reads
    job()
    assert state.availability.reads == before
    for offset in [0, 15, 60, 105, 120]:
        now[0] = REVIEW + timedelta(minutes=offset)
        job()
        job()
        if offset == 0:
            assert board()["tasks"][0]["kind"] == "CANCEL"
            job("wednesday-review")
    data = board()
    assert data["actual"] and data["session"]["recommendation"]["reason"] == "missed_cutoff"
    alerts = [a["kind"] for a in data["alerts"]]
    for label in ("urgent_cancel", "reminder", "urgent", "final", "missed_cutoff"):
        assert alerts.count(label) == 1
    assert data["tasks"][0]["status"] == "CANCELLED"
    assert sql.execute(
        "SELECT attempts FROM football_ops.job_execution_logs WHERE job='weekly-initialization'"
    ).fetchone() == (2,)
    assert sql.execute(
        "SELECT count(*) FROM football_ops.football_sessions WHERE id=%s", (sid,)
    ).fetchone() == (1,)


def test_ties_offers_and_reconciliation(auto):
    api, sql, admin, avatar, state, now, job, board, act = auto
    state.availability.weeks[WEEK] = (Slot("POLO 1", START, 150), Slot("POLO 2", START, 150))
    job("weekly-initialization")
    data = board()
    rec = data["session"]["recommendation"]
    assert rec["action"] == "SELECT_SLOT" and not data["tasks"]
    url = "/api/v1/booking/" + data["session"]["id"] + "/tasks"
    selection = dict(candidate=rec["choices"][0], prior_booking=None, decision_key=rec["key"])
    saved = state.availability.weeks.pop(WEEK)
    assert api.post(url, headers=admin, json=selection).status_code == 503
    state.availability.weeks[WEEK] = saved
    assert api.post(url, headers=admin, json=selection).is_success
    act("assign", admin, assignee=PLAYER)
    act("start")
    offer = dict(field="POLO 3", start_at=START.isoformat(), minutes=90)
    act("alternative", offered=offer)
    assert not board()["actual"]
    act("approve_offer", who=avatar, expect=403)
    act("approve_offer", admin)
    act("assign", admin, assignee=PLAYER)
    act("start")
    offer["field"] = "POLO 4"
    act("reported_confirmed", offered=offer)
    act("failed", expect=409)
    act("reconcile", admin, released=True)
    assert board()["actual"]["field"] == "POLO 4"


@pytest.mark.parametrize(
    "previous_status", ["REGISTRATION_OPEN", "IN_PROGRESS", "COMPLETED", "CANCELLED"]
)
def test_rollover(auto, previous_status):
    _, sql, _, _, state, now, job, board, _ = auto
    job("weekly-initialization")
    first = board()["session"]["id"]
    sql.execute(
        "UPDATE football_ops.football_sessions SET status=%s, proposed_start=%s WHERE id=%s",
        (previous_status, START + timedelta(days=1), first),
    )
    now[0] = START + timedelta(hours=20)
    state.availability.weeks[WEEK + timedelta(days=7)] = ()
    job("weekly-initialization")
    assert (board()["session"]["id"] == first) == (
        previous_status in ("IN_PROGRESS", "REGISTRATION_OPEN")
    )
    sql.execute(
        "UPDATE football_ops.football_sessions SET status='COMPLETED' WHERE id=%s", (first,)
    )
    job("daily-review")
    assert board()["session"]["id"] != first


def test_late_recovery_and_keep(auto):
    api, sql, admin, _, state, now, job, board, act = auto
    job("weekly-initialization")
    act("assign", admin, assignee=ADMIN)
    act("start", admin)
    act("confirmed", admin)
    sid = board()["session"]["id"]

    def register(n, rev):
        res = api.put(
            f"/api/v1/sessions/{sid}/my-registration",
            headers=admin,
            json=dict(
                attending=True,
                revision=rev,
                guests=[dict(id=str(uuid4()), name="G") for _ in range(n - 1)],
            ),
        )
        assert res.is_success, res.text

    register(15, 0)
    now[0] = REVIEW + timedelta(minutes=8)
    job()
    key = board()["session"]["recommendation"]["key"]
    assert api.post(f"/api/v1/booking/{sid}/keep", headers=admin, json={"key": key}).is_success
    register(16, 1)
    assert board()["session"]["recommendation"]["reason"] == "admin_keep"
    register(18, 2)
    assert board()["session"]["recommendation"]["reason"] == "aligned"
    register(11, 3)
    data = board()
    assert data["session"]["recommendation"]["reason"] == "insufficient_count"
    assert not data["session"]["recommendation"]["critical"]
    assert not any(t["kind"] == "CANCEL" for t in data["tasks"])


def test_first_recovery_after_cutoff(auto):
    _, _, admin, _, _, now, job, board, act = auto
    job("weekly-initialization")
    act("assign", admin, assignee=ADMIN)
    act("start", admin)
    act("confirmed", admin)
    now[0] = CUTOFF + timedelta(hours=1)
    job("daily-review")
    assert board()["actual"] and board()["session"]["recommendation"]["reason"] == "missed_cutoff"
    assert not [t for t in board()["tasks"] if t["kind"] == "CANCEL"]


@pytest.mark.parametrize("started", [True, False])
def test_material_change_during_phone_contact(auto, started):
    api, sql, admin, avatar, state, now, job, board, act = auto
    state.availability.weeks[WEEK] = (Slot("POLO 1", START, 90),)
    job("weekly-initialization")
    act("assign", admin, assignee=PLAYER)
    act("start")
    act("confirmed")
    state.availability.weeks[WEEK] = (Slot("POLO 1", START + timedelta(minutes=90), 60),)
    sid = board()["session"]["id"]
    url = f"/api/v1/sessions/{sid}/my-registration"

    guests = [dict(id=str(uuid4()), name="friend") for _ in range(18)]
    assert api.put(
        url, headers=admin, json=dict(revision=0, attending=True, guests=guests)
    ).is_success
    assert board()["tasks"][0]["kind"] == "EXTEND"
    act("assign", admin, assignee=PLAYER)
    if started:
        act("start")
    assert api.put(
        url, headers=admin, json=dict(revision=1, attending=True, guests=guests[:14])
    ).is_success
    task = board()["tasks"][0]
    assert task["review_reason"] == "aligned"
    if started:
        assert task["status"] == "IN_PROGRESS"
        act("assign", admin, expect=409, assignee=ADMIN)
        act("confirmed")
        assert board()["actual"]["minutes"] == 150
    else:
        assert task["status"] == "CANCELLED"
        act("start", expect=409)
        assert board()["actual"]["minutes"] == 90


def test_critical_replaces_pending_and_defers_conflicting_call(auto):
    api, sql, admin, avatar, state, now, job, board, act = auto
    state.availability.weeks[WEEK] = (Slot("POLO 1", START, 90),)
    job("weekly-initialization")
    act("assign", admin, assignee=PLAYER)
    act("start")
    act("confirmed")
    sid = board()["session"]["id"]
    url = "/api/v1/booking/" + sid + "/tasks"
    data = board()
    assert api.post(
        url,
        headers=admin,
        json=dict(
            candidate=None,
            prior_booking=data["actual"]["id"],
            decision_key=data["session"]["recommendation"]["key"],
        ),
    ).is_success
    act("assign", admin, assignee=PLAYER)
    act("start")
    now[0] = REVIEW
    job()
    data = board()
    assert data["session"]["recommendation"]["reason"] == "wednesday_cancel"
    assert data["tasks"][0]["status"] == "IN_PROGRESS"
    act("ceased")
    assert (
        board()["tasks"][0]["kind"] == "CANCEL"
        and board()["tasks"][0]["status"] == "PENDING_ASSIGNMENT"
    )
    act("assign", admin, assignee=PLAYER)
    act("start")
    act("confirmed")
    now[0] = CUTOFF
    job()
    assert not [a for a in board()["alerts"] if a["kind"] == "missed_cutoff"]


def test_accepted_receipt_recovered_after_interrupt(auto):
    api, sql, admin, avatar, state, now, job, board, act = auto
    sql.execute(
        "INSERT INTO football_ops.job_execution_logs(job,run_key,status) "
        "VALUES('weekly-initialization',%s,'ACCEPTED')",
        (now[0] - timedelta(hours=1),),
    )
    job("weekly-initialization")
    assert sql.execute(
        "SELECT status FROM football_ops.job_execution_logs ORDER BY run_key"
    ).fetchall() == [("RECOVERED",), ("COMPLETED",)]


def test_reject_offer_and_conflicting_real_confirmation(auto):
    api, sql, admin, avatar, state, now, job, board, act = auto
    state.availability.weeks[WEEK] = (Slot("POLO 1", START, 90),)
    job("weekly-initialization")
    act("assign", admin, assignee=PLAYER)
    act("start")
    act("alternative", offered=dict(field="POLO 2", start_at=START.isoformat(), minutes=90))
    act("reject_offer", admin)
    assert board()["actual"] is None
    act("assign", admin, assignee=PLAYER)
    act("start")
    act("confirmed")
    sid = board()["session"]["id"]
    state.availability.weeks[WEEK] = (Slot("POLO 1", START + timedelta(minutes=90), 60),)

    guests = [dict(id=str(uuid4()), name="g") for _ in range(17)]
    result = api.put(
        f"/api/v1/sessions/{sid}/my-registration",
        headers=admin,
        json=dict(revision=0, attending=True, guests=guests),
    ).json()
    prior = board()["actual"]
    act("assign", admin, assignee=PLAYER)
    act("start")
    act("reported_confirmed", offered=dict(field="POLO 2", start_at=START.isoformat(), minutes=150))
    act("reconcile", admin, expect=422)
    assert board()["actual"]["id"] == prior["id"]
    act("reconcile", admin, released=True)
    assert board()["actual"]["field"] == "POLO 2"
    assert (
        api.get(f"/api/v1/sessions/{sid}/my-registration", headers=admin).json()
        == result["registration"]
    )
    events = [e["details"] for e in board()["alerts"] if e["kind"] == "booking_changed"]
    assert any(
        e["previous"] and e["previous"]["id"] == prior["id"] and e["new"]["field"] == "POLO 2"
        for e in events
    )


def test_unstarted_task_superseded_on_venue_change(auto):
    _, _, admin, _, state, now, job, board, act = auto
    job("weekly-initialization")
    first = board()["tasks"][0]
    state.availability.weeks[WEEK] = (Slot("POLO 3", START, 150),)
    job("daily-review")
    active = [t for t in board()["tasks"] if t["status"] == "PENDING_ASSIGNMENT"]
    assert len(active) == 1 and active[0]["field"] == "POLO 3"
    assert next(t for t in board()["tasks"] if t["id"] == first["id"])["status"] == "CANCELLED"


@pytest.mark.parametrize("record_offer", [False, True])
def test_real_extension_does_not_erase_wednesday_obligation(auto, record_offer):
    api, sql, admin, avatar, state, now, job, board, act = auto

    state.availability.weeks[WEEK] = (Slot("POLO 1", START, 90),)
    job("weekly-initialization")
    act("assign", admin, assignee=PLAYER)
    act("start")
    act("confirmed")
    sid = board()["session"]["id"]
    url = f"/api/v1/sessions/{sid}/my-registration"
    state.availability.weeks[WEEK] = (Slot("POLO 1", START + timedelta(minutes=90), 60),)
    assert api.put(
        url,
        headers=admin,
        json=dict(
            revision=0,
            attending=True,
            guests=[dict(id=str(uuid4()), name="friend") for _ in range(17)],
        ),
    ).is_success
    act("assign", admin, assignee=PLAYER)
    act("start")
    assert api.put(url, headers=admin, json=dict(revision=1, attending=True, guests=[])).is_success
    now[0] = REVIEW
    job("wednesday-review")
    assert board()["tasks"][0]["status"] == "IN_PROGRESS"
    now[0] = REVIEW + timedelta(minutes=105)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(job, ["availability-check", "daily-review"]))
    blocked = board()
    assert [
        t["kind"]
        for t in blocked["tasks"]
        if t["status"] in ("PENDING_ASSIGNMENT", "ASSIGNED", "IN_PROGRESS")
    ] == ["EXTEND"]
    assert blocked["tasks"][0]["review_reason"] == "wednesday_cancel"
    for label in ("urgent_cancel", "reminder", "urgent", "final"):
        assert sum(e["kind"] == label for e in blocked["alerts"]) == 1
    avatar_alerts = api.get("/api/v1/booking/current", headers=avatar).json()["alerts"]
    assert any(e["kind"] == "final" for e in avatar_alerts)
    if record_offer:
        act("alternative", offered=dict(field="POLO 2", start_at=START.isoformat(), minutes=150))
        act("approve_offer", admin, expect=409)
        assert board()["tasks"][0]["status"] == "IN_PROGRESS"
        act("reject_offer", admin)
    else:
        act("confirmed")
    data = board()
    assert data["actual"]["minutes"] == (90 if record_offer else 150)
    assert data["tasks"][0]["kind"] == "CANCEL"
    assert data["tasks"][0]["prior_booking"] == data["actual"]["id"]
    assert sum(e["kind"] == "urgent_cancel" for e in data["alerts"]) == 1


def test_provider_timeout_preserves_pending_work(auto):
    _, _, _, _, state, now, job, board, _ = auto
    job("weekly-initialization")
    initial = board()["tasks"][0]

    class TimeoutProvider:
        def observe(self, week):
            raise TimeoutError

    state.availability = TimeoutProvider()
    job("daily-review", 503)
    assert board()["tasks"][0]["id"] == initial["id"]
    assert board()["actual"] is None


@pytest.mark.parametrize("kind,initial,headcount", [("EXTEND", 90, 18), ("REDUCE", 150, 12)])
def test_unsuccessful_duration_request_preserves_actual(auto, kind, initial, headcount):

    api, _, admin, _, state, now, job, board, act = auto
    state.availability.weeks[WEEK] = (Slot("POLO 1", START, initial),)
    job("weekly-initialization")
    act("assign", admin, assignee=PLAYER)
    act("start")
    act("confirmed")
    data = board()
    original = data["actual"]
    sid = data["session"]["id"]
    if kind == "EXTEND":
        state.availability.weeks[WEEK] = (Slot("POLO 1", START + timedelta(minutes=90), 60),)
    roster = api.put(
        f"/api/v1/sessions/{sid}/my-registration",
        headers=admin,
        json=dict(
            revision=0,
            attending=True,
            guests=[dict(id=str(uuid4()), name="Guest") for _ in range(headcount - 1)],
        ),
    )
    assert roster.is_success
    if kind == "REDUCE":
        now[0] = REVIEW
        job("wednesday-review")
        now[0] = CUTOFF + timedelta(hours=1)
        job("daily-review")
        rec = board()["session"]["recommendation"]
        assert rec["reason"] == "reduce_or_keep"
        response = api.post(
            f"/api/v1/booking/{sid}/tasks",
            headers=admin,
            json=dict(
                candidate=rec["choices"][0], decision_key=rec["key"], prior_booking=original["id"]
            ),
        )
        assert response.is_success, response.text
    assert board()["tasks"][0]["kind"] == kind
    act("assign", admin, assignee=PLAYER)
    act("start")
    act("failed")
    assert board()["actual"] == original
    assert board()["players"] == headcount


def test_two_week_deadlines_and_late_recovery(auto):
    api, sql, admin, _, state, now, job, board, act = auto
    next_week = WEEK + timedelta(days=7)
    state.availability.weeks[WEEK] = (Slot("POLO 1", START + timedelta(days=1), 150),)
    job("weekly-initialization")
    act("assign", admin, assignee=PLAYER)
    act("start")
    act("confirmed")
    previous = board()["session"]["id"]
    now[0] = START + timedelta(hours=20)
    state.availability.weeks[next_week] = (Slot("POLO 2", START + timedelta(days=7), 150),)
    job("weekly-initialization")
    current = board()
    assert current["session"]["id"] == previous
    successor = next(w["id"] for w in current["weeks"] if w["id"] != previous)

    def successor_board():
        return api.get("/api/v1/booking/current", params={"sid": successor}, headers=admin).json()

    future = successor_board()
    assert future["session"]["reviewed_at"] is None
    assert not future["session"]["recommendation"]["critical"]
    assert [t["kind"] for t in future["tasks"]] == ["BOOK"]
    assert current["session"]["recommendation"]["reason"] == "missed_cutoff"
    original = current["actual"]["id"]
    tid = future["tasks"][0]["id"]
    url = f"/api/v1/booking/{successor}/tasks/{tid}"
    for rev, action in enumerate(["assign", "start", "confirmed"]):
        result = api.post(
            url, headers=admin, json=dict(revision=rev, action=action, assignee=ADMIN)
        )
        assert result.is_success, result.text
    now[0] = REVIEW + timedelta(days=7, minutes=15)
    job("daily-review")
    assert board()["actual"]["id"] == original
    future = successor_board()
    assert future["tasks"][0]["kind"] == "CANCEL"
    assert future["tasks"][0]["prior_booking"] == future["actual"]["id"]
    assert {e["kind"] for e in future["alerts"]} >= {"urgent_cancel", "reminder"}
    assert all(e["kind"] != "missed_cutoff" for e in future["alerts"])
    now[0] = CUTOFF + timedelta(days=7)
    job()
    future = successor_board()
    assert future["actual"] and future["session"]["recommendation"]["reason"] == "missed_cutoff"
    for sid in (previous, successor):
        assert sql.execute(
            "SELECT count(*) FROM football_ops.automation_events "
            "WHERE session_id=%s AND kind='missed_cutoff'",
            (sid,),
        ).fetchone() == (1,)


@pytest.mark.parametrize("seconds_before,expected", [(0, 409), (1, 200)])
def test_matchday_requires_fresh_admin_decision_and_future_kickoff(auto, seconds_before, expected):
    api, _, admin, _, _, now, job, board, act = auto
    job("weekly-initialization")
    sid = board()["session"]["id"]
    roster = api.put(
        f"/api/v1/sessions/{sid}/my-registration",
        headers=admin,
        json=dict(
            revision=0,
            attending=True,
            guests=[dict(id=str(uuid4()), name="Guest") for _ in range(17)],
        ),
    )
    assert roster.is_success
    now[0] = START - timedelta(days=1)
    job()
    act("assign", admin, assignee=PLAYER)
    old_key = board()["session"]["recommendation"]["key"]
    now[0] = START - timedelta(seconds=1)
    act("start", expect=409)
    job()
    rec = board()["session"]["recommendation"]
    assert rec["reason"] == "approval_required" and rec["key"] != old_key
    payload = dict(candidate=rec["choices"][0], prior_booking=None, decision_key=old_key)
    url = f"/api/v1/booking/{sid}/tasks"
    assert api.post(url, headers=admin, json=payload).status_code == 409
    payload["decision_key"] = rec["key"]
    assert api.post(url, headers=admin, json=payload).is_success
    act("assign", admin, assignee=PLAYER)
    now[0] = START - timedelta(seconds=seconds_before)
    act("start", expect=expected)
    assert any(t["status"] == "IN_PROGRESS" for t in board()["tasks"]) == (expected == 200)


def test_rerank_before_contact_when_original_still_available(auto):
    _, _, admin, _, state, _, job, board, act = auto
    original = Slot("POLO 1", START + timedelta(minutes=30), 150)
    state.availability.weeks[WEEK] = (original,)
    job("weekly-initialization")
    act("assign", admin, assignee=PLAYER)
    state.availability.weeks[WEEK] += (Slot("POLO 2", START, 150),)
    act("start", expect=409)
    job()
    active = [t for t in board()["tasks"] if t["status"] == "PENDING_ASSIGNMENT"]
    assert len(active) == 1 and active[0]["field"] == "POLO 2"


def test_under_target_search_resumes_after_empty_observation(auto):
    api, _, admin, _, state, now, job, board, act = auto
    state.availability.weeks[WEEK] = (Slot("POLO 1", START, 90),)
    job("weekly-initialization")
    act("assign", admin, assignee=PLAYER)
    act("start")
    act("confirmed")
    sid = board()["session"]["id"]
    state.availability.weeks[WEEK] = ()
    res = api.put(
        f"/api/v1/sessions/{sid}/my-registration",
        headers=admin,
        json=dict(
            revision=0,
            attending=True,
            guests=[dict(id=str(uuid4()), name="Guest") for _ in range(17)],
        ),
    )
    assert res.is_success and board()["session"]["recommendation"]["reason"] == "no_improvement"
    now[0] = REVIEW + timedelta(minutes=15)
    state.availability.weeks[WEEK] = (Slot("POLO 1", START + timedelta(minutes=90), 60),)
    job()
    assert board()["tasks"][0]["kind"] == "EXTEND"
    assert board()["actual"]["minutes"] == 90


def test_worker_interrupted_before_commit_retries_once(auto, monkeypatch):
    import asyncio

    from app import jobs

    _, sql, _, _, _, _, job, board, _ = auto
    original = jobs.evaluate

    async def interrupted(conn, sid, state):
        await original(conn, sid, state)
        raise asyncio.CancelledError

    with monkeypatch.context() as patch:
        patch.setattr(jobs, "evaluate", interrupted)
        with pytest.raises(CancelledError):
            job("weekly-initialization")
    assert sql.execute("SELECT status FROM football_ops.job_execution_logs").fetchall() == [
        ("ACCEPTED",)
    ]
    assert sql.execute("SELECT count(*) FROM football_ops.football_sessions").fetchone() == (0,)
    job("weekly-initialization")
    assert job("weekly-initialization")["replayed"]
    assert len(board()["tasks"]) == 1
    assert sum(e["kind"] == "registration_open" for e in board()["alerts"]) == 1


def test_weekly_recovery_does_not_acknowledge_another_week(auto):
    _, sql, _, _, _, now, job, _, _ = auto
    sql.execute(
        "INSERT INTO football_ops.job_execution_logs(job,run_key,status) "
        "VALUES('weekly-initialization',%s,'FAILED')",
        (now[0] - timedelta(days=7),),
    )
    job("weekly-initialization")
    assert sql.execute(
        "SELECT status FROM football_ops.job_execution_logs ORDER BY run_key"
    ).fetchall() == [("FAILED",), ("COMPLETED",)]
