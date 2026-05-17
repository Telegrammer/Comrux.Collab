"""Integration tests for save_policy and document save events.

Pillars: protection, refactor-resistance — validate full chain from room changes
to Redis draft persistence and final room-close save decisions.
target_file: tests/infrastructure/test_save_policy_integration.py — save policy + lifecycle integration.
"""

from __future__ import annotations

import asyncio
import json
import os
import time

import pytest
import y_py as Y
from redis.asyncio import Redis
from types_aiobotocore_s3 import S3Client

from application.ports.gateways import (
    DocumentDraftGateway,
    DocumentVersionWriteGateway,
    SaveAsNewVersionRoomSaveChoice,
    SaveToCurrentRoomSaveChoice,
)
from application.ports.room import RoomEventPublisher
from application.compositions import FinalizeRoomSaveComposition
from application.services.room_lifecycle import RoomLifecycleHandler
from application.services.room_saver import RoomSaver
from application.usecases import FinalizeRoomSaveUsecase
from domain.entities.document import DocumentLocation
from domain.ports import CRDTCodec
from domain.services import DocumentVersionService
from domain.value_objects import Actor
from infrastructure.adapters import StorageKeys, Uuid4DocumentVersionIdGenerator
from infrastructure.adapters.crdt_codec import YjsCRDTCodec
from infrastructure.adapters.gateways.document_version import (
    DocumentDraftGatewayImpl,
    DocumentVersionQueryGatewayImpl,
    DocumentVersionWriteGatewayImpl,
)
from infrastructure.adapters.timestamp_clock import TimestampClock
from infrastructure.room.events import InMemoryRoomEventPublisher
from infrastructure.room.registry import InMemoryRoomRegistry
from infrastructure.room.save_policies.debounce import DebounceSavePolicy
from infrastructure.room.save_policies.periodic import PeriodicSavePolicy

from tests.conftest import minio_required


def _redis_available() -> bool:
    try:
        import redis as redis_sync

        redis_url = os.environ.get("REDIS_URL", "redis://localhost:6381/0")
        redis_client = redis_sync.Redis.from_url(redis_url)
        redis_client.ping()
        redis_client.close()
        return True
    except Exception:
        return False


redis_required = pytest.mark.skipif(
    not _redis_available(),
    reason="Redis not running. Start with: docker compose up -d",
)

pytestmark = [minio_required, redis_required]


class FakeRoom:
    def __init__(self, snapshot: bytes = b"test-snapshot-content") -> None:
        self._dirty = True
        self._snapshot = snapshot

    @property
    def is_empty(self) -> bool:
        return False

    @property
    def is_dirty(self) -> bool:
        return self._dirty

    def mark_clean(self) -> None:
        self._dirty = False

    async def get_snapshot(self) -> bytes:
        return self._snapshot

    async def handle_connection(self, connection: object) -> None:
        del connection

    async def close(self) -> None:
        return None


class EmptyFakeRoom(FakeRoom):
    @property
    def is_empty(self) -> bool:
        return True


async def _wait_for_draft(
    redis_client: Redis,
    doc_id: str,
    *,
    timeout: float = 3.0,
    poll_interval: float = 0.05,
) -> bytes | None:
    key = StorageKeys.redis(doc_id, "draft")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = await redis_client.get(key)
        if value is not None:
            return value
        await asyncio.sleep(poll_interval)
    return None


def _make_valid_ydoc_snapshot() -> bytes:
    ydoc = Y.YDoc()
    return Y.encode_state_as_update(ydoc)


def _test_actor() -> Actor:
    return Actor(id="test-user-1", name="Test User")


def _build_draft_gateway(
    redis_client: Redis,
    s3_client: S3Client,
) -> DocumentDraftGateway:
    del s3_client
    return DocumentDraftGatewayImpl(
        redis=redis_client,
        draft_ttl=60,
    )


def _build_finalize_room_save(
    draft_gateway: DocumentDraftGateway,
    version_write_gateway: DocumentVersionWriteGateway,
    s3_client: S3Client,
) -> FinalizeRoomSaveComposition:
    crdt_codec: CRDTCodec = YjsCRDTCodec()
    version_service = DocumentVersionService(crdt_codec=crdt_codec)
    return FinalizeRoomSaveComposition(
        FinalizeRoomSaveUsecase(
            draft_gateway=draft_gateway,
            version_write_gateway=version_write_gateway,
            version_query_gateway=DocumentVersionQueryGatewayImpl(s3_client=s3_client),
            version_service=version_service,
            version_id_generator=Uuid4DocumentVersionIdGenerator(),
        )
    )


@pytest.mark.asyncio
async def test_debounce_save_policy_persists_draft_to_redis(
    redis_client: Redis,
    s3_client: S3Client,
    document_location: DocumentLocation,
) -> None:
    snapshot = b"debounce-save-snapshot"
    room = FakeRoom(snapshot=snapshot)
    draft_gateway = _build_draft_gateway(redis_client=redis_client, s3_client=s3_client)
    registry = InMemoryRoomRegistry()
    await registry.register(document_location, room)

    room_saver = RoomSaver(registry=registry, draft_gateway=draft_gateway)
    save_policy = DebounceSavePolicy(
        room_saver=room_saver,
        delay=0.3,
        check_interval=0.1,
    )
    await save_policy.start()
    try:
        await save_policy.on_room_modified(document_location)
        draft = await _wait_for_draft(
            redis_client,
            document_location.element_id.value,
            timeout=2.0,
        )
        assert draft == snapshot
    finally:
        await save_policy.stop()


@pytest.mark.asyncio
async def test_periodic_save_policy_persists_draft_to_redis(
    redis_client: Redis,
    s3_client: S3Client,
    document_location: DocumentLocation,
) -> None:
    snapshot = b"periodic-save-snapshot"
    room = FakeRoom(snapshot=snapshot)
    draft_gateway = _build_draft_gateway(redis_client=redis_client, s3_client=s3_client)
    registry = InMemoryRoomRegistry()
    await registry.register(document_location, room)

    room_saver = RoomSaver(registry=registry, draft_gateway=draft_gateway)
    save_policy = PeriodicSavePolicy(
        room_saver=room_saver,
        registry=registry,
        interval=0.5,
    )
    await save_policy.start()
    try:
        draft = await _wait_for_draft(
            redis_client,
            document_location.element_id.value,
            timeout=2.0,
        )
        assert draft == snapshot
    finally:
        await save_policy.stop()


@pytest.mark.asyncio
async def test_room_modified_event_triggers_save_via_lifecycle_handler(
    redis_client: Redis,
    s3_client: S3Client,
    document_location: DocumentLocation,
) -> None:
    snapshot = b"lifecycle-event-snapshot"
    room = FakeRoom(snapshot=snapshot)
    draft_gateway = _build_draft_gateway(redis_client=redis_client, s3_client=s3_client)
    version_write_gateway = DocumentVersionWriteGatewayImpl(s3_client=s3_client)
    registry = InMemoryRoomRegistry()
    await registry.register(document_location, room)

    room_saver = RoomSaver(registry=registry, draft_gateway=draft_gateway)
    save_policy = DebounceSavePolicy(
        room_saver=room_saver,
        delay=0.3,
        check_interval=0.1,
    )
    await save_policy.start()
    lifecycle_handler = RoomLifecycleHandler(
        clock=TimestampClock(),
        registry=registry,
        finalize_room_save=_build_finalize_room_save(
            draft_gateway=draft_gateway,
            version_write_gateway=version_write_gateway,
            s3_client=s3_client,
        ),
        save_policy=save_policy,
    )
    publisher: RoomEventPublisher = InMemoryRoomEventPublisher()
    publisher.subscribe(lifecycle_handler)

    try:
        await publisher.publish_room_modified(document_location)
        draft = await _wait_for_draft(
            redis_client,
            document_location.element_id.value,
            timeout=2.0,
        )
        assert draft == snapshot
    finally:
        await save_policy.stop()


@pytest.mark.asyncio
async def test_full_save_flow_saves_current_on_room_close(
    redis_client: Redis,
    s3_client: S3Client,
    document_location: DocumentLocation,
) -> None:
    snapshot = _make_valid_ydoc_snapshot()
    room = EmptyFakeRoom(snapshot=snapshot)
    draft_gateway = _build_draft_gateway(redis_client=redis_client, s3_client=s3_client)
    version_write_gateway = DocumentVersionWriteGatewayImpl(s3_client=s3_client)
    registry = InMemoryRoomRegistry()
    await registry.register(document_location, room)

    room_saver = RoomSaver(registry=registry, draft_gateway=draft_gateway)
    save_policy = DebounceSavePolicy(
        room_saver=room_saver,
        delay=0.3,
        check_interval=0.1,
    )
    await save_policy.start()
    lifecycle_handler = RoomLifecycleHandler(
        clock=TimestampClock(),
        registry=registry,
        finalize_room_save=_build_finalize_room_save(
            draft_gateway=draft_gateway,
            version_write_gateway=version_write_gateway,
            s3_client=s3_client,
        ),
        save_policy=save_policy,
    )
    publisher: RoomEventPublisher = InMemoryRoomEventPublisher()
    publisher.subscribe(lifecycle_handler)

    try:
        await publisher.publish_room_modified(document_location)
        await _wait_for_draft(
            redis_client,
            document_location.element_id.value,
            timeout=2.0,
        )
        await draft_gateway.stage_room_save(
            document_location,
            SaveToCurrentRoomSaveChoice(),
        )
        await publisher.publish_client_left(document_location, _test_actor())

        current_key = StorageKeys.s3_current(
            document_location.group_id.value,
            document_location.element_id.value,
        )
        response = await s3_client.get_object(Bucket="documents", Key=current_key)
        current_body = await response["Body"].read()
        assert current_body == snapshot

        current_meta_key = StorageKeys.s3_current_meta(
            document_location.group_id.value,
            document_location.element_id.value,
        )
        current_meta_response = await s3_client.get_object(
            Bucket="documents",
            Key=current_meta_key,
        )
        current_meta = json.loads((await current_meta_response["Body"].read()).decode())
        assert current_meta["version_id"] is None
        assert current_meta["name"] is None

        draft_after = await redis_client.get(
            StorageKeys.redis(document_location.element_id.value, "draft")
        )
        assert draft_after is None
    finally:
        await save_policy.stop()


@pytest.mark.asyncio
async def test_full_save_flow_creates_named_version_on_room_close(
    redis_client: Redis,
    s3_client: S3Client,
    document_location: DocumentLocation,
) -> None:
    snapshot = _make_valid_ydoc_snapshot()
    room = EmptyFakeRoom(snapshot=snapshot)
    draft_gateway = _build_draft_gateway(redis_client=redis_client, s3_client=s3_client)
    version_write_gateway = DocumentVersionWriteGatewayImpl(s3_client=s3_client)
    registry = InMemoryRoomRegistry()
    await registry.register(document_location, room)

    room_saver = RoomSaver(registry=registry, draft_gateway=draft_gateway)
    save_policy = DebounceSavePolicy(
        room_saver=room_saver,
        delay=0.3,
        check_interval=0.1,
    )
    await save_policy.start()
    lifecycle_handler = RoomLifecycleHandler(
        clock=TimestampClock(),
        registry=registry,
        finalize_room_save=_build_finalize_room_save(
            draft_gateway=draft_gateway,
            version_write_gateway=version_write_gateway,
            s3_client=s3_client,
        ),
        save_policy=save_policy,
    )
    publisher: RoomEventPublisher = InMemoryRoomEventPublisher()
    publisher.subscribe(lifecycle_handler)

    try:
        await publisher.publish_room_modified(document_location)
        await _wait_for_draft(
            redis_client,
            document_location.element_id.value,
            timeout=2.0,
        )
        await draft_gateway.stage_room_save(
            document_location,
            SaveAsNewVersionRoomSaveChoice(version_name="Release"),
        )
        await publisher.publish_client_left(document_location, _test_actor())

        current_meta_key = StorageKeys.s3_current_meta(
            document_location.group_id.value,
            document_location.element_id.value,
        )
        current_meta_response = await s3_client.get_object(
            Bucket="documents",
            Key=current_meta_key,
        )
        current_meta = json.loads((await current_meta_response["Body"].read()).decode())
        assert current_meta["name"] == "Release"
        assert current_meta["version_id"] is not None

        version_snapshot_key = StorageKeys.s3_version_snapshot(
            document_location.group_id.value,
            document_location.element_id.value,
            current_meta["version_id"],
        )
        version_response = await s3_client.get_object(
            Bucket="documents",
            Key=version_snapshot_key,
        )
        version_snapshot = await version_response["Body"].read()
        assert version_snapshot == snapshot

        draft_after = await redis_client.get(
            StorageKeys.redis(document_location.element_id.value, "draft")
        )
        assert draft_after is None
    finally:
        await save_policy.stop()
