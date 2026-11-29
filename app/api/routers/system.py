"""REST-ресурси: сповіщення, звіти, дашборд, налаштування, авторизація, довідники."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from fastapi import APIRouter, Body, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import provide, require_admin
from app.core.database import get_session
from app.core.security import issue_token
from app.domain.enums import ALL_ENUMS
from app.schemas import LoginRequest, NotificationOut, NotificationPatch, TokenOut
from app.services.dashboard import DashboardFacade
from app.services.notifications import NotificationService
from app.services.reports import ReportFactory, exporter_for
from app.services.settings_service import SettingsService

notifications = APIRouter(prefix="/api/notifications", tags=["Сповіщення"])
reports = APIRouter(prefix="/api/reports", tags=["Звіти"])
system = APIRouter(prefix="/api", tags=["Система"])

NotifSvc = Depends(provide(NotificationService))


# ---- Notifications ----
@notifications.get("", response_model=list[NotificationOut])
def list_notifications(unread_only: bool = False, severity: str | None = None, refresh: bool = True,
                       svc: NotificationService = NotifSvc):
    if refresh:
        svc.refresh()
    return svc.list(unread_only=unread_only, severity=severity)


@notifications.get("/summary")
def notification_summary(svc: NotificationService = NotifSvc):
    return svc.summary()


@notifications.post("/refresh")
def refresh_notifications(svc: NotificationService = NotifSvc):
    return {"active": svc.refresh()}


@notifications.post("/read-all")
def read_all(svc: NotificationService = NotifSvc):
    return {"updated": svc.mark_all_read()}


@notifications.patch("/{nid}", response_model=NotificationOut)
def patch_notification(nid: int, data: NotificationPatch, svc: NotificationService = NotifSvc):
    return svc.mark(nid, data.is_read)


# ---- Reports ----
def _period(date_from: date | None, date_to: date | None) -> tuple[date, date]:
    end = date_to or date.today()
    return (date_from or end - timedelta(days=29)), end


@reports.get("")
def report_catalog():
    return ReportFactory.catalog()


@reports.get("/{code}")
def get_report(code: str, date_from: date | None = None, date_to: date | None = None,
               session: Session = Depends(get_session)):
    start, end = _period(date_from, date_to)
    return ReportFactory.create(code, session).generate(start, end).to_dict()


@reports.get("/{code}/export")
def export_report(code: str, format: str = "csv", date_from: date | None = None, date_to: date | None = None,
                  session: Session = Depends(get_session)):
    start, end = _period(date_from, date_to)
    report = ReportFactory.create(code, session).generate(start, end)
    exporter = exporter_for(format)
    filename = f"report_{code}_{start}_{end}.{exporter.extension}"
    return Response(exporter.export(report), media_type=exporter.media_type,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


# ---- Dashboard / settings / auth / meta ----
@system.get("/dashboard", tags=["Дашборд"])
def dashboard(facade: DashboardFacade = Depends(provide(DashboardFacade))):
    return facade.overview()


@system.get("/settings")
def get_settings(svc: SettingsService = Depends(provide(SettingsService))):
    return svc.describe()


@system.put("/settings", dependencies=[Depends(require_admin)])
def update_settings(values: dict[str, Any] = Body(...), svc: SettingsService = Depends(provide(SettingsService))):
    svc.update(values)
    return svc.describe()


@system.post("/auth/login", response_model=TokenOut)
def login(data: LoginRequest):
    return TokenOut(token=issue_token(data.password))


@system.get("/auth/me", dependencies=[Depends(require_admin)])
def me():
    return {"role": "admin"}


@system.get("/meta/enums")
def enums():
    return {name: enum.options() for name, enum in ALL_ENUMS.items()}
