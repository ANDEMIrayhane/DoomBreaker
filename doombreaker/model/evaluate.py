"""Évaluation du détecteur sur le jeu de test figé.

Écrit dans ``docs/resultats/`` : précision, rappel, mAP50, mAP50-95
(``metriques.json``) et la matrice de confusion (CSV et PNG). Le jeu de test
est vérifié contre son empreinte avant toute évaluation.

Usage :
    python3 -m doombreaker.model.evaluate --dry-run
    python3 -m doombreaker.model.evaluate
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from .datasets import MERGED_DIR, RESULTS_DIR, load_sources
from .train import OUTPUT_WEIGHTS, SEED, require_ultralytics, verify_test_split


def metrics_to_dict(results: Any, test_sha256: str) -> dict[str, Any]:
    """Extrait les métriques Ultralytics dans un dictionnaire sérialisable."""
    values = dict(results.results_dict)
    precision = float(values.get("metrics/precision(B)", 0.0))
    recall = float(values.get("metrics/recall(B)", 0.0))
    f1 = 2.0 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "precision": precision,
        "rappel": recall,
        "f1": f1,
        "map50": float(values.get("metrics/mAP50(B)", 0.0)),
        "map50_95": float(values.get("metrics/mAP50-95(B)", 0.0)),
        "graine": SEED,
        "jeu_test_sha256": test_sha256,
        "classes": list(load_sources()["classes_v1"]),
    }


def confusion_matrix(results: Any) -> tuple[list[str], list[list[int]]]:
    """Récupère les noms de classes et la matrice de confusion."""
    matrix = results.confusion_matrix
    names = [str(name) for name in (matrix.names or load_sources()["classes_v1"])]
    values = [[int(cell) for cell in row] for row in matrix.matrix]
    return names, values


def write_confusion_csv(names: list[str], values: list[list[int]]) -> Path:
    path = RESULTS_DIR / "matrice_confusion.csv"
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(["réel \\ prédit", *names])
        for name, row in zip(names, values):
            writer.writerow([name, *row])
    return path


def write_confusion_png(names: list[str], values: list[list[int]]) -> Path:
    """Trace la matrice en PNG ; le CSV reste la source de vérité."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    path = RESULTS_DIR / "matrice_confusion.png"
    figure, axes = plt.subplots(figsize=(max(6, len(names) * 1.4), max(5, len(names) * 1.2)))
    image = axes.imshow(values, interpolation="nearest", cmap="Blues")
    axes.set_xticks(range(len(names)), names, rotation=45, ha="right")
    axes.set_yticks(range(len(names)), names)
    axes.set_xlabel("Classe prédite")
    axes.set_ylabel("Classe réelle")
    axes.set_title("DoomBreaker v1 — matrice de confusion (jeu de test figé)")
    threshold = max(max(map(max, values)), 1) / 2
    for row_index, row in enumerate(values):
        for column_index, cell in enumerate(row):
            axes.text(
                column_index, row_index, str(cell),
                ha="center", va="center",
                color="white" if cell > threshold else "black",
                fontsize=9,
            )
    figure.colorbar(image, ax=axes, label="Nombre d'images")
    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--weights", type=Path, default=OUTPUT_WEIGHTS, help="poids entraînés à évaluer"
    )
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument(
        "--dry-run", action="store_true", help="vérifie les préconditions sans évaluer"
    )
    args = parser.parse_args(argv)

    load_sources()  # valide notamment la présence d'une licence pour chaque source
    test_sha256 = verify_test_split()
    data_yaml = MERGED_DIR / "data.yaml"
    if not data_yaml.is_file():
        raise SystemExit(f"Configuration de données absente : {data_yaml}")
    if not args.weights.is_file():
        raise SystemExit(
            f"Poids introuvables : {args.weights}. Lancez d'abord "
            "`python3 -m doombreaker.model.train`."
        )
    if args.dry_run:
        print(f"Poids à évaluer : {args.weights} (dry-run, aucune évaluation)")
        return 0

    YOLO = require_ultralytics()
    results = YOLO(str(args.weights)).val(
        data=str(data_yaml),
        split="test",
        imgsz=args.imgsz,
        batch=args.batch,
    )

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    metrics = metrics_to_dict(results, test_sha256)
    metrics_path = RESULTS_DIR / "metriques.json"
    metrics_path.write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    names, values = confusion_matrix(results)
    csv_path = write_confusion_csv(names, values)
    png_path = write_confusion_png(names, values)

    print(
        f"Précision {metrics['precision']:.3f} | rappel {metrics['rappel']:.3f} | "
        f"mAP50 {metrics['map50']:.3f} | mAP50-95 {metrics['map50_95']:.3f}"
    )
    print(f"Métriques : {metrics_path}")
    print(f"Matrice de confusion : {csv_path}, {png_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
