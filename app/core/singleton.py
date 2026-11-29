"""GoF Singleton — метаклас, що гарантує єдиний екземпляр класу (потокобезпечно)."""
from __future__ import annotations

import threading
from typing import Any


class SingletonMeta(type):
    """Метаклас-одинак. Класи з `metaclass=SingletonMeta` мають рівно один екземпляр."""

    _instances: dict[type, Any] = {}
    _lock = threading.Lock()

    def __call__(cls, *args: Any, **kwargs: Any) -> Any:
        if cls not in cls._instances:
            with cls._lock:
                if cls not in cls._instances:
                    cls._instances[cls] = super().__call__(*args, **kwargs)
        return cls._instances[cls]

    @classmethod
    def reset(mcs, cls: type) -> None:
        """Скидає екземпляр (використовується в тестах)."""
        mcs._instances.pop(cls, None)
