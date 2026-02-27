from abc import ABC, abstractmethod
from domain.value_objects import DocumentVersionId


class DocumentVersionIdGenerator(ABC):

    @abstractmethod
    def __call__(self, current: DocumentVersionId | None) -> DocumentVersionId:
        raise NotImplementedError
