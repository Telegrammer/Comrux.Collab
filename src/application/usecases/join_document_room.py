from dataclasses import dataclass

from domain.entities.document import Document, DocumentLocation
from application.ports.gateways import EditableDocumentQueryGateway
from application.ports.room import RoomRegistry, RoomFactory, Room
from application.exceptions import DocumentNotFoundError


@dataclass
class JoinDocumentRoomRequest:
    location: DocumentLocation


class JoinDocumentRoomUsecase:

    def __init__(
        self,
        room_registry: RoomRegistry,
        room_factory: RoomFactory,
        document_gateway: EditableDocumentQueryGateway,
    ):
        self._room_registry: RoomRegistry = room_registry
        self._room_factory: RoomFactory = room_factory
        self._document_gateway: EditableDocumentQueryGateway = document_gateway

    async def __call__(self, request: JoinDocumentRoomRequest) -> Room:

        active_room: Room | None = await self._room_registry.get(request.location)
        if active_room is not None:
            return active_room

        document: Document | None = await self._document_gateway.by_location(
            request.location,
        )
        if document is None:
            raise DocumentNotFoundError(
                f"Document not found: {request.location.full_path}",
            )

        new_room: Room = self._room_factory.create_room(document)

        return await self._room_registry.register(
            request.location,
            new_room,
        )
