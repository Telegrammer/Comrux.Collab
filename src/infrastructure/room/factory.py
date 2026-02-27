import y_py as Y
from ypy_websocket import YRoom

from domain.entities import Document
from application.ports.room.factory import RoomFactory
from application.ports.room.room import Room
from application.ports.room.events import RoomEventPublisher
from domain.entities.base import Entity
from infrastructure.room.room import YpyRoom

import logging

logger = logging.getLogger(__name__)


class YjsRoomFactory(RoomFactory):

    def __init__(self, event_publisher: RoomEventPublisher) -> None:
        self._events = event_publisher

    def create_room(self, entity: Document) -> Room:
        content: bytes = entity.content
        yroom = YRoom(ready=False)
        try:
            Y.apply_update(yroom.ydoc, content)
        except Exception as e:
            logger.warning(
                "Failed to apply stored content (%d bytes), "
                "starting with empty document: %s",
                len(content),
                e,
            )
        yroom.ready = True
        
        return YpyRoom(yroom, entity.location, self._events)
