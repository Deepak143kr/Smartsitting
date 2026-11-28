from typing import Literal

from pydantic import BaseModel, Field


class SettingsRead(BaseModel):
    camera_id: str = Field("default", max_length=256)
    camera_type: Literal["builtin", "external", "unconfirmed"] = "unconfirmed"
    posture_warning_duration_sec: int = Field(10, ge=1, le=600)
    distance_warning_cm: float = Field(55.0, ge=40.0, le=200.0)


class SettingsUpdate(BaseModel):
    camera_id: str | None = Field(None, max_length=256)
    camera_type: Literal["builtin", "external", "unconfirmed"] | None = None
    posture_warning_duration_sec: int | None = Field(None, ge=1, le=600)
    distance_warning_cm: float | None = Field(None, ge=40.0, le=200.0)
