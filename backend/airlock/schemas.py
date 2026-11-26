from datetime import timezone
from typing import Annotated

from pydantic import AwareDatetime, AfterValidator, BaseModel, Field


def hour_bucket(value):
    date = value.astimezone(timezone.utc)
    if date.minute or date.second or date.microsecond:
        raise ValueError("档期和采样需对齐整点")
    return date


Code = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9-]{1,19}$")]
Hour = Annotated[AwareDatetime, AfterValidator(hour_bucket)]


class CircuitForm(BaseModel):
    code: Code
    name: str = Field(min_length=2, max_length=100)
    cabinet: str = Field(min_length=2, max_length=60)
    demand_lpm: int = Field(ge=10, le=350)
    rest_hours: int = Field(ge=0, le=2)


class ReadingForm(BaseModel):
    hour: Hour
    gauge_kpa: float = Field(ge=80, le=400, allow_inf_nan=False)
    headroom_lpm: float = Field(ge=0, le=700, allow_inf_nan=False)


class DispatchAdjustment(BaseModel):
    starts: Hour
    duration_hours: int = Field(ge=1, le=3)
    reserve_lpm: int = Field(ge=0, le=100)


class DispatchForm(DispatchAdjustment):
    code: Code
    circuit_code: Code
    title: str = Field(min_length=2, max_length=100)
