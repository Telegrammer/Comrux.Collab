import asyncio
import logging
import weakref

from application.ports.gateways import DocumentVersionCommandGateway
from application.ports.room import RoomRegistry
from domain.value_objects import Location

logger = logging.getLogger(__name__)


class RoomSaver:

    def __init__(
        self,
        registry: RoomRegistry,
        command_gateway: DocumentVersionCommandGateway,
    ) -> None:
        self._registry = registry
        self._gateway = command_gateway
        self._locks: weakref.WeakValueDictionary[str, asyncio.Lock] = (
            weakref.WeakValueDictionary()
        )

    async def save_if_dirty(self, location: Location) -> bool:
        lock = self._locks.setdefault(location.full_path, asyncio.Lock())

        async with lock:
            room = await self._registry.get(location)
            if room is None or not room.is_dirty:
                return False

            snapshot = await room.get_snapshot()
            await self._gateway.save_draft(location, snapshot)
            room.mark_clean()
            logger.debug("Draft saved: %s", location.full_path)
            return True
