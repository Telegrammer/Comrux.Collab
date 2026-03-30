"""Этот тест усиливает protection, refactor-resistance и fast feedback для чтения бинарного контента документа.
target_file: tests/application/test_get_document_content_usecase.py — проверка получения latest bytes и not-found сценария.
"""

from __future__ import annotations

import pytest

from application.exceptions import DocumentNotFoundError
from application.usecases import (
    GetDocumentContentRequest,
    GetDocumentContentUsecase,
)
from domain.entities import Document, DocumentLocation
from domain.value_objects.id import DocumentGroupId, DocumentId, DocumentVersionId


class FakeDocumentQueryGateway:
    def __init__(self, document: Document | None) -> None:
        self._document: Document | None = document
        self.requested_location: DocumentLocation | None = None

    async def by_location(self, location: DocumentLocation) -> Document | None:
        self.requested_location = location
        return self._document

    async def by_group(
        self,
        group_id: DocumentGroupId,
    ) -> list[Document] | None:
        del group_id
        return None


def _build_document(location: DocumentLocation, content: bytes) -> Document:
    return Document(
        id_=location.element_id,
        location=location,
        current_version=DocumentVersionId(3),
        content=content,
    )


async def test_get_document_content_usecase_returns_document_bytes() -> None:
    # arrange
    location = DocumentLocation(
        element_id=DocumentId("43b91f90-1f44-4f5d-8cd0-bf2b63f13d8e"),
        group_id=DocumentGroupId("6d653010-7255-402f-90ca-4d28f6a02b39"),
    )
    expected_content: bytes = b"latest-document-content"
    gateway = FakeDocumentQueryGateway(_build_document(location, expected_content))
    usecase = GetDocumentContentUsecase(document_gateway=gateway)
    request = GetDocumentContentRequest.from_primitives(
        group_id=location.group_id.value,
        content_id=location.element_id.value,
    )

    # act
    content: bytes = await usecase(request)

    # assert
    assert content == expected_content
    assert gateway.requested_location == location


async def test_get_document_content_usecase_raises_when_document_missing() -> None:
    # arrange
    group_id = "6d653010-7255-402f-90ca-4d28f6a02b39"
    content_id = "43b91f90-1f44-4f5d-8cd0-bf2b63f13d8e"
    gateway = FakeDocumentQueryGateway(document=None)
    usecase = GetDocumentContentUsecase(document_gateway=gateway)
    request = GetDocumentContentRequest.from_primitives(
        group_id=group_id,
        content_id=content_id,
    )

    # act / assert
    with pytest.raises(
        DocumentNotFoundError,
        match=f"Document not found: {group_id}/{content_id}",
    ):
        await usecase(request)
