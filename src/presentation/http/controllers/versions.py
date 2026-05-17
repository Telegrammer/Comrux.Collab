from typing import Annotated

from dishka.integrations.fastapi import FromDishka, inject
from fastapi import Body, Path, Query
from fastapi_error_map import ErrorAwareRouter
from pydantic import UUID4, BaseModel
from starlette import status

from application.ports.gateways import RoomSaveAction
from application.exceptions import (
    DocumentNotFoundError,
    DocumentVersionNotFoundError,
    InvalidRoomSaveChoiceError,
)
from domain.exceptions import DomainFieldError
from presentation.handlers import (
    ConfigureRoomSaveHandler,
    CreateDocumentVersionHandler,
    ListDocumentVersionsHandler,
    SelectDocumentVersionHandler,
)
from presentation.models import DocumentVersionListResponse, DocumentVersionResponse


class CreateDocumentVersionBody(BaseModel):
    name: str


class ConfigureRoomSaveBody(BaseModel):
    action: RoomSaveAction
    version_name: str | None = None


def create_document_versions_router() -> ErrorAwareRouter:
    router = ErrorAwareRouter()
    error_map = {
        DomainFieldError: status.HTTP_400_BAD_REQUEST,
        DocumentNotFoundError: status.HTTP_404_NOT_FOUND,
        DocumentVersionNotFoundError: status.HTTP_404_NOT_FOUND,
        InvalidRoomSaveChoiceError: status.HTTP_400_BAD_REQUEST,
    }

    @router.get(
        "/group/{group_id}/content/{content_id}/version",
        error_map=error_map,
        status_code=status.HTTP_200_OK,
        response_model=DocumentVersionListResponse,
    )
    @inject
    async def list_document_versions(
        group_id: Annotated[UUID4, Path()],
        content_id: Annotated[UUID4, Path()],
        handler: FromDishka[ListDocumentVersionsHandler],
    ) -> DocumentVersionListResponse:
        return await handler(group_id, content_id)

    @router.post(
        "/group/{group_id}/content/{content_id}/version",
        error_map=error_map,
        status_code=status.HTTP_201_CREATED,
        response_model=DocumentVersionResponse,
    )
    @inject
    async def create_document_version(
        group_id: Annotated[UUID4, Path()],
        content_id: Annotated[UUID4, Path()],
        body: Annotated[CreateDocumentVersionBody, Body()],
        handler: FromDishka[CreateDocumentVersionHandler],
    ) -> DocumentVersionResponse:
        return await handler(group_id, content_id, body.name)

    @router.put(
        "/group/{group_id}/content/{content_id}/versions/current",
        error_map=error_map,
        status_code=status.HTTP_200_OK,
        response_model=DocumentVersionResponse,
    )
    @inject
    async def select_document_version(
        group_id: Annotated[UUID4, Path()],
        content_id: Annotated[UUID4, Path()],
        version_id: Annotated[UUID4, Query(alias="version_id")],
        handler: FromDishka[SelectDocumentVersionHandler],
    ) -> DocumentVersionResponse:
        return await handler(group_id, content_id, version_id)

    @router.post(
        "/group/{group_id}/content/{content_id}/room-save",
        error_map=error_map,
        status_code=status.HTTP_204_NO_CONTENT,
    )
    @inject
    async def configure_room_save(
        group_id: Annotated[UUID4, Path()],
        content_id: Annotated[UUID4, Path()],
        body: Annotated[ConfigureRoomSaveBody, Body()],
        handler: FromDishka[ConfigureRoomSaveHandler],
    ) -> None:
        await handler(group_id, content_id, body.action, body.version_name)

    return router
