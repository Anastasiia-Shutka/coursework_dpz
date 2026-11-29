"""Шар доступу до даних (патерн Repository). Сервіси працюють з репозиторіями, а не з SQL."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Generic, TypeVar

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.domain.enums import MaintenanceStatus, TripStatus
from app.domain.models import Base, Driver, Expense, Maintenance, Notification, Trip, Vehicle

M = TypeVar("M", bound=Base)


class Repository(Generic[M]):
    model: type[M]

    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, entity_id: Any) -> M | None:
        return self.session.get(self.model, entity_id)

    def list(self, *criteria: Any, order_by: Any = None, limit: int | None = None) -> list[M]:
        stmt = select(self.model).where(*criteria)
        if order_by is not None:
            stmt = stmt.order_by(*(order_by if isinstance(order_by, (list, tuple)) else [order_by]))
        if limit:
            stmt = stmt.limit(limit)
        return list(self.session.scalars(stmt))

    def first(self, *criteria: Any) -> M | None:
        return self.session.scalars(select(self.model).where(*criteria).limit(1)).first()

    def exists(self, *criteria: Any) -> bool:
        return self.first(*criteria) is not None

    def count(self, *criteria: Any) -> int:
        return int(self.session.scalar(select(func.count()).select_from(self.model).where(*criteria)) or 0)

    def add(self, obj: M) -> M:
        self.session.add(obj)
        self.session.flush()
        return obj

    def delete(self, obj: M) -> None:
        self.session.delete(obj)
        self.session.flush()


class VehicleRepository(Repository[Vehicle]):
    model = Vehicle

    def search(self, q: str | None = None, status: str | None = None, condition: str | None = None) -> list[Vehicle]:
        criteria = []
        if q:
            like = f"%{q}%"
            criteria.append(or_(Vehicle.brand.ilike(like), Vehicle.model.ilike(like),
                                Vehicle.vin.ilike(like), Vehicle.plate_number.ilike(like)))
        if status:
            criteria.append(Vehicle.status == status)
        if condition:
            criteria.append(Vehicle.condition == condition)
        return self.list(*criteria, order_by=[Vehicle.brand, Vehicle.model])


class DriverRepository(Repository[Driver]):
    model = Driver

    def search(self, q: str | None = None, status: str | None = None) -> list[Driver]:
        criteria = []
        if q:
            like = f"%{q}%"
            criteria.append(or_(Driver.full_name.ilike(like), Driver.license_number.ilike(like), Driver.phone.ilike(like)))
        if status:
            criteria.append(Driver.status == status)
        return self.list(*criteria, order_by=Driver.full_name)


ACTIVE_TRIP_STATUSES = (TripStatus.PLANNED.value, TripStatus.IN_PROGRESS.value)


class TripRepository(Repository[Trip]):
    model = Trip

    def search(self, status: str | None = None, vehicle_id: int | None = None, driver_id: int | None = None,
               date_from: date | None = None, date_to: date | None = None) -> list[Trip]:
        criteria = []
        if status:
            criteria.append(Trip.status == status)
        if vehicle_id:
            criteria.append(Trip.vehicle_id == vehicle_id)
        if driver_id:
            criteria.append(Trip.driver_id == driver_id)
        if date_from:
            criteria.append(Trip.departure_at >= datetime.combine(date_from, datetime.min.time()))
        if date_to:
            criteria.append(Trip.departure_at <= datetime.combine(date_to, datetime.max.time()))
        return self.list(*criteria, order_by=Trip.departure_at.desc())

    def active_for(self, *, vehicle_id: int | None = None, driver_id: int | None = None,
                   exclude_id: int | None = None) -> list[Trip]:
        criteria = [Trip.status.in_(ACTIVE_TRIP_STATUSES)]
        if vehicle_id:
            criteria.append(Trip.vehicle_id == vehicle_id)
        if driver_id:
            criteria.append(Trip.driver_id == driver_id)
        if exclude_id:
            criteria.append(Trip.id != exclude_id)
        return self.list(*criteria)

    def overlapping_period(self, start: datetime, end: datetime) -> list[Trip]:
        """Поїздки (у дорозі / завершені), що перетинають період."""
        return self.list(
            Trip.status.in_((TripStatus.IN_PROGRESS.value, TripStatus.COMPLETED.value)),
            Trip.departure_at <= end,
            or_(Trip.return_at.is_(None), Trip.return_at >= start),
        )

    def in_period(self, start: datetime, end: datetime) -> list[Trip]:
        return self.list(Trip.departure_at >= start, Trip.departure_at <= end, order_by=Trip.departure_at)


class MaintenanceRepository(Repository[Maintenance]):
    model = Maintenance

    def search(self, status: str | None = None, vehicle_id: int | None = None, maintenance_type: str | None = None) -> list[Maintenance]:
        criteria = []
        if status:
            criteria.append(Maintenance.status == status)
        if vehicle_id:
            criteria.append(Maintenance.vehicle_id == vehicle_id)
        if maintenance_type:
            criteria.append(Maintenance.maintenance_type == maintenance_type)
        return self.list(*criteria, order_by=Maintenance.scheduled_date.desc())

    def upcoming(self) -> list[Maintenance]:
        return self.list(Maintenance.status.in_((MaintenanceStatus.PLANNED.value, MaintenanceStatus.IN_PROGRESS.value)),
                         order_by=Maintenance.scheduled_date)


class ExpenseRepository(Repository[Expense]):
    model = Expense

    def search(self, category: str | None = None, vehicle_id: int | None = None,
               date_from: date | None = None, date_to: date | None = None) -> list[Expense]:
        criteria = []
        if category:
            criteria.append(Expense.category == category)
        if vehicle_id:
            criteria.append(Expense.vehicle_id == vehicle_id)
        if date_from:
            criteria.append(Expense.expense_date >= date_from)
        if date_to:
            criteria.append(Expense.expense_date <= date_to)
        return self.list(*criteria, order_by=[Expense.expense_date.desc(), Expense.id.desc()])


class NotificationRepository(Repository[Notification]):
    model = Notification
