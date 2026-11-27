"""Capture de flux local : webcam OpenCV ou fichier vidéo.

Uniquement des sources locales : aucune URL réseau n'est acceptée. Si le flux
caméra tombe, une reconnexion automatique est tentée avant d'abandonner.
"""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

# OpenCV est importé paresseusement : les autres modules restent utilisables
# (et testables) sans périphérique vidéo ni dépendance graphique.


class CameraError(RuntimeError):
    """Erreur de capture vidéo locale."""


def _opencv() -> Any:
    try:
        import cv2
    except ImportError as exc:  # pragma: no cover - dépend de l'environnement
        raise CameraError("OpenCV est requis : pip install opencv-python") from exc
    return cv2


class _CaptureSource:
    """Interface commune aux sources vidéo locales."""

    def __init__(self) -> None:
        self._capture: Any | None = None

    def _make_capture(self) -> Any:
        raise NotImplementedError

    def open(self) -> bool:
        capture = self._make_capture()
        if capture is not None and bool(capture.isOpened()):
            self._capture = capture
            return True
        if capture is not None:
            capture.release()
        return False

    @property
    def is_opened(self) -> bool:
        return self._capture is not None and bool(self._capture.isOpened())

    def read(self) -> Any | None:
        """Retourne une image, ou ``None`` si le flux est indisponible/terminé."""
        if not self.is_opened:
            return None
        ok, frame = self._capture.read()  # type: ignore[union-attr]
        if ok and frame is not None:
            return frame
        return None

    def release(self) -> None:
        if self._capture is not None:
            self._capture.release()
            self._capture = None

    def __enter__(self) -> _CaptureSource:
        self.open()
        return self

    def __exit__(self, *_exc: object) -> None:
        self.release()


class Camera(_CaptureSource):
    """Webcam locale avec reconnexion automatique.

    Args:
        index: index du périphérique (0 par défaut).
        width, height, fps: résolution et cadence demandées.
        reconnect_delay: pause entre deux tentatives de reconnexion, en secondes.
        max_reconnect_attempts: nombre de tentatives après une perte de flux.
        backend: identifiant de backend OpenCV (facultatif).
    """

    def __init__(
        self,
        index: int = 0,
        width: int = 640,
        height: int = 480,
        fps: int = 30,
        reconnect_delay: float = 0.5,
        max_reconnect_attempts: int = 5,
        backend: int | None = None,
    ) -> None:
        super().__init__()
        self.index = int(index)
        self.width = int(width)
        self.height = int(height)
        self.fps = int(fps)
        self.reconnect_delay = float(reconnect_delay)
        self.max_reconnect_attempts = max(0, int(max_reconnect_attempts))
        self.backend = backend
        self.reconnections = 0

    def _make_capture(self) -> Any:
        cv2 = _opencv()
        if self.backend is None:
            return cv2.VideoCapture(self.index)
        return cv2.VideoCapture(self.index, self.backend)

    def open(self) -> bool:
        opened = super().open()
        if opened and self._capture is not None:
            cv2 = _opencv()
            self._capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            self._capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            self._capture.set(cv2.CAP_PROP_FPS, self.fps)
        return opened

    def read(self) -> Any | None:
        """Lit une image et tente de rouvrir la caméra si le flux est coupé."""
        attempts = self.max_reconnect_attempts
        for attempt in range(attempts + 1):
            if not self.is_opened and not self.open():
                if attempt < attempts:
                    time.sleep(self.reconnect_delay)
                continue
            frame = super().read()
            if frame is not None:
                return frame
            self.release()
            self.reconnections += 1
            if attempt < attempts:
                time.sleep(self.reconnect_delay)
        return None


class VideoFileSource(_CaptureSource):
    """Fichier vidéo local, utile pour tester sans caméra."""

    def __init__(self, path: str | Path) -> None:
        super().__init__()
        self.path = Path(path)
        if not self.path.is_file():
            raise FileNotFoundError(f"Fichier vidéo introuvable : {self.path}")

    def _make_capture(self) -> Any:
        return _opencv().VideoCapture(str(self.path))


def create_source(
    source: str | int,
    width: int = 640,
    height: int = 480,
    fps: int = 30,
    reconnect_delay: float = 0.5,
    max_reconnect_attempts: int = 5,
) -> _CaptureSource:
    """Construit une source locale depuis un index de webcam ou un chemin de fichier."""
    raw = str(source).strip()
    if re.fullmatch(r"-?\d+", raw):
        return Camera(
            index=int(raw),
            width=width,
            height=height,
            fps=fps,
            reconnect_delay=reconnect_delay,
            max_reconnect_attempts=max_reconnect_attempts,
        )
    return VideoFileSource(raw)


__all__ = ["Camera", "CameraError", "VideoFileSource", "create_source"]
