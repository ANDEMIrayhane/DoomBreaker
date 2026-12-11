"""Métriques déterministes pour l'évaluation locale de détections annotées."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

from ..vision.events import BBox, Detection


@dataclass(frozen=True)
class EvaluationMetrics:
    true_positive: int
    false_positive: int
    false_negative: int
    precision: float
    recall: float
    f1: float
    map50: float | None = None


@dataclass(frozen=True)
class GroundTruth:
    label: str
    bbox: BBox


def box_iou(left: BBox, right: BBox) -> float:
    """Calcule l'IoU de deux boîtes XYXY sans dépendance vision."""
    x1 = max(left[0], right[0])
    y1 = max(left[1], right[1])
    x2 = min(left[2], right[2])
    y2 = min(left[3], right[3])
    intersection = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_left = max(0.0, left[2] - left[0]) * max(0.0, left[3] - left[1])
    area_right = max(0.0, right[2] - right[0]) * max(0.0, right[3] - right[1])
    union = area_left + area_right - intersection
    return intersection / union if union > 0.0 else 0.0


def _average_precision(
    predictions: Sequence[tuple[str, float, BBox]],
    truths: Sequence[GroundTruth],
    iou_threshold: float,
) -> float:
    """AP interpolée à chaque point de rappel pour un ensemble d'images."""
    if not truths:
        return 0.0
    ordered = sorted(predictions, key=lambda item: item[1], reverse=True)
    used: set[int] = set()
    true_positives: list[int] = []
    false_positives: list[int] = []
    for label, _confidence, bbox in ordered:
        candidates = [
            (index, box_iou(bbox, truth.bbox))
            for index, truth in enumerate(truths)
            if index not in used and truth.label == label
        ]
        best = max(candidates, key=lambda item: item[1], default=(-1, 0.0))
        if best[0] >= 0 and best[1] >= iou_threshold:
            used.add(best[0])
            true_positives.append(1)
            false_positives.append(0)
        else:
            true_positives.append(0)
            false_positives.append(1)
    cumulative_tp = 0
    cumulative_fp = 0
    previous_recall = 0.0
    area = 0.0
    for tp, fp in zip(true_positives, false_positives):
        cumulative_tp += tp
        cumulative_fp += fp
        recall = cumulative_tp / len(truths)
        precision = cumulative_tp / (cumulative_tp + cumulative_fp)
        area += precision * max(0.0, recall - previous_recall)
        previous_recall = recall
    return area


def evaluate_detections(
    predictions_by_image: Iterable[Sequence[Detection]],
    truths_by_image: Iterable[Sequence[GroundTruth]],
    iou_threshold: float = 0.5,
) -> EvaluationMetrics:
    """Évalue des prédictions et annotations image par image."""
    if not 0.0 < iou_threshold <= 1.0:
        raise ValueError("iou_threshold doit être compris entre 0 et 1")
    true_positive = false_positive = false_negative = 0
    all_predictions: list[tuple[str, float, BBox]] = []
    all_truths: list[GroundTruth] = []
    prediction_images = list(predictions_by_image)
    truth_images = list(truths_by_image)
    if len(prediction_images) != len(truth_images):
        raise ValueError("Le nombre d'images prédites et annotées doit être identique")
    for predictions, truths in zip(prediction_images, truth_images):
        remaining = list(truths)
        all_truths.extend(truths)
        all_predictions.extend((item.label, item.confidence, item.bbox) for item in predictions)
        for prediction in sorted(predictions, key=lambda item: item.confidence, reverse=True):
            matches = [
                (index, box_iou(prediction.bbox, truth.bbox))
                for index, truth in enumerate(remaining)
                if truth.label == prediction.label
            ]
            best = max(matches, key=lambda item: item[1], default=(-1, 0.0))
            if best[0] >= 0 and best[1] >= iou_threshold:
                true_positive += 1
                remaining.pop(best[0])
            else:
                false_positive += 1
        false_negative += len(remaining)
    precision = (
        true_positive / (true_positive + false_positive)
        if true_positive + false_positive
        else 0.0
    )
    recall = (
        true_positive / (true_positive + false_negative)
        if true_positive + false_negative
        else 0.0
    )
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    labels = sorted({item.label for item in all_truths})
    average_precisions = [
        _average_precision(
            [item for item in all_predictions if item[0] == label],
            [item for item in all_truths if item.label == label],
            iou_threshold,
        )
        for label in labels
    ]
    map50 = sum(average_precisions) / len(average_precisions) if average_precisions else 0.0
    return EvaluationMetrics(
        true_positive=true_positive,
        false_positive=false_positive,
        false_negative=false_negative,
        precision=precision,
        recall=recall,
        f1=f1,
        map50=map50,
    )


__all__ = ["EvaluationMetrics", "GroundTruth", "box_iou", "evaluate_detections"]
