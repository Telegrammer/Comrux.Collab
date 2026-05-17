from __future__ import annotations

from application.usecases import (
    ListDocumentsPresenceRequest,
    ListDocumentsPresenceUsecase,
)
from domain.entities import DocumentLocation
from domain.value_objects import Actor
from domain.value_objects.id import DocumentGroupId, DocumentId


class FakePresenceTracker:
    def __init__(self) -> None:
        self.requested_locations: list[DocumentLocation] = []
        self._actors_by_location: dict[DocumentLocation, list[Actor]] = {}

    async def add(self, location: DocumentLocation, actor: Actor) -> None:
        del location
        del actor

    async def remove(self, location: DocumentLocation, actor_id: str) -> None:
        del location
        del actor_id

    async def get_actors(self, location: DocumentLocation) -> list[Actor]:
        return self._actors_by_location.get(location, [])

    async def get_many(
        self,
        locations: list[DocumentLocation],
    ) -> dict[DocumentLocation, list[Actor]]:
        self.requested_locations = locations
        return {
            location: self._actors_by_location.get(location, [])
            for location in locations
        }

    async def get_all(self) -> dict[str, list[Actor]]:
        return {
            location.full_path: actors
            for location, actors in self._actors_by_location.items()
        }

    def set_actors(self, location: DocumentLocation, actors: list[Actor]) -> None:
        self._actors_by_location[location] = actors


async def test_list_documents_presence_usecase_returns_users_count_per_document() -> None:
    group_id = "550e8400-e29b-41d4-a716-446655440001"
    content_1 = "550e8400-e29b-41d4-a716-446655440010"
    content_2 = "550e8400-e29b-41d4-a716-446655440011"
    tracker = FakePresenceTracker()
    location_1 = DocumentLocation(
        element_id=DocumentId(content_1),
        group_id=DocumentGroupId(group_id),
    )
    location_2 = DocumentLocation(
        element_id=DocumentId(content_2),
        group_id=DocumentGroupId(group_id),
    )
    tracker.set_actors(
        location_1,
        [
            Actor(id="user-1", name="Alice", team_id="team-1", team_name="Blue"),
            Actor(id="user-2", name="Bob"),
        ],
    )
    tracker.set_actors(location_2, [])
    usecase = ListDocumentsPresenceUsecase(presence_tracker=tracker)

    result = await usecase(
        ListDocumentsPresenceRequest.from_primitives(
            group_id=group_id,
            content_ids=[content_1, content_2],
        )
    )

    assert [location.full_path for location in tracker.requested_locations] == [
        location_1.full_path,
        location_2.full_path,
    ]
    assert len(result.documents) == 2
    assert result.documents[0].content_id == content_1
    assert result.documents[0].users_count == 2
    assert result.documents[0].users[0].id == "user-1"
    assert result.documents[0].users[0].name == "Alice"
    assert result.documents[1].content_id == content_2
    assert result.documents[1].users_count == 0
