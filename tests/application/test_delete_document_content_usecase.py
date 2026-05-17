from domain.entities import DocumentLocation
from domain.value_objects.id import DocumentGroupId, DocumentId

from application.usecases import (
    DeleteDocumentContentRequest,
    DeleteDocumentContentUsecase,
)


class FakeRoom:
    def __init__(self, events: list[str], path: str) -> None:
        self._events = events
        self._path = path
        self.closed = False

    async def close(self) -> None:
        self.closed = True
        self._events.append(f"close:{self._path}")


class FakeRoomRegistry:
    def __init__(self, rooms: dict[str, FakeRoom], events: list[str]) -> None:
        self._rooms = rooms
        self._events = events

    async def get(self, location: DocumentLocation) -> FakeRoom | None:
        return self._rooms.get(location.full_path)

    async def remove(self, location: DocumentLocation) -> None:
        self._events.append(f"remove:{location.full_path}")
        self._rooms.pop(location.full_path, None)


class FakeDocumentVersionCommandGateway:
    def __init__(self, events: list[str]) -> None:
        self._events = events
        self.deleted_locations: list[DocumentLocation] = []

    async def delete_documents(self, locations: list[DocumentLocation]) -> None:
        self.deleted_locations = locations
        joined_paths = ",".join(location.full_path for location in locations)
        self._events.append(f"delete:{joined_paths}")


class FakeDocumentDraftGateway:
    def __init__(self, events: list[str]) -> None:
        self._events = events
        self.deleted_locations: list[DocumentLocation] = []

    async def delete_documents(self, locations: list[DocumentLocation]) -> None:
        self.deleted_locations = locations
        joined_paths = ",".join(location.full_path for location in locations)
        self._events.append(f"draft_delete:{joined_paths}")


async def test_delete_document_content_usecase_closes_rooms_before_bulk_delete() -> None:
    # arrange
    group_id = str(DocumentGroupId("6d653010-7255-402f-90ca-4d28f6a02b39").value)
    first_document_id = str(DocumentId("43b91f90-1f44-4f5d-8cd0-bf2b63f13d8e").value)
    second_document_id = str(DocumentId("7d11d64b-fcc8-4503-a8cc-2fdb32d90ca0").value)
    events: list[str] = []
    first_location = DocumentLocation(
        element_id=DocumentId(first_document_id),
        group_id=DocumentGroupId(group_id),
    )
    first_room = FakeRoom(events=events, path=first_location.full_path)
    room_registry = FakeRoomRegistry(
        rooms={first_location.full_path: first_room},
        events=events,
    )
    draft_gateway = FakeDocumentDraftGateway(events=events)
    gateway = FakeDocumentVersionCommandGateway(events=events)
    usecase = DeleteDocumentContentUsecase(
        draft_gateway=draft_gateway,
        version_write_gateway=gateway,
        room_registry=room_registry,
    )
    request = DeleteDocumentContentRequest.from_primitives(
        group=group_id,
        content_ids=[
            first_document_id,
            second_document_id,
            first_document_id,
        ],
    )

    # act
    response = await usecase(request)

    # assert
    assert response["deleted_count"] == 2
    assert first_room.closed is True
    assert [location.full_path for location in gateway.deleted_locations] == [
        first_location.full_path,
        f"{group_id}/{second_document_id}",
    ]
    assert events == [
        f"close:{first_location.full_path}",
        f"remove:{first_location.full_path}",
        f"remove:{group_id}/{second_document_id}",
        f"draft_delete:{first_location.full_path},{group_id}/{second_document_id}",
        f"delete:{first_location.full_path},{group_id}/{second_document_id}",
    ]
