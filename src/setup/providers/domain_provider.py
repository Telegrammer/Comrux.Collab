from dishka import Provider, provide, Scope, from_context

from domain.ports import DocumentIdGenerator, DocumentVersionIdGenerator, CRDTCodec
from domain.services import DocumentService, DocumentVersionService
from infrastructure.adapters import (
    Uuid4DocumentIdGenerator,
    Uuid4DocumentVersionIdGenerator,
)
from infrastructure.adapters.crdt_codec import YjsCRDTCodec
from setup.config import Settings


class DomainProvider(Provider):
    scope = Scope.REQUEST

    settings = from_context(Settings, scope=Scope.APP)

    document_id_generator = provide(
        source=Uuid4DocumentIdGenerator,
        provides=DocumentIdGenerator,
        scope=Scope.APP,
    )

    document_version_id_generator = provide(
        source=Uuid4DocumentVersionIdGenerator,
        provides=DocumentVersionIdGenerator,
        scope=Scope.APP,
    )

    crdt_codec = provide(
        source=YjsCRDTCodec,
        provides=CRDTCodec,
        scope=Scope.APP,
    )

    document_service = provide(DocumentService)

    document_version_service = provide(DocumentVersionService, scope=Scope.APP)
