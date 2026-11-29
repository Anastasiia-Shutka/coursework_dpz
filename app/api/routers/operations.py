"""REST-ресурси операційної діяльності: поїздки, ТО, витрати."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import provide, require_admin
from app.schemas import (
    ExpenseCreate,
    ExpenseOut,
    ExpenseUpdate,
    MaintenanceComplete,
    MaintenanceCreate,
    MaintenanceOut,
    MaintenanceUpdate,
    TripComplete,
    TripCreate,
    TripOut,
    TripUpdate,
)
from app.services.expenses import ExpenseService
from app.services.maintenance import MaintenanceService
from app.services.trips import TripService

trips = APIRouter(prefix="/api/trips", tags=["Поїздки"])
maintenance = APIRouter(prefix="/api/maintenance", tags=["Технічне обслуговування"])
expenses = APIRouter(prefix="/api/expenses", tags=["Витрати"])
admin = [Depends(require_admin)]

TripSvc = Depends(provide(TripService))
MntSvc = Depends(provide(MaintenanceService))
ExpSvc = Depends(provide(ExpenseService))


# ---- Trips ----
@trips.get("", response_model=list[TripOut])
def list_trips(status: str | None = None, vehicle_id: int | None = None, driver_id: int | None = None,
               date_from: date | None = None, date_to: date | None = None, svc: TripService = TripSvc):
    return svc.search(status=status, vehicle_id=vehicle_id, driver_id=driver_id, date_from=date_from, date_to=date_to)


@trips.get("/{trip_id}", response_model=TripOut)
def get_trip(trip_id: int, svc: TripService = TripSvc):
    return svc.get(trip_id)


@trips.post("", response_model=TripOut, status_code=status.HTTP_201_CREATED)
def create_trip(data: TripCreate, svc: TripService = TripSvc):
    return svc.create(data)


@trips.put("/{trip_id}", response_model=TripOut, dependencies=admin)
def update_trip(trip_id: int, data: TripUpdate, svc: TripService = TripSvc):
    return svc.update(trip_id, data)


@trips.post("/{trip_id}/start", response_model=TripOut)
def start_trip(trip_id: int, svc: TripService = TripSvc):
    return svc.start(trip_id)


@trips.post("/{trip_id}/complete", response_model=TripOut)
def complete_trip(trip_id: int, data: TripComplete, svc: TripService = TripSvc):
    return svc.complete(trip_id, data)


@trips.post("/{trip_id}/cancel", response_model=TripOut)
def cancel_trip(trip_id: int, svc: TripService = TripSvc):
    return svc.cancel(trip_id)


@trips.delete("/{trip_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=admin)
def delete_trip(trip_id: int, svc: TripService = TripSvc):
    svc.delete(trip_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---- Maintenance ----
@maintenance.get("", response_model=list[MaintenanceOut])
def list_maintenance(status: str | None = None, vehicle_id: int | None = None, maintenance_type: str | None = None,
                     svc: MaintenanceService = MntSvc):
    return svc.search(status=status, vehicle_id=vehicle_id, maintenance_type=maintenance_type)


@maintenance.get("/{mid}", response_model=MaintenanceOut)
def get_maintenance(mid: int, svc: MaintenanceService = MntSvc):
    return svc.get(mid)


@maintenance.post("", response_model=MaintenanceOut, status_code=status.HTTP_201_CREATED)
def plan_maintenance(data: MaintenanceCreate, svc: MaintenanceService = MntSvc):
    return svc.create(data)


@maintenance.put("/{mid}", response_model=MaintenanceOut, dependencies=admin)
def update_maintenance(mid: int, data: MaintenanceUpdate, svc: MaintenanceService = MntSvc):
    return svc.update(mid, data)


@maintenance.post("/{mid}/start", response_model=MaintenanceOut)
def start_maintenance(mid: int, svc: MaintenanceService = MntSvc):
    return svc.start(mid)


@maintenance.post("/{mid}/complete", response_model=MaintenanceOut)
def complete_maintenance(mid: int, data: MaintenanceComplete, svc: MaintenanceService = MntSvc):
    return svc.complete(mid, data)


@maintenance.post("/{mid}/cancel", response_model=MaintenanceOut)
def cancel_maintenance(mid: int, svc: MaintenanceService = MntSvc):
    return svc.cancel(mid)


@maintenance.delete("/{mid}", status_code=status.HTTP_204_NO_CONTENT, dependencies=admin)
def delete_maintenance(mid: int, svc: MaintenanceService = MntSvc):
    svc.delete(mid)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---- Expenses ----
@expenses.get("", response_model=list[ExpenseOut])
def list_expenses(category: str | None = None, vehicle_id: int | None = None, date_from: date | None = None,
                  date_to: date | None = None, svc: ExpenseService = ExpSvc):
    return svc.search(category=category, vehicle_id=vehicle_id, date_from=date_from, date_to=date_to)


@expenses.get("/{eid}", response_model=ExpenseOut)
def get_expense(eid: int, svc: ExpenseService = ExpSvc):
    return svc.get(eid)


@expenses.post("", response_model=ExpenseOut, status_code=status.HTTP_201_CREATED)
def create_expense(data: ExpenseCreate, svc: ExpenseService = ExpSvc):
    return svc.create(data)


@expenses.put("/{eid}", response_model=ExpenseOut, dependencies=admin)
def update_expense(eid: int, data: ExpenseUpdate, svc: ExpenseService = ExpSvc):
    return svc.update(eid, data)


@expenses.delete("/{eid}", status_code=status.HTTP_204_NO_CONTENT, dependencies=admin)
def delete_expense(eid: int, svc: ExpenseService = ExpSvc):
    svc.delete(eid)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
