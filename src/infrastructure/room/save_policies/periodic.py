# infrastructure/save_policies/periodic.py
import asyncio
import logging

from application.ports.room import SavePolicy, RoomRegistry
from application.services import RoomSaver
from domain.value_objects import Location

logger = logging.getLogger(__name__)


class PeriodicSavePolicy(SavePolicy):

    def __init__(
        self,
        room_saver: RoomSaver,
        registry: RoomRegistry,
        interval: float = 30.0,
        max_concurrent: int = 20,
    ) -> None:
        self._saver = room_saver
        self._registry = registry
        self._interval = interval
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._task: asyncio.Task | None = None

    async def start(self) -> None:
        self._task = asyncio.create_task(self._loop(), name="periodic-save")

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def on_room_modified(self, location: Location) -> None:
        pass

    async def on_room_closed(self, location: Location) -> None:
        pass

    async def _loop(self) -> None:
        while True:
            await asyncio.sleep(self._interval)
            await self._save_all_dirty()

    async def _save_all_dirty(self) -> None:
        tasks: list[asyncio.Task] = []

        for path, room in self._registry.get_all().items():  # get_all now returns dict
            if not room.is_dirty:
                continue

            location = self._registry.get_location(path)  # uses get_location
            if location is None:
                continue

            task = asyncio.create_task(
                self._save_with_limit(location),
                name=f"periodic-{path}",
            )
            tasks.append(task)

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _save_with_limit(self, location: Location) -> None:
        """Семафор не даёт открыть 1000 соединений к MinIO разом."""
        async with self._semaphore:
            await self._saver.save_if_dirty(location)
