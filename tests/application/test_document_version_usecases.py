"""Этот тест усиливает protection, refactor-resistance и fast feedback для сценариев управления версиями документа.
target_file: tests/application/test_document_version_usecases.py — проверка list/select/create/configure use case-ов для новых операций версий.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from application.exceptions import (
    DocumentNotFoundError,
    DocumentVersionNotFoundError,
    InvalidRoomSaveChoiceError,
)
from application.ports.gateways import (
    DocumentDraftGateway,
    DocumentVersionQueryGateway,
    DocumentVersionWriteGateway,
    RoomSaveAction,
    RoomSaveChoice,
    SaveAsNewVersionRoomSaveChoice,
    SaveToCurrentRoomSaveChoice,
)
from application.usecases import (
    ConfigureRoomSaveRequest,
    ConfigureRoomSaveUsecase,
    CreateDocumentVersionRequest,
    CreateDocumentVersionUsecase,
    FinalizeRoomSaveRequest,
    FinalizeRoomSaveUsecase,
    ListDocumentVersionsRequest,
    ListDocumentVersionsUsecase,
    SelectDocumentVersionRequest,
    SelectDocumentVersionUsecase,
)
from domain.ports import CRDTCodec
from domain.services import DocumentVersionService
from domain.entities import Document, DocumentLocation, DocumentVersion
from domain.value_objects.id import DocumentGroupId, DocumentId, DocumentVersionId


class FixedClock:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now


class FakeCRDTCodec(CRDTCodec):
    def compute_delta(self, snapshot: bytes, previous_state: bytes | None) -> bytes:
        del previous_state
        return snapshot

    def extract_state_vector(self, snapshot: bytes) -> bytes:
        return b"sv:" + snapshot


class FakeVersionIdGenerator:
    def __call__(self) -> DocumentVersionId:
        return DocumentVersionId("550e8400-e29b-41d4-a716-446655440999")


class FakePublishedDocumentQueryGateway:
    def __init__(self, document: Document | None) -> None:
        self._document = document

    async def by_location(self, location: DocumentLocation) -> Document | None:
        del location
        return self._document

    async def by_group(
        self,
        group_id: DocumentGroupId,
    ) -> list[Document] | None:
        del group_id
        return None


class FakeDocumentDraftGateway(DocumentDraftGateway):
    def __init__(
        self,
        pulled_room_save_choice: RoomSaveChoice | None = None,
    ) -> None:
        self._pulled_room_save_choice = pulled_room_save_choice
        self.room_save_choice: RoomSaveChoice | None = None
        self.state_vector: bytes | None = None
        self.current_version_id: DocumentVersionId | str | None = None

    async def save_draft(self, location: DocumentLocation, snapshot: bytes) -> None:
        del location
        del snapshot

    async def discard_draft(self, location: DocumentLocation) -> None:
        del location

    async def save_current(
        self,
        location: DocumentLocation,
        snapshot: bytes,
        now: datetime,
    ) -> DocumentVersion | None:
        del location
        self.saved_current_snapshot = snapshot
        self.saved_current_at = now
        return self._selected_version

    async def save_as_new_version(
        self,
        location: DocumentLocation,
        snapshot: bytes,
        version_name: str,
        now: datetime,
    ) -> DocumentVersion:
        del location
        del now
        self.created_name = version_name
        self.created_snapshot = snapshot
        assert self._created_version is not None
        return self._created_version

    async def select_current_version(
        self,
        location: DocumentLocation,
        version_id: DocumentVersionId,
    ) -> DocumentVersion | None:
        del location
        self.selected_version_id = version_id
        return self._selected_version

    async def stage_room_save(
        self,
        location: DocumentLocation,
        choice: RoomSaveChoice,
    ) -> None:
        del location
        self.room_save_choice = choice

    async def pull_room_save(
        self,
        location: DocumentLocation,
    ) -> RoomSaveChoice | None:
        del location
        return self._pulled_room_save_choice

    async def get_state_vector(self, location: DocumentLocation) -> bytes | None:
        del location
        return self.state_vector

    async def write_state(
        self,
        location: DocumentLocation,
        state_vector: bytes,
        current_version_id: DocumentVersionId | str | None,
    ) -> None:
        del location
        self.state_vector = state_vector
        self.current_version_id = current_version_id

    async def delete_documents(self, locations: list[DocumentLocation]) -> None:
        del locations


class FakeDocumentVersionWriteGateway(DocumentVersionWriteGateway):
    def __init__(self) -> None:
        self.versions: list[DocumentVersion] = []
        self.current_snapshot: bytes | None = None
        self.current_version: DocumentVersion | None = None

    async def write_version(
        self,
        location: DocumentLocation,
        version: DocumentVersion,
    ) -> None:
        del location
        self.versions.append(version)

    async def write_current(
        self,
        location: DocumentLocation,
        snapshot: bytes,
        version: DocumentVersion | None,
    ) -> None:
        del location
        self.current_snapshot = snapshot
        self.current_version = version

    async def delete_documents(self, locations: list[DocumentLocation]) -> None:
        del locations

    async def delete_group(self, group_id: str) -> None:
        del group_id


class FakeDocumentVersionQueryGateway(DocumentVersionQueryGateway):
    def __init__(
        self,
        versions: list[DocumentVersion],
        current_version: DocumentVersion | None,
    ) -> None:
        self._versions = versions
        self._current_version = current_version

    async def get_version(
        self,
        location: DocumentLocation,
        version_id: DocumentVersionId,
    ) -> DocumentVersion | None:
        del location
        for version in self._versions:
            if version.id_ == version_id:
                return version
        return None

    async def get_current_version(
        self,
        location: DocumentLocation,
    ) -> DocumentVersion | None:
        del location
        return self._current_version

    async def list_versions(
        self,
        location: DocumentLocation,
    ) -> list[DocumentVersion]:
        del location
        return self._versions


def _location() -> DocumentLocation:
    return DocumentLocation(
        element_id=DocumentId("43b91f90-1f44-4f5d-8cd0-bf2b63f13d8e"),
        group_id=DocumentGroupId("6d653010-7255-402f-90ca-4d28f6a02b39"),
    )


def _version(
    version_id: str,
    name: str,
    created_at: datetime,
) -> DocumentVersion:
    location = _location()
    return DocumentVersion(
        id_=DocumentVersionId(version_id),
        document=location.element_id,
        name=name,
        snapshot=b"snapshot",
        delta=b"delta",
        state_vector=b"state-vector",
        created_at=created_at,
    )


async def test_list_document_versions_usecase_returns_versions_and_current_id() -> None:
    location = _location()
    current_version = _version(
        "550e8400-e29b-41d4-a716-446655440011",
        "Current",
        datetime(2026, 3, 30, tzinfo=timezone.utc),
    )
    older_version = _version(
        "550e8400-e29b-41d4-a716-446655440012",
        "Older",
        datetime(2026, 3, 29, tzinfo=timezone.utc),
    )
    usecase = ListDocumentVersionsUsecase(
        query_gateway=FakeDocumentVersionQueryGateway(
            versions=[older_version, current_version],
            current_version=current_version,
        )
    )

    response = await usecase(
        ListDocumentVersionsRequest.from_primitives(
            group_id=location.group_id.value,
            content_id=location.element_id.value,
        )
    )

    assert response.current_version_id is not None
    assert response.current_version_id.value == current_version.id_
    assert [version.name for version in response.versions] == ["Older", "Current"]


async def test_select_document_version_usecase_raises_when_version_missing() -> None:
    location = _location()
    write_gateway = FakeDocumentVersionWriteGateway()
    usecase = SelectDocumentVersionUsecase(
        draft_gateway=FakeDocumentDraftGateway(),
        version_query_gateway=FakeDocumentVersionQueryGateway(
            versions=[],
            current_version=None,
        ),
        version_write_gateway=write_gateway,
    )

    with pytest.raises(
        DocumentVersionNotFoundError,
        match="Version not found",
    ):
        await usecase(
            SelectDocumentVersionRequest.from_primitives(
                group_id=location.group_id.value,
                content_id=location.element_id.value,
                version_id="550e8400-e29b-41d4-a716-446655440013",
            )
        )


async def test_create_document_version_usecase_saves_named_version_from_published_document() -> None:
    location = _location()
    created_at = datetime(2026, 3, 30, tzinfo=timezone.utc)
    created_version = _version(
        "550e8400-e29b-41d4-a716-446655440999",
        "Release",
        created_at,
    )
    document = Document(
        id_=location.element_id,
        location=location,
        current_version=None,
        content=b"published-content",
    )
    draft_gateway = FakeDocumentDraftGateway()
    write_gateway = FakeDocumentVersionWriteGateway()
    usecase = CreateDocumentVersionUsecase(
        document_gateway=FakePublishedDocumentQueryGateway(document=document),
        draft_gateway=draft_gateway,
        version_write_gateway=write_gateway,
        version_service=DocumentVersionService(FakeCRDTCodec()),
        version_id_generator=FakeVersionIdGenerator(),
        clock=FixedClock(created_at),
    )

    result = await usecase(
        CreateDocumentVersionRequest.from_primitives(
            group_id=location.group_id.value,
            content_id=location.element_id.value,
            name="Release",
        )
    )

    assert result.id_ == created_version.id_
    assert write_gateway.current_snapshot == b"published-content"
    assert write_gateway.current_version is not None
    assert write_gateway.current_version.name == "Release"
    assert draft_gateway.current_version_id == "550e8400-e29b-41d4-a716-446655440999"


async def test_create_document_version_usecase_raises_when_document_missing() -> None:
    location = _location()
    usecase = CreateDocumentVersionUsecase(
        document_gateway=FakePublishedDocumentQueryGateway(document=None),
        draft_gateway=FakeDocumentDraftGateway(),
        version_write_gateway=FakeDocumentVersionWriteGateway(),
        version_service=DocumentVersionService(FakeCRDTCodec()),
        version_id_generator=FakeVersionIdGenerator(),
        clock=FixedClock(datetime(2026, 3, 30, tzinfo=timezone.utc)),
    )

    with pytest.raises(
        DocumentNotFoundError,
        match=f"Document not found: {location.full_path}",
    ):
        await usecase(
            CreateDocumentVersionRequest.from_primitives(
                group_id=location.group_id.value,
                content_id=location.element_id.value,
                name="Release",
            )
        )


async def test_configure_room_save_usecase_validates_named_version_choice() -> None:
    location = _location()
    usecase = ConfigureRoomSaveUsecase(
        draft_gateway=FakeDocumentDraftGateway()
    )

    with pytest.raises(InvalidRoomSaveChoiceError, match="Version name is required"):
        await usecase(
            ConfigureRoomSaveRequest.from_primitives(
                group_id=location.group_id.value,
                content_id=location.element_id.value,
                action=RoomSaveAction.SAVE_AS_NEW_VERSION.value,
                version_name="",
            )
        )


async def test_configure_room_save_usecase_stages_save_to_current_choice() -> None:
    location = _location()
    draft_gateway = FakeDocumentDraftGateway()
    usecase = ConfigureRoomSaveUsecase(draft_gateway=draft_gateway)

    await usecase(
        ConfigureRoomSaveRequest.from_primitives(
            group_id=location.group_id.value,
            content_id=location.element_id.value,
            action=RoomSaveAction.SAVE_TO_CURRENT.value,
            version_name=None,
        )
    )

    assert draft_gateway.room_save_choice == SaveToCurrentRoomSaveChoice()


async def test_finalize_room_save_usecase_defaults_to_current_when_choice_missing() -> None:
    location = _location()
    saved_at = datetime(2026, 4, 1, tzinfo=timezone.utc)
    selected_version = _version(
        "550e8400-e29b-41d4-a716-446655440015",
        "Current",
        saved_at,
    )
    draft_gateway = FakeDocumentDraftGateway(
        pulled_room_save_choice=None,
    )
    write_gateway = FakeDocumentVersionWriteGateway()
    usecase = FinalizeRoomSaveUsecase(
        draft_gateway=draft_gateway,
        version_write_gateway=write_gateway,
        version_query_gateway=FakeDocumentVersionQueryGateway(
            versions=[selected_version],
            current_version=selected_version,
        ),
        version_service=DocumentVersionService(FakeCRDTCodec()),
        version_id_generator=FakeVersionIdGenerator(),
    )

    result = await usecase(
        FinalizeRoomSaveRequest(
            location=location,
            snapshot=b"room-snapshot",
            now=saved_at,
        )
    )

    assert result.choice == SaveToCurrentRoomSaveChoice()
    assert result.version is not None
    assert result.version.id_ == selected_version.id_
    assert result.version.name == selected_version.name
    assert write_gateway.current_snapshot == b"room-snapshot"
    assert write_gateway.current_version is not None
    assert write_gateway.current_version.id_ == selected_version.id_


async def test_finalize_room_save_usecase_executes_save_as_new_version_choice() -> None:
    location = _location()
    saved_at = datetime(2026, 4, 1, tzinfo=timezone.utc)
    created_version = _version(
        "550e8400-e29b-41d4-a716-446655440999",
        "Release",
        saved_at,
    )
    draft_gateway = FakeDocumentDraftGateway(
        pulled_room_save_choice=SaveAsNewVersionRoomSaveChoice(version_name="Release"),
    )
    write_gateway = FakeDocumentVersionWriteGateway()
    usecase = FinalizeRoomSaveUsecase(
        draft_gateway=draft_gateway,
        version_write_gateway=write_gateway,
        version_query_gateway=FakeDocumentVersionQueryGateway(
            versions=[],
            current_version=None,
        ),
        version_service=DocumentVersionService(FakeCRDTCodec()),
        version_id_generator=FakeVersionIdGenerator(),
    )

    result = await usecase(
        FinalizeRoomSaveRequest(
            location=location,
            snapshot=b"room-snapshot",
            now=saved_at,
        )
    )

    assert result.choice == SaveAsNewVersionRoomSaveChoice(version_name="Release")
    assert result.version is not None
    assert result.version.id_ == created_version.id_
    assert result.version.name == "Release"
    assert write_gateway.current_snapshot == b"room-snapshot"


async def test_finalize_room_save_usecase_uses_fallback_name_for_new_version_choice() -> None:
    location = _location()
    saved_at = datetime(2026, 4, 1, tzinfo=timezone.utc)
    created_version = _version(
        "550e8400-e29b-41d4-a716-446655440999",
        "Untitled version",
        saved_at,
    )
    draft_gateway = FakeDocumentDraftGateway(
        pulled_room_save_choice=SaveAsNewVersionRoomSaveChoice(version_name=None),
    )
    usecase = FinalizeRoomSaveUsecase(
        draft_gateway=draft_gateway,
        version_write_gateway=FakeDocumentVersionWriteGateway(),
        version_query_gateway=FakeDocumentVersionQueryGateway(
            versions=[],
            current_version=None,
        ),
        version_service=DocumentVersionService(FakeCRDTCodec()),
        version_id_generator=FakeVersionIdGenerator(),
    )

    await usecase(
        FinalizeRoomSaveRequest(
            location=location,
            snapshot=b"room-snapshot",
            now=saved_at,
        )
    )

    assert draft_gateway.current_version_id is not None
