import logging
from datetime import datetime

from botocore.exceptions import ClientError
from redis.asyncio import Redis
from types_aiobotocore_s3 import S3Client

from application.ports.gateways import (
    DocumentVersionCommandGateway,
    DocumentVersionQueryGateway,
)
from domain.entities import DocumentVersion
from domain.services import DocumentVersionService
from domain.value_objects.id import DocumentVersionId
from domain.entities.document import DocumentLocation
from infrastructure.adapters import StorageKeys

logger = logging.getLogger(__name__)


class DocumentVersionCommandGatewayImpl(DocumentVersionCommandGateway):

    def __init__(
        self,
        s3_client: S3Client,
        redis: Redis,
        version_service: DocumentVersionService,
        bucket: str = "documents",
        draft_ttl: int = 86400,
    ) -> None:
        self._s3 = s3_client
        self._redis = redis
        self._version_service = version_service
        self._bucket = bucket
        self._draft_ttl = draft_ttl

    # ── черновик (Redis) ─────────────────────────────────────

    async def save_draft(
        self,
        location: DocumentLocation,
        snapshot: bytes,
    ) -> None:
        doc_id = location.element_id.value
        await self._redis.set(
            StorageKeys.redis(doc_id, "draft"),
            snapshot,
            ex=self._draft_ttl,
        )

    async def discard_draft(self, location: DocumentLocation) -> None:
        doc_id = location.element_id.value
        await self._redis.delete(
            StorageKeys.redis(doc_id, "draft"),
            StorageKeys.redis(doc_id, "sv"),
            StorageKeys.redis(doc_id, "version"),
        )

    # ── версии (Redis + MinIO) ──────────────────────────────

    async def commit_version(
        self,
        location: DocumentLocation,
        snapshot: bytes,
        now: datetime,
    ) -> DocumentVersion:
        doc_id = location.element_id.value
        group_id = location.group_id.value

        # предыдущий state_vector
        prev_sv = await self._redis.get(StorageKeys.redis(doc_id, "sv"))

        # текущий номер версии
        raw = await self._redis.get(StorageKeys.redis(doc_id, "version"))
        new_number = (int(raw) if raw else 0) + 1

        # доменный сервис вычисляет дельту через CRDTCodec
        version = self._version_service.create_version(
            document_id=location.element_id,
            version=DocumentVersionId(new_number),
            current_snapshot=snapshot,
            previous_state=prev_sv,
            now=now,
        )

        # MinIO — версия
        prefix = StorageKeys.s3_version_prefix(group_id, doc_id, new_number)
        await self._s3.put_object(
            Bucket=self._bucket,
            Key=f"{prefix}/snapshot.bin",
            Body=version.snapshot,
        )
        await self._s3.put_object(
            Bucket=self._bucket,
            Key=f"{prefix}/delta.bin",
            Body=version.delta,
        )
        await self._s3.put_object(
            Bucket=self._bucket,
            Key=f"{prefix}/state_vector.bin",
            Body=version.state_vector,
        )

        # MinIO — latest
        await self._s3.put_object(
            Bucket=self._bucket,
            Key=StorageKeys.s3_latest(group_id, doc_id),
            Body=snapshot,
        )

        # Redis — обновить метаданные, удалить черновик
        pipe = self._redis.pipeline()
        pipe.set(
            StorageKeys.redis(doc_id, "sv"),
            version.state_vector,
            ex=self._draft_ttl,
        )
        pipe.set(
            StorageKeys.redis(doc_id, "version"),
            new_number,
            ex=self._draft_ttl,
        )
        pipe.delete(StorageKeys.redis(doc_id, "draft"))
        await pipe.execute()

        logger.info("Committed v%d for %s", new_number, doc_id)
        return version

    # ── удаление ─────────────────────────────────────────────

    async def delete_document(self, location: DocumentLocation) -> None:
        await self.delete_documents([location])

    async def delete_documents(self, locations: list[DocumentLocation]) -> None:
        if not locations:
            return

        redis_keys: list[str] = []
        for location in locations:
            doc_id = location.element_id.value
            redis_keys.extend(
                [
                    StorageKeys.redis(doc_id, "draft"),
                    StorageKeys.redis(doc_id, "sv"),
                    StorageKeys.redis(doc_id, "version"),
                ]
            )

        await self._redis.delete(*redis_keys)

        for location in locations:
            await self._delete_s3_prefix(
                StorageKeys.s3_doc_prefix(
                    location.group_id.value,
                    location.element_id.value,
                ),
            )

        logger.info("Deleted content for %d documents", len(locations))

    async def delete_group(self, group_id: str) -> None:
        """Каскадно удалить все документы проекта."""
        # TODO: Redis — нужен scan по паттерну или хранить маппинг group→docs
        await self._delete_s3_prefix(
            StorageKeys.s3_group_prefix(group_id),
        )

    async def _delete_s3_prefix(self, prefix: str) -> None:
        """Удалить все объекты с данным префиксом."""
        paginator = self._s3.get_paginator("list_objects_v2")

        async for page in paginator.paginate(
            Bucket=self._bucket,
            Prefix=prefix,
        ):
            objects = page.get("Contents", [])
            if not objects:
                continue

            await self._s3.delete_objects(
                Bucket=self._bucket,
                Delete={
                    "Objects": [{"Key": obj["Key"]} for obj in objects],
                },
            )


class DocumentVersionQueryGatewayImpl(DocumentVersionQueryGateway):

    def __init__(
        self,
        s3_client: S3Client,
        redis: Redis,
        bucket: str = "documents",
    ) -> None:
        self._s3 = s3_client
        self._redis = redis
        self._bucket = bucket

    async def load_latest(
        self,
        location: DocumentLocation,
    ) -> bytes | None:
        draft = await self.load_draft(location)
        if draft is not None:
            return draft
        return await self._get_s3_object(
            StorageKeys.s3_latest(location.group_id, location.element_id.value),
        )

    async def load_draft(
        self,
        location: DocumentLocation,
    ) -> bytes | None:
        return await self._redis.get(
            StorageKeys.redis(location.element_id.value, "draft"),
        )

    # FIX: signature matches port now (location, not document_id)
    async def get_version(
        self,
        location: DocumentLocation,
        version_number: int,
    ) -> DocumentVersion | None:
        prefix = StorageKeys.s3_version_prefix(
            location.group_id,
            location.element_id.value,
            version_number,
        )
        snapshot = await self._get_s3_object(f"{prefix}/snapshot.bin")
        if snapshot is None:
            return None
        delta = await self._get_s3_object(f"{prefix}/delta.bin")
        sv = await self._get_s3_object(f"{prefix}/state_vector.bin")
        return DocumentVersion(
            id_=DocumentVersionId(version_number),
            document=location.element_id,
            version_number=version_number,
            snapshot=snapshot,
            delta=delta or b"",
            state_vector=sv or b"",
            created_at=datetime.utcnow(),
        )

    # FIX: uses location, not document_id
    async def get_latest_version(
        self,
        location: DocumentLocation,
    ) -> DocumentVersion | None:
        raw = await self._redis.get(
            StorageKeys.redis(location.element_id.value, "version"),
        )
        if raw is None:
            return None
        return await self.get_version(location, int(raw))

    # FIX: renamed from list_versions_by_location
    async def list_versions(
        self,
        location: DocumentLocation,
    ) -> list[DocumentVersion]:
        prefix = StorageKeys.s3_versions_prefix(
            location.group_id,
            location.element_id.value,
        )
        versions: list[DocumentVersion] = []
        paginator = self._s3.get_paginator("list_objects_v2")
        async for page in paginator.paginate(
            Bucket=self._bucket,
            Prefix=prefix,
            Delimiter="/",
        ):
            for cp in page.get("CommonPrefixes", []):
                num = int(cp["Prefix"].rstrip("/").split("/")[-1])
                v = await self.get_version(location, num)
                if v is not None:
                    versions.append(v)
        versions.sort(key=lambda v: v.version_number)
        return versions

    async def _get_s3_object(self, key: str) -> bytes | None:
        try:
            resp = await self._s3.get_object(Bucket=self._bucket, Key=key)
            return await resp["Body"].read()
        except ClientError as e:
            if e.response["Error"]["Code"] in ("NoSuchKey", "404"):
                return None
            raise
