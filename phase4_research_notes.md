# Phase 4 — recherche initiale sur les modèles spécialisés

## Décision de conception

Aucun poids spécialisé n'est téléchargé ou ajouté automatiquement. Le moteur Phase 4 doit charger uniquement des fichiers locaux et distinguer le profil du modèle, son format et son statut d'évaluation.

Le choix initial est de conserver l'adaptateur Ultralytics/YOLO existant, avec un profil spécialisé local configurable. La famille YOLO reste adaptée à l'inférence CPU grâce à ses variantes compactes, mais un modèle générique COCO ne sera pas présenté comme un détecteur de drones. Un poids ne sera déclaré « spécialisé drone » que si son fichier de métadonnées et son évaluation locale l'établissent.

## Sources vérifiées

- [VisDrone-Dataset](https://github.com/VisDrone/VisDrone-Dataset) : benchmark de détection et suivi à partir d'images/vidéos captées par drone. Le dépôt décrit 288 clips, 261 908 frames, 10 209 images fixes et plus de 2,6 millions de boîtes, principalement pour piétons, véhicules et vélos. Les archives sont volumineuses : le dépôt indique notamment 1,44 Go pour le train DET et 7,53 Go pour le train VID.
- [Ultralytics — VisDrone](https://docs.ultralytics.com/datasets/detect/visdrone) : la configuration DET utilise 8 629 images, 10 classes et environ 2 Go de téléchargement automatique. La page signale « No license » pour le dataset. Cette source est utile pour le petit objet et le contexte aérien, mais elle ne fournit pas une classe drone dans les 10 classes DET.
- [VisDrone — DroneVehicle](https://github.com/VisDrone/DroneVehicle) : 56 878 images RGB/infrarouges, cinq catégories de véhicules et boîtes orientées. Ce dataset concerne les véhicules vus depuis un drone, pas la détection d'un drone depuis le sol.
- [Anti-UAV officiel](https://github.com/ZhaoJ9014/Anti-UAV) : dépôt sous MIT pour le code, avec une tâche dédiée à la découverte, détection et suivi de UAV en vidéos RGB/IR. Le README décrit Anti-UAV300, Anti-UAV410 et Anti-UAV600, avec des séquences Full HD et des annotations de visibilité. Le dépôt recommande Python 3.8 et une pile spécialisée Jittor/PyTorch ; cela dépasse le périmètre d'une première intégration CPU Windows légère.
- [Long-Range Drone Detection Dataset — Drexel iMAPLE](https://research.coe.drexel.edu/ece/imaple/long-range-drone-detection-dataset/) : dataset orienté détection longue portée, annonce des essais jusqu'à 60 m et une précision supérieure à 75 % dans sa publication. L'accès est actuellement suspendu. La page mentionne CDLA-Permissive-2.0, une restriction d'export américaine et l'interdiction de redistribuer les données.
- [Ultralytics documentation](https://docs.ultralytics.com/) : la documentation actuelle décrit les variantes YOLO et leurs modes d'inférence/track. Elle indique AGPL-3.0 ou licence Enterprise pour le logiciel et les modèles Ultralytics. Cette contrainte doit être vérifiée avant une distribution non-AGPL.

## Limites de comparaison

Les métriques annoncées par les pages de projets ne sont pas comparables entre datasets, tailles d'image, matériel et protocoles différents. Aucune performance Phase 4 ne sera déclarée avant une mesure locale reproductible avec annotations et poids effectivement présents sur la machine.
