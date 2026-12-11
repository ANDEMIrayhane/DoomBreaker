"""Moteur spécialisé de détection visuelle de drones.

Le moteur enrichit le contrat ``Detector`` existant sans modifier l'acquisition,
le tracking ou la journalisation. Il ne neutralise ni ne commande aucun aéronef.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from .events import Detection

ASSESSMENT_CONFIRMED = "confirmed"
ASSESSMENT_UNCERTAIN = "uncertain"
ASSESSMENT_POTENTIAL_FALSE_POSITIVE = "potential_false_positive"


@dataclass(frozen=True)
class DroneDetectionConfig:
    """Règles d'interprétation explicites, sans prétendre à une certitude terrain."""

    drone_labels: tuple[str, ...] = ("drone", "uav")
    confirmed_threshold: float = 0.70
    uncertain_threshold: float = 0.35

    def __post_init__(self) -> None:
        if not 0.0 <= self.uncertain_threshold <= self.confirmed_threshold <= 1.0:
            raise ValueError(
                "Les seuils doivent respecter 0 <= uncertain_threshold "
                "<= confirmed_threshold <= 1"
            )
        if not self.drone_labels:
            raise ValueError("drone_labels ne peut pas être vide")


class DroneDetectionEngine:
    """Adaptateur ``detect(frame)`` compatible avec ``VisionPipeline``.

    Les sorties du détecteur sont conservées. Chaque détection reçoit seulement
    une étiquette d'assessment explicite basée sur la classe et le score du
    modèle. Cette étiquette est un statut opérationnel, pas une validation
    de reconnaissance sur le terrain.
    """

    def __init__(self, detector: Any, config: DroneDetectionConfig | None = None) -> None:
        self.detector = detector
        self.config = config or DroneDetectionConfig()

    @property
    def class_names(self) -> tuple[str, ...]:
        return tuple(getattr(self.detector, "class_names", ()))

    def detect(self, frame: Any) -> tuple[Detection, ...]:
        detections = tuple(self.detector.detect(frame))
        return tuple(replace(item, assessment=self.assess(item)) for item in detections)

    def assess(self, detection: Detection) -> str:
        label = detection.label.strip().lower()
        labels = {item.strip().lower() for item in self.config.drone_labels}
        if label not in labels:
            return ASSESSMENT_POTENTIAL_FALSE_POSITIVE
        if detection.confidence >= self.config.confirmed_threshold:
            return ASSESSMENT_CONFIRMED
        if detection.confidence >= self.config.uncertain_threshold:
            return ASSESSMENT_UNCERTAIN
        return ASSESSMENT_POTENTIAL_FALSE_POSITIVE


__all__ = [
    "ASSESSMENT_CONFIRMED",
    "ASSESSMENT_POTENTIAL_FALSE_POSITIVE",
    "ASSESSMENT_UNCERTAIN",
    "DroneDetectionConfig",
    "DroneDetectionEngine",
]
