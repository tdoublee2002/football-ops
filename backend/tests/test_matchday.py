import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import LiteralString, cast
from uuid import uuid4

import psycopg
import pytest
from auth_fixture import ADMIN, PLAYER, token
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import Settings, postgres_url
from app.main import create_app
from app.matchday import can_register

CURRENT = "/api/v1/sessions/current"
SID = "03000000-0000-4000-8000-000000000001"
REG = "/api/v1/sessions/" + SID + "/my-registration"
ROSTER = "/api/v1/sessions/" + SID + "/participants"


@pytest.fixture
def game(issuer):
    if not os.getenv("TEST_RUNTIME_URL"):
        pytest.skip("use make test-postgres")
    runtime = os.environ["TEST_RUNTIME_URL"]
    owner = os.environ["MIGRATION_DATABASE_URL"]
    for url in [runtime, owner]:
        parsed = postgres_url(url)
        assert parsed.database == "football_ops_test" and parsed.host == "127.0.0.1"
    with psycopg.connect(owner, autocommit=True) as sql:
        sql.execute("TRUNCATE football_ops.football_sessions CASCADE")
        sql.execute(cast(LiteralString, Path("ops/prepare-matchday.sql").read_text()))
        for uid in [ADMIN, PLAYER]:
            sql.execute(
                "INSERT INTO football_ops.users(id,membership_status) VALUES(%s,'APPROVED') "
                "ON CONFLICT(id) DO UPDATE SET membership_status='APPROVED'",
                (uid,),
            )
        with TestClient(
            create_app(Settings(database_url=SecretStr(runtime), supabase_url=issuer))
        ) as api:
            yield api, sql, [token(issuer, uid) for uid in [ADMIN, PLAYER]]


def guests(n):
    return [{"id": str(uuid4()), "name": "เพื่อน"} for _ in range(n)]


def desired(rev, attending, group):
    return {"revision": rev, "attending": attending, "guests": group}


def test_reconcile_ownership_history_and_retry(game):
    api, sql, (a, b) = game

    def put(who, doc, code=200):
        res = api.put(REG, headers=who, json=doc)
        assert res.status_code == code, res.text
        return res.json()

    first = desired(0, True, [])
    first_result = put(a, first)
    assert put(a, first) == first_result
    old_self = first_result["participants"][0]["id"]
    group = guests(2)
    mixed = put(a, desired(1, True, group))
    assert [p["id"] for p in mixed["participants"]] == [old_self, *[g["id"] for g in group]]

    def queue(pid):
        return sql.execute(
            "SELECT queue_order FROM football_ops.participants WHERE id=%s", (pid,)
        ).fetchone()[0]

    old_order = queue(group[0]["id"])
    group[0]["name"] = "แก้ชื่อ"
    result = put(a, desired(2, False, group))
    assert queue(group[0]["id"]) == old_order
    assert [p["name"] for p in result["participants"]] == ["แก้ชื่อ", "เพื่อน"]
    assert (
        put(b, desired(0, True, [*guests(1), group[0]]), 409)["detail"]
        == "guest_identifier_unavailable"
    )
    assert api.get(REG, headers=b).json() == {"revision": 0, "participants": []}
    assert put(a, first, 409)["detail"] == "stale_registration"
    put(a, desired(3, False, group[:1]))
    put(a, desired(4, False, []))
    new = put(a, desired(5, True, []))["participants"][0]["id"]
    assert new != old_self and queue(new) > old_order
    assert (
        sql.execute(
            "SELECT count(*) FROM football_ops.participants WHERE withdrawn_at IS NOT NULL"
        ).fetchone()[0]
        == 3
    )


def test_concurrent_last_place_and_fifo(game):
    api, _, (a, b) = game
    group = guests(20)
    assert api.put(REG, headers=a, json=desired(0, False, group)).status_code == 200
    with ThreadPoolExecutor(2) as pool:
        requests = [
            pool.submit(api.put, REG, headers=a, json=desired(1, True, group)),
            pool.submit(api.put, REG, headers=b, json=desired(0, True, [])),
        ]
        assert all(f.result().status_code == 200 for f in requests)
    before = api.get(ROSTER, headers=a).json()
    assert [p["status"] for p in before].count("CONFIRMED") == 21
    assert before[-1]["waiting_position"] == 1 and before[-1]["is_self"]
    more = guests(3)
    updated = api.put(REG, headers=b, json=desired(1, True, more)).json()
    assert [p["waiting_position"] for p in updated["participants"][-3:]] == [2, 3, 4]
    late = guests(1)
    roster = api.put(REG, headers=a, json=desired(2, True, group[3:] + late)).json()["participants"]
    confirmed = {p["id"] for p in roster if p["status"] == "CONFIRMED"}
    assert len(confirmed) == 21 and before[-1]["id"] in confirmed
    assert all(g["id"] in confirmed for g in more[:2])
    assert [p["id"] for p in roster if p["waiting_position"]] == [more[2]["id"], late[0]["id"]]
    assert [p["id"] for p in api.get(ROSTER, headers=b).json()] == [p["id"] for p in roster]


def test_conflicts_and_partial_capacity(game):
    api, _, (a, b) = game
    with ThreadPoolExecutor(2) as pool:
        requests = [
            pool.submit(api.put, REG, headers=a, json=desired(0, True, guests(19)))
            for _ in range(2)
        ]
        assert sorted(f.result().status_code for f in requests) == [200, 409]
    body = desired(0, True, guests(2))
    result = api.put(REG, headers=b, json=body).json()["registration"]["participants"]
    assert [p["status"] for p in result] == ["CONFIRMED", "WAITLISTED", "WAITLISTED"]
    assert result[0]["is_self"]
    assert [p["id"] for p in result[1:]] == [g["id"] for g in body["guests"]]


def test_permissions_and_closed_states(game):
    api, sql, (a, _) = game
    assert api.put(REG, headers=a, json=desired(0, True, [])).status_code == 200
    for status in ["PENDING", "REJECTED", "SUSPENDED"]:
        sql.execute(
            "UPDATE football_ops.users SET membership_status=%s WHERE id=%s", (status, ADMIN)
        )
        for url in [REG, CURRENT, ROSTER]:
            assert api.get(url, headers=a).status_code == 403
        assert api.put(REG, headers=a, json=desired(1, False, [])).status_code == 403
    sql.execute("UPDATE football_ops.users SET membership_status='APPROVED' WHERE id=%s", (ADMIN,))
    for state in ["SEARCHING", "CANCELLED", "IN_PROGRESS", "COMPLETED", "BOOKED"]:
        sql.execute("UPDATE football_ops.football_sessions SET status=%s", (state,))
        assert api.put(REG, headers=a, json=desired(1, False, [])).status_code == 409
    sql.execute(
        "UPDATE football_ops.football_sessions SET status='REGISTRATION_OPEN',"
        "confirmed_start=clock_timestamp()-interval '1 minute'"
    )
    assert api.put(REG, headers=a, json=desired(1, False, [])).status_code == 409
    sql.execute(
        "UPDATE football_ops.football_sessions SET confirmed_start=NULL,proposed_start=NULL"
    )
    assert api.put(REG, headers=a, json=desired(1, False, [])).status_code == 409
    assert len(api.get(REG, headers=a).json()["participants"]) == 1
    sql.execute("UPDATE football_ops.football_sessions SET current_match=false")
    assert api.get(CURRENT, headers=a).json() is None


def test_exact_kickoff_boundary():
    kickoff = datetime.now(UTC)
    session = dict(status="BOOKED", confirmed_start=kickoff, proposed_start=None)
    assert can_register(session, kickoff - timedelta(microseconds=1))
    assert not can_register(session, kickoff)
    assert not can_register(session, kickoff + timedelta(microseconds=1))
