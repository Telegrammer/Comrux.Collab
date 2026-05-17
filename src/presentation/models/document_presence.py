from pydantic import BaseModel, UUID4


class DocumentPresenceUserRead(BaseModel):
    id: str
    name: str
    team_id: str | None = None
    team_name: str | None = None
    team_color: str | None = None


class DocumentPresenceRead(BaseModel):
    content_id: UUID4
    users_count: int
    users: list[DocumentPresenceUserRead]


class DocumentsPresenceResponse(BaseModel):
    documents: list[DocumentPresenceRead]


class DocumentsPresenceBody(BaseModel):
    content_ids: list[UUID4]
