from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class SessionCreate(BaseModel):
    notes: Optional[str] = None


class SessionUpdate(BaseModel):
    end_time: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    average_posture_score: Optional[float] = None
    poor_posture_duration_seconds: Optional[float] = None
    blink_count: Optional[int] = None
    average_blink_rate: Optional[float] = None
    eye_fatigue_risk: Optional[str] = None
    average_distance_cm: Optional[float] = None
    too_close_duration_seconds: Optional[float] = None
    alert_count: Optional[int] = None
    break_count: Optional[int] = None
    notes: Optional[str] = None


class SessionRead(BaseModel):
    id: int
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_seconds: float = 0.0
    average_posture_score: Optional[float] = None
    poor_posture_duration_seconds: float = 0.0
    blink_count: int = 0
    average_blink_rate: Optional[float] = None
    eye_fatigue_risk: Optional[str] = None
    average_distance_cm: Optional[float] = None
    too_close_duration_seconds: float = 0.0
    alert_count: int = 0
    break_count: int = 0
    notes: Optional[str] = None

    model_config = {"from_attributes": True}
