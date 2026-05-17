from pydantic import UUID4

from application.usecases import (
    CreateDocumentVersionRequest,
    CreateDocumentVersionUsecase,
)
from presentation.models import DocumentVersionResponse


class CreateDocumentVersionHandler:

    def __init__(self, usecase: CreateDocumentVersionUsecase) -> None:
        self._usecase = usecase

    async def __call__(
        self,
        group_id: UUID4,
        content_id: UUID4,
        name: str,
    ) -> DocumentVersionResponse:
        version = await self._usecase(
            CreateDocumentVersionRequest.from_primitives(
                group_id=str(group_id),
                content_id=str(content_id),
                name=name,
            )
        )
        return DocumentVersionResponse(
            id=version.id_.value,
            name=version.name,
            created_at=version.created_at.isoformat(),
        )
