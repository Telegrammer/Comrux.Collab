from dataclasses import dataclass

from application.exceptions import DocumentVersionNotFoundError
from application.ports.gateways import (
    DocumentDraftGateway,
    DocumentVersionQueryGateway,
    DocumentVersionWriteGateway,
)
from domain.entities import DocumentLocation, DocumentVersion
from domain.value_objects.id import DocumentGroupId, DocumentId, DocumentVersionId


@dataclass
class SelectDocumentVersionRequest:
    group_id: DocumentGroupId
    content_id: DocumentId
    version_id: DocumentVersionId

    @classmethod
    def from_primitives(
        cls,
        group_id: str,
        content_id: str,
        version_id: str,
    ) -> "SelectDocumentVersionRequest":
        return cls(
            group_id=DocumentGroupId(group_id),
            content_id=DocumentId(content_id),
            version_id=DocumentVersionId(version_id),
        )


class SelectDocumentVersionUsecase:

    def __init__(
        self,
        draft_gateway: DocumentDraftGateway,
        version_query_gateway: DocumentVersionQueryGateway,
        version_write_gateway: DocumentVersionWriteGateway,
    ) -> None:
        self._draft_gateway = draft_gateway
        self._version_query_gateway = version_query_gateway
        self._version_write_gateway = version_write_gateway

    async def __call__(
        self,
        request: SelectDocumentVersionRequest,
    ) -> DocumentVersion:
        location = DocumentLocation(
            element_id=request.content_id,
            group_id=request.group_id,
        )
        version = await self._version_query_gateway.get_version(
            location,
            request.version_id,
        )
        if version is None:
            raise DocumentVersionNotFoundError(
                f"Version not found: {location.full_path}/{request.version_id.value}"
            )
        await self._version_write_gateway.write_current(
            location,
            version.snapshot,
            version,
        )
        await self._draft_gateway.write_state(
            location,
            version.state_vector,
            request.version_id,
        )
        return version
