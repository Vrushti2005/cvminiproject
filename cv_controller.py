"""
cv_controller.py - Webcam pose controls for Dash Runner.

Requires:
    pip install opencv-python mediapipe
"""

from __future__ import annotations

import time
import os
import urllib.request
from dataclasses import dataclass
from typing import Optional

try:
    import cv2
    import mediapipe as mp
except Exception as exc:  # pragma: no cover - runtime dependency
    cv2 = None
    mp = None
    _IMPORT_ERROR = exc
else:
    _IMPORT_ERROR = None


@dataclass
class VisionConfig:
    cam_index: int = 0
    frame_width: int = 640
    frame_height: int = 480
    left_threshold: float = 0.40
    right_threshold: float = 0.60
    jump_threshold: float = 0.08
    duck_threshold: float = 0.08
    jump_cooldown_s: float = 0.6


class VisionController:
    def __init__(self, config: Optional[VisionConfig] = None):
        if _IMPORT_ERROR is not None:
            raise ImportError("opencv-python and mediapipe are required") from _IMPORT_ERROR

        self.config = config or VisionConfig()
        self.cap = cv2.VideoCapture(self.config.cam_index, cv2.CAP_AVFOUNDATION)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.config.frame_width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.config.frame_height)

        self.use_tasks = not hasattr(mp, "solutions")
        self.pose = None
        self.landmarker = None
        if not self.use_tasks:
            self.mp_pose = mp.solutions.pose
            self.pose = self.mp_pose.Pose(
                static_image_mode=False,
                model_complexity=1,
                enable_segmentation=False,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5,
            )
        else:
            from mediapipe.tasks.python import BaseOptions
            from mediapipe.tasks.python import vision

            model_path = self._ensure_model()
            options = vision.PoseLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=model_path),
                running_mode=vision.RunningMode.VIDEO,
                min_pose_detection_confidence=0.5,
                min_pose_presence_confidence=0.5,
                min_tracking_confidence=0.5,
            )
            self.landmarker = vision.PoseLandmarker.create_from_options(options)

        self.baseline_y: Optional[float] = None
        self.last_jump_time = 0.0
        self.last_frame = None
        self.last_actions: Optional[dict[str, Optional[bool]]] = None
        self.last_status = "init"
        self.last_center_x: Optional[float] = None
        self.last_center_y: Optional[float] = None

    def close(self):
        if self.cap is not None:
            self.cap.release()
        if self.pose is not None:
            self.pose.close()
        if self.landmarker is not None:
            self.landmarker.close()
        self.last_frame = None
        self.last_actions = None
        self.last_status = "closed"

    def _ensure_model(self) -> str:
        model_url = (
            "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
            "pose_landmarker_full/float16/1/pose_landmarker_full.task"
        )
        base_dir = os.path.dirname(os.path.abspath(__file__))
        model_dir = os.path.join(base_dir, "models")
        os.makedirs(model_dir, exist_ok=True)
        model_path = os.path.join(model_dir, "pose_landmarker_full.task")
        if not os.path.exists(model_path):
            self.last_status = "download_model"
            urllib.request.urlretrieve(model_url, model_path)
        return model_path

    def get_actions(self) -> Optional[dict[str, Optional[bool]]]:
        if self.cap is None:
            self.last_status = "no_camera"
            return None

        ok, frame = self.cap.read()
        if not ok or frame is None:
            self.last_status = "no_frame"
            return None

        frame = cv2.flip(frame, 1)
        self.last_frame = frame
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        if self.use_tasks:
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            ts_ms = int(time.time() * 1000)
            result = self.landmarker.detect_for_video(mp_image, ts_ms)
            landmarks = result.pose_landmarks[0] if result.pose_landmarks else None
        else:
            result = self.pose.process(rgb)
            landmarks = result.pose_landmarks.landmark if result.pose_landmarks else None

        if not landmarks:
            self.last_status = "no_pose"
            self.last_actions = None
            return None

        def _point(idx: int) -> Optional[tuple[float, float]]:
            if idx < 0 or idx >= len(landmarks):
                return None
            pt = landmarks[idx]
            if getattr(pt, "visibility", 1.0) < 0.4:
                return None
            return pt.x, pt.y

        # Prefer hips, fallback to shoulders
        left_hip = _point(23)
        right_hip = _point(24)
        left_shoulder = _point(11)
        right_shoulder = _point(12)

        xs = [p[0] for p in (left_hip, right_hip, left_shoulder, right_shoulder) if p]
        ys = [p[1] for p in (left_hip, right_hip) if p]

        if not xs or not ys:
            return None

        center_x = sum(xs) / len(xs)
        center_y = sum(ys) / len(ys)
        self.last_center_x = center_x
        self.last_center_y = center_y

        if self.baseline_y is None:
            self.baseline_y = center_y
        else:
            # Slow baseline drift to adapt to posture changes
            self.baseline_y = 0.98 * self.baseline_y + 0.02 * center_y

        lane = None
        if center_x < self.config.left_threshold:
            lane = 0
        elif center_x > self.config.right_threshold:
            lane = 2
        else:
            lane = 1

        now = time.time()
        jump = False
        if self.baseline_y - center_y > self.config.jump_threshold:
            if now - self.last_jump_time > self.config.jump_cooldown_s:
                jump = True
                self.last_jump_time = now

        duck = None
        if center_y - self.baseline_y > self.config.duck_threshold:
            duck = True
        else:
            duck = False

        actions = {
            "lane": lane,
            "jump": jump,
            "duck": duck,
        }
        self.last_actions = actions
        self.last_status = "ok"
        return actions

    def get_debug_state(self) -> dict[str, Optional[float]]:
        actions = self.last_actions or {}
        return {
            "status": self.last_status,
            "lane": actions.get("lane"),
            "jump": actions.get("jump"),
            "duck": actions.get("duck"),
            "center_x": self.last_center_x,
            "center_y": self.last_center_y,
            "baseline_y": self.baseline_y,
        }
