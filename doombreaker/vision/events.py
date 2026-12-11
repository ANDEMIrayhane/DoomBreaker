"""Événements structurés et journal JSONL local.

Aucun réseau n'est utilisé : les événements sont uniquement écrits dans un
fichier sur la machine qui exécute le module.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from uuid import uuid4

BBox = tuple[float, float, float, float]

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EVENT_LOG_PATH = PROJECT_ROOT / "logs" / "events.jsonl"


def utc_now() -> datetime:
    """Retourne l'heure courante en UTC, consciente du fuseau."""
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class Detection:
    """Une détection brute, éventuellement enrichie d'un identifiant de suivi.

    ``label`` est le libellé brut fourni par le modèle (ex. ``"person"``).
    Il ne désigne jamais une cible : aucun traitement offensif n'est prévu.
    """

    label: str
    confidence: float
    bbox: BBox
    timestamp: datetime = field(default_factory=utc_now)
    track_id: int | None = None
    assessment: str | None = None

    def __post_init__(self) -> None:
        if len(self.bbox) != 4:
            raise ValueError("bbox doit contenir 4 valeurs (x1, y1, x2, y2)")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence doit être comprise entre 0 et 1")

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "confidence": self.confidence,
            "bbox": list(self.bbox),
            "timestamp": self.timestamp.isoformat(),
            "track_id": self.track_id,
            "assessment": self.assessment,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Detection:
        return cls(
            label=str(data["label"]),
            confidence=float(data["confidence"]),
            bbox=tuple(float(v) for v in data["bbox"]),  # type: ignore[arg-type]
            timestamp=datetime.fromisoformat(str(data["timestamp"])),
            track_id=data.get("track_id"),
            assessment=data.get("assessment"),
        )

    def with_track_id(self, track_id: int) -> Detection:
        """Retourne une copie de la détection avec un identifiant de suivi."""
        return replace(self, track_id=track_id)


@dataclass(frozen=True)
class Event:
    """Un instant de traitement : zéro, une ou plusieurs détections."""

    detections: tuple[Detection, ...]
    source: str
    frame: int = 0
    id: str = field(default_factory=lambda: uuid4().hex)
    timestamp: datetime = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat(),
            "source": self.source,
            "frame": self.frame,
            "detections": [detection.to_dict() for detection in self.detections],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Event:
        return cls(
            id=str(data["id"]),
            timestamp=datetime.fromisoformat(str(data["timestamp"])),
            source=str(data["source"]),
            frame=int(data.get("frame", 0)),
            detections=tuple(Detection.from_dict(item) for item in data.get("detections", [])),
        )

    def to_json(self) -> str:
        """Sérialise l'événement en une seule ligne JSON."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, raw: str) -> Event:
        """Désérialise un événement depuis une ligne JSON."""
        return cls.from_dict(json.loads(raw))


class EventLog:
    """Journal local d'événements, au format JSONL (une ligne par événement)."""

    def __init__(self, path: str | Path = DEFAULT_EVENT_LOG_PATH) -> None:
        self.path = Path(path)

    def append(self, event: Event) -> None:
        """Ajoute un événement au journal, en créant le dossier si besoin."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(event.to_json() + "\n")

    def read(self) -> list[Event]:
        """Lit tous les événements du journal ; retourne une liste vide s'il n'existe pas."""
        if not self.path.exists():
            return []
        with self.path.open("r", encoding="utf-8") as handle:
            return [Event.from_json(line) for line in handle if line.strip()]

    def __enter__(self) -> EventLog:
        return self

    def __exit__(self, *_exc: object) -> None:
        return None


def to_events(detections: Iterable[Detection], source: str, frame: int = 0) -> Event:
    """Convenience : construit un événement à partir d'une collection de détections."""
    return Event(detections=tuple(detections), source=source, frame=frame)
