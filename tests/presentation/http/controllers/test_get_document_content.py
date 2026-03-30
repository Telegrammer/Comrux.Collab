"""Этот тест усиливает protection и refactor-resistance для HTTP-контракта бинарной ручки контента.
target_file: tests/presentation/http/controllers/test_get_document_content.py — проверка GET `/group/{group_id}/content/{content_id}` и octet-stream ответа.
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
from starlette.responses import Response

from presentation.http.controllers.content import create_get_document_content_router


class StubGetDocumentContentHandler:
    def __init__(
        self,
        expected_group_id: UUID4,
        expected_content_id: UUID4,
        expected_content: bytes,
    ) -> None:
        self._expected_group_id: UUID4 = expected_group_id
        self._expected_content_id: UUID4 = expected_content_id
        self._expected_content: bytes = expected_content

    async def __call__(self, group_id: UUID4, content_id: UUID4) -> bytes:
        assert group_id == self._expected_group_id
        assert content_id == self._expected_content_id
        return self._expected_content


class StubAsyncDishkaContainer:
    def __init__(self, handler: StubGetDocumentContentHandler) -> None:
        self._handler: StubGetDocumentContentHandler = handler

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

    async def get(
        self,
        type_hint: object,
        component: object | None = None,
    ) -> StubGetDocumentContentHandler:
        del type_hint
        del component
        return self._handler


def test_get_document_content_endpoint_returns_octet_stream_response() -> None:
    expected_group_id: UUID4 = UUID(  # type: ignore[assignment]
        "550e8400-e29b-41d4-a716-446655440001"
    )
    expected_content_id: UUID4 = UUID(  # type: ignore[assignment]
        "550e8400-e29b-41d4-a716-446655440002"
    )
    expected_content: bytes = b"binary-content"

    app = FastAPI()
    app.include_router(create_get_document_content_router())

    route = next(
        route
        for route in app.routes
        if isinstance(route, APIRoute)
        and route.path == "/group/{group_id}/content/{content_id}"
        and "GET" in route.methods
    )
    assert route.response_class is Response

    endpoint = cast(object, route.endpoint)
    raw_endpoint = getattr(endpoint, "__wrapped__", endpoint)
    endpoint_callable: Callable[..., Awaitable[Response]] = cast(
        Callable[..., Awaitable[Response]],
        raw_endpoint,
    )

    stub_container = StubAsyncDishkaContainer(
        StubGetDocumentContentHandler(
            expected_group_id=expected_group_id,
            expected_content_id=expected_content_id,
            expected_content=expected_content,
        )
    )

    async def receive() -> dict[str, object]:
        return {
            "type": "http.request",
            "body": b"",
            "more_body": False,
        }

    dishka_request = StarletteRequest(
        scope={"type": "http", "method": "GET", "path": "/"},
        receive=receive,
    )
    dishka_request.state.dishka_container = stub_container

    result: Response = asyncio.run(
        endpoint_callable(
            group_id=expected_group_id,
            content_id=expected_content_id,
            ___dishka_request=dishka_request,
        )
    )

    assert result.body == expected_content
    assert result.headers["content-type"] == "application/octet-stream"
