from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol, TypeVar

from domain.entities import DocumentLocation, DocumentVersion
from domain.value_objects import DocumentVersionId


class RoomSaveAction(StrEnum):
    SAVE_TO_CURRENT = "save_to_current"
    SAVE_AS_NEW_VERSION = "save_as_new_version"


RoomSaveVisitorResult = TypeVar("RoomSaveVisitorResult")


class RoomSaveChoiceVisitor(Protocol[RoomSaveVisitorResult]):
    async def visit_save_to_current(
        self,
        choice: "SaveToCurrentRoomSaveChoice",
    ) -> RoomSaveVisitorResult: ...

    async def visit_save_as_new_version(
        self,
        choice: "SaveAsNewVersionRoomSaveChoice",
    ) -> RoomSaveVisitorResult: ...


class RoomSaveChoice(ABC):
    action: RoomSaveAction

    @property
    def version_name(self) -> str | None:
        return None

    @abstractmethod
    async def accept(
        self,
        visitor: RoomSaveChoiceVisitor[RoomSaveVisitorResult],
    ) -> RoomSaveVisitorResult: ...

    @classmethod
    def from_action(
        cls,
        action: RoomSaveAction,
        version_name: str | None = None,
    ) -> "RoomSaveChoice":
        if action is RoomSaveAction.SAVE_TO_CURRENT:
            return SaveToCurrentRoomSaveChoice()
        return SaveAsNewVersionRoomSaveChoice(version_name=version_name)


@dataclass(frozen=True)
class SaveToCurrentRoomSaveChoice(RoomSaveChoice):
    action: RoomSaveAction = RoomSaveAction.SAVE_TO_CURRENT

    async def accept(
        self,
        visitor: RoomSaveChoiceVisitor[RoomSaveVisitorResult],
    ) -> RoomSaveVisitorResult:
        return await visitor.visit_save_to_current(self)


@dataclass(frozen=True)
class SaveAsNewVersionRoomSaveChoice(RoomSaveChoice):
    version_name: str | None = None
    action: RoomSaveAction = RoomSaveAction.SAVE_AS_NEW_VERSION

    async def accept(
        self,
        visitor: RoomSaveChoiceVisitor[RoomSaveVisitorResult],
    ) -> RoomSaveVisitorResult:
        return await visitor.visit_save_as_new_version(self)


class DocumentDraftGateway(ABC):

    @abstractmethod
    async def save_draft(
        self,
        location: DocumentLocation,
        snapshot: bytes,
    ) -> None: ...

    @abstractmethod
    async def discard_draft(self, location: DocumentLocation) -> None: ...

    @abstractmethod
    async def stage_room_save(
        self,
        location: DocumentLocation,
        choice: RoomSaveChoice,
    ) -> None: ...

    @abstractmethod
    async def pull_room_save(
        self,
        location: DocumentLocation,
    ) -> RoomSaveChoice | None: ...

    @abstractmethod
    async def get_state_vector(self, location: DocumentLocation) -> bytes | None: ...

    @abstractmethod
    async def write_state(
        self,
        location: DocumentLocation,
        state_vector: bytes,
        current_version_id: DocumentVersionId | str | None,
    ) -> None: ...

    @abstractmethod
    async def delete_documents(self, locations: list[DocumentLocation]) -> None: ...


class DocumentVersionWriteGateway(ABC):
    @abstractmethod
    async def write_version(
        self,
        location: DocumentLocation,
        version: DocumentVersion,
    ) -> None: ...

    @abstractmethod
    async def write_current(
        self,
        location: DocumentLocation,
        snapshot: bytes,
        version: DocumentVersion | None,
    ) -> None: ...

    @abstractmethod
    async def delete_documents(self, locations: list[DocumentLocation]) -> None: ...

    @abstractmethod
    async def delete_group(self, group_id: str) -> None: ...


class DocumentVersionQueryGateway(ABC):

    @abstractmethod
    async def get_version(
        self,
        location: DocumentLocation,
        version_id: DocumentVersionId,
    ) -> DocumentVersion | None: ...

    @abstractmethod
    async def get_current_version(
        self,
        location: DocumentLocation,
    ) -> DocumentVersion | None: ...

    @abstractmethod
    async def list_versions(
        self,
        location: DocumentLocation,
    ) -> list[DocumentVersion]: ...
