"""REST-ресурси автомобілів і водіїв."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import provide, require_admin
from app.schemas import (
    DriverCreate,
    DriverOut,
    DriverUpdate,
    ExpenseOut,
    MaintenanceOut,
    TripOut,
    VehicleCreate,
    VehicleOut,
    VehicleUpdate,
)
from app.services.fleet_services import DriverService, VehicleService

vehicles = APIRouter(prefix="/api/vehicles", tags=["Автомобілі"])
drivers = APIRouter(prefix="/api/drivers", tags=["Водії"])

admin = [Depends(require_admin)]


@vehicles.get("", response_model=list[VehicleOut])
def list_vehicles(q: str | None = None, status: str | None = None, condition: str | None = None,
                  svc: VehicleService = Depends(provide(VehicleService))):
    return svc.search(q=q, status=status, condition=condition)


@vehicles.get("/{vehicle_id}", response_model=VehicleOut)
def get_vehicle(vehicle_id: int, svc: VehicleService = Depends(provide(VehicleService))):
    return svc.get(vehicle_id)


@vehicles.get("/{vehicle_id}/history")
def vehicle_history(vehicle_id: int, svc: VehicleService = Depends(provide(VehicleService))):
    h = svc.history(vehicle_id)
    return {
        "vehicle": VehicleOut.model_validate(h["vehicle"]),
        "trips": [TripOut.model_validate(t) for t in h["trips"]],
        "maintenance": [MaintenanceOut.model_validate(m) for m in h["maintenance"]],
        "expenses": [ExpenseOut.model_validate(e) for e in h["expenses"]],
        "expense_totals": h["expense_totals"],
    }


@vehicles.post("", response_model=VehicleOut, status_code=status.HTTP_201_CREATED, dependencies=admin)
def create_vehicle(data: VehicleCreate, svc: VehicleService = Depends(provide(VehicleService))):
    return svc.create(data)


@vehicles.put("/{vehicle_id}", response_model=VehicleOut, dependencies=admin)
def update_vehicle(vehicle_id: int, data: VehicleUpdate, svc: VehicleService = Depends(provide(VehicleService))):
    return svc.update(vehicle_id, data)


@vehicles.delete("/{vehicle_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=admin)
def delete_vehicle(vehicle_id: int, force: bool = False, svc: VehicleService = Depends(provide(VehicleService))):
    svc.delete(vehicle_id, force)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@drivers.get("", response_model=list[DriverOut])
def list_drivers(q: str | None = None, status: str | None = None, svc: DriverService = Depends(provide(DriverService))):
    return svc.search(q=q, status=status)


@drivers.get("/{driver_id}", response_model=DriverOut)
def get_driver(driver_id: int, svc: DriverService = Depends(provide(DriverService))):
    return svc.get(driver_id)


@drivers.get("/{driver_id}/stats")
def driver_stats(driver_id: int, svc: DriverService = Depends(provide(DriverService))):
    s = svc.stats(driver_id)
    return {"driver": DriverOut.model_validate(s["driver"]), "trips": [TripOut.model_validate(t) for t in s["trips"]],
            "trips_total": s["trips_total"], "km_total": s["km_total"]}


@drivers.post("", response_model=DriverOut, status_code=status.HTTP_201_CREATED, dependencies=admin)
def create_driver(data: DriverCreate, svc: DriverService = Depends(provide(DriverService))):
    return svc.create(data)


@drivers.put("/{driver_id}", response_model=DriverOut, dependencies=admin)
def update_driver(driver_id: int, data: DriverUpdate, svc: DriverService = Depends(provide(DriverService))):
    return svc.update(driver_id, data)


@drivers.delete("/{driver_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=admin)
def delete_driver(driver_id: int, force: bool = False, svc: DriverService = Depends(provide(DriverService))):
    svc.delete(driver_id, force)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
