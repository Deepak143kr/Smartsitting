from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional

from app.config import settings

logger = logging.getLogger(__name__)


class DistanceStatus(str, Enum):
    SAFE = "SAFE"
    WARNING = "WARNING"
    TOO_CLOSE = "TOO_CLOSE"
    UNKNOWN = "UNKNOWN"


@dataclass
class DistanceResult:
    distance_cm: Optional[float]
    status: DistanceStatus
    too_close_duration_sec: float = 0.0
    session_min_cm: Optional[float] = None
    session_max_cm: Optional[float] = None
    session_avg_cm: Optional[float] = None


class DistanceAnalyzer:
    """
    Classifies screen distance and tracks session-level statistics.
    """

    def __init__(self) -> None:
        self._too_close_start: Optional[float] = None
        self._too_close_duration: float = 0.0
        self._history: List[float] = []
        self.too_close_cm = settings.DISTANCE_TOO_CLOSE_MIN_CM
        self.warning_cm = settings.DISTANCE_WARNING_MAX_CM

    # ------------------------------------------------------------------
    # Classification
    # ------------------------------------------------------------------

    def classify_distance(self, cm: Optional[float]) -> DistanceStatus:
        """Return a DistanceStatus for the given measurement."""
        if cm is None:
            return DistanceStatus.UNKNOWN
        if cm < self.too_close_cm:
            return DistanceStatus.TOO_CLOSE
        if cm < self.warning_cm:
            return DistanceStatus.WARNING
        return DistanceStatus.SAFE

    # ------------------------------------------------------------------
    # Update (stateful)
    # ------------------------------------------------------------------

    def update(
        self,
        cm: Optional[float],
        timestamp: Optional[float] = None,
    ) -> DistanceResult:
        """
        Update with a new distance reading.  Tracks too-close duration and
        running session statistics.
        """
        import time
        now = timestamp if timestamp is not None else time.time()

        status = self.classify_distance(cm)

        if cm is not None:
            self._history.append(cm)

        # Too-close duration accumulation
        if status == DistanceStatus.TOO_CLOSE:
            if self._too_close_start is None:
                self._too_close_start = now
            self._too_close_duration += max(0.0, now - self._too_close_start)
            self._too_close_start = now
        else:
            self._too_close_start = None

        # Session stats
        if self._history:
            s_min = min(self._history)
            s_max = max(self._history)
            s_avg = sum(self._history) / len(self._history)
        else:
            s_min = s_max = s_avg = None

        return DistanceResult(
            distance_cm=cm,
            status=status,
            too_close_duration_sec=round(self._too_close_duration, 1),
            session_min_cm=round(s_min, 1) if s_min is not None else None,
            session_max_cm=round(s_max, 1) if s_max is not None else None,
            session_avg_cm=round(s_avg, 1) if s_avg is not None else None,
        )

    def reset(self) -> None:
        self._too_close_start = None
        self._too_close_duration = 0.0
        self._history.clear()

    @property
    def too_close_duration_sec(self) -> float:
        return self._too_close_duration
