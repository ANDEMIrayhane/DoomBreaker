"""Conversion au format YOLO et fusion des classes de la v1.

Lit l'inventaire produit par ``datasets.py``, convertit chaque source en
``data/merged/{train,val,test}`` avec les six classes ``classes_v1``, puis
fige l'empreinte du jeu de test dans ``docs/resultats/test_split.sha256``.
Si cette empreinte existe déjà et diffère, le script refuse de continuer :
le jeu de test ne peut être généré qu'une seule fois.

Usage :
    python3 -m doombreaker.model.prepare --dry-run
    python3 -m doombreaker.model.prepare
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from .datasets import (
    COLLECTED_DIR,
    EXTRACTED_DIR,
    IMAGE_SUFFIXES,
    MERGED_DIR,
    SPLITS,
    TEST_HASH_PATH,
    load_sources,
)

# Catégories COCO conservées telles quelles ou regroupées pour la v1.
COCO_TO_CLASS = {
    "bird": "bird",
    "airplane": "airplane",
    "person": "person",
    "car": "vehicle",
    "bus": "vehicle",
    "truck": "vehicle",
    "motorcycle": "vehicle",
    "bicycle": "vehicle",
    "frisbee": "false_positive",
    "sports ball": "false_positive",
    "umbrella": "false_positive",
}


def load_collection() -> dict[str, Any]:
    """Charge l'inventaire fusionné produit par ``datasets.py``."""
    path = COLLECTED_DIR / "sources.json"
    if not path.is_file():
        raise SystemExit(
            f"Inventaire absent : {path}. Lancez d'abord "
            "`python3 -m doombreaker.model.datasets`."
        )
    return json.loads(path.read_text(encoding="utf-8"))


def empty_stats() -> dict[str, Any]:
    return {
        "images": 0,
        "images_per_class": Counter(),
        "annotations_per_class": Counter(),
    }


def add_image(
    stats: dict[str, Any],
    split: str,
    classes: set[str],
    annotations: Counter[str],
) -> None:
    stats[split]["images"] += 1
    for name in classes:
        stats[split]["images_per_class"][name] += 1
    stats[split]["annotations_per_class"].update(annotations)


def write_labels(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def convert_yolo(record: dict[str, Any], class_index: dict[str, int], stats: dict[str, Any]) -> None:
    """Copie un export YOLO existant en réindexant ses classes."""
    nom = record["nom"]
    metadata = yaml.safe_load((EXTRACTED_DIR / record["extracted"] / "data.yaml").read_text(encoding="utf-8"))
    source_names = {str(index): name for index, name in enumerate(metadata["names"])}

    for split, description in record["splits"].items():
        images_dir = EXTRACTED_DIR / description["images"]
        labels_dir = EXTRACTED_DIR / description["labels"]
        for image in sorted(images_dir.iterdir()):
            if image.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            destination = MERGED_DIR / split / "images" / f"{nom}_{image.name}"
            shutil.copy2(image, destination)

            classes: set[str] = set()
            annotations: Counter[str] = Counter()
            lines: list[str] = []
            label_file = labels_dir / f"{image.stem}.txt"
            if label_file.exists():
                for line in label_file.read_text(encoding="utf-8").splitlines():
                    parts = line.split()
                    if len(parts) != 5:
                        continue
                    name = source_names.get(parts[0])
                    if name not in class_index:
                        continue
                    values = [float(value) for value in parts[1:]]
                    lines.append(f"{class_index[name]} " + " ".join(f"{value:.6f}" for value in values))
                    classes.add(name)
                    annotations[name] += 1
            write_labels(
                MERGED_DIR / split / "labels" / f"{nom}_{image.stem}.txt",
                lines,
            )
            add_image(stats, split, classes, annotations)


def convert_coco(record: dict[str, Any], class_index: dict[str, int], stats: dict[str, Any]) -> None:
    """Convertit COCO en YOLO, en filtrant les licences d'images autorisées."""
    data = json.loads((EXTRACTED_DIR / record["annotations"]).read_text(encoding="utf-8"))
    category_names = {item["id"]: item["name"] for item in data["categories"]}
    images = {item["id"]: item for item in data["images"]}
    images_dir = EXTRACTED_DIR / record["images"]
    allowed_licenses = set(record.get("allowed_license_ids") or [4, 7, 8])

    by_image: dict[int, list[dict[str, Any]]] = {}
    for annotation in data["annotations"]:
        if annotation.get("iscrowd"):
            continue
        by_image.setdefault(annotation["image_id"], []).append(annotation)

    skipped_licenses = 0
    skipped_empty = 0
    for image_id, annotations in by_image.items():
        info = images[image_id]
        if info.get("license") not in allowed_licenses:
            skipped_licenses += 1
            continue

        boxes: list[tuple[str, list[float]]] = []
        for annotation in annotations:
            name = category_names.get(annotation["category_id"])
            mapped = COCO_TO_CLASS.get(name)
            if mapped in class_index:
                boxes.append((mapped, annotation["bbox"]))

        if not boxes:
            # Aucune classe conservée : quelques objets "autres" deviennent
            # des exemples de fausse alerte, conformément à sources.yaml.
            others = [a for a in annotations if category_names.get(a["category_id"]) not in COCO_TO_CLASS]
            boxes = [("false_positive", a["bbox"]) for a in others[:3]]
        if not boxes:
            skipped_empty += 1
            continue

        digest = hashlib.sha256(f"{record['nom']}:{image_id}".encode("utf-8")).hexdigest()
        split = "val" if int(digest[:2], 16) % 100 < 20 else "train"
        source_image = images_dir / info["file_name"]
        destination = MERGED_DIR / split / "images" / f"coco_{image_id:012d}.jpg"
        shutil.copy2(source_image, destination)

        width, height = float(info["width"]), float(info["height"])
        lines: list[str] = []
        classes: set[str] = set()
        counts: Counter[str] = Counter()
        for name, (x, y, box_width, box_height) in boxes:
            cx = (x + box_width / 2.0) / width
            cy = (y + box_height / 2.0) / height
            normalized = (
                min(1.0, max(0.0, cx)),
                min(1.0, max(0.0, cy)),
                min(1.0, max(0.0, box_width / width)),
                min(1.0, max(0.0, box_height / height)),
            )
            lines.append(f"{class_index[name]} " + " ".join(f"{value:.6f}" for value in normalized))
            classes.add(name)
            counts[name] += 1
        write_labels(MERGED_DIR / split / "labels" / f"coco_{image_id:012d}.txt", lines)
        add_image(stats, split, classes, counts)

    print(f"  images exclues (licence) : {skipped_licenses}, sans objet exploitable : {skipped_empty}")


def split_fingerprint(split_dir: Path) -> tuple[str, int]:
    """Empreinte déterministe des images et étiquettes d'un split."""
    if not split_dir.is_dir():
        raise SystemExit(f"Split absent : {split_dir}")
    images = sorted(
        path for path in (split_dir / "images").iterdir()
        if path.suffix.lower() in IMAGE_SUFFIXES
    )
    labels = sorted((split_dir / "labels").glob("*.txt"))
    digest = hashlib.sha256()
    for path in [*images, *labels]:
        digest.update(path.relative_to(split_dir).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).hexdigest().encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest(), len(images)


def freeze_test_split() -> str:
    """Fige le jeu de test la première fois, puis vérifie qu'il n'a pas changé."""
    digest, count = split_fingerprint(MERGED_DIR / "test")
    if count == 0:
        raise SystemExit("Jeu de test vide : entraînement et évaluation refusés.")
    if TEST_HASH_PATH.exists():
        previous = TEST_HASH_PATH.read_text(encoding="utf-8").split()[0]
        if previous != digest:
            raise SystemExit(
                "Empreinte du jeu de test modifiée : le split figé ne peut pas être "
                f"régénéré (attendu {previous}, obtenu {digest})."
            )
        print(f"  jeu de test figé vérifié : {count} images, sha256 {digest[:12]}…")
    else:
        TEST_HASH_PATH.parent.mkdir(parents=True, exist_ok=True)
        TEST_HASH_PATH.write_text(f"{digest}  test_split\n", encoding="utf-8")
        print(f"  jeu de test figé : {count} images, sha256 {digest[:12]}…")
    return digest


def write_outputs(config: dict[str, Any], inventory: dict[str, Any], stats: dict[str, Any]) -> None:
    classes = list(config["classes_v1"])
    (MERGED_DIR / "data.yaml").write_text(
        yaml.safe_dump(
            {
                "train": "train/images",
                "val": "val/images",
                "test": "test/images",
                "nc": len(classes),
                "names": classes,
            },
            allow_unicode=True,
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "classes": classes,
        "sources": [
            {
                key: source.get(key)
                for key in ("nom", "URL", "licence", "licence_usage", "licence_note", "format", "classes conservées")
            }
            for source in inventory["sources"]
        ],
        "splits": {
            split: {
                "images": stats[split]["images"],
                "images_per_class": dict(stats[split]["images_per_class"]),
                "annotations_per_class": dict(stats[split]["annotations_per_class"]),
            }
            for split in SPLITS
        },
        "test_sha256": TEST_HASH_PATH.read_text(encoding="utf-8").split()[0],
        "notes": [
            "Jeu de test COCO sans annotations publiques : le test fusionné provient uniquement de Zenodo.",
            "COCO val réparti 80/20 en train/val par empreinte SHA-256 déterministe.",
            "false_positive regroupe frisbee/sports ball/umbrella et, à défaut, des objets COCO hors classes v1.",
            "Les données fusionnées ne sont pas versionnées (voir .gitignore).",
        ],
    }
    (MERGED_DIR / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, default=None, help="liste explicite à revérifier")
    parser.add_argument("--dry-run", action="store_true", help="affiche le plan sans écrire")
    args = parser.parse_args(argv)

    config = load_sources(args.sources) if args.sources else load_sources()
    classes = list(config["classes_v1"])
    index = {name: number for number, name in enumerate(classes)}
    inventory = load_collection()
    print(f"Classes v1 : {index}")
    print(f"Sources fusionnées : {[source['nom'] for source in inventory['sources']]}")
    if args.dry_run:
        return 0

    if MERGED_DIR.exists():
        shutil.rmtree(MERGED_DIR)
    for split in SPLITS:
        (MERGED_DIR / split / "images").mkdir(parents=True, exist_ok=True)
        (MERGED_DIR / split / "labels").mkdir(parents=True, exist_ok=True)

    stats = {split: empty_stats() for split in SPLITS}
    for record in inventory["sources"]:
        print(f"Fusion de {record['nom']} ...")
        if record["kind"] == "yolo":
            convert_yolo(record, index, stats)
        elif record["kind"] == "coco":
            convert_coco(record, index, stats)
        else:
            raise ValueError(f"Type de source inconnu pour {record['nom']} : {record['kind']!r}")

    freeze_test_split()
    write_outputs(config, inventory, stats)
    for split in SPLITS:
        print(f"  {split}: {stats[split]['images']} images, {dict(stats[split]['annotations_per_class'])}")
    print(f"Jeu fusionné : {MERGED_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
