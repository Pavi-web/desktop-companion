"""SQLite engine and session lifecycle management."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker


def _configure_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA busy_timeout=5000;")
    cursor.close()


class Database:
    """Thin wrapper managing the SQLAlchemy engine and session factory."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        connect_args = {}
        if database_url.startswith("sqlite"):
            connect_args["check_same_thread"] = False
        self.engine: Engine = create_engine(
            database_url,
            future=True,
            connect_args=connect_args,
        )
        if database_url.startswith("sqlite") and ":memory:" not in database_url:
            event.listen(self.engine, "connect", _configure_sqlite_pragmas)
        self._session_factory = sessionmaker(
            bind=self.engine,
            expire_on_commit=False,
            class_=Session,
        )

    @classmethod
    def from_path(cls, db_path: Path) -> "Database":
        """Create a Database instance pointing to a local SQLite file."""
        db_path.parent.mkdir(parents=True, exist_ok=True)
        return cls(f"sqlite:///{db_path.resolve().as_posix()}")

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Provide a transactional SQLAlchemy session."""
        sess = self._session_factory()
        try:
            yield sess
            sess.commit()
        except Exception:
            sess.rollback()
            raise
        finally:
            sess.close()

    def dispose(self) -> None:
        """Close pooled connections cleanly."""
        self.engine.dispose()
