"""Tests des métriques Phase 4 avec données synthétiques déterministes."""

from doombreaker.model.metrics import GroundTruth, evaluate_detections
from doombreaker.model.runtime import measure_detector
from doombreaker.vision.events import Detection


def test_evaluate_detections_computes_precision_recall_f1_and_map() -> None:
    predictions = [
        [
            Detection("drone", 0.95, (0.0, 0.0, 10.0, 10.0)),
            Detection("drone", 0.40, (20.0, 20.0, 30.0, 30.0)),
        ],
        [],
    ]
    truths = [
        [GroundTruth("drone", (0.0, 0.0, 10.0, 10.0))],
        [GroundTruth("drone", (5.0, 5.0, 15.0, 15.0))],
    ]

    metrics = evaluate_detections(predictions, truths)
    assert metrics.true_positive == 1
    assert metrics.false_positive == 1
    assert metrics.false_negative == 1
    assert metrics.precision == 0.5
    assert metrics.recall == 0.5
    assert metrics.f1 == 0.5
    assert metrics.map50 is not None
    assert 0.0 <= metrics.map50 <= 1.0


def test_measure_detector_reports_real_runtime_without_sleep() -> None:
    class Detector:
        def detect(self, frame: object) -> list[object]:
            return [frame]

    metrics = measure_detector(Detector(), [object(), object(), object()])
    assert metrics.frames == 3
    assert metrics.elapsed_seconds >= 0.0
    assert metrics.fps >= 0.0
    assert metrics.average_latency_ms >= 0.0
    assert metrics.peak_python_allocated_bytes >= 0
