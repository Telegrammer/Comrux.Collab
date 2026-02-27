import asyncio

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
        self._location: Location = location
        self._events = event_publisher
        self._dirty = False

        self._sub = yroom.ydoc.observe_after_transaction(
            lambda _: self._on_change(),
        )

    def _on_change(self) -> None:
        self._dirty = True
        # observe_after_transaction — sync callback, schedule async publish
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(
                self._events.publish_room_modified(self._location),
            )
        except RuntimeError:
            pass

    @property
    def is_empty(self) -> bool:
        return len(self._yroom.clients) == 0

    @property
    def is_dirty(self) -> bool:
        return self._dirty

    def mark_clean(self) -> None:
        self._dirty = False

    async def handle_connection(self, connection: Connection) -> None:
        await self._yroom.serve(connection)  # type: ignore[arg-type]

    async def get_snapshot(self) -> bytes:
        return Y.encode_state_as_update(self._yroom.ydoc)

    async def close(self) -> None:
        self._sub = None
