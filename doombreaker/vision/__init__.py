"""Capture, détection, suivi et journalisation locale d'événements (v1).

Lancement : ``python -m doombreaker.vision --source 0``

Les sous-modules ``camera`` et ``detector`` nécessitent respectivement OpenCV
et Ultralytics ; ils ne sont pas importés ici pour garder ce paquet léger.
"""

from .events import Detection, Event, EventLog
from .pipeline import PipelineError, PipelineStats, ProcessedFrame, VisionPipeline, annotate_frame
from .tracker import SimpleTracker

__all__ = [
    "Detection",
    "Event",
    "EventLog",
    "PipelineError",
    "PipelineStats",
    "ProcessedFrame",
    "SimpleTracker",
    "VisionPipeline",
    "annotate_frame",
]
