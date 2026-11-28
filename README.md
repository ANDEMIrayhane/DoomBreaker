# DoomBreaker

> Système défensif **low-cost** de détection précoce de drones — **usage civil et humanitaire uniquement**.

**État : v0.1 — module `vision` v1 livré.** Capture caméra, détection YOLO locale, suivi d'objets et journal d'événements sont implémentés. Les modules `model` (entraînement) et `interface` (dashboard) restent à construire.

## ⚠️ Avertissement d'usage défensif

DoomBreaker est un outil de **détection** et de **conscience situationnelle**. Il observe et signale une présence ; il n'agit pas sur l'aéronef.

**Usages prévus :**
- protection de sites civils ou humanitaires (hôpitaux, camps, entrepôts logistiques, événements) ;
- sécurité aérienne civile et prévention des intrusions ;
- recherche, formation et évaluation dans un cadre légal.

**Lignes rouges — strictement hors périmètre :**
- brouillage radio ou GNSS, leurrage GPS, prise de contrôle ou interception d'aéronefs ;
- tout mécanisme létal ou cinétique, et toute autonomie de riposte ;
- surveillance ou identification de personnes, biométrie, profilage ;
- usage militaire ou offensif, ou toute application interdite par le droit applicable.

La mise en œuvre doit rester **proportionnée, transparente et conforme au droit local** (aviation, protection des données, vie privée). Le choix de déployer DoomBreaker relève de la seule responsabilité de son utilisateur. Voir [`doombreaker/docs/ethique.md`](doombreaker/docs/ethique.md).

## Vision

Rendre accessible à des acteurs civils et humanitaires disposant de peu de moyens une **alerte précoce fiable** en présence d'un drone, à partir de composants courants (caméras USB/IP, calculateurs edge type Raspberry Pi ou Jetson Nano) et de modèles de vision par ordinateur entraînables et exportables.

Le projet privilégie :

- **la sobriété** : coût matériel réduit, consommation maîtrisée, exécution en périphérie ;
- **la transparence** : détections explicables, journaux d'événements, métriques mesurées ;
- **la réversibilité** : aucun effet sur l'environnement, aucune action automatique sur un tiers.

## Périmètre v0.1

### Inclus

- capture d'un flux vidéo (caméra locale ou flux IP) — `doombreaker/vision/` ;
- détection d'objets de type drone via un modèle YOLO, avec export de modèle — `doombreaker/model/` ;
- tableau de bord d'affichage des événements et des alertes — `doombreaker/interface/` ;
- protocole de test, critères de mesure et cadre éthique — `doombreaker/docs/` ;
- suite de tests automatisés — `doombreaker/tests/`.

### Explicitement exclu

- contre-mesures actives (brouillage, leurrage, interception, neutralisation) ;
- intégration avec des systèmes d'armes ou de contrainte ;
- reconnaissance faciale, suivi de personnes ou collecte de données personnelles ;
- décision automatique de riposte, qu'elle qu'en soit la nature ;
- collecte ou publication de jeux de données réels non anonymisés.

## Arborescence

```text
.
├── doombreaker/
│   ├── vision/
│   │   ├── __main__.py   # CLI : python -m doombreaker.vision
│   │   ├── camera.py     # webcam / vidéo locale + reconnexion
│   │   ├── detector.py   # YOLO chargé depuis le disque
│   │   ├── tracker.py    # suivi IoU, identifiants stables
│   │   ├── events.py     # Detection, Event, journal JSONL
│   │   └── __init__.py
│   ├── model/
│   │   └── weights/      # modèles locaux, non versionnés
│   ├── interface/        # dashboard tactique (à implémenter)
│   ├── data/             # données locales, non versionnées
│   ├── docs/             # cadrage, protocole de test, éthique
│   └── tests/            # tests automatisés
├── logs/                 # events.jsonl, non versionné
├── LICENSE               # Apache-2.0
└── README.md
```

## Utilisation

### Installation

```bash
python3 -m pip install opencv-python ultralytics pytest
```

### Modèle

Placez un fichier de poids **local** dans `doombreaker/model/weights/` (par exemple `yolov8n.pt`, modèle COCO pré-entraîné en attendant un modèle dédié). Le chemin est paramétrable via `--model`. Le programme n'effectue **aucun téléchargement** et n'accepte aucune source réseau : récupérez le modèle manuellement une seule fois, puis déposez-le dans ce dossier.

### Jeux de données (v1)

La liste autorisée est dans [`doombreaker/model/sources.yaml`](doombreaker/model/sources.yaml) : **seules les entrées avec `download: true` sont récupérées**.

| Dataset | Licence | Format | Classes conservées | Séparation | Images |
|---|---|---|---|---|---|
| Visual drone detection (Zenodo) | CC BY 4.0 * | YOLO | drone | train / val / test | 1502 / 429 / 214 |
| COCO 2017 val | annotations CC BY 4.0, images Flickr * | COCO JSON | bird, airplane, person, vehicle, false_positive | val réparti 80/20 | 853 |

\* Notes de licence détaillées dans `sources.yaml` : conflit entre la fiche Zenodo (CC BY 4.0) et le `data.yaml` intégré (Roboflow « Private »), et filtre des images COCO aux licences 4/7/8 compatibles avec Apache-2.0.

```bash
python3 -m doombreaker.model.prepare_data --dry-run   # affiche la liste sans télécharger
python3 -m doombreaker.model.prepare_data             # télécharge puis fusionne
```

Résultat : `doombreaker/data/merged/` avec `train/`, `val/`, `test/`, `data.yaml` et `manifest.json`. Les archives restent en cache dans `doombreaker/data/raw/`. Tout ce contenu est **non versionné** (voir `.gitignore`).

### Lancer la détection

```bash
# Webcam index 0
python3 -m doombreaker.vision --source 0

# Vidéo locale (sans caméra), 20 images max, seuil de confiance 0,4
python3 -m doombreaker.vision --source chemin/video.mp4 --confidence 0.4 --max-frames 20
```

Options utiles : `--model`, `--confidence`, `--iou`, `--device`, `--width/--height/--fps`, `--log`, `--iou-track`, `--max-age`, `--reconnect-attempts`, `--quiet`.

Chaque image produit une ligne sur la sortie standard et un événement dans `logs/events.jsonl` :

```json
{"id": "…", "timestamp": "2026-11-27T12:00:00+00:00", "source": "0", "frame": 0, "detections": [{"label": "person", "confidence": 0.87, "bbox": [120.0, 44.0, 310.0, 402.0], "timestamp": "2026-11-27T12:00:00+00:00", "track_id": 1}]}
```

Le champ `label` est la classe brute fournie par YOLO : aucune désignation de cible, aucune action automatique. Si le flux caméra tombe, une reconnexion est tentée automatiquement (`--reconnect-attempts`, `--reconnect-delay`).

### Tests

```bash
python3 -m pytest doombreaker/tests -q
```

Les tests couvrent `events.py` et `tracker.py` et ne nécessitent ni caméra ni modèle.

### Confidentialité

Entrées et sorties restent sur la machine : aucun appel réseau, aucun envoi d'image, journal local uniquement. Données, modèles et journaux ne sont **pas versionnés** (voir `.gitignore`).

## Licence

Distribué sous licence [Apache-2.0](LICENSE). La licence autorise l'usage du code mais n'autorise pas un usage contraire au droit applicable ni aux restrictions décrites ci-dessus.
