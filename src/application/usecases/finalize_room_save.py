from dataclasses import dataclass
from datetime import datetime

from application.ports.gateways import (
    DocumentDraftGateway,
    DocumentVersionQueryGateway,
    DocumentVersionWriteGateway,
    RoomSaveChoice,
    SaveToCurrentRoomSaveChoice,
)
from domain.ports import DocumentVersionIdGenerator
from domain.services import DocumentVersionService
from domain.entities import DocumentLocation, DocumentVersion
from domain.value_objects.id import DocumentVersionId


@dataclass(frozen=True)
class FinalizeRoomSaveRequest:
    location: DocumentLocation
    snapshot: bytes
    now: datetime


@dataclass(frozen=True)
class FinalizeRoomSaveResult:
    choice: RoomSaveChoice
    version: DocumentVersion | None


class FinalizeRoomSaveUsecase:
    def __init__(
        self,
        draft_gateway: DocumentDraftGateway,
        version_write_gateway: DocumentVersionWriteGateway,
        version_query_gateway: DocumentVersionQueryGateway,
        version_service: DocumentVersionService,
        version_id_generator: DocumentVersionIdGenerator,
    ) -> None:
        self._draft_gateway = draft_gateway
        self._version_write_gateway = version_write_gateway
        self._version_query_gateway = version_query_gateway
        self._version_service = version_service
        self._version_id_generator = version_id_generator

    async def __call__(
        self,
        request: FinalizeRoomSaveRequest,
    ) -> FinalizeRoomSaveResult:
        choice = await self._draft_gateway.pull_room_save(request.location)
        effective_choice = choice or SaveToCurrentRoomSaveChoice()
        if isinstance(effective_choice, SaveToCurrentRoomSaveChoice):
            version = await self._save_to_current(request)
            return FinalizeRoomSaveResult(choice=effective_choice, version=version)
        version = await self._save_as_new_version(
            request=request,
            version_name=effective_choice.version_name or "Untitled version",
        )
        return FinalizeRoomSaveResult(choice=effective_choice, version=version)

    async def _save_to_current(
        self,
        request: FinalizeRoomSaveRequest,
    ) -> DocumentVersion | None:
        current_version = await self._version_query_gateway.get_current_version(
            request.location
        )
        if current_version is None:
            await self._version_write_gateway.write_current(
                request.location,
                request.snapshot,
                None,
            )
            await self._draft_gateway.write_state(
                request.location,
                self._version_service.extract_state_vector(request.snapshot),
                None,
            )
            return None

        updated_version = self._version_service.create_version(
            document_id=request.location.element_id,
            version=DocumentVersionId(current_version.id_),
            name=current_version.name,
            current_snapshot=request.snapshot,
            previous_state=current_version.state_vector,
            now=request.now,
        )
        await self._version_write_gateway.write_version(request.location, updated_version)
        await self._version_write_gateway.write_current(
            request.location,
            request.snapshot,
            updated_version,
        )
        await self._draft_gateway.write_state(
            request.location,
            updated_version.state_vector,
            updated_version.id_,
        )
        return updated_version

    async def _save_as_new_version(
        self,
        request: FinalizeRoomSaveRequest,
        version_name: str,
    ) -> DocumentVersion:
        previous_state = await self._draft_gateway.get_state_vector(request.location)
        version = self._version_service.create_version(
            document_id=request.location.element_id,
            version=self._version_id_generator(),
            name=version_name,
            current_snapshot=request.snapshot,
            previous_state=previous_state,
            now=request.now,
        )
        await self._version_write_gateway.write_version(request.location, version)
        await self._version_write_gateway.write_current(
            request.location,
            request.snapshot,
            version,
        )
        await self._draft_gateway.write_state(
            request.location,
            version.state_vector,
            version.id_,
        )
        return version
