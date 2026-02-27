from abc import abstractmethod, ABC
from domain.value_objects import Location
from .room import Room


class RoomRegistry(ABC):

    @abstractmethod
    async def register(self, location: Location, room: Room) -> Room:
        raise NotImplementedError

    @abstractmethod
    async def get(self, location: Location) -> Room | None:
        raise NotImplementedError

    @abstractmethod
    async def remove(self, location: Location) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_all(self) -> dict[str, Room]:
        raise NotImplementedError

    @abstractmethod
    def get_location(self, path: str) -> Location | None:
        raise NotImplementedError
