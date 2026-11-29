"""Залежності FastAPI (Dependency Injection): сесія БД, сервіси, перевірка прав адміністратора."""
from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.core.errors import AuthError
from app.core.security import verify_token

S = TypeVar("S")


def provide(service_cls: Callable[[Session], S]) -> Callable[[Session], S]:
    """Створює залежність, що інжектить сервіс із сесією поточного запиту."""

    def _factory(session: Session = Depends(get_session)) -> S:
        return service_cls(session)

    return _factory


def require_admin(authorization: str | None = Header(default=None)) -> None:
    token = (authorization or "").removeprefix("Bearer ").strip()
    if not token or not verify_token(token):
        raise AuthError("Потрібна авторизація адміністратора")
