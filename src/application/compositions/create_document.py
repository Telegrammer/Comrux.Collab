import logging

from application.usecases import (
    CreateDocumentRequest,
    CreateDocumentUsecase,
    CreateDocumentResponse,
)

logger = logging.getLogger(__name__)


class CreateDocumentComposition:

    def __init__(self, usecase: CreateDocumentUsecase):
        self._usecase: CreateDocumentUsecase = usecase

    async def __call__(self, request: CreateDocumentRequest) -> None:

        logger.info("Document of group %s started", request.group_id.value)
        response: CreateDocumentResponse = await self._usecase(request)
        logger.info("Document created with %s path", response["path"])
