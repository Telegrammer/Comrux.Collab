from dataclasses import dataclass, field

from .base import Entity
from ..value_objects import DocumentId, DocumentGroupId, Location, DocumentVersionId


@dataclass
class DocumentLocation(Location[DocumentId, DocumentGroupId]): ...


@dataclass(kw_only=True)
class Document(Entity[DocumentId]):

    location: DocumentLocation
    current_version: DocumentVersionId
    content: bytes = field(default=b"", repr=False)
    state_vector: bytes = field(default=b"", repr=False)
