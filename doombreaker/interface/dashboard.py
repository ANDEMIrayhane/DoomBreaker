"""Tableau de bord local d'affichage des événements et alertes.

Le module lit le journal JSONL local produit par ``doombreaker.vision`` et
construit un instantané (``DashboardSnapshot``) affichable en texte terminal ou
en HTML statique autonome. **Aucun appel réseau, aucune action automatique** :
une alerte n'est jamais une certitude, l'opérateur humain reste seul
décisionnaire. Les libellés sont les classes brutes du modèle ; ce module
n'ajoute ni reconnaissance ni suivi, ni désignation de cible.

Usage :
    python3 -m doombreaker.interface --log logs/events.jsonl
    python3 -m doombreaker.interface --log logs/events.jsonl --format html --out dashboard.html
"""

from __future__ import annotations

import html
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Sequence

from ..vision.events import DEFAULT_EVENT_LOG_PATH, BBox, Detection, Event, EventLog, utc_now

# Libellé déclenchant une alerte d'affichage. Ce n'est pas un seuil d'acceptation
# validé (voir docs/protocole_test.md) : simple filtre d'affichage opérationnel.
DEFAULT_ALERT_LABELS: tuple[str, ...] = ("drone",)
DEFAULT_ALERT_CONFIDENCE = 0.5
DEFAULT_RECENT = 20

ETHICAL_NOTICE = (
    "DoomBreaker est un outil défensif de détection. Une alerte n'est jamais "
    "une certitude. Aucune action automatique n'est déclenchée. L'opérateur "
    "humain reste seul décisionnaire. Usage civil et humanitaire uniquement ; "
    "aucune désignation de cible. Ce tableau de bord n'ajoute ni reconnaissance "
    "ni suivi ni collecte ; toute reconnaissance faciale/suivi de personnes "
    "reste soumis à `ethique.md`, au besoin de sécurité documenté, à la "
    "proportionnalité et au cadre légal."
)


@dataclass(frozen=True)
class Alert:
    """Une détection notable remontée pour affichage (pas une certitude)."""

    event_id: str
    timestamp: datetime
    source: str
    frame: int
    label: str
    confidence: float
    bbox: BBox
    track_id: int | None
    message: str


@dataclass
class DashboardSnapshot:
    """État agrégé du tableau de bord à un instant donné."""

    generated_at: datetime
    log_path: str
    total_events: int
    events_with_detections: int
    total_detections: int
    label_counts: dict[str, int]
    sources: list[str]
    first_event_at: datetime | None
    last_event_at: datetime | None
    recent_events: list[Event]
    alerts: list[Alert]
    alert_labels: tuple[str, ...] = field(default_factory=lambda: DEFAULT_ALERT_LABELS)
    alert_confidence: float = DEFAULT_ALERT_CONFIDENCE

    @property
    def has_activity(self) -> bool:
        return self.total_events > 0


def load_events(log_path: str | Path = DEFAULT_EVENT_LOG_PATH) -> list[Event]:
    """Charge les événements du journal local ; liste vide s'il est absent."""
    return EventLog(log_path).read()


def _alert_message(label: str, confidence: float) -> str:
    return (
        f"Détection « {label} » (confiance {confidence:.2f}) à vérifier par un "
        "opérateur humain ; ce n'est pas une certitude."
    )


def collect_alerts(
    events: Sequence[Event],
    alert_labels: Sequence[str] = DEFAULT_ALERT_LABELS,
    alert_confidence: float = DEFAULT_ALERT_CONFIDENCE,
) -> list[Alert]:
    """Remonte les détections notables pour affichage, sans rien déclencher."""
    labels = {label.strip().lower() for label in alert_labels if label.strip()}
    alerts: list[Alert] = []
    for event in events:
        for detection in event.detections:
            if labels and detection.label.strip().lower() not in labels:
                continue
            if detection.confidence < alert_confidence:
                continue
            alerts.append(
                Alert(
                    event_id=event.id,
                    timestamp=event.timestamp,
                    source=event.source,
                    frame=event.frame,
                    label=detection.label,
                    confidence=detection.confidence,
                    bbox=detection.bbox,
                    track_id=detection.track_id,
                    message=_alert_message(detection.label, detection.confidence),
                )
            )
    alerts.sort(key=lambda alert: alert.timestamp, reverse=True)
    return alerts


def build_snapshot(
    events: Sequence[Event],
    *,
    log_path: str = "",
    recent: int = DEFAULT_RECENT,
    alert_labels: Sequence[str] = DEFAULT_ALERT_LABELS,
    alert_confidence: float = DEFAULT_ALERT_CONFIDENCE,
    generated_at: datetime | None = None,
) -> DashboardSnapshot:
    """Agrège une liste d'événements en un instantané de tableau de bord."""
    if recent < 0:
        raise ValueError("recent doit être positif ou nul")
    if not 0.0 <= alert_confidence <= 1.0:
        raise ValueError("alert_confidence doit être comprise entre 0 et 1")

    ordered = sorted(events, key=lambda event: event.timestamp)
    label_counts: Counter[str] = Counter()
    sources: set[str] = set()
    total_detections = 0
    events_with_detections = 0
    for event in ordered:
        sources.add(event.source)
        if event.detections:
            events_with_detections += 1
        for detection in event.detections:
            total_detections += 1
            label_counts[detection.label] += 1

    recent_events = list(reversed(ordered[-recent:])) if recent else []
    alerts = collect_alerts(ordered, alert_labels=alert_labels, alert_confidence=alert_confidence)

    return DashboardSnapshot(
        generated_at=generated_at or utc_now(),
        log_path=log_path,
        total_events=len(ordered),
        events_with_detections=events_with_detections,
        total_detections=total_detections,
        label_counts=dict(sorted(label_counts.items())),
        sources=sorted(sources),
        first_event_at=ordered[0].timestamp if ordered else None,
        last_event_at=ordered[-1].timestamp if ordered else None,
        recent_events=recent_events,
        alerts=alerts,
        alert_labels=tuple(alert_labels),
        alert_confidence=alert_confidence,
    )


def snapshot_from_log(
    log_path: str | Path = DEFAULT_EVENT_LOG_PATH,
    *,
    recent: int = DEFAULT_RECENT,
    alert_labels: Sequence[str] = DEFAULT_ALERT_LABELS,
    alert_confidence: float = DEFAULT_ALERT_CONFIDENCE,
) -> DashboardSnapshot:
    """Construit un instantané directement depuis un journal local."""
    return build_snapshot(
        load_events(log_path),
        log_path=str(log_path),
        recent=recent,
        alert_labels=alert_labels,
        alert_confidence=alert_confidence,
    )


def _fmt_time(value: datetime | None) -> str:
    return value.isoformat() if value is not None else "—"


def _fmt_bbox(bbox: BBox) -> str:
    return "[" + ", ".join(f"{value:.1f}" for value in bbox) + "]"


def _detection_summary(detection: Detection) -> str:
    track = f"#{detection.track_id}" if detection.track_id is not None else "#-"
    return f"{detection.label}:{detection.confidence:.2f}{track} {_fmt_bbox(detection.bbox)}"


def render_text(snapshot: DashboardSnapshot) -> str:
    """Rend le tableau de bord en texte terminal."""
    lines: list[str] = []
    lines.append("DoomBreaker — tableau de bord local")
    lines.append(f"Généré : {_fmt_time(snapshot.generated_at)}")
    lines.append(f"Journal : {snapshot.log_path or '—'}")
    lines.append("")

    if not snapshot.has_activity:
        lines.append("Aucun événement : journal vide ou absent.")
        lines.append("")
        lines.append(ETHICAL_NOTICE)
        return "\n".join(lines)

    lines.append("Résumé")
    lines.append(f"  Événements : {snapshot.total_events} (avec détections : {snapshot.events_with_detections})")
    lines.append(f"  Détections : {snapshot.total_detections}")
    lines.append(f"  Sources : {', '.join(snapshot.sources) if snapshot.sources else '—'}")
    lines.append(f"  Période : {_fmt_time(snapshot.first_event_at)} → {_fmt_time(snapshot.last_event_at)}")
    if snapshot.label_counts:
        counts = ", ".join(f"{label}={count}" for label, count in snapshot.label_counts.items())
        lines.append(f"  Classes (brutes) : {counts}")
    else:
        lines.append("  Classes (brutes) : aucune détection")
    lines.append("")

    labels = ", ".join(snapshot.alert_labels) if snapshot.alert_labels else "toutes"
    lines.append(f"Alertes ({len(snapshot.alerts)}) — libellé(s) : {labels}, confiance ≥ {snapshot.alert_confidence:.2f}")
    if snapshot.alerts:
        for alert in snapshot.alerts:
            track = f"#{alert.track_id}" if alert.track_id is not None else "#-"
            lines.append(
                f"  ! {_fmt_time(alert.timestamp)} {alert.source} image {alert.frame} : "
                f"{alert.label} conf={alert.confidence:.2f} {track} {_fmt_bbox(alert.bbox)}"
            )
            lines.append(f"      {alert.message}")
    else:
        lines.append("  Aucune alerte.")
    lines.append("")

    lines.append(f"Derniers événements ({len(snapshot.recent_events)})")
    if snapshot.recent_events:
        for event in snapshot.recent_events:
            if event.detections:
                summary = ", ".join(_detection_summary(d) for d in event.detections)
            else:
                summary = "aucune détection"
            lines.append(
                f"  {_fmt_time(event.timestamp)} {event.source} image {event.frame} : {summary}"
            )
    else:
        lines.append("  —")
    lines.append("")
    lines.append(ETHICAL_NOTICE)
    return "\n".join(lines)


def _e(value: object) -> str:
    return html.escape(str(value))


def render_html(snapshot: DashboardSnapshot) -> str:
    """Rend un dashboard HTML statique autonome, sobre et fonctionnel.

    Style civil/humanitaire de conscience situationnelle (pas militaire) :
    CSS inline, JS inline local pour filtrer, aucune ressource externe, aucun
    réseau, aucune action automatique, aucune certitude présentée comme telle.
    """
    labels = ", ".join(snapshot.alert_labels) if snapshot.alert_labels else "toutes"

    if snapshot.has_activity:
        counts_rows = "".join(
            f"<tr><td>{_e(label)}</td><td>{count}</td></tr>"
            for label, count in snapshot.label_counts.items()
        ) or '<tr><td colspan="2">aucune détection</td></tr>'
        sources_html = ", ".join(_e(s) for s in snapshot.sources) if snapshot.sources else "—"
        period = f"{_e(_fmt_time(snapshot.first_event_at))} → {_e(_fmt_time(snapshot.last_event_at))}"
    else:
        counts_rows = '<tr><td colspan="2">aucune détection</td></tr>'
        sources_html = "—"
        period = "—"

    label_options = "".join(
        f'<option value="{_e(label)}">{_e(label)}</option>' for label in snapshot.label_counts
    )
    source_options = "".join(
        f'<option value="{_e(source)}">{_e(source)}</option>' for source in snapshot.sources
    )

    if snapshot.alerts:
        alert_rows = "".join(
            "<tr>"
            f"<td>{_e(_fmt_time(alert.timestamp))}</td>"
            f"<td>{_e(alert.source)}</td>"
            f"<td>{alert.frame}</td>"
            f"<td><span class='badge badge-alert'>{_e(alert.label)}</span></td>"
            f"<td>{alert.confidence:.2f}</td>"
            f"<td>{'#' + str(alert.track_id) if alert.track_id is not None else '#-'}</td>"
            f"<td><code>{_e(_fmt_bbox(alert.bbox))}</code></td>"
            "</tr>"
            for alert in snapshot.alerts
        )
    else:
        alert_rows = '<tr><td colspan="7" class="empty">Aucune alerte.</td></tr>'

    alert_event_ids = {alert.event_id for alert in snapshot.alerts}

    if snapshot.recent_events:
        event_rows = "".join(
            _render_event_row(event, is_alert=event.id in alert_event_ids)
            for event in snapshot.recent_events
        )
    else:
        event_rows = '<tr><td colspan="4" class="empty">—</td></tr>'

    empty_note = "" if snapshot.has_activity else "<p class='empty'>Aucun événement : journal vide ou absent.</p>"

    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>DoomBreaker — conscience situationnelle défensive</title>
<style>
  :root {{
    color-scheme: light dark;
    --bg: #f6f7fb;
    --panel: #ffffff;
    --ink: #14202e;
    --muted: #5b6b7c;
    --line: #d8e0ea;
    --accent: #0f766e;
    --alert: #b91c1c;
    --warn: #a16207;
    --shadow: 0 14px 40px rgba(15, 23, 42, .08);
  }}
  @media (prefers-color-scheme: dark) {{
    :root {{
      --bg: #07111f;
      --panel: #0d1b2a;
      --ink: #e6edf3;
      --muted: #9fb3c8;
      --line: #25415c;
      --accent: #5eead4;
      --alert: #f87171;
      --warn: #fbbf24;
      --shadow: 0 14px 40px rgba(0, 0, 0, .35);
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: radial-gradient(circle at top left, color-mix(in srgb, var(--accent) 12%, transparent), transparent 32rem), var(--bg);
    color: var(--ink);
    font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    line-height: 1.45;
  }}
  main {{ width: min(1440px, 100%); margin: 0 auto; padding: clamp(1rem, 3vw, 2.5rem); }}
  header.hero {{
    display: grid;
    grid-template-columns: 1fr auto;
    gap: 1rem;
    align-items: end;
    padding: clamp(1rem, 3vw, 2rem);
    border: 1px solid var(--line);
    border-radius: 1.25rem;
    background: linear-gradient(135deg, color-mix(in srgb, var(--accent) 10%, var(--panel)), var(--panel));
    box-shadow: var(--shadow);
  }}
  h1 {{ margin: 0; font-size: clamp(1.35rem, 2.4vw, 2.25rem); letter-spacing: -.02em; }}
  h2 {{ margin: 0 0 .8rem; font-size: 1.05rem; }}
  .eyebrow {{ color: var(--accent); font-size: .78rem; font-weight: 800; letter-spacing: .12em; text-transform: uppercase; }}
  .meta {{ color: var(--muted); font-size: .88rem; }}
  .status {{
    display: inline-flex; align-items: center; gap: .5rem; padding: .45rem .75rem;
    border: 1px solid var(--line); border-radius: 999px; background: var(--panel); font-weight: 700; white-space: nowrap;
  }}
  .dot {{ width: .65rem; height: .65rem; border-radius: 50%; background: var(--accent); }}
  .grid {{ display: grid; gap: 1rem; margin-top: 1rem; }}
  .kpis {{ grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); }}
  .two {{ grid-template-columns: minmax(0, 1.35fr) minmax(320px, .65fr); }}
  .card {{ border: 1px solid var(--line); border-radius: 1rem; background: var(--panel); padding: 1rem; box-shadow: var(--shadow); }}
  .kpi-value {{ display: block; font-size: clamp(1.5rem, 3vw, 2.35rem); font-weight: 850; letter-spacing: -.03em; }}
  .kpi-label {{ color: var(--muted); font-size: .84rem; }}
  .alert-card {{ border-color: color-mix(in srgb, var(--alert) 45%, var(--line)); }}
  table {{ border-collapse: collapse; width: 100%; margin-top: .65rem; font-size: .9rem; }}
  th, td {{ border-bottom: 1px solid var(--line); padding: .55rem .5rem; text-align: left; vertical-align: top; }}
  th {{ color: var(--muted); font-size: .78rem; text-transform: uppercase; letter-spacing: .04em; }}
  tbody tr:hover {{ background: color-mix(in srgb, var(--accent) 7%, transparent); }}
  code {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: .82em; }}
  .badge {{ display: inline-flex; border-radius: 999px; padding: .12rem .5rem; font-size: .78rem; font-weight: 750; border: 1px solid var(--line); }}
  .badge-alert {{ color: var(--alert); border-color: color-mix(in srgb, var(--alert) 45%, var(--line)); }}
  .controls {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: .75rem; margin-top: .8rem; }}
  label {{ display: grid; gap: .25rem; color: var(--muted); font-size: .8rem; font-weight: 650; }}
  input, select, button {{ font: inherit; border: 1px solid var(--line); border-radius: .65rem; padding: .5rem .6rem; background: var(--panel); color: var(--ink); }}
  button {{ cursor: pointer; font-weight: 750; }}
  button:hover {{ border-color: var(--accent); }}
  .check {{ display: flex; align-items: center; gap: .5rem; }}
  .check input {{ width: auto; }}
  .notice {{ margin-top: 1rem; border-left: 4px solid var(--warn); padding: .8rem 1rem; background: color-mix(in srgb, var(--warn) 10%, var(--panel)); border-radius: .65rem; }}
  .empty {{ color: var(--muted); }}
  footer {{ margin-top: 1.25rem; color: var(--muted); font-size: .82rem; }}
  @media (max-width: 880px) {{ .two {{ grid-template-columns: 1fr; }} header.hero {{ grid-template-columns: 1fr; }} }}
  @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; transition: none !important; }} }}
  @media print {{ body {{ background: #fff; color: #000; }} .controls {{ display: none; }} .card {{ box-shadow: none; }} }}
</style>
</head>
<body>
<main>
  <header class="hero">
    <div>
      <div class="eyebrow">DoomBreaker · défensif · civil / humanitaire · local</div>
      <h1>Conscience situationnelle défensive</h1>
      <p class="meta">Généré : {_e(_fmt_time(snapshot.generated_at))} · Journal : {_e(snapshot.log_path or '—')}</p>
      <p class="meta">Période : {period} · Sources : {sources_html}</p>
    </div>
    <div class="status" aria-label="Statut local"><span class="dot"></span> LOCAL · HORS-LIGNE · SANS RIPOSTE</div>
  </header>

  {empty_note}

  <section class="grid kpis" aria-label="Indicateurs">
    <div class="card"><span class="kpi-value">{snapshot.total_events}</span><span class="kpi-label">Événements</span></div>
    <div class="card"><span class="kpi-value">{snapshot.events_with_detections}</span><span class="kpi-label">Images avec détection</span></div>
    <div class="card"><span class="kpi-value">{snapshot.total_detections}</span><span class="kpi-label">Détections brutes</span></div>
    <div class="card"><span class="kpi-value">{len(snapshot.alerts)}</span><span class="kpi-label">Alertes d'affichage</span></div>
    <div class="card"><span class="kpi-value">{len(snapshot.sources)}</span><span class="kpi-label">Sources</span></div>
  </section>

  <section class="grid two">
    <article class="card">
      <h2>Classes (libellés bruts du modèle)</h2>
      <table><thead><tr><th>Classe</th><th>Détections</th></tr></thead><tbody>{counts_rows}</tbody></table>
    </article>
    <article class="card alert-card">
      <h2>Règles d'alerte</h2>
      <p><strong>{_e(labels)}</strong></p>
      <p class="meta">Confiance d'affichage ≥ {snapshot.alert_confidence:.2f}. Filtre opérationnel, pas seuil d'acceptation validé.</p>
      <p class="meta">Une alerte n'est jamais une certitude. Aucune action automatique. Opérateur humain seul décisionnaire.</p>
    </article>
  </section>

  <section class="card alert-card" style="margin-top:1rem">
    <h2>Alertes défensives ({len(snapshot.alerts)})</h2>
    <div style="overflow-x:auto">
      <table>
        <thead><tr><th>Horodatage</th><th>Source</th><th>Image</th><th>Classe</th><th>Confiance</th><th>Piste</th><th>Bbox</th></tr></thead>
        <tbody>{alert_rows}</tbody>
      </table>
    </div>
  </section>

  <section class="card" style="margin-top:1rem">
    <h2>Derniers événements (<span id="event-count">{len(snapshot.recent_events)}</span> / {len(snapshot.recent_events)})</h2>
    <div class="controls" aria-label="Filtres locaux">
      <label>Recherche <input id="filter-text" type="search" placeholder="source, classe, bbox..." oninput="applyFilters()"></label>
      <label>Classe <select id="filter-label" onchange="applyFilters()"><option value="">toutes</option>{label_options}</select></label>
      <label>Source <select id="filter-source" onchange="applyFilters()"><option value="">toutes</option>{source_options}</select></label>
      <label>Confiance min <input id="filter-conf" type="number" min="0" max="1" step="0.05" value="0" oninput="applyFilters()"></label>
      <label class="check"><input id="filter-alerts" type="checkbox" onchange="applyFilters()"> alertes seulement</label>
      <button type="button" onclick="resetFilters()">Réinitialiser</button>
    </div>
    <div style="overflow-x:auto">
      <table id="events-table">
        <thead><tr><th>Horodatage</th><th>Source</th><th>Image</th><th>Détections</th></tr></thead>
        <tbody id="events-body">{event_rows}</tbody>
      </table>
    </div>
    <noscript><p class="meta">JS désactivé : tableau complet affiché, filtres indisponibles. Aucune ressource externe requise.</p></noscript>
  </section>

  <div class="notice">{_e(ETHICAL_NOTICE)}</div>
  <footer>DoomBreaker v0.1 · interface locale · aucune désignation de cible · aucune contre-mesure · aucun appel réseau · <code>docs/ethique.md</code></footer>
</main>
<script>
function applyFilters() {{
  const q = document.getElementById('filter-text').value.trim().toLowerCase();
  const label = document.getElementById('filter-label').value;
  const source = document.getElementById('filter-source').value;
  const minConf = parseFloat(document.getElementById('filter-conf').value || '0');
  const alertsOnly = document.getElementById('filter-alerts').checked;
  let shown = 0;
  document.querySelectorAll('#events-body tr[data-search]').forEach(row => {{
    const okQ = !q || row.dataset.search.includes(q);
    const okLabel = !label || (row.dataset.labels || '').split(' ').includes(label);
    const okSource = !source || row.dataset.source === source;
    const okConf = (parseFloat(row.dataset.maxConf || '0') >= minConf) || (!row.dataset.hasDetection && minConf <= 0);
    const okAlert = !alertsOnly || row.dataset.isAlert === '1';
    const visible = okQ && okLabel && okSource && okConf && okAlert;
    row.style.display = visible ? '' : 'none';
    if (visible) shown++;
  }});
  document.getElementById('event-count').textContent = shown;
}}
function resetFilters() {{
  document.getElementById('filter-text').value = '';
  document.getElementById('filter-label').value = '';
  document.getElementById('filter-source').value = '';
  document.getElementById('filter-conf').value = '0';
  document.getElementById('filter-alerts').checked = false;
  applyFilters();
}}
</script>
</body>
</html>
"""


def _render_event_row(event: Event, *, is_alert: bool) -> str:
    """Ligne d'événement filtrable, sans donnée externe ni HTML non échappé."""
    detection_text = ", ".join(_detection_summary(d) for d in event.detections) if event.detections else "aucune détection"
    labels = " ".join(sorted({d.label for d in event.detections}))
    max_conf = max((d.confidence for d in event.detections), default=0.0)
    source = _e(event.source)
    search = _e(" ".join([
        event.source,
        str(event.frame),
        _fmt_time(event.timestamp),
        detection_text,
        labels,
    ]).lower())
    return (
        "<tr"
        f" data-search=\"{search}\""
        f" data-labels=\"{_e(labels.lower())}\""
        f" data-source=\"{source}\""
        f" data-max-conf=\"{max_conf:.6f}\""
        f" data-has-detection=\"{1 if event.detections else 0}\""
        f" data-is-alert=\"{1 if is_alert else 0}\""
        ">"
        f"<td>{_e(_fmt_time(event.timestamp))}</td>"
        f"<td>{source}</td>"
        f"<td>{event.frame}</td>"
        f"<td>{_e(detection_text)}</td>"
        "</tr>"
    )


__all__ = [
    "Alert",
    "DashboardSnapshot",
    "DEFAULT_ALERT_CONFIDENCE",
    "DEFAULT_ALERT_LABELS",
    "DEFAULT_RECENT",
    "ETHICAL_NOTICE",
    "build_snapshot",
    "collect_alerts",
    "load_events",
    "render_html",
    "render_text",
    "snapshot_from_log",
]
