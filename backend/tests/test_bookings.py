from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

from auth_fixture import ADMIN, PLAYER
from test_matchday import REG, SID, game  # noqa: F401

BASE = "/api/v1/booking"
TASKS = BASE + "/" + SID + "/tasks"


def test_phone_workflow(game):  # noqa: F811
    api, sql, (admin, avatar) = game
    sql.execute("UPDATE football_ops.users SET role='ADMIN' WHERE id=%s", (ADMIN,))
    sql.execute(
        "UPDATE football_ops.users SET role='PLAYER', is_avatar=false WHERE id=%s", (PLAYER,)
    )

    def state(who=admin):
        return api.get(BASE + "/current", headers=who).json()

    def post(path, who, data, code=200):
        response = api.post(path, headers=who, json=data)
        assert response.status_code == code, response.text
        return response.json()

    def create(slot, prior=None, code=200):
        return post(TASKS, admin, dict(candidate=slot, prior_booking=prior), code).get("id")

    def act(tid, who, revision, action, code=200, **data):
        return post(TASKS + "/" + tid, who, dict(revision=revision, action=action, **data), code)

    def assign_start(tid):
        act(tid, admin, 0, "assign", assignee=PLAYER)
        act(tid, avatar, 1, "start")

    assert api.get(BASE + "/current", headers=avatar).status_code == 403
    sql.execute("UPDATE football_ops.users SET is_avatar=true WHERE id=%s", (PLAYER,))
    roster = api.put(REG, headers=avatar, json=dict(attending=True, revision=0, guests=[])).json()
    start = (datetime.now(UTC) + timedelta(days=6)).isoformat()
    for field in ["POLO 1", "POLO 2"]:
        post(BASE + "/" + SID + "/candidates", admin, dict(field=field, start_at=start, minutes=90))
    one, two = [c["id"] for c in state()["candidates"] if c["start_at"].startswith(start[:19])]
    tid = create(two)
    assert not state()["actual"] and state(avatar)["tasks"] == []
    create(one, code=409)
    act(tid, avatar, 0, "assign", 403, assignee=PLAYER)
    assign_start(tid)
    act(tid, admin, 2, "confirmed", 403)
    act(tid, avatar, 1, "confirmed", 409)
    act(tid, avatar, 2, "unreachable", note="call again")
    assert state()["actual"] is None
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda _: act(tid, avatar, 3, "confirmed"), range(2)))
    prior = state()["actual"]["id"]
    assert state()["actual"]["field"] == "POLO 2"
    tid = create(one, prior)
    assign_start(tid)
    act(tid, avatar, 2, "failed")
    assert state()["actual"]["id"] == prior
    tid = create(one, prior)
    assign_start(tid)
    act(tid, avatar, 2, "confirmed", 422)
    act(tid, avatar, 2, "confirmed", released=True)
    new = state()["actual"]["id"]
    assert new != prior and api.get(REG, headers=avatar).json() == roster["registration"]
    for minutes, kind in [(150, "EXTEND"), (90, "REDUCE")]:
        post(
            BASE + "/" + SID + "/candidates",
            admin,
            dict(field="POLO 1", start_at=start, minutes=minutes),
        )
        slot = next(
            c["id"]
            for c in state()["candidates"]
            if c["field"] == "POLO 1"
            and c["minutes"] == minutes
            and c["start_at"].startswith(start[:19])
        )
        tid = create(slot, new)
        assign_start(tid)
        assert state()["tasks"][0]["kind"] == kind
        act(tid, avatar, 2, "confirmed")
        new = state()["actual"]["id"]
        assert state()["actual"]["minutes"] == minutes
    tid = create(None, new)
    assign_start(tid)
    act(tid, avatar, 2, "confirmed")
    assert state()["actual"] is None and state()["session"]["status"] == "CANCELLED"
    assert sql.execute("SELECT count(*) FROM football_ops.booking_events").fetchone()[0] == 5


def test_admin_opens_registration_and_records_result(game):  # noqa: F811
    api, sql, (admin, player) = game
    api.app.state.clock = lambda: datetime(2026, 11, 30, tzinfo=UTC)
    sql.execute("TRUNCATE football_ops.football_sessions CASCADE")
    sql.execute("UPDATE football_ops.users SET role='ADMIN' WHERE id=%s", (ADMIN,))
    sql.execute("UPDATE football_ops.users SET role='PLAYER',is_avatar=true WHERE id=%s", (PLAYER,))
    data = dict(
        field="POLO 2", start_at="2026-12-05T13:00:00+07:00", minutes=90, booking_status="proposed"
    )
    path = BASE + "/open-registration"
    assert api.post(path, headers=player, json=data).status_code == 403
    for invalid in [
        "2026-12-04T13:00:00+07:00",
        "2026-12-05T17:30:00+07:00",
        "2026-11-28T13:00:00+07:00",
    ]:
        assert api.post(path, headers=admin, json=data | {"start_at": invalid}).status_code == 422
    with ThreadPoolExecutor(2) as pool:
        attempts = list(pool.map(lambda _: api.post(path, headers=admin, json=data), range(2)))
    assert sorted(r.status_code for r in attempts) == [200, 409]
    sid = next(r.json()["id"] for r in attempts if r.status_code == 200)
    current = api.get("/api/v1/sessions/current", headers=player).json()
    assert (
        current["id"] == sid and current["registration_open"] and not current["confirmed_booking"]
    )
    reg = f"/api/v1/sessions/{sid}/my-registration"
    roster = api.put(reg, headers=player, json=dict(attending=True, guests=[], revision=0)).json()
    assert roster["participants"][0]["is_self"]
    workspace = api.get(BASE + "/current", headers=admin).json()
    cid = workspace["manual_proposal"]
    confirm = f"{BASE}/{sid}/confirm-proposal/{cid}"
    assert api.post(confirm, headers=player).status_code == 403
    assert api.post(confirm, headers=admin).status_code == 200
    assert api.post(confirm, headers=admin).status_code == 409
    assert api.get("/api/v1/sessions/current", headers=player).json()["confirmed_booking"]
    assert api.get(reg, headers=player).json() == roster["registration"]
    assert (
        sql.execute(
            "SELECT count(*) FROM football_ops.booking_events WHERE session_id=%s", (sid,)
        ).fetchone()[0]
        == 1
    )
    next_game = data | {"start_at": "2026-12-12T13:00:00+07:00", "booking_status": "confirmed"}
    assert api.post(path, headers=admin, json=next_game).status_code == 409
    api.app.state.clock = lambda: datetime(2026, 12, 6, tzinfo=UTC)
    assert api.post(path, headers=admin, json=next_game).status_code == 200
    assert api.get("/api/v1/sessions/current", headers=player).json()["confirmed_booking"]
    assert api.get(reg, headers=player).json() == roster["registration"]
