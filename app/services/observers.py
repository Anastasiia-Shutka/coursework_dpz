"""Конкретні спостерігачі (GoF Observer) доменних подій.

Кожен спостерігач має одну відповідальність (SRP); сервіси не знають, хто і як
реагує на їхні події — зв'язок налаштовується в `register_observers()`.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.core.dates import add_months
from app.core.events import ANY_EVENT, DomainEvent, EventBus, EventObserver, Events
from app.domain.enums import ExpenseCategory, MaintenanceStatus, MaintenanceType, TripStatus, VehicleStatus
from app.domain.models import Expense, Maintenance, Trip, Vehicle
from app.services.notifications import NotificationEngine
from app.services.settings_service import SettingsService


class VehicleStatusObserver(EventObserver):
    """Синхронізує статус автомобіля з поїздками та ТО."""

    def handle(self, event: DomainEvent, session: Session) -> None:
        vehicle = session.get(Vehicle, event.payload.get("vehicle_id"))
        if vehicle is None or vehicle.status == VehicleStatus.DECOMMISSIONED.value:
            return
        if event.name in (Events.TRIP_STARTED,):
            vehicle.status = VehicleStatus.ON_TRIP.value
        elif event.name == Events.MAINTENANCE_STARTED:
            vehicle.status = VehicleStatus.MAINTENANCE.value
        elif event.name in (Events.TRIP_COMPLETED, Events.TRIP_CANCELLED):
            busy = session.query(Trip).filter(Trip.vehicle_id == vehicle.id,
                                              Trip.status == TripStatus.IN_PROGRESS.value).count()
            if vehicle.status == VehicleStatus.ON_TRIP.value and not busy:
                vehicle.status = VehicleStatus.AVAILABLE.value
        elif event.name in (Events.MAINTENANCE_COMPLETED, Events.MAINTENANCE_CANCELLED):
            busy = session.query(Maintenance).filter(Maintenance.vehicle_id == vehicle.id,
                                                     Maintenance.status == MaintenanceStatus.IN_PROGRESS.value).count()
            if vehicle.status == VehicleStatus.MAINTENANCE.value and not busy:
                vehicle.status = VehicleStatus.AVAILABLE.value
        session.flush()


class MileageObserver(EventObserver):
    """Оновлює одометр автомобіля після завершення поїздки."""

    def handle(self, event: DomainEvent, session: Session) -> None:
        vehicle = session.get(Vehicle, event.payload["vehicle_id"])
        end = event.payload.get("end_mileage")
        if vehicle and end and end > vehicle.mileage:
            vehicle.mileage = end
            session.flush()


class ServiceRecordObserver(EventObserver):
    """Після виконаного ТО оновлює дані останнього обслуговування / техогляду / технічний стан."""

    def handle(self, event: DomainEvent, session: Session) -> None:
        m = session.get(Maintenance, event.payload["id"])
        if m is None:
            return
        vehicle = m.vehicle
        if m.maintenance_type == MaintenanceType.SCHEDULED.value:
            vehicle.last_service_date = m.completed_date
            vehicle.last_service_mileage = m.mileage_at_service or vehicle.mileage
        elif m.maintenance_type == MaintenanceType.INSPECTION.value:
            months = SettingsService(session).get("inspection_validity_months")
            vehicle.inspection_expiry = add_months(m.completed_date or date.today(), months)
        if m.mileage_at_service and m.mileage_at_service > vehicle.mileage:
            vehicle.mileage = m.mileage_at_service
        if event.payload.get("new_condition"):
            vehicle.condition = event.payload["new_condition"]
        session.flush()


class MaintenanceExpenseObserver(EventObserver):
    """Автоматично створює витрату (через ExpenseFactory) для виконаного ТО з вартістю."""

    def __init__(self, bus: EventBus) -> None:
        self.bus = bus

    def handle(self, event: DomainEvent, session: Session) -> None:
        from app.services.expenses import ExpenseService  # уникнення циклічного імпорту

        m = session.get(Maintenance, event.payload["id"])
        if m is None or not m.cost or session.query(Expense).filter(Expense.maintenance_id == m.id).count():
            return
        category = ExpenseCategory.REPAIR if m.maintenance_type == MaintenanceType.REPAIR.value else ExpenseCategory.MAINTENANCE
        ExpenseService(session, self.bus).add_from_dict({
            "vehicle_id": m.vehicle_id, "category": category.value, "amount": m.cost,
            "expense_date": m.completed_date or date.today(), "maintenance_id": m.id,
            "provider": m.service_provider, "odometer": m.mileage_at_service,
            "description": f"{MaintenanceType(m.maintenance_type).label}: {m.description or 'роботи'}",
        })


class InsurancePolicyObserver(EventObserver):
    """Оплачений страховий поліс продовжує дату дії страховки автомобіля."""

    def handle(self, event: DomainEvent, session: Session) -> None:
        if event.payload.get("category") != ExpenseCategory.INSURANCE.value:
            return
        expense = session.get(Expense, event.payload["id"])
        vehicle = session.get(Vehicle, event.payload["vehicle_id"])
        if expense and vehicle and expense.valid_until and (
                vehicle.insurance_expiry is None or expense.valid_until > vehicle.insurance_expiry):
            vehicle.insurance_expiry = expense.valid_until
            session.flush()


class NotificationRefreshObserver(EventObserver):
    """На будь-яку зміну даних перераховує сповіщення."""

    def __init__(self, engine: NotificationEngine) -> None:
        self.engine = engine

    def handle(self, event: DomainEvent, session: Session) -> None:
        self.engine.refresh(session)


def register_observers(bus: EventBus | None = None) -> EventBus:
    bus = bus or EventBus()
    bus.clear()
    status, mileage = VehicleStatusObserver(), MileageObserver()
    for name in (Events.TRIP_STARTED, Events.TRIP_COMPLETED, Events.TRIP_CANCELLED,
                 Events.MAINTENANCE_STARTED, Events.MAINTENANCE_COMPLETED, Events.MAINTENANCE_CANCELLED):
        bus.subscribe(name, status)
    bus.subscribe(Events.TRIP_COMPLETED, mileage)
    bus.subscribe(Events.MAINTENANCE_COMPLETED, ServiceRecordObserver())
    bus.subscribe(Events.MAINTENANCE_COMPLETED, MaintenanceExpenseObserver(bus))
    bus.subscribe(Events.EXPENSE_CREATED, InsurancePolicyObserver())
    bus.subscribe(ANY_EVENT, NotificationRefreshObserver(NotificationEngine()))
    return bus
