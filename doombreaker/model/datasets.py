"""Téléchargement et fusion des jeux de données explicitement autorisés.

Aucune URL n'est construite dynamiquement : seul ``model/sources.yaml`` est lu,
et seules les entrées avec ``download: true`` sont récupérées. Le programme
refuse de démarrer si une entrée n'a pas de licence renseignée.

Les archives sont mises en cache dans ``data/raw/``, extraites dans
``data/extracted/``, puis fusionnées en un inventaire unique
``data/collected/sources.json`` consommé par ``prepare.py``.

Usage :
    python3 -m doombreaker.model.datasets --dry-run
    python3 -m doombreaker.model.datasets
    python3 -m doombreaker.model.datasets --skip-download
"""

from __future__ import annotations

import argparse
import json
import shutil
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
SOURCES_PATH = PACKAGE_ROOT / "model" / "sources.yaml"
DATA_DIR = PACKAGE_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
EXTRACTED_DIR = DATA_DIR / "extracted"
COLLECTED_DIR = DATA_DIR / "collected"
MERGED_DIR = DATA_DIR / "merged"
RESULTS_DIR = PACKAGE_ROOT / "docs" / "resultats"
TEST_HASH_PATH = RESULTS_DIR / "test_split.sha256"
SPLITS = ("train", "val", "test")
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}

# Champs obligatoires ; les alias anglais restent acceptés pour tolérer une
# ancienne rédaction du fichier, mais la liste livrée utilise les champs français.
REQUIRED_FIELDS: tuple[tuple[str, ...], ...] = (
    ("nom", "name"),
    ("URL", "url"),
    ("licence", "license"),
    ("format",),
    ("classes conservées", "classes_kept"),
)
LICENCE_INCERTAINE = ("non explicitée", "à confirmer", "inconnue", "non précisée", "unknown")


class LicenseError(ValueError):
    """Licence absente ou insuffisamment certaine pour une source autorisée."""


def field(entry: dict[str, Any], *names: str) -> Any:
    """Lit un champ en acceptant ses alias historiques."""
    for name in names:
        if name in entry:
            return entry[name]
    return None


def _est_vide(valeur: Any) -> bool:
    if valeur is None:
        return True
    if isinstance(valeur, str):
        return not valeur.strip()
    if isinstance(valeur, (list, tuple, dict, set)):
        return not valeur
    return False


def validate_sources(config: dict[str, Any]) -> None:
    """Vérifie la liste avant toute interaction avec le réseau ou le disque."""
    datasets = config.get("datasets")
    if not isinstance(datasets, list) or not datasets:
        raise ValueError("sources.yaml : aucune entrée dans `datasets`.")
    if _est_vide(config.get("classes_v1")):
        raise ValueError("sources.yaml : `classes_v1` est vide.")

    for index, entry in enumerate(datasets):
        if not isinstance(entry, dict):
            raise ValueError(f"sources.yaml : l'entrée #{index + 1} n'est pas un objet.")
        nom = str(field(entry, "nom", "name") or f"entrée #{index + 1}")
        for aliases in REQUIRED_FIELDS:
            valeur = field(entry, *aliases)
            if not _est_vide(valeur):
                continue
            if aliases[0] == "licence":
                raise LicenseError(f"Source « {nom} » : licence absente de sources.yaml.")
            raise ValueError(f"Source « {nom} » : champ `{aliases[0]}` absent de sources.yaml.")

        if field(entry, "download") is True:
            licence = str(field(entry, "licence", "license")).lower()
            if any(mot in licence for mot in LICENCE_INCERTAINE):
                raise LicenseError(
                    f"Source « {nom} » : licence incertaine (« {licence} ») ; "
                    "elle ne peut pas être téléchargée tant qu'elle n'est pas vérifiée."
                )


def load_sources(path: Path = SOURCES_PATH) -> dict[str, Any]:
    """Lit et valide la liste explicite des sources."""
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        raise ValueError(f"sources.yaml : contenu invalide dans {path}")
    validate_sources(config)
    return config


def authorized_sources(config: dict[str, Any]) -> list[dict[str, Any]]:
    """Ne retourne que les sources explicitement autorisées au téléchargement."""
    return [entry for entry in config["datasets"] if field(entry, "download") is True]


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


def _source_record(entry: dict[str, Any], archive: Path) -> dict[str, Any]:
    """Construit l'entrée de l'inventaire fusionné."""
    record: dict[str, Any] = {
        "nom": field(entry, "nom", "name"),
        "URL": field(entry, "URL", "url"),
        "licence": field(entry, "licence", "license"),
        "licence_usage": field(entry, "licence_usage", "license_usage"),
        "licence_note": field(entry, "licence_note", "license_note"),
        "format": field(entry, "format"),
        "classes conservées": field(entry, "classes conservées", "classes_kept"),
        "kind": field(entry, "kind"),
        "archive": archive.name,
        "extracted": archive.stem,
    }
    return record


def collect(config: dict[str, Any], skip_download: bool = False) -> Path:
    """Télécharge, extrait et fusionne les sources autorisées en un inventaire."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    EXTRACTED_DIR.mkdir(parents=True, exist_ok=True)
    sources = authorized_sources(config)
    inventory: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "classes_v1": list(config["classes_v1"]),
        "sources": [],
    }

    for entry in sources:
        nom = field(entry, "nom", "name")
        archive_name = field(entry, "archive") or f"{nom}.zip"
        archive = RAW_DIR / archive_name
        print(f"Source autorisée : {nom} [{field(entry, 'kind')}]")

        archive_annotations: Path | None = None
        if not skip_download:
            download_file(field(entry, "URL", "url"), archive)
            url_annotations = field(entry, "URL_annotations", "annotations_url")
            if url_annotations:
                archive_annotations = RAW_DIR / field(
                    entry, "archive_annotations", "annotations_archive"
                )
                download_file(url_annotations, archive_annotations)
        elif field(entry, "URL_annotations", "annotations_url"):
            archive_annotations = RAW_DIR / field(
                entry, "archive_annotations", "annotations_archive"
            )
        if archive_annotations is not None and not archive_annotations.exists():
            raise FileNotFoundError(f"Archive d'annotations absente : {archive_annotations}")

        extract_archive(archive, EXTRACTED_DIR / archive.stem)
        record = _source_record(entry, archive)
        kind = field(entry, "kind")

        if kind == "yolo":
            base = EXTRACTED_DIR / archive.stem
            record["splits"] = {}
            for source_split, output_split in (("train", "train"), ("valid", "val"), ("test", "test")):
                images = base / source_split / "images"
                if images.is_dir():
                    record["splits"][output_split] = {
                        "images": str(images.relative_to(EXTRACTED_DIR)),
                        "labels": str((base / source_split / "labels").relative_to(EXTRACTED_DIR)),
                    }
            if not record["splits"]:
                raise ValueError(f"Source « {nom} » : aucun dossier train/valid/test trouvé.")

        elif kind == "coco":
            extract_archive(archive_annotations, EXTRACTED_DIR / archive_annotations.stem)
            base = EXTRACTED_DIR / archive.stem
            images_dir = base / "val2017" if (base / "val2017").is_dir() else base
            annotations = (
                EXTRACTED_DIR / archive_annotations.stem / "annotations" / "instances_val2017.json"
            )
            if not images_dir.is_dir() or not annotations.is_file():
                raise FileNotFoundError(f"Source COCO « {nom} » incomplète après extraction.")
            record["images"] = str(images_dir.relative_to(EXTRACTED_DIR))
            record["annotations"] = str(annotations.relative_to(EXTRACTED_DIR))
            record["allowed_license_ids"] = field(entry, "allowed_license_ids") or [4, 7, 8]

        else:
            raise ValueError(f"Type de source inconnu pour « {nom} » : {kind!r}")

        inventory["sources"].append(record)

    if not inventory["sources"]:
        raise SystemExit("Aucune source autorisée (download: true) : rien ne sera téléchargé.")

    COLLECTED_DIR.mkdir(parents=True, exist_ok=True)
    output = COLLECTED_DIR / "sources.json"
    output.write_text(
        json.dumps(inventory, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Inventaire fusionné : {output} ({len(inventory['sources'])} sources)")
    return output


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
        print(f"  - {field(entry, 'nom', 'name')} -> {field(entry, 'URL', 'url')}")
    if not sources:
        raise SystemExit("Aucune source autorisée : rien ne sera téléchargé.")
    if args.dry_run:
        return 0

    collect(config, skip_download=args.skip_download)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
