from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings
from sqlalchemy.engine import URL, make_url


def postgres_url(value: str) -> URL:
    url = make_url(value)
    if url.drivername not in {"postgres", "postgresql", "postgresql+psycopg"}:
        raise ValueError("Expected a PostgreSQL connection URL")
    return url.set(drivername="postgresql+psycopg")


class Settings(BaseSettings):
    app_name: str = "Football Ops API"
    supabase_url: str = ""
    supabase_jwt_audience: str = "authenticated"
    database_url: SecretStr | None = None
    db_pool_size: int = Field(default=3, ge=1)
    db_max_overflow: int = Field(default=2, ge=0)
    cors_allowed_origins: list[str] = ["http://localhost:3000"]

    @field_validator("cors_allowed_origins")
    @classmethod
    def require_exact_origins(cls, origins: list[str]) -> list[str]:
        for origin in origins:
            url = urlsplit(origin)
            if (
                url.scheme not in {"http", "https"}
                or not url.hostname
                or "*" in origin
                or url.username is not None
                or url.path
                or url.query
                or url.fragment
            ):
                raise ValueError("Expected an exact HTTP or HTTPS origin")
        return origins
