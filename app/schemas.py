"""DTO-схеми (Pydantic) для REST API: вхідні (Create/Update) та вихідні (Out)."""
from __future__ import annotations

import re
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.enums import (
    DriverStatus,
    ExpenseCategory,
    FuelType,
    MaintenanceStatus,
    MaintenanceType,
    TripStatus,
    VehicleCondition,
    VehicleStatus,
    VehicleType,
)

VIN_RE = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")


class InSchema(BaseModel):
    model_config = ConfigDict(use_enum_values=True, str_strip_whitespace=True)


class OutSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Vehicles ----------
class VehicleBase(InSchema):
    brand: str = Field(min_length=1, max_length=60)
    model: str = Field(min_length=1, max_length=60)
    year: int = Field(ge=1980, le=date.today().year + 1)
    vin: str
    plate_number: str = Field(min_length=2, max_length=15)
    vehicle_type: VehicleType = VehicleType.CAR
    fuel_type: FuelType = FuelType.DIESEL
    color: str | None = None
    mileage: int = Field(0, ge=0)
    fuel_consumption: float | None = Field(None, ge=0, le=100)
    condition: VehicleCondition = VehicleCondition.GOOD
    status: VehicleStatus = VehicleStatus.AVAILABLE
    insurance_expiry: date | None = None
    inspection_expiry: date | None = None
    last_service_date: date | None = None
    last_service_mileage: int = Field(0, ge=0)
    notes: str | None = None

    @field_validator("vin")
    @classmethod
    def _vin(cls, v: str) -> str:
        v = v.strip().upper()
        if not VIN_RE.match(v):
            raise ValueError("VIN має містити 17 символів (латинські літери без I, O, Q та цифри)")
        return v

    @field_validator("plate_number")
    @classmethod
    def _plate(cls, v: str) -> str:
        return v.strip().upper()


class VehicleCreate(VehicleBase):
    pass


class VehicleUpdate(InSchema):
    brand: str | None = None
    model: str | None = None
    year: int | None = Field(None, ge=1980, le=date.today().year + 1)
    vin: str | None = None
    plate_number: str | None = None
    vehicle_type: VehicleType | None = None
    fuel_type: FuelType | None = None
    color: str | None = None
    mileage: int | None = Field(None, ge=0)
    fuel_consumption: float | None = Field(None, ge=0, le=100)
    condition: VehicleCondition | None = None
    status: VehicleStatus | None = None
    insurance_expiry: date | None = None
    inspection_expiry: date | None = None
    last_service_date: date | None = None
    last_service_mileage: int | None = Field(None, ge=0)
    notes: str | None = None

    @field_validator("vin")
    @classmethod
    def _vin(cls, v: str | None) -> str | None:
        return None if v is None else VehicleBase._vin(v)

    @field_validator("plate_number")
    @classmethod
    def _plate(cls, v: str | None) -> str | None:
        return None if v is None else v.strip().upper()


class VehicleOut(OutSchema):
    id: int
    brand: str
    model: str
    year: int
    vin: str
    plate_number: str
    vehicle_type: str
    fuel_type: str
    color: str | None
    mileage: int
    fuel_consumption: float | None
    condition: str
    status: str
    insurance_expiry: date | None
    inspection_expiry: date | None
    last_service_date: date | None
    last_service_mileage: int
    notes: str | None
    display_name: str
    km_since_service: int
    created_at: datetime


# ---------- Drivers ----------
class DriverBase(InSchema):
    full_name: str = Field(min_length=3, max_length=120)
    phone: str | None = None
    email: str | None = None
    license_number: str = Field(min_length=4, max_length=30)
    license_categories: str = "B"
    license_expiry: date
    driving_since: date
    medical_check_date: date | None = None
    medical_valid_until: date | None = None
    status: DriverStatus = DriverStatus.ACTIVE
    notes: str | None = None

    @field_validator("license_number", "license_categories")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.strip().upper()


class DriverCreate(DriverBase):
    pass


class DriverUpdate(InSchema):
    full_name: str | None = None
    phone: str | None = None
    email: str | None = None
    license_number: str | None = None
    license_categories: str | None = None
    license_expiry: date | None = None
    driving_since: date | None = None
    medical_check_date: date | None = None
    medical_valid_until: date | None = None
    status: DriverStatus | None = None
    notes: str | None = None


class DriverOut(OutSchema):
    id: int
    full_name: str
    phone: str | None
    email: str | None
    license_number: str
    license_categories: str
    license_expiry: date
    driving_since: date
    experience_years: int
    medical_check_date: date | None
    medical_valid_until: date | None
    status: str
    notes: str | None
    created_at: datetime


# ---------- Trips ----------
class TripCreate(InSchema):
    vehicle_id: int
    driver_id: int
    departure_at: datetime
    return_at: datetime | None = None
    route_from: str = Field(min_length=2, max_length=120)
    route_to: str = Field(min_length=2, max_length=120)
    purpose: str | None = None
    start_mileage: int | None = Field(None, ge=0)
    notes: str | None = None


class TripUpdate(InSchema):
    departure_at: datetime | None = None
    return_at: datetime | None = None
    route_from: str | None = None
    route_to: str | None = None
    purpose: str | None = None
    start_mileage: int | None = Field(None, ge=0)
    end_mileage: int | None = Field(None, ge=0)
    notes: str | None = None


class TripComplete(InSchema):
    end_mileage: int = Field(ge=0)
    return_at: datetime | None = None
    fuel_liters: float | None = Field(None, gt=0)
    fuel_price: float | None = Field(None, gt=0)
    notes: str | None = None


class TripOut(OutSchema):
    id: int
    vehicle_id: int
    driver_id: int
    vehicle_name: str
    driver_name: str
    departure_at: datetime
    return_at: datetime | None
    route_from: str
    route_to: str
    route: str
    purpose: str | None
    start_mileage: int | None
    end_mileage: int | None
    distance: int | None
    status: str
    notes: str | None


# ---------- Maintenance ----------
class MaintenanceCreate(InSchema):
    vehicle_id: int
    maintenance_type: MaintenanceType = MaintenanceType.SCHEDULED
    scheduled_date: date
    description: str | None = None
    service_provider: str | None = None
    cost: float = Field(0, ge=0)


class MaintenanceUpdate(InSchema):
    maintenance_type: MaintenanceType | None = None
    scheduled_date: date | None = None
    completed_date: date | None = None
    mileage_at_service: int | None = Field(None, ge=0)
    description: str | None = None
    service_provider: str | None = None
    cost: float | None = Field(None, ge=0)
    status: MaintenanceStatus | None = None


class MaintenanceComplete(InSchema):
    completed_date: date | None = None
    mileage_at_service: int | None = Field(None, ge=0)
    cost: float = Field(0, ge=0)
    description: str | None = None
    new_condition: VehicleCondition | None = None


class MaintenanceOut(OutSchema):
    id: int
    vehicle_id: int
    vehicle_name: str
    maintenance_type: str
    status: str
    scheduled_date: date
    completed_date: date | None
    mileage_at_service: int | None
    description: str | None
    service_provider: str | None
    cost: float


# ---------- Expenses ----------
class ExpenseCreate(InSchema):
    vehicle_id: int
    category: ExpenseCategory
    amount: float | None = Field(None, ge=0)
    expense_date: date = Field(default_factory=date.today)
    description: str | None = None
    provider: str | None = None
    liters: float | None = Field(None, gt=0)
    price_per_liter: float | None = Field(None, gt=0)
    odometer: int | None = Field(None, ge=0)
    policy_number: str | None = None
    valid_until: date | None = None
    maintenance_id: int | None = None
    trip_id: int | None = None


class ExpenseUpdate(InSchema):
    amount: float | None = Field(None, ge=0)
    expense_date: date | None = None
    description: str | None = None
    provider: str | None = None
    liters: float | None = Field(None, gt=0)
    price_per_liter: float | None = Field(None, gt=0)
    odometer: int | None = Field(None, ge=0)
    policy_number: str | None = None
    valid_until: date | None = None


class ExpenseOut(OutSchema):
    id: int
    vehicle_id: int
    vehicle_name: str
    category: str
    amount: float
    expense_date: date
    description: str | None
    provider: str | None
    liters: float | None
    price_per_liter: float | None
    odometer: int | None
    policy_number: str | None
    valid_until: date | None
    maintenance_id: int | None
    trip_id: int | None


# ---------- Notifications ----------
class NotificationOut(OutSchema):
    id: int
    kind: str
    severity: str
    title: str
    message: str
    entity_type: str
    entity_id: int
    due_date: date | None
    is_read: bool
    created_at: datetime
    updated_at: datetime


class NotificationPatch(InSchema):
    is_read: bool


# ---------- Auth ----------
class LoginRequest(InSchema):
    password: str


class TokenOut(BaseModel):
    token: str
    role: str = "admin"
