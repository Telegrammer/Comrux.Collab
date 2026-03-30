import logging

from dishka.integrations.faststream import FromDishka, inject
from faststream.kafka import KafkaRouter

from application.compositions import DeleteDocumentContentComposition
from application.usecases import DeleteDocumentContentRequest
from domain.exceptions import DomainFieldError

from .models import DocumentsDeleted

logger = logging.getLogger(__name__)


documents_deleted_sub_router = KafkaRouter()


@documents_deleted_sub_router.subscriber(
    "documents.deleted", group_id="collab-service", auto_offset_reset="earliest"
)
@inject
async def delete_document_content(
    usecase: FromDishka[DeleteDocumentContentComposition],
    message: DocumentsDeleted,
):
    try:
        await usecase(
            DeleteDocumentContentRequest.from_primitives(
                group=message.group,
                content_ids=message.content_ids,
            )
        )
    except DomainFieldError as exc:
        logger.warning("Received invalid documents.deleted payload")
        raise DomainFieldError("Received wrong data") from exc
