from typing import Annotated

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from dishka.integrations.fastapi import FromDishka, inject
from starlette import status


from application.exceptions import DocumentNotFoundError
from ..connection import StarletteConnectionAdapter
from presentation.exceptions import InvalidTicketError, ExpiredTicketError
from presentation.handlers import EditDocumentHandler

import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.websocket("/ws")
@inject
async def edit_document(
    websocket: WebSocket,
    ticket: Annotated[str, Query()],
    handler: FromDishka[EditDocumentHandler],
) -> None:
    try:
        await handler(ticket, StarletteConnectionAdapter(websocket))
    except InvalidTicketError as e:
        logger.error("Ticket decode failed: %s", e)
        await websocket.close(code=4401, reason=str(e))
        return
    except ExpiredTicketError as e:
        logger.info("Document access failed: %s", e)
        await websocket.close(code=4403, reason=str(e))
        return
    except DocumentNotFoundError as e:
        logger.error("Document not found: %s", e)
        await websocket.close(code=4404, reason=str(e))
        return
    except WebSocketDisconnect:
        logger.info("Connection ended")
