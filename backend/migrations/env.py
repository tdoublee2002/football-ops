import os

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from app.config import postgres_url

# Explicit migration credentials; the API's runtime URL is never a fallback.
engine = create_engine(postgres_url(os.environ["MIGRATION_DATABASE_URL"]), poolclass=NullPool)
with engine.begin() as connection:
    context.configure(connection=connection, version_table_schema="football_ops")
    context.run_migrations()
