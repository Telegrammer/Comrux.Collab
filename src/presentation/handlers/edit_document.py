from domain.value_objects import Actor
from domain.value_objects.id import DocumentGroupId, DocumentId

from domain.entities import DocumentLocation
from application.ports.room import Room
from application.ports.connection import Connection


from application.usecases import (
    JoinDocumentRoomRequest,
    JoinDocumentRoomUsecase,
    ServeConnectionRequest,
    ServeConnectionUsecase,
)

from presentation.models import Ticket
from presentation.presenters import TicketPresenter, TicketRegistry


class EditDocumentHandler:
    def __init__(
        self,
        ticket_registry: TicketRegistry,
        ticket_presenter: TicketPresenter,
        join_usecase: JoinDocumentRoomUsecase,
        serve_usecase: ServeConnectionUsecase,
    ):
        self._tickets = ticket_registry
        self._join = join_usecase
        self._serve = serve_usecase
        self._presenter = ticket_presenter

    async def __call__(self, ticket: str, connection: Connection) -> None:
        presented: Ticket = self._presenter.present(ticket)

        await connection.accept()

        actor: Actor = Actor(
            id=presented.user_id,
            name=presented.user_name,
            team_id=presented.team_id,
            team_name=presented.team_name,
            team_color=presented.team_color,
        )
        location: DocumentLocation = DocumentLocation(
            element_id=DocumentId(presented.document_id),
            group_id=DocumentGroupId(presented.group_id),
        )
        active_room: Room = await self._join(JoinDocumentRoomRequest(location=location))

        await self._serve(
            ServeConnectionRequest(active_room, connection, location, actor)
        )
