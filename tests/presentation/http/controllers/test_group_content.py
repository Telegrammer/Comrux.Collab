"""Этот тест усиливает protection и refactor-resistance для HTTP-контракта bulk-ручки контента группы.
target_file: tests/presentation/http/controllers/test_group_content.py — проверка GET `/group/{group_id}/content` и JSON payload.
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

from presentation.http.controllers.group_content import (
    create_list_group_document_content_router,
)
from presentation.models import GroupDocumentContentRead


class StubListGroupDocumentContentHandler:
    def __init__(self, expected_group_id: UUID4) -> None:
        self._expected_group_id = expected_group_id

    async def __call__(self, group_id: UUID4) -> list[GroupDocumentContentRead]:
        assert group_id == self._expected_group_id
        return [
            GroupDocumentContentRead(
                content_id="550e8400-e29b-41d4-a716-446655440010",
                content="YWxwaGE=",
            )
        ]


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

    async def get(self, type_hint: object, component: object | None = None) -> object:
        del type_hint
        del component
        return self._handler


def test_list_group_document_content_endpoint_returns_json_payload() -> None:
    expected_group_id: UUID4 = UUID(  # type: ignore[assignment]
        "550e8400-e29b-41d4-a716-446655440001"
    )
    app = FastAPI()
    app.include_router(create_list_group_document_content_router())
    route = next(
        route
        for route in app.routes
        if isinstance(route, APIRoute)
        and route.path == "/group/{group_id}/content"
        and "GET" in route.methods
    )
    endpoint = cast(
        Callable[..., Awaitable[list[GroupDocumentContentRead]]],
        getattr(route.endpoint, "__wrapped__", route.endpoint),
    )

    async def receive() -> dict[str, object]:
        return {
            "type": "http.request",
            "body": b"",
            "more_body": False,
        }

    request = StarletteRequest(
        scope={"type": "http", "method": "GET", "path": "/"},
        receive=receive,
    )
    request.state.dishka_container = StubAsyncDishkaContainer(
        StubListGroupDocumentContentHandler(expected_group_id)
    )

    result = asyncio.run(
        endpoint(
            group_id=expected_group_id,
            ___dishka_request=request,
        )
    )

    assert result[0].content_id == "550e8400-e29b-41d4-a716-446655440010"
    assert result[0].content == "YWxwaGE="
