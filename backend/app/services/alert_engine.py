from __future__ import annotations

from typing import Optional

from app.schemas.monitoring import AlertData


class AlertEngine:
    """Single cooldown gate for all session alert categories."""

    def __init__(self, cooldown_seconds: float = 60.0) -> None:
        self.cooldown_seconds = cooldown_seconds
        self._last_fired: dict[str, float] = {}

    def create(
        self,
        category: str,
        severity: str,
        message: str,
        session_id: int,
        timestamp: float,
        cooldown_seconds: Optional[float] = None,
    ) -> Optional[AlertData]:
        previous = self._last_fired.get(category)
        cooldown = cooldown_seconds if cooldown_seconds is not None else self.cooldown_seconds
        if previous is not None and timestamp - previous < cooldown:
            return None
        self._last_fired[category] = timestamp
        return AlertData(
            alert_type=category,
            severity=severity,
            message=message,
            session_id=session_id,
        )

    def reset(self) -> None:
        self._last_fired.clear()
