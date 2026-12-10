"""Interfaces minimales entre acquisition, IA, stockage et interface.

Ces contrats ne dépendent ni d'OpenCV ni d'Ultralytics. Les adaptateurs
concrets peuvent donc être testés séparément et l'interface desktop ne dépend
pas directement d'un backend matériel.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Iterable, Mapping, Protocol, Sequence

from ..vision.events import Detection


class SourceState(str, Enum):
    """États observables du cycle de vie d'une source vidéo."""

    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    RUNNING = "running"
    DEGRADED = "degraded"
    STOPPED = "stopped"


@dataclass(frozen=True)
class SourceStatus:
    """État courant d'une source, affichable par le Control Center."""

    state: SourceState
    name: str
    message: str = ""
    frames_read: int = 0
    failures: int = 0
    updated_at: datetime | None = None


@dataclass(frozen=True)
class FramePacket:
    """Frame opaque pour éviter de coupler les contrats à OpenCV."""

    frame: Any
    source: str
    index: int
    captured_at: datetime


class VideoSource(Protocol):
    """Source webcam, fichier ou flux réseau implémentée par un adaptateur."""

    @property
    def status(self) -> SourceStatus: ...

    def open(self) -> bool: ...

    def read(self) -> FramePacket | None: ...

    def close(self) -> None: ...


class DetectionBackend(Protocol):
    """Backend de détection interchangeable, YOLO ou ONNX par exemple."""

    def detect(self, frame: Any) -> Sequence[Detection]: ...


class FaceProcessor(Protocol):
    """Traitement facial anonymisant, sans identification par défaut."""

    enabled: bool

    def process(self, frame: Any) -> Any: ...


class ModelRegistry(Protocol):
    """Accès abstrait au registre local des modèles."""

    def list_models(self) -> Iterable[Mapping[str, Any]]: ...

    def activate(self, model_id: str) -> None: ...

    def register(self, *, name: str, version: str, path: Path, metadata: Mapping[str, Any]) -> str: ...
