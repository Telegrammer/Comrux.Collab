from domain.value_objects.id import DocumentGroupId, DocumentId, DocumentVersionId
from domain.entities import Document, DocumentLocation
from domain.ports import DocumentIdGenerator, ContentEncrypter


class DocumentService:

    def __init__(
        self,
        id_generator: DocumentIdGenerator,
    ):
        self._id_geneartor: DocumentIdGenerator = id_generator

    # self._encrypter: ContentEncrypter = content_encrypter

    def create_document(
        self,
        group: DocumentGroupId,
        document_id: DocumentId | None = None,
        given_content: bytes = b"",
    ) -> Document:

        id_: DocumentId = self._id_geneartor() if not document_id else document_id
        return Document(
            id_=id_,
            location=DocumentLocation(document_id, group),
            current_version=DocumentVersionId(1),
            content=given_content,
        )
