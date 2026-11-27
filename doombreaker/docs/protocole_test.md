# Protocole de test — DoomBreaker v0.1

Ce document définit comment mesurer le système. Les valeurs cibles sont **à valider** et doivent être consignées ici avant toute campagne ; aucun seuil n'est fixé par défaut.

## 1. Jeu de données

- Origine : images et courtes séquences **libres de droits ou produites pour le projet**, avec animaux/paysages urbains et scénarios négatifs (oiseaux, avions, hélicoptères, drapeaux, ombres, câbles).
- Anonymisation : aucun visage, plaque ou donnée personnelle ; suppression des métadonnées de géolocalisation.
- Séparation : jeux d'entraînement, validation et test **distincts**, sans fuite entre eux. Le jeu de test est gelé avant mesure.
- Version du jeu de données : à enregistrer avec un identifiant immuable (non versionné dans Git, voir `.gitignore`).

## 2. Conditions à couvrir

| Axe | Variantes minimales |
|---|---|
| Lumière | jour, crépuscule, nuit faiblement éclairée |
| Météo | clair, nuageux, pluie légère |
| Distance | proche, moyenne, lointaine (petite taille dans l'image) |
| Mouvement | drone statique, en déplacement, passage rapide |
| Bruit | oiseaux, avions, helicopteres, drones jouets, ombres |

## 3. Métriques

- **Rappel** (détection des drones présents) et **précision** (détections correctes).
- **mAP@0.5** pour la classe `drone`.
- **Taux de faux positifs par heure** sur séquences négatives — métrique clé pour un usage réel.
- **Latence** (ms/image) et **débit** (images/s) sur la cible matérielle edge.
- **Consommation mémoire et CPU** sur la cible matérielle.

Chaque mesure précise : version du modèle, version du jeu de données, matériel, réglages de confiance (IoU, seuil de score) et nombre d'images.

## 4. Procédure

1. Geler le jeu de test et la version du modèle.
2. Exécuter l'inférence sur l'ensemble du jeu de test, sans réglage spécifique au cas par cas.
3. Consigner les métriques brutes et les exemples de faux positifs/négatifs (anonymisés).
4. Comparer aux seuils d'acceptation définis dans [`cadrage.md`](cadrage.md) ; si aucun seuil n'est validé, conclure à « non évaluable » plutôt qu'à « réussi ».

## 5. Sécurité et éthique

Aucun test ne doit impliquer de brouillage, de prise de contrôle ou d'interception. Les enregistrements utilisés pour l'évaluation restent locaux, anonymisés et supprimés selon une durée de rétention définie. Voir [`ethique.md`](ethique.md).
