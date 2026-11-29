"""Конфігурація застосунку (Singleton). Значення читаються зі змінних середовища."""
from __future__ import annotations

import os
from pathlib import Path

from app.core.singleton import SingletonMeta

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class AppConfig(metaclass=SingletonMeta):
    def __init__(self) -> None:
        self.app_name: str = "FleetPilot — Система управління автопарком"
        self.database_url: str = os.getenv("FLEET_DB_URL", f"sqlite:///{(BASE_DIR / 'fleet.db').as_posix()}")
        self.admin_password: str = os.getenv("FLEET_ADMIN_PASSWORD", "admin")
        self.secret_key: str = os.getenv("FLEET_SECRET_KEY", "fleetpilot-dev-secret-change-me")
        self.token_ttl_hours: int = int(os.getenv("FLEET_TOKEN_TTL_HOURS", "12"))
        self.seed_demo_data: bool = os.getenv("FLEET_SEED", "1") == "1"
        self.static_dir: Path = BASE_DIR / "static"
