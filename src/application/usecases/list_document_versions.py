from dataclasses import dataclass

from application.ports.gateways import DocumentVersionQueryGateway
from domain.entities import DocumentVersion, DocumentLocation
from domain.value_objects.id import DocumentGroupId, DocumentId, DocumentVersionId


@dataclass
class ListDocumentVersionsRequest:
    group_id: DocumentGroupId
    content_id: DocumentId

    @classmethod
    def from_primitives(
        cls,
        group_id: str,
        content_id: str,
    ) -> "ListDocumentVersionsRequest":
        return cls(
            group_id=DocumentGroupId(group_id),
            content_id=DocumentId(content_id),
        )


@dataclass
class ListDocumentVersionsResponse:
    versions: list[DocumentVersion]
    current_version_id: DocumentVersionId | None


class ListDocumentVersionsUsecase:
    def __init__(self, query_gateway: DocumentVersionQueryGateway) -> None:
        self._query_gateway = query_gateway

    async def __call__(
        self,
        request: ListDocumentVersionsRequest,
    ) -> ListDocumentVersionsResponse:
        location = DocumentLocation(
            element_id=request.content_id,
            group_id=request.group_id,
        )
        current_version = await self._query_gateway.get_current_version(location)
        versions = await self._query_gateway.list_versions(location)
        return ListDocumentVersionsResponse(
            versions=versions,
            current_version_id=None
            if current_version is None
            else DocumentVersionId(current_version.id_),
        )
