import logging

from domain.value_objects import Location
from domain.value_objects.actor import Actor
from application.ports.room import (
    ClientJoinedEvent,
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

    async def publish_client_joined(
        self,
        location: Location,
        actor: Actor,
    ) -> None:
        await self._publish(ClientJoinedEvent(location=location, actor=actor))

    async def publish_client_left(
        self,
        location: Location,
        actor: Actor,
    ) -> None:
        await self._publish(ClientLeftEvent(location=location, actor=actor))

    async def publish_room_empty(self, location: Location) -> None:
        await self._publish(RoomEmptyEvent(location=location))

    async def publish_room_modified(self, location: Location) -> None:
        await self._publish(RoomModifiedEvent(location=location))

    async def _publish(self, event: RoomEvent) -> None:
        for listener in self._listeners:
            try:
                await event.accept(listener)
            except Exception:
                logger.exception(
                    "Listener %s failed for %s",
                    type(listener).__name__,
                    type(event).__name__,
                )
