from abc import ABC, abstractmethod

from domain.entities import DocumentVersion, DocumentLocation


class DocumentVersionCommandGateway(ABC):

    @abstractmethod
    async def save_draft(
        self,
        location: DocumentLocation,
        snapshot: bytes,
    ) -> None: ...

    @abstractmethod
    async def discard_draft(self, location: DocumentLocation) -> None: ...

    @abstractmethod
    async def commit_version(
        self,
        location: DocumentLocation,
        snapshot: bytes,
    ) -> DocumentVersion: ...

    @abstractmethod
    async def delete_document(self, location: DocumentLocation) -> None: ...

    @abstractmethod
    async def delete_documents(self, locations: list[DocumentLocation]) -> None: ...

    @abstractmethod
    async def delete_group(self, group_id: str) -> None: ...


class DocumentVersionQueryGateway(ABC):

    @abstractmethod
    async def load_draft(
        self,
        location: DocumentLocation,
    ) -> bytes | None: ...

    @abstractmethod
    async def get_version(
        self,
        location: DocumentLocation,
        version_number: int,
    ) -> DocumentVersion | None: ...

    @abstractmethod
    async def get_latest_version(
        self,
        location: DocumentLocation,
    ) -> DocumentVersion | None: ...

    @abstractmethod
    async def list_versions(
        self,
        location: DocumentLocation,
    ) -> list[DocumentVersion]: ...
