from dataclasses import dataclass

from domain.value_objects import Location
from domain.value_objects.actor import Actor
from application.ports.connection import Connection
from application.ports.room import Room
from application.ports.room.events import RoomEventPublisher


@dataclass
class ServeConnectionRequest:
    room: Room
    connection: Connection
    location: Location
    actor: Actor


class ServeConnectionUsecase:

    def __init__(self, event_publisher: RoomEventPublisher) -> None:
        self._events: RoomEventPublisher = event_publisher

    async def __call__(self, request: ServeConnectionRequest) -> None:
        await self._events.publish_client_joined(
            request.location,
            request.actor,
        )
        try:
            await request.room.handle_connection(request.connection)
        finally:

            await self._events.publish_client_left(
                request.location,
                request.actor,
            )
