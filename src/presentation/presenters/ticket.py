from typing import TypedDict

from presentation.models import Ticket
from presentation.exceptions import InvalidTicketError, ExpiredTicketError
import jwt


class BaseTicketPayload(TypedDict):
    jti: str
    usr: str
    sub: str
    ref: str
    grp: str
    exp: float


class TicketPayload(BaseTicketPayload, total=False):
    tid: str
    tnm: str
    tcl: str


class TicketPresenter:

    def __init__(self, public_key: str, algorithm: str):
        self._key = public_key
        self._algorithm = algorithm

    def present(self, ticket: str) -> Ticket:
        ticket = ticket.split("/")[0]
        try:
            payload: TicketPayload = jwt.decode(
                ticket,
                key=self._key,
                algorithms=[self._algorithm],
            )
            return Ticket(
                id=payload["jti"],
                user_id=payload["sub"],
                user_name=payload["usr"],
                document_id=payload["ref"],
                group_id=payload["grp"],
                expired_at=payload["exp"],
                team_id=payload.get("tid"),
                team_name=payload.get("tnm"),
                team_color=payload.get("tcl"),
            )
        except jwt.exceptions.InvalidSignatureError as e:
            raise InvalidTicketError("Ticket structure are invalid", e)
        except jwt.exceptions.ExpiredSignatureError as e:
            raise ExpiredTicketError("Ticket is expired", e)
        except KeyError as e:
            raise InvalidTicketError("Given ticket is not supported", e)
