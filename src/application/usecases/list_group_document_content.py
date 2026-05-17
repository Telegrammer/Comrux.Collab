from __future__ import annotations

from dataclasses import dataclass
from typing import TypedDict

from application.ports.gateways import DocumentQueryGateway
from domain.entities import Document
from domain.value_objects.id import DocumentGroupId


class GroupDocumentContentRead(TypedDict):
    content_id: str
    content: bytes


@dataclass
class ListGroupDocumentContentRequest:
    group_id: DocumentGroupId

    @classmethod
    def from_primitives(cls, group_id: str) -> "ListGroupDocumentContentRequest":
        return cls(group_id=DocumentGroupId(group_id))


class ListGroupDocumentContentUsecase:
    def __init__(self, document_gateway: DocumentQueryGateway):
        self._document_gateway = document_gateway

    async def __call__(
        self,
        request: ListGroupDocumentContentRequest,
    ) -> list[GroupDocumentContentRead]:
        documents = await self._document_gateway.by_group(request.group_id)
        if documents is None:
            return []
        return [self._to_payload(document) for document in documents]

    @staticmethod
    def _to_payload(document: Document) -> GroupDocumentContentRead:
        return GroupDocumentContentRead(
            content_id=document.location.element_id.value,
            content=document.content,
        )
