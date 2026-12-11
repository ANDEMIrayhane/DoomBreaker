"""Services applicatifs indépendants de l'interface Qt."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from ..model.profiles import ModelProfile, load_model_profile
from ..vision.detector import Detector
from ..vision.drone_engine import DroneDetectionConfig, DroneDetectionEngine
from ..vision.events import Detection
from ..vision.pipeline import PipelineError, annotate_frame


@dataclass(frozen=True)
class ModelInfo:
    """Métadonnées locales visibles dans Model Laboratory."""

    path: Path
    size_bytes: int
    modified_at: datetime
    suffix: str
    profile: ModelProfile | None = None

    @property
    def name(self) -> str:
        return self.path.name


class ModelService:
    """Catalogue local et cache de détecteurs ; aucun téléchargement."""

    def __init__(self, roots: list[Path] | None = None) -> None:
        self.roots = roots or []
        self._detectors: dict[tuple[str, float, float, str], Detector] = {}

    def list_models(self) -> list[ModelInfo]:
        found: dict[str, ModelInfo] = {}
        for root in self.roots:
            if not root.is_dir():
                continue
            for path in root.rglob("*"):
                if path.is_file() and path.suffix.lower() in {".pt", ".onnx", ".engine"}:
                    stat = path.stat()
                    found[str(path)] = ModelInfo(
                        path=path,
                        size_bytes=stat.st_size,
                    modified_at=datetime.fromtimestamp(stat.st_mtime),
                    suffix=path.suffix.lower(),
                    profile=load_model_profile(path),
                )
        return sorted(found.values(), key=lambda item: item.name.lower())

    def detector(self, path: Path, confidence: float, iou: float, device: str) -> Detector:
        key = (str(path.resolve()), float(confidence), float(iou), device)
        if key not in self._detectors:
            self._detectors[key] = Detector(
                model_path=path,
                confidence=confidence,
                iou=iou,
                device=device,
            )
        return self._detectors[key]

    def clear_cache(self) -> None:
        self._detectors.clear()

    def engine(
        self, path: Path, confidence: float, iou: float, device: str
    ) -> DroneDetectionEngine:
        """Construit l'adaptateur spécialisé à partir d'un poids local."""
        detector = self.detector(path, confidence, iou, device)
        profile = load_model_profile(path)
        config = DroneDetectionConfig(
            drone_labels=profile.target_labels if profile else ("drone", "uav"),
        )
        return DroneDetectionEngine(detector, config)


class ImageAnalysisService:
    """Analyse une image unique avec un détecteur déjà chargé ou fourni."""

    def analyze(self, image: Any, detector: Any) -> tuple[Any, tuple[Detection, ...]]:
        detections = tuple(detector.detect(image))
        return annotate_frame(image, detections), detections


class FaceProcessingService:
    """Détection et floutage ponctuels, sans identification biométrique."""

    def __init__(self) -> None:
        self.enabled = True
        self._classifier: Any | None = None

    def _load_classifier(self) -> Any:
        if self._classifier is None:
            try:
                import cv2
            except ImportError as exc:  # pragma: no cover
                raise PipelineError("OpenCV est requis pour le traitement facial") from exc
            path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
            classifier = cv2.CascadeClassifier(str(path))
            if classifier.empty():
                raise PipelineError(f"Classifieur facial introuvable : {path}")
            self._classifier = classifier
        return self._classifier

    def process(
        self, image: Any, anonymize: bool = True
    ) -> tuple[Any, int, tuple[tuple[int, int, int, int], ...]]:
        if image is None:
            raise ValueError("image absente")
        import cv2

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        boxes = self._load_classifier().detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5)
        normalized = tuple(tuple(int(value) for value in box) for box in boxes)
        output = image.copy()
        for x, y, width, height in normalized:
            roi = output[y : y + height, x : x + width]
            if anonymize:
                output[y : y + height, x : x + width] = cv2.GaussianBlur(roi, (31, 31), 0)
            cv2.rectangle(output, (x, y), (x + width, y + height), (0, 220, 120), 2)
        return output, len(normalized), normalized


class DatasetService:
    """Import local d'images ; aucune collecte ni téléchargement automatique."""

    SUPPORTED = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def import_image(self, source: Path) -> Path:
        if source.suffix.lower() not in self.SUPPORTED:
            raise ValueError("format d'image non supporté")
        destination = self.root / source.name
        if destination.exists():
            destination = self.root / (
                f"{source.stem}_{source.stat().st_size}{source.suffix.lower()}"
            )
        shutil.copy2(source, destination)
        return destination

    def list_images(self) -> list[Path]:
        return sorted(
            (
                path
                for path in self.root.iterdir()
                if path.is_file() and path.suffix.lower() in self.SUPPORTED
            ),
            key=lambda path: path.name.lower(),
        )


__all__ = [
    "DatasetService",
    "FaceProcessingService",
    "ImageAnalysisService",
    "ModelInfo",
    "ModelService",
]
