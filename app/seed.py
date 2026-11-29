"""Генерація реалістичних демо-даних. Запуск вручну: `python -m app.seed --reset`."""
from __future__ import annotations

import argparse
import random
from datetime import date, datetime, timedelta

from app.core.database import Database
from app.domain.enums import (
    DriverStatus,
    ExpenseCategory,
    MaintenanceStatus,
    MaintenanceType,
    TripStatus,
    VehicleCondition,
    VehicleStatus,
)
from app.domain.models import Driver, Expense, Maintenance, Trip, Vehicle

VIN_CHARS = "ABCDEFGHJKLMNPRSTUVWXYZ0123456789"

VEHICLES = [
    # brand, model, year, plate, type, fuel, color, l/100km, base mileage
    ("Renault", "Master", 2019, "BC 1234 HA", "van", "diesel", "Білий", 10.5, 148_000),
    ("Ford", "Transit Custom", 2021, "BC 4521 KO", "van", "diesel", "Сірий", 9.2, 87_000),
    ("Toyota", "Camry", 2022, "BC 0707 MT", "car", "hybrid", "Чорний", 5.8, 54_000),
    ("Mercedes-Benz", "Sprinter 316", 2018, "BC 9081 CX", "van", "diesel", "Білий", 11.8, 212_000),
    ("Volkswagen", "Crafter", 2020, "BC 3355 IP", "van", "diesel", "Синій", 10.9, 121_000),
    ("Skoda", "Octavia A8", 2023, "BC 2024 EE", "car", "petrol", "Сірий", 6.9, 31_000),
    ("Toyota", "Hilux", 2021, "BC 7788 AK", "pickup", "diesel", "Білий", 9.8, 96_000),
    ("MAN", "TGL 12.250", 2017, "BC 5050 XT", "truck", "diesel", "Червоний", 21.5, 344_000),
    ("Iveco", "Daily 35S", 2019, "BC 6262 BB", "van", "diesel", "Білий", 11.2, 163_000),
    ("Hyundai", "Tucson", 2022, "BC 1111 HT", "car", "petrol", "Зелений", 8.1, 47_000),
    ("Renault", "Kangoo E-Tech", 2023, "BC 0001 EV", "van", "electric", "Білий", None, 18_000),
    ("Volkswagen", "Passat B8", 2016, "BC 8888 PP", "car", "diesel", "Чорний", 6.2, 268_000),
]

DRIVERS = [
    ("Ковальчук Андрій Петрович", "+380671234567", "B, C, CE", 2004),
    ("Мельник Олег Іванович", "+380502223344", "B, C", 2010),
    ("Шевченко Ірина Василівна", "+380931112233", "B", 2015),
    ("Бондаренко Сергій Миколайович", "+380677654321", "B, C, D", 1999),
    ("Ткаченко Василь Романович", "+380663335577", "B, C", 2012),
    ("Кравчук Наталія Олегівна", "+380989990011", "B", 2018),
    ("Олійник Тарас Богданович", "+380955554433", "B, C, CE", 2007),
    ("Лисенко Микола Степанович", "+380687778899", "B, C", 2001),
    ("Гнатюк Юрій Андрійович", "+380734445566", "B", 2020),
]

ROUTES = [
    ("Львів, склад", "Київ", 540), ("Львів, склад", "Тернопіль", 128), ("Львів, склад", "Луцьк", 152),
    ("Львів, склад", "Рівне", 212), ("Львів, склад", "Івано-Франківськ", 134), ("Львів, склад", "Ужгород", 262),
    ("Львів, склад", "Стрий", 72), ("Львів, офіс", "Львів, аеропорт", 18), ("Львів, склад", "Дрогобич", 84),
    ("Львів, склад", "Хмельницький", 244), ("Львів, офіс", "Львів, склад", 14), ("Львів, склад", "Червоноград", 68),
]
PURPOSES = ["Доставка замовлення", "Відвантаження товару", "Службова поїздка", "Забір вантажу від постачальника",
            "Трансфер працівників", "Обслуговування клієнта"]
SERVICES = ["СТО «Автодок»", "Renault Центр Львів", "Bosch Car Service", "Шиномонтаж «Колесо»", "Сервіс «Дизель Плюс»"]


def _vin(rng: random.Random) -> str:
    return "".join(rng.choice(VIN_CHARS) for _ in range(17))


def seed(session, rng: random.Random | None = None) -> None:  # noqa: ANN001
    rng = rng or random.Random(42)
    today = date.today()
    now = datetime.now().replace(second=0, microsecond=0)
    start_day = today - timedelta(days=180)

    vehicles: list[Vehicle] = []
    for i, (brand, model, year, plate, vtype, fuel, color, cons, base_km) in enumerate(VEHICLES):
        v = Vehicle(brand=brand, model=model, year=year, vin=_vin(rng), plate_number=plate, vehicle_type=vtype,
                    fuel_type=fuel, color=color, fuel_consumption=cons, mileage=base_km,
                    condition=rng.choice([VehicleCondition.EXCELLENT, VehicleCondition.GOOD, VehicleCondition.GOOD,
                                          VehicleCondition.FAIR]).value,
                    status=VehicleStatus.AVAILABLE.value,
                    last_service_mileage=base_km - rng.randint(500, 6000),
                    last_service_date=start_day - timedelta(days=rng.randint(10, 120)),
                    insurance_expiry=today + timedelta(days=rng.randint(60, 330)),
                    inspection_expiry=today + timedelta(days=rng.randint(60, 300)))
        vehicles.append(v)
        session.add(v)
    # кілька авто з «проблемами» для демонстрації сповіщень
    vehicles[3].insurance_expiry = today + timedelta(days=9)
    vehicles[7].inspection_expiry = today - timedelta(days=4)
    vehicles[11].insurance_expiry = today + timedelta(days=24)
    vehicles[11].condition = VehicleCondition.NEEDS_REPAIR.value
    vehicles[10].status = VehicleStatus.AVAILABLE.value
    session.flush()

    drivers: list[Driver] = []
    for i, (name, phone, cats, since) in enumerate(DRIVERS):
        check = today - timedelta(days=rng.randint(30, 300))
        d = Driver(full_name=name, phone=phone, email=None, license_number=f"BXA{rng.randint(100000, 999999)}",
                   license_categories=cats, license_expiry=today + timedelta(days=rng.randint(200, 2500)),
                   driving_since=date(since, rng.randint(1, 12), rng.randint(1, 28)),
                   medical_check_date=check, medical_valid_until=check + timedelta(days=365),
                   status=DriverStatus.ACTIVE.value)
        drivers.append(d)
        session.add(d)
    drivers[2].medical_valid_until = today + timedelta(days=6)
    drivers[5].license_expiry = today + timedelta(days=33)
    drivers[8].status = DriverStatus.ON_LEAVE.value
    session.flush()

    # --- історія поїздок ---
    busy_vehicle: dict[int, datetime] = {}
    busy_driver: dict[int, datetime] = {}
    odometer = {v.id: v.mileage for v in vehicles}
    service_km = {v.id: v.last_service_mileage for v in vehicles}
    service_due = {v.id: rng.randint(8800, 9900) for v in vehicles}
    for offset in range(180, 0, -1):
        day = today - timedelta(days=offset)
        if day.weekday() == 6:
            continue
        intensity = 0.35 if day.weekday() == 5 else 0.62
        for v in rng.sample(vehicles, len(vehicles)):
            if rng.random() > intensity:
                continue
            dep = datetime.combine(day, datetime.min.time()) + timedelta(hours=rng.randint(7, 11), minutes=rng.choice([0, 15, 30, 45]))
            if busy_vehicle.get(v.id, datetime.min) > dep:
                continue
            free = [d for d in drivers[:8] if busy_driver.get(d.id, datetime.min) <= dep]
            if not free:
                continue
            drv = rng.choice(free)
            src, dst, km = rng.choice(ROUTES if v.vehicle_type != "car" else ROUTES[1:])
            if v.fuel_type == "electric" and km > 200:
                src, dst, km = ROUTES[6]
            distance = int(km * 2 * rng.uniform(0.95, 1.1))
            hours = distance / rng.uniform(55, 70) + rng.uniform(0.5, 2.5)
            ret = dep + timedelta(hours=hours)
            start_km = odometer[v.id]
            odometer[v.id] += distance
            t = Trip(vehicle_id=v.id, driver_id=drv.id, departure_at=dep, return_at=ret.replace(second=0, microsecond=0),
                     route_from=src, route_to=dst, purpose=rng.choice(PURPOSES), start_mileage=start_km,
                     end_mileage=odometer[v.id], status=TripStatus.COMPLETED.value)
            if rng.random() < 0.02:
                t.status, t.end_mileage, odometer[v.id] = TripStatus.CANCELLED.value, None, start_km
            session.add(t)
            busy_vehicle[v.id] = ret + timedelta(hours=1)
            busy_driver[drv.id] = ret + timedelta(hours=1)
            # заправка
            if t.status == TripStatus.COMPLETED.value and v.fuel_consumption and (distance > 200 or rng.random() < 0.35):
                liters = round(distance * v.fuel_consumption / 100 * rng.uniform(0.9, 1.15), 1)
                price = round({"diesel": 54.9, "petrol": 57.4, "hybrid": 57.4, "lpg": 31.5}.get(v.fuel_type, 55)
                              * rng.uniform(0.97, 1.05), 2)
                session.add(Expense(vehicle_id=v.id, category=ExpenseCategory.FUEL.value, amount=round(liters * price, 2),
                                    liters=liters, price_per_liter=price, odometer=odometer[v.id], expense_date=ret.date(),
                                    provider=rng.choice(["WOG", "ОККО", "SOCAR", "UPG"]), description=f"Заправка {liters:g} л"))
            elif t.status == TripStatus.COMPLETED.value and v.fuel_type == "electric" and rng.random() < 0.5:
                session.add(Expense(vehicle_id=v.id, category=ExpenseCategory.FUEL.value,
                                    amount=round(distance * 0.18 * 9.5, 2), liters=round(distance * 0.18, 1),
                                    price_per_liter=9.5, expense_date=ret.date(), provider="Зарядна станція",
                                    description="Зарядка (кВт·год)"))
        if day.day == 1:
            for v in vehicles:
                if rng.random() < 0.3:
                    session.add(Expense(vehicle_id=v.id, category=ExpenseCategory.OTHER.value,
                                        amount=round(rng.uniform(250, 1800), 2), expense_date=day,
                                        description=rng.choice(["Мийка та хімчистка", "Паркування", "Платна дорога",
                                                                "Автоаксесуари"])))
        # планове ТО кожні ~10 000 км
        for v in vehicles:
            if odometer[v.id] - service_km[v.id] >= service_due[v.id] and offset > 1:
                cost = round(rng.uniform(3500, 9500), 2)
                provider = rng.choice(SERVICES)
                m = Maintenance(vehicle_id=v.id, maintenance_type=MaintenanceType.SCHEDULED.value,
                                status=MaintenanceStatus.COMPLETED.value, scheduled_date=day, completed_date=day,
                                mileage_at_service=odometer[v.id], cost=cost, service_provider=provider,
                                description="Заміна оливи, фільтрів, перевірка ходової")
                session.add(m)
                session.flush()
                session.add(Expense(vehicle_id=v.id, category=ExpenseCategory.MAINTENANCE.value, amount=cost,
                                    expense_date=day, maintenance_id=m.id, provider=provider, odometer=odometer[v.id],
                                    description="Планове ТО: заміна оливи, фільтрів"))
                service_km[v.id] = odometer[v.id]
                service_due[v.id] = rng.randint(8800, 9900)
                v.last_service_mileage, v.last_service_date = odometer[v.id], day
    for v in vehicles:
        v.mileage = odometer[v.id]

    # --- ТО: історія та плани ---
    for v in vehicles:
        if rng.random() < 0.55:
            when = start_day + timedelta(days=rng.randint(5, 170))
            cost = round(rng.uniform(1800, 24000), 2)
            work = rng.choice(["Заміна гальмівних колодок", "Ремонт підвіски", "Заміна зчеплення",
                               "Ремонт кондиціонера", "Заміна акумулятора", "Ремонт електропроводки"])
            m = Maintenance(vehicle_id=v.id, maintenance_type=MaintenanceType.REPAIR.value,
                            status=MaintenanceStatus.COMPLETED.value, scheduled_date=when, completed_date=when,
                            cost=cost, service_provider=rng.choice(SERVICES), description=work)
            session.add(m)
            session.flush()
            session.add(Expense(vehicle_id=v.id, category=ExpenseCategory.REPAIR.value, amount=cost, expense_date=when,
                                maintenance_id=m.id, provider=m.service_provider, description=f"Ремонт: {work}"))
        if rng.random() < 0.5:
            when = start_day + timedelta(days=rng.choice([10, 160]))
            session.add(Maintenance(vehicle_id=v.id, maintenance_type=MaintenanceType.TIRES.value,
                                    status=MaintenanceStatus.COMPLETED.value, scheduled_date=when, completed_date=when,
                                    cost=1600, service_provider="Шиномонтаж «Колесо»", description="Сезонна заміна шин"))
            session.add(Expense(vehicle_id=v.id, category=ExpenseCategory.MAINTENANCE.value, amount=1600,
                                expense_date=when, provider="Шиномонтаж «Колесо»", description="Сезонна заміна шин"))
        # страхування (поліс ОСЦПВ + КАСКО для частини)
        paid = v.insurance_expiry - timedelta(days=365)
        session.add(Expense(vehicle_id=v.id, category=ExpenseCategory.INSURANCE.value,
                            amount=round(rng.uniform(1800, 3200), 2), expense_date=min(paid, today),
                            policy_number=f"ЕР-{rng.randint(10_000_000, 99_999_999)}", valid_until=v.insurance_expiry,
                            provider=rng.choice(["ARX", "Уніка", "ТАС", "PZU Україна"]), description="Поліс ОСЦПВ"))
        if v.vehicle_type in ("car", "pickup") and rng.random() < 0.7:
            session.add(Expense(vehicle_id=v.id, category=ExpenseCategory.INSURANCE.value,
                                amount=round(rng.uniform(14000, 32000), 2),
                                expense_date=today - timedelta(days=rng.randint(10, 170)),
                                policy_number=f"КАСКО-{rng.randint(100_000, 999_999)}",
                                valid_until=today + timedelta(days=rng.randint(190, 355)),
                                provider=rng.choice(["ARX", "Уніка", "ТАС"]), description="Поліс КАСКО"))

    # великий пробіг від ТО у двох авто
    vehicles[0].last_service_mileage = vehicles[0].mileage - 10_450
    vehicles[4].last_service_mileage = vehicles[4].mileage - 9_300

    # заплановане ТО
    plan = [(vehicles[0], MaintenanceType.SCHEDULED, 2, "Планове ТО-150 000"),
            (vehicles[11], MaintenanceType.REPAIR, 4, "Діагностика та ремонт ходової"),
            (vehicles[7], MaintenanceType.INSPECTION, 1, "Обов'язковий технічний контроль"),
            (vehicles[5], MaintenanceType.TIRES, 12, "Сезонна заміна шин"),
            (vehicles[2], MaintenanceType.DIAGNOSTICS, 20, "Комп'ютерна діагностика гібридної системи")]
    for v, mtype, days, desc in plan:
        session.add(Maintenance(vehicle_id=v.id, maintenance_type=mtype.value, status=MaintenanceStatus.PLANNED.value,
                                scheduled_date=today + timedelta(days=days), description=desc,
                                service_provider=rng.choice(SERVICES), cost=0))
    # одне ТО виконується зараз
    session.add(Maintenance(vehicle_id=vehicles[8].id, maintenance_type=MaintenanceType.REPAIR.value,
                            status=MaintenanceStatus.IN_PROGRESS.value, scheduled_date=today,
                            description="Заміна ременя ГРМ", service_provider="Сервіс «Дизель Плюс»", cost=0))
    vehicles[8].status = VehicleStatus.MAINTENANCE.value

    # активні поїздки: дві в дорозі, три заплановані
    session.flush()
    for v, drv, (src, dst, _), hours_ago in ((vehicles[1], drivers[0], ROUTES[0], 3), (vehicles[6], drivers[3], ROUTES[3], 1)):
        session.add(Trip(vehicle_id=v.id, driver_id=drv.id, departure_at=now - timedelta(hours=hours_ago),
                         route_from=src, route_to=dst, purpose="Доставка замовлення", start_mileage=v.mileage,
                         status=TripStatus.IN_PROGRESS.value))
        v.status = VehicleStatus.ON_TRIP.value
    tomorrow = datetime.combine(today + timedelta(days=1), datetime.min.time())
    for v, drv, (src, dst, km), h in ((vehicles[4], drivers[1], ROUTES[1], 8), (vehicles[5], drivers[4], ROUTES[4], 9),
                                      (vehicles[3], drivers[6], ROUTES[9], 7)):
        session.add(Trip(vehicle_id=v.id, driver_id=drv.id, departure_at=tomorrow + timedelta(hours=h),
                         return_at=tomorrow + timedelta(hours=h + km * 2 / 60 + 1), route_from=src, route_to=dst,
                         purpose=rng.choice(PURPOSES), start_mileage=v.mileage, status=TripStatus.PLANNED.value))
    session.commit()


def seed_if_empty() -> bool:
    session = Database().session()
    try:
        if session.query(Vehicle).count():
            return False
        seed(session)
        return True
    finally:
        session.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Заповнення БД демо-даними")
    parser.add_argument("--reset", action="store_true", help="видалити всі дані та створити заново")
    args = parser.parse_args()
    db = Database()
    if args.reset:
        db.drop_schema()
    db.create_schema()
    print("Демо-дані створено" if seed_if_empty() else "БД вже містить дані (використайте --reset)")


if __name__ == "__main__":
    main()
