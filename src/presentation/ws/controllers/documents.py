from typing import Annotated
from fastapi import APIRouter, Depends, Query
from dishka.integrations.fastapi import inject, FromDishka

from fastapi import FastAPI, WebSocket
from fastapi.responses import HTMLResponse
import jwt
from setup import settings

router = APIRouter()

html = """
<!DOCTYPE html>
<html>
    <head>
        <title>Chat</title>
    </head>
    <body>
        <h1>WebSocket Chat</h1>
        <form action="" onsubmit="sendMessage(event)">
            <label>Item ID: <input type="text" id="itemId" autocomplete="off" value="foo"/></label>
            <label>Token: <input type="text" id="token" autocomplete="off" value="some-key-token"/></label>
            <button onclick="connect(event)">Connect</button>
            <hr>
            <label>Message: <input type="text" id="messageText" autocomplete="off"/></label>
            <button>Send</button>
        </form>
        <ul id='messages'>
        </ul>
        <script>
        var ws = null;
            function connect(event) {
                var itemId = document.getElementById("itemId")
                var token = document.getElementById("token")
                ws = new WebSocket("ws://localhost:8001/ws?ticket=" + token.value);
                ws.onmessage = function(event) {
                    var messages = document.getElementById('messages')
                    var message = document.createElement('li')
                    var content = document.createTextNode(event.data)
                    message.appendChild(content)
                    messages.appendChild(message)
                };
                event.preventDefault()
            }
            function sendMessage(event) {
                var input = document.getElementById("messageText")
                ws.send(input.value)
                input.value = ''
                event.preventDefault()
            }
        </script>
    </body>
</html>
"""


@router.get("/")
async def get():
    return HTMLResponse(html)


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, ticket: Annotated[str, Query()]):

    await websocket.accept()
    try:
        payload = jwt.decode(
            ticket, key=settings.auth.public_key.read_text(), algorithms=settings.auth.algorithm
        )
    except Exception as e:
        await websocket.send_text(f"failed to decode jwt {str(e)}")
    else:
        await websocket.send_text(str(payload.items()))

    while True:
        data = await websocket.receive_text()
        await websocket.send_text(f"Message text was: {data}")
