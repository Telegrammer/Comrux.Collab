from datetime import datetime
from dataclasses import dataclass, field

from .base import Entity
from ..value_objects import DocumentVersionId, DocumentId


@dataclass(kw_only=True)
class DocumentVersion(Entity[DocumentVersionId]):

    document: DocumentId
    name: str
    snapshot: bytes = field(repr=False)
    delta: bytes = field(repr=False)
    state_vector: bytes = field(repr=False)
    created_at: datetime
