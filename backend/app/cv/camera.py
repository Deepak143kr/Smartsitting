from __future__ import annotations

import logging
import time
from typing import Optional, Tuple

import cv2
import numpy as np

from app.config import settings

logger = logging.getLogger(__name__)


class CameraManager:
    """Manages OpenCV webcam capture with FPS tracking and error handling."""

    def __init__(self, camera_index: int = 0) -> None:
        self.camera_index = camera_index
        self._cap: Optional[cv2.VideoCapture] = None
        self._is_running = False

        # FPS tracking
        self._fps_frame_count = 0
        self._fps_start_time: float = 0.0
        self._current_fps: float = 0.0

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self) -> bool:
        """Open the webcam. Returns True on success."""
        if self._is_running and self._cap is not None and self._cap.isOpened():
            return True

        self._cap = cv2.VideoCapture(self.camera_index)
        if not self._cap.isOpened():
            logger.error("Failed to open camera at index %d", self.camera_index)
            self._cap = None
            self._is_running = False
            return False

        # Configure capture properties
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, settings.FRAME_WIDTH)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, settings.FRAME_HEIGHT)
        self._cap.set(cv2.CAP_PROP_FPS, settings.TARGET_FPS)

        self._is_running = True
        self._fps_frame_count = 0
        self._fps_start_time = time.time()
        logger.info("Camera %d opened successfully", self.camera_index)
        return True

    def stop(self) -> None:
        """Release the webcam."""
        self._is_running = False
        if self._cap is not None:
            self._cap.release()
            self._cap = None
        logger.info("Camera %d released", self.camera_index)

    # ------------------------------------------------------------------
    # Frame acquisition
    # ------------------------------------------------------------------

    def get_frame(self) -> Optional[np.ndarray]:
        """
        Capture and return a BGR frame resized to the configured resolution.
        Returns None if the camera is unavailable or the read fails.
        """
        if not self._is_running or self._cap is None:
            logger.warning("get_frame called but camera is not running")
            return None

        ret, frame = self._cap.read()
        if not ret or frame is None:
            logger.warning("Failed to read frame from camera %d", self.camera_index)
            return None

        # Resize if necessary
        h, w = frame.shape[:2]
        if w != settings.FRAME_WIDTH or h != settings.FRAME_HEIGHT:
            frame = cv2.resize(
                frame,
                (settings.FRAME_WIDTH, settings.FRAME_HEIGHT),
                interpolation=cv2.INTER_LINEAR,
            )

        # Update FPS counter
        self._fps_frame_count += 1
        elapsed = time.time() - self._fps_start_time
        if elapsed >= 1.0:
            self._current_fps = self._fps_frame_count / elapsed
            self._fps_frame_count = 0
            self._fps_start_time = time.time()

        return frame

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def is_running(self) -> bool:
        return self._is_running

    @property
    def fps(self) -> float:
        return self._current_fps

    @property
    def resolution(self) -> Tuple[int, int]:
        return (settings.FRAME_WIDTH, settings.FRAME_HEIGHT)

    def __enter__(self) -> "CameraManager":
        self.start()
        return self

    def __exit__(self, *args) -> None:
        self.stop()
