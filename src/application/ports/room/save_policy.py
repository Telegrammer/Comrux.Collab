# application/ports/save_policy.py
from __future__ import annotations

from abc import ABC, abstractmethod

from domain.value_objects import Location


class SavePolicy(ABC):
    """Стратегия автоматического сохранения."""

    @abstractmethod
    async def start(self) -> None: ...

    @abstractmethod
    async def stop(self) -> None: ...

    @abstractmethod
    async def on_room_modified(self, location: Location) -> None:
        """Вызывается при каждом изменении комнаты."""

    @abstractmethod
    async def on_room_closed(self, location: Location) -> None:
        """Очистка таймеров/состояния при закрытии комнаты."""
