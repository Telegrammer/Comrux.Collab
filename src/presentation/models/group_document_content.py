import base64

from pydantic import BaseModel


class GroupDocumentContentRead(BaseModel):
    content_id: str
    content: str

    @classmethod
    def from_bytes(cls, content_id: str, content: bytes) -> "GroupDocumentContentRead":
        return cls(
            content_id=content_id,
            content=base64.b64encode(content).decode("ascii"),
        )
