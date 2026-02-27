from typing import Protocol
from abc import abstractmethod


class ContentEncrypter(Protocol):

    @abstractmethod
    def encrypt(self, raw: bytes) -> bytes:
        raise NotImplementedError

    @abstractmethod
    def decrypt(self, encrypted: bytes) -> bytes:
        raise NotImplementedError
