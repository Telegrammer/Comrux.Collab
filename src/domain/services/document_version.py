from datetime import datetime

from domain.value_objects.id import DocumentId, DocumentVersionId
from domain.ports import CRDTCodec
from domain.entities import DocumentVersion


class DocumentVersionService:

    def __init__(self, crdt_codec: CRDTCodec) -> None:
        self._codec = crdt_codec

    def create_version(
        self,
        document_id: DocumentId,
        version: DocumentVersionId,
        name: str,
        current_snapshot: bytes,
        previous_state: bytes | None,
        now: datetime,
    ) -> DocumentVersion:

        current_state = self._codec.extract_state_vector(current_snapshot)

        delta = (
            self._codec.compute_delta(current_snapshot, previous_state)
            if previous_state
            else current_snapshot
        )

        return DocumentVersion(
            id_=version,
            document=document_id,
            name=name,
            snapshot=current_snapshot,
            delta=delta,
            state_vector=current_state,
            created_at=now,
        )

    def extract_state_vector(self, snapshot: bytes) -> bytes:
        return self._codec.extract_state_vector(snapshot)
