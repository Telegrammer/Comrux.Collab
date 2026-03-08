import time


class TicketRegistry:

    def __init__(self) -> None:
        self._used: dict[str, float] = {}

    def try_use(self, jti: str, exp: float) -> bool:
        self._cleanup()
        if jti in self._used:
            return False
        self._used[jti] = exp
        return True

    def _cleanup(self) -> None:
        now = time.time()
        self._used = {
            jti: exp for jti, exp in self._used.items() if exp >= now
        }
