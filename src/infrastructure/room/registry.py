import asyncio

from application.ports.room import Room
from application.ports.room.registry import RoomRegistry
from domain.value_objects import Location


class InMemoryRoomRegistry(RoomRegistry):

    def __init__(self) -> None:
        self._rooms: dict[str, Room] = {}
        self._locations: dict[str, Location] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    async def get(self, location: Location) -> Room | None:
        return self._rooms.get(location.full_path)

    async def register(self, location: Location, room: Room) -> Room:
        key = location.full_path
        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:
            existing = self._rooms.get(key)
            if existing is not None:
                return existing
            self._rooms[key] = room
            self._locations[key] = location
            return room

    async def remove(self, location: Location) -> None:
        key = location.full_path
        self._rooms.pop(key, None)
        self._locations.pop(key, None)
        self._locks.pop(key, None)

    def get_all(self) -> dict[str, Room]:
        return dict(self._rooms)

    def get_location(self, path: str) -> Location | None:
        return self._locations.get(path)
