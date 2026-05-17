from typing import Protocol, Sequence

from domain.entities import Document
from domain.entities import DocumentLocation
from domain.value_objects.id import DocumentGroupId


class DocumentCommandGateway(Protocol):

    async def add(self, document: Document) -> None: ...


class DocumentQueryGateway(Protocol):

    async def by_location(self, location: DocumentLocation) -> Document | None: ...

    async def by_group(
        self, group_id: DocumentGroupId
    ) -> Sequence[Document] | None: ...


class EditableDocumentQueryGateway(Protocol):

    async def by_location(self, location: DocumentLocation) -> Document | None: ...
