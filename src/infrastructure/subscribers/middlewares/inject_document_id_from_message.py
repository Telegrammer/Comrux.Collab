from typing import Callable, Awaitable
from faststream import BaseMiddleware
from faststream.types import SendableMessage
from domain.value_objects.id import DocumentId
from domain.ports import DocumentIdGenerator
from .update_context import update_context
import json


class InjectDocumentIdFromMessageMiddleware(BaseMiddleware):

    async def consume_scope(
        self,
        call_next: Callable[[SendableMessage], Awaitable[SendableMessage]],
        msg: SendableMessage,
    ) -> SendableMessage:

        body = json.loads(getattr(msg, "body", None))
        if isinstance(body, dict) and "document_id" in body.keys():
            doc_id: DocumentId = DocumentId(body["document_id"])
            return await update_context(
                call_next, msg, {DocumentIdGenerator: lambda: doc_id}, self.context
            )

        return await call_next(msg)

    async def publish_scope(
        self,
        call_next: Callable[[SendableMessage], Awaitable[SendableMessage]],
        msg: SendableMessage,
    ) -> SendableMessage:
        return await call_next(msg)
