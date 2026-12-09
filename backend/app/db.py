from datetime import datetime, timezone

from sqlalchemy import DateTime, create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.types import TypeDecorator

from .config import settings


class Base(DeclarativeBase):
    pass


class UTCDateTime(TypeDecorator):
    """Timezone-aware UTC datetimes on both SQLite and Postgres.

    SQLite has no timezone support and hands back naive datetimes, which would then
    serialise without an offset and be read as local time by the browser.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        value = value.astimezone(timezone.utc)
        if dialect.name == "sqlite":
            value = value.replace(tzinfo=None)
        return value

    def process_result_value(self, value: datetime | None, dialect):
        if value is not None and value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value


def make_engine(url: str) -> Engine:
    if not url.startswith("sqlite"):
        return create_engine(url, pool_pre_ping=True)

    engine = create_engine(url, connect_args={"check_same_thread": False})

    # pysqlite's own transaction handling breaks SAVEPOINT, which bulk actions rely on.
    # This is the workaround from the SQLAlchemy docs: take over BEGIN ourselves.
    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_conn, _record):
        dbapi_conn.isolation_level = None
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    @event.listens_for(engine, "begin")
    def _on_begin(conn):
        conn.exec_driver_sql("BEGIN")

    return engine


engine = make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


# The task timeline is append-only. The API has no update/delete routes for it, but
# that only protects against our own code; these triggers make the database refuse too.
_SQLITE_GUARDS = [
    """CREATE TRIGGER IF NOT EXISTS task_events_no_update BEFORE UPDATE ON task_events
       BEGIN SELECT RAISE(ABORT, 'task_events is append-only'); END""",
    """CREATE TRIGGER IF NOT EXISTS task_events_no_delete BEFORE DELETE ON task_events
       BEGIN SELECT RAISE(ABORT, 'task_events is append-only'); END""",
]

_POSTGRES_GUARDS = [
    """CREATE OR REPLACE FUNCTION task_events_append_only() RETURNS trigger AS $$
       BEGIN RAISE EXCEPTION 'task_events is append-only'; END;
       $$ LANGUAGE plpgsql""",
    "DROP TRIGGER IF EXISTS task_events_append_only ON task_events",
    """CREATE TRIGGER task_events_append_only BEFORE UPDATE OR DELETE ON task_events
       FOR EACH ROW EXECUTE FUNCTION task_events_append_only()""",
]


def init_db(bind: Engine = engine) -> None:
    from . import models  # noqa: F401  (registers tables on Base.metadata)

    Base.metadata.create_all(bind)
    guards = _SQLITE_GUARDS if bind.dialect.name == "sqlite" else _POSTGRES_GUARDS
    with bind.begin() as conn:
        for stmt in guards:
            conn.execute(text(stmt))
