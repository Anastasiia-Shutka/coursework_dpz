"""Доступ до БД. `Database` — Singleton, що тримає єдиний engine та фабрику сесій."""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import AppConfig
from app.core.singleton import SingletonMeta
from app.domain.models import Base


class Database(metaclass=SingletonMeta):
    def __init__(self, url: str | None = None) -> None:
        self.url = url or AppConfig().database_url
        connect_args = {"check_same_thread": False} if self.url.startswith("sqlite") else {}
        self.engine = create_engine(self.url, connect_args=connect_args)
        if self.url.startswith("sqlite"):
            event.listen(self.engine, "connect", self._enable_sqlite_fk)
        self._session_factory = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)

    @staticmethod
    def _enable_sqlite_fk(dbapi_connection, _record) -> None:  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    def create_schema(self) -> None:
        Base.metadata.create_all(self.engine)

    def drop_schema(self) -> None:
        Base.metadata.drop_all(self.engine)

    def session(self) -> Session:
        return self._session_factory()


def get_session() -> Iterator[Session]:
    """FastAPI-залежність: одна сесія на HTTP-запит."""
    session = Database().session()
    try:
        yield session
    finally:
        session.close()
