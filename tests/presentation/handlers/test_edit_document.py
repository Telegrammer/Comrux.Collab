"""Unit tests for EditDocumentHandler.

Pillars: protection, refactor-resistance — validate handler flow: present → accept → join → serve.
target_file: tests/presentation/handlers/test_edit_document.py — EditDocumentHandler presentation layer.
"""

from uuid import uuid4

import pytest

from application.ports.connection import Connection
from application.ports.room import Room
from application.usecases import (
    JoinDocumentRoomRequest,
    ServeConnectionRequest,
)
from domain.entities import DocumentLocation
from domain.value_objects import Actor
from domain.value_objects.id import DocumentGroupId, DocumentId
from presentation.exceptions import InvalidTicketError
from presentation.handlers import EditDocumentHandler
from presentation.models import Ticket


# ── MockTicketPresenter ────────────────────────────────────────────────────────


class MockTicketPresenter:
    def __init__(self, ticket: Ticket) -> None:
        self._ticket = ticket
        self.present_called_with: str | None = None

    def present(self, ticket: str) -> Ticket:
        self.present_called_with = ticket
        return self._ticket


# ── FakeConnection ───────────────────────────────────────────────────────────────


class FakeConnection:
    def __init__(self) -> None:
        self.accept_called = False
        self.sent_messages: list[bytes] = []

    async def accept(self) -> None:
        self.accept_called = True

    async def send(self, message: bytes) -> None:
        self.sent_messages.append(message)

    def __aiter__(self) -> "FakeConnection":
        return self

    async def __anext__(self) -> bytes:
        raise StopAsyncIteration


# ── FakeRoom ────────────────────────────────────────────────────────────────────


class FakeRoom:
    def __init__(self) -> None:
        self.handle_connection_called = False
        self.handle_connection_received: Connection | None = None

    @property
    def is_empty(self) -> bool:
        return False

    @property
    def is_dirty(self) -> bool:
        return False

    def mark_clean(self) -> None:
        pass

    async def handle_connection(self, connection: Connection) -> None:
        self.handle_connection_called = True
        self.handle_connection_received = connection
        async for _ in connection:
            pass

    async def get_snapshot(self) -> bytes:
        return b""

    async def close(self) -> None:
        pass


# ── FakeJoinDocumentRoomUsecase ──────────────────────────────────────────────────


class FakeJoinDocumentRoomUsecase:
    def __init__(self, room: Room) -> None:
        self._room = room
        self.last_request: JoinDocumentRoomRequest | None = None

    async def __call__(self, request: JoinDocumentRoomRequest) -> Room:
        self.last_request = request
        return self._room


# ── FakeServeConnectionUsecase ────────────────────────────────────────────────────


class FakeServeConnectionUsecase:
    def __init__(self) -> None:
        self.last_request: ServeConnectionRequest | None = None

    async def __call__(self, request: ServeConnectionRequest) -> None:
        self.last_request = request
        await request.room.handle_connection(request.connection)


# ── Helpers ─────────────────────────────────────────────────────────────────────


def _make_ticket() -> Ticket:
    return Ticket(
        id="ticket-123",
        user_id="user-123",
        user_name="Test User",
        document_id=str(uuid4()),
        group_id=str(uuid4()),
        expired_at=1893456000.0,
    )


# ── Tests ────────────────────────────────────────────────────────────────────────


async def test_edit_document_handler_full_flow() -> None:
    # arrange
    ticket = _make_ticket()
    raw_ticket_str = "jwt-ticket-string"
    presenter = MockTicketPresenter(ticket)
    connection = FakeConnection()
    room = FakeRoom()
    join_usecase = FakeJoinDocumentRoomUsecase(room)
    serve_usecase = FakeServeConnectionUsecase()
    handler = EditDocumentHandler(
        ticket_registry=object(),
        ticket_presenter=presenter,
        join_usecase=join_usecase,
        serve_usecase=serve_usecase,
    )

    # act
    await handler(raw_ticket_str, connection)

    # assert
    assert presenter.present_called_with == raw_ticket_str
    assert connection.accept_called
    assert join_usecase.last_request is not None
    expected_location = DocumentLocation(
        element_id=DocumentId(ticket.document_id),
        group_id=DocumentGroupId(ticket.group_id),
    )
    assert join_usecase.last_request.location == expected_location
    assert serve_usecase.last_request is not None
    assert serve_usecase.last_request.room is room
    assert serve_usecase.last_request.connection is connection
    assert serve_usecase.last_request.location == expected_location
    assert serve_usecase.last_request.actor == Actor(ticket.user_id, ticket.user_name)
    assert room.handle_connection_called


async def test_edit_document_handler_accept_before_join() -> None:
    # arrange: track call order
    call_order: list[str] = []

    class OrderTrackingConnection(FakeConnection):
        async def accept(self) -> None:
            call_order.append("accept")
            await super().accept()

    class OrderTrackingJoinUsecase:
        def __init__(self, room: Room) -> None:
            self._room = room

        async def __call__(self, request: JoinDocumentRoomRequest) -> Room:
            call_order.append("join")
            return self._room

    ticket = _make_ticket()
    connection = OrderTrackingConnection()
    room = FakeRoom()
    handler = EditDocumentHandler(
        ticket_registry=object(),
        ticket_presenter=MockTicketPresenter(ticket),
        join_usecase=OrderTrackingJoinUsecase(room),
        serve_usecase=FakeServeConnectionUsecase(),
    )

    # act
    await handler("ticket", connection)

    # assert: accept must be called before join
    assert call_order.index("accept") < call_order.index("join")


async def test_edit_document_handler_propagates_presenter_error() -> None:
    # arrange
    class FailingTicketPresenter:
        def present(self, ticket: str) -> Ticket:
            raise InvalidTicketError("Ticket structure are invalid")

    connection = FakeConnection()
    room = FakeRoom()
    handler = EditDocumentHandler(
        ticket_registry=object(),
        ticket_presenter=FailingTicketPresenter(),
        join_usecase=FakeJoinDocumentRoomUsecase(room),
        serve_usecase=FakeServeConnectionUsecase(),
    )

    # act & assert
    with pytest.raises(InvalidTicketError, match="Ticket structure are invalid"):
        await handler("invalid-ticket", connection)


async def test_edit_document_handler_propagates_team_metadata_to_actor() -> None:
    ticket = Ticket(
        id="ticket-team",
        user_id="user-team",
        user_name="Team User",
        document_id=str(uuid4()),
        group_id=str(uuid4()),
        expired_at=1893456000.0,
        team_id=str(uuid4()),
        team_name="BlueTeam",
        team_color="#123abc",
    )
    presenter = MockTicketPresenter(ticket)
    connection = FakeConnection()
    room = FakeRoom()
    join_usecase = FakeJoinDocumentRoomUsecase(room)
    serve_usecase = FakeServeConnectionUsecase()
    handler = EditDocumentHandler(
        ticket_registry=object(),
        ticket_presenter=presenter,
        join_usecase=join_usecase,
        serve_usecase=serve_usecase,
    )

    await handler("team-ticket", connection)

    assert serve_usecase.last_request is not None
    assert serve_usecase.last_request.actor.team_id == ticket.team_id
    assert serve_usecase.last_request.actor.team_name == "BlueTeam"
    assert serve_usecase.last_request.actor.team_color == "#123abc"
