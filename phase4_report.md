# DoomBreaker Phase 4 — Drone Detection Engine

Date : 11 décembre 2026  
Branche : `feature/v3-drone-detection`

## Résultat technique

Le dépôt contient maintenant un moteur spécialisé de détection défensive de drones. Il réutilise `Detector`, `VisionPipeline`, le tracker et le journal JSONL existants. L'acquisition, la détection, le suivi et la journalisation restent séparés.

Le moteur n'ajoute aucune action sur un aéronef. Il observe, classe les résultats et les signale.

## Composants développés

- `doombreaker/vision/drone_engine.py` ajoute `DroneDetectionEngine` et `DroneDetectionConfig`. L'adaptateur respecte le contrat `detect(frame)` de `VisionPipeline`.
- `doombreaker/vision/events.py` conserve dans chaque détection un champ `assessment` optionnel. Les anciennes lignes JSONL restent lisibles.
- `doombreaker/model/profiles.py` charge un profil JSON local associé à un poids. Aucun profil distant n'est récupéré.
- `doombreaker/app/services.py` construit l'adaptateur spécialisé à partir du poids et de son profil.
- `doombreaker/app/desktop.py` utilise cet adaptateur pour Live Vision, Image Analysis et Model Laboratory. Le statut de chaque détection est visible dans les tableaux.
- `doombreaker/model/metrics.py` fournit IoU, précision, rappel, F1 et mAP@IoU calculés sur des prédictions et annotations fournies par l'opérateur.
- `doombreaker/model/runtime.py` mesure FPS, latence et allocations Python observées avec `tracemalloc` sur une séquence réelle fournie à la fonction.
- `doombreaker/model/evaluate.py` écrit maintenant aussi le F1 calculé à partir de la précision et du rappel mesurés par Ultralytics.

## Statuts de détection

Le moteur conserve toutes les détections du modèle et ajoute un statut explicite :

- `confirmed` : classe cible et score supérieur ou égal à `0.70` ;
- `uncertain` : classe cible et score compris entre `0.35` et `0.70` ;
- `potential_false_positive` : classe hors cible ou score inférieur à `0.35`.

Ces seuils décrivent une règle opérationnelle configurable. Ils ne constituent pas une validation de reconnaissance sur le terrain.

## Profils de poids locaux

Un profil facultatif peut être placé à côté d'un poids sous l'un des noms suivants :

```text
specialized.pt.doombreaker.json
specialized.doombreaker.json
```

Exemple :

```json
{
  "name": "Drone local VisDrone adapté",
  "task": "object_detection",
  "target_labels": ["drone"],
  "dataset": "nom du jeu évalué",
  "license": "licence vérifiée",
  "source_url": "https://exemple.invalid/source",
  "evaluation_status": "not_evaluated"
}
```

Le bouton **Charger et afficher les classes** de Model Laboratory charge le poids local dans un worker Qt et affiche les classes réellement exposées par le backend. Un modèle sans profil reste utilisable, mais il apparaît comme `profil: non défini` et utilise les libellés cibles par défaut `drone` et `uav`.

## Choix du modèle et des données

Aucun poids spécialisé n'est présent dans le dépôt et aucun téléchargement n'a été lancé pendant cette phase. La sélection retenue est donc une architecture, pas une déclaration de performance : un poids spécialisé local peut être utilisé immédiatement s'il respecte le contrat Ultralytics et possède ses informations de licence.

VisDrone est utile pour les petits objets et les scènes aériennes. Son dépôt officiel décrit 288 clips, 261 908 frames, 10 209 images fixes et plus de 2,6 millions de boîtes. La configuration de détection documentée par Ultralytics contient 8 629 images et 10 classes, dont aucune classe `drone`. VisDrone ne suffit donc pas seul pour entraîner le détecteur sol-air recherché.

Anti-UAV correspond davantage à l'objectif. Son dépôt officiel fournit une tâche de découverte, détection et suivi de UAV sur vidéos RGB et infrarouges, avec des séquences annotées et des indicateurs de visibilité. Le code du dépôt est sous MIT, mais les conditions propres aux données doivent être vérifiées séparément. Sa pile recommandée et ses volumes de données dépassent l'intégration CPU légère de cette phase.

Le jeu Long-Range Drone Detection de Drexel est pertinent pour la longue portée, mais son accès est actuellement suspendu. Sa page mentionne CDLA-Permissive-2.0, une restriction d'export américaine et l'interdiction de redistribuer les données.

La documentation Ultralytics indique des licences AGPL-3.0 ou Enterprise pour son logiciel et ses modèles. Toute distribution de DoomBreaker avec des composants Ultralytics doit donc faire l'objet d'une vérification juridique adaptée au mode de diffusion.

Sources :

- [VisDrone-Dataset](https://github.com/VisDrone/VisDrone-Dataset)
- [Ultralytics — VisDrone](https://docs.ultralytics.com/datasets/detect/visdrone)
- [VisDrone — DroneVehicle](https://github.com/VisDrone/DroneVehicle)
- [Anti-UAV officiel](https://github.com/ZhaoJ9014/Anti-UAV)
- [Long-Range Drone Detection Dataset — Drexel iMAPLE](https://research.coe.drexel.edu/ece/imaple/long-range-drone-detection-dataset/)
- [Documentation Ultralytics et licences](https://docs.ultralytics.com/)

## Fonctionnalités opérationnelles

- Un modèle local `.pt`, `.onnx` ou `.engine` peut être sélectionné dans Model Laboratory.
- Live Vision transmet les images au moteur spécialisé via `VisionPipeline`, avec tracking, journalisation et affichage des statuts.
- Image Analysis charge le modèle et exécute l'inférence dans un worker Qt séparé.
- Les boîtes, classes, scores et statuts sont visibles dans l'interface.
- Les événements JSONL conservent le statut d'assessment.
- Les seuils du moteur sont déterministes et les détections hors classe cible restent visibles comme faux positifs potentiels.
- Le fonctionnement CPU reste le chemin par défaut. Aucun téléchargement automatique n'est ajouté.

## Tests et mesures

Commande exécutée :

```text
QT_QPA_PLATFORM=offscreen python3 -m pytest -q
```

Résultat : **48 tests passés**.

Les tests couvrent les 42 tests de Phase 3, le round-trip du nouveau champ d'assessment, les trois statuts, la validation des seuils, le chargement d'un profil local, IoU, précision, rappel, F1, mAP et la mesure runtime sans temporisation artificielle.

Aucune performance de détection sur un modèle réel n'est déclarée. Aucun poids spécialisé, dataset complet, webcam, flux RTSP ou matériel Windows n'était disponible dans cet environnement. Les FPS et latences produits par `VisionPipeline` et `measure_detector` sont des mesures techniques de la séquence effectivement fournie ; ils ne décrivent pas la qualité de reconnaissance.

## Points encore partiels

- La qualité de reconnaissance drone doit être mesurée sur un jeu sol-air annoté et sous un protocole fixe.
- Le calcul de mémoire fourni mesure les allocations Python tracées. Il ne remplace pas une mesure de RSS native ou de VRAM sur Windows.
- L'intégration d'Anti-UAV RGB/IR, le tiling haute résolution et l'entraînement spécialisé restent des travaux ultérieurs.
- Les seuils `0.35` et `0.70` sont des valeurs opérationnelles initiales. Ils devront être calibrés sur validation et documentés avec une courbe précision-rappel.
- La licence des poids et des datasets doit être vérifiée avant redistribution.

## Lancement

Installer les dépendances existantes :

```powershell
python -m pip install -e ".[all]"
```

Lancer le Control Center :

```powershell
python -m doombreaker.app
```

Déposer ensuite un poids local dans `doombreaker/model/weights/` ou dans un répertoire configuré. Sélectionner le poids dans Model Laboratory, ajouter éventuellement son sidecar `.doombreaker.json`, charger ses classes, puis utiliser Image Analysis ou Live Vision. Aucun modèle n'est téléchargé automatiquement.
