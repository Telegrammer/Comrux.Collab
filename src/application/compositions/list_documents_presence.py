import logging

from application.usecases import (
    ListDocumentsPresenceRequest,
    ListDocumentsPresenceResponse,
    ListDocumentsPresenceUsecase,
)

logger = logging.getLogger(__name__)


class ListDocumentsPresenceComposition:
    def __init__(self, usecase: ListDocumentsPresenceUsecase) -> None:
        self._usecase = usecase

    async def __call__(
        self,
        request: ListDocumentsPresenceRequest,
    ) -> ListDocumentsPresenceResponse:
        logger.info(
            "List documents presence started: group=%s, content_count=%s",
            request.group_id.value,
            len(request.content_ids),
        )
        response = await self._usecase(request)
        total_users = sum(item.users_count for item in response.documents)
        logger.info(
            "List documents presence finished: documents=%s, total_users=%s",
            len(response.documents),
            total_users,
        )
        return response
