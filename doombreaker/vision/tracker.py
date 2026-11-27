"""Suivi d'objets simple, de type SORT, sans dépendance externe.

Les pistes sont associées aux détections par intersection sur union (IoU) et
reçoivent un identifiant stable. Aucun réseau n'est utilisé.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .events import BBox, Detection


def iou(first: BBox, second: BBox) -> float:
    """Calcule l'intersection sur union de deux boîtes (x1, y1, x2, y2)."""
    ax1, ay1, ax2, ay2 = first
    bx1, by1, bx2, by2 = second
    overlap_x = max(0.0, min(ax2, bx2) - max(ax1, bx1))
    overlap_y = max(0.0, min(ay2, by2) - max(ay1, by1))
    intersection = overlap_x * overlap_y
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - intersection
    return intersection / union if union > 0 else 0.0


def _center(bbox: BBox) -> tuple[float, float]:
    x1, y1, x2, y2 = bbox
    return (x1 + x2) / 2.0, (y1 + y2) / 2.0


@dataclass
class _Track:
    track_id: int
    label: str
    bbox: BBox
    velocity: tuple[float, float] = (0.0, 0.0)
    misses: int = 0


class SimpleTracker:
    """Associe les détections courantes aux pistes actives par IoU.

    Args:
        iou_threshold: IoU minimale pour accepter une association.
        max_age: nombre d'images sans correspondance avant suppression d'une piste.
        velocity_gain: facteur appliqué à la vitesse estimée entre deux images.
    """

    def __init__(
        self,
        iou_threshold: float = 0.3,
        max_age: int = 5,
        velocity_gain: float = 1.0,
    ) -> None:
        if not 0.0 <= iou_threshold <= 1.0:
            raise ValueError("iou_threshold doit être comprise entre 0 et 1")
        if max_age < 0:
            raise ValueError("max_age doit être positif ou nul")
        self.iou_threshold = iou_threshold
        self.max_age = max_age
        self.velocity_gain = velocity_gain
        self._tracks: list[_Track] = []
        self._next_id = 1

    @property
    def active_tracks(self) -> int:
        """Nombre de pistes actuellement conservées."""
        return len(self._tracks)

    def _predicted_bbox(self, track: _Track) -> BBox:
        cx, cy = _center(track.bbox)
        x1, y1, x2, y2 = track.bbox
        width, height = x2 - x1, y2 - y1
        px = cx + track.velocity[0]
        py = cy + track.velocity[1]
        return (px - width / 2.0, py - height / 2.0, px + width / 2.0, py + height / 2.0)

    def _update_track(self, track: _Track, detection: Detection, predicted: BBox) -> None:
        px, py = _center(predicted)
        cx, cy = _center(detection.bbox)
        track.velocity = (
            (cx - px) * self.velocity_gain,
            (cy - py) * self.velocity_gain,
        )
        track.bbox = detection.bbox
        track.misses = 0

    def update(self, detections: Iterable[Detection]) -> list[Detection]:
        """Met à jour les pistes et retourne les détections avec leur ``track_id``.

        Les détections non associées ouvrent une nouvelle piste ; les pistes sans
        correspondance sont conservées ``max_age`` images puis supprimées.
        """
        current = list(detections)
        predicted = [self._predicted_bbox(track) for track in self._tracks]

        candidates: list[tuple[float, int, int]] = []
        for detection_index, detection in enumerate(current):
            for track_index, track in enumerate(self._tracks):
                if track.label != detection.label:
                    continue
                score = iou(predicted[track_index], detection.bbox)
                if score >= self.iou_threshold:
                    candidates.append((score, detection_index, track_index))
        candidates.sort(key=lambda item: (-item[0], item[1], item[2]))

        matched_detections: set[int] = set()
        matched_tracks: set[int] = set()
        results: list[Detection] = []

        for _score, detection_index, track_index in candidates:
            if detection_index in matched_detections or track_index in matched_tracks:
                continue
            track = self._tracks[track_index]
            detection = current[detection_index]
            self._update_track(track, detection, predicted[track_index])
            matched_detections.add(detection_index)
            matched_tracks.add(track_index)
            results.append(detection.with_track_id(track.track_id))

        remaining: list[_Track] = []
        for track_index, track in enumerate(self._tracks):
            if track_index in matched_tracks:
                remaining.append(track)
                continue
            track.misses += 1
            if track.misses <= self.max_age:
                remaining.append(track)
        self._tracks = remaining

        for detection_index, detection in enumerate(current):
            if detection_index in matched_detections:
                continue
            track = _Track(
                track_id=self._next_id,
                label=detection.label,
                bbox=detection.bbox,
            )
            self._next_id += 1
            self._tracks.append(track)
            results.append(detection.with_track_id(track.track_id))

        return sorted(results, key=lambda detection: detection.track_id or 0)
