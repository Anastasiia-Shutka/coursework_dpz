"""Інтеграційні тести REST API та бізнес-логіки (окрема тимчасова БД)."""
from __future__ import annotations

import os
import tempfile
from datetime import date, datetime, timedelta

import pytest

_tmp = tempfile.mkdtemp()
os.environ["FLEET_DB_URL"] = f"sqlite:///{os.path.join(_tmp, 'test.db')}".replace("\\", "/")
os.environ["FLEET_SEED"] = "0"
os.environ["FLEET_ADMIN_PASSWORD"] = "secret"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

TODAY = date.today()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def admin(client):
    token = client.post("/api/auth/login", json={"password": "secret"}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def _vehicle(client, admin, **kw):
    data = {"brand": "Ford", "model": "Transit", "year": 2020, "vin": "WF0XXXTTGXLA12345", "plate_number": "BC 0001 TT",
            "vehicle_type": "van", "mileage": 50000, "last_service_mileage": 45000,
            "insurance_expiry": str(TODAY + timedelta(days=200)), "inspection_expiry": str(TODAY + timedelta(days=200)),
            "last_service_date": str(TODAY - timedelta(days=30))}
    data.update(kw)
    r = client.post("/api/vehicles", json=data, headers=admin)
    assert r.status_code == 201, r.text
    return r.json()


def _driver(client, admin, **kw):
    data = {"full_name": "Тест Тестович", "license_number": "AAA111222", "license_categories": "B, C",
            "license_expiry": str(TODAY + timedelta(days=900)), "driving_since": "2010-05-01",
            "medical_check_date": str(TODAY - timedelta(days=10)), "medical_valid_until": str(TODAY + timedelta(days=355))}
    data.update(kw)
    r = client.post("/api/drivers", json=data, headers=admin)
    assert r.status_code == 201, r.text
    return r.json()


def test_admin_required(client):
    assert client.post("/api/vehicles", json={}).status_code == 401
    assert client.post("/api/auth/login", json={"password": "bad"}).status_code == 401


def test_vin_validation(client, admin):
    r = client.post("/api/vehicles", headers=admin, json={"brand": "X", "model": "Y", "year": 2020, "vin": "IOQ123",
                                                          "plate_number": "AA 1"})
    assert r.status_code == 422
    assert "VIN" in r.json()["detail"]


def test_full_trip_lifecycle(client, admin):
    v = _vehicle(client, admin)
    d = _driver(client, admin)
    dep = (datetime.now() + timedelta(hours=1)).replace(microsecond=0)
    trip = client.post("/api/trips", json={"vehicle_id": v["id"], "driver_id": d["id"], "departure_at": dep.isoformat(),
                                           "route_from": "Львів", "route_to": "Київ"}).json()
    assert trip["status"] == "planned" and trip["start_mileage"] == 50000

    # перетин у часі для того ж авто заборонено
    r = client.post("/api/trips", json={"vehicle_id": v["id"], "driver_id": d["id"],
                                        "departure_at": (dep + timedelta(hours=1)).isoformat(), "route_from": "A", "route_to": "B"})
    assert r.status_code == 422

    # State: не можна завершити заплановану поїздку
    assert client.post(f"/api/trips/{trip['id']}/complete", json={"end_mileage": 50100}).status_code == 422

    assert client.post(f"/api/trips/{trip['id']}/start").json()["status"] == "in_progress"
    assert client.get(f"/api/vehicles/{v['id']}").json()["status"] == "on_trip"  # Observer

    done = client.post(f"/api/trips/{trip['id']}/complete",
                       json={"end_mileage": 50540, "fuel_liters": 50, "fuel_price": 55}).json()
    assert done["status"] == "completed" and done["distance"] == 540
    veh = client.get(f"/api/vehicles/{v['id']}").json()
    assert veh["status"] == "available" and veh["mileage"] == 50540  # MileageObserver
    fuel = client.get("/api/expenses", params={"vehicle_id": v["id"], "category": "fuel"}).json()
    assert fuel and fuel[0]["amount"] == 2750.0  # ExpenseFactory: 50 л × 55


def test_maintenance_creates_expense_and_updates_vehicle(client, admin):
    v = _vehicle(client, admin, vin="WF0XXXTTGXLA99999", plate_number="BC 0002 TT", mileage=60000, last_service_mileage=50500)
    notes = client.get("/api/notifications").json()
    assert any(n["kind"] == "maintenance_due" and n["entity_id"] == v["id"] for n in notes)  # Strategy-правило

    m = client.post("/api/maintenance", json={"vehicle_id": v["id"], "maintenance_type": "scheduled",
                                              "scheduled_date": str(TODAY)}).json()
    client.post(f"/api/maintenance/{m['id']}/start")
    assert client.get(f"/api/vehicles/{v['id']}").json()["status"] == "maintenance"
    client.post(f"/api/maintenance/{m['id']}/complete", json={"cost": 4200})
    veh = client.get(f"/api/vehicles/{v['id']}").json()
    assert veh["status"] == "available" and veh["last_service_mileage"] == 60000
    exp = client.get("/api/expenses", params={"vehicle_id": v["id"]}).json()
    assert any(e["maintenance_id"] == m["id"] and e["amount"] == 4200 for e in exp)
    notes = client.get("/api/notifications").json()
    assert not any(n["kind"] == "maintenance_due" and n["entity_id"] == v["id"] for n in notes)


def test_insurance_policy_extends_vehicle(client, admin):
    v = client.get("/api/vehicles").json()[0]
    until = str(TODAY + timedelta(days=800))
    r = client.post("/api/expenses", json={"vehicle_id": v["id"], "category": "insurance", "amount": 3000,
                                           "policy_number": "EP-1", "valid_until": until})
    assert r.status_code == 201
    assert client.get(f"/api/vehicles/{v['id']}").json()["insurance_expiry"] == until
    bad = client.post("/api/expenses", json={"vehicle_id": v["id"], "category": "insurance", "amount": 3000})
    assert bad.status_code == 422


@pytest.mark.parametrize("code", ["utilization", "costs", "usage"])
def test_reports(client, code):
    r = client.get(f"/api/reports/{code}", params={"date_from": str(TODAY - timedelta(days=60)), "date_to": str(TODAY)})
    assert r.status_code == 200
    body = r.json()
    assert body["metrics"] and body["charts"] and "rows" in body["table"]
    csv = client.get(f"/api/reports/{code}/export", params={"format": "csv"})
    assert csv.status_code == 200 and "text/csv" in csv.headers["content-type"]


def test_settings_update(client, admin):
    r = client.put("/api/settings", json={"service_interval_km": 15000}, headers=admin)
    assert r.status_code == 200
    assert next(s for s in r.json() if s["key"] == "service_interval_km")["value"] == 15000
    assert client.put("/api/settings", json={"service_interval_km": 1}, headers=admin).status_code == 422


def test_delete_protection(client, admin):
    v = client.get("/api/vehicles").json()[0]
    assert client.delete(f"/api/vehicles/{v['id']}", headers=admin).status_code == 409
    assert client.delete(f"/api/vehicles/{v['id']}", params={"force": "true"}, headers=admin).status_code == 204
