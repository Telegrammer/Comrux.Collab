from dataclasses import dataclass, field

from .base import Entity
from ..value_objects import DocumentId, DocumentGroupId, Location, DocumentVersionId


@dataclass(frozen=True)
class DocumentLocation(Location[DocumentId, DocumentGroupId]): ...


@dataclass(kw_only=True)
class Document(Entity[DocumentId]):

    location: DocumentLocation
    current_version: DocumentVersionId | None
    content: bytes = field(default=b"", repr=False)
