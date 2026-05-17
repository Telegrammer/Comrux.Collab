from botocore.exceptions import ClientError
from redis.asyncio import Redis
from types_aiobotocore_s3 import S3Client

from domain.entities.document import DocumentLocation
from infrastructure.adapters import StorageKeys


class VersionS3ReadStore:
    def __init__(self, s3_client: S3Client, bucket: str) -> None:
        self._s3 = s3_client
        self._bucket = bucket

    async def get(self, key: str) -> bytes | None:
        try:
            response = await self._s3.get_object(Bucket=self._bucket, Key=key)
            return await response["Body"].read()
        except ClientError as error:
            if error.response["Error"]["Code"] in ("NoSuchKey", "404"):
                return None
            raise

    async def list_version_ids(self, location: DocumentLocation) -> list[str]:
        ids: list[str] = []
        paginator = self._s3.get_paginator("list_objects_v2")
        async for page in paginator.paginate(
            Bucket=self._bucket,
            Prefix=StorageKeys.s3_versions_prefix(
                location.group_id.value,
                location.element_id.value,
            ),
            Delimiter="/",
        ):
            for common_prefix in page.get("CommonPrefixes", []):
                ids.append(common_prefix["Prefix"].rstrip("/").split("/")[-1])
        return ids


class VersionS3WriteStore:
    def __init__(self, s3_client: S3Client, bucket: str) -> None:
        self._s3 = s3_client
        self._bucket = bucket

    async def put(self, key: str, body: bytes) -> None:
        await self._s3.put_object(Bucket=self._bucket, Key=key, Body=body)

    async def delete_prefix(self, prefix: str) -> None:
        paginator = self._s3.get_paginator("list_objects_v2")
        async for page in paginator.paginate(Bucket=self._bucket, Prefix=prefix):
            objects = page.get("Contents", [])
            if not objects:
                continue
            await self._s3.delete_objects(
                Bucket=self._bucket,
                Delete={"Objects": [{"Key": obj["Key"]} for obj in objects]},
            )


class VersionRedisStore:
    def __init__(self, redis: Redis, draft_ttl: int) -> None:
        self._redis = redis
        self._draft_ttl = draft_ttl

    async def save_draft(self, location: DocumentLocation, snapshot: bytes) -> None:
        await self._redis.set(
            StorageKeys.redis(location.element_id.value, "draft"),
            snapshot,
            ex=self._draft_ttl,
        )

    async def delete_draft(self, location: DocumentLocation) -> None:
        await self._redis.delete(StorageKeys.redis(location.element_id.value, "draft"))

    async def discard_draft(self, location: DocumentLocation) -> None:
        await self._redis.delete(
            StorageKeys.redis(location.element_id.value, "draft"),
            StorageKeys.redis(location.element_id.value, "room_save"),
        )

    async def stage_room_save(self, location: DocumentLocation, payload: bytes) -> None:
        await self._redis.set(
            StorageKeys.redis(location.element_id.value, "room_save"),
            payload,
            ex=self._draft_ttl,
        )

    async def pull_room_save(self, location: DocumentLocation) -> bytes | None:
        key = StorageKeys.redis(location.element_id.value, "room_save")
        payload = await self._redis.get(key)
        await self._redis.delete(key)
        return payload

    async def get_state_vector(self, location: DocumentLocation) -> bytes | None:
        return await self._redis.get(StorageKeys.redis(location.element_id.value, "sv"))

    async def write_state(
        self,
        location: DocumentLocation,
        state_vector: bytes,
        current_version_id: str | None,
    ) -> None:
        pipe = self._redis.pipeline()
        pipe.set(
            StorageKeys.redis(location.element_id.value, "sv"),
            state_vector,
            ex=self._draft_ttl,
        )
        if current_version_id is None:
            pipe.delete(StorageKeys.redis(location.element_id.value, "current_version"))
        else:
            pipe.set(
                StorageKeys.redis(location.element_id.value, "current_version"),
                current_version_id,
                ex=self._draft_ttl,
            )
        pipe.delete(StorageKeys.redis(location.element_id.value, "draft"))
        await pipe.execute()

    async def delete_document_keys(self, location: DocumentLocation) -> None:
        doc_id = location.element_id.value
        await self._redis.delete(
            StorageKeys.redis(doc_id, "draft"),
            StorageKeys.redis(doc_id, "sv"),
            StorageKeys.redis(doc_id, "current_version"),
            StorageKeys.redis(doc_id, "room_save"),
        )

    async def delete_documents_keys(self, locations: list[DocumentLocation]) -> None:
        keys: list[str] = []
        for location in locations:
            doc_id = location.element_id.value
            keys.extend(
                [
                    StorageKeys.redis(doc_id, "draft"),
                    StorageKeys.redis(doc_id, "sv"),
                    StorageKeys.redis(doc_id, "current_version"),
                    StorageKeys.redis(doc_id, "room_save"),
                ]
            )
        if keys:
            await self._redis.delete(*keys)
