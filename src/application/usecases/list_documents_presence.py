from __future__ import annotations

from dataclasses import dataclass

from application.ports.presence import PresenceTracker
from domain.entities import DocumentLocation
from domain.value_objects import Actor
from domain.value_objects.id import DocumentGroupId, DocumentId


@dataclass(frozen=True)
class DocumentPresenceUserRead:
    id: str
    name: str
    team_id: str | None
    team_name: str | None
    team_color: str | None

    @classmethod
    def from_entity(cls, actor: Actor) -> "DocumentPresenceUserRead":
        return cls(
            id=actor.id,
            name=actor.name,
            team_id=actor.team_id,
            team_name=actor.team_name,
            team_color=actor.team_color,
        )


@dataclass(frozen=True)
class DocumentPresenceRead:
    content_id: str
    users_count: int
    users: list[DocumentPresenceUserRead]

    @classmethod
    def from_entities(
        cls,
        location: DocumentLocation,
        actors: list[Actor],
    ) -> "DocumentPresenceRead":
        users = [DocumentPresenceUserRead.from_entity(actor) for actor in actors]
        return cls(
            content_id=location.element_id.value,
            users_count=len(users),
            users=users,
        )


@dataclass(frozen=True)
class ListDocumentsPresenceResponse:
    documents: list[DocumentPresenceRead]


@dataclass
class ListDocumentsPresenceRequest:
    group_id: DocumentGroupId
    content_ids: list[DocumentId]

    @classmethod
    def from_primitives(
        cls,
        group_id: str,
        content_ids: list[str],
    ) -> "ListDocumentsPresenceRequest":
        return cls(
            group_id=DocumentGroupId(group_id),
            content_ids=[DocumentId(content_id) for content_id in content_ids],
        )


class ListDocumentsPresenceUsecase:
    def __init__(self, presence_tracker: PresenceTracker) -> None:
        self._presence = presence_tracker

    async def __call__(
        self,
        request: ListDocumentsPresenceRequest,
    ) -> ListDocumentsPresenceResponse:
        locations: list[DocumentLocation] = [
            DocumentLocation(
                element_id=content_id,
                group_id=request.group_id,
            )
            for content_id in request.content_ids
        ]
        actors_by_location = await self._presence.get_many(locations)
        return ListDocumentsPresenceResponse(
            documents=[
                DocumentPresenceRead.from_entities(
                    location=location,
                    actors=actors_by_location.get(location, []),
                )
                for location in locations
            ]
        )
