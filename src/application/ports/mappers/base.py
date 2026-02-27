from abc import ABC, abstractmethod


from domain.entities.base import Entity
from domain.entities import Document


class DataMapper[TEntity: Entity, Tdto](ABC):

    @abstractmethod
    def to_dto(self, entity: TEntity, old_dto: Tdto | None = None) -> Tdto:
        raise NotImplementedError

    @abstractmethod
    def to_domain(self, dto: Tdto) -> TEntity:
        raise NotImplementedError


class DocumentMapper[Tdto](DataMapper[Document, Tdto]): ...
