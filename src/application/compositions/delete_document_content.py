import logging

from application.usecases import (
    DeleteDocumentContentRequest,
    DeleteDocumentContentResponse,
    DeleteDocumentContentUsecase,
)

logger = logging.getLogger(__name__)


class DeleteDocumentContentComposition:

    def __init__(self, usecase: DeleteDocumentContentUsecase):
        self._usecase: DeleteDocumentContentUsecase = usecase

    async def __call__(
        self,
        request: DeleteDocumentContentRequest,
    ) -> DeleteDocumentContentResponse:
        logger.info("Document content deletion for group %s started", request.group_id.value)
        response: DeleteDocumentContentResponse = await self._usecase(request)
        logger.info("%s document contents deleted", response["deleted_count"])
        return response
