import asyncio
from contextlib import suppress

import y_py as Y
from ypy_websocket import YRoom

from domain.value_objects import Location
from application.ports.room import RoomEventPublisher
from application.ports.connection import Connection


class YpyRoom:
    def __init__(
        self,
        yroom: YRoom,
        location: Location,
        event_publisher: RoomEventPublisher,
    ) -> None:
        self._yroom = yroom
        self._location = location
        self._events = event_publisher

        self._dirty = False                  

        self._start_lock = asyncio.Lock()
        self._start_task: asyncio.Task | None = None 

        self._sub = yroom.ydoc.observe_after_transaction(
            lambda _: self._on_change(),
        )


    def _on_change(self) -> None:
        self._dirty = True

        asyncio.get_running_loop().create_task(
            self._events.publish_room_modified(self._location),
        )

    async def _ensure_started(self) -> None:

        if self._start_task is not None:
            await self._yroom.started.wait()
            return

        async with self._start_lock:
            if self._start_task is None:
                self._start_task = asyncio.create_task(self._yroom.start())

        await self._yroom.started.wait()

    @property
    def is_empty(self) -> bool:
        return len(self._yroom.clients) == 0

    @property
    def is_dirty(self) -> bool:
        return self._dirty

    def mark_clean(self) -> None:
        self._dirty = False

    async def handle_connection(self, connection: Connection) -> None:
        await self._ensure_started()
        await self._yroom.serve(connection)

    async def get_snapshot(self) -> bytes:
        return Y.encode_state_as_update(self._yroom.ydoc)

    async def close(self) -> None:
        if self._start_task is None:
            return

        self._yroom.stop()

        with suppress(Exception):
            await self._start_task

        self._start_task = None
        self._sub = None        
