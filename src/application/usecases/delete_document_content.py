from dataclasses import dataclass
from typing import TypedDict

from application.ports.gateways import DocumentDraftGateway, DocumentVersionWriteGateway
from application.ports.room import RoomRegistry
from domain.entities import DocumentLocation
from domain.value_objects.id import DocumentGroupId, DocumentId


@dataclass
class DeleteDocumentContentRequest:

    group_id: DocumentGroupId
    content_ids: list[DocumentId]

    @classmethod
    def from_primitives(
        cls,
        group: str,
        content_ids: list[str],
    ) -> "DeleteDocumentContentRequest":
        unique_content_ids = list(dict.fromkeys(content_ids))
        return cls(
            group_id=DocumentGroupId(group),
            content_ids=[DocumentId(content_id) for content_id in unique_content_ids],
        )


class DeleteDocumentContentResponse(TypedDict):
    deleted_count: int


class DeleteDocumentContentUsecase:

    def __init__(
        self,
        draft_gateway: DocumentDraftGateway,
        version_write_gateway: DocumentVersionWriteGateway,
        room_registry: RoomRegistry,
    ):
        self._draft_gateway: DocumentDraftGateway = draft_gateway
        self._version_write_gateway: DocumentVersionWriteGateway = version_write_gateway
        self._room_registry: RoomRegistry = room_registry

    async def __call__(
        self,
        request: DeleteDocumentContentRequest,
    ) -> DeleteDocumentContentResponse:
        locations: list[DocumentLocation] = []

        for content_id in request.content_ids:
            location = DocumentLocation(content_id, request.group_id)
            room = await self._room_registry.get(location)
            if room is not None:
                await room.close()
            await self._room_registry.remove(location)
            locations.append(location)

        await self._draft_gateway.delete_documents(locations)
        await self._version_write_gateway.delete_documents(locations)
        return DeleteDocumentContentResponse(deleted_count=len(locations))
