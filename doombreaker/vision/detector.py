"""Détection d'objets par un modèle YOLO chargé uniquement depuis le disque local.

Le modèle doit déjà être présent dans ``model/weights/`` : aucun nom de modèle
n'est transmis à Ultralytics, ce qui évite tout téléchargement automatique.
Le libellé retourné est la classe brute du modèle ; il ne désigne jamais une
cible et ne déclenche aucune action.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .events import BBox, Detection, utc_now

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL_PATH = PACKAGE_ROOT / "model" / "weights" / "yolov8n.pt"


class DetectorError(RuntimeError):
    """Erreur de configuration ou d'inférence du détecteur."""


class Detector:
    """Enveloppe Ultralytics YOLO pour produire des :class:`Detection`.

    Args:
        model_path: chemin local vers un fichier de poids YOLO (``.pt``).
        confidence: seuil de confiance minimal (0 à 1).
        iou: seuil IoU de suppression non maximale (0 à 1).
        device: périphérique d'inférence (``cpu`` par défaut).
        max_detections: nombre maximal de détections par image.
    """

    def __init__(
        self,
        model_path: str | Path = DEFAULT_MODEL_PATH,
        confidence: float = 0.5,
        iou: float = 0.45,
        device: str = "cpu",
        max_detections: int = 100,
    ) -> None:
        path = Path(model_path).expanduser()
        if not path.is_file():
            raise FileNotFoundError(
                f"Modèle YOLO introuvable : {path}. "
                "Placez un fichier de poids local dans doombreaker/model/weights/ "
                "(aucun téléchargement automatique n'est effectué)."
            )
        if not 0.0 <= confidence <= 1.0:
            raise ValueError("confidence doit être comprise entre 0 et 1")
        if not 0.0 <= iou <= 1.0:
            raise ValueError("iou doit être comprise entre 0 et 1")

        try:
            from ultralytics import YOLO
        except ImportError as exc:  # pragma: no cover - dépend de l'environnement
            raise DetectorError(
                "Ultralytics est requis pour la détection : pip install ultralytics"
            ) from exc

        self.model_path = path
        self.confidence = float(confidence)
        self.iou = float(iou)
        self.device = device
        self.max_detections = int(max_detections)
        self._model = YOLO(str(path))

    @property
    def class_names(self) -> tuple[str, ...]:
        """Retourne les noms de classes exposés par le modèle chargé."""
        names = getattr(self._model, "names", {}) or {}
        if isinstance(names, dict):
            return tuple(str(names[index]) for index in sorted(names))
        return tuple(str(name) for name in names)

    def detect(self, frame: Any) -> list[Detection]:
        """Détecte les objets d'une image et retourne une liste de détections."""
        timestamp = utc_now()
        results = self._model.predict(
            source=frame,
            conf=self.confidence,
            iou=self.iou,
            device=self.device,
            max_det=self.max_detections,
            verbose=False,
        )
        detections: list[Detection] = []
        for result in results:
            names = getattr(result, "names", {}) or {}
            boxes = getattr(result, "boxes", None)
            if boxes is None:
                continue
            for box in boxes:
                coordinates = box.xyxy[0].tolist()
                confidence = float(box.conf[0])
                class_id = int(box.cls[0])
                bbox: BBox = tuple(float(value) for value in coordinates)  # type: ignore[assignment]
                detections.append(
                    Detection(
                        label=str(names.get(class_id, f"classe_{class_id}")),
                        confidence=confidence,
                        bbox=bbox,
                        timestamp=timestamp,
                    )
                )
        return detections


__all__ = ["DEFAULT_MODEL_PATH", "Detector", "DetectorError"]
