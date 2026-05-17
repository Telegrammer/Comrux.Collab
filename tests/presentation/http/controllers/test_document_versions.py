"""Этот тест усиливает protection и refactor-resistance для HTTP-контрактов управления версиями документа.
target_file: tests/presentation/http/controllers/test_document_versions.py — проверка list/create/select/configure маршрутов для версий документа.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import cast
from uuid import UUID

from fastapi import FastAPI
from fastapi.routing import APIRoute
from pydantic import UUID4
from starlette.requests import Request as StarletteRequest

from application.ports.gateways import RoomSaveAction
from presentation.models import DocumentVersionListResponse, DocumentVersionResponse
from presentation.http.controllers.versions import (
    ConfigureRoomSaveBody,
    CreateDocumentVersionBody,
    create_document_versions_router,
)


class StubAsyncDishkaContainer:
    def __init__(self, handler: object) -> None:
        self._handler = handler

    def __call__(
        self,
        additional_context: object,
        scope: object | None = None,
    ) -> "StubAsyncDishkaContainer":
        del additional_context
        del scope
        return self

    async def __aenter__(self) -> "StubAsyncDishkaContainer":
        return self

    async def __aexit__(
        self,
        exc_type: object,
        exc: object,
        tb: object,
    ) -> None:
        del exc_type
        del exc
        del tb
        return None

    async def get(self, type_hint: object, component: object | None = None) -> object:
        del type_hint
        del component
        return self._handler


class StubListDocumentVersionsHandler:
    def __init__(self, expected_group_id: UUID4, expected_content_id: UUID4) -> None:
        self._expected_group_id = expected_group_id
        self._expected_content_id = expected_content_id

    async def __call__(
        self,
        group_id: UUID4,
        content_id: UUID4,
    ) -> DocumentVersionListResponse:
        assert group_id == self._expected_group_id
        assert content_id == self._expected_content_id
        return DocumentVersionListResponse(
            current_version_id="550e8400-e29b-41d4-a716-446655440010",
            versions=[
                DocumentVersionResponse(
                    id="550e8400-e29b-41d4-a716-446655440010",
                    name="First",
                    created_at="2026-03-30T00:00:00+00:00",
                )
            ],
        )


class StubCreateDocumentVersionHandler:
    def __init__(self, expected_name: str) -> None:
        self._expected_name = expected_name

    async def __call__(
        self,
        group_id: UUID4,
        content_id: UUID4,
        name: str,
    ) -> DocumentVersionResponse:
        del group_id
        del content_id
        assert name == self._expected_name
        return DocumentVersionResponse(
            id="550e8400-e29b-41d4-a716-446655440011",
            name=name,
            created_at="2026-03-30T00:00:00+00:00",
        )


class StubSelectDocumentVersionHandler:
    def __init__(self, expected_version_id: UUID4) -> None:
        self._expected_version_id = expected_version_id

    async def __call__(
        self,
        group_id: UUID4,
        content_id: UUID4,
        version_id: UUID4,
    ) -> DocumentVersionResponse:
        del group_id
        del content_id
        assert version_id == self._expected_version_id
        return DocumentVersionResponse(
            id=str(version_id),
            name="Selected",
            created_at="2026-03-30T00:00:00+00:00",
        )


class StubConfigureRoomSaveHandler:
    async def __call__(
        self,
        group_id: UUID4,
        content_id: UUID4,
        action: RoomSaveAction,
        version_name: str | None,
    ) -> None:
        del group_id
        del content_id
        assert action is RoomSaveAction.SAVE_AS_NEW_VERSION
        assert version_name == "Exit version"


def _build_dishka_request(handler: object) -> StarletteRequest:
    async def receive() -> dict[str, object]:
        return {
            "type": "http.request",
            "body": b"",
            "more_body": False,
        }

    request = StarletteRequest(
        scope={"type": "http", "method": "POST", "path": "/"},
        receive=receive,
    )
    request.state.dishka_container = StubAsyncDishkaContainer(handler)
    return request


def _route(app: FastAPI, path: str, method: str) -> APIRoute:
    return next(
        route
        for route in app.routes
        if isinstance(route, APIRoute)
        and route.path == path
        and method in route.methods
    )


def test_list_document_versions_endpoint_returns_versions_payload() -> None:
    group_id: UUID4 = UUID("550e8400-e29b-41d4-a716-446655440001")  # type: ignore[assignment]
    content_id: UUID4 = UUID("550e8400-e29b-41d4-a716-446655440002")  # type: ignore[assignment]
    app = FastAPI()
    app.include_router(create_document_versions_router())
    route = _route(app, "/group/{group_id}/content/{content_id}/version", "GET")
    endpoint = cast(
        Callable[..., Awaitable[DocumentVersionListResponse]],
        getattr(route.endpoint, "__wrapped__", route.endpoint),
    )

    result = asyncio.run(
        endpoint(
            group_id=group_id,
            content_id=content_id,
            ___dishka_request=_build_dishka_request(
                StubListDocumentVersionsHandler(group_id, content_id)
            ),
        )
    )

    assert str(result.current_version_id) == "550e8400-e29b-41d4-a716-446655440010"


def test_create_document_version_endpoint_passes_version_name() -> None:
    group_id: UUID4 = UUID("550e8400-e29b-41d4-a716-446655440003")  # type: ignore[assignment]
    content_id: UUID4 = UUID("550e8400-e29b-41d4-a716-446655440004")  # type: ignore[assignment]
    app = FastAPI()
    app.include_router(create_document_versions_router())
    route = _route(app, "/group/{group_id}/content/{content_id}/version", "POST")
    endpoint = cast(
        Callable[..., Awaitable[DocumentVersionResponse]],
        getattr(route.endpoint, "__wrapped__", route.endpoint),
    )

    result = asyncio.run(
        endpoint(
            group_id=group_id,
            content_id=content_id,
            body=CreateDocumentVersionBody(name="Release"),
            ___dishka_request=_build_dishka_request(
                StubCreateDocumentVersionHandler("Release")
            ),
        )
    )

    assert result.name == "Release"


def test_select_document_version_endpoint_passes_version_id() -> None:
    group_id: UUID4 = UUID("550e8400-e29b-41d4-a716-446655440005")  # type: ignore[assignment]
    content_id: UUID4 = UUID("550e8400-e29b-41d4-a716-446655440006")  # type: ignore[assignment]
    version_id: UUID4 = UUID("550e8400-e29b-41d4-a716-446655440007")  # type: ignore[assignment]
    app = FastAPI()
    app.include_router(create_document_versions_router())
    route = _route(
        app,
        "/group/{group_id}/content/{content_id}/versions/current",
        "PUT",
    )
    endpoint = cast(
        Callable[..., Awaitable[DocumentVersionResponse]],
        getattr(route.endpoint, "__wrapped__", route.endpoint),
    )

    result = asyncio.run(
        endpoint(
            group_id=group_id,
            content_id=content_id,
            version_id=version_id,
            ___dishka_request=_build_dishka_request(
                StubSelectDocumentVersionHandler(version_id)
            ),
        )
    )

    assert str(result.id) == str(version_id)


def test_configure_room_save_endpoint_passes_choice_payload() -> None:
    group_id: UUID4 = UUID("550e8400-e29b-41d4-a716-446655440008")  # type: ignore[assignment]
    content_id: UUID4 = UUID("550e8400-e29b-41d4-a716-446655440009")  # type: ignore[assignment]
    app = FastAPI()
    app.include_router(create_document_versions_router())
    route = _route(app, "/group/{group_id}/content/{content_id}/room-save", "POST")
    endpoint = cast(
        Callable[..., Awaitable[None]],
        getattr(route.endpoint, "__wrapped__", route.endpoint),
    )

    result = asyncio.run(
        endpoint(
            group_id=group_id,
            content_id=content_id,
            body=ConfigureRoomSaveBody(
                action=RoomSaveAction.SAVE_AS_NEW_VERSION,
                version_name="Exit version",
            ),
            ___dishka_request=_build_dishka_request(StubConfigureRoomSaveHandler()),
        )
    )

    assert result is None
