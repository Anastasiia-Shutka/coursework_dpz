"""Узагальнений CRUD-сервіс.

GoF Template Method: `create`/`update`/`delete` задають незмінний алгоритм
(валідація → зміна → подія → commit), а підкласи перевизначають лише «гачки»
`_validate`, `_before_delete`, `_after_change`.
"""
from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.core.events import DomainEvent, EventBus
from app.domain.models import Base
from app.repositories import Repository

M = TypeVar("M", bound=Base)


class CrudService(Generic[M]):
    repository_cls: type[Repository[M]]
    entity_label: str = "Запис"
    changed_event: str | None = None

    def __init__(self, session: Session, bus: EventBus | None = None) -> None:
        self.session = session
        self.bus = bus or EventBus()
        self.repo = self.repository_cls(session)

    # --- читання ---
    def get(self, entity_id: int) -> M:
        obj = self.repo.get(entity_id)
        if obj is None:
            raise NotFoundError(f"{self.entity_label} #{entity_id} не знайдено")
        return obj

    # --- шаблонні методи ---
    def create(self, data: BaseModel) -> M:
        values = data.model_dump()
        self._validate(values, None)
        obj = self.repo.add(self.repo.model(**values))
        self._after_change(obj, created=True)
        self.session.commit()
        return obj

    def update(self, entity_id: int, data: BaseModel) -> M:
        obj = self.get(entity_id)
        values = data.model_dump(exclude_unset=True)
        self._validate(values, obj)
        for key, value in values.items():
            setattr(obj, key, value)
        self.session.flush()
        self._after_change(obj, created=False)
        self.session.commit()
        return obj

    def delete(self, entity_id: int, force: bool = False) -> None:
        obj = self.get(entity_id)
        self._before_delete(obj, force)
        self.repo.delete(obj)
        self._after_change(None, created=False)
        self.session.commit()

    # --- гачки ---
    def _validate(self, values: dict[str, Any], existing: M | None) -> None:
        """Перевизначається для бізнес-правил."""

    def _before_delete(self, obj: M, force: bool) -> None:
        """Перевизначається для заборони видалення пов'язаних записів."""

    def _after_change(self, obj: M | None, created: bool) -> None:
        if self.changed_event:
            payload = {"id": getattr(obj, "id", None), "created": created}
            self.bus.publish(DomainEvent(self.changed_event, payload), self.session)

    # --- допоміжне ---
    def _ensure_unique(self, column: Any, value: Any, existing: M | None, message: str) -> None:
        if value is None:
            return
        criteria = [column == value]
        if existing is not None:
            criteria.append(self.repo.model.id != existing.id)  # type: ignore[attr-defined]
        if self.repo.exists(*criteria):
            raise ConflictError(message)
