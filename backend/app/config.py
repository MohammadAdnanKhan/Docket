"""Runtime settings, read once from environment variables.

Nothing secret has a production default: JWT_SECRET falls back to a dev-only value
and DATABASE_URL to a local SQLite file, so a fresh clone runs with zero setup.
"""

import os


def _normalise_db_url(url: str) -> str:
    # Hosts (Neon, Supabase, Render, Heroku) hand out "postgres://" or "postgresql://" URLs.
    # SQLAlchemy needs the driver named explicitly to use psycopg 3.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


class Settings:
    database_url: str = _normalise_db_url(os.getenv("DATABASE_URL", "sqlite:///./docket.db"))
    jwt_secret: str = os.getenv("JWT_SECRET", "dev-only-secret-do-not-use-in-production")
    jwt_ttl_hours: int = int(os.getenv("JWT_TTL_HOURS", "12"))
    cors_origins: list[str] = [
        o.strip()
        for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
        if o.strip()
    ]
    # Seed demo data on boot when the database has no users. Free hosts give no shell,
    # so this is the only practical way to seed them.
    seed_if_empty: bool = os.getenv("SEED_IF_EMPTY", "0") == "1"


settings = Settings()
