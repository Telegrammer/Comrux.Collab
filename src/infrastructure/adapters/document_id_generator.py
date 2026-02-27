import uuid


from domain.value_objects.id import DocumentId
from domain.ports import DocumentIdGenerator


class Uuid4DocumentIdGenerator(DocumentIdGenerator):

    def __call__(self, *args, **kwds) -> DocumentId:
        return DocumentId(str(uuid.uuid4()))
