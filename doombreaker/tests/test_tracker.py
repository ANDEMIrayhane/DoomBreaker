"""Tests du suivi d'objets (sans caméra ni modèle)."""

from doombreaker.vision.events import Detection
from doombreaker.vision.tracker import SimpleTracker, iou


def make_detection(bbox: tuple[float, float, float, float], label: str = "person") -> Detection:
    return Detection(label=label, confidence=0.9, bbox=bbox)


def test_iou_identical_boxes() -> None:
    assert iou((0.0, 0.0, 10.0, 10.0), (0.0, 0.0, 10.0, 10.0)) == 1.0


def test_iou_disjoint_boxes() -> None:
    assert iou((0.0, 0.0, 10.0, 10.0), (20.0, 20.0, 30.0, 30.0)) == 0.0


def test_same_object_keeps_its_id() -> None:
    tracker = SimpleTracker(iou_threshold=0.3)
    first = tracker.update([make_detection((0.0, 0.0, 10.0, 10.0))])
    second = tracker.update([make_detection((1.0, 1.0, 11.0, 11.0))])

    assert first[0].track_id == second[0].track_id == 1
    assert tracker.active_tracks == 1


def test_new_id_after_max_age() -> None:
    tracker = SimpleTracker(max_age=1)
    first = tracker.update([make_detection((0.0, 0.0, 10.0, 10.0))])
    tracker.update([])
    tracker.update([])
    again = tracker.update([make_detection((0.0, 0.0, 10.0, 10.0))])

    assert again[0].track_id != first[0].track_id
    assert again[0].track_id == 2


def test_different_classes_do_not_share_a_track() -> None:
    tracker = SimpleTracker()
    person = tracker.update([make_detection((0.0, 0.0, 10.0, 10.0), "person")])
    drone = tracker.update([make_detection((0.0, 0.0, 10.0, 10.0), "drone")])

    assert drone[0].track_id != person[0].track_id
    assert tracker.active_tracks == 2


def test_two_objects_keep_distinct_ids() -> None:
    tracker = SimpleTracker(iou_threshold=0.3)
    tracker.update([make_detection((0.0, 0.0, 10.0, 10.0)), make_detection((50.0, 50.0, 60.0, 60.0))])
    updated = tracker.update([make_detection((1.0, 1.0, 11.0, 11.0)), make_detection((51.0, 51.0, 61.0, 61.0))])

    assert sorted(item.track_id for item in updated) == [1, 2]
    assert tracker.active_tracks == 2
