"""Configuration persistante du Control Center, sans secret ni téléchargement."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class AppConfig:
    """Paramètres réellement utilisés par l'application desktop."""

    source: str = "0"
    model_path: str = ""
    confidence: float = 0.5
    iou: float = 0.45
    device: str = "cpu"
    storage_dir: str = ""
    datasets_dir: str = ""
    anonymize_faces: bool = True
    recent_events: int = 50

    @classmethod
    def default(cls, root: Path | None = None) -> "AppConfig":
        base = root or default_storage_dir()
        return cls(
            storage_dir=str(base),
            datasets_dir=str(base / "datasets"),
        )


class ConfigStore:
    """Charge et sauvegarde la configuration dans un fichier JSON local."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else default_storage_dir() / "config.json"

    def load(self) -> AppConfig:
        if not self.path.is_file():
            config = AppConfig.default(self.path.parent)
            self.save(config)
            return config
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("la configuration doit être un objet JSON")
            defaults = asdict(AppConfig.default(self.path.parent))
            defaults.update(data)
            return AppConfig(**{key: defaults[key] for key in asdict(AppConfig()).keys()})
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            return AppConfig.default(self.path.parent)

    def save(self, config: AppConfig) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(asdict(config), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )


def default_storage_dir() -> Path:
    """Choisit AppData sous Windows et un dossier caché local ailleurs."""
    if os.name == "nt":
        root = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        if root:
            return Path(root) / "DoomBreaker"
    return Path.home() / ".doombreaker"


__all__ = ["AppConfig", "ConfigStore", "default_storage_dir"]
