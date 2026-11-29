"""Просте підписане токен-посвідчення адміністратора (HMAC-SHA256)."""
from __future__ import annotations

import base64
import hashlib
import hmac
import time

from app.core.config import AppConfig
from app.core.errors import AuthError


def _sign(data: str) -> str:
    key = AppConfig().secret_key.encode()
    return hmac.new(key, data.encode(), hashlib.sha256).hexdigest()


def issue_token(password: str) -> str:
    cfg = AppConfig()
    if not hmac.compare_digest(password, cfg.admin_password):
        raise AuthError("Невірний пароль адміністратора")
    expires = int(time.time()) + cfg.token_ttl_hours * 3600
    payload = f"admin:{expires}"
    return base64.urlsafe_b64encode(f"{payload}:{_sign(payload)}".encode()).decode()


def verify_token(token: str) -> bool:
    try:
        decoded = base64.urlsafe_b64decode(token.encode()).decode()
        role, expires, signature = decoded.split(":")
    except Exception:  # noqa: BLE001
        return False
    payload = f"{role}:{expires}"
    return hmac.compare_digest(signature, _sign(payload)) and int(expires) > time.time()
