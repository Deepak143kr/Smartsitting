from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class TemporalState:
    current_bad_state: bool = False
    bad_state_start_time: Optional[float] = None
    last_alert_time: Optional[float] = None
    time_in_bad_state_sec: float = 0.0


class TemporalAnalyzer:
    """
    State machine that converts a per-frame boolean (is_bad) into a
    should_alert signal only after the bad state has persisted for a
    configurable duration, with a cooldown between successive alerts.

    Usage:
        analyzer = TemporalAnalyzer(warning_duration_sec=10, cooldown_sec=60)
        should_alert = analyzer.update(is_bad=True)
    """

    def __init__(
        self,
        warning_duration_sec: float,
        cooldown_sec: float,
        name: str = "generic",
    ) -> None:
        self.warning_duration_sec = warning_duration_sec
        self.cooldown_sec = cooldown_sec
        self.name = name

        self._state = TemporalState()

    # ------------------------------------------------------------------
    # Core update
    # ------------------------------------------------------------------

    def update(self, is_bad: bool, timestamp: Optional[float] = None) -> bool:
        """
        Update the state machine.

        Returns True when an alert should be fired.
        """
        now = timestamp if timestamp is not None else time.time()

        if not is_bad:
            self._reset(now)
            return False

        # Enter or continue bad state
        if not self._state.current_bad_state:
            self._state.current_bad_state = True
            self._state.bad_state_start_time = now

        elapsed = now - self._state.bad_state_start_time
        self._state.time_in_bad_state_sec = elapsed

        if elapsed < self.warning_duration_sec:
            return False

        # Check cooldown
        if self._state.last_alert_time is not None:
            since_last = now - self._state.last_alert_time
            if since_last < self.cooldown_sec:
                return False

        # Fire alert
        self._state.last_alert_time = now
        logger.info(
            "[%s] Alert fired after %.1f s in bad state", self.name, elapsed
        )
        return True

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _reset(self, now: float) -> None:
        self._state.current_bad_state = False
        self._state.bad_state_start_time = None
        self._state.time_in_bad_state_sec = 0.0

    def reset(self) -> None:
        """Fully reset the analyzer (call at session start)."""
        self._state = TemporalState()

    @property
    def time_in_bad_state_sec(self) -> float:
        return self._state.time_in_bad_state_sec

    @property
    def is_in_bad_state(self) -> bool:
        return self._state.current_bad_state

    @property
    def last_alert_time(self) -> Optional[float]:
        return self._state.last_alert_time
