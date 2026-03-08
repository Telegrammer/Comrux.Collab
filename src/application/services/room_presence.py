import logging

from application.ports.presence import PresenceTracker
from application.ports.room.events import (
    ClientJoinedEvent,
    ClientLeftEvent,
    RoomEmptyEvent,
    RoomModifiedEvent,
    RoomEventListener,
)

logger = logging.getLogger(__name__)


class RoomPresenceHandler(RoomEventListener):

    def __init__(self, presence: PresenceTracker) -> None:
        self._presence = presence

    async def on_client_joined(self, event: ClientJoinedEvent) -> None:
        await self._presence.add(event.location, event.actor)
        logger.info(
            "%s (%s) joined %s",
            event.actor.name,
            event.actor.type,
            event.location.full_path,
        )

    async def on_client_left(self, event: ClientLeftEvent) -> None:
        await self._presence.remove(event.location, event.actor.id)
        logger.info(
            "%s (%s) left %s",
            event.actor.name,
            event.actor.type,
            event.location.full_path,
        )

    async def on_room_empty(self, event: RoomEmptyEvent) -> None:
        pass

    async def on_room_modified(self, event: RoomModifiedEvent) -> None:
        pass
