from pydantic import UUID4

from application.usecases import (
    ListDocumentVersionsRequest,
    ListDocumentVersionsResponse as ListDocumentVersionsUsecaseResponse,
    ListDocumentVersionsUsecase,
)
from presentation.models import DocumentVersionListResponse, DocumentVersionResponse


class ListDocumentVersionsHandler:
    def __init__(self, usecase: ListDocumentVersionsUsecase) -> None:
        self._usecase = usecase

    async def __call__(
        self,
        group_id: UUID4,
        content_id: UUID4,
    ) -> DocumentVersionListResponse:
        response: ListDocumentVersionsUsecaseResponse = await self._usecase(
            ListDocumentVersionsRequest.from_primitives(
                group_id=str(group_id),
                content_id=str(content_id),
            )
        )
        return DocumentVersionListResponse(
            current_version_id=(
                None
                if response.current_version_id is None
                else response.current_version_id.value
            ),
            versions=[
                DocumentVersionResponse(
                    id=version.id_,
                    name=version.name,
                    created_at=version.created_at.isoformat(),
                )
                for version in response.versions
            ],
        )
