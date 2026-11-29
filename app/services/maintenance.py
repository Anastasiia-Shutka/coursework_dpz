"""Планування та виконання технічного обслуговування."""
from __future__ import annotations

from datetime import date
from typing import Any

from app.core.errors import BusinessRuleError, NotFoundError
from app.core.events import DomainEvent, Events
from app.domain.enums import MaintenanceStatus, VehicleStatus
from app.domain.models import Maintenance, Vehicle
from app.repositories import MaintenanceRepository
from app.schemas import MaintenanceComplete, MaintenanceCreate
from app.services.base import CrudService


class MaintenanceService(CrudService[Maintenance]):
    repository_cls = MaintenanceRepository
    entity_label = "Запис ТО"
    changed_event = Events.MAINTENANCE_PLANNED

    def search(self, **filters: Any) -> list[Maintenance]:
        return self.repo.search(**filters)  # type: ignore[attr-defined]

    def _validate(self, values: dict[str, Any], existing: Maintenance | None) -> None:
        vehicle_id = values.get("vehicle_id", existing.vehicle_id if existing else None)
        vehicle = self.session.get(Vehicle, vehicle_id)
        if vehicle is None:
            raise NotFoundError("Автомобіль не знайдено")
        if existing is None and vehicle.status == VehicleStatus.DECOMMISSIONED.value:
            raise BusinessRuleError("Неможливо планувати ТО для списаного автомобіля")

    def create(self, data: MaintenanceCreate) -> Maintenance:  # type: ignore[override]
        return super().create(data)

    def start(self, maintenance_id: int) -> Maintenance:
        m = self.get(maintenance_id)
        if m.status != MaintenanceStatus.PLANNED.value:
            raise BusinessRuleError("Розпочати можна лише заплановане ТО")
        if m.vehicle.status == VehicleStatus.ON_TRIP.value:
            raise BusinessRuleError("Автомобіль зараз у рейсі — спочатку завершіть поїздку")
        m.status = MaintenanceStatus.IN_PROGRESS.value
        self.bus.publish(DomainEvent(Events.MAINTENANCE_STARTED, {"id": m.id, "vehicle_id": m.vehicle_id}), self.session)
        self.session.commit()
        return m

    def complete(self, maintenance_id: int, data: MaintenanceComplete) -> Maintenance:
        m = self.get(maintenance_id)
        if m.status not in (MaintenanceStatus.PLANNED.value, MaintenanceStatus.IN_PROGRESS.value):
            raise BusinessRuleError("Це ТО вже закрите")
        if m.vehicle.status == VehicleStatus.ON_TRIP.value:
            raise BusinessRuleError("Автомобіль зараз у рейсі — спочатку завершіть поїздку")
        m.completed_date = data.completed_date or date.today()
        m.mileage_at_service = data.mileage_at_service or m.vehicle.mileage
        if m.mileage_at_service < m.vehicle.mileage:
            m.mileage_at_service = m.vehicle.mileage
        m.cost = data.cost or m.cost
        if data.description:
            m.description = data.description
        m.status = MaintenanceStatus.COMPLETED.value
        self.session.flush()
        self.bus.publish(DomainEvent(Events.MAINTENANCE_COMPLETED, {
            "id": m.id, "vehicle_id": m.vehicle_id, "new_condition": data.new_condition}), self.session)
        self.session.commit()
        return m

    def cancel(self, maintenance_id: int) -> Maintenance:
        m = self.get(maintenance_id)
        if m.status not in (MaintenanceStatus.PLANNED.value, MaintenanceStatus.IN_PROGRESS.value):
            raise BusinessRuleError("Це ТО вже закрите")
        was_in_progress = m.status == MaintenanceStatus.IN_PROGRESS.value
        m.status = MaintenanceStatus.CANCELLED.value
        self.bus.publish(DomainEvent(Events.MAINTENANCE_CANCELLED, {
            "id": m.id, "vehicle_id": m.vehicle_id, "was_in_progress": was_in_progress}), self.session)
        self.session.commit()
        return m
