# v1 — mesures brutes et limites du protocole

Date : 2026-11-30 (run local v1 20 epochs). Toutes les valeurs ci-dessous sont celles produites par les
scripts, sans correction ni sélection a posteriori.

## Protocole réellement exécuté

- Jeu de test figé : `test_split.sha256` = `104cb38093e4d0c02d3b9bde446eea1647fe371cb846379f8b802527b923748f`, 214 images / 216 instances, **uniquement des drones** (source Zenodo).
- Entraînement : YOLOv8n initialisé depuis `model/weights/yolov8n.pt`, **20 époques** au total à 320 px, graine 42, CPU 2 cœurs. Le meilleur checkpoint est sélectionné sur `val`. Poids initiaux `yolov8n.pt` obtenus manuellement avec autorisation utilisateur ; poids entraînés `doombreaker_v1.pt` **non versionnés**.
- Évaluation : `python3 -m doombreaker.model.evaluate --imgsz 320 --batch 16`, sur le split `test` figé, sans ajustement de seuil.
- Aucune image de test n'est présente en train/val (vérification par empreinte SHA-256 des fichiers). Les poids ne sont pas versionnés (`*.pt` ignoré).

## Résultats bruts sur le test figé (`metriques.json`)

| Mesure | Valeur |
|---|---|
| Précision (box) | 0,91494 |
| Rappel (box) | 0,80556 |
| mAP50 | 0,87175 |
| mAP50-95 | 0,48074 |

La matrice de confusion est fournie dans `matrice_confusion.csv` et
`matrice_confusion.png` (6 classes + fond).

## Réserve importante sur ce 0,87

Le test est **propre au sens du fichier** (aucune image identique entre les
splits), mais il n'est **pas indépendant au sens de la scène** :

- 182 images de test sur 214 proviennent d'un préfixe vidéo `DJI_…` également
  présent dans le jeu d'entraînement ;
- 198 sur 214 si l'on inclut aussi la validation ;
- le découpage Zenodo/Roboflow a donc été fait image par image et non vidéo par
  vidéo. Des images voisines d'une même séquence peuvent se ressembler fortement.

Ce chiffre mesure donc surtout la détection de drones dans des conditions très
proches de celles vues à l'entraînement. **Il ne doit pas être présenté comme une
généralisation à de nouvelles vidéos.** Un protocole par vidéo (groupes
disjoints) reste à mettre en place pour une mesure opposable.

## Mesures de validation par classe — historique v1 5 époques (checkpoint sélectionné sur `val`)

Ces valeurs proviennent du premier run v1 5 époques ; elles ne sont pas régénérées pour le run 20 epochs et ne sont pas indépendantes.

627 images, 1258 instances, 320 px. La validation a servi à choisir le
checkpoint : ces valeurs ne sont pas indépendantes non plus.

| Classe | Images | Instances | Précision | Rappel | mAP50 | mAP50-95 |
|---|---:|---:|---:|---:|---:|---:|
| drone | 429 | 429 | 0,674 | 0,786 | 0,796 | 0,434 |
| bird | 7 | 32 | 1,000 | 0,000 | 0,029 | 0,007 |
| airplane | 1 | 1 | 0,000 | 0,000 | 0,008 | 0,002 |
| person | 121 | 465 | 0,518 | 0,303 | 0,323 | 0,172 |
| vehicle | 35 | 137 | 0,348 | 0,175 | 0,156 | 0,083 |
| false_positive | 87 | 194 | 0,326 | 0,057 | 0,120 | 0,070 |
| **toutes** | 627 | 1258 | 0,478 | 0,220 | 0,239 | 0,128 |

## Ce que la v1 sait faire, et ce qu'elle ne sait pas encore faire

- **Drones** : détection effective et stable dans le domaine Zenodo (mAP50 0,872
  sur le test figé run 20 epochs, rappel 0,806). C'est la seule
  classe réellement mesurée sur le test.
- **Personnes** : détection partielle historique (mAP50 0,32, rappel 0,30 en validation run 5 epochs).
- **Véhicules** : faible historique (mAP50 0,16, rappel 0,18, validation run 5 epochs).
- **Oiseaux / avions** : non démontré (1 à 7 images de validation, rappel nul).
- **Réduction des fausses alertes** : pas encore acquise. La classe
  `false_positive` a un rappel de 0,057 et un mAP50 de 0,12 en validation, et
  aucune image de cette classe n'existe dans le test figé. La v1 ne peut donc
  pas revendiquer de filtrage fiable des fausses alertes.

Orientations pour une v2 : découpage train/val/test **par vidéo**, jeu de test
contenant toutes les classes, et davantage d'exemples oiseaux/avions et
`false_positive` avant toute revendication de réduction de fausses alertes.
