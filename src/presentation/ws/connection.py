from starlette.websockets import WebSocket, WebSocketDisconnect


class StarletteConnectionAdapter:

    def __init__(self, ws: WebSocket) -> None:
        self._ws = ws

    def __aiter__(self):
        return self

    @property
    def path(self) -> str:
        return self._ws.url.path

    async def accept(self) -> None:
        await self._ws.accept()

    async def close(self) -> None:
        await self._ws.close()

    async def recv(self) -> bytes:
        return await self._ws.receive_bytes()

    async def __anext__(self) -> bytes:
        return await self._ws.receive_bytes()

    async def send(self, message: bytes) -> None:
        try:
            await self._ws.send_bytes(message)
        except WebSocketDisconnect:
            return
