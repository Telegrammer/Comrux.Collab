from dataclasses import dataclass
from typing import TypedDict


from domain.value_objects.id import DocumentGroupId, DocumentId
from domain.entities import Document
from domain.services import DocumentService
from application.ports.gateways import DocumentCommandGateway


@dataclass
class CreateDocumentRequest:

    document_id: DocumentId
    group_id: DocumentGroupId
    content: bytes

    @classmethod
    def from_primitives(
        cls, group_id: str, content: bytes, document_id: str
    ) -> "CreateDocumentRequest":
        return cls(
            group_id=DocumentGroupId(group_id),
            content=content,
            document_id=DocumentId(document_id),
        )


class CreateDocumentResponse(TypedDict):
    path: str

    @classmethod
    def from_entity(cls, document: Document) -> "CreateDocumentResponse":
        return cls(
            path=document.location.full_path,
        )


class CreateDocumentUsecase:

    def __init__(
        self,
        document_serivce: DocumentService,
        document_gateway: DocumentCommandGateway,
    ):
        self._document_service: DocumentService = document_serivce
        self._document_gateway: DocumentCommandGateway = document_gateway

    async def __call__(self, request: CreateDocumentRequest) -> None:

        new_document: Document = self._document_service.create_document(
            request.group_id,
            request.document_id,
            request.content,
        )
        await self._document_gateway.add(new_document)
        return CreateDocumentResponse.from_entity(new_document)
