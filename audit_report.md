# Audit du dépôt DoomBreaker v2

Date de l’audit : 10 décembre 2026  
Dépôt audité : `https://github.com/ANDEMIrayhane/DoomBreaker`  
Révision auditée : `ed01e3f` (`merge: dashboard défensif + v1 20 epochs`)  
Méthode : clonage du dépôt, lecture du README et de la documentation, inspection de tous les modules Python et tests, compilation Python, essais d’import et vérification des dépendances disponibles.

## Conclusion

Le dépôt est une base expérimentale cohérente pour une première chaîne locale de détection, mais il ne constitue pas encore l’application fonctionnelle décrite dans la mission. Les éléments présents sont principalement des modules Python indépendants et des CLI. Les exigences les plus éloignées sont l’interface desktop, le traitement facial séparé, les flux RTSP, le suivi vidéo réellement affiché, la gestion des caméras, la gestion complète des modèles et datasets, la sécurité locale et l’installation Windows.

Le développement doit commencer par une fondation applicative : contrats entre modules, configuration, stockage local, journalisation, tests d’intégration et interface desktop. Il faut conserver la chaîne expérimentale actuelle et l’intégrer progressivement plutôt que la remplacer.

## État observé

### Ce qui existe

- `vision/events.py` définit `Detection`, `Event` et un journal JSONL local.
- `vision/tracker.py` fournit un suivi IoU simple avec identifiants de piste.
- `vision/camera.py` prend en charge une webcam et un fichier vidéo local, avec reconnexion pour la webcam.
- `vision/detector.py` encapsule Ultralytics YOLO et impose un modèle local déjà présent sur disque.
- `model/datasets.py`, `prepare.py`, `train.py` et `evaluate.py` forment une chaîne de préparation, entraînement et évaluation.
- `interface/dashboard.py` agrège les événements et génère une sortie texte ou un HTML statique autonome.
- La documentation décrit le périmètre défensif, les limites du protocole et des résultats v1.
- Les tests unitaires couvrent les événements, le suivi et le rendu du dashboard.

### Vérifications exécutées

- La compilation Python de tous les fichiers réussit.
- Les imports des modules légers réussissent.
- Le dépôt ne contient pas de `requirements.txt`, `pyproject.toml`, `setup.py`, configuration de build ou script Windows.
- `pytest` n’est pas installé dans l’environnement d’audit, donc la suite n’a pas pu être exécutée telle quelle.
- Les dépendances déclarées seulement dans le README ne sont pas reproductibles par un fichier de verrouillage ou une spécification de versions.
- Aucun poids, dataset, média de test ou fichier de configuration runtime n’est versionné.

## Écarts par rapport à la mission

### Vision Engine

La capture webcam et fichier vidéo existe. Les flux RTSP sont explicitement refusés par `camera.py`, alors que la mission les exige. Aucun affichage vidéo temps réel avec bounding boxes n’est implémenté. Le CLI détecte et journalise, mais ne rend pas les images annotées.

La reconnexion traite principalement l’absence de frame comme une panne et ne fournit pas d’état détaillé à l’interface. Les validations des paramètres caméra sont limitées. Il n’existe pas de politique de sélection de source, de profils caméra ou de gestion persistante des caméras.

Le suivi est un tracker IoU minimal. Il n’est pas évalué sur des séquences, ne gère pas de cycle de vie d’événements métier et n’expose pas de métriques de stabilité. Les événements sont produits par image, sans capture pertinente ni historique métier distinct du journal brut.

Le module Face Processing est absent. Aucun floutage, anonymisation, contrôle d’activation, gestion de consentement, chiffrement de gabarits ou suppression effective n’est présent.

### Model Engine

La chaîne d’entraînement et d’évaluation existe, mais il n’y a pas de registre de modèles, de versions activables, de métadonnées persistées, de suivi de jobs, de reprise, ni d’export ONNX intégré. Les commandes reposent sur des chemins de fichiers et des hypothèses de datasets.

Le split de test est gelé par empreinte de fichiers, mais la documentation reconnaît une fuite de scène entre vidéos proches. Le test v1 ne contient que des drones. Les classes négatives et la réduction des faux positifs ne sont donc pas démontrées.

La chaîne dataset télécharge des archives sans empreinte attendue, sans vérification cryptographique de provenance et avec une source COCO en HTTP. Le code utilise `ZipFile.extractall` sans protection contre les chemins d’archive malveillants. La licence Zenodo est signalée comme contradictoire dans la documentation, mais la source reste activée avec `download: true`.

### Control Center

Le dashboard actuel est un générateur texte/HTML statique. Il ne fournit pas les pages demandées : Dashboard interactif, Live Vision, Camera Management, Face Processing, Model Laboratory, Events & Alerts et System Settings.

Il n’existe pas de fenêtre desktop, de navigation, d’état moteur en direct, de flux vidéo, de contrôle de caméra, de configuration persistante, de filtres interactifs complets, de lancement d’entraînement ou de supervision de tâches. Le HTML est utile comme rapport hors ligne, mais ne remplit pas le rôle de Control Center.

### Architecture et installation

Il n’existe pas d’API interne formalisée entre acquisition, traitement, détection, modèle, interface et stockage. Les imports sont encore simples, mais les contrats, les erreurs typées, la configuration et les états de service ne sont pas définis.

L’installation Windows n’est pas préparée. Il manque un environnement isolé documenté, un fichier de dépendances versionné, un lanceur `.bat` ou PowerShell, une stratégie de stockage Windows et un éventuel empaquetage. Le README utilise `python3` et des commandes Linux comme référence principale.

### Tests et validation

Les tests unitaires existants sont utiles, mais ils ne couvrent pas la caméra, les déconnexions, le détecteur, l’inférence, l’import dataset, l’entraînement, l’évaluation, l’anonymisation, la communication intermodules, les performances CPU ou les chemins Windows.

Il manque des fixtures vidéo synthétiques ou fictives, des tests d’intégration, des tests de non-régression du journal, des tests d’erreurs et un rapport automatique de validation. Les données de démonstration ne sont pas intégrées comme scénario explicitement identifié.

### Confidentialité et éthique

Le fichier `ethique.md` autorise actuellement une formulation large de reconnaissance faciale et de suivi de personnes. Cette formulation est incompatible avec la mission v2, qui impose l’anonymisation par défaut, l’absence d’identification généralisée et une comparaison biométrique indépendante, désactivée par défaut et réservée à des personnes inscrites avec consentement explicite. Le document devra être corrigé avant l’implémentation de Face Processing.

## Risques prioritaires

1. **Risque de produit** : appeler le HTML actuel une interface complète masquerait l’absence du Control Center.
2. **Risque de validation** : le score mAP50 v1 ne mesure pas une généralisation à des vidéos indépendantes.
3. **Risque de confidentialité** : aucun pipeline d’anonymisation facial n’existe et la documentation actuelle est trop permissive.
4. **Risque d’installation** : les dépendances et le lancement Windows ne sont pas reproductibles.
5. **Risque de sécurité des données** : extraction d’archives non durcie, absence de hash de téléchargement et URLs HTTP dans la chaîne dataset.
6. **Risque de fiabilité** : aucune preuve d’exécution avec caméra, modèle réel ou séquence vidéo dans les tests du dépôt.

## Décisions d’architecture proposées

- Python 3.11 ou version Windows supportée explicitement, avec `pyproject.toml` et groupes de dépendances `core`, `vision`, `training`, `dev`.
- PySide6 pour une interface desktop Windows moderne, sans dépendance à un serveur local obligatoire.
- OpenCV pour l’acquisition et le rendu de frames.
- Ultralytics pour l’entraînement et l’inférence YOLO, avec ONNX Runtime comme backend optionnel pour l’inférence CPU.
- SQLite pour la configuration, les caméras, les modèles, les jobs et les événements indexés. Le JSONL pourra rester un export.
- Services internes découplés par protocoles Python : `VideoSource`, `Detector`, `FaceProcessor`, `EventStore`, `ModelRegistry`, `TrainingJob`.
- Un bus d’événements interne borné entre capture, inférence et UI afin d’éviter de bloquer l’interface.
- Face Processing séparé de la détection drone, avec floutage par défaut, conservation minimale et aucune identification générale.
- Mode CPU comme chemin nominal de compatibilité, GPU comme accélération facultative.

## Plan d’implémentation

### Phase 1 — Fondations et audit corrigé

Créer la configuration runtime, le registre SQLite, les contrats internes, la journalisation structurée, la gestion des chemins Windows et les erreurs applicatives. Ajouter `pyproject.toml`, les versions de dépendances, les commandes de développement et une première matrice de compatibilité.

Corriger `ethique.md` et documenter explicitement le statut des fonctionnalités. Durcir le téléchargement dataset : HTTPS lorsque disponible, hash attendu, extraction sûre et validation de taille/type.

### Phase 2 — Vision Engine

Introduire une abstraction de source pour webcam, fichier et RTSP. Ajouter les états `disconnected`, `connecting`, `running`, `degraded` et `stopped`. Implémenter la reconnexion contrôlée et les métriques de capture.

Ajouter une pipeline de frames annotées avec bounding boxes, scores, classe brute, horodatage et identifiant de piste. Ajouter l’enregistrement optionnel de captures, soumis à une politique de conservation locale.

Implémenter Face Processing comme composant séparé : détection, qualité, floutage par défaut et tests. Ne pas ajouter d’identification généralisée.

### Phase 3 — Model Engine

Créer le registre des modèles et datasets, les métadonnées et les versions activables. Ajouter import, validation d’annotations, doublons, split par vidéo/groupe, détection de fuite et manifest immuable.

Créer un gestionnaire de jobs d’entraînement avec progression, logs, annulation contrôlée, erreurs persistées, métriques et export ONNX conditionnel. Garder `train.py` et `evaluate.py` comme adaptateurs de compatibilité pendant la migration.

### Phase 4 — Control Center

Construire l’application PySide6 avec navigation vers les sept pages requises. Commencer par Dashboard et Live Vision, puis Camera Management, Events & Alerts, Model Laboratory, Face Processing et System Settings.

L’interface doit afficher l’état réel des moteurs. Les données fictives doivent porter un marquage explicite et ne jamais être mélangées avec des événements réels.

### Phase 5 — Intégration

Relier la capture, l’inférence, le suivi, l’anonymisation, le stockage et l’UI. Ajouter les profils de source, le contrôle des seuils, les exports de rapports et la configuration persistante.

### Phase 6 — Validation

Ajouter tests unitaires, intégration, tests caméra simulée, tests vidéo courte, tests de reconnexion, tests d’anonymisation, tests de stockage, tests de dataset, tests UI de base et tests CPU sans GPU.

Produire un rapport avec latence, FPS, RAM, CPU, rappel, précision, mAP50, mAP50-95 et faux positifs par heure. Utiliser un split par vidéo et un jeu de test indépendant comprenant des cas négatifs.

### Phase 7 — Windows

Ajouter scripts PowerShell et `.bat`, guide d’installation, vérification des prérequis, création d’environnement virtuel, téléchargement explicite des poids, répertoires de données et procédure de désinstallation/suppression des données.

Tester sur une machine Windows CPU de gamme modeste et documenter les limites mesurées. Aucun état “terminé” ne devra être déclaré sans preuve de test associée.

## Critères de passage à la phase suivante

- Phase 1 : installation reproductible et tests unitaires exécutables avec une seule commande.
- Phase 2 : webcam, fichier et RTSP simulé testés ; flux annoté visible ; reconnexion testée.
- Phase 3 : dataset manifesté, split par vidéo vérifié, entraînement et évaluation traçables.
- Phase 4 : sept pages accessibles et données réelles affichées depuis les services internes.
- Phase 5 : scénario de bout en bout sur une vidéo fictive ou autorisée.
- Phase 6 : rapport de validation avec métriques matérielles et limites explicites.
- Phase 7 : installation et lancement vérifiés sur Windows.

## Première tranche de développement recommandée

La première tranche doit livrer uniquement les fondations, la correction documentaire éthique, le packaging Python, les tests exécutables et l’abstraction de source vidéo. Elle ne doit pas introduire de nouvelle capacité biométrique ni prétendre fournir le Control Center complet. Cette tranche donnera une base testable pour intégrer ensuite l’inférence et l’interface sans casser la chaîne v1.
