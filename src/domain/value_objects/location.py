from dataclasses import dataclass
from .id import Id


@dataclass(frozen=True)
class Location[elemT: Id, grpT: Id]:
    element_id: elemT
    group_id: grpT

    @property
    def full_path(self) -> str:
        return f"{self.group_id.value}/{self.element_id.value}"
