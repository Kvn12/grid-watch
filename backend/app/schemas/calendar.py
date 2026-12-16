from datetime import datetime
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, BaseModel, field_validator

BRASILIA = ZoneInfo("America/Sao_Paulo")


class CalendarEntry(BaseModel):
    meeting_key: int
    date_start: AwareDatetime
    date_end: AwareDatetime
    last_updated_at: AwareDatetime
    is_cancelled: bool | None

    @field_validator("date_start", "date_end", "last_updated_at")
    @classmethod
    def to_brasilia(cls, value: datetime) -> datetime:
        return value.astimezone(BRASILIA)


class Meeting(CalendarEntry):
    year: int
    meeting_name: str
    meeting_official_name: str | None
    location: str | None
    country_name: str | None
    circuit_short_name: str | None


class Session(CalendarEntry):
    session_key: int
    session_name: str
    session_type: str
