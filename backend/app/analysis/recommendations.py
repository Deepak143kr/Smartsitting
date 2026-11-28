from __future__ import annotations

from typing import List

from app.analysis.posture_analyzer import PostureStatus
from app.analysis.eye_analyzer import EyeFatigueRisk
from app.analysis.distance_analyzer import DistanceStatus
from app.config import settings


def get_recommendations(
    posture_status: PostureStatus,
    eye_risk: EyeFatigueRisk,
    distance_status: DistanceStatus,
    session_seconds: float,
) -> List[str]:
    """
    Return a list of context-aware, actionable recommendations based on the
    current monitoring state.  No medical claims are made.
    """
    recs: List[str] = []

    if (
        posture_status == PostureStatus.UNKNOWN
        and eye_risk == EyeFatigueRisk.UNKNOWN
        and distance_status == DistanceStatus.UNKNOWN
    ):
        return recs

    # --- Posture ---
    if posture_status == PostureStatus.FORWARD_HEAD:
        recs.append(
            "Your head appears to be leaning forward. Try gently pulling your chin "
            "back so your ears are aligned over your shoulders."
        )
    elif posture_status == PostureStatus.SHOULDER_TILT:
        recs.append(
            "Your shoulders appear uneven. Level them and keep both feet flat on the "
            "floor to help maintain a balanced posture."
        )
    elif posture_status == PostureStatus.SLOUCHING:
        recs.append(
            "You look like you may be slouching. Sit up straight, engage your core "
            "lightly, and ensure your lower back is supported by your chair."
        )
    elif posture_status == PostureStatus.SLIGHTLY_POOR:
        recs.append(
            "Your posture could use a small adjustment. Try straightening your back "
            "and relaxing your shoulders."
        )

    # --- Eye fatigue ---
    if eye_risk == EyeFatigueRisk.HIGH:
        recs.append(
            "Your blink rate is very low, which can cause eye strain. Try the "
            "20-20-20 rule: every 20 minutes, look at something 20 feet away for "
            "20 seconds."
        )
    elif eye_risk == EyeFatigueRisk.MEDIUM:
        recs.append(
            "Your blink rate is below average. Make a conscious effort to blink "
            "more frequently, especially when focusing on the screen."
        )

    # --- Distance ---
    if distance_status == DistanceStatus.TOO_CLOSE:
        recs.append(
            f"You are sitting too close to the screen. Try to maintain at least "
            f"{int(settings.DISTANCE_TOO_CLOSE_MIN_CM)} cm distance for comfortable viewing."
        )
    elif distance_status == DistanceStatus.WARNING:
        recs.append("You appear closer than the project's 55 cm warning boundary. Move the screen farther away if comfortable.")

    # --- Session duration ---
    break_threshold_sec = settings.BREAK_INTERVAL_MIN * 60
    if session_seconds >= break_threshold_sec:
        mins = int(session_seconds // 60)
        recs.append(
            f"You have been working for {mins} minutes. Consider taking a short "
            f"break — stand up, stretch, and rest your eyes for a few minutes."
        )

    # --- All good ---
    if (
        not recs
        and posture_status == PostureStatus.GOOD
        and eye_risk == EyeFatigueRisk.LOW
        and distance_status == DistanceStatus.SAFE
    ):
        recs.append(
            "Great posture and healthy habits — keep it up! Remember to take a "
            f"break every {settings.BREAK_INTERVAL_MIN} minutes."
        )

    return recs
