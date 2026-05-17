__all__ = ["PresentationProvider"]


from datetime import timedelta
from typing import Type
from dishka import Provider, provide, Scope, from_context, AsyncContainer
from setup.config import Settings


from presentation.presenters import TicketPresenter
from presentation.handlers import (
    ConfigureRoomSaveHandler,
    CreateDocumentVersionHandler,
    EditDocumentHandler,
    GetDocumentContentHandler,
    ListDocumentsPresenceHandler,
    ListGroupDocumentContentHandler,
    ListDocumentVersionsHandler,
    SelectDocumentVersionHandler,
)
from presentation.presenters.ticket_registry import TicketRegistry


class PresentationProvider(Provider):
    scope = Scope.SESSION

    settings = from_context(Settings, scope=Scope.APP)

    @provide
    def provide_ticket_presenter(self, settings: Settings) -> TicketPresenter:
        return TicketPresenter(
            str(settings.auth.public_key.read_text()), settings.auth.algorithm
        )

    ticket_registry = provide(TicketRegistry, scope=Scope.APP)

    edit_document_handler = provide(EditDocumentHandler)
    configure_room_save_handler = provide(
        ConfigureRoomSaveHandler, scope=Scope.REQUEST
    )
    create_document_version_handler = provide(
        CreateDocumentVersionHandler, scope=Scope.REQUEST
    )
    get_document_content_handler = provide(
        GetDocumentContentHandler, scope=Scope.REQUEST
    )
    list_group_document_content_handler = provide(
        ListGroupDocumentContentHandler, scope=Scope.REQUEST
    )
    list_documents_presence_handler = provide(
        ListDocumentsPresenceHandler, scope=Scope.REQUEST
    )
    list_document_versions_handler = provide(
        ListDocumentVersionsHandler, scope=Scope.REQUEST
    )
    select_document_version_handler = provide(
        SelectDocumentVersionHandler, scope=Scope.REQUEST
    )