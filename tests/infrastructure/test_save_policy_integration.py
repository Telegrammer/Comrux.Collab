"""Integration tests for save_policy and document save events.

Pillars: protection, refactor-resistance — validate full chain from RoomModifiedEvent
to Redis draft persistence via SavePolicy and RoomSaver.
target_file: tests/infrastructure/test_save_policy_integration.py — save policy + events.
"""
import asyncio
import time

import pytest
import y_py as Y
from redis.asyncio import Redis
from types_aiobotocore_s3 import S3Client

from application.ports.room import RoomEventPublisher
from application.services.room_lifecycle import RoomLifecycleHandler
from application.services.room_saver import RoomSaver
from domain.entities.document import DocumentLocation
from domain.value_objects import Actor
from domain.ports import CRDTCodec
from domain.services import DocumentVersionService
from infrastructure.adapters import StorageKeys
from infrastructure.adapters.crdt_codec import YjsCRDTCodec
from infrastructure.adapters.gateways.document_version import DocumentVersionCommandGatewayImpl
from infrastructure.adapters.timestamp_clock import TimestampClock
from infrastructure.room.events import InMemoryRoomEventPublisher
from infrastructure.room.registry import InMemoryRoomRegistry
from infrastructure.room.save_policies.debounce import DebounceSavePolicy
from infrastructure.room.save_policies.periodic import PeriodicSavePolicy

from tests.conftest import minio_required


def _redis_available() -> bool:
    try:
        import redis as redis_sync
        r = redis_sync.Redis(host="localhost", port=6381, db=0)
        r.ping()
        r.close()
        return True
    except Exception:
        return False


redis_required = pytest.mark.skipif(
    not _redis_available(),
    reason="Redis not running. Start with: docker compose up -d",
)


# ── FakeRoom ────────────────────────────────────────────────────────────────────


class FakeRoom:
    """Room implementation for testing: controllable dirty state and snapshot."""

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
        pass

    async def close(self) -> None:
        pass


class EmptyFakeRoom(FakeRoom):
    """Room that appears empty — triggers commit on client_left."""

    @property
    def is_empty(self) -> bool:
        return True


# ── Helpers ────────────────────────────────────────────────────────────────────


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
    """Produce valid Y.Doc bytes for DocumentVersionService.create_version."""
    ydoc = Y.YDoc()
    return Y.encode_state_as_update(ydoc)


def _test_actor() -> Actor:
    """Actor for infrastructure tests."""
    return Actor(id="test-user-1", name="Test User")


# ── Tests ────────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_debounce_save_policy_persists_draft_to_redis(
    redis_client: Redis,
    s3_client: S3Client,
    document_location: DocumentLocation,
) -> None:
    """DebounceSavePolicy: room_modified -> wait delay -> draft in Redis."""
    snapshot = b"debounce-save-snapshot"
    room = FakeRoom(snapshot=snapshot)

    crdt_codec: CRDTCodec = YjsCRDTCodec()
    version_service = DocumentVersionService(crdt_codec=crdt_codec)
    gateway = DocumentVersionCommandGatewayImpl(
        s3_client=s3_client,
        redis=redis_client,
        version_service=version_service,
        bucket="documents",
        draft_ttl=60,
    )
    registry = InMemoryRoomRegistry()
    await registry.register(document_location, room)

    room_saver = RoomSaver(registry=registry, command_gateway=gateway)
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
        assert draft is not None
        assert draft == snapshot
    finally:
        await save_policy.stop()


@pytest.mark.asyncio
async def test_periodic_save_policy_persists_draft_to_redis(
    redis_client: Redis,
    s3_client: S3Client,
    document_location: DocumentLocation,
) -> None:
    """PeriodicSavePolicy: dirty room -> wait one cycle -> draft in Redis."""
    snapshot = b"periodic-save-snapshot"
    room = FakeRoom(snapshot=snapshot)

    crdt_codec: CRDTCodec = YjsCRDTCodec()
    version_service = DocumentVersionService(crdt_codec=crdt_codec)
    gateway = DocumentVersionCommandGatewayImpl(
        s3_client=s3_client,
        redis=redis_client,
        version_service=version_service,
        bucket="documents",
        draft_ttl=60,
    )
    registry = InMemoryRoomRegistry()
    await registry.register(document_location, room)

    room_saver = RoomSaver(registry=registry, command_gateway=gateway)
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
        assert draft is not None
        assert draft == snapshot
    finally:
        await save_policy.stop()


@pytest.mark.asyncio
async def test_room_modified_event_triggers_save_via_lifecycle_handler(
    redis_client: Redis,
    s3_client: S3Client,
    document_location: DocumentLocation,
) -> None:
    """Full chain: EventPublisher -> LifecycleHandler -> SavePolicy -> Redis."""
    snapshot = b"lifecycle-event-snapshot"
    room = FakeRoom(snapshot=snapshot)

    crdt_codec: CRDTCodec = YjsCRDTCodec()
    version_service = DocumentVersionService(crdt_codec=crdt_codec)
    gateway = DocumentVersionCommandGatewayImpl(
        s3_client=s3_client,
        redis=redis_client,
        version_service=version_service,
        bucket="documents",
        draft_ttl=60,
    )
    registry = InMemoryRoomRegistry()
    await registry.register(document_location, room)

    room_saver = RoomSaver(registry=registry, command_gateway=gateway)
    save_policy = DebounceSavePolicy(
        room_saver=room_saver,
        delay=0.3,
        check_interval=0.1,
    )
    await save_policy.start()

    lifecycle_handler = RoomLifecycleHandler(
        clock=TimestampClock(),
        registry=registry,
        gateway=gateway,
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
        assert draft is not None
        assert draft == snapshot
    finally:
        await save_policy.stop()


@pytest.mark.asyncio
async def test_full_save_flow_draft_then_commit_to_minio_on_room_close(
    redis_client: Redis,
    s3_client: S3Client,
    document_location: DocumentLocation,
) -> None:
    """Full flow: draft in Redis -> client leaves -> commit to MinIO."""
    snapshot = _make_valid_ydoc_snapshot()
    room = EmptyFakeRoom(snapshot=snapshot)

    crdt_codec: CRDTCodec = YjsCRDTCodec()
    version_service = DocumentVersionService(crdt_codec=crdt_codec)
    gateway = DocumentVersionCommandGatewayImpl(
        s3_client=s3_client,
        redis=redis_client,
        version_service=version_service,
        bucket="documents",
        draft_ttl=60,
    )
    registry = InMemoryRoomRegistry()
    await registry.register(document_location, room)

    room_saver = RoomSaver(registry=registry, command_gateway=gateway)
    save_policy = DebounceSavePolicy(
        room_saver=room_saver,
        delay=0.3,
        check_interval=0.1,
    )
    await save_policy.start()

    lifecycle_handler = RoomLifecycleHandler(
        clock=TimestampClock(),
        registry=registry,
        gateway=gateway,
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
        assert draft is not None
        assert draft == snapshot

        await publisher.publish_client_left(document_location, _test_actor())

        group_id = document_location.group_id.value
        doc_id = document_location.element_id.value

        latest_key = StorageKeys.s3_latest(group_id, doc_id)
        resp = await s3_client.get_object(Bucket="documents", Key=latest_key)
        latest_body = await resp["Body"].read()
        assert latest_body == snapshot

        version_prefix = StorageKeys.s3_version_prefix(group_id, doc_id, 1)
        version_resp = await s3_client.get_object(
            Bucket="documents",
            Key=f"{version_prefix}/snapshot.bin",
        )
        version_snapshot = await version_resp["Body"].read()
        assert version_snapshot == snapshot

        draft_key = StorageKeys.redis(doc_id, "draft")
        draft_after = await redis_client.get(draft_key)
        assert draft_after is None

        version_key = StorageKeys.redis(doc_id, "version")
        version_raw = await redis_client.get(version_key)
        assert version_raw is not None
        assert int(version_raw) == 1
    finally:
        await save_policy.stop()
