"""Pipeline d'intégration acquisition, détection, suivi et journalisation.

Le détecteur est injecté une seule fois dans ``VisionPipeline`` : le modèle
n'est donc jamais rechargé pendant la séquence. Les dépendances graphiques et
matérielles restent optionnelles grâce aux callbacks d'annotation et d'affichage.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Sequence

from .camera import _CaptureSource
from .events import Detection, Event, EventLog, utc_now
from .tracker import SimpleTracker

Annotator = Callable[[Any, Sequence[Detection]], Any]
FrameCallback = Callable[["ProcessedFrame"], bool | None]
MIN_MEASURABLE_DURATION_SECONDS = 1e-9


class PipelineError(RuntimeError):
    """Erreur d'orchestration du pipeline."""


@dataclass
class PipelineStats:
    """Compteurs et mesures cumulées de la séquence traitée."""

    frames_read: int = 0
    frames_processed: int = 0
    invalid_frames: int = 0
    detector_errors: int = 0
    events_written: int = 0
    total_processing_seconds: float = 0.0
    started_at: datetime | None = None
    finished_at: datetime | None = None
    monotonic_started: float | None = None
    monotonic_finished: float | None = None

    @property
    def elapsed_seconds(self) -> float:
        if self.monotonic_started is None:
            return 0.0
        end = self.monotonic_finished
        if end is None:
            return max(0.0, time.perf_counter() - self.monotonic_started)
        return max(0.0, end - self.monotonic_started)

    @property
    def fps(self) -> float:
        elapsed = self.elapsed_seconds
        if elapsed < MIN_MEASURABLE_DURATION_SECONDS:
            return 0.0
        return self.frames_processed / elapsed

    @property
    def average_latency_ms(self) -> float:
        if self.frames_processed == 0:
            return 0.0
        return self.total_processing_seconds * 1000.0 / self.frames_processed


@dataclass(frozen=True)
class ProcessedFrame:
    """Résultat normalisé d'une image traitée."""

    frame: Any
    frame_index: int
    source: str
    detections: tuple[Detection, ...]
    event: Event
    latency_ms: float
    detector_error: str | None = None


@dataclass
class VisionPipeline:
    """Orchestre une source et des composants injectés.

    ``detector`` doit exposer ``detect(frame)``. Le modèle est ainsi construit
    avant l'appel à ``run`` et reste en mémoire pendant toute la séquence.
    """

    detector: Any
    tracker: SimpleTracker = field(default_factory=SimpleTracker)
    event_log: EventLog | None = None
    annotator: Annotator | None = None
    continue_on_detector_error: bool = True
    stats: PipelineStats = field(default_factory=PipelineStats)

    def process_frame(self, frame: Any, frame_index: int, source: str) -> ProcessedFrame | None:
        """Traite une image et retourne un résultat normalisé.

        Les images ``None`` ou vides sont ignorées. Une erreur du détecteur est
        comptée et, par défaut, produit un événement vide afin de conserver la
        continuité du journal.
        """
        self.stats.frames_read += 1
        if self._is_invalid_frame(frame):
            self.stats.invalid_frames += 1
            return None

        started = time.perf_counter()
        detector_error: str | None = None
        try:
            detections = tuple(self.detector.detect(frame))
        except Exception as exc:
            self.stats.detector_errors += 1
            detector_error = f"{type(exc).__name__}: {exc}"
            if not self.continue_on_detector_error:
                raise PipelineError("Erreur du détecteur") from exc
            detections = ()

        tracked = tuple(self.tracker.update(detections))
        event = Event(detections=tracked, source=source, frame=frame_index)
        if self.event_log is not None:
            self.event_log.append(event)
            self.stats.events_written += 1

        elapsed = max(0.0, time.perf_counter() - started)
        self.stats.frames_processed += 1
        self.stats.total_processing_seconds += elapsed
        output_frame = self.annotator(frame, tracked) if self.annotator else frame
        return ProcessedFrame(
            frame=output_frame,
            frame_index=frame_index,
            source=source,
            detections=tracked,
            event=event,
            latency_ms=elapsed * 1000.0,
            detector_error=detector_error,
        )

    def run(
        self,
        source: _CaptureSource,
        *,
        source_name: str,
        max_frames: int | None = None,
        max_empty_reads: int = 3,
        on_frame: FrameCallback | None = None,
    ) -> PipelineStats:
        """Traite une source jusqu'à sa fin, une limite ou un arrêt callback."""
        if max_frames is not None and max_frames < 0:
            raise ValueError("max_frames doit être positif ou nul")
        if max_empty_reads <= 0:
            raise ValueError("max_empty_reads doit être strictement positif")

        self.stats = PipelineStats(
            started_at=utc_now(),
            monotonic_started=time.perf_counter(),
        )
        frame_index = 0
        empty_reads = 0
        try:
            with source:
                while max_frames is None or frame_index < max_frames:
                    frame = source.read()
                    if frame is None:
                        empty_reads += 1
                        if empty_reads >= max_empty_reads:
                            break
                        continue
                    empty_reads = 0
                    result = self.process_frame(frame, frame_index, source_name)
                    frame_index += 1
                    if result is None:
                        continue
                    if on_frame is not None and on_frame(result) is False:
                        break
        finally:
            self.stats.finished_at = utc_now()
            self.stats.monotonic_finished = time.perf_counter()
        return self.stats

    @staticmethod
    def _is_invalid_frame(frame: Any) -> bool:
        if frame is None:
            return True
        size = getattr(frame, "size", None)
        if size is not None:
            try:
                return int(size) == 0
            except (TypeError, ValueError):
                return False
        if isinstance(frame, (bytes, bytearray, memoryview)):
            return len(frame) == 0
        return False


def annotate_frame(frame: Any, detections: Sequence[Detection]) -> Any:
    """Dessine les boîtes et scores avec OpenCV, sans modifier le détecteur."""
    try:
        import cv2
    except ImportError as exc:  # pragma: no cover - dépend de l'environnement
        raise PipelineError("OpenCV est requis pour annoter une image") from exc

    if frame is None:
        raise ValueError("Impossible d'annoter une image absente")
    for detection in detections:
        x1, y1, x2, y2 = (int(round(value)) for value in detection.bbox)
        label = f"{detection.label} {detection.confidence:.2f}"
        if detection.track_id is not None:
            label += f" #{detection.track_id}"
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 220, 120), 2)
        cv2.putText(frame, label, (x1, max(18, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 220, 120), 1, cv2.LINE_AA)
    return frame


__all__ = [
    "PipelineError",
    "PipelineStats",
    "ProcessedFrame",
    "VisionPipeline",
    "annotate_frame",
]
