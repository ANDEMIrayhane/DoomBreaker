# Rapport de validation — DoomBreaker Phase 3

Date : 10 décembre 2026  
Branche : `feature/v2-desktop-control-center`

## Résultat

DoomBreaker dispose maintenant d'un Control Center desktop PySide6 réellement exécutable. L'interface utilise les services et composants existants au lieu de simuler des détections.

Le lancement se fait avec :

```text
python -m doombreaker.app
```

ou :

```text
doombreaker-desktop
```

Sous Windows, `scripts\\install_windows.ps1` crée l'environnement virtuel et installe les dépendances. `scripts\\run_desktop.bat` lance ensuite l'application.

Le mode CPU est sélectionné par défaut. Aucun modèle ou dataset n'est téléchargé automatiquement.

## Fonctionnalités opérationnelles

- **Dashboard** : affiche l'état du moteur, du modèle, de la source, des événements, des détections, du FPS et de la latence lorsqu'ils sont disponibles. Les valeurs initiales restent vides.
- **Live Vision** : accepte webcam, fichier local et RTSP/RTSPS. Le traitement utilise `VisionPipeline` dans un `QThread`, avec détection, tracking, journalisation, annotations et arrêt demandé par l'utilisateur.
- **Image Analysis** : importe une image, charge le détecteur local sélectionné dans un worker Qt, affiche les boîtes, scores et coordonnées dans un tableau, puis exporte l'image annotée.
- **Face Processing** : détecte les visages avec le classifieur local OpenCV dans un worker Qt et applique un floutage par défaut. Aucun module d'identification ou de gabarit biométrique n'est fourni.
- **Model Laboratory** : liste les poids locaux `.pt`, `.onnx` et `.engine`, affiche leur taille et leur chemin, permet de sélectionner un modèle et charge ses classes dans un worker Qt.
- **Dataset Laboratory** : importe des images locales dans le répertoire configuré. Il ne télécharge pas de dataset et ne lance pas d'entraînement fictif.
- **Events & Alerts** : lit le journal JSONL réel produit par le Vision Engine et affiche les événements récents.
- **System Settings** : persiste la source, les seuils, le périphérique, les répertoires et la taille de l'historique dans un fichier JSON local.

## Séparation des threads et ressources

Le worker Live Vision instancie le détecteur avant la séquence et l'exécute dans un thread Qt séparé. Les frames sont émises vers l'interface par signaux Qt. La source est fermée par le contexte de `VisionPipeline`, puis le thread est arrêté lors de la fin du traitement ou de la fermeture de la fenêtre.

## Tests

Commande exécutée en mode Qt sans écran :

```text
QT_QPA_PLATFORM=offscreen python3 -m pytest -q
```

Résultat : **42 tests passés**.

Les tests couvrent la persistance de configuration, l'import local d'images, la découverte de modèles, l'analyse annotée avec un détecteur injecté, l'arrêt du worker et la construction de la fenêtre avec ses huit pages. Les tests précédents restent actifs.

Une capture générée depuis la vraie fenêtre Qt est fournie dans `phase3_control_center.png`.

## Fonctionnalités partielles

- Live Vision est intégré au moteur, mais l'affichage dépend d'OpenCV et d'un modèle local compatible.
- La liste des classes d'un modèle est affichée après chargement du backend dans les futures itérations ; la version actuelle expose le chemin, le format et la taille.
- Events & Alerts couvre la lecture et le filtrage de base du journal. Les filtres avancés par date et classe restent à enrichir.
- Dataset Laboratory fournit l'import local et la liste des images. Les annotations, licences détaillées et préparation train/val/test restent à développer.

## Validation restante

Cette validation n'inclut pas une webcam, un flux RTSP ou un poids YOLO réel. Les performances de reconnaissance, le FPS avec modèle réel et la compatibilité Windows 10 doivent être mesurés sur la machine cible. La suite de tests ne présente aucune donnée fictive comme une détection réelle.
