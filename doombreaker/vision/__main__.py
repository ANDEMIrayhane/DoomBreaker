"""Point d'entrée en ligne de commande du module vision.

Exemples :
    python -m doombreaker.vision --source 0
    python -m doombreaker.vision --source video.mp4 --confidence 0.4

Toutes les entrées et sorties sont locales : caméra ou fichier vidéo en
entrée, journal JSONL sur le disque en sortie. Aucun appel réseau.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Sequence

from .camera import VideoFileSource, create_source
from .detector import DEFAULT_MODEL_PATH, Detector
from .events import DEFAULT_EVENT_LOG_PATH, Event, EventLog
from .tracker import SimpleTracker


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Détection locale d'objets sur webcam ou vidéo (aucun réseau)."
    )
    parser.add_argument(
        "--source",
        default="0",
        help="index de webcam (ex. 0) ou chemin d'une vidéo locale",
    )
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL_PATH, help="modèle YOLO local")
    parser.add_argument("--confidence", type=float, default=0.5, help="seuil de confiance (0-1)")
    parser.add_argument("--iou", type=float, default=0.45, help="IoU NMS du détecteur (0-1)")
    parser.add_argument("--device", default="cpu", help="périphérique d'inférence")
    parser.add_argument("--width", type=int, default=640, help="largeur demandée à la webcam")
    parser.add_argument("--height", type=int, default=480, help="hauteur demandée à la webcam")
    parser.add_argument("--fps", type=int, default=30, help="cadence demandée à la webcam")
    parser.add_argument("--log", type=Path, default=DEFAULT_EVENT_LOG_PATH, help="journal JSONL")
    parser.add_argument("--iou-track", type=float, default=0.3, help="IoU minimale pour le suivi")
    parser.add_argument("--max-age", type=int, default=5, help="images conservées sans détection")
    parser.add_argument("--max-frames", type=int, default=None, help="nombre maximal d'images")
    parser.add_argument("--max-failures", type=int, default=10, help="échecs caméra avant arrêt")
    parser.add_argument("--reconnect-delay", type=float, default=0.5, help="pause entre reconnexions")
    parser.add_argument("--reconnect-attempts", type=int, default=5, help="tentatives de reconnexion")
    parser.add_argument("--quiet", action="store_true", help="n'affiche pas les détections")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    source = create_source(
        args.source,
        width=args.width,
        height=args.height,
        fps=args.fps,
        reconnect_delay=args.reconnect_delay,
        max_reconnect_attempts=args.reconnect_attempts,
    )
    detector = Detector(
        model_path=args.model,
        confidence=args.confidence,
        iou=args.iou,
        device=args.device,
    )
    tracker = SimpleTracker(iou_threshold=args.iou_track, max_age=args.max_age)
    log = EventLog(args.log)

    frame_index = 0
    failures = 0
    with source, log:
        while args.max_frames is None or frame_index < args.max_frames:
            frame = source.read()
            if frame is None:
                if isinstance(source, VideoFileSource):
                    break  # fin normale de la vidéo
                failures += 1
                if failures >= args.max_failures:
                    print("Flux caméra indisponible : arrêt.", file=sys.stderr)
                    break
                time.sleep(0.1)
                continue

            failures = 0
            detections = detector.detect(frame)
            tracked = tracker.update(detections)
            log.append(Event(detections=tuple(tracked), source=str(args.source), frame=frame_index))

            if not args.quiet:
                summary = ", ".join(
                    f"{item.label}:{item.confidence:.2f}#{item.track_id}" for item in tracked
                ) or "aucune détection"
                print(f"image {frame_index}: {summary}")
            frame_index += 1

    if not args.quiet:
        print(f"Terminé : {frame_index} image(s), journal : {log.path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
