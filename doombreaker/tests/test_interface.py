"""Tests du module interface (tableau de bord local, sans réseau ni caméra)."""

from datetime import datetime, timedelta, timezone

from doombreaker.interface import (
    build_snapshot,
    collect_alerts,
    render_html,
    render_text,
    snapshot_from_log,
)
from doombreaker.interface.__main__ import main
from doombreaker.vision.events import Detection, Event, EventLog

FIXED_TIME = datetime(2026, 11, 29, 12, 0, 0, tzinfo=timezone.utc)


def make_detection(label: str = "drone", confidence: float = 0.9, track_id: int | None = 1) -> Detection:
    return Detection(label=label, confidence=confidence, bbox=(1.0, 2.0, 3.0, 4.0), timestamp=FIXED_TIME, track_id=track_id)


def make_event(
    detections: tuple[Detection, ...] = (),
    *,
    event_id: str = "e1",
    source: str = "0",
    frame: int = 0,
    timestamp: datetime = FIXED_TIME,
) -> Event:
    return Event(detections=detections, source=source, frame=frame, id=event_id, timestamp=timestamp)


def test_empty_log_renders_cleanly() -> None:
    snap = build_snapshot([], log_path="absent.jsonl", generated_at=FIXED_TIME)
    assert snap.total_events == 0
    assert snap.total_detections == 0
    assert snap.alerts == []
    assert snap.first_event_at is None and snap.last_event_at is None
    assert not snap.has_activity
    text = render_text(snap)
    assert "Aucun événement" in text
    assert "certitude" in text  # avertissement éthique présent
    html_out = render_html(snap)
    assert html_out.startswith("<!doctype html>")
    assert "Aucun événement" in html_out


def test_summary_counts_labels_sources_and_period() -> None:
    events = [
        make_event((make_detection("drone", 0.9), make_detection("bird", 0.6, track_id=2)), event_id="a", source="0", frame=0, timestamp=FIXED_TIME),
        make_event((), event_id="b", source="video.mp4", frame=1, timestamp=FIXED_TIME + timedelta(seconds=1)),
        make_event((make_detection("drone", 0.7),), event_id="c", source="0", frame=2, timestamp=FIXED_TIME + timedelta(seconds=2)),
    ]
    snap = build_snapshot(events, recent=5, generated_at=FIXED_TIME)
    assert snap.total_events == 3
    assert snap.events_with_detections == 2
    assert snap.total_detections == 3
    assert snap.label_counts == {"bird": 1, "drone": 2}
    assert snap.sources == ["0", "video.mp4"]
    assert snap.first_event_at == FIXED_TIME
    assert snap.last_event_at == FIXED_TIME + timedelta(seconds=2)
    # plus récent d'abord
    assert [e.id for e in snap.recent_events] == ["c", "b", "a"]


def test_recent_limits_and_zero() -> None:
    events = [make_event((), event_id=f"e{i}", timestamp=FIXED_TIME + timedelta(seconds=i)) for i in range(5)]
    assert len(build_snapshot(events, recent=2).recent_events) == 2
    assert build_snapshot(events, recent=0).recent_events == []
    try:
        build_snapshot(events, recent=-1)
    except ValueError:
        pass
    else:
        raise AssertionError("recent=-1 doit lever ValueError")


def test_alerts_filter_label_confidence_and_sort() -> None:
    events = [
        make_event((make_detection("drone", 0.9, track_id=3), make_detection("person", 0.99)), event_id="a", timestamp=FIXED_TIME),
        make_event((make_detection("drone", 0.4),), event_id="b", timestamp=FIXED_TIME + timedelta(seconds=5)),
        make_event((make_detection("bird", 0.9),), event_id="c", timestamp=FIXED_TIME + timedelta(seconds=9)),
    ]
    alerts = collect_alerts(events, alert_labels=("drone",), alert_confidence=0.5)
    assert len(alerts) == 1  # seul le drone conf=0.9 ; drone 0.4 sous le seuil ; person/bird non listés
    alert = alerts[0]
    assert alert.label == "drone"
    assert alert.track_id == 3
    assert alert.event_id == "a"
    assert "certitude" in alert.message
    # person n'est jamais une alerte par défaut
    assert all(a.label != "person" for a in collect_alerts(events, alert_labels=("drone",), alert_confidence=0.0))


def test_render_text_contains_event_and_alert() -> None:
    events = [make_event((make_detection("drone", 0.87, track_id=4),), event_id="a", source="0", frame=3)]
    snap = build_snapshot(events, generated_at=FIXED_TIME, log_path="logs/events.jsonl")
    text = render_text(snap)
    assert "DoomBreaker" in text
    assert "drone" in text
    assert "0.87" in text
    assert FIXED_TIME.isoformat() in text
    assert "Alertes" in text
    assert "opérateur humain" in text


def test_render_html_escapes_and_is_standalone() -> None:
    events = [make_event((make_detection('<script>"x"', 0.9, track_id=1),), source='<b>&"', frame=0)]
    snap = build_snapshot(events, generated_at=FIXED_TIME)
    out = render_html(snap)
    assert '<script>"x"' not in out  # contenu échappé (script inline local autorisé)
    assert "&lt;script&gt;" in out
    assert "<style>" in out and "</html>" in out
    # aucune ressource externe
    assert "http://" not in out and "https://" not in out and "src=" not in out


def test_snapshot_from_log_and_cli(tmp_path) -> None:
    log_path = tmp_path / "logs" / "events.jsonl"
    log = EventLog(log_path)
    log.append(make_event((make_detection("drone", 0.8, track_id=1),), event_id="a", frame=0))
    log.append(make_event((), event_id="b", frame=1, timestamp=FIXED_TIME + timedelta(seconds=1)))

    snap = snapshot_from_log(log_path)
    assert snap.total_events == 2
    assert snap.total_detections == 1
    assert len(snap.alerts) == 1

    # CLI texte
    rc = main(["--log", str(log_path), "--recent", "5"])
    assert rc == 0

    # CLI HTML vers fichier
    out = tmp_path / "dash" / "dashboard.html"
    rc = main(["--log", str(log_path), "--format", "html", "--out", str(out)])
    assert rc == 0
    html_text = out.read_text(encoding="utf-8")
    assert html_text.startswith("<!doctype html>")
    assert "drone" in html_text

    # journal absent : pas d'erreur
    rc = main(["--log", str(tmp_path / "nope.jsonl")])
    assert rc == 0


def test_cli_rejects_bad_arguments(tmp_path) -> None:
    assert main(["--log", str(tmp_path / "x.jsonl"), "--recent", "-1"]) == 2
    assert main(["--log", str(tmp_path / "x.jsonl"), "--alert-confidence", "1.5"]) == 2
