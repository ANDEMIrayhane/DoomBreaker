"""Point d'entrée en ligne de commande du module vision.

Exemples :
    python -m doombreaker.vision --source 0
    python -m doombreaker.vision --source video.mp4 --confidence 0.4
    python -m doombreaker.vision --source rtsp://camera.local/live

La caméra, le fichier vidéo ou le flux RTSP sont traités localement ; seul le
flux configuré par l'utilisateur est lu. Le journal JSONL reste sur le disque.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from .camera import create_source
from .detector import DEFAULT_MODEL_PATH, Detector
from .events import DEFAULT_EVENT_LOG_PATH, EventLog
from .pipeline import VisionPipeline, annotate_frame
from .tracker import SimpleTracker


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Détection locale sur webcam, fichier vidéo ou flux RTSP."
    )
    parser.add_argument(
        "--source",
        default="0",
        help="index webcam, chemin vidéo local ou URL rtsp:// / rtsps://",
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
    parser.add_argument("--max-failures", type=int, default=3, help="lectures vides avant arrêt")
    parser.add_argument("--reconnect-delay", type=float, default=0.5, help="pause entre reconnexions")
    parser.add_argument("--reconnect-attempts", type=int, default=5, help="tentatives de reconnexion")
    parser.add_argument("--quiet", action="store_true", help="n'affiche pas les détections")
    parser.add_argument("--display", action="store_true", help="affiche les images annotées dans une fenêtre OpenCV")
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
    pipeline = VisionPipeline(
        detector=detector,
        tracker=tracker,
        event_log=log,
        annotator=annotate_frame if args.display else None,
    )

    def on_frame(result: object) -> bool:
        if not args.display:
            return True
        import cv2

        processed = result  # type: ignore[assignment]
        cv2.imshow("DoomBreaker — Live Vision", processed.frame)
        return (cv2.waitKey(1) & 0xFF) != 27

    try:
        stats = pipeline.run(
            source,
            source_name=str(args.source),
            max_frames=args.max_frames,
            max_empty_reads=args.max_failures,
            on_frame=on_frame if args.display else None,
        )
    finally:
        if args.display:
            import cv2

            cv2.destroyAllWindows()

    if not args.quiet:
        print(
            f"Terminé : {stats.frames_processed} image(s), journal : {log.path}, "
            f"{stats.fps:.2f} FPS, latence moyenne {stats.average_latency_ms:.2f} ms"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
