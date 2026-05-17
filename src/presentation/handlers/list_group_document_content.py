from pydantic import UUID4

from application.usecases import (
    ListGroupDocumentContentRequest,
    ListGroupDocumentContentUsecase,
)
from presentation.models import GroupDocumentContentRead


class ListGroupDocumentContentHandler:
    def __init__(self, usecase: ListGroupDocumentContentUsecase):
        self._usecase = usecase

    async def __call__(self, group_id: UUID4) -> list[GroupDocumentContentRead]:
        payload = await self._usecase(
            ListGroupDocumentContentRequest.from_primitives(group_id=str(group_id))
        )
        return [
            GroupDocumentContentRead.from_bytes(
                content_id=item["content_id"],
                content=item["content"],
            )
            for item in payload
        ]
