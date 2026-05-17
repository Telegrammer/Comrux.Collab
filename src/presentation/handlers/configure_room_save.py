from pydantic import UUID4

from application.ports.gateways import RoomSaveAction
from application.usecases import (
    ConfigureRoomSaveRequest,
    ConfigureRoomSaveUsecase,
)


class ConfigureRoomSaveHandler:

    def __init__(self, usecase: ConfigureRoomSaveUsecase) -> None:
        self._usecase = usecase

    async def __call__(
        self,
        group_id: UUID4,
        content_id: UUID4,
        action: RoomSaveAction,
        version_name: str | None,
    ) -> None:
        await self._usecase(
            ConfigureRoomSaveRequest.from_primitives(
                group_id=str(group_id),
                content_id=str(content_id),
                action=action.value,
                version_name=version_name,
            )
        )
