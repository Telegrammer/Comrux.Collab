# infrastructure/save_policies/debounce.py
import asyncio
import logging
import time

from application.services import RoomSaver
from application.ports.room import SavePolicy
from domain.value_objects import Location

logger = logging.getLogger(__name__)


class DebounceSavePolicy(SavePolicy):
    """
    Вместо пересоздания таска на каждое нажатие клавиши:
      - обновляем timestamp последнего изменения
      - один фоновый таск per room проверяет "прошло ли delay с последнего изменения"

    1000 юзеров × 10 нажатий/сек = 10000 обновлений dict/сек (наносекунды)
    вместо 10000 create_task+cancel/сек
    """

    def __init__(
        self,
        room_saver: RoomSaver,
        delay: float = 5.0,
        check_interval: float = 1.0,
    ) -> None:
        self._saver = room_saver
        self._delay = delay
        self._check_interval = check_interval

        # path → monotonic timestamp последнего изменения
        self._last_modified: dict[str, float] = {}
        # path → таск-наблюдатель (один per room, живёт пока комната активна)
        self._watchers: dict[str, asyncio.Task] = {}

    async def start(self) -> None:
        pass

    async def stop(self) -> None:
        for task in self._watchers.values():
            task.cancel()
        if self._watchers:
            await asyncio.gather(
                *self._watchers.values(),
                return_exceptions=True,
            )
        self._watchers.clear()
        self._last_modified.clear()

    async def on_room_modified(self, location: Location) -> None:
        key = location.full_path
        self._last_modified[key] = time.monotonic()
        if key not in self._watchers:
            self._watchers[key] = asyncio.create_task(
                self._watch(location),
                name=f"debounce-{key}",
            )

    async def on_room_closed(self, location: Location) -> None:
        key = location.full_path
        self._last_modified.pop(key, None)
        task = self._watchers.pop(key, None)
        if task is not None:
            task.cancel()

    async def _watch(self, location: Location) -> None:

        key = location.full_path

        try:
            while True:
                await asyncio.sleep(self._check_interval)

                last = self._last_modified.get(key)
                if last is None:
                    break  # комната закрыта

                elapsed = time.monotonic() - last
                if elapsed >= self._delay:
                    # тишина >= delay секунд — сохраняем
                    saved = await self._saver.save_if_dirty(location)
                    if saved:
                        logger.debug("Debounce saved: %s", key)
                    self._last_modified.pop(key, None)
                    break
                # иначе — ещё рано, крутимся дальше
        except asyncio.CancelledError:
            pass
        finally:
            self._watchers.pop(key, None)
