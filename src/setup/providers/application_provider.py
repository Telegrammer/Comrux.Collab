from dishka import Provider, provide, Scope, from_context

from setup.config import Settings

from application.ports.gateways import DocumentCommandGateway
from application.usecases import (
    CreateDocumentUsecase,
    DeleteDocumentContentUsecase,
    GetDocumentContentUsecase,
)
from application.usecases.join_document_room import JoinDocumentRoomUsecase
from application.usecases.serve_connection import ServeConnectionUsecase
from application.compositions import (
    CreateDocumentComposition,
    DeleteDocumentContentComposition,
)
from application.ports import Clock

from infrastructure.adapters.gateways import MinIODocumentCommandGateway
from infrastructure.adapters import TimestampClock


class ApplicationProvider(Provider):
    scope = Scope.REQUEST

    settings = from_context(Settings, scope=Scope.APP)

    document_command_gateway = provide(
        source=MinIODocumentCommandGateway,
        provides=DocumentCommandGateway,
    )
    clock = provide(source=TimestampClock, provides=Clock, scope=Scope.APP)

    create_document_usecase = provide(CreateDocumentUsecase)
    create_document_composition = provide(CreateDocumentComposition)
    get_document_content_usecase = provide(GetDocumentContentUsecase)
    delete_document_content_usecase = provide(DeleteDocumentContentUsecase)
    delete_document_content_composition = provide(DeleteDocumentContentComposition)
    join_document_room_usecase = provide(JoinDocumentRoomUsecase, scope=Scope.SESSION)
    serve_connection_usecase = provide(ServeConnectionUsecase, scope=Scope.SESSION)
