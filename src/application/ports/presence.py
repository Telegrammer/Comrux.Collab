# application/ports/presence.py
from abc import ABC, abstractmethod


from domain.value_objects import Location, Actor


class PresenceTracker(ABC):

    @abstractmethod
    async def add(self, location: Location, actor: Actor) -> None:
        raise NotImplementedError

    @abstractmethod
    async def remove(self, location: Location, actor_id: str) -> None:
        raise NotImplementedError

    @abstractmethod
    async def get_actors(self, location: Location) -> list[Actor]:
        raise NotImplementedError

    @abstractmethod
    async def get_many(
        self,
        locations: list[Location],
    ) -> dict[Location, list[Actor]]:
        raise NotImplementedError

    @abstractmethod
    async def get_all(self) -> dict[str, list[Actor]]:
        raise NotImplementedError
