from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator, BaseModel


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


# Datetimes in responses are always timezone-aware UTC (serialised with a "Z"/+00:00 suffix)
UTCDateTime = Annotated[datetime, AfterValidator(_ensure_utc)]


class MessageResponse(BaseModel):
    message: str
