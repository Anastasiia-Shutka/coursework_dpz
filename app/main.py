"""Точка входу FastAPI: композиція застосунку (Composition Root)."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.routers import fleet, operations, system
from app.core.config import AppConfig
from app.core.database import Database
from app.core.errors import DomainError
from app.services.notifications import NotificationService
from app.services.observers import register_observers

FIELD_NAMES = {
    "vin": "VIN", "year": "Рік випуску", "brand": "Марка", "model": "Модель", "plate_number": "Держномер",
    "mileage": "Пробіг", "full_name": "ПІБ", "license_number": "Номер посвідчення", "license_expiry": "Посвідчення дійсне до",
    "driving_since": "Стаж з", "departure_at": "Дата виїзду", "route_from": "Звідки", "route_to": "Куди",
    "vehicle_id": "Автомобіль", "driver_id": "Водій", "amount": "Сума", "scheduled_date": "Дата ТО",
    "end_mileage": "Кінцевий пробіг", "liters": "Літри", "price_per_liter": "Ціна за літр",
}


def bootstrap() -> None:
    db = Database()
    db.create_schema()
    register_observers()
    cfg = AppConfig()
    if cfg.seed_demo_data:
        from app.seed import seed_if_empty

        seed_if_empty()
    session = db.session()
    try:
        NotificationService(session).refresh()
    finally:
        session.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):  # noqa: ANN201
    bootstrap()
    yield


def create_app() -> FastAPI:
    cfg = AppConfig()
    app = FastAPI(title=cfg.app_name, version="1.0.0", lifespan=lifespan,
                  description="REST API системи управління автопарком (курсова робота, Проєкт 7).")

    @app.exception_handler(DomainError)
    async def domain_error_handler(_request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
        messages = []
        for err in exc.errors():
            field = str(err["loc"][-1]) if err.get("loc") else ""
            msg = err.get("msg", "").removeprefix("Value error, ")
            messages.append(f"{FIELD_NAMES.get(field, field)}: {msg}" if field and field != "body" else msg)
        return JSONResponse(status_code=422, content={"detail": "; ".join(messages)})

    for router in (fleet.vehicles, fleet.drivers, operations.trips, operations.maintenance, operations.expenses,
                   system.notifications, system.reports, system.system):
        app.include_router(router)

    app.mount("/static", StaticFiles(directory=cfg.static_dir), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(cfg.static_dir / "index.html")

    @app.get("/admin", include_in_schema=False)
    def admin() -> RedirectResponse:
        return RedirectResponse("/#/admin")

    return app


app = create_app()
