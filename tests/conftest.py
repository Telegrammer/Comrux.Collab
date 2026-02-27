"""Shared fixtures for integration tests.

Pillars: fast feedback, maintainability — typed async fixtures for Redis and MinIO.
target_file: tests/conftest.py — base async fixtures for redis and s3 client.

Requires: docker compose up -d (Redis on 6381, MinIO on 9000)
"""

from collections.abc import AsyncIterator

import pytest
from uuid import uuid4
from aiobotocore.session import get_session
from botocore.exceptions import ClientError
from redis.asyncio import Redis
from types_aiobotocore_s3 import S3Client

from domain.entities.document import DocumentLocation
from domain.value_objects.id import DocumentGroupId, DocumentId


def _minio_available() -> bool:
    """Check if MinIO is reachable (sync, for skip condition)."""
    try:
        import asyncio
        from aiobotocore.session import get_session as _get_session

        async def _check() -> bool:
            session = _get_session()
            async with session.create_client(
                "s3",
                endpoint_url="http://localhost:9000",
                aws_access_key_id="minio",
                aws_secret_access_key="miniopass",
                region_name="us-east-1",
            ) as client:
                await client.list_buckets()
                return True

        return asyncio.run(_check())
    except Exception:
        return False


minio_required = pytest.mark.skipif(
    not _minio_available(),
    reason="MinIO not running. Start with: docker compose up -d",
)


@pytest.fixture
async def redis_client() -> AsyncIterator[Redis]:
    client = Redis.from_url("redis://localhost:6379/0", decode_responses=False)
    try:
        yield client
    finally:
        await client.aclose()


@pytest.fixture
async def s3_client() -> AsyncIterator[S3Client]:
    session = get_session()
    async with session.create_client(
        "s3",
        endpoint_url="http://localhost:9000",
        aws_access_key_id="user",
        aws_secret_access_key="ciscocisco",
        region_name="us-east-1",
    ) as client:
        try:
            await client.create_bucket(Bucket="documents")
        except ClientError as e:
            if e.response["Error"]["Code"] != "BucketAlreadyOwnedByYou":
                raise
        yield client


@pytest.fixture
def document_location() -> DocumentLocation:
    """Unique document location per test for isolation."""
    doc_id = str(uuid4())
    group_id = str(uuid4())
    return DocumentLocation(
        element_id=DocumentId(doc_id),
        group_id=DocumentGroupId(group_id),
    )
