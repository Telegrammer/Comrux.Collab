from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import APIRouter, Body, Path
from fastapi_error_map import ErrorAwareRouter
from pydantic import UUID4
from starlette import status

from domain.exceptions import DomainFieldError
from presentation.handlers import ListDocumentsPresenceHandler
from presentation.models import DocumentsPresenceBody, DocumentsPresenceResponse


def create_list_documents_presence_router() -> APIRouter:
    router = ErrorAwareRouter()

    @router.post(
        "/group/{group_id}/content/presence",
        error_map={
            DomainFieldError: status.HTTP_400_BAD_REQUEST,
        },
        status_code=status.HTTP_200_OK,
        response_model=DocumentsPresenceResponse,
    )
    @inject
    async def list_documents_presence(
        group_id: Annotated[UUID4, Path()],
        body: Annotated[DocumentsPresenceBody, Body()],
        handler: FromDishka[ListDocumentsPresenceHandler],
    ) -> DocumentsPresenceResponse:
        return await handler(group_id, body.content_ids)

    return router
