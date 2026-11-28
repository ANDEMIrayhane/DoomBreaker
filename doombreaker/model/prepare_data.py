"""Télécharge et fusionne uniquement les datasets listés dans ``sources.yaml``.

Aucune URL n'est construite dynamiquement : seules les entrées avec
``download: true`` du fichier ``model/sources.yaml`` sont utilisées. Les
archives sont mises en cache dans ``data/raw/`` ; le jeu fusionné est réécrit
dans ``data/merged/`` au format YOLO, avec un manifeste des effectifs.

Usage :
    python3 -m doombreaker.model.prepare_data --dry-run
    python3 -m doombreaker.model.prepare_data
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import urllib.request
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
SOURCES_PATH = PACKAGE_ROOT / "model" / "sources.yaml"
DATA_DIR = PACKAGE_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
MERGED_DIR = DATA_DIR / "merged"
SPLITS = ("train", "val", "test")
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}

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


def load_sources(path: Path = SOURCES_PATH) -> dict[str, Any]:
    """Lit la liste explicite des sources."""
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict) or not config.get("datasets"):
        raise ValueError(f"Aucune source définie dans {path}")
    return config


def authorized_sources(config: dict[str, Any]) -> list[dict[str, Any]]:
    """Ne retourne que les sources explicitement autorisées au téléchargement."""
    return [entry for entry in config["datasets"] if entry.get("download") is True]


def download_file(url: str, destination: Path) -> None:
    """Télécharge une URL de la liste, avec cache et fichier temporaire."""
    if destination.exists() and destination.stat().st_size > 0:
        print(f"  déjà en cache : {destination.name}")
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "DoomBreaker/0.1"})
    print(f"  téléchargement : {url}")
    with urllib.request.urlopen(request, timeout=180) as response, temporary.open("wb") as output:
        total = int(response.headers.get("Content-Length", 0))
        received = 0
        while chunk := response.read(1024 * 1024):
            output.write(chunk)
            received += len(chunk)
            if total:
                print(f"\r    {received / 1e6:.0f} / {total / 1e6:.0f} Mo", end="", flush=True)
        print()
    temporary.replace(destination)


def extract_archive(archive: Path, destination: Path) -> None:
    """Extrait une archive une seule fois (marqueur ``.extracted``)."""
    marker = destination / ".extracted"
    if marker.exists():
        return
    destination.mkdir(parents=True, exist_ok=True)
    print(f"  extraction : {archive.name}")
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(destination)
    marker.touch()


def empty_stats() -> dict[str, Any]:
    return {
        "images": 0,
        "images_per_class": Counter(),
        "annotations_per_class": Counter(),
    }


def add_image(
    stats: dict[str, Any],
    split: str,
    filename: Path,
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


def prepare_yolo(entry: dict[str, Any], class_index: dict[str, int], stats: dict[str, Any]) -> None:
    """Copie un export YOLO existant en réindexant ses classes."""
    base = RAW_DIR / entry["name"]
    metadata = yaml.safe_load((base / "data.yaml").read_text(encoding="utf-8"))
    source_names = {str(index): name for index, name in enumerate(metadata["names"])}
    split_names = {"train": "train", "valid": "val", "test": "test"}
    for source_split, output_split in split_names.items():
        images_dir = base / source_split / "images"
        if not images_dir.is_dir():
            continue
        labels_dir = base / source_split / "labels"
        for image in sorted(images_dir.iterdir()):
            if image.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            destination = MERGED_DIR / output_split / "images" / f"{entry['name']}_{image.name}"
            destination.parent.mkdir(parents=True, exist_ok=True)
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
                MERGED_DIR / output_split / "labels" / f"{entry['name']}_{image.stem}.txt",
                lines,
            )
            add_image(stats, output_split, destination, classes, annotations)


def prepare_coco(entry: dict[str, Any], class_index: dict[str, int], stats: dict[str, Any]) -> None:
    """Convertit COCO en YOLO, en filtrant les licences d'images autorisées."""
    annotations_path = RAW_DIR / "coco_ann" / "annotations" / "instances_val2017.json"
    data = json.loads(annotations_path.read_text(encoding="utf-8"))
    category_names = {item["id"]: item["name"] for item in data["categories"]}
    images = {item["id"]: item for item in data["images"]}
    allowed_licenses = set(entry.get("allowed_license_ids", [4, 7, 8]))

    by_image: dict[int, list[dict[str, Any]]] = {}
    for annotation in data["annotations"]:
        if annotation.get("iscrowd"):
            continue
        by_image.setdefault(annotation["image_id"], []).append(annotation)

    extracted = RAW_DIR / "coco_val2017"
    images_dir = extracted / "val2017" if (extracted / "val2017").is_dir() else extracted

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

        digest = hashlib.sha256(f"{entry['name']}:{image_id}".encode("utf-8")).hexdigest()
        output_split = "val" if int(digest[:2], 16) % 100 < 20 else "train"
        source_image = images_dir / info["file_name"]
        destination = MERGED_DIR / output_split / "images" / f"coco_{image_id:012d}.jpg"
        destination.parent.mkdir(parents=True, exist_ok=True)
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
        write_labels(
            MERGED_DIR / output_split / "labels" / f"coco_{image_id:012d}.txt",
            lines,
        )
        add_image(stats, output_split, destination, classes, counts)

    print(f"  images exclues (licence) : {skipped_licenses}, sans objet exploitable : {skipped_empty}")


def write_outputs(config: dict[str, Any], sources: list[dict[str, Any]], stats: dict[str, Any]) -> None:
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
        "sources": [
            {
                "name": entry["name"],
                "url": entry["url"],
                "license": entry["license"],
                "license_usage": entry.get("license_usage"),
                "license_note": entry.get("license_note"),
                "format": entry["format"],
                "classes_kept": entry["classes_kept"],
            }
            for entry in sources
        ],
        "classes": classes,
        "splits": {
            split: {
                "images": stats[split]["images"],
                "images_per_class": dict(stats[split]["images_per_class"]),
                "annotations_per_class": dict(stats[split]["annotations_per_class"]),
            }
            for split in SPLITS
        },
        "notes": [
            "Jeu de test COCO sans annotations publiques : le test fusionné provient uniquement de Zenodo.",
            "COCO val réparti 80/20 en train/val par empreinte SHA-256 déterministe.",
            "false_positive regroupe frisbee/sports ball/umbrella et, à défaut, des objets COCO hors classes v1.",
            "Les données fusionnées ne sont pas versionnées (voir .gitignore).",
        ],
    }
    (MERGED_DIR / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, default=SOURCES_PATH, help="liste explicite des datasets")
    parser.add_argument("--dry-run", action="store_true", help="affiche les sources retenues sans télécharger")
    parser.add_argument("--skip-download", action="store_true", help="utilise uniquement le cache local")
    args = parser.parse_args(argv)

    config = load_sources(args.sources)
    sources = authorized_sources(config)
    print("Sources autorisées (download: true) :")
    for entry in sources:
        print(f"  - {entry['name']} [{entry['kind']}] -> {entry['url']}")
    if not sources:
        raise SystemExit("Aucune source autorisée : rien ne sera téléchargé.")
    if args.dry_run:
        return 0

    for entry in sources:
        if not args.skip_download:
            download_file(entry["url"], RAW_DIR / entry["archive"])
            if entry.get("annotations_url"):
                download_file(
                    entry["annotations_url"],
                    RAW_DIR / entry["annotations_archive"],
                )
        kind = entry.get("kind")
        if kind == "yolo":
            extract_archive(RAW_DIR / entry["archive"], RAW_DIR / entry["name"])
        elif kind == "coco":
            extract_archive(RAW_DIR / entry["archive"], RAW_DIR / "coco_val2017")
            extract_archive(
                RAW_DIR / entry["annotations_archive"],
                RAW_DIR / "coco_ann",
            )
        else:
            raise ValueError(f"Type de source inconnu pour {entry['name']} : {kind!r}")

    if MERGED_DIR.exists():
        shutil.rmtree(MERGED_DIR)
    for split in SPLITS:
        (MERGED_DIR / split / "images").mkdir(parents=True, exist_ok=True)
        (MERGED_DIR / split / "labels").mkdir(parents=True, exist_ok=True)

    classes = list(config["classes_v1"])
    class_index = {name: index for index, name in enumerate(classes)}
    stats = {split: empty_stats() for split in SPLITS}
    for entry in sources:
        print(f"Fusion de {entry['name']} ...")
        if entry["kind"] == "yolo":
            prepare_yolo(entry, class_index, stats)
        else:
            prepare_coco(entry, class_index, stats)

    write_outputs(config, sources, stats)
    for split in SPLITS:
        print(f"  {split}: {stats[split]['images']} images, {dict(stats[split]['annotations_per_class'])}")
    print(f"Jeu fusionné : {MERGED_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
