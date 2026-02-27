
from abc import ABC, abstractmethod


class CRDTCodec(ABC):
    """
    Порт: операции над CRDT-документом.
    Домен вызывает, инфраструктура реализует через y-py / automerge / что угодно.
    """

    @abstractmethod
    def extract_state_vector(self, snapshot: bytes) -> bytes:
        """Извлечь state vector из полного снапшота."""
        raise NotImplementedError

    @abstractmethod
    def compute_delta(
        self,
        current_snapshot: bytes,
        previous_state_vector: bytes,
    ) -> bytes:
        """Вычислить дельту: что изменилось с момента previous_state_vector."""
        raise NotImplementedError