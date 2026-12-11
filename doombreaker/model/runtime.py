"""Mesure runtime d'un détecteur sur des images réellement fournies."""

from __future__ import annotations

import time
import tracemalloc
from dataclasses import dataclass
from typing import Any, Iterable


@dataclass(frozen=True)
class RuntimeMetrics:
    frames: int
    elapsed_seconds: float
    fps: float
    average_latency_ms: float
    peak_python_allocated_bytes: int


def measure_detector(detector: Any, frames: Iterable[Any]) -> RuntimeMetrics:
    """Mesure l'inférence sans temporisation artificielle ni données inventées.

    ``peak_python_allocated_bytes`` couvre les allocations Python observées par
    ``tracemalloc``. Il ne prétend pas mesurer toute la mémoire native du
    backend ou la mémoire GPU.
    """
    count = 0
    started = time.perf_counter()
    tracemalloc.start()
    try:
        for frame in frames:
            detector.detect(frame)
            count += 1
        _current, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    elapsed = max(0.0, time.perf_counter() - started)
    return RuntimeMetrics(
        frames=count,
        elapsed_seconds=elapsed,
        fps=count / elapsed if elapsed > 0.0 else 0.0,
        average_latency_ms=elapsed * 1000.0 / count if count else 0.0,
        peak_python_allocated_bytes=peak,
    )


__all__ = ["RuntimeMetrics", "measure_detector"]
