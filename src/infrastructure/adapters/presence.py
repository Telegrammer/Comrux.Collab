from application.ports.presence import PresenceTracker
from domain.value_objects.actor import Actor
from domain.value_objects import Location


class InMemoryPresenceTracker(PresenceTracker):

    def __init__(self) -> None:

        self._rooms: dict[str, dict[str, Actor]] = {}

    async def add(self, location: Location, actor: Actor) -> None:
        key = location.full_path
        if key not in self._rooms:
            self._rooms[key] = {}
        self._rooms[key][actor.id] = actor

    async def remove(self, location: Location, actor_id: str) -> None:
        key = location.full_path
        if key in self._rooms:
            self._rooms[key].pop(actor_id, None)
            if not self._rooms[key]:
                del self._rooms[key]

    async def get_actors(self, location: Location) -> list[Actor]:
        return list(self._rooms.get(location.full_path, {}).values())

    async def get_many(
        self,
        locations: list[Location],
    ) -> dict[Location, list[Actor]]:
        return {
            location: list(self._rooms.get(location.full_path, {}).values())
            for location in locations
        }

    async def get_all(self) -> dict[str, list[Actor]]:
        return {path: list(actors.values()) for path, actors in self._rooms.items()}
