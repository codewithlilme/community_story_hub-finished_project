from pydantic import BaseModel


class TribeResponse(BaseModel):
    id: str
    name: str
    description: str | None = None

    @classmethod
    def from_document(cls, doc: dict) -> "TribeResponse":
        return cls(id=str(doc["_id"]), name=doc["name"], description=doc.get("description"))
