import logging
from domain.value_objects import Location
from application.ports.room import (
    ClientLeftEvent,
    RoomEmptyEvent,
    RoomModifiedEvent,
    RoomEventListener,
    RoomEventPublisher,
    RoomEvent,
)

logger = logging.getLogger(__name__)


class InMemoryRoomEventPublisher(RoomEventPublisher):
    def __init__(self) -> None:
        self._listeners: list[RoomEventListener] = []

    def subscribe(self, listener: RoomEventListener) -> None:
        self._listeners.append(listener)

    async def publish_client_left(self, location: Location) -> None:
        event = ClientLeftEvent(location)
        await self.publish(event)

    async def publish_room_empty(self, location: Location) -> None:
        event = RoomEmptyEvent(location)
        await self.publish(event)

    async def publish_room_modified(self, location: Location) -> None:
        event = RoomModifiedEvent(location)
        await self.publish(event)

    async def publish(self, event: RoomEvent) -> None:
        for listener in self._listeners:
            try:
                await event.accept(listener)
            except Exception:
                logger.exception("Listener failed for %s", type(event).__name__)
