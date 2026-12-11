# DoomBreaker

> Système défensif **low-cost** de détection précoce de drones — **usage civil et humanitaire uniquement**.

**État : v0.1 — modules `vision`, `model` et `interface` livrés.** Capture caméra, détection YOLO locale, suivi d'objets, journal d'événements, chaîne d'entraînement (données → fusion → entraînement → évaluation) et tableau de bord local (événements + alertes défensives, hors-ligne) sont implémentés.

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
- reconnaissance faciale ou suivi de personnes sans mise à jour explicite de `doombreaker/docs/ethique.md`, besoin de sécurité documenté, proportionnalité et cadre légal ;
- décision automatique de riposte, qu'elle qu'en soit la nature ;
- collecte ou publication de jeux de données réels non anonymisés.

## Arborescence

```text
.
├── doombreaker/
│   ├── vision/
│   │   ├── __main__.py   # CLI : python -m doombreaker.vision
│   │   ├── camera.py     # webcam / vidéo locale / RTSP + reconnexion
│   │   ├── detector.py   # YOLO chargé depuis le disque
│   │   ├── tracker.py    # suivi IoU, identifiants stables
│   │   ├── events.py     # Detection, Event, journal JSONL
│   │   ├── pipeline.py   # acquisition → détection → tracking → événements
│   │   └── __init__.py
│   ├── model/
│   │   ├── datasets.py   # téléchargement et fusion depuis sources.yaml
│   │   ├── sources.yaml  # liste explicite des datasets et licences
│   │   ├── prepare.py    # conversion YOLO et mapping des 6 classes
│   │   ├── train.py      # entraînement Ultralytics, graine fixe
│   │   ├── evaluate.py   # précision, rappel, mAP50, matrice de confusion
│   │   └── weights/      # poids locaux, non versionnés
│   ├── interface/        # tableau de bord local : événements + alertes défensives (texte/HTML, hors-ligne)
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
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# Windows cmd.exe : .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -e ".[vision,training,dev]"
```

Le paquet de base ne charge ni OpenCV ni Ultralytics à l'import. Les options
`vision`, `training`, `desktop` et `dev` ajoutent respectivement les dépendances
nécessaires. Pour une installation complète avec l'interface desktop, utiliser
`python -m pip install -e ".[all]"`.

Les tests se lancent depuis la racine du dépôt :

```bash
python -m pytest
```

Le développement de la v2 introduit des contrats internes sans dépendance
matérielle dans `doombreaker/core/`. Ils séparent les adaptateurs de capture,
de détection, de traitement facial et de registre de modèles. Le traitement
facial reste hors service tant que son module dédié n'est pas implémenté.

### Control Center desktop

La Phase 3 ajoute une application PySide6 réellement connectée aux services
locaux :

```bash
python -m pip install -e ".[all]"
python -m doombreaker.app
# ou
doombreaker-desktop
```

Sous Windows, `scripts\\install_windows.ps1` crée `.venv` et installe les
dépendances. Le lancement se fait ensuite avec `scripts\\run_desktop.bat`.

La navigation contient Dashboard, Live Vision, Image Analysis, Face Processing,
Model Laboratory, Dataset Laboratory, Events & Alerts et System Settings.
Live Vision utilise `VisionPipeline` dans un worker Qt séparé et accepte une
webcam, une vidéo locale ou un flux RTSP/RTSPS. Image Analysis charge le
détecteur local et exécute l'inférence dans un worker Qt séparé, puis affiche
les boîtes, classes et scores dans un tableau et permet l'export de l'image
annotée. Face Processing exécute aussi la détection et le floutage ponctuel
hors du thread graphique, sans identification.

Model Laboratory peut charger le modèle local sélectionné et afficher les
classes réellement exposées par ses poids. Le chargement n'est pas simulé et
aucun fichier distant n'est récupéré automatiquement.

Les modèles sont recherchés localement dans `doombreaker/model/weights/` et
aucun téléchargement automatique n'est effectué. Les datasets de la page
Dataset Laboratory sont copiés depuis le disque local. La configuration est
persistée en JSON dans `%LOCALAPPDATA%\\DoomBreaker` sous Windows, ou dans
`~/.doombreaker` ailleurs. Le mode CPU est le choix par défaut.

La fenêtre et les services desktop sont testés sans webcam ni poids YOLO réel.
La mesure de détection sur matériel Windows et l'interface avec un modèle réel
restent à valider sur une machine équipée de ces ressources.

### Moteur spécialisé de détection de drones (Phase 4)

La branche `feature/v3-drone-detection` ajoute `DroneDetectionEngine`, compatible
avec `VisionPipeline`. Il conserve les détections du modèle et leur attribue un
statut opérationnel : `confirmed`, `uncertain` ou `potential_false_positive`.
Ces statuts sont basés sur la classe et le score du modèle ; ils ne remplacent
pas une évaluation sur un jeu sol-air annoté.

Les poids restent locaux. Un profil facultatif peut être placé à côté d'un
poids sous `specialized.pt.doombreaker.json` ou
`specialized.doombreaker.json` :

```json
{
  "name": "Drone local",
  "target_labels": ["drone"],
  "dataset": "jeu évalué",
  "license": "licence vérifiée",
  "evaluation_status": "not_evaluated"
}
```

Model Laboratory charge les classes dans un worker Qt et affiche le profil
local. Les modules `doombreaker.model.metrics` et
`doombreaker.model.runtime` préparent les mesures de précision, rappel, F1,
mAP, FPS, latence et allocations Python sur des données fournies localement.

### Jeux de données et entraînement (v1)

La liste autorisée est dans [`doombreaker/model/sources.yaml`](doombreaker/model/sources.yaml) : **seules les entrées avec `download: true` sont récupérées**, et toute entrée sans licence fait échouer la chaîne.

| Dataset | Licence | Format | Classes conservées | Séparation | Images |
|---|---|---|---|---|---|
| Visual drone detection (Zenodo) | CC BY 4.0 * | YOLO | drone | train / val / test | 1502 / 429 / 214 |
| COCO 2017 val | annotations CC BY 4.0, images Flickr * | COCO JSON | bird, airplane, person, vehicle, false_positive | val réparti 80/20 | 853 |

\* Notes de licence détaillées dans `sources.yaml` : conflit entre la fiche Zenodo (CC BY 4.0) et le `data.yaml` intégré (Roboflow « Private »), et filtre des images COCO aux licences 4/7/8 compatibles avec Apache-2.0.

```bash
python3 -m pip install ultralytics        # nécessaire uniquement pour train / evaluate

python3 -m doombreaker.model.datasets --dry-run    # affiche la liste sans télécharger
python3 -m doombreaker.model.datasets              # télécharge, extrait et fusionne
python3 -m doombreaker.model.prepare --dry-run     # affiche le plan de conversion
python3 -m doombreaker.model.prepare               # convertit en YOLO et fige le test
python3 -m doombreaker.model.train --dry-run       # vérifie les garde-fous
python3 -m doombreaker.model.train --epochs 50     # entraîne avec la graine fixe 42
python3 -m doombreaker.model.evaluate              # métriques et matrice de confusion
```

Le jeu fusionné est dans `doombreaker/data/merged/` (`train/`, `val/`, `test/`, `data.yaml`, `manifest.json`) ; les archives sont en cache dans `doombreaker/data/raw/`. **Toutes les données brutes et fusionnées sont non versionnées** (voir `.gitignore`).

Le jeu de test est généré une seule fois : son empreinte SHA-256 est enregistrée dans [`doombreaker/docs/resultats/test_split.sha256`](doombreaker/docs/resultats/test_split.sha256). `train.py` vérifie cette empreinte, fournit un `data.yaml` sans clé `test` et refuse tout chevauchement d'images entre train/val et le test. `evaluate.py` vérifie la même empreinte avant de mesurer précision, rappel, mAP50 et mAP50-95, puis écrit `metriques.json`, `matrice_confusion.csv` et `matrice_confusion.png` dans `doombreaker/docs/resultats/`.

Les poids initiaux doivent être déposés localement dans `doombreaker/model/weights/` (par exemple `yolov8n.pt`) : aucun téléchargement de modèle n'est effectué. Les poids entraînés y sont sauvegardés sous `doombreaker_v1.pt`. Pour la détection en direct, le chemin est paramétrable via `--model`.

Résultats mesurés de la v1 et limites du protocole : [`doombreaker/docs/resultats/limites_v1.md`](doombreaker/docs/resultats/limites_v1.md). Le test ne contient que des drones et 182 de ses 214 images proviennent de vidéos déjà vues en entraînement : le mAP50 mesuré n'est pas une preuve de généralisation.

### Lancer la détection

```bash
# Webcam index 0
python3 -m doombreaker.vision --source 0

# Vidéo locale (sans caméra), 20 images max, seuil de confiance 0,4
python3 -m doombreaker.vision --source chemin/video.mp4 --confidence 0.4 --max-frames 20

# Flux RTSP, avec reconnexion configurée par les options dédiées
python3 -m doombreaker.vision --source rtsp://camera.example/live --reconnect-attempts 5
```

Options utiles : `--model`, `--confidence`, `--iou`, `--device`, `--width/--height/--fps`, `--log`, `--iou-track`, `--max-age`, `--reconnect-attempts`, `--reconnect-delay`, `--quiet`.

Les sources acceptées sont un index de webcam, un fichier vidéo local ou une
URL `rtsp://`/`rtsps://`. Les flux réseau ne sont ouverts que lorsque
l'opérateur les configure explicitement.

La boucle de traitement est implémentée dans `doombreaker.vision.pipeline`.
Le modèle YOLO est construit une seule fois avant la séquence. Chaque image
valide est normalisée, détectée, suivie et écrite sous forme d'événement
structuré. `--display` ajoute les bounding boxes, scores et identifiants de
tracking dans une fenêtre OpenCV. La sortie finale indique le nombre d'images,
le FPS mesuré et la latence moyenne ; ces mesures décrivent le pipeline
technique et ne constituent pas une mesure de qualité de reconnaissance.

Chaque image produit une ligne sur la sortie standard et un événement dans `logs/events.jsonl` :

```json
{"id": "…", "timestamp": "2026-11-27T12:00:00+00:00", "source": "0", "frame": 0, "detections": [{"label": "person", "confidence": 0.87, "bbox": [120.0, 44.0, 310.0, 402.0], "timestamp": "2026-11-27T12:00:00+00:00", "track_id": 1}]}
```

Le champ `label` est la classe brute fournie par YOLO : aucune désignation de cible, aucune action automatique. Si le flux caméra tombe, une reconnexion est tentée automatiquement (`--reconnect-attempts`, `--reconnect-delay`).

### Tableau de bord (`interface`)

Affiche les événements du journal local et des **alertes défensives** (aucun réseau, aucune action automatique ; **une alerte n'est pas une certitude**, l'opérateur humain reste seul décisionnaire ; ce module n'ajoute ni reconnaissance ni suivi, ni désignation de cible). Sortie texte terminal ou **HTML statique autonome**.

```bash
# Texte terminal
python3 -m doombreaker.interface --log logs/events.jsonl

# N derniers événements
python3 -m doombreaker.interface --log logs/events.jsonl --recent 10

# HTML statique autonome (CSS inline, aucune ressource externe)
python3 -m doombreaker.interface --log logs/events.jsonl --format html --out dashboard.html

# Réglages d'affichage des alertes (filtre d'affichage, PAS un seuil d'acceptation validé ; voir docs/protocole_test.md)
python3 -m doombreaker.interface --log logs/events.jsonl --alert-label drone --alert-confidence 0.6
```

Sans `--out`, la sortie va sur la sortie standard. Journal absent → tableau de bord vide, sans erreur. API Python : `snapshot_from_log`, `build_snapshot`, `render_text`, `render_html`, `Alert`, `DashboardSnapshot` dans `doombreaker.interface`.

### Tests

```bash
python3 -m pytest doombreaker/tests -q
```

Les tests couvrent `events.py`, `tracker.py` et `interface/` et ne nécessitent ni caméra ni modèle.

### Confidentialité

Entrées et sorties restent sur la machine : aucun appel réseau, aucun envoi d'image, journal local uniquement. Données, modèles et journaux ne sont **pas versionnés** (voir `.gitignore`).

## Licence

Distribué sous licence [Apache-2.0](LICENSE). La licence autorise l'usage du code mais n'autorise pas un usage contraire au droit applicable ni aux restrictions décrites ci-dessus.
