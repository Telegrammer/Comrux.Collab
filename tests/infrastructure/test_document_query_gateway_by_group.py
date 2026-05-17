"""Этот тест усиливает protection и maintainability для сценария bulk-чтения published content группы из S3.
target_file: tests/infrastructure/test_document_query_gateway_by_group.py — проверка PublishedDocumentQueryGatewayImpl.by_group.
"""

from __future__ import annotations

import json

from domain.value_objects.id import DocumentGroupId
from infrastructure.adapters.gateways.document import PublishedDocumentQueryGatewayImpl
from infrastructure.adapters.storage_key import StorageKeys


class FakeS3Body:
    def __init__(self, payload: bytes) -> None:
        self._payload = payload

    async def read(self) -> bytes:
        return self._payload


class FakeS3Paginator:
    def __init__(self, prefixes: list[str]) -> None:
        self._prefixes = prefixes

    async def paginate(self, **kwargs):
        del kwargs
        yield {
            "CommonPrefixes": [{"Prefix": prefix} for prefix in self._prefixes],
        }


class FakeS3Client:
    def __init__(self, payloads: dict[str, bytes], prefixes: list[str]) -> None:
        self._payloads = payloads
        self._prefixes = prefixes

    def get_paginator(self, name: str) -> FakeS3Paginator:
        assert name == "list_objects_v2"
        return FakeS3Paginator(self._prefixes)

    async def get_object(self, Bucket: str, Key: str) -> dict[str, FakeS3Body]:
        del Bucket
        return {"Body": FakeS3Body(self._payloads[Key])}


async def test_published_document_query_gateway_lists_group_documents() -> None:
    group_id = "550e8400-e29b-41d4-a716-446655440001"
    first_document_id = "550e8400-e29b-41d4-a716-446655440010"
    second_document_id = "550e8400-e29b-41d4-a716-446655440011"
    payloads = {
        StorageKeys.s3_current(group_id, first_document_id): b"alpha",
        StorageKeys.s3_current_meta(group_id, first_document_id): json.dumps(
            {"version_id": None}
        ).encode(),
        StorageKeys.s3_current(group_id, second_document_id): b"beta",
        StorageKeys.s3_current_meta(group_id, second_document_id): json.dumps(
            {"version_id": None}
        ).encode(),
    }
    gateway = PublishedDocumentQueryGatewayImpl(
        s3_client=FakeS3Client(
            payloads=payloads,
            prefixes=[
                f"{group_id}/{first_document_id}/",
                f"{group_id}/{second_document_id}/",
            ],
        )
    )

    documents = await gateway.by_group(DocumentGroupId(group_id))

    assert documents is not None
    assert [document.location.element_id.value for document in documents] == [
        first_document_id,
        second_document_id,
    ]
    assert [document.content for document in documents] == [b"alpha", b"beta"]
