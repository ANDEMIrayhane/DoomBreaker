"""Tableau de bord local d'affichage des événements et alertes.

Lit le journal JSONL produit par ``doombreaker.vision`` et expose un instantané
agrégé (``DashboardSnapshot``), un rendu texte et un rendu HTML statique
autonome. **Défensif, hors-ligne, sans action automatique** : une alerte n'est
jamais une certitude, l'opérateur humain reste seul décisionnaire. Ce module
n'ajoute ni reconnaissance ni suivi ; aucune désignation de cible.

Lancement : ``python -m doombreaker.interface --log logs/events.jsonl``
"""

from .dashboard import (
    Alert,
    DashboardSnapshot,
    ETHICAL_NOTICE,
    build_snapshot,
    collect_alerts,
    load_events,
    render_html,
    render_text,
    snapshot_from_log,
)

__all__ = [
    "Alert",
    "DashboardSnapshot",
    "ETHICAL_NOTICE",
    "build_snapshot",
    "collect_alerts",
    "load_events",
    "render_html",
    "render_text",
    "snapshot_from_log",
]
