"""GoF Observer — шина доменних подій.

Сервіси (суб'єкти) публікують події, а спостерігачі реагують на них, не знаючи
один про одного: оновлюють статус авто, пробіг, створюють витрати, перераховують сповіщення.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.core.singleton import SingletonMeta

ANY_EVENT = "*"


class Events:
    VEHICLE_CHANGED = "vehicle.changed"
    DRIVER_CHANGED = "driver.changed"
    TRIP_CREATED = "trip.created"
    TRIP_STARTED = "trip.started"
    TRIP_COMPLETED = "trip.completed"
    TRIP_CANCELLED = "trip.cancelled"
    MAINTENANCE_PLANNED = "maintenance.planned"
    MAINTENANCE_STARTED = "maintenance.started"
    MAINTENANCE_COMPLETED = "maintenance.completed"
    MAINTENANCE_CANCELLED = "maintenance.cancelled"
    EXPENSE_CREATED = "expense.created"
    SETTINGS_CHANGED = "settings.changed"


@dataclass(frozen=True)
class DomainEvent:
    name: str
    payload: dict[str, Any] = field(default_factory=dict)


class EventObserver(ABC):
    """Абстрактний спостерігач."""

    @abstractmethod
    def handle(self, event: DomainEvent, session: Session) -> None: ...


class EventBus(metaclass=SingletonMeta):
    """Суб'єкт спостереження (і водночас Singleton)."""

    def __init__(self) -> None:
        self._observers: dict[str, list[EventObserver]] = defaultdict(list)

    def subscribe(self, event_name: str, observer: EventObserver) -> None:
        if observer not in self._observers[event_name]:
            self._observers[event_name].append(observer)

    def unsubscribe(self, event_name: str, observer: EventObserver) -> None:
        if observer in self._observers[event_name]:
            self._observers[event_name].remove(observer)

    def clear(self) -> None:
        self._observers.clear()

    def publish(self, event: DomainEvent, session: Session) -> None:
        session.flush()  # спостерігачі мають бачити актуальний стан транзакції
        # Спочатку конкретні підписники, потім «на будь-яку подію» (напр. перерахунок сповіщень).
        for observer in [*self._observers.get(event.name, []), *self._observers.get(ANY_EVENT, [])]:
            observer.handle(event, session)
