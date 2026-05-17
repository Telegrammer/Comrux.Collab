from pydantic import UUID4

from application.usecases import (
    SelectDocumentVersionRequest,
    SelectDocumentVersionUsecase,
)
from presentation.models import DocumentVersionResponse


class SelectDocumentVersionHandler:

    def __init__(self, usecase: SelectDocumentVersionUsecase) -> None:
        self._usecase = usecase

    async def __call__(
        self,
        group_id: UUID4,
        content_id: UUID4,
        version_id: UUID4,
    ) -> DocumentVersionResponse:
        version = await self._usecase(
            SelectDocumentVersionRequest.from_primitives(
                group_id=str(group_id),
                content_id=str(content_id),
                version_id=str(version_id),
            )
        )
        return DocumentVersionResponse(
            id=version.id_,
            name=version.name,
            created_at=version.created_at.isoformat(),
        )
