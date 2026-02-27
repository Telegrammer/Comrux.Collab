from starlette.websockets import WebSocket, WebSocketDisconnect


class StarletteConnectionAdapter:
    __slots__ = ("_ws",)

    def __init__(self, ws: WebSocket) -> None:
        self._ws = ws

    def __aiter__(self):
        return self
    
    @property
    def path(self) -> str:
        return self._ws.url.path

    async def __anext__(self) -> bytes:
        try:
            return await self._ws.receive_bytes()
        except (WebSocketDisconnect, RuntimeError):
            raise StopAsyncIteration

    async def send(self, message: bytes) -> None:
        await self._ws.send_bytes(message)