from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt, PositiveInt

Segments = Annotated[list[float | None], Field(min_length=3, max_length=3)]
LapGap = Annotated[str, Field(pattern=r"^\+\d+ LAPS?$")]


class SessionResult(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)

    meeting_key: PositiveInt
    session_key: PositiveInt
    driver_number: PositiveInt
    position: PositiveInt | None
    number_of_laps: NonNegativeInt | None
    points: float | None = None
    dnf: bool
    dns: bool
    dsq: bool
    duration: float | Segments | None
    gap_to_leader: float | LapGap | Segments | None


class DriverDetails(BaseModel):
    model_config = ConfigDict(strict=True, str_strip_whitespace=True, str_min_length=1)

    full_name: str | None = None
    name_acronym: str | None = None
    team_name: str | None = None


class SessionDriver(DriverDetails):
    session_key: PositiveInt
    meeting_key: PositiveInt
    driver_number: PositiveInt


class ClassifiedDriver(SessionResult, DriverDetails):
    """Resultado com identificação do piloto na sessão."""
