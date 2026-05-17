from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import cast
from uuid import UUID

from fastapi import FastAPI
from fastapi.routing import APIRoute
from pydantic import UUID4
from starlette.requests import Request as StarletteRequest

from presentation.http.controllers.presence import create_list_documents_presence_router
from presentation.models import (
    DocumentPresenceRead,
    DocumentPresenceUserRead,
    DocumentsPresenceBody,
    DocumentsPresenceResponse,
)


class StubListDocumentsPresenceHandler:
    def __init__(
        self,
        expected_group_id: UUID4,
        expected_content_ids: list[UUID4],
    ) -> None:
        self._expected_group_id = expected_group_id
        self._expected_content_ids = expected_content_ids

    async def __call__(
        self,
        group_id: UUID4,
        content_ids: list[UUID4],
    ) -> DocumentsPresenceResponse:
        assert group_id == self._expected_group_id
        assert content_ids == self._expected_content_ids
        return DocumentsPresenceResponse(
            documents=[
                DocumentPresenceRead(
                    content_id="550e8400-e29b-41d4-a716-446655440010",
                    users_count=1,
                    users=[
                        DocumentPresenceUserRead(
                            id="user-1",
                            name="Alice",
                            team_id="team-1",
                            team_name="Blue",
                            team_color="#223344",
                        )
                    ],
                ),
                DocumentPresenceRead(
                    content_id="550e8400-e29b-41d4-a716-446655440011",
                    users_count=0,
                    users=[],
                ),
            ]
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


def test_list_documents_presence_endpoint_returns_presence_payload() -> None:
    group_id: UUID4 = UUID("550e8400-e29b-41d4-a716-446655440001")  # type: ignore[assignment]
    content_ids: list[UUID4] = [  # type: ignore[assignment]
        UUID("550e8400-e29b-41d4-a716-446655440010"),
        UUID("550e8400-e29b-41d4-a716-446655440011"),
    ]
    app = FastAPI()
    app.include_router(create_list_documents_presence_router())
    route = next(
        route
        for route in app.routes
        if isinstance(route, APIRoute)
        and route.path == "/group/{group_id}/content/presence"
        and "POST" in route.methods
    )
    endpoint = cast(
        Callable[..., Awaitable[DocumentsPresenceResponse]],
        getattr(route.endpoint, "__wrapped__", route.endpoint),
    )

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
    request.state.dishka_container = StubAsyncDishkaContainer(
        StubListDocumentsPresenceHandler(group_id, content_ids)
    )

    result = asyncio.run(
        endpoint(
            group_id=group_id,
            body=DocumentsPresenceBody(content_ids=content_ids),
            ___dishka_request=request,
        )
    )

    assert len(result.documents) == 2
    assert str(result.documents[0].content_id) == "550e8400-e29b-41d4-a716-446655440010"
    assert result.documents[0].users_count == 1
    assert result.documents[0].users[0].name == "Alice"
    assert result.documents[1].users_count == 0
