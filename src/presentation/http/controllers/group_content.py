from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Path
from fastapi_error_map import ErrorAwareRouter
from pydantic import UUID4
from starlette import status

from domain.exceptions import DomainFieldError
from presentation.handlers import ListGroupDocumentContentHandler
from presentation.models import GroupDocumentContentRead


def create_list_group_document_content_router() -> APIRouter:
    router = ErrorAwareRouter()

    @router.get(
        "/group/{group_id}/content",
        error_map={
            DomainFieldError: status.HTTP_400_BAD_REQUEST,
        },
        status_code=status.HTTP_200_OK,
        response_model=list[GroupDocumentContentRead],
    )
    @inject
    async def list_group_document_content(
        group_id: Annotated[UUID4, Path()],
        handler: FromDishka[ListGroupDocumentContentHandler],
    ) -> list[GroupDocumentContentRead]:
        return await handler(group_id)

    return router
