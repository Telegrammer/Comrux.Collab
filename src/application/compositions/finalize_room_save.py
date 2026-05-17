import logging

from application.ports.gateways import (
    RoomSaveChoiceVisitor,
    SaveAsNewVersionRoomSaveChoice,
    SaveToCurrentRoomSaveChoice,
)
from application.usecases import FinalizeRoomSaveRequest, FinalizeRoomSaveResult
from application.usecases.finalize_room_save import FinalizeRoomSaveUsecase

logger = logging.getLogger(__name__)


class _FinalizeRoomSaveLogVisitor(RoomSaveChoiceVisitor[None]):
    def __init__(self, result: FinalizeRoomSaveResult, full_path: str) -> None:
        self._result = result
        self._full_path = full_path

    async def visit_save_to_current(
        self,
        choice: SaveToCurrentRoomSaveChoice,
    ) -> None:
        if self._result.version is not None:
            logger.info(
                "Current version %s saved: %s",
                self._result.version.id_,
                self._full_path,
            )
        else:
            logger.info("Current snapshot saved: %s", self._full_path)

    async def visit_save_as_new_version(
        self,
        choice: SaveAsNewVersionRoomSaveChoice,
    ) -> None:
        if self._result.version is not None:
            logger.info(
                "New version %s saved: %s",
                self._result.version.id_,
                self._full_path,
            )


class FinalizeRoomSaveComposition:
    def __init__(self, usecase: FinalizeRoomSaveUsecase) -> None:
        self._usecase = usecase

    async def __call__(
        self,
        request: FinalizeRoomSaveRequest,
    ) -> FinalizeRoomSaveResult:
        logger.info("Room empty: %s - finalizing save", request.location.full_path)
        result = await self._usecase(request)
        await result.choice.accept(
            _FinalizeRoomSaveLogVisitor(result, request.location.full_path),
        )
        return result
