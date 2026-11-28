import asyncio
import os

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import Settings, postgres_url
from app.main import create_app

pytestmark = pytest.mark.skipif(
    "TEST_RUNTIME_URL" not in os.environ, reason="use make test-postgres"
)


async def test_isolated_postgres() -> None:
    url = postgres_url(os.environ["TEST_RUNTIME_URL"])
    assert url.host == "127.0.0.1" and url.database == "football_ops_test"
    app = create_app(Settings(database_url=SecretStr(url.render_as_string(hide_password=False))))
    with TestClient(app) as client:
        assert client.get("/ready").json() == {"status": "ready"}

    engine = create_async_engine(url)
    try:
        async with engine.connect() as first, engine.connect() as second:
            pids = await asyncio.gather(
                first.scalar(text("select pg_backend_pid()")),
                second.scalar(text("select pg_backend_pid()")),
            )
            assert pids[0] != pids[1]
            assert await first.scalar(text("select to_regclass('football_ops.alembic_version')"))
            assert not await first.scalar(
                text("select has_schema_privilege(current_user, 'football_ops', 'CREATE')")
            )
    finally:
        await engine.dispose()
