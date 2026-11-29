"""Сервіси довідникових сутностей: автомобілі та водії."""
from __future__ import annotations

from datetime import date
from typing import Any

from app.core.errors import BusinessRuleError, ConflictError
from app.core.events import Events
from app.domain.enums import TripStatus
from app.domain.models import Driver, Trip, Vehicle
from app.repositories import DriverRepository, ExpenseRepository, MaintenanceRepository, TripRepository, VehicleRepository
from app.services.base import CrudService


class VehicleService(CrudService[Vehicle]):
    repository_cls = VehicleRepository
    entity_label = "Автомобіль"
    changed_event = Events.VEHICLE_CHANGED

    def search(self, **filters: Any) -> list[Vehicle]:
        return self.repo.search(**filters)  # type: ignore[attr-defined]

    def _validate(self, values: dict[str, Any], existing: Vehicle | None) -> None:
        self._ensure_unique(Vehicle.vin, values.get("vin"), existing, "Автомобіль з таким VIN уже зареєстровано")
        self._ensure_unique(Vehicle.plate_number, values.get("plate_number"), existing,
                            "Автомобіль з таким держномером уже зареєстровано")
        mileage = values.get("mileage", existing.mileage if existing else 0)
        last_service = values.get("last_service_mileage", existing.last_service_mileage if existing else 0)
        if last_service and last_service > mileage:
            raise BusinessRuleError("Пробіг на останньому ТО не може перевищувати поточний пробіг")
        if existing and "mileage" in values and values["mileage"] < existing.mileage:
            raise BusinessRuleError("Пробіг не може зменшуватися")

    def _before_delete(self, obj: Vehicle, force: bool) -> None:
        if not force and (obj.trips or obj.expenses or obj.maintenances):
            raise ConflictError("Автомобіль має історію поїздок/витрат. Змініть статус на «Списаний» "
                                "або видаліть з позначкою «примусово».")

    def history(self, vehicle_id: int) -> dict[str, Any]:
        vehicle = self.get(vehicle_id)
        trips = TripRepository(self.session).search(vehicle_id=vehicle_id)[:15]
        maintenance = MaintenanceRepository(self.session).search(vehicle_id=vehicle_id)[:15]
        expenses = ExpenseRepository(self.session).search(vehicle_id=vehicle_id)
        totals: dict[str, float] = {}
        for e in expenses:
            totals[e.category] = totals.get(e.category, 0) + e.amount
        return {"vehicle": vehicle, "trips": trips, "maintenance": maintenance,
                "expenses": expenses[:15], "expense_totals": totals}


class DriverService(CrudService[Driver]):
    repository_cls = DriverRepository
    entity_label = "Водій"
    changed_event = Events.DRIVER_CHANGED

    def search(self, **filters: Any) -> list[Driver]:
        return self.repo.search(**filters)  # type: ignore[attr-defined]

    def _validate(self, values: dict[str, Any], existing: Driver | None) -> None:
        self._ensure_unique(Driver.license_number, values.get("license_number"), existing,
                            "Водій з таким номером посвідчення вже існує")
        since = values.get("driving_since", existing.driving_since if existing else None)
        if since and since > date.today():
            raise BusinessRuleError("Дата початку стажу не може бути в майбутньому")
        check = values.get("medical_check_date", existing.medical_check_date if existing else None)
        valid = values.get("medical_valid_until", existing.medical_valid_until if existing else None)
        if check and valid and valid < check:
            raise BusinessRuleError("Дата дії медогляду не може бути раніше дати його проходження")

    def _before_delete(self, obj: Driver, force: bool) -> None:
        if not force and obj.trips:
            raise ConflictError("Водій має історію поїздок. Змініть статус на «Звільнений» "
                                "або видаліть з позначкою «примусово».")

    def stats(self, driver_id: int) -> dict[str, Any]:
        driver = self.get(driver_id)
        trips: list[Trip] = TripRepository(self.session).search(driver_id=driver_id)
        done = [t for t in trips if t.status == TripStatus.COMPLETED.value]
        return {"driver": driver, "trips": trips[:15], "trips_total": len(done),
                "km_total": sum(t.distance or 0 for t in done)}
