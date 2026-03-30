from dataclasses import dataclass

from application.exceptions import DocumentNotFoundError
from application.ports.gateways import DocumentQueryGateway
from domain.entities import Document, DocumentLocation
from domain.value_objects.id import DocumentGroupId, DocumentId


@dataclass
class GetDocumentContentRequest:
    group_id: DocumentGroupId
    content_id: DocumentId

    @classmethod
    def from_primitives(
        cls,
        group_id: str,
        content_id: str,
    ) -> "GetDocumentContentRequest":
        return cls(
            group_id=DocumentGroupId(group_id),
            content_id=DocumentId(content_id),
        )


class GetDocumentContentUsecase:
    def __init__(self, document_gateway: DocumentQueryGateway):
        self._document_gateway: DocumentQueryGateway = document_gateway

    async def __call__(self, request: GetDocumentContentRequest) -> bytes:
        location = DocumentLocation(
            element_id=request.content_id,
            group_id=request.group_id,
        )
        document: Document | None = await self._document_gateway.by_location(location)
        if document is None:
            raise DocumentNotFoundError(f"Document not found: {location.full_path}")
        return document.content
