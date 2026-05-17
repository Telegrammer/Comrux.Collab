from pydantic import UUID4

from application.compositions import ListDocumentsPresenceComposition
from application.usecases import ListDocumentsPresenceRequest
from presentation.models import (
    DocumentPresenceRead,
    DocumentPresenceUserRead,
    DocumentsPresenceResponse,
)


class ListDocumentsPresenceHandler:
    def __init__(self, composition: ListDocumentsPresenceComposition) -> None:
        self._composition = composition

    async def __call__(
        self,
        group_id: UUID4,
        content_ids: list[UUID4],
    ) -> DocumentsPresenceResponse:
        response = await self._composition(
            ListDocumentsPresenceRequest.from_primitives(
                group_id=str(group_id),
                content_ids=[str(content_id) for content_id in content_ids],
            )
        )
        return DocumentsPresenceResponse(
            documents=[
                DocumentPresenceRead(
                    content_id=item.content_id,
                    users_count=item.users_count,
                    users=[
                        DocumentPresenceUserRead(
                            id=user.id,
                            name=user.name,
                            team_id=user.team_id,
                            team_name=user.team_name,
                            team_color=user.team_color,
                        )
                        for user in item.users
                    ],
                )
                for item in response.documents
            ]
        )
