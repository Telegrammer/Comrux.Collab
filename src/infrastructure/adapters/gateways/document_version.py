from redis.asyncio import Redis
from types_aiobotocore_s3 import S3Client

from application.ports.gateways import (
    DocumentDraftGateway,
    DocumentVersionQueryGateway,
    DocumentVersionWriteGateway,
    RoomSaveChoice,
)
from domain.entities import DocumentVersion
from domain.entities.document import DocumentLocation
from domain.value_objects.id import DocumentVersionId
from infrastructure.adapters import StorageKeys
from infrastructure.adapters.gateways.document_version_mapper import (
    DocumentVersionMapper,
)
from infrastructure.adapters.gateways.document_version_stores import (
    VersionRedisStore,
    VersionS3ReadStore,
    VersionS3WriteStore,
)


class DocumentDraftGatewayImpl(DocumentDraftGateway):
    def __init__(
        self,
        redis: Redis,
        draft_ttl: int = 86400,
    ) -> None:
        self._redis = VersionRedisStore(redis=redis, draft_ttl=draft_ttl)
        self._mapper = DocumentVersionMapper()

    async def save_draft(
        self,
        location: DocumentLocation,
        snapshot: bytes,
    ) -> None:
        await self._redis.save_draft(location, snapshot)

    async def discard_draft(self, location: DocumentLocation) -> None:
        await self._redis.discard_draft(location)

    async def stage_room_save(
        self,
        location: DocumentLocation,
        choice: RoomSaveChoice,
    ) -> None:
        await self._redis.stage_room_save(
            location,
            self._mapper.to_room_save_bytes(choice),
        )

    async def pull_room_save(
        self,
        location: DocumentLocation,
    ) -> RoomSaveChoice | None:
        raw_choice = await self._redis.pull_room_save(location)
        if raw_choice is None:
            return None
        return self._mapper.parse_room_save_choice(raw_choice)

    async def get_state_vector(self, location: DocumentLocation) -> bytes | None:
        return await self._redis.get_state_vector(location)

    async def write_state(
        self,
        location: DocumentLocation,
        state_vector: bytes,
        current_version_id: DocumentVersionId | str | None,
    ) -> None:
        normalized_version_id: str | None
        if current_version_id is None:
            normalized_version_id = None
        elif isinstance(current_version_id, DocumentVersionId):
            normalized_version_id = current_version_id.value
        else:
            normalized_version_id = current_version_id
        await self._redis.write_state(
            location=location,
            state_vector=state_vector,
            current_version_id=normalized_version_id,
        )

    async def delete_documents(self, locations: list[DocumentLocation]) -> None:
        if not locations:
            return
        await self._redis.delete_documents_keys(locations)


class DocumentVersionWriteGatewayImpl(DocumentVersionWriteGateway):
    def __init__(
        self,
        s3_client: S3Client,
        bucket: str = "documents",
    ) -> None:
        self._s3_write = VersionS3WriteStore(s3_client=s3_client, bucket=bucket)
        self._mapper = DocumentVersionMapper()

    async def write_version(
        self,
        location: DocumentLocation,
        version: DocumentVersion,
    ) -> None:
        group_id = location.group_id.value
        doc_id = location.element_id.value
        version_id = version.id_
        await self._s3_write.put(
            StorageKeys.s3_version_snapshot(group_id, doc_id, version_id),
            version.snapshot,
        )
        await self._s3_write.put(
            StorageKeys.s3_version_delta(group_id, doc_id, version_id),
            version.delta,
        )
        await self._s3_write.put(
            StorageKeys.s3_version_state_vector(group_id, doc_id, version_id),
            version.state_vector,
        )
        await self._s3_write.put(
            StorageKeys.s3_version_meta(group_id, doc_id, version_id),
            self._mapper.to_version_meta_bytes(version),
        )

    async def write_current(
        self,
        location: DocumentLocation,
        snapshot: bytes,
        version: DocumentVersion | None,
    ) -> None:
        group_id = location.group_id.value
        doc_id = location.element_id.value
        await self._s3_write.put(StorageKeys.s3_current(group_id, doc_id), snapshot)
        await self._s3_write.put(
            StorageKeys.s3_current_meta(group_id, doc_id),
            self._mapper.to_current_meta_bytes(version),
        )

    async def delete_documents(self, locations: list[DocumentLocation]) -> None:
        if not locations:
            return
        for location in locations:
            await self._s3_write.delete_prefix(
                StorageKeys.s3_doc_prefix(
                    location.group_id.value,
                    location.element_id.value,
                )
            )

    async def delete_group(self, group_id: str) -> None:
        await self._s3_write.delete_prefix(StorageKeys.s3_group_prefix(group_id))


class DocumentVersionQueryGatewayImpl(DocumentVersionQueryGateway):
    def __init__(
        self,
        s3_client: S3Client,
        bucket: str = "documents",
    ) -> None:
        self._s3_read = VersionS3ReadStore(s3_client=s3_client, bucket=bucket)
        self._mapper = DocumentVersionMapper()

    async def get_version(
        self,
        location: DocumentLocation,
        version_id: DocumentVersionId,
    ) -> DocumentVersion | None:
        group_id = location.group_id.value
        doc_id = location.element_id.value
        snapshot = await self._s3_read.get(
            StorageKeys.s3_version_snapshot(group_id, doc_id, version_id.value)
        )
        if snapshot is None:
            return None
        delta = await self._s3_read.get(
            StorageKeys.s3_version_delta(group_id, doc_id, version_id.value)
        )
        state_vector = await self._s3_read.get(
            StorageKeys.s3_version_state_vector(group_id, doc_id, version_id.value)
        )
        meta_raw = await self._s3_read.get(
            StorageKeys.s3_version_meta(group_id, doc_id, version_id.value)
        )
        if meta_raw is None:
            return None
        meta = self._mapper.parse_version_meta(meta_raw)
        return self._mapper.to_entity(location, meta, snapshot, delta, state_vector)

    async def get_current_version(
        self,
        location: DocumentLocation,
    ) -> DocumentVersion | None:
        current_meta = await self._s3_read.get(
            StorageKeys.s3_current_meta(
                location.group_id.value, location.element_id.value
            )
        )
        if current_meta is None:
            return None
        version_id = self._mapper.parse_current_version_id(current_meta)
        if version_id is None:
            return None
        return await self.get_version(location, version_id)

    async def list_versions(
        self,
        location: DocumentLocation,
    ) -> list[DocumentVersion]:
        versions: list[DocumentVersion] = []
        for raw_version_id in await self._s3_read.list_version_ids(location):
            version = await self.get_version(location, DocumentVersionId(raw_version_id))
            if version is not None:
                versions.append(version)
        versions.sort(key=lambda item: item.created_at)
        return versions
