from abc import ABC, abstractmethod
from domain.value_objects.id import DocumentId


class DocumentIdGenerator(ABC):

    @abstractmethod
    def __call__(self, *args, **kwds) -> DocumentId:
        raise NotImplementedError
