from pydantic import BaseModel


class Ticket(BaseModel):
    id: str
    user_id: str
    user_name: str
    document_id: str
    group_id: str
    expired_at: float
    team_id: str | None = None
    team_name: str | None = None
    team_color: str | None = None