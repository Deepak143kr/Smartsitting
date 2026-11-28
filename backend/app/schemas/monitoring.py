from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.analysis.posture_analyzer import PostureStatus
from app.analysis.eye_analyzer import EyeFatigueRisk
from app.analysis.distance_analyzer import DistanceStatus
from app.analysis.scoring import WellnessLevel


class PostureData(BaseModel):
    status: PostureStatus
    score: Optional[int] = Field(None, ge=0, le=100)
    shoulder_angle: Optional[float] = None
    head_tilt: Optional[float] = None
    forward_head_offset: Optional[float] = None
    slouch_indicator: Optional[float] = None
    lateral_head_offset: Optional[float] = None


class EyeData(BaseModel):
    left_ear: Optional[float] = None
    right_ear: Optional[float] = None
    avg_ear: Optional[float] = None
    blink_count: int = 0
    blink_rate: float = 0.0
    avg_blink_interval: float = 0.0
    eye_fatigue_risk: EyeFatigueRisk = EyeFatigueRisk.UNKNOWN
    eye_state: str = "UNKNOWN"
    closure_duration_sec: float = 0.0
    eyes_open_duration_sec: float = 0.0
    prolonged_closure_count: int = 0
    is_prolonged_closure: bool = False


class DistanceData(BaseModel):
    distance_cm: Optional[float] = None
    status: DistanceStatus = DistanceStatus.UNKNOWN
    too_close_duration_sec: float = 0.0
    average_cm: Optional[float] = None
    minimum_cm: Optional[float] = None
    maximum_cm: Optional[float] = None


class AlertData(BaseModel):
    id: Optional[int] = None
    session_id: Optional[int] = None
    alert_type: str
    severity: str
    message: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    acknowledged: bool = False


class MonitoringFrame(BaseModel):
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    session_id: Optional[int] = None
    is_monitoring: bool = True

    posture: Optional[PostureData] = None
    eye: Optional[EyeData] = None
    distance: Optional[DistanceData] = None

    wellness_score: Optional[int] = None
    wellness_level: Optional[WellnessLevel] = None
    recommendations: List[str] = Field(default_factory=list)
    alerts: List[AlertData] = Field(default_factory=list)

    # Detection flags
    face_detected: bool = False
    pose_detected: bool = False
    multiple_faces: bool = False

    session_duration_sec: float = 0.0
    fps: float = 0.0
    camera_active: bool = False
    calibration: Dict[str, Any] = Field(default_factory=dict)
    message: Optional[str] = None
    preview_jpeg: Optional[str] = None


class WebSocketMessage(BaseModel):
    type: str   # "frame" | "alert" | "status" | "error"
    data: Dict[str, Any]
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class MonitoringStartRequest(BaseModel):
    camera_id: str = Field("default", max_length=256)


class CalibrationRequest(BaseModel):
    kind: Literal["posture", "distance"]
    camera_id: Optional[str] = Field(None, max_length=256)
    camera_type: Optional[Literal["builtin", "external", "unconfirmed"]] = None
    known_distance_cm: Optional[float] = Field(None, ge=30, le=200)
