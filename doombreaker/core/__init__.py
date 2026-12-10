"""Contrats internes partagés entre les moteurs DoomBreaker."""

from .contracts import (
    DetectionBackend,
    FaceProcessor,
    FramePacket,
    ModelRegistry,
    SourceState,
    SourceStatus,
    VideoSource,
)

__all__ = [
    "DetectionBackend",
    "FaceProcessor",
    "FramePacket",
    "ModelRegistry",
    "SourceState",
    "SourceStatus",
    "VideoSource",
]
