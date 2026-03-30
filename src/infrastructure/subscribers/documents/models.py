from pydantic import BaseModel


class DocumentCreated(BaseModel):

    document_id: str
    group: str

    model_config = {"extra": "ignore"}


class DocumentsDeleted(BaseModel):

    content_ids: list[str]
    group: str

    model_config = {"extra": "ignore"}
