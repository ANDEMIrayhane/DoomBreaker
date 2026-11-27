# DoomBreaker

> Système défensif **low-cost** de détection précoce de drones — **usage civil et humanitaire uniquement**.

**État : v0.1 — ossature initiale.** Ce dépôt contient la structure du projet. Aucune capacité de détection opérationnelle n'est encore livrée.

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
│   ├── vision/       # capture et détection
│   ├── model/        # entraînement et export YOLO
│   ├── interface/    # dashboard tactique (affichage et alertes)
│   ├── data/         # données locales, non versionnées (voir .gitignore)
│   ├── docs/         # cadrage, protocole de test, éthique
│   └── tests/        # tests automatisés
├── LICENSE           # Apache-2.0
└── README.md
```

## Démarrage

La structure est en place ; l'environnement de développement et les dépendances seront ajoutés dans une prochaine itération.

Prérequis envisagés : Python 3.11+, PyTorch/Ultralytics (entraînement), OpenCV (capture), un calculateur edge pour le déploiement cible.

Les données, modèles entraînés et fichiers d'environnement ne sont **pas versionnés** : voir `.gitignore`.

## Licence

Distribué sous licence [Apache-2.0](LICENSE). La licence autorise l'usage du code mais n'autorise pas un usage contraire au droit applicable ni aux restrictions décrites ci-dessus.
