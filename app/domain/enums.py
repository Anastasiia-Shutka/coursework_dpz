"""Перелічувані типи предметної області (значення зберігаються в БД як рядки)."""
from __future__ import annotations

from enum import Enum


class LabeledEnum(str, Enum):
    """Enum з українською назвою для UI."""

    def __new__(cls, value: str, label: str):  # noqa: ANN204
        obj = str.__new__(cls, value)
        obj._value_ = value
        obj.label = label
        return obj

    @classmethod
    def options(cls) -> list[dict[str, str]]:
        return [{"value": m.value, "label": m.label} for m in cls]


class VehicleType(LabeledEnum):
    CAR = ("car", "Легковий")
    VAN = ("van", "Фургон")
    TRUCK = ("truck", "Вантажний")
    PICKUP = ("pickup", "Пікап")
    BUS = ("bus", "Автобус")


class FuelType(LabeledEnum):
    PETROL = ("petrol", "Бензин")
    DIESEL = ("diesel", "Дизель")
    LPG = ("lpg", "Газ (LPG)")
    HYBRID = ("hybrid", "Гібрид")
    ELECTRIC = ("electric", "Електро")


class VehicleCondition(LabeledEnum):
    EXCELLENT = ("excellent", "Відмінний")
    GOOD = ("good", "Добрий")
    FAIR = ("fair", "Задовільний")
    NEEDS_REPAIR = ("needs_repair", "Потребує ремонту")
    OUT_OF_SERVICE = ("out_of_service", "Несправний")


class VehicleStatus(LabeledEnum):
    AVAILABLE = ("available", "Вільний")
    ON_TRIP = ("on_trip", "У рейсі")
    MAINTENANCE = ("maintenance", "На ТО / ремонті")
    DECOMMISSIONED = ("decommissioned", "Списаний")


class DriverStatus(LabeledEnum):
    ACTIVE = ("active", "Працює")
    ON_LEAVE = ("on_leave", "Відпустка / лікарняний")
    DISMISSED = ("dismissed", "Звільнений")


class TripStatus(LabeledEnum):
    PLANNED = ("planned", "Заплановано")
    IN_PROGRESS = ("in_progress", "У дорозі")
    COMPLETED = ("completed", "Завершено")
    CANCELLED = ("cancelled", "Скасовано")


class MaintenanceType(LabeledEnum):
    SCHEDULED = ("scheduled", "Планове ТО")
    REPAIR = ("repair", "Ремонт")
    TIRES = ("tires", "Шиномонтаж")
    INSPECTION = ("inspection", "Техогляд")
    DIAGNOSTICS = ("diagnostics", "Діагностика")


class MaintenanceStatus(LabeledEnum):
    PLANNED = ("planned", "Заплановано")
    IN_PROGRESS = ("in_progress", "Виконується")
    COMPLETED = ("completed", "Виконано")
    CANCELLED = ("cancelled", "Скасовано")


class ExpenseCategory(LabeledEnum):
    FUEL = ("fuel", "Паливо")
    MAINTENANCE = ("maintenance", "Обслуговування")
    REPAIR = ("repair", "Ремонт")
    INSURANCE = ("insurance", "Страхування")
    OTHER = ("other", "Інше")


class Severity(LabeledEnum):
    INFO = ("info", "Інформація")
    WARNING = ("warning", "Попередження")
    CRITICAL = ("critical", "Критично")


class NotificationKind(LabeledEnum):
    MAINTENANCE_DUE = ("maintenance_due", "Потрібне ТО")
    MAINTENANCE_SCHEDULED = ("maintenance_scheduled", "Заплановане ТО")
    INSURANCE = ("insurance", "Страховка")
    INSPECTION = ("inspection", "Техогляд")
    LICENSE = ("license", "Посвідчення водія")
    MEDICAL = ("medical", "Медогляд")


ALL_ENUMS: dict[str, type[LabeledEnum]] = {
    "vehicle_type": VehicleType,
    "fuel_type": FuelType,
    "vehicle_condition": VehicleCondition,
    "vehicle_status": VehicleStatus,
    "driver_status": DriverStatus,
    "trip_status": TripStatus,
    "maintenance_type": MaintenanceType,
    "maintenance_status": MaintenanceStatus,
    "expense_category": ExpenseCategory,
    "severity": Severity,
    "notification_kind": NotificationKind,
}
