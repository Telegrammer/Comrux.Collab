from abc import ABC, abstractmethod
from domain.entities.base import Entity
from .room import Room


class RoomFactory(ABC):

    @abstractmethod
    def create_room[T: Entity](self, entity: T) -> Room:
        raise NotImplementedError
