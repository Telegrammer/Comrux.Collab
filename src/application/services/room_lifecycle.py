import logging

from datetime import datetime

from application.ports import Clock
from application.ports.gateways import DocumentVersionCommandGateway
from application.ports.room.events import (
    ClientLeftEvent,
    ClientJoinedEvent,
    RoomEmptyEvent,
    RoomModifiedEvent,
    RoomEventListener,
)
from application.ports.room.registry import RoomRegistry
from application.ports.room.save_policy import SavePolicy
from domain.entities.version import DocumentVersion

logger = logging.getLogger(__name__)


class RoomLifecycleHandler(RoomEventListener):

    def __init__(
        self,
        clock: Clock,
        registry: RoomRegistry,
        gateway: DocumentVersionCommandGateway,
        save_policy: SavePolicy,
    ) -> None:
        self._clock = clock
        self._registry = registry
        self._gateway = gateway
        self._save_policy = save_policy

    async def on_client_joined(self, event: ClientJoinedEvent) -> None: ...

    async def on_client_left(self, event: ClientLeftEvent) -> None:
        now: datetime = self._clock.now()
        room = await self._registry.get(event.location)
        if room is None or not room.is_empty:
            return

        logger.info("Room empty: %s — committing version", event.location.full_path)

        try:
            await self._save_policy.on_room_closed(event.location)
            snapshot: bytes = await room.get_snapshot()
            version: DocumentVersion = await self._gateway.commit_version(
                event.location,
                snapshot,
                now,
            )
            logger.info(
                "Version %d committed: %s",
                version.id_,
                event.location.full_path,
            )
        except Exception:
            logger.exception("Failed: %s", event.location.full_path)
        finally:
            await room.close()
            await self._registry.remove(event.location)

    async def on_room_empty(self, event: RoomEmptyEvent) -> None: ...

    async def on_room_modified(self, event: RoomModifiedEvent) -> None:
        await self._save_policy.on_room_modified(event.location)
