"""Tests du moteur spécialisé sans poids ni modèle réel."""

import json
from pathlib import Path

import pytest

from doombreaker.model.profiles import load_model_profile
from doombreaker.vision.drone_engine import (
    ASSESSMENT_CONFIRMED,
    ASSESSMENT_POTENTIAL_FALSE_POSITIVE,
    ASSESSMENT_UNCERTAIN,
    DroneDetectionConfig,
    DroneDetectionEngine,
)
from doombreaker.vision.events import Detection


class FakeDetector:
    class_names = ("drone", "person")

    def detect(self, _frame: object) -> list[Detection]:
        return [
            Detection("drone", 0.90, (0.0, 0.0, 10.0, 10.0)),
            Detection("drone", 0.50, (1.0, 1.0, 11.0, 11.0)),
            Detection("person", 0.99, (2.0, 2.0, 12.0, 12.0)),
            Detection("drone", 0.10, (3.0, 3.0, 13.0, 13.0)),
        ]


def test_drone_engine_assesses_without_filtering_observations() -> None:
    engine = DroneDetectionEngine(FakeDetector())
    results = engine.detect(object())

    assert [item.assessment for item in results] == [
        ASSESSMENT_CONFIRMED,
        ASSESSMENT_UNCERTAIN,
        ASSESSMENT_POTENTIAL_FALSE_POSITIVE,
        ASSESSMENT_POTENTIAL_FALSE_POSITIVE,
    ]
    assert engine.class_names == ("drone", "person")


def test_drone_engine_rejects_invalid_thresholds() -> None:
    with pytest.raises(ValueError):
        DroneDetectionConfig(confirmed_threshold=0.3, uncertain_threshold=0.4)


def test_model_profile_is_loaded_only_from_local_sidecar(tmp_path: Path) -> None:
    model = tmp_path / "specialized.pt"
    model.write_bytes(b"local placeholder")
    sidecar = tmp_path / "specialized.pt.doombreaker.json"
    sidecar.write_text(
        json.dumps(
            {
                "name": "Drone local test",
                "target_labels": ["drone"],
                "dataset": "local-evaluation",
                "license": "CC-BY-4.0",
                "evaluation_status": "not_evaluated",
            }
        ),
        encoding="utf-8",
    )

    profile = load_model_profile(model)
    assert profile is not None
    assert profile.name == "Drone local test"
    assert profile.target_labels == ("drone",)
    assert profile.evaluation_status == "not_evaluated"
