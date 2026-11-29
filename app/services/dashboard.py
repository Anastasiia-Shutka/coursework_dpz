"""GoF Facade — `DashboardFacade` дає один простий метод `overview()` для головної сторінки,
приховуючи взаємодію з кількома підсистемами (авто, водії, поїздки, ТО, витрати, сповіщення)."""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.dates import add_months, day_end, day_start, month_label
from app.domain.enums import DriverStatus, ExpenseCategory, TripStatus, VehicleStatus
from app.domain.models import Driver, Vehicle
from app.repositories import ExpenseRepository, MaintenanceRepository, TripRepository
from app.schemas import MaintenanceOut, NotificationOut, TripOut
from app.services.notifications import NotificationService
from app.services.settings_service import SettingsService


class DashboardFacade:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.trips = TripRepository(session)
        self.expenses = ExpenseRepository(session)
        self.maintenance = MaintenanceRepository(session)
        self.notifications = NotificationService(session)
        self.settings = SettingsService(session)

    def overview(self) -> dict[str, Any]:
        today = date.today()
        month_start = today.replace(day=1)
        vehicles = self.session.query(Vehicle).all()
        status_counts = Counter(v.status for v in vehicles)
        drivers_active = self.session.query(Driver).filter(Driver.status == DriverStatus.ACTIVE.value).count()
        month_trips = [t for t in self.trips.in_period(day_start(month_start), day_end(today))
                       if t.status == TripStatus.COMPLETED.value]
        month_expenses = self.expenses.search(date_from=month_start, date_to=today)
        active_trips = self.trips.active_for()
        upcoming = self.maintenance.upcoming()[:6]

        # витрати за останні 6 місяців за категоріями
        first = add_months(month_start, -5)
        six = self.expenses.search(date_from=first, date_to=today)
        months = [add_months(first, i) for i in range(6)]
        cats = [c.value for c in ExpenseCategory]
        series = {c: [0.0] * 6 for c in cats}
        for e in six:
            idx = (e.expense_date.year - first.year) * 12 + e.expense_date.month - first.month
            if 0 <= idx < 6:
                series[e.category][idx] += e.amount

        # поїздки за останні 14 днів
        start14 = today - timedelta(days=13)
        trips14 = Counter(t.departure_at.date() for t in self.trips.in_period(day_start(start14), day_end(today))
                          if t.status != TripStatus.CANCELLED.value)

        return {
            "company": self.settings.get("company_name"),
            "currency": self.settings.get("currency"),
            "kpi": {
                "vehicles_total": sum(1 for v in vehicles if v.status != VehicleStatus.DECOMMISSIONED.value),
                "vehicles_available": status_counts.get(VehicleStatus.AVAILABLE.value, 0),
                "vehicles_on_trip": status_counts.get(VehicleStatus.ON_TRIP.value, 0),
                "vehicles_maintenance": status_counts.get(VehicleStatus.MAINTENANCE.value, 0),
                "drivers_active": drivers_active,
                "trips_month": len(month_trips),
                "km_month": sum(t.distance or 0 for t in month_trips),
                "expenses_month": round(sum(e.amount for e in month_expenses), 2),
            },
            "fleet_status": [{"status": s.value, "label": s.label, "count": status_counts.get(s.value, 0)}
                             for s in VehicleStatus],
            "expenses_chart": {
                "labels": [month_label(m.year, m.month) for m in months],
                "datasets": [{"label": ExpenseCategory(c).label, "key": c, "data": [round(x, 2) for x in series[c]]}
                             for c in cats],
            },
            "trips_chart": {
                "labels": [(start14 + timedelta(days=i)).strftime("%d.%m") for i in range(14)],
                "data": [trips14.get(start14 + timedelta(days=i), 0) for i in range(14)],
            },
            "active_trips": [TripOut.model_validate(t).model_dump(mode="json") for t in
                             sorted(active_trips, key=lambda t: t.departure_at)[:8]],
            "upcoming_maintenance": [MaintenanceOut.model_validate(m).model_dump(mode="json") for m in upcoming],
            "notifications": [NotificationOut.model_validate(n).model_dump(mode="json")
                              for n in self.notifications.list(unread_only=True)[:6]],
            "notification_summary": self.notifications.summary(),
        }
