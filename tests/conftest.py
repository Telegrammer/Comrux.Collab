"""Shared fixtures for integration tests.

Pillars: fast feedback, maintainability — typed async fixtures for Redis and MinIO.
target_file: tests/conftest.py — base async fixtures for redis and s3 client.

Requires: docker compose up -d (Redis on 6381, MinIO on 9000)
Credentials: tests/.env (Redis URL, S3 access/secret from src/.env_app)
"""

import os
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from dotenv import load_dotenv
from uuid import uuid4
from aiobotocore.session import get_session
from botocore.exceptions import ClientError
from redis.asyncio import Redis
from types_aiobotocore_s3 import S3Client

from domain.entities.document import DocumentLocation
from domain.value_objects.id import DocumentGroupId, DocumentId

# Load tests/.env; fallback to src/.env_app (APP_CONFIG__DB__*)
_tests_dir = Path(__file__).parent
_src_dir = _tests_dir.parent / "src"
load_dotenv(_tests_dir / ".env")
load_dotenv(_src_dir / ".env_app")


def _env(key: str, default: str = "") -> str:
    val = os.environ.get(key, default)
    if val:
        return val
    # Map from .env_app APP_CONFIG__DB__* keys
    if key == "REDIS_URL":
        return os.environ.get("APP_CONFIG__DB__REDIS_URL", "")
    if key == "S3_ACCESS_KEY":
        return os.environ.get("APP_CONFIG__DB__S3_ACCESS_KEY", "")
    if key == "S3_SECRET_KEY":
        return os.environ.get("APP_CONFIG__DB__S3_SECRET_KEY", "")
    return ""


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
                aws_access_key_id=_env("S3_ACCESS_KEY"),
                aws_secret_access_key=_env("S3_SECRET_KEY"),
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
    redis_url = _env("REDIS_URL")
    client = Redis.from_url(redis_url, decode_responses=False)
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
        aws_access_key_id=_env("S3_ACCESS_KEY"),
        aws_secret_access_key=_env("S3_SECRET_KEY"),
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
