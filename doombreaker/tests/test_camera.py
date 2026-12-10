"""Tests de sélection des sources vidéo sans caméra ni réseau réel."""

from pathlib import Path

import pytest

from doombreaker.vision.camera import Camera, RTSPSource, VideoFileSource, create_source


def test_numeric_source_creates_camera() -> None:
    source = create_source("2")
    assert isinstance(source, Camera)
    assert source.index == 2


def test_rtsp_source_is_supported() -> None:
    source = create_source("rtsp://example.test/live", reconnect_delay=0)
    assert isinstance(source, RTSPSource)
    assert source.url == "rtsp://example.test/live"
    assert source.max_reconnect_attempts == 5


def test_rtsps_source_is_supported() -> None:
    source = create_source("RTSPS://example.test/live")
    assert isinstance(source, RTSPSource)
    assert source.url == "RTSPS://example.test/live"


def test_invalid_rtsp_scheme_is_rejected() -> None:
    with pytest.raises(ValueError):
        RTSPSource("https://example.test/live")


def test_local_file_source_requires_existing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        create_source(str(tmp_path / "missing.mp4"))


def test_camera_dimensions_are_validated() -> None:
    with pytest.raises(ValueError):
        Camera(width=0)
    with pytest.raises(ValueError):
        Camera(height=-1)
    with pytest.raises(ValueError):
        Camera(fps=0)


def test_rtsp_delay_is_validated() -> None:
    with pytest.raises(ValueError):
        RTSPSource("rtsp://example.test/live", reconnect_delay=-1)
