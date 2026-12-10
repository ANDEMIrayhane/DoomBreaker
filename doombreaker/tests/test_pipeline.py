"""Tests d'intégration du pipeline sans caméra, modèle ou OpenCV réel."""

from pathlib import Path

import pytest

from doombreaker.vision.events import Detection, EventLog
from doombreaker.vision import pipeline as pipeline_module
from doombreaker.vision.pipeline import PipelineError, VisionPipeline


class FakeSource:
    def __init__(self, frames: list[object | None]) -> None:
        self.frames = list(frames)
        self.closed = False
        self.opened = False

    def __enter__(self) -> "FakeSource":
        self.opened = True
        return self

    def __exit__(self, *_exc: object) -> None:
        self.closed = True

    def read(self) -> object | None:
        if self.frames:
            return self.frames.pop(0)
        return None


class SequenceDetector:
    def __init__(self, fail_on: set[int] | None = None) -> None:
        self.calls = 0
        self.fail_on = fail_on or set()

    def detect(self, _frame: object) -> list[Detection]:
        index = self.calls
        self.calls += 1
        if index in self.fail_on:
            raise RuntimeError("synthetic detector failure")
        return [
            Detection(
                label="drone",
                confidence=0.9,
                bbox=(0.0 + index, 0.0, 10.0 + index, 10.0),
            )
        ]


def test_pipeline_integrates_detection_tracking_and_events(tmp_path: Path) -> None:
    log = EventLog(tmp_path / "events.jsonl")
    detector = SequenceDetector()
    source = FakeSource([object(), object(), object()])
    pipeline = VisionPipeline(detector=detector, event_log=log)

    stats = pipeline.run(source, source_name="synthetic", max_frames=3)

    assert stats.frames_processed == 3
    assert stats.events_written == 3
    assert detector.calls == 3
    events = log.read()
    assert len(events) == 3
    assert [event.detections[0].track_id for event in events] == [1, 1, 1]
    assert source.closed is True


def test_pipeline_skips_invalid_frames_and_continues(tmp_path: Path) -> None:
    detector = SequenceDetector()
    source = FakeSource([None, object(), bytearray(), object()])
    pipeline = VisionPipeline(detector=detector, event_log=EventLog(tmp_path / "events.jsonl"))

    stats = pipeline.run(source, source_name="synthetic", max_frames=4, max_empty_reads=2)

    # ``None`` is a source read failure; the empty bytearray is an invalid frame.
    assert stats.invalid_frames == 1
    assert stats.frames_processed == 2
    assert detector.calls == 2
    assert source.closed is True


def test_detector_error_does_not_stop_continuous_processing(tmp_path: Path) -> None:
    log = EventLog(tmp_path / "events.jsonl")
    source = FakeSource([object(), object(), object()])
    pipeline = VisionPipeline(
        detector=SequenceDetector(fail_on={1}),
        event_log=log,
    )

    stats = pipeline.run(source, source_name="synthetic", max_frames=3)

    assert stats.detector_errors == 1
    assert stats.frames_processed == 3
    assert len(log.read()) == 3
    assert log.read()[1].detections == ()


def test_detector_error_can_be_fatal() -> None:
    pipeline = VisionPipeline(detector=SequenceDetector(fail_on={0}), continue_on_detector_error=False)
    with pytest.raises(PipelineError):
        pipeline.run(FakeSource([object()]), source_name="synthetic", max_frames=1)


def test_pipeline_callback_can_stop_cleanly() -> None:
    source = FakeSource([object(), object(), object()])
    seen: list[int] = []
    pipeline = VisionPipeline(detector=SequenceDetector())

    stats = pipeline.run(
        source,
        source_name="synthetic",
        on_frame=lambda result: seen.append(result.frame_index) or (result.frame_index < 1),
    )

    assert seen == [0, 1]
    assert stats.frames_processed == 2
    assert source.closed is True


def test_pipeline_reports_measurable_performance(monkeypatch: pytest.MonkeyPatch) -> None:
    # run start, frame 0 start/end, frame 1 start/end, run end.
    clock = iter((10.0, 10.001, 10.002, 10.003, 10.004, 10.010))
    monkeypatch.setattr(pipeline_module.time, "perf_counter", lambda: next(clock))
    pipeline = VisionPipeline(detector=SequenceDetector())
    stats = pipeline.run(FakeSource([object(), object()]), source_name="synthetic", max_frames=2)

    assert stats.elapsed_seconds == pytest.approx(0.010)
    assert stats.fps == pytest.approx(200.0)
    assert stats.average_latency_ms == pytest.approx(1.0)


def test_pipeline_returns_zero_fps_for_subthreshold_duration(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = iter((20.0, 20.0, 20.0, 20.0, 20.0, 20.0 + 5e-10))
    monkeypatch.setattr(pipeline_module.time, "perf_counter", lambda: next(clock))
    stats = VisionPipeline(detector=SequenceDetector()).run(
        FakeSource([object(), object()]), source_name="synthetic", max_frames=2
    )

    assert stats.elapsed_seconds == pytest.approx(5e-10)
    assert stats.fps == 0.0
    assert stats.average_latency_ms == 0.0


def test_pipeline_returns_zero_fps_for_zero_duration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pipeline_module.time, "perf_counter", lambda: 30.0)
    stats = VisionPipeline(detector=SequenceDetector()).run(
        FakeSource([object(), object()]), source_name="synthetic", max_frames=2
    )

    assert stats.elapsed_seconds == 0.0
    assert stats.fps == 0.0
    assert stats.average_latency_ms == 0.0
