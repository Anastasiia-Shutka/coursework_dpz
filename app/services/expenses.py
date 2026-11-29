"""Облік витрат.

GoF Factory Method: `ExpenseCreator` оголошує фабричний метод `create()`, що будує
`Expense`; конкретні творці (паливо, ремонт, ТО, страхування, інше) мають власні
правила валідації та обчислення суми. `ExpenseFactory` повертає потрібного творця
за категорією — нову категорію можна додати без зміни існуючого коду (OCP).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, ClassVar

from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError, NotFoundError
from app.core.events import DomainEvent, EventBus, Events
from app.domain.enums import ExpenseCategory
from app.domain.models import Expense, Vehicle
from app.repositories import ExpenseRepository
from app.schemas import ExpenseCreate, ExpenseUpdate
from app.services.base import CrudService

_COMMON = ("vehicle_id", "category", "amount", "expense_date", "description", "provider",
           "maintenance_id", "trip_id", "odometer")


class ExpenseCreator(ABC):
    category: ClassVar[ExpenseCategory]
    extra_fields: ClassVar[tuple[str, ...]] = ()

    def create(self, data: dict[str, Any]) -> Expense:
        """Фабричний метод (шаблон): нормалізація → перевірка → побудова сутності."""
        values = {k: data.get(k) for k in (*_COMMON, *self.extra_fields)}
        values["category"] = self.category.value
        self.prepare(values)
        if values.get("amount") is None or values["amount"] <= 0:
            raise BusinessRuleError("Сума витрати має бути більшою за 0")
        values["amount"] = round(float(values["amount"]), 2)
        return Expense(**values)

    @abstractmethod
    def prepare(self, values: dict[str, Any]) -> None:
        """Специфічна для категорії підготовка/валідація."""


class FuelExpenseCreator(ExpenseCreator):
    category = ExpenseCategory.FUEL
    extra_fields = ("liters", "price_per_liter")

    def prepare(self, values: dict[str, Any]) -> None:
        liters, price, amount = values.get("liters"), values.get("price_per_liter"), values.get("amount")
        if liters and price and not amount:
            values["amount"] = liters * price
        elif liters and amount and not price:
            values["price_per_liter"] = round(amount / liters, 2)
        if not liters:
            raise BusinessRuleError("Для заправки вкажіть кількість літрів")
        values["description"] = values.get("description") or f"Заправка {liters:g} л"


class RepairExpenseCreator(ExpenseCreator):
    category = ExpenseCategory.REPAIR

    def prepare(self, values: dict[str, Any]) -> None:
        if not values.get("description"):
            raise BusinessRuleError("Для ремонту вкажіть опис робіт")


class MaintenanceExpenseCreator(ExpenseCreator):
    category = ExpenseCategory.MAINTENANCE

    def prepare(self, values: dict[str, Any]) -> None:
        values["description"] = values.get("description") or "Технічне обслуговування"


class InsuranceExpenseCreator(ExpenseCreator):
    category = ExpenseCategory.INSURANCE
    extra_fields = ("policy_number", "valid_until")

    def prepare(self, values: dict[str, Any]) -> None:
        if not values.get("policy_number") or not values.get("valid_until"):
            raise BusinessRuleError("Для страхування вкажіть номер полісу та дату закінчення дії")
        if values["valid_until"] <= values["expense_date"]:
            raise BusinessRuleError("Дата закінчення полісу має бути пізніше дати оплати")
        values["description"] = values.get("description") or f"Поліс {values['policy_number']}"


class OtherExpenseCreator(ExpenseCreator):
    category = ExpenseCategory.OTHER

    def prepare(self, values: dict[str, Any]) -> None:
        if not values.get("description"):
            raise BusinessRuleError("Вкажіть опис витрати")


class ExpenseFactory:
    _creators: ClassVar[dict[str, type[ExpenseCreator]]] = {}

    @classmethod
    def register(cls, creator: type[ExpenseCreator]) -> type[ExpenseCreator]:
        cls._creators[creator.category.value] = creator
        return creator

    @classmethod
    def creator_for(cls, category: str) -> ExpenseCreator:
        try:
            return cls._creators[category]()
        except KeyError as exc:
            raise BusinessRuleError(f"Невідома категорія витрат: {category}") from exc

    @classmethod
    def create(cls, data: dict[str, Any]) -> Expense:
        return cls.creator_for(data["category"]).create(data)


for _creator in (FuelExpenseCreator, RepairExpenseCreator, MaintenanceExpenseCreator,
                 InsuranceExpenseCreator, OtherExpenseCreator):
    ExpenseFactory.register(_creator)


class ExpenseService(CrudService[Expense]):
    repository_cls = ExpenseRepository
    entity_label = "Витрату"

    def __init__(self, session: Session, bus: EventBus | None = None) -> None:
        super().__init__(session, bus)

    def search(self, **filters: Any) -> list[Expense]:
        return self.repo.search(**filters)  # type: ignore[attr-defined]

    def create(self, data: ExpenseCreate) -> Expense:  # type: ignore[override]
        expense = self.add_from_dict(data.model_dump())
        self.session.commit()
        return expense

    def add_from_dict(self, values: dict[str, Any]) -> Expense:
        """Створює витрату в поточній транзакції (використовується й спостерігачами)."""
        if self.session.get(Vehicle, values["vehicle_id"]) is None:
            raise NotFoundError(f"Автомобіль #{values['vehicle_id']} не знайдено")
        expense = self.repo.add(ExpenseFactory.create(values))
        self.bus.publish(DomainEvent(Events.EXPENSE_CREATED, {"id": expense.id, "category": expense.category,
                                                              "vehicle_id": expense.vehicle_id}), self.session)
        return expense

    def update(self, entity_id: int, data: ExpenseUpdate) -> Expense:  # type: ignore[override]
        expense = self.get(entity_id)
        values = data.model_dump(exclude_unset=True)
        for key, value in values.items():
            setattr(expense, key, value)
        if expense.category == ExpenseCategory.FUEL.value and expense.liters and expense.price_per_liter \
                and "amount" not in values:
            expense.amount = round(expense.liters * expense.price_per_liter, 2)
        if expense.amount <= 0:
            raise BusinessRuleError("Сума витрати має бути більшою за 0")
        self.session.flush()
        self.bus.publish(DomainEvent(Events.EXPENSE_CREATED, {"id": expense.id, "category": expense.category,
                                                              "vehicle_id": expense.vehicle_id}), self.session)
        self.session.commit()
        return expense
