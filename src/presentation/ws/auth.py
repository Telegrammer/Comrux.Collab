from dataclasses import dataclass

import jwt


@dataclass(frozen=True)
class WsTicket:
    user_id: str
    user_name: str
    document_id: str
    group_id: str


def decode_ticket(token: str, public_key: str, algorithm: str) -> WsTicket:
    payload = jwt.decode(token, key=public_key, algorithms=[algorithm])
    return WsTicket(
        user_id=payload["sub"],
        user_name=payload["usr"],
        document_id=payload["ref"],
        group_id=payload["grp"],
    )
