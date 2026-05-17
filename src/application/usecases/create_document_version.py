from dataclasses import dataclass

from application.exceptions import DocumentNotFoundError
from application.ports import Clock
from application.ports.gateways import (
    DocumentDraftGateway,
    DocumentQueryGateway,
    DocumentVersionWriteGateway,
)
from domain.ports import DocumentVersionIdGenerator
from domain.services import DocumentVersionService
from domain.entities import Document, DocumentLocation, DocumentVersion
from domain.value_objects.id import DocumentGroupId, DocumentId


@dataclass
class CreateDocumentVersionRequest:
    group_id: DocumentGroupId
    content_id: DocumentId
    name: str

    @classmethod
    def from_primitives(
        cls,
        group_id: str,
        content_id: str,
        name: str,
    ) -> "CreateDocumentVersionRequest":
        return cls(
            group_id=DocumentGroupId(group_id),
            content_id=DocumentId(content_id),
            name=name.strip(),
        )


class CreateDocumentVersionUsecase:

    def __init__(
        self,
        document_gateway: DocumentQueryGateway,
        draft_gateway: DocumentDraftGateway,
        version_write_gateway: DocumentVersionWriteGateway,
        version_service: DocumentVersionService,
        version_id_generator: DocumentVersionIdGenerator,
        clock: Clock,
    ) -> None:
        self._document_gateway = document_gateway
        self._draft_gateway = draft_gateway
        self._version_write_gateway = version_write_gateway
        self._version_service = version_service
        self._version_id_generator = version_id_generator
        self._clock = clock

    async def __call__(
        self,
        request: CreateDocumentVersionRequest,
    ) -> DocumentVersion:
        location = DocumentLocation(
            element_id=request.content_id,
            group_id=request.group_id,
        )
        document: Document | None = await self._document_gateway.by_location(location)
        if document is None:
            raise DocumentNotFoundError(f"Document not found: {location.full_path}")
        previous_state = await self._draft_gateway.get_state_vector(location)
        version = self._version_service.create_version(
            document_id=location.element_id,
            version=self._version_id_generator(),
            name=request.name,
            current_snapshot=document.content,
            previous_state=previous_state,
            now=self._clock.now(),
        )
        await self._version_write_gateway.write_version(location, version)
        await self._version_write_gateway.write_current(location, document.content, version)
        await self._draft_gateway.write_state(
            location,
            version.state_vector,
            version.id_,
        )
        return version
