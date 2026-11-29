"""ORM-моделі (сутності предметної області)."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.domain.enums import (
    DriverStatus,
    MaintenanceStatus,
    TripStatus,
    VehicleCondition,
    VehicleStatus,
)


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class Vehicle(TimestampMixin, Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(primary_key=True)
    brand: Mapped[str] = mapped_column(String(60))
    model: Mapped[str] = mapped_column(String(60))
    year: Mapped[int] = mapped_column(Integer)
    vin: Mapped[str] = mapped_column(String(17), unique=True, index=True)
    plate_number: Mapped[str] = mapped_column(String(15), unique=True)
    vehicle_type: Mapped[str] = mapped_column(String(20), default="car")
    fuel_type: Mapped[str] = mapped_column(String(20), default="diesel")
    color: Mapped[str | None] = mapped_column(String(30), nullable=True)
    mileage: Mapped[int] = mapped_column(Integer, default=0)
    fuel_consumption: Mapped[float | None] = mapped_column(Float, nullable=True)  # л/100 км
    condition: Mapped[str] = mapped_column(String(20), default=VehicleCondition.GOOD.value)
    status: Mapped[str] = mapped_column(String(20), default=VehicleStatus.AVAILABLE.value)
    insurance_expiry: Mapped[date | None] = mapped_column(Date, nullable=True)
    inspection_expiry: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_service_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_service_mileage: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    trips: Mapped[list[Trip]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")
    maintenances: Mapped[list[Maintenance]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")
    expenses: Mapped[list[Expense]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")

    @property
    def display_name(self) -> str:
        return f"{self.brand} {self.model} ({self.plate_number})"

    @property
    def km_since_service(self) -> int:
        return max(0, self.mileage - (self.last_service_mileage or 0))


class Driver(TimestampMixin, Base):
    __tablename__ = "drivers"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    email: Mapped[str | None] = mapped_column(String(120), nullable=True)
    license_number: Mapped[str] = mapped_column(String(30), unique=True)
    license_categories: Mapped[str] = mapped_column(String(30), default="B")
    license_expiry: Mapped[date] = mapped_column(Date)
    driving_since: Mapped[date] = mapped_column(Date)
    medical_check_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    medical_valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default=DriverStatus.ACTIVE.value)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    trips: Mapped[list[Trip]] = relationship(back_populates="driver", cascade="all, delete-orphan")

    @property
    def experience_years(self) -> int:
        today = date.today()
        years = today.year - self.driving_since.year
        if (today.month, today.day) < (self.driving_since.month, self.driving_since.day):
            years -= 1
        return max(0, years)


class Trip(TimestampMixin, Base):
    __tablename__ = "trips"

    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    driver_id: Mapped[int] = mapped_column(ForeignKey("drivers.id", ondelete="CASCADE"), index=True)
    departure_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    return_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    route_from: Mapped[str] = mapped_column(String(120))
    route_to: Mapped[str] = mapped_column(String(120))
    purpose: Mapped[str | None] = mapped_column(String(200), nullable=True)
    start_mileage: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_mileage: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default=TripStatus.PLANNED.value)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    vehicle: Mapped[Vehicle] = relationship(back_populates="trips")
    driver: Mapped[Driver] = relationship(back_populates="trips")

    @property
    def distance(self) -> int | None:
        if self.start_mileage is None or self.end_mileage is None:
            return None
        return max(0, self.end_mileage - self.start_mileage)

    @property
    def route(self) -> str:
        return f"{self.route_from} → {self.route_to}"

    @property
    def vehicle_name(self) -> str:
        return self.vehicle.display_name if self.vehicle else "—"

    @property
    def driver_name(self) -> str:
        return self.driver.full_name if self.driver else "—"


class Maintenance(TimestampMixin, Base):
    __tablename__ = "maintenances"

    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    maintenance_type: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default=MaintenanceStatus.PLANNED.value)
    scheduled_date: Mapped[date] = mapped_column(Date, index=True)
    completed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    mileage_at_service: Mapped[int | None] = mapped_column(Integer, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    service_provider: Mapped[str | None] = mapped_column(String(120), nullable=True)
    cost: Mapped[float] = mapped_column(Float, default=0.0)

    vehicle: Mapped[Vehicle] = relationship(back_populates="maintenances")

    @property
    def vehicle_name(self) -> str:
        return self.vehicle.display_name if self.vehicle else "—"


class Expense(TimestampMixin, Base):
    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    category: Mapped[str] = mapped_column(String(20), index=True)
    amount: Mapped[float] = mapped_column(Float)
    expense_date: Mapped[date] = mapped_column(Date, index=True)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    provider: Mapped[str | None] = mapped_column(String(120), nullable=True)
    # паливо
    liters: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_per_liter: Mapped[float | None] = mapped_column(Float, nullable=True)
    odometer: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # страхування
    policy_number: Mapped[str | None] = mapped_column(String(60), nullable=True)
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    # зв'язки
    maintenance_id: Mapped[int | None] = mapped_column(ForeignKey("maintenances.id", ondelete="SET NULL"), nullable=True)
    trip_id: Mapped[int | None] = mapped_column(ForeignKey("trips.id", ondelete="SET NULL"), nullable=True)

    vehicle: Mapped[Vehicle] = relationship(back_populates="expenses")

    @property
    def vehicle_name(self) -> str:
        return self.vehicle.display_name if self.vehicle else "—"


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    dedup_key: Mapped[str] = mapped_column(String(120), unique=True)
    kind: Mapped[str] = mapped_column(String(30))
    severity: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    entity_type: Mapped[str] = mapped_column(String(20))
    entity_id: Mapped[int] = mapped_column(Integer)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[str] = mapped_column(Text)
