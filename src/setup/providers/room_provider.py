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
    EditableDocumentQueryGateway,
    DocumentDraftGateway,
    DocumentVersionQueryGateway,
    DocumentVersionWriteGateway,
)
from application.ports.presence import PresenceTracker
from application.services.room_saver import RoomSaver
from application.services.room_lifecycle import RoomLifecycleHandler
from application.services.room_presence import RoomPresenceHandler
from application.usecases import FinalizeRoomSaveUsecase
from application.compositions import FinalizeRoomSaveComposition

from infrastructure.room.registry import InMemoryRoomRegistry
from infrastructure.room.factory import YjsRoomFactory
from infrastructure.room.events import InMemoryRoomEventPublisher
from infrastructure.room.save_policies.debounce import DebounceSavePolicy
from infrastructure.room.save_policies.periodic import PeriodicSavePolicy
from infrastructure.room.save_policies.composite import CompositeSavePolicy
from infrastructure.adapters.presence import InMemoryPresenceTracker

from infrastructure.adapters.gateways.document import (
    PublishedDocumentQueryGatewayImpl,
    EditableDocumentQueryGatewayImpl,
)
from infrastructure.adapters.gateways.document_version import (
    DocumentDraftGatewayImpl,
    DocumentVersionQueryGatewayImpl,
    DocumentVersionWriteGatewayImpl,
)


class RoomProvider(Provider):
    scope = Scope.APP

    settings = from_context(Settings)

    # ── Gateways ─────────────────────────────────────────────

    @provide
    def document_query_gateway(
        self,
        s3_client: S3Client,
    ) -> DocumentQueryGateway:
        return PublishedDocumentQueryGatewayImpl(s3_client=s3_client)

    @provide
    def editable_document_query_gateway(
        self,
        redis: Redis,
        document_query_gateway: DocumentQueryGateway,
    ) -> EditableDocumentQueryGateway:
        return EditableDocumentQueryGatewayImpl(
            redis=redis,
            published_gateway=document_query_gateway,
        )

    @provide
    def draft_gateway(
        self,
        redis: Redis,
    ) -> DocumentDraftGateway:
        return DocumentDraftGatewayImpl(
            redis=redis,
        )

    @provide
    def version_write_gateway(
        self,
        s3_client: S3Client,
    ) -> DocumentVersionWriteGateway:
        return DocumentVersionWriteGatewayImpl(s3_client=s3_client)

    @provide
    def version_query_gateway(
        self,
        s3_client: S3Client,
    ) -> DocumentVersionQueryGateway:
        return DocumentVersionQueryGatewayImpl(s3_client=s3_client)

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
    finalize_room_save_usecase = provide(FinalizeRoomSaveUsecase)
    finalize_room_save_composition = provide(FinalizeRoomSaveComposition)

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
        finalize_room_save: FinalizeRoomSaveComposition,
        save_policy: SavePolicy,
    ) -> RoomLifecycleHandler:
        return RoomLifecycleHandler(
            clock=clock,
            registry=registry,
            finalize_room_save=finalize_room_save,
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
