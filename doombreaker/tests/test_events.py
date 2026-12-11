"""Tests de la sérialisation et du journal d'événements (sans caméra)."""

from datetime import datetime, timezone

import pytest

from doombreaker.vision.events import Detection, Event, EventLog

FIXED_TIME = datetime(2026, 11, 27, 12, 0, 0, tzinfo=timezone.utc)


def make_detection(label: str = "person", track_id: int | None = None) -> Detection:
    return Detection(
        label=label,
        confidence=0.87,
        bbox=(1.0, 2.0, 3.0, 4.0),
        timestamp=FIXED_TIME,
        track_id=track_id,
    )


def test_detection_dict_roundtrip() -> None:
    detection = make_detection(track_id=7)
    restored = Detection.from_dict(detection.to_dict())
    assert restored == detection
    assert restored.label == "person"
    assert restored.track_id == 7


def test_detection_from_dict_without_track_id() -> None:
    data = make_detection().to_dict()
    data.pop("track_id")
    assert Detection.from_dict(data).track_id is None


def test_detection_assessment_roundtrip() -> None:
    detection = Detection(
        label="drone",
        confidence=0.91,
        bbox=(1.0, 2.0, 3.0, 4.0),
        assessment="confirmed",
    )
    restored = Detection.from_dict(detection.to_dict())
    assert restored.assessment == "confirmed"


def test_event_json_roundtrip() -> None:
    event = Event(
        detections=(make_detection(), make_detection("drone", track_id=2)),
        source="0",
        frame=3,
        id="evt-1",
        timestamp=FIXED_TIME,
    )
    restored = Event.from_json(event.to_json())
    assert restored == event
    assert restored.detections[1].label == "drone"
    assert restored.detections[1].track_id == 2


def test_event_log_writes_one_json_line_per_event(tmp_path) -> None:
    log_path = tmp_path / "logs" / "events.jsonl"
    with EventLog(log_path) as log:
        log.append(Event(detections=(), source="0", frame=0, id="a", timestamp=FIXED_TIME))
        log.append(Event(detections=(make_detection(),), source="0", frame=1, id="b", timestamp=FIXED_TIME))

    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert [Event.from_json(line).id for line in lines] == ["a", "b"]


def test_event_log_read_returns_empty_list_when_missing(tmp_path) -> None:
    assert EventLog(tmp_path / "absent.jsonl").read() == []


def test_event_log_read_after_append(tmp_path) -> None:
    log = EventLog(tmp_path / "events.jsonl")
    event = Event(detections=(make_detection("drone", 1),), source="video.mp4", frame=5)
    log.append(event)
    assert log.read() == [event]


def test_detection_rejects_invalid_confidence() -> None:
    with pytest.raises(ValueError):
        Detection(label="person", confidence=1.5, bbox=(0, 0, 1, 1))
