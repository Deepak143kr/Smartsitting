from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Deque, Optional, Tuple

import numpy as np

from app.config import settings


class EyeFatigueRisk(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    UNKNOWN = "UNKNOWN"


@dataclass
class EyeResult:
    left_ear: Optional[float]
    right_ear: Optional[float]
    avg_ear: Optional[float]
    blink_count: int
    blink_rate: float
    avg_blink_interval: float
    eye_fatigue_risk: EyeFatigueRisk
    eye_state: str
    closure_duration_sec: float
    eyes_open_duration_sec: float
    prolonged_closure_count: int
    is_prolonged_closure: bool


class EyeAnalyzer:
    MIN_CLOSED_EAR_FRAMES = 1

    def __init__(self) -> None:
        self._ear_threshold = settings.EAR_THRESHOLD
        self._blink_min_duration_sec = 0.06
        self._blink_max_duration_sec = 1.0
        self._below_threshold_frames = 0
        self._closure_start: Optional[float] = None
        self._open_start: Optional[float] = None
        self._in_closure = False
        self._closure_counted = False
        self._last_frame_time: Optional[float] = None
        self._observation_start: Optional[float] = None
        self.blink_count = 0
        self.prolonged_closure_count = 0
        self._blink_timestamps: Deque[float] = deque()
        self._blink_intervals: Deque[float] = deque(maxlen=60)

    @staticmethod
    def compute_ear(eye_points: list[np.ndarray]) -> float:
        if len(eye_points) != 6:
            raise ValueError("EAR requires six ordered eye landmarks")
        p1, p2, p3, p4, p5, p6 = eye_points
        horizontal = float(np.linalg.norm(p1 - p4))
        if horizontal < 1e-6:
            return 0.0
        return float((np.linalg.norm(p2 - p6) + np.linalg.norm(p3 - p5)) / (2 * horizontal))

    def update(
        self,
        ear_pair: Optional[Tuple[float, float]],
        timestamp: Optional[float] = None,
        session_seconds: float = 0.0,
    ) -> EyeResult:
        now = timestamp if timestamp is not None else time.time()
        if ear_pair is None:
            self._closure_start = None
            self._open_start = None
            self._in_closure = False
            self._closure_counted = False
            self._below_threshold_frames = 0
            self._last_frame_time = None
            self._observation_start = None
            return self._result(None, None, None, now, session_seconds, "UNKNOWN", 0.0, 0.0, False)

        left, right = ear_pair
        if self._observation_start is None:
            self._observation_start = now
        avg = (left + right) / 2.0
        if self._last_frame_time is not None and now - self._last_frame_time > 1.0:
            self._closure_start = None
            self._in_closure = False
            self._closure_counted = False
            self._below_threshold_frames = 0
        self._last_frame_time = now

        if avg < self._ear_threshold:
            self._below_threshold_frames += 1
            if self._closure_start is None:
                self._closure_start = now
            self._in_closure = self._below_threshold_frames >= self.MIN_CLOSED_EAR_FRAMES
            if self._in_closure and now - self._closure_start >= 2.0 and not self._closure_counted:
                self.prolonged_closure_count += 1
                self._closure_counted = True
            self._open_start = None
            state = "CLOSED" if self._in_closure else "CLOSING"
        else:
            if self._in_closure and self._closure_start is not None:
                duration = now - self._closure_start
                if self._blink_min_duration_sec <= duration <= self._blink_max_duration_sec:
                    self.blink_count += 1
                    if self._blink_timestamps:
                        self._blink_intervals.append(now - self._blink_timestamps[-1])
                    self._blink_timestamps.append(now)
            self._closure_start = None
            self._in_closure = False
            self._closure_counted = False
            self._below_threshold_frames = 0
            if self._open_start is None:
                self._open_start = now
            state = "OPEN"

        while self._blink_timestamps and self._blink_timestamps[0] < now - 60.0:
            self._blink_timestamps.popleft()
        closure_duration = now - self._closure_start if self._closure_start is not None else 0.0
        open_duration = now - self._open_start if self._open_start is not None else 0.0
        return self._result(
            left, right, avg, now, session_seconds, state,
            closure_duration, open_duration,
            self._in_closure and closure_duration >= 2.0,
        )

    def _result(self, left, right, avg, now, session_seconds, state, closure, opened, prolonged):
        observation_start = max(self._observation_start or now, now - 60.0)
        observation_seconds = max(0.0, now - observation_start)
        rate = self.compute_blink_rate(now=now)
        risk = (
            self._classify_fatigue_risk(rate, prolonged, session_seconds, observation_seconds)
            if avg is not None else EyeFatigueRisk.UNKNOWN
        )
        intervals = list(self._blink_intervals)
        return EyeResult(
            left_ear=round(left, 4) if left is not None else None,
            right_ear=round(right, 4) if right is not None else None,
            avg_ear=round(avg, 4) if avg is not None else None,
            blink_count=self.blink_count,
            blink_rate=round(rate, 2),
            avg_blink_interval=float(np.mean(intervals)) if intervals else 0.0,
            eye_fatigue_risk=risk,
            eye_state=state,
            closure_duration_sec=round(closure, 2),
            eyes_open_duration_sec=round(opened, 2),
            prolonged_closure_count=self.prolonged_closure_count,
            is_prolonged_closure=prolonged,
        )

    @staticmethod
    def _classify_fatigue_risk(
        blink_rate: float, prolonged: bool, session_seconds: float, observation_seconds: float
    ) -> EyeFatigueRisk:
        if prolonged:
            return EyeFatigueRisk.HIGH
        if observation_seconds < 30:
            return EyeFatigueRisk.UNKNOWN
        if blink_rate == 0:
            return EyeFatigueRisk.HIGH
        if blink_rate <= settings.EYE_FATIGUE_HIGH_RISK_BLINK_RATE:
            return EyeFatigueRisk.HIGH
        if blink_rate <= settings.EYE_FATIGUE_LOW_BLINK_RATE or session_seconds >= 45 * 60:
            return EyeFatigueRisk.MEDIUM
        return EyeFatigueRisk.LOW

    def compute_blink_rate(self, window_seconds: float = 60.0, now: Optional[float] = None) -> float:
        now = now if now is not None else time.time()
        if self._observation_start is None:
            return 0.0
        start = max(self._observation_start, now - window_seconds)
        elapsed = now - start
        if elapsed < 1:
            return 0.0
        count = sum(t >= start for t in self._blink_timestamps)
        return count * 60.0 / elapsed

    def compute_average_blink_interval(self) -> float:
        return float(np.mean(self._blink_intervals)) if self._blink_intervals else 0.0

    def reset(self) -> None:
        self.__init__()
