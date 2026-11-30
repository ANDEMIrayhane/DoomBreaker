"""CLI du tableau de bord local DoomBreaker.

Lit un journal JSONL local et affiche un résumé + alertes défensives, en
texte terminal ou en HTML statique autonome. **Aucun appel réseau.**

Exemples :
    python3 -m doombreaker.interface --log logs/events.jsonl
    python3 -m doombreaker.interface --log logs/events.jsonl --recent 10
    python3 -m doombreaker.interface --log logs/events.jsonl --format html --out dashboard.html
    python3 -m doombreaker.interface --log logs/events.jsonl --alert-label drone --alert-confidence 0.6
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from ..vision.events import DEFAULT_EVENT_LOG_PATH
from .dashboard import (
    DEFAULT_ALERT_CONFIDENCE,
    DEFAULT_ALERT_LABELS,
    DEFAULT_RECENT,
    render_html,
    render_text,
    snapshot_from_log,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Tableau de bord local d'affichage des événements et alertes (aucun réseau)."
    )
    parser.add_argument("--log", type=Path, default=DEFAULT_EVENT_LOG_PATH, help="journal JSONL local")
    parser.add_argument("--recent", type=int, default=DEFAULT_RECENT, help="nombre de derniers événements")
    parser.add_argument(
        "--alert-label",
        action="append",
        default=None,
        help="libellé déclenchant une alerte d'affichage (répétable ; défaut : drone)",
    )
    parser.add_argument(
        "--alert-confidence",
        type=float,
        default=DEFAULT_ALERT_CONFIDENCE,
        help="confiance minimale pour une alerte d'affichage (0-1 ; filtre d'affichage, non validé)",
    )
    parser.add_argument("--format", choices=("text", "html"), default="text", help="format de sortie")
    parser.add_argument("--out", type=Path, default=None, help="fichier de sortie (HTML) ; sinon sortie standard")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.recent < 0:
        print("--recent doit être positif ou nul", file=sys.stderr)
        return 2
    if not 0.0 <= args.alert_confidence <= 1.0:
        print("--alert-confidence doit être comprise entre 0 et 1", file=sys.stderr)
        return 2

    alert_labels = tuple(args.alert_label) if args.alert_label else DEFAULT_ALERT_LABELS
    snapshot = snapshot_from_log(
        args.log,
        recent=args.recent,
        alert_labels=alert_labels,
        alert_confidence=args.alert_confidence,
    )

    if args.format == "html":
        rendered = render_html(snapshot)
    else:
        rendered = render_text(snapshot)

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered, encoding="utf-8")
        print(f"Tableau de bord écrit : {args.out}")
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
