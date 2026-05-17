import json
from dataclasses import dataclass
from datetime import datetime

from application.ports.gateways import RoomSaveAction, RoomSaveChoice
from domain.entities import DocumentVersion
from domain.entities.document import DocumentLocation
from domain.value_objects.id import DocumentVersionId


@dataclass(frozen=True)
class VersionMetaDTO:
    version_id: str
    name: str
    created_at: str


class DocumentVersionMapper:
    def to_entity(
        self,
        location: DocumentLocation,
        meta: VersionMetaDTO,
        snapshot: bytes,
        delta: bytes | None,
        state_vector: bytes | None,
    ) -> DocumentVersion:
        return DocumentVersion(
            id_=DocumentVersionId(meta.version_id),
            document=location.element_id,
            name=meta.name,
            snapshot=snapshot,
            delta=delta or b"",
            state_vector=state_vector or b"",
            created_at=datetime.fromisoformat(meta.created_at),
        )

    def parse_version_meta(self, raw: bytes) -> VersionMetaDTO:
        payload = json.loads(raw.decode())
        return VersionMetaDTO(
            version_id=payload["version_id"],
            name=payload["name"],
            created_at=payload["created_at"],
        )

    def to_version_meta_bytes(self, version: DocumentVersion) -> bytes:
        return json.dumps(
            {
                "version_id": version.id_,
                "name": version.name,
                "created_at": version.created_at.isoformat(),
            }
        ).encode()

    def to_current_meta_bytes(self, version: DocumentVersion | None) -> bytes:
        if version is None:
            payload = {
                "version_id": None,
                "name": None,
                "created_at": None,
            }
        else:
            payload = {
                "version_id": version.id_,
                "name": version.name,
                "created_at": version.created_at.isoformat(),
            }
        return json.dumps(payload).encode()

    def parse_current_version_id(self, raw: bytes) -> DocumentVersionId | None:
        payload = json.loads(raw.decode())
        version_id = payload.get("version_id")
        if not version_id:
            return None
        return DocumentVersionId(version_id)

    def to_room_save_bytes(self, choice: RoomSaveChoice) -> bytes:
        payload = {
            "action": choice.action.value,
            "version_name": choice.version_name,
        }
        return json.dumps(payload).encode()

    def parse_room_save_choice(self, raw: bytes) -> RoomSaveChoice:
        payload = json.loads(raw.decode())
        action = RoomSaveAction(payload["action"])
        return RoomSaveChoice.from_action(
            action=action,
            version_name=payload.get("version_name"),
        )
