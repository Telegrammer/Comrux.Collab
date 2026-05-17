from dataclasses import dataclass

from application.exceptions import InvalidRoomSaveChoiceError
from application.ports.gateways import (
    DocumentDraftGateway,
    RoomSaveAction,
    RoomSaveChoice,
)
from domain.entities import DocumentLocation
from domain.value_objects.id import DocumentGroupId, DocumentId


@dataclass
class ConfigureRoomSaveRequest:
    group_id: DocumentGroupId
    content_id: DocumentId
    action: RoomSaveAction
    version_name: str | None

    @classmethod
    def from_primitives(
        cls,
        group_id: str,
        content_id: str,
        action: str,
        version_name: str | None = None,
    ) -> "ConfigureRoomSaveRequest":
        normalized_name = None if version_name is None else version_name.strip()
        room_save_action = RoomSaveAction(action)
        return cls(
            group_id=DocumentGroupId(group_id),
            content_id=DocumentId(content_id),
            action=room_save_action,
            version_name=normalized_name,
        )


class ConfigureRoomSaveUsecase:

    def __init__(self, draft_gateway: DocumentDraftGateway) -> None:
        self._draft_gateway = draft_gateway

    async def __call__(self, request: ConfigureRoomSaveRequest) -> None:
        if (
            request.action is RoomSaveAction.SAVE_AS_NEW_VERSION
            and not request.version_name
        ):
            raise InvalidRoomSaveChoiceError("Version name is required")
        location = DocumentLocation(
            element_id=request.content_id,
            group_id=request.group_id,
        )
        await self._draft_gateway.stage_room_save(
            location,
            RoomSaveChoice.from_action(
                action=request.action,
                version_name=request.version_name,
            ),
        )
