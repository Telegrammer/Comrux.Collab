from dataclasses import dataclass
from enum import StrEnum

from .id import Id
from .name import Name


class ActorType(StrEnum):

    USER = "user"
    AI = "ai"
    SERVICE = "service"


@dataclass(frozen=True)
class Actor:

    id: str
    name: str
    type: ActorType = ActorType.USER
