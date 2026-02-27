from types_aiobotocore_s3 import S3Client
from botocore.exceptions import ClientError
from redis.asyncio import Redis
import y_py as Y

from domain.value_objects.id import DocumentVersionId
from domain.entities import Document, DocumentLocation
from application.ports.gateways import DocumentQueryGateway
from infrastructure.adapters.storage_key import StorageKeys


class MinIODocumentCommandGateway:

    def __init__(self, client: S3Client):
        self._client: S3Client = client

    async def add(self, document: Document) -> None:
        doc_id: str = document.location.element_id.value
        group_id: str = document.location.group_id.value

        content: bytes = document.content

        if not content:
            ydoc = Y.YDoc()
            content = Y.encode_state_as_update(ydoc)

        await self._client.put_object(
            Bucket="documents",
            Key=StorageKeys.s3_latest(group_id, doc_id),
            Body=document.content,
        )


class DocumentQueryGatewayImpl(DocumentQueryGateway):
    """
    Загружает Document с последним контентом.
    Бизнес-логика получает Document, а не bytes и не DocumentVersion.
    Внутри: Redis draft → MinIO latest.snapshot → None.
    """

    def __init__(
        self,
        s3_client: S3Client,
        redis: Redis,
        bucket: str = "documents",
    ) -> None:
        self._s3 = s3_client
        self._redis = redis
        self._bucket = bucket

    async def by_location(self, location: DocumentLocation) -> Document | None:
        doc_id: str = location.element_id.value
        group_id: str = location.group_id.value

        # 1. Redis — черновик (самое свежее)
        content = await self._redis.get(StorageKeys.redis(doc_id, "draft"))

        # 2. MinIO — последний снапшот
        if content is None:
            content = await self._get_s3_object(
                StorageKeys.s3_latest(group_id, doc_id),
            )

        if content is None:
            return None

        # номер версии из Redis (если есть)
        raw_version = await self._redis.get(StorageKeys.redis(doc_id, "version"))
        version = int(raw_version) if raw_version else 0

        return Document(
            id_=location.element_id,
            location=location,
            current_version=DocumentVersionId(version),
            content=content,
        )

    async def _get_s3_object(self, key: str) -> bytes | None:
        try:
            resp = await self._s3.get_object(Bucket=self._bucket, Key=key)
            return await resp["Body"].read()
        except ClientError as e:
            if e.response["Error"]["Code"] in ("NoSuchKey", "404"):
                return None
            raise
