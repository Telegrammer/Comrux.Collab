from dishka import Provider, provide, Scope, from_context
from types_aiobotocore_s3 import S3Client
from redis.asyncio import Redis

from setup.config import Settings

from application.ports import Clock
from application.ports.room import (
    RoomRegistry,
    RoomFactory,
    RoomEventPublisher,
    SavePolicy,
)
from application.ports.gateways import (
    DocumentQueryGateway,
    DocumentVersionCommandGateway,
    DocumentVersionQueryGateway,
)
from application.ports.presence import PresenceTracker
from application.services.room_saver import RoomSaver
from application.services.room_lifecycle import RoomLifecycleHandler
from application.services.room_presence import RoomPresenceHandler

from domain.services import DocumentVersionService

from infrastructure.room.registry import InMemoryRoomRegistry
from infrastructure.room.factory import YjsRoomFactory
from infrastructure.room.events import InMemoryRoomEventPublisher
from infrastructure.room.save_policies.debounce import DebounceSavePolicy
from infrastructure.room.save_policies.periodic import PeriodicSavePolicy
from infrastructure.room.save_policies.composite import CompositeSavePolicy
from infrastructure.adapters.presence import InMemoryPresenceTracker

from infrastructure.adapters.gateways.document import DocumentQueryGatewayImpl
from infrastructure.adapters.gateways.document_version import (
    DocumentVersionCommandGatewayImpl,
    DocumentVersionQueryGatewayImpl,
)


class RoomProvider(Provider):
    scope = Scope.APP

    settings = from_context(Settings)

    # ── Gateways ─────────────────────────────────────────────

    @provide
    def document_query_gateway(
        self,
        s3_client: S3Client,
        redis: Redis,
    ) -> DocumentQueryGateway:
        return DocumentQueryGatewayImpl(s3_client=s3_client, redis=redis)

    @provide
    def version_command_gateway(
        self,
        s3_client: S3Client,
        redis: Redis,
        version_service: DocumentVersionService,
    ) -> DocumentVersionCommandGateway:
        return DocumentVersionCommandGatewayImpl(
            s3_client=s3_client,
            redis=redis,
            version_service=version_service,
        )

    @provide
    def version_query_gateway(
        self,
        s3_client: S3Client,
        redis: Redis,
    ) -> DocumentVersionQueryGateway:
        return DocumentVersionQueryGatewayImpl(s3_client=s3_client, redis=redis)

    # ── Registry + Presence ──────────────────────────────────

    room_registry = provide(
        source=InMemoryRoomRegistry,
        provides=RoomRegistry,
    )

    presence_tracker = provide(
        source=InMemoryPresenceTracker,
        provides=PresenceTracker,
    )

    # ── Saver ────────────────────────────────────────────────

    room_saver = provide(RoomSaver)

    # ── Save Policy ──────────────────────────────────────────

    @provide
    def save_policy(
        self,
        room_saver: RoomSaver,
        registry: RoomRegistry,
    ) -> SavePolicy:
        return CompositeSavePolicy(
            [
                DebounceSavePolicy(room_saver=room_saver),
                PeriodicSavePolicy(room_saver=room_saver, registry=registry),
            ]
        )

    # ── Event Handlers ───────────────────────────────────────

    @provide
    def lifecycle_handler(
        self,
        clock: Clock,
        registry: RoomRegistry,
        gateway: DocumentVersionCommandGateway,
        save_policy: SavePolicy,
    ) -> RoomLifecycleHandler:
        return RoomLifecycleHandler(
            clock=clock,
            registry=registry,
            gateway=gateway,
            save_policy=save_policy,
        )

    @provide
    def presence_handler(
        self,
        presence: PresenceTracker,
    ) -> RoomPresenceHandler:
        return RoomPresenceHandler(presence=presence)

    # ── Event Publisher ──────────────────────────────────────

    @provide
    def event_publisher(
        self,
        lifecycle_handler: RoomLifecycleHandler,
        presence_handler: RoomPresenceHandler,
    ) -> RoomEventPublisher:
        publisher = InMemoryRoomEventPublisher()
        publisher.subscribe(lifecycle_handler)
        publisher.subscribe(presence_handler)
        return publisher

    # ── Factory ──────────────────────────────────────────────

    @provide
    def room_factory(
        self,
        event_publisher: RoomEventPublisher,
    ) -> RoomFactory:
        return YjsRoomFactory(event_publisher=event_publisher)
