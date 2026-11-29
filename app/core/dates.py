"""Утиліти для роботи з датами."""
from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta


def add_months(d: date, months: int) -> date:
    month_index = d.month - 1 + months
    year, month = d.year + month_index // 12, month_index % 12 + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def day_start(d: date) -> datetime:
    return datetime.combine(d, datetime.min.time())


def day_end(d: date) -> datetime:
    return datetime.combine(d, datetime.max.time()).replace(microsecond=0)


def daterange(start: date, end: date):  # noqa: ANN201
    for i in range((end - start).days + 1):
        yield start + timedelta(days=i)


MONTHS_UA = ["січ", "лют", "бер", "кві", "тра", "чер", "лип", "сер", "вер", "жов", "лис", "гру"]


def month_label(year: int, month: int) -> str:
    return f"{MONTHS_UA[month - 1]} {year}"
