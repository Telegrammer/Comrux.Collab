from domain.value_objects import Location, Actor
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class RoomEvent(ABC):
    location: Location

    @abstractmethod
    async def accept(self, visitor: "RoomEventListener") -> None:
        raise NotImplementedError


@dataclass(frozen=True)
class ActorEvent(RoomEvent, ABC):
    actor: Actor


@dataclass(frozen=True)
class ClientJoinedEvent(ActorEvent):

    async def accept(self, visitor: "RoomEventListener") -> None:
        await visitor.on_client_joined(self)


@dataclass(frozen=True)
class ClientLeftEvent(ActorEvent):

    async def accept(self, visitor: "RoomEventListener") -> None:
        await visitor.on_client_left(self)


@dataclass(frozen=True)
class RoomEmptyEvent(RoomEvent):

    async def accept(self, visitor: "RoomEventListener") -> None:
        await visitor.on_room_empty(self)


@dataclass(frozen=True)
class RoomModifiedEvent(RoomEvent):

    async def accept(self, visitor: "RoomEventListener") -> None:
        await visitor.on_room_modified(self)


class RoomEventListener(ABC):

    @abstractmethod
    async def on_client_joined(self, event: ClientJoinedEvent) -> None:
        raise NotImplementedError

    @abstractmethod
    async def on_client_left(self, event: ClientLeftEvent) -> None:
        raise NotImplementedError

    @abstractmethod
    async def on_room_empty(self, event: RoomEmptyEvent) -> None:
        raise NotImplementedError

    @abstractmethod
    async def on_room_modified(self, event: RoomModifiedEvent) -> None:
        raise NotImplementedError


class RoomEventPublisher(ABC):

    @abstractmethod
    def subscribe(self, listener: RoomEventListener) -> None:
        raise NotImplementedError

    @abstractmethod
    async def publish_client_joined(self, location: Location, actor: Actor) -> None:
        raise NotImplementedError

    @abstractmethod
    async def publish_client_left(self, location: Location, actor: Actor) -> None:
        raise NotImplementedError

    @abstractmethod
    async def publish_room_empty(self, location: Location) -> None:
        raise NotImplementedError

    @abstractmethod
    async def publish_room_modified(self, location: Location) -> None:
        raise NotImplementedError
