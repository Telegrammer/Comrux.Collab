from pydantic import UUID4

from application.usecases import (
    GetDocumentContentRequest,
    GetDocumentContentUsecase,
)


class GetDocumentContentHandler:
    def __init__(self, usecase: GetDocumentContentUsecase):
        self._usecase: GetDocumentContentUsecase = usecase

    async def __call__(self, group_id: UUID4, content_id: UUID4) -> bytes:
        return await self._usecase(
            GetDocumentContentRequest.from_primitives(
                group_id=str(group_id),
                content_id=str(content_id),
            )
        )
