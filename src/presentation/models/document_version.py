from pydantic import UUID4, BaseModel


class DocumentVersionResponse(BaseModel):
    id: UUID4
    name: str
    created_at: str


class DocumentVersionListResponse(BaseModel):
    current_version_id: UUID4 | None
    versions: list[DocumentVersionResponse]
