"""Звіти: завантаженість автомобілів, витрати на утримання, аналітика використання.

Патерни:
* GoF Template Method — `BaseReport.generate()` фіксує алгоритм побудови звіту,
  підкласи реалізують кроки `_collect`, `_metrics`, `_charts`, `_table`.
* GoF Builder — `ReportBuilder` покроково збирає складний об'єкт результату
  (метрики, графіки, таблиця) з fluent-інтерфейсом.
* GoF Factory (реєстр) — `ReportFactory` створює звіт за його кодом.
* GoF Strategy — `ReportExporter` (JSON / CSV) — взаємозамінні способи експорту.
"""
from __future__ import annotations

import csv
import io
import json
from abc import ABC, abstractmethod
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any, ClassVar

from sqlalchemy.orm import Session

from app.core.dates import day_end, day_start, daterange, month_label
from app.core.errors import BusinessRuleError, NotFoundError
from app.domain.enums import ExpenseCategory, TripStatus, VehicleStatus
from app.domain.models import Driver, Trip, Vehicle
from app.repositories import ExpenseRepository, TripRepository
from app.services.settings_service import SettingsService


# ---------------- Builder ----------------
@dataclass
class ReportResult:
    code: str
    title: str
    description: str
    period: dict[str, str]
    metrics: list[dict[str, Any]] = field(default_factory=list)
    charts: list[dict[str, Any]] = field(default_factory=list)
    table: dict[str, Any] = field(default_factory=lambda: {"columns": [], "rows": []})
    generated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


class ReportBuilder:
    def __init__(self, code: str, title: str) -> None:
        self._result = ReportResult(code=code, title=title, description="", period={})

    def description(self, text: str) -> ReportBuilder:
        self._result.description = text
        return self

    def period(self, start: date, end: date) -> ReportBuilder:
        self._result.period = {"from": start.isoformat(), "to": end.isoformat(), "days": (end - start).days + 1}
        return self

    def metric(self, label: str, value: Any, unit: str = "", hint: str = "") -> ReportBuilder:
        self._result.metrics.append({"label": label, "value": value, "unit": unit, "hint": hint})
        return self

    def chart(self, chart_id: str, kind: str, title: str, labels: list[str], datasets: list[dict[str, Any]],
              **options: Any) -> ReportBuilder:
        self._result.charts.append({"id": chart_id, "type": kind, "title": title, "labels": labels,
                                    "datasets": datasets, "options": options})
        return self

    def table(self, columns: list[dict[str, str]], rows: list[dict[str, Any]]) -> ReportBuilder:
        self._result.table = {"columns": columns, "rows": rows}
        return self

    def build(self) -> ReportResult:
        self._result.generated_at = datetime.now().isoformat(timespec="seconds")
        return self._result


def col(key: str, label: str, kind: str = "text") -> dict[str, str]:
    return {"key": key, "label": label, "type": kind}


# ---------------- Template Method ----------------
class BaseReport(ABC):
    code: ClassVar[str]
    title: ClassVar[str]
    description: ClassVar[str]
    max_days: ClassVar[int] = 3 * 366

    def __init__(self, session: Session) -> None:
        self.session = session
        self.settings = SettingsService(session).get_all()

    def generate(self, start: date, end: date) -> ReportResult:
        """Шаблонний метод: послідовність кроків незмінна для всіх звітів."""
        self._validate_period(start, end)
        data = self._collect(start, end)
        builder = ReportBuilder(self.code, self.title).description(self.description).period(start, end)
        self._metrics(builder, data)
        self._charts(builder, data)
        self._table(builder, data)
        return builder.build()

    def _validate_period(self, start: date, end: date) -> None:
        if start > end:
            raise BusinessRuleError("Початок періоду не може бути пізніше кінця")
        if (end - start).days > self.max_days:
            raise BusinessRuleError("Період звіту не може перевищувати 3 роки")

    @abstractmethod
    def _collect(self, start: date, end: date) -> dict[str, Any]: ...

    @abstractmethod
    def _metrics(self, b: ReportBuilder, data: dict[str, Any]) -> None: ...

    @abstractmethod
    def _charts(self, b: ReportBuilder, data: dict[str, Any]) -> None: ...

    @abstractmethod
    def _table(self, b: ReportBuilder, data: dict[str, Any]) -> None: ...

    # спільні допоміжні методи
    def _vehicles(self) -> list[Vehicle]:
        return self.session.query(Vehicle).order_by(Vehicle.brand, Vehicle.model).all()

    @staticmethod
    def _buckets(start: date, end: date) -> tuple[str, list[tuple[str, date, date]]]:
        """Розбиває період на дні / тижні / місяці залежно від довжини."""
        days = (end - start).days + 1
        if days <= 45:
            return "day", [(d.strftime("%d.%m"), d, d) for d in daterange(start, end)]
        if days <= 180:
            buckets, cur = [], start
            while cur <= end:
                stop = min(cur + timedelta(days=6), end)
                buckets.append((f"{cur:%d.%m}–{stop:%d.%m}", cur, stop))
                cur = stop + timedelta(days=1)
            return "week", buckets
        buckets, cur = [], start
        while cur <= end:
            nxt = date(cur.year + (cur.month == 12), cur.month % 12 + 1, 1)
            stop = min(nxt - timedelta(days=1), end)
            buckets.append((month_label(cur.year, cur.month), cur, stop))
            cur = nxt
        return "month", buckets

    @property
    def currency(self) -> str:
        return self.settings["currency"]


class ReportFactory:
    _registry: ClassVar[dict[str, type[BaseReport]]] = {}

    @classmethod
    def register(cls, report_cls: type[BaseReport]) -> type[BaseReport]:
        cls._registry[report_cls.code] = report_cls
        return report_cls

    @classmethod
    def create(cls, code: str, session: Session) -> BaseReport:
        if code not in cls._registry:
            raise NotFoundError(f"Звіт «{code}» не існує")
        return cls._registry[code](session)

    @classmethod
    def catalog(cls) -> list[dict[str, str]]:
        return [{"code": c, "title": r.title, "description": r.description} for c, r in cls._registry.items()]


@ReportFactory.register
class VehicleUtilizationReport(BaseReport):
    code = "utilization"
    title = "Завантаженість автомобілів"
    description = "Частка днів періоду, коли автомобіль був у рейсі, години в дорозі та пробіг."

    def _collect(self, start: date, end: date) -> dict[str, Any]:
        s, e = day_start(start), day_end(end)
        now = datetime.now()
        period_days = (end - start).days + 1
        trips = TripRepository(self.session).overlapping_period(s, e)
        by_vehicle: dict[int, dict[str, Any]] = defaultdict(lambda: {"days": set(), "hours": 0.0, "km": 0, "trips": 0})
        for t in trips:
            t_end = t.return_at or now
            lo, hi = max(t.departure_at, s), min(t_end, e)
            if hi < lo:
                continue
            row = by_vehicle[t.vehicle_id]
            row["trips"] += 1
            row["hours"] += (hi - lo).total_seconds() / 3600
            row["days"].update(daterange(lo.date(), hi.date()))
            if t.status == TripStatus.COMPLETED.value and s <= t.departure_at <= e:
                row["km"] += t.distance or 0
        rows = []
        for v in self._vehicles():
            if v.status == VehicleStatus.DECOMMISSIONED.value and v.id not in by_vehicle:
                continue
            r = by_vehicle.get(v.id, {"days": set(), "hours": 0.0, "km": 0, "trips": 0})
            rows.append({"vehicle": f"{v.brand} {v.model}", "plate": v.plate_number, "trips": r["trips"],
                         "days": len(r["days"]), "hours": round(r["hours"], 1), "km": r["km"],
                         "utilization": round(len(r["days"]) / period_days * 100, 1)})
        rows.sort(key=lambda r: r["utilization"], reverse=True)
        return {"rows": rows, "period_days": period_days}

    def _metrics(self, b: ReportBuilder, data: dict[str, Any]) -> None:
        rows = data["rows"]
        avg = round(sum(r["utilization"] for r in rows) / len(rows), 1) if rows else 0
        idle = sum(1 for r in rows if r["trips"] == 0)
        top = rows[0] if rows else None
        b.metric("Середня завантаженість", avg, "%", f"за {data['period_days']} дн.")
        b.metric("Найзавантаженіший", f"{top['vehicle']}" if top else "—", "", f"{top['utilization']}% днів" if top else "")
        b.metric("Поїздок за період", sum(r["trips"] for r in rows))
        b.metric("Простоювали весь період", idle, "авто")

    def _charts(self, b: ReportBuilder, data: dict[str, Any]) -> None:
        rows = data["rows"]
        labels = [f"{r['vehicle']} · {r['plate']}" for r in rows]
        b.chart("util", "bar", "Завантаженість, % днів періоду", labels,
                [{"label": "Завантаженість, %", "data": [r["utilization"] for r in rows]}], horizontal=True, max=100,
                unit="%")
        b.chart("hours", "bar", "Години в дорозі", labels,
                [{"label": "Години", "data": [r["hours"] for r in rows]}], horizontal=True, unit=" год")

    def _table(self, b: ReportBuilder, data: dict[str, Any]) -> None:
        b.table([col("vehicle", "Автомобіль"), col("plate", "Номер"), col("trips", "Поїздок", "number"),
                 col("days", "Днів у рейсі", "number"), col("hours", "Годин", "number"),
                 col("km", "Пробіг, км", "number"), col("utilization", "Завантаженість, %", "percent")], data["rows"])


@ReportFactory.register
class FleetCostReport(BaseReport):
    code = "costs"
    title = "Витрати на утримання автопарку"
    description = "Витрати на паливо, ремонт, ТО та страхування: за категоріями, у динаміці та за автомобілями."

    def _collect(self, start: date, end: date) -> dict[str, Any]:
        expenses = ExpenseRepository(self.session).search(date_from=start, date_to=end)
        trips = TripRepository(self.session).in_period(day_start(start), day_end(end))
        km_by_vehicle: Counter[int] = Counter()
        for t in trips:
            if t.status == TripStatus.COMPLETED.value:
                km_by_vehicle[t.vehicle_id] += t.distance or 0
        cats = [c.value for c in ExpenseCategory]
        by_cat: Counter[str] = Counter()
        by_vehicle: dict[int, Counter[str]] = defaultdict(Counter)
        granularity, buckets = self._buckets(start, end)
        by_bucket = [Counter() for _ in buckets]
        liters = 0.0
        for e in expenses:
            by_cat[e.category] += e.amount
            by_vehicle[e.vehicle_id][e.category] += e.amount
            liters += e.liters or 0
            for i, (_, lo, hi) in enumerate(buckets):
                if lo <= e.expense_date <= hi:
                    by_bucket[i][e.category] += e.amount
                    break
        rows = []
        for v in self._vehicles():
            c = by_vehicle.get(v.id)
            if not c and v.status == VehicleStatus.DECOMMISSIONED.value:
                continue
            c = c or Counter()
            total = sum(c.values())
            km = km_by_vehicle.get(v.id, 0)
            rows.append({"vehicle": f"{v.brand} {v.model}", "plate": v.plate_number,
                         **{cat: round(c.get(cat, 0), 2) for cat in cats}, "total": round(total, 2), "km": km,
                         "per_km": round(total / km, 2) if km else None})
        rows.sort(key=lambda r: r["total"], reverse=True)
        return {"cats": cats, "by_cat": by_cat, "buckets": buckets, "by_bucket": by_bucket, "rows": rows,
                "total": sum(by_cat.values()), "km": sum(km_by_vehicle.values()), "liters": liters,
                "granularity": granularity}

    def _metrics(self, b: ReportBuilder, d: dict[str, Any]) -> None:
        active = [r for r in d["rows"] if r["total"] > 0] or d["rows"]
        b.metric("Загальні витрати", round(d["total"], 2), self.currency)
        b.metric("У середньому на авто", round(d["total"] / len(active), 2) if active else 0, self.currency)
        b.metric("Вартість 1 км", round(d["total"] / d["km"], 2) if d["km"] else "—", self.currency if d["km"] else "",
                 f"пробіг {d['km']:,} км".replace(",", " "))
        top = d["by_cat"].most_common(1)
        b.metric("Найбільша стаття", ExpenseCategory(top[0][0]).label if top else "—", "",
                 f"{top[0][1] / d['total'] * 100:.0f}% витрат" if top and d["total"] else "")

    def _charts(self, b: ReportBuilder, d: dict[str, Any]) -> None:
        cats = d["cats"]
        b.chart("by_category", "doughnut", "Структура витрат", [ExpenseCategory(c).label for c in cats],
                [{"label": "Сума", "data": [round(d["by_cat"].get(c, 0), 2) for c in cats], "keys": cats}],
                unit=f" {self.currency}")
        b.chart("dynamics", "bar", "Динаміка витрат", [label for label, _, _ in d["buckets"]],
                [{"label": ExpenseCategory(c).label, "key": c,
                  "data": [round(bk.get(c, 0), 2) for bk in d["by_bucket"]]} for c in cats],
                stacked=True, unit=f" {self.currency}")
        top = d["rows"][:10]
        b.chart("by_vehicle", "bar", "Витрати за автомобілями (топ-10)", [f"{r['vehicle']} · {r['plate']}" for r in top],
                [{"label": ExpenseCategory(c).label, "key": c, "data": [r[c] for r in top]} for c in cats],
                stacked=True, horizontal=True, unit=f" {self.currency}")

    def _table(self, b: ReportBuilder, d: dict[str, Any]) -> None:
        cols = [col("vehicle", "Автомобіль"), col("plate", "Номер")]
        cols += [col(c, ExpenseCategory(c).label, "money") for c in d["cats"]]
        cols += [col("total", "Разом", "money"), col("km", "Пробіг, км", "number"), col("per_km", "Грн/км", "money")]
        b.table(cols, d["rows"])


@ReportFactory.register
class UsageAnalyticsReport(BaseReport):
    code = "usage"
    title = "Аналітика використання транспорту"
    description = "Кількість поїздок і пробіг у динаміці, активність водіїв і найпопулярніші маршрути."

    def _collect(self, start: date, end: date) -> dict[str, Any]:
        trips = [t for t in TripRepository(self.session).in_period(day_start(start), day_end(end))]
        done = [t for t in trips if t.status == TripStatus.COMPLETED.value]
        granularity, buckets = self._buckets(start, end)
        trips_series, km_series = [0] * len(buckets), [0] * len(buckets)
        for t in done:
            for i, (_, lo, hi) in enumerate(buckets):
                if lo <= t.departure_at.date() <= hi:
                    trips_series[i] += 1
                    km_series[i] += t.distance or 0
                    break
        drivers: dict[int, dict[str, Any]] = {}
        for t in done:
            r = drivers.setdefault(t.driver_id, {"driver": t.driver_name, "trips": 0, "km": 0, "hours": 0.0, "vehicles": set()})
            r["trips"] += 1
            r["km"] += t.distance or 0
            r["hours"] += ((t.return_at - t.departure_at).total_seconds() / 3600) if t.return_at else 0
            r["vehicles"].add(t.vehicle_id)
        rows = sorted(({**r, "hours": round(r["hours"], 1), "vehicles": len(r["vehicles"]),
                        "avg_km": round(r["km"] / r["trips"], 1) if r["trips"] else 0} for r in drivers.values()),
                      key=lambda r: r["km"], reverse=True)
        routes = Counter(t.route for t in done).most_common(8)
        by_type: Counter[str] = Counter(t.vehicle.vehicle_type for t in done)
        durations = [(t.return_at - t.departure_at).total_seconds() / 3600 for t in done if t.return_at]
        total_drivers = self.session.query(Driver).count()
        return {"trips": trips, "done": done, "buckets": buckets, "trips_series": trips_series,
                "km_series": km_series, "rows": rows, "routes": routes, "by_type": by_type,
                "durations": durations, "cancelled": sum(1 for t in trips if t.status == TripStatus.CANCELLED.value),
                "total_drivers": total_drivers, "granularity": granularity}

    def _metrics(self, b: ReportBuilder, d: dict[str, Any]) -> None:
        done = d["done"]
        km = sum(t.distance or 0 for t in done)
        b.metric("Завершених поїздок", len(done), "", f"скасовано: {d['cancelled']}")
        b.metric("Загальний пробіг", km, "км")
        b.metric("Середня довжина рейсу", round(km / len(done), 1) if done else 0, "км")
        b.metric("Середня тривалість", round(sum(d["durations"]) / len(d["durations"]), 1) if d["durations"] else 0, "год")
        b.metric("Активних водіїв", len(d["rows"]), "", f"з {d['total_drivers']} у базі")

    def _charts(self, b: ReportBuilder, d: dict[str, Any]) -> None:
        labels = [label for label, _, _ in d["buckets"]]
        per = {"day": "за днями", "week": "за тижнями", "month": "за місяцями"}[d["granularity"]]
        b.chart("trips_dynamics", "line", f"Кількість поїздок {per}", labels,
                [{"label": "Поїздки", "data": d["trips_series"]}], unit="")
        b.chart("km_dynamics", "line", f"Пробіг {per}, км", labels,
                [{"label": "Пробіг, км", "data": d["km_series"]}], unit=" км", fill=True)
        b.chart("routes", "bar", "Найпопулярніші маршрути", [r for r, _ in d["routes"]],
                [{"label": "Поїздок", "data": [c for _, c in d["routes"]]}], horizontal=True)
        from app.domain.enums import VehicleType
        types = list(d["by_type"].keys())
        b.chart("by_type", "doughnut", "Поїздки за типом транспорту", [VehicleType(t).label for t in types],
                [{"label": "Поїздок", "data": [d["by_type"][t] for t in types]}])

    def _table(self, b: ReportBuilder, d: dict[str, Any]) -> None:
        b.table([col("driver", "Водій"), col("trips", "Поїздок", "number"), col("km", "Пробіг, км", "number"),
                 col("avg_km", "Сер. рейс, км", "number"), col("hours", "Годин у дорозі", "number"),
                 col("vehicles", "Різних авто", "number")], d["rows"])


# ---------------- Strategy (експорт) ----------------
class ReportExporter(ABC):
    media_type: ClassVar[str]
    extension: ClassVar[str]

    @abstractmethod
    def export(self, report: ReportResult) -> str: ...


class JsonExporter(ReportExporter):
    media_type, extension = "application/json", "json"

    def export(self, report: ReportResult) -> str:
        return json.dumps(report.to_dict(), ensure_ascii=False, indent=2, default=str)


class CsvExporter(ReportExporter):
    media_type, extension = "text/csv; charset=utf-8", "csv"

    def export(self, report: ReportResult) -> str:
        buf = io.StringIO()
        buf.write("﻿")  # BOM для коректного відкриття в Excel
        writer = csv.writer(buf, delimiter=";")
        writer.writerow([report.title])
        writer.writerow([f"Період: {report.period['from']} — {report.period['to']}"])
        writer.writerow([])
        for m in report.metrics:
            writer.writerow([m["label"], m["value"], m["unit"]])
        writer.writerow([])
        cols = report.table["columns"]
        writer.writerow([c["label"] for c in cols])
        for row in report.table["rows"]:
            writer.writerow(["" if row.get(c["key"]) is None else row.get(c["key"]) for c in cols])
        return buf.getvalue()


EXPORTERS: dict[str, ReportExporter] = {"json": JsonExporter(), "csv": CsvExporter()}


def exporter_for(fmt: str) -> ReportExporter:
    if fmt not in EXPORTERS:
        raise BusinessRuleError(f"Непідтримуваний формат експорту: {fmt}")
    return EXPORTERS[fmt]
