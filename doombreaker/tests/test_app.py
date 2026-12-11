"""Tests des services et du shell desktop sans périphérique vidéo ni modèle réel."""

from pathlib import Path

import cv2
import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from doombreaker.app.config import AppConfig, ConfigStore
from doombreaker.app.desktop import MainWindow, VisionWorker
from doombreaker.app.services import DatasetService, ImageAnalysisService, ModelService
from doombreaker.vision.events import Detection


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    app = QApplication.instance() or QApplication([])
    return app


def test_config_store_roundtrip(tmp_path: Path) -> None:
    store = ConfigStore(tmp_path / "config.json")
    config = AppConfig.default(tmp_path / "storage")
    config.confidence = 0.7
    config.device = "cpu"
    store.save(config)
    restored = store.load()
    assert restored.confidence == 0.7
    assert restored.storage_dir == str(tmp_path / "storage")


def test_dataset_service_imports_only_local_images(tmp_path: Path) -> None:
    source = tmp_path / "source.png"
    cv2.imwrite(str(source), np.zeros((16, 16, 3), dtype=np.uint8))
    service = DatasetService(tmp_path / "dataset")
    copied = service.import_image(source)
    assert copied.is_file()
    assert service.list_images() == [copied]
    with pytest.raises(ValueError):
        service.import_image(tmp_path / "invalid.txt")


def test_model_service_discovers_local_weights(tmp_path: Path) -> None:
    weights = tmp_path / "weights"
    weights.mkdir()
    model = weights / "demo.pt"
    model.write_bytes(b"synthetic local model")
    discovered = ModelService([weights]).list_models()
    assert [item.path for item in discovered] == [model]
    assert discovered[0].size_bytes == model.stat().st_size


def test_main_window_has_required_pages(qapp: QApplication, tmp_path: Path) -> None:
    store = ConfigStore(tmp_path / "config.json")
    window = MainWindow(store)
    assert window.navigation.count() == 8
    assert window.stack.count() == 8
    assert window.config_store.path == tmp_path / "config.json"
    window.close()


def test_vision_worker_stop_sets_requested_flag(tmp_path: Path) -> None:
    worker = VisionWorker("test-source", ModelService([tmp_path]), AppConfig.default(tmp_path), tmp_path / "events.jsonl")
    assert not worker.stop_requested.is_set()
    worker.stop()
    assert worker.stop_requested.is_set()


def test_image_analysis_service_returns_detections_and_annotation() -> None:
    image = np.zeros((40, 40, 3), dtype=np.uint8)

    class FakeDetector:
        def detect(self, frame: np.ndarray) -> list[Detection]:
            assert frame is image
            return [Detection("drone", 0.91, (5.0, 6.0, 20.0, 22.0))]

    annotated, detections = ImageAnalysisService().analyze(image, FakeDetector())
    assert detections[0].label == "drone"
    assert detections[0].confidence == 0.91
    assert annotated.shape == image.shape
    assert np.any(annotated != 0)
