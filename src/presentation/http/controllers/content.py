from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import Path, Response
from fastapi_error_map import ErrorAwareRouter
from pydantic import UUID4
from starlette import status

from application.exceptions import DocumentNotFoundError
from domain.exceptions import DomainFieldError
from presentation.handlers import GetDocumentContentHandler


def create_get_document_content_router() -> ErrorAwareRouter:
    router = ErrorAwareRouter()

    @router.get(
        "/group/{group_id}/content/{content_id}",
        error_map={
            DomainFieldError: status.HTTP_400_BAD_REQUEST,
            DocumentNotFoundError: status.HTTP_404_NOT_FOUND,
        },
        status_code=status.HTTP_200_OK,
        response_class=Response,
        responses={200: {"content": {"application/octet-stream": {}}}},
    )
    @inject
    async def get_document_content(
        group_id: Annotated[UUID4, Path()],
        content_id: Annotated[UUID4, Path()],
        handler: FromDishka[GetDocumentContentHandler],
    ) -> Response:
        content: bytes = await handler(group_id, content_id)
        return Response(content=content, media_type="application/octet-stream")

    return router
