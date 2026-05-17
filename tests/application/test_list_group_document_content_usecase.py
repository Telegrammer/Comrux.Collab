"""Этот тест усиливает protection и refactor-resistance для bulk-чтения опубликованного контента группы.
target_file: tests/application/test_list_group_document_content_usecase.py — проверка use case списка контента группы.
"""

from __future__ import annotations

from application.usecases import (
    ListGroupDocumentContentRequest,
    ListGroupDocumentContentUsecase,
)
from domain.entities import Document, DocumentLocation
from domain.value_objects.id import DocumentGroupId, DocumentId


class FakeDocumentQueryGateway:
    def __init__(self, documents: list[Document]) -> None:
        self._documents = documents
        self.requested_group_id: DocumentGroupId | None = None

    async def by_location(self, location: DocumentLocation) -> Document | None:
        del location
        return None

    async def by_group(self, group_id: DocumentGroupId) -> list[Document] | None:
        self.requested_group_id = group_id
        return self._documents


def _document(content_id: str, group_id: str, content: bytes) -> Document:
    location = DocumentLocation(
        element_id=DocumentId(content_id),
        group_id=DocumentGroupId(group_id),
    )
    return Document(
        id_=location.element_id,
        location=location,
        current_version=None,
        content=content,
    )


async def test_list_group_document_content_usecase_returns_group_payload() -> None:
    group_id = "550e8400-e29b-41d4-a716-446655440001"
    gateway = FakeDocumentQueryGateway(
        documents=[
            _document(
                content_id="550e8400-e29b-41d4-a716-446655440010",
                group_id=group_id,
                content=b"alpha",
            ),
            _document(
                content_id="550e8400-e29b-41d4-a716-446655440011",
                group_id=group_id,
                content=b"beta",
            ),
        ]
    )
    usecase = ListGroupDocumentContentUsecase(document_gateway=gateway)

    result = await usecase(
        ListGroupDocumentContentRequest.from_primitives(group_id=group_id)
    )

    assert gateway.requested_group_id == DocumentGroupId(group_id)
    assert result == [
        {
            "content_id": "550e8400-e29b-41d4-a716-446655440010",
            "content": b"alpha",
        },
        {
            "content_id": "550e8400-e29b-41d4-a716-446655440011",
            "content": b"beta",
        },
    ]
