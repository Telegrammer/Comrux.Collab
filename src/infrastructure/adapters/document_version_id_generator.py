import uuid

from domain.ports import DocumentVersionIdGenerator
from domain.value_objects.id import DocumentVersionId


class Uuid4DocumentVersionIdGenerator(DocumentVersionIdGenerator):

    def __call__(self) -> DocumentVersionId:
        return DocumentVersionId(str(uuid.uuid4()))
