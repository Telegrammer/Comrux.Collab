import logging

from datetime import datetime

from application.ports import Clock
from application.compositions import FinalizeRoomSaveComposition
from application.ports.room.events import (
    ClientLeftEvent,
    ClientJoinedEvent,
    RoomEmptyEvent,
    RoomModifiedEvent,
    RoomEventListener,
)
from application.ports.room.registry import RoomRegistry
from application.ports.room.save_policy import SavePolicy
from application.usecases import FinalizeRoomSaveRequest

logger = logging.getLogger(__name__)


class RoomLifecycleHandler(RoomEventListener):
    def __init__(
        self,
        clock: Clock,
        registry: RoomRegistry,
        finalize_room_save: FinalizeRoomSaveComposition,
        save_policy: SavePolicy,
    ) -> None:
        self._clock = clock
        self._registry = registry
        self._finalize_room_save = finalize_room_save
        self._save_policy = save_policy

    async def on_client_joined(self, event: ClientJoinedEvent) -> None: ...

    async def on_client_left(self, event: ClientLeftEvent) -> None:
        now: datetime = self._clock.now()
        room = await self._registry.get(event.location)
        if room is None or not room.is_empty:
            return

        try:
            await self._save_policy.on_room_closed(event.location)
            snapshot: bytes = await room.get_snapshot()
            await self._finalize_room_save(
                FinalizeRoomSaveRequest(
                    location=event.location,
                    snapshot=snapshot,
                    now=now,
                )
            )
        except Exception:
            logger.exception("Failed: %s", event.location.full_path)
        finally:
            await room.close()
            await self._registry.remove(event.location)

    async def on_room_empty(self, event: RoomEmptyEvent) -> None: ...

    async def on_room_modified(self, event: RoomModifiedEvent) -> None:
        await self._save_policy.on_room_modified(event.location)
