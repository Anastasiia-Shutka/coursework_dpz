"""Облік використання транспорту (поїздки).

GoF State: життєвий цикл поїздки (Заплановано → У дорозі → Завершено / Скасовано)
описано окремими класами станів. Кожен стан сам вирішує, які переходи дозволені,
тому сервіс не містить розгалужених if-ів за статусом.
"""
from __future__ import annotations

from abc import ABC
from datetime import datetime, timedelta
from typing import Any, ClassVar

from app.core.errors import BusinessRuleError, NotFoundError
from app.core.events import DomainEvent, Events
from app.domain.enums import DriverStatus, ExpenseCategory, TripStatus, VehicleCondition, VehicleStatus
from app.domain.models import Driver, Trip, Vehicle
from app.repositories import DriverRepository, TripRepository, VehicleRepository
from app.schemas import TripComplete, TripCreate, TripUpdate
from app.services.base import CrudService
from app.services.expenses import ExpenseService
from app.services.settings_service import SettingsService


# ---------------- State ----------------
class TripState(ABC):
    status: ClassVar[TripStatus]

    def _deny(self, action: str) -> None:
        raise BusinessRuleError(f"Неможливо {action}: поїздка має статус «{self.status.label}»")

    def start(self, trip: Trip, now: datetime) -> None:
        self._deny("розпочати поїздку")

    def complete(self, trip: Trip, end_mileage: int, return_at: datetime) -> None:
        self._deny("завершити поїздку")

    def cancel(self, trip: Trip) -> None:
        self._deny("скасувати поїздку")


class PlannedState(TripState):
    status = TripStatus.PLANNED

    def start(self, trip: Trip, now: datetime) -> None:
        if trip.vehicle.status != VehicleStatus.AVAILABLE.value:
            raise BusinessRuleError(f"Автомобіль зараз недоступний ({VehicleStatus(trip.vehicle.status).label})")
        if trip.departure_at > now:
            trip.departure_at = now
        if trip.start_mileage is None or trip.start_mileage < trip.vehicle.mileage:
            trip.start_mileage = trip.vehicle.mileage
        trip.status = TripStatus.IN_PROGRESS.value

    def cancel(self, trip: Trip) -> None:
        trip.status = TripStatus.CANCELLED.value


class InProgressState(TripState):
    status = TripStatus.IN_PROGRESS

    def complete(self, trip: Trip, end_mileage: int, return_at: datetime) -> None:
        if trip.start_mileage is not None and end_mileage < trip.start_mileage:
            raise BusinessRuleError(f"Кінцевий пробіг не може бути меншим за початковий ({trip.start_mileage} км)")
        if return_at < trip.departure_at:
            raise BusinessRuleError("Час повернення не може бути раніше часу виїзду")
        trip.end_mileage = end_mileage
        trip.return_at = return_at
        trip.status = TripStatus.COMPLETED.value

    def cancel(self, trip: Trip) -> None:
        trip.status = TripStatus.CANCELLED.value


class CompletedState(TripState):
    status = TripStatus.COMPLETED


class CancelledState(TripState):
    status = TripStatus.CANCELLED


_STATES: dict[str, TripState] = {s.status.value: s() for s in (PlannedState, InProgressState, CompletedState, CancelledState)}


def state_of(trip: Trip) -> TripState:
    return _STATES[trip.status]


# ---------------- Service ----------------
class TripService(CrudService[Trip]):
    repository_cls = TripRepository
    entity_label = "Поїздку"

    def search(self, **filters: Any) -> list[Trip]:
        return self.repo.search(**filters)  # type: ignore[attr-defined]

    def create(self, data: TripCreate) -> Trip:  # type: ignore[override]
        vehicle = VehicleRepository(self.session).get(data.vehicle_id)
        driver = DriverRepository(self.session).get(data.driver_id)
        if vehicle is None:
            raise NotFoundError("Автомобіль не знайдено")
        if driver is None:
            raise NotFoundError("Водія не знайдено")
        self._check_vehicle(vehicle)
        self._check_driver(driver, data.departure_at)
        if data.return_at and data.return_at <= data.departure_at:
            raise BusinessRuleError("Час повернення має бути пізніше часу виїзду")
        self._check_overlaps(vehicle.id, driver.id, data.departure_at, data.return_at, None)
        values = data.model_dump()
        if values.get("start_mileage") is None:
            values["start_mileage"] = vehicle.mileage
        trip = self.repo.add(Trip(**values, status=TripStatus.PLANNED.value))
        self.bus.publish(DomainEvent(Events.TRIP_CREATED, {"id": trip.id}), self.session)
        self.session.commit()
        return trip

    def update(self, entity_id: int, data: TripUpdate) -> Trip:  # type: ignore[override]
        trip = self.get(entity_id)
        values = data.model_dump(exclude_unset=True)
        for k, v in values.items():
            setattr(trip, k, v)
        if trip.return_at and trip.return_at < trip.departure_at:
            raise BusinessRuleError("Час повернення не може бути раніше часу виїзду")
        if trip.end_mileage is not None and trip.start_mileage is not None and trip.end_mileage < trip.start_mileage:
            raise BusinessRuleError("Кінцевий пробіг не може бути меншим за початковий")
        if trip.status in (TripStatus.PLANNED.value, TripStatus.IN_PROGRESS.value):
            self._check_overlaps(trip.vehicle_id, trip.driver_id, trip.departure_at, trip.return_at, trip.id)
        self.session.commit()
        return trip

    # --- переходи станів ---
    def start(self, trip_id: int) -> Trip:
        trip = self.get(trip_id)
        self._check_driver(trip.driver, datetime.now())
        self._check_vehicle(trip.vehicle)
        state_of(trip).start(trip, datetime.now().replace(microsecond=0))
        self.bus.publish(DomainEvent(Events.TRIP_STARTED, {"id": trip.id, "vehicle_id": trip.vehicle_id}), self.session)
        self.session.commit()
        return trip

    def complete(self, trip_id: int, data: TripComplete) -> Trip:
        trip = self.get(trip_id)
        return_at = data.return_at or datetime.now().replace(microsecond=0)
        state_of(trip).complete(trip, data.end_mileage, return_at)
        if data.notes:
            trip.notes = data.notes
        self.bus.publish(DomainEvent(Events.TRIP_COMPLETED, {"id": trip.id, "vehicle_id": trip.vehicle_id,
                                                             "end_mileage": trip.end_mileage}), self.session)
        if data.fuel_liters:
            price = data.fuel_price or SettingsService(self.session).get("default_fuel_price")
            ExpenseService(self.session, self.bus).add_from_dict({
                "vehicle_id": trip.vehicle_id, "category": ExpenseCategory.FUEL.value,
                "expense_date": return_at.date(), "liters": data.fuel_liters, "price_per_liter": price,
                "odometer": trip.end_mileage, "trip_id": trip.id,
                "description": f"Заправка під час рейсу {trip.route}",
            })
        self.session.commit()
        return trip

    def cancel(self, trip_id: int) -> Trip:
        trip = self.get(trip_id)
        was_in_progress = trip.status == TripStatus.IN_PROGRESS.value
        state_of(trip).cancel(trip)
        self.bus.publish(DomainEvent(Events.TRIP_CANCELLED, {"id": trip.id, "vehicle_id": trip.vehicle_id,
                                                             "was_in_progress": was_in_progress}), self.session)
        self.session.commit()
        return trip

    # --- бізнес-правила ---
    @staticmethod
    def _check_vehicle(vehicle: Vehicle) -> None:
        if vehicle.status == VehicleStatus.DECOMMISSIONED.value:
            raise BusinessRuleError("Автомобіль списано")
        if vehicle.condition == VehicleCondition.OUT_OF_SERVICE.value:
            raise BusinessRuleError("Автомобіль несправний — виїзд заборонено")

    @staticmethod
    def _check_driver(driver: Driver, at: datetime) -> None:
        if driver.status != DriverStatus.ACTIVE.value:
            raise BusinessRuleError(f"Водій {driver.full_name} зараз не працює ({DriverStatus(driver.status).label})")
        if driver.license_expiry < at.date():
            raise BusinessRuleError(f"Посвідчення водія {driver.full_name} прострочене")
        if driver.medical_valid_until is None or driver.medical_valid_until < at.date():
            raise BusinessRuleError(f"Водій {driver.full_name} не має чинного медогляду")

    def _check_overlaps(self, vehicle_id: int, driver_id: int, start: datetime, end: datetime | None,
                        exclude_id: int | None) -> None:
        new_end = end or start + timedelta(hours=12)

        def window(t: Trip) -> tuple[datetime, datetime]:
            if t.status == TripStatus.IN_PROGRESS.value:
                return t.departure_at, datetime.max
            return t.departure_at, t.return_at or t.departure_at + timedelta(hours=12)

        for label, trips in (("Автомобіль", self.repo.active_for(vehicle_id=vehicle_id, exclude_id=exclude_id)),  # type: ignore[attr-defined]
                             ("Водій", self.repo.active_for(driver_id=driver_id, exclude_id=exclude_id))):  # type: ignore[attr-defined]
            for t in trips:
                s, e = window(t)
                if s < new_end and start < e:
                    raise BusinessRuleError(f"{label} вже задіяний у поїздці #{t.id} ({t.route}, "
                                            f"{t.departure_at:%d.%m %H:%M})")
