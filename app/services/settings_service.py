"""Налаштування системи, що редагуються в адмін-панелі (зберігаються в таблиці app_settings)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError
from app.core.events import DomainEvent, EventBus, Events
from app.domain.models import AppSetting


@dataclass(frozen=True)
class SettingDef:
    key: str
    label: str
    type: type
    default: Any
    group: str
    min: float | None = None
    hint: str | None = None


SETTING_DEFS: list[SettingDef] = [
    SettingDef("company_name", "Назва підприємства", str, "ТОВ «Галтранс Логістик»", "Загальні"),
    SettingDef("currency", "Валюта", str, "грн", "Загальні"),
    SettingDef("default_fuel_price", "Ціна пального за замовчуванням, за л", float, 56.5, "Загальні", 0),
    SettingDef("service_interval_km", "Інтервал планового ТО, км", int, 10000, "Технічне обслуговування", 500),
    SettingDef("service_interval_days", "Інтервал планового ТО, днів", int, 365, "Технічне обслуговування", 30),
    SettingDef("service_warning_km", "Попереджати про ТО за, км", int, 1000, "Технічне обслуговування", 0),
    SettingDef("maintenance_reminder_days", "Нагадувати про заплановане ТО за, днів", int, 7, "Технічне обслуговування", 0),
    SettingDef("inspection_validity_months", "Термін дії техогляду, місяців", int, 12, "Технічне обслуговування", 1),
    SettingDef("insurance_warning_days", "Попереджати про страховку за, днів", int, 30, "Сповіщення", 0),
    SettingDef("inspection_warning_days", "Попереджати про техогляд за, днів", int, 30, "Сповіщення", 0),
    SettingDef("license_warning_days", "Попереджати про посвідчення водія за, днів", int, 45, "Сповіщення", 0),
    SettingDef("medical_warning_days", "Попереджати про медогляд за, днів", int, 14, "Сповіщення", 0),
]
_DEFS = {d.key: d for d in SETTING_DEFS}


class SettingsService:
    def __init__(self, session: Session, bus: EventBus | None = None) -> None:
        self.session = session
        self.bus = bus or EventBus()

    def get_all(self) -> dict[str, Any]:
        stored = {s.key: s.value for s in self.session.query(AppSetting).all()}
        result: dict[str, Any] = {}
        for d in SETTING_DEFS:
            result[d.key] = d.type(json.loads(stored[d.key])) if d.key in stored else d.default
        return result

    def get(self, key: str) -> Any:
        return self.get_all()[key]

    def describe(self) -> list[dict[str, Any]]:
        values = self.get_all()
        return [{"key": d.key, "label": d.label, "type": d.type.__name__, "group": d.group,
                 "value": values[d.key], "default": d.default, "min": d.min, "hint": d.hint} for d in SETTING_DEFS]

    def update(self, values: dict[str, Any]) -> dict[str, Any]:
        for key, raw in values.items():
            d = _DEFS.get(key)
            if d is None:
                raise BusinessRuleError(f"Невідоме налаштування: {key}")
            try:
                value = d.type(raw)
            except (TypeError, ValueError) as exc:
                raise BusinessRuleError(f"Некоректне значення для «{d.label}»") from exc
            if d.min is not None and value < d.min:
                raise BusinessRuleError(f"«{d.label}» не може бути меншим за {d.min}")
            setting = self.session.get(AppSetting, key) or AppSetting(key=key)
            setting.value = json.dumps(value)
            self.session.add(setting)
        self.session.flush()
        self.bus.publish(DomainEvent(Events.SETTINGS_CHANGED, {"keys": list(values)}), self.session)
        self.session.commit()
        return self.get_all()
