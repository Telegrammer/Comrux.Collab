from __future__ import annotations

import json
from datetime import datetime, timezone

from botocore.exceptions import ClientError
import pytest
import y_py as Y
from redis.asyncio import Redis
from types_aiobotocore_s3 import S3Client

from application.ports.gateways import (
    SaveAsNewVersionRoomSaveChoice,
    SaveToCurrentRoomSaveChoice,
)
from domain.entities import DocumentVersion
from domain.entities.document import DocumentLocation
from domain.value_objects.id import DocumentVersionId
from infrastructure.adapters import StorageKeys
from infrastructure.adapters.gateways.document_version import (
    DocumentDraftGatewayImpl,
    DocumentVersionQueryGatewayImpl,
    DocumentVersionWriteGatewayImpl,
)
from tests.conftest import minio_required
from tests.infrastructure.test_save_policy_integration import redis_required

pytestmark = [minio_required, redis_required]


def _make_valid_snapshot() -> bytes:
    ydoc = Y.YDoc()
    return Y.encode_state_as_update(ydoc)


def _build_draft_gateway(
    redis_client: Redis,
    *,
    draft_ttl: int = 120,
) -> DocumentDraftGatewayImpl:
    return DocumentDraftGatewayImpl(
        redis=redis_client,
        draft_ttl=draft_ttl,
    )


@pytest.mark.asyncio
async def test_stage_pull_room_save_roundtrip(
    redis_client: Redis,
    s3_client: S3Client,
    document_location: DocumentLocation,
) -> None:
    del s3_client
    gateway = _build_draft_gateway(redis_client=redis_client)
    choice = SaveAsNewVersionRoomSaveChoice(version_name="Release")

    await gateway.stage_room_save(document_location, choice)
    pulled = await gateway.pull_room_save(document_location)
    pulled_second_time = await gateway.pull_room_save(document_location)

    assert pulled == choice
    assert pulled_second_time is None


@pytest.mark.asyncio
async def test_write_version_and_query_current_version(
    redis_client: Redis,
    s3_client: S3Client,
    document_location: DocumentLocation,
) -> None:
    del redis_client
    write_gateway = DocumentVersionWriteGatewayImpl(s3_client=s3_client, bucket="documents")
    query_gateway = DocumentVersionQueryGatewayImpl(s3_client=s3_client, bucket="documents")
    snapshot = _make_valid_snapshot()
    version = DocumentVersion(
        id_=DocumentVersionId("550e8400-e29b-41d4-a716-446655440001"),
        document=document_location.element_id,
        name="Release",
        snapshot=snapshot,
        delta=snapshot,
        state_vector=b"sv",
        created_at=datetime.now(timezone.utc),
    )

    await write_gateway.write_version(document_location, version)
    await write_gateway.write_current(document_location, snapshot, version)

    current = await query_gateway.get_current_version(document_location)
    listed = await query_gateway.list_versions(document_location)

    assert current is not None
    assert current.id_ == version.id_
    assert current.name == "Release"
    assert listed and listed[0].id_ == version.id_


@pytest.mark.asyncio
async def test_save_current_without_existing_current_creates_snapshot_only(
    redis_client: Redis,
    s3_client: S3Client,
    document_location: DocumentLocation,
) -> None:
    draft_gateway = _build_draft_gateway(redis_client=redis_client)
    write_gateway = DocumentVersionWriteGatewayImpl(s3_client=s3_client)
    snapshot = _make_valid_snapshot()

    await write_gateway.write_current(document_location, snapshot, None)
    await draft_gateway.write_state(document_location, b"sv", None)

    current_key = StorageKeys.s3_current(
        document_location.group_id.value,
        document_location.element_id.value,
    )
    current_obj = await s3_client.get_object(Bucket="documents", Key=current_key)
    current_payload = await current_obj["Body"].read()
    current_meta_key = StorageKeys.s3_current_meta(
        document_location.group_id.value,
        document_location.element_id.value,
    )
    current_meta_obj = await s3_client.get_object(Bucket="documents", Key=current_meta_key)
    current_meta = json.loads((await current_meta_obj["Body"].read()).decode())

    assert current_payload == snapshot
    assert current_meta["version_id"] is None
    assert current_meta["name"] is None
    assert await redis_client.get(StorageKeys.redis(document_location.element_id.value, "current_version")) is None


@pytest.mark.asyncio
async def test_select_current_version_repoints_current_meta(
    redis_client: Redis,
    s3_client: S3Client,
    document_location: DocumentLocation,
) -> None:
    del redis_client
    write_gateway = DocumentVersionWriteGatewayImpl(s3_client=s3_client, bucket="documents")
    query_gateway = DocumentVersionQueryGatewayImpl(s3_client=s3_client, bucket="documents")
    snapshot = _make_valid_snapshot()
    first = DocumentVersion(
        id_=DocumentVersionId("550e8400-e29b-41d4-a716-446655440101"),
        document=document_location.element_id,
        name="V1",
        snapshot=snapshot,
        delta=snapshot,
        state_vector=b"sv1",
        created_at=datetime.now(timezone.utc),
    )
    second = DocumentVersion(
        id_=DocumentVersionId("550e8400-e29b-41d4-a716-446655440102"),
        document=document_location.element_id,
        name="V2",
        snapshot=snapshot,
        delta=snapshot,
        state_vector=b"sv2",
        created_at=datetime.now(timezone.utc),
    )
    await write_gateway.write_version(document_location, first)
    await write_gateway.write_version(document_location, second)
    await write_gateway.write_current(document_location, second.snapshot, second)

    await write_gateway.write_current(document_location, first.snapshot, first)
    current = await query_gateway.get_current_version(document_location)

    assert current is not None
    assert current.id_ == first.id_
    assert current.id_ != second.id_


@pytest.mark.asyncio
async def test_delete_documents_removes_s3_and_redis_state(
    redis_client: Redis,
    s3_client: S3Client,
    document_location: DocumentLocation,
) -> None:
    draft_gateway = _build_draft_gateway(redis_client=redis_client)
    write_gateway = DocumentVersionWriteGatewayImpl(s3_client=s3_client)
    snapshot = _make_valid_snapshot()
    version = DocumentVersion(
        id_=DocumentVersionId("550e8400-e29b-41d4-a716-446655440201"),
        document=document_location.element_id,
        name="Release",
        snapshot=snapshot,
        delta=snapshot,
        state_vector=b"sv",
        created_at=datetime.now(timezone.utc),
    )

    await draft_gateway.save_draft(document_location, snapshot)
    await write_gateway.write_version(document_location, version)
    await write_gateway.write_current(document_location, snapshot, version)
    await draft_gateway.stage_room_save(document_location, SaveToCurrentRoomSaveChoice())

    await draft_gateway.delete_documents([document_location])
    await write_gateway.delete_documents([document_location])

    with pytest.raises(ClientError):
        await s3_client.get_object(
            Bucket="documents",
            Key=StorageKeys.s3_current(
                document_location.group_id.value,
                document_location.element_id.value,
            ),
        )
    assert await redis_client.get(StorageKeys.redis(document_location.element_id.value, "draft")) is None
    assert await redis_client.get(StorageKeys.redis(document_location.element_id.value, "sv")) is None
    assert await redis_client.get(StorageKeys.redis(document_location.element_id.value, "current_version")) is None
    assert await redis_client.get(StorageKeys.redis(document_location.element_id.value, "room_save")) is None
