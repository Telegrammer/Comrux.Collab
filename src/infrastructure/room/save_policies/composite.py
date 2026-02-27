from application.ports.room import SavePolicy
from domain.value_objects import Location


class CompositeSavePolicy(SavePolicy):

    def __init__(self, policies: list[SavePolicy]) -> None:
        self._policies = policies

    async def start(self) -> None:
        for policy in self._policies:
            await policy.start()

    async def stop(self) -> None:
        for policy in self._policies:
            await policy.stop()

    async def on_room_modified(self, location: Location) -> None:
        for policy in self._policies:
            await policy.on_room_modified(location)

    async def on_room_closed(self, location: Location) -> None:
        for policy in self._policies:
            await policy.on_room_closed(location)
