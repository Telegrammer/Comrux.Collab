import json

from botocore.exceptions import ClientError
import y_py as Y
from redis.asyncio import Redis
from types_aiobotocore_s3 import S3Client

from application.ports.gateways import DocumentQueryGateway, EditableDocumentQueryGateway
from domain.entities import Document, DocumentLocation
from domain.value_objects.id import DocumentGroupId, DocumentId, DocumentVersionId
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
            Key=StorageKeys.s3_current(group_id, doc_id),
            Body=content,
        )
        await self._client.put_object(
            Bucket="documents",
            Key=StorageKeys.s3_current_meta(group_id, doc_id),
            Body=json.dumps(
                {
                    "version_id": None,
                    "name": None,
                    "created_at": None,
                }
            ).encode(),
        )


class PublishedDocumentQueryGatewayImpl(DocumentQueryGateway):

    def __init__(
        self,
        s3_client: S3Client,
        bucket: str = "documents",
    ) -> None:
        self._s3 = s3_client
        self._bucket = bucket

    async def by_location(self, location: DocumentLocation) -> Document | None:
        content = await self._get_s3_object(
            StorageKeys.s3_current(location.group_id.value, location.element_id.value),
        )
        if content is None:
            content = await self._get_s3_object(
                StorageKeys.s3_latest(
                    location.group_id.value,
                    location.element_id.value,
                ),
            )
        if content is None:
            return None

        current_version = await self._load_current_version_id(location)

        return Document(
            id_=location.element_id,
            location=location,
            current_version=current_version,
            content=content,
        )

    async def by_group(self, group_id: DocumentGroupId) -> list[Document] | None:
        documents: list[Document] = []
        paginator = self._s3.get_paginator("list_objects_v2")
        async for page in paginator.paginate(
            Bucket=self._bucket,
            Prefix=StorageKeys.s3_group_prefix(group_id.value),
            Delimiter="/",
        ):
            for common_prefix in page.get("CommonPrefixes", []):
                document_id = common_prefix["Prefix"].rstrip("/").split("/")[-1]
                document = await self.by_location(
                    DocumentLocation(
                        element_id=DocumentId(document_id),
                        group_id=group_id,
                    )
                )
                if document is not None:
                    documents.append(document)
        return documents

    async def _load_current_version_id(
        self,
        location: DocumentLocation,
    ) -> DocumentVersionId | None:
        raw_meta = await self._get_s3_object(
            StorageKeys.s3_current_meta(
                location.group_id.value,
                location.element_id.value,
            ),
        )
        if raw_meta is None:
            return None
        meta = json.loads(raw_meta.decode())
        version_id = meta.get("version_id")
        if not version_id:
            return None
        return DocumentVersionId(version_id)

    async def _get_s3_object(self, key: str) -> bytes | None:
        try:
            resp = await self._s3.get_object(Bucket=self._bucket, Key=key)
            return await resp["Body"].read()
        except ClientError as e:
            if e.response["Error"]["Code"] in ("NoSuchKey", "404"):
                return None
            raise


class EditableDocumentQueryGatewayImpl(EditableDocumentQueryGateway):

    def __init__(
        self,
        redis: Redis,
        published_gateway: DocumentQueryGateway,
    ) -> None:
        self._redis = redis
        self._published_gateway = published_gateway

    async def by_location(self, location: DocumentLocation) -> Document | None:
        draft = await self._redis.get(StorageKeys.redis(location.element_id.value, "draft"))
        if draft is not None:
            published_document = await self._published_gateway.by_location(location)
            current_version = None
            if published_document is not None:
                current_version = published_document.current_version
            return Document(
                id_=location.element_id,
                location=location,
                current_version=current_version,
                content=draft,
            )
        return await self._published_gateway.by_location(location)
