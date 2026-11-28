from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database.repositories import AlertRepository, MetricsRepository, SessionRepository
from app.schemas.monitoring import MonitoringFrame

logger = logging.getLogger(__name__)


@dataclass
class SessionStats:
    session_id: int
    duration_seconds: float
    average_posture_score: Optional[float]
    blink_count: int
    average_blink_rate: Optional[float]
    eye_fatigue_risk: Optional[str]
    average_distance_cm: Optional[float]
    too_close_duration_seconds: float
    alert_count: int
    break_count: int


class SessionService:
    """
    Manages session lifecycle and periodic metric persistence.
    Does NOT own a long-lived DB session; instead it receives one per call
    (dependency-injected by FastAPI endpoints).
    """

    def __init__(self) -> None:
        self._active_sessions: Dict[int, float] = {}  # session_id -> start_time
        self._last_save: Dict[int, float] = {}         # session_id -> last metric save time
        self._break_counts: Dict[int, int] = {}

    # ------------------------------------------------------------------
    # Session lifecycle
    # ------------------------------------------------------------------

    async def start_session(self, db: AsyncSession, notes: Optional[str] = None) -> int:
        """Create a new Session row and return its ID."""
        repo = SessionRepository(db)
        session = await repo.create(start_time=datetime.utcnow())
        if notes:
            await repo.update(session.id, notes=notes)
        self._active_sessions[session.id] = time.time()
        self._last_save[session.id] = time.time()
        self._break_counts[session.id] = 0
        logger.info("Session %d started", session.id)
        return session.id

    async def end_session(self, session_id: int, db: AsyncSession) -> Optional[SessionStats]:
        """Finalise a session and return aggregated stats."""
        repo = SessionRepository(db)
        metrics_repo = MetricsRepository(db)

        start_time = self._active_sessions.pop(session_id, None)
        duration = time.time() - start_time if start_time else 0.0

        agg = await metrics_repo.get_session_metrics(session_id)

        alert_repo = AlertRepository(db)
        alerts = await alert_repo.get_session_alerts(session_id)

        await repo.update(
            session_id,
            end_time=datetime.utcnow(),
            duration_seconds=round(duration, 1),
            average_posture_score=agg.get("avg_posture_score"),
            blink_count=agg.get("total_blinks") or 0,
            average_blink_rate=agg.get("avg_blink_rate"),
            average_distance_cm=agg.get("avg_distance_cm"),
            alert_count=len(alerts),
            break_count=self._break_counts.pop(session_id, 0),
        )

        self._last_save.pop(session_id, None)

        return SessionStats(
            session_id=session_id,
            duration_seconds=round(duration, 1),
            average_posture_score=agg.get("avg_posture_score"),
            blink_count=agg.get("total_blinks") or 0,
            average_blink_rate=agg.get("avg_blink_rate"),
            eye_fatigue_risk=None,
            average_distance_cm=agg.get("avg_distance_cm"),
            too_close_duration_seconds=0.0,
            alert_count=len(alerts),
            break_count=self._break_counts.get(session_id, 0),
        )

    # ------------------------------------------------------------------
    # Metric persistence
    # ------------------------------------------------------------------

    async def save_metrics(
        self, session_id: int, frame: MonitoringFrame, db: AsyncSession
    ) -> bool:
        """
        Persist metrics for the given frame if the save interval has elapsed.
        Returns True if metrics were saved.
        """
        last = self._last_save.get(session_id, 0.0)
        now = time.time()
        if now - last < settings.METRIC_SAVE_INTERVAL_SEC:
            return False

        self._last_save[session_id] = now
        metrics_repo = MetricsRepository(db)
        ts = datetime.utcnow()

        if frame.posture is not None:
            await metrics_repo.save_posture(
                session_id=session_id,
                status=frame.posture.status.value,
                score=frame.posture.score,
                shoulder_angle=frame.posture.shoulder_angle,
                head_tilt=frame.posture.head_tilt,
                forward_head_offset=frame.posture.forward_head_offset,
                slouch_indicator=frame.posture.slouch_indicator,
                timestamp=ts,
            )

        if frame.eye is not None:
            await metrics_repo.save_eye(
                session_id=session_id,
                blink_count=frame.eye.blink_count,
                blink_rate=frame.eye.blink_rate,
                eye_fatigue_risk=frame.eye.eye_fatigue_risk.value,
                left_ear=frame.eye.left_ear,
                right_ear=frame.eye.right_ear,
                timestamp=ts,
            )

        if frame.distance is not None:
            await metrics_repo.save_distance(
                session_id=session_id,
                distance_cm=frame.distance.distance_cm,
                status=frame.distance.status.value,
                timestamp=ts,
            )

        # Persist alerts generated this frame
        if frame.alerts:
            alert_repo = AlertRepository(db)
            for a in frame.alerts:
                await alert_repo.create_alert(
                    session_id=session_id,
                    alert_type=a.alert_type,
                    severity=a.severity,
                    message=a.message,
                    timestamp=ts,
                )

        logger.debug("Metrics saved for session %d", session_id)
        return True

    # ------------------------------------------------------------------
    # Break recommendation
    # ------------------------------------------------------------------

    def get_break_recommendation(self, session_id: int) -> Dict[str, Any]:
        """
        Return whether a break is recommended and suggested duration.
        """
        start = self._active_sessions.get(session_id)
        if start is None:
            return {"recommend_break": False, "reason": "Session not active"}

        elapsed_min = (time.time() - start) / 60.0
        if elapsed_min >= settings.BREAK_INTERVAL_MIN:
            return {
                "recommend_break": True,
                "elapsed_minutes": round(elapsed_min, 1),
                "suggested_break_minutes": 5,
                "reason": f"You have been working for {int(elapsed_min)} minutes.",
            }
        remaining = settings.BREAK_INTERVAL_MIN - elapsed_min
        return {
            "recommend_break": False,
            "elapsed_minutes": round(elapsed_min, 1),
            "minutes_until_break": round(remaining, 1),
        }

    def record_break(self, session_id: int) -> None:
        self._break_counts[session_id] = self._break_counts.get(session_id, 0) + 1


# Module-level singleton
session_service = SessionService()
