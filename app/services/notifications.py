"""Сповіщення про необхідність ТО, страховки, техогляду, посвідчень і медоглядів.

GoF Strategy: кожне правило (`NotificationRule`) — окрема стратегія перевірки.
`NotificationEngine` (контекст) виконує набір стратегій і синхронізує результат з БД.
Додати нове правило = написати новий клас і передати його в рушій (OCP, DIP).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.domain.enums import DriverStatus, MaintenanceStatus, NotificationKind, Severity, VehicleStatus
from app.domain.models import Driver, Maintenance, Notification, Vehicle
from app.repositories import NotificationRepository
from app.services.settings_service import SettingsService


@dataclass
class NotificationDraft:
    kind: NotificationKind
    severity: Severity
    title: str
    message: str
    entity_type: str
    entity_id: int
    due_date: date | None = None

    @property
    def dedup_key(self) -> str:
        return f"{self.kind.value}:{self.entity_type}:{self.entity_id}"


def _days_word(n: int) -> str:
    n = abs(n)
    if n % 10 == 1 and n % 100 != 11:
        return "день"
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return "дні"
    return "днів"


def _expiry_draft(kind: NotificationKind, entity_type: str, entity_id: int, subject: str, what: str,
                  expiry: date | None, warn_days: int, today: date) -> NotificationDraft | None:
    """Спільна логіка для «термін дії спливає / сплив / відсутній»."""
    if expiry is None:
        return NotificationDraft(kind, Severity.WARNING, f"{what}: немає даних — {subject}",
                                 f"Для «{subject}» не зазначено дату дії ({what.lower()}).", entity_type, entity_id)
    left = (expiry - today).days
    if left < 0:
        return NotificationDraft(kind, Severity.CRITICAL, f"{what} прострочено — {subject}",
                                 f"Термін дії сплив {expiry:%d.%m.%Y} ({-left} {_days_word(left)} тому).",
                                 entity_type, entity_id, expiry)
    if left <= warn_days:
        severity = Severity.CRITICAL if left <= max(3, warn_days // 4) else Severity.WARNING
        return NotificationDraft(kind, severity, f"{what} спливає — {subject}",
                                 f"Діє до {expiry:%d.%m.%Y}, залишилось {left} {_days_word(left)}.",
                                 entity_type, entity_id, expiry)
    return None


class NotificationRule(ABC):
    @abstractmethod
    def evaluate(self, session: Session, settings: dict[str, Any], today: date) -> list[NotificationDraft]: ...


def _active_vehicles(session: Session) -> list[Vehicle]:
    return session.query(Vehicle).filter(Vehicle.status != VehicleStatus.DECOMMISSIONED.value).all()


def _active_drivers(session: Session) -> list[Driver]:
    return session.query(Driver).filter(Driver.status != DriverStatus.DISMISSED.value).all()


class MaintenanceDueRule(NotificationRule):
    """ТО за пробігом або за часом від останнього обслуговування."""

    def evaluate(self, session: Session, settings: dict[str, Any], today: date) -> list[NotificationDraft]:
        interval_km, warn_km = settings["service_interval_km"], settings["service_warning_km"]
        interval_days = settings["service_interval_days"]
        planned = {m.vehicle_id for m in session.query(Maintenance).filter(
            Maintenance.status.in_((MaintenanceStatus.PLANNED.value, MaintenanceStatus.IN_PROGRESS.value)))}
        drafts = []
        for v in _active_vehicles(session):
            km_left = interval_km - v.km_since_service
            due_by_date = v.last_service_date + timedelta(days=interval_days) if v.last_service_date else None
            days_left = (due_by_date - today).days if due_by_date else None
            reasons, severity = [], None
            if km_left <= 0:
                reasons.append(f"перевищено інтервал на {-km_left:,} км".replace(",", " "))
                severity = Severity.CRITICAL
            elif km_left <= warn_km:
                reasons.append(f"до ТО залишилось {km_left:,} км".replace(",", " "))
                severity = Severity.WARNING
            if days_left is not None and days_left <= 0:
                reasons.append(f"минуло понад {interval_days} днів від останнього ТО")
                severity = Severity.CRITICAL
            elif days_left is not None and days_left <= 14:
                reasons.append(f"за датою ТО через {days_left} {_days_word(days_left)}")
                severity = severity or Severity.WARNING
            if severity is None:
                continue
            if v.id in planned and severity == Severity.WARNING:
                severity = Severity.INFO
            suffix = " ТО вже заплановано." if v.id in planned else " Заплануйте обслуговування."
            drafts.append(NotificationDraft(NotificationKind.MAINTENANCE_DUE, severity,
                                            f"Потрібне ТО — {v.display_name}",
                                            f"Пробіг {v.mileage:,} км: ".replace(",", " ") + "; ".join(reasons) + "." + suffix,
                                            "vehicle", v.id, due_by_date))
        return drafts


class ScheduledMaintenanceRule(NotificationRule):
    """Нагадування про найближче / прострочене заплановане ТО."""

    def evaluate(self, session: Session, settings: dict[str, Any], today: date) -> list[NotificationDraft]:
        remind = settings["maintenance_reminder_days"]
        drafts = []
        for m in session.query(Maintenance).filter(Maintenance.status == MaintenanceStatus.PLANNED.value):
            left = (m.scheduled_date - today).days
            if left > remind:
                continue
            if left < 0:
                severity, text = Severity.CRITICAL, f"прострочено на {-left} {_days_word(left)}"
            elif left == 0:
                severity, text = Severity.WARNING, "сьогодні"
            else:
                severity, text = Severity.INFO, f"через {left} {_days_word(left)}"
            drafts.append(NotificationDraft(NotificationKind.MAINTENANCE_SCHEDULED, severity,
                                            f"Заплановане обслуговування — {m.vehicle.display_name}",
                                            f"{m.description or 'ТО'} {m.scheduled_date:%d.%m.%Y} ({text}).",
                                            "maintenance", m.id, m.scheduled_date))
        return drafts


class InsuranceExpiryRule(NotificationRule):
    def evaluate(self, session: Session, settings: dict[str, Any], today: date) -> list[NotificationDraft]:
        return [d for v in _active_vehicles(session) if (d := _expiry_draft(
            NotificationKind.INSURANCE, "vehicle", v.id, v.display_name, "Страховка",
            v.insurance_expiry, settings["insurance_warning_days"], today))]


class InspectionExpiryRule(NotificationRule):
    def evaluate(self, session: Session, settings: dict[str, Any], today: date) -> list[NotificationDraft]:
        return [d for v in _active_vehicles(session) if (d := _expiry_draft(
            NotificationKind.INSPECTION, "vehicle", v.id, v.display_name, "Техогляд",
            v.inspection_expiry, settings["inspection_warning_days"], today))]


class DriverLicenseRule(NotificationRule):
    def evaluate(self, session: Session, settings: dict[str, Any], today: date) -> list[NotificationDraft]:
        return [d for drv in _active_drivers(session) if (d := _expiry_draft(
            NotificationKind.LICENSE, "driver", drv.id, drv.full_name, "Посвідчення водія",
            drv.license_expiry, settings["license_warning_days"], today))]


class MedicalCheckRule(NotificationRule):
    def evaluate(self, session: Session, settings: dict[str, Any], today: date) -> list[NotificationDraft]:
        return [d for drv in _active_drivers(session) if (d := _expiry_draft(
            NotificationKind.MEDICAL, "driver", drv.id, drv.full_name, "Медогляд",
            drv.medical_valid_until, settings["medical_warning_days"], today))]


DEFAULT_RULES: tuple[type[NotificationRule], ...] = (
    MaintenanceDueRule, ScheduledMaintenanceRule, InsuranceExpiryRule,
    InspectionExpiryRule, DriverLicenseRule, MedicalCheckRule,
)


class NotificationEngine:
    """Контекст стратегій: збирає чернетки від усіх правил і синхронізує таблицю сповіщень."""

    def __init__(self, rules: list[NotificationRule] | None = None) -> None:
        self.rules = rules if rules is not None else [r() for r in DEFAULT_RULES]

    def refresh(self, session: Session, today: date | None = None) -> int:
        today = today or date.today()
        settings = SettingsService(session).get_all()
        drafts = {d.dedup_key: d for rule in self.rules for d in rule.evaluate(session, settings, today)}
        existing = {n.dedup_key: n for n in session.query(Notification).all()}
        for key, n in existing.items():
            if key not in drafts:
                session.delete(n)  # проблему усунуто — сповіщення знімається
        for key, d in drafts.items():
            n = existing.get(key)
            if n is None:
                session.add(Notification(dedup_key=key, kind=d.kind.value, severity=d.severity.value, title=d.title,
                                         message=d.message, entity_type=d.entity_type, entity_id=d.entity_id,
                                         due_date=d.due_date))
                continue
            if n.severity != d.severity.value:
                n.is_read = False  # ситуація змінилась — показати знову
            n.severity, n.title, n.message, n.due_date = d.severity.value, d.title, d.message, d.due_date
            n.updated_at = datetime.now()
        session.flush()
        return len(drafts)


SEVERITY_ORDER = {Severity.CRITICAL.value: 0, Severity.WARNING.value: 1, Severity.INFO.value: 2}


class NotificationService:
    def __init__(self, session: Session, engine: NotificationEngine | None = None) -> None:
        self.session = session
        self.engine = engine or NotificationEngine()
        self.repo = NotificationRepository(session)

    def refresh(self) -> int:
        count = self.engine.refresh(self.session)
        self.session.commit()
        return count

    def list(self, unread_only: bool = False, severity: str | None = None) -> list[Notification]:
        criteria = []
        if unread_only:
            criteria.append(Notification.is_read.is_(False))
        if severity:
            criteria.append(Notification.severity == severity)
        items = self.repo.list(*criteria)
        return sorted(items, key=lambda n: (n.is_read, SEVERITY_ORDER.get(n.severity, 9), n.due_date or date.max))

    def summary(self) -> dict[str, int]:
        items = self.repo.list(Notification.is_read.is_(False))
        result = {s.value: 0 for s in Severity}
        for n in items:
            result[n.severity] = result.get(n.severity, 0) + 1
        result["total"] = len(items)
        return result

    def mark(self, notification_id: int, is_read: bool) -> Notification:
        n = self.repo.get(notification_id)
        if n is None:
            raise NotFoundError("Сповіщення не знайдено")
        n.is_read = is_read
        self.session.commit()
        return n

    def mark_all_read(self) -> int:
        items = self.repo.list(Notification.is_read.is_(False))
        for n in items:
            n.is_read = True
        self.session.commit()
        return len(items)
