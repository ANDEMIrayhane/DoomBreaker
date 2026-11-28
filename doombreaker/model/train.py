"""Entraînement YOLO Ultralytics avec graine fixe et jeu de test isolé.

Le jeu de test figé (voir ``docs/resultats/test_split.sha256``) est vérifié
avant chaque lancement et n'est jamais fourni à Ultralytics : le fichier
``data.yaml`` généré pour l'entraînement ne contient que ``train`` et ``val``,
et une vérification d'empreintes interdit tout chevauchement d'images.

Les poids initiaux doivent être présents localement : aucun téléchargement
réseau de modèle n'est effectué. Les poids entraînés sont copiés dans
``model/weights/`` (non versionné).

Usage :
    python3 -m doombreaker.model.train --dry-run
    python3 -m doombreaker.model.train --epochs 50
"""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
from typing import Any

import yaml

from .datasets import (
    DATA_DIR,
    IMAGE_SUFFIXES,
    MERGED_DIR,
    PACKAGE_ROOT,
    TEST_HASH_PATH,
    load_sources,
)
from .prepare import split_fingerprint

SEED = 42
WEIGHTS_DIR = PACKAGE_ROOT / "model" / "weights"
BASE_WEIGHTS = WEIGHTS_DIR / "yolov8n.pt"
OUTPUT_WEIGHTS = WEIGHTS_DIR / "doombreaker_v1.pt"
RUNS_DIR = DATA_DIR / "runs"


def require_ultralytics() -> Any:
    """Importe Ultralytics à la demande pour garder le module importable."""
    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise SystemExit(
            "Ultralytics n'est pas installé. Lancez "
            "`python3 -m pip install ultralytics` avant d'entraîner."
        ) from exc
    return YOLO


def verify_test_split() -> str:
    """Refuse de continuer si le jeu de test figé est absent ou modifié."""
    if not TEST_HASH_PATH.is_file():
        raise SystemExit(
            f"Jeu de test non figé : {TEST_HASH_PATH} absent. "
            "Lancez `python3 -m doombreaker.model.prepare`."
        )
    expected = TEST_HASH_PATH.read_text(encoding="utf-8").split()[0]
    actual, count = split_fingerprint(MERGED_DIR / "test")
    if actual != expected:
        raise SystemExit(
            "Jeu de test modifié : entraînement refusé "
            f"(attendu {expected}, obtenu {actual})."
        )
    print(f"Jeu de test figé vérifié : {count} images, non utilisées pour l'entraînement.")
    return expected


def image_digests(split: str) -> dict[str, str]:
    """Empreinte du contenu de chaque image d'un split."""
    directory = MERGED_DIR / split / "images"
    if not directory.is_dir():
        raise SystemExit(f"Split {split} absent : lancez `python3 -m doombreaker.model.prepare`.")
    return {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(directory.iterdir())
        if path.suffix.lower() in IMAGE_SUFFIXES
    }


def assert_no_leakage() -> None:
    """Garantit qu'aucune image de test n'est présente dans train ou val."""
    test = image_digests("test")
    for split in ("train", "val"):
        other = image_digests(split)
        communs = set(test.values()) & set(other.values())
        if communs:
            raise SystemExit(
                f"Fuite du jeu de test dans `{split}` : {len(communs)} image(s) identique(s). "
                "Entraînement refusé."
            )
    print("Aucune image de test dans train/val.")


def training_yaml() -> Path:
    """Écrit un data.yaml sans clé `test`, seul fichier accepté par l'entraînement."""
    config = load_sources()
    path = MERGED_DIR / "data_train.yaml"
    contenu = {
        "train": "train/images",
        "val": "val/images",
        "nc": len(config["classes_v1"]),
        "names": list(config["classes_v1"]),
    }
    assert "test" not in contenu
    path.write_text(
        yaml.safe_dump(contenu, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=BASE_WEIGHTS, help="poids initiaux locaux")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--device", default=None, help="ex. cpu, 0 (défaut : auto)")
    parser.add_argument("--dry-run", action="store_true", help="vérifie les garde-fous sans entraîner")
    args = parser.parse_args(argv)

    verify_test_split()
    assert_no_leakage()
    data_yaml = training_yaml()
    print(f"Graine fixe : {SEED} ; configuration : {data_yaml}")

    if not args.base.is_file():
        raise SystemExit(
            f"Poids initiaux absents : {args.base}. Déposez un modèle local dans "
            "`model/weights/` ; aucun téléchargement réseau n'est effectué."
        )
    if args.dry_run:
        print(f"Poids initiaux : {args.base} (dry-run, aucun entraînement)")
        return 0

    YOLO = require_ultralytics()
    result = YOLO(str(args.base)).train(
        data=str(data_yaml),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        seed=SEED,
        project=str(RUNS_DIR),
        name="doombreaker_v1",
        exist_ok=True,
    )
    best = RUNS_DIR / "doombreaker_v1" / "weights" / "best.pt"
    if not best.is_file():
        raise SystemExit(f"Entraînement terminé mais poids introuvables : {best}")
    WEIGHTS_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_WEIGHTS.write_bytes(best.read_bytes())
    print(f"Poids sauvegardés : {OUTPUT_WEIGHTS}")
    print(f"Résultat Ultralytics : {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
