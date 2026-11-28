from __future__ import annotations

import math
from enum import Enum
from typing import Optional

from app.analysis.eye_analyzer import EyeFatigueRisk
from app.analysis.distance_analyzer import DistanceStatus
from app.config import settings


class WellnessLevel(str, Enum):
    GOOD = "GOOD"
    ATTENTION = "ATTENTION"
    TAKE_ACTION = "TAKE_ACTION"


def compute_wellness_score(
    posture_score: Optional[int],
    eye_risk: EyeFatigueRisk,
    distance_status: DistanceStatus,
    session_seconds: float,
) -> int:
    """
    Compute a 0–100 wellness score using a transparent weighted formula.

    Weights:
        Posture           40 %
        Eye risk          30 %
        Distance          20 %
        Session penalty   10 %

    Returns an integer 0–100.
    """
    # --- Posture component (40%) ---
    posture_component = float(posture_score) if posture_score is not None else 50.0

    # --- Eye risk component (30%) ---
    eye_map = {
        EyeFatigueRisk.LOW: 100.0,
        EyeFatigueRisk.MEDIUM: 60.0,
        EyeFatigueRisk.HIGH: 20.0,
        EyeFatigueRisk.UNKNOWN: 50.0,
    }
    eye_component = eye_map.get(eye_risk, 50.0)

    # --- Distance component (20%) ---
    distance_map = {
        DistanceStatus.SAFE: 100.0,
        DistanceStatus.WARNING: 60.0,
        DistanceStatus.TOO_CLOSE: 0.0,
        DistanceStatus.UNKNOWN: 50.0,
    }
    distance_component = distance_map.get(distance_status, 50.0)

    # --- Session duration penalty (10%) ---
    break_interval_sec = settings.BREAK_INTERVAL_MIN * 60.0
    if session_seconds <= break_interval_sec:
        session_component = 100.0
    else:
        over_minutes = (session_seconds - break_interval_sec) / 60.0
        # Penalty increases linearly: -2 per extra minute, capped at 100 penalty
        penalty = min(100.0, over_minutes * 2.0)
        session_component = max(0.0, 100.0 - penalty)

    # --- Weighted sum ---
    score = (
        posture_component * 0.40
        + eye_component * 0.30
        + distance_component * 0.20
        + session_component * 0.10
    )
    return max(0, min(100, int(round(score))))


def classify_wellness(score: int) -> WellnessLevel:
    """Classify a wellness score into a named level."""
    if score >= settings.WELLNESS_GOOD_THRESHOLD:
        return WellnessLevel.GOOD
    if score >= settings.WELLNESS_ATTENTION_THRESHOLD:
        return WellnessLevel.ATTENTION
    return WellnessLevel.TAKE_ACTION
