import logging
from dishka.integrations.faststream import FromDishka, inject
from faststream.kafka import KafkaRouter

from domain.exceptions import DomainFieldError
from application.exceptions import EntityAlreadyExistsError
from application.compositions import CreateDocumentComposition
from application.usecases import CreateDocumentRequest
from .models import DocumentCreated

logger = logging.getLogger(__name__)


document_created_sub_router = KafkaRouter()


@document_created_sub_router.subscriber(
    "document.created", group_id="collab-service", auto_offset_reset="earliest"
)
@inject
async def create_document(
    usecase: FromDishka[CreateDocumentComposition], message: DocumentCreated
):
    try:
        await usecase(
            CreateDocumentRequest.from_primitives(
                group_id=message.group, content=b"", document_id=message.document_id
            )
        )
    except KeyError:
        raise DomainFieldError("Recevied wrong data")
    except EntityAlreadyExistsError:
        logger.info("User object with id %s already exists", message.get("user_id"))
