"""Profils déclaratifs pour les poids locaux de détection.

Un profil est facultatif et doit être fourni par l'opérateur à côté du poids.
Aucun profil ne déclenche de téléchargement ou ne certifie une performance.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ModelProfile:
    name: str
    task: str = "object_detection"
    target_labels: tuple[str, ...] = ("drone", "uav")
    dataset: str | None = None
    license: str | None = None
    source_url: str | None = None
    evaluation_status: str = "not_evaluated"

    @classmethod
    def from_dict(cls, data: dict[str, Any], fallback_name: str) -> "ModelProfile":
        labels = data.get("target_labels", data.get("classes", ("drone", "uav")))
        if isinstance(labels, str):
            labels = (labels,)
        return cls(
            name=str(data.get("name", fallback_name)),
            task=str(data.get("task", "object_detection")),
            target_labels=tuple(str(label) for label in labels),
            dataset=str(data["dataset"]) if data.get("dataset") else None,
            license=str(data["license"]) if data.get("license") else None,
            source_url=str(data["source_url"]) if data.get("source_url") else None,
            evaluation_status=str(data.get("evaluation_status", "not_evaluated")),
        )


def profile_candidates(model_path: Path) -> tuple[Path, ...]:
    """Retourne les noms sidecar acceptés, sans créer de fichier."""
    return (
        model_path.with_name(model_path.name + ".doombreaker.json"),
        model_path.with_suffix(".doombreaker.json"),
    )


def load_model_profile(model_path: Path) -> ModelProfile | None:
    """Charge un profil JSON local si l'opérateur en a fourni un."""
    for candidate in profile_candidates(model_path):
        if not candidate.is_file():
            continue
        data = json.loads(candidate.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"Profil de modèle invalide : {candidate}")
        return ModelProfile.from_dict(data, model_path.stem)
    return None


__all__ = ["ModelProfile", "load_model_profile", "profile_candidates"]
