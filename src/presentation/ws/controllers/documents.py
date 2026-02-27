from typing import Annotated

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from dishka.integrations.fastapi import FromDishka, inject

from application.usecases.join_document_room import (
    JoinDocumentRoomRequest,
    JoinDocumentRoomUsecase,
)
from application.usecases.serve_connection import (
    ServeConnectionUsecase,
    ServeConnectionRequest,
)
from application.exceptions import DocumentNotFoundError
from domain.value_objects.id import DocumentId, DocumentGroupId
from domain.entities.document import DocumentLocation
from ..auth import WsTicket, decode_ticket
from ..connection import StarletteConnectionAdapter
from setup.config import Settings

router = APIRouter()

import logging

logger = logging.getLogger(__name__)


@router.websocket("/ws")
@inject
async def websocket_endpoint(
    websocket: WebSocket,
    ticket: Annotated[str, Query()],
    join_use_case: FromDishka[JoinDocumentRoomUsecase],
    serve_use_case: FromDishka[ServeConnectionUsecase],
    settings: FromDishka[Settings],
) -> None:
    ticket = ticket.split("/")[0]
    try:
        ws_ticket: WsTicket = decode_ticket(
            token=ticket,
            public_key=settings.auth.public_key.read_text(),
            algorithm=settings.auth.algorithm,
        )
    except Exception as e:
        logger.error("Ticket decode failed: %s", e)  # ← ADD
        await websocket.close(code=4401, reason="Invalid ticket")
        return

    await websocket.accept()

    location = DocumentLocation(
        element_id=DocumentId(ws_ticket.document_id),
        group_id=DocumentGroupId(ws_ticket.group_id),
    )

    try:
        room = await join_use_case(
            JoinDocumentRoomRequest(location=location),
        )
    except DocumentNotFoundError as e:
        logger.error("Document not found: %s", e)  # ← ADD
        await websocket.close(code=4404, reason="Document not found")
        return
    except Exception as e:
        logger.exception("Join failed: %s", e)  # ← ADD (exception = with traceback)
        await websocket.close(code=4500, reason="Internal error")
        return

    connection = StarletteConnectionAdapter(websocket)
    try:
        await serve_use_case(
            ServeConnectionRequest(
                room=room,
                connection=connection,
                location=location,
            )
        )
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.exception("Serve failed: %s", e)
