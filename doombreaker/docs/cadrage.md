# Cadrage — DoomBreaker v0.1

## Problème

Des acteurs civils et humanitaires disposent de peu de moyens pour savoir si un drone survole un site sensible : hôpital, camp de déplacement, entrepôt logistique, zone de distribution d'aide ou événement public. L'objectif n'est pas d'agir contre le drone, mais de **savoir qu'il est là, assez tôt, avec un matériel abordable**.

## Cas d'usage retenus

| Cas d'usage | Bénéficiaire | Need |
|---|---|---|
| Surveillance d'un site humanitaire | ONG, agences | Alerte en cas de survol inattendu |
| Protection d'un site civil sensible | Hôpital, école, infrastructure | Conscience situationnelle |
| Sécurité d'événement | Organisateurs | Détection précoce et journal d'événements |
| Recherche et formation | Laboratoires, écoles | Jeu de données et protocole reproductibles |

## Contraintes

- **Coût** : composants grand public, cible matérielle edge (Raspberry Pi / Jetson Nano ou équivalent).
- **Autonomie** : traitement local, sans dépendance à un service cloud obligatoire.
- **Sobriété** : empreinte mémoire et calcul réduite ; pas d'enregistrement vidéo continu par défaut.
- **Légalité** : usage civil et humanitaire, conforme au droit de l'aviation et à la protection des données.

## Ce que v0.1 doit démontrer

1. Une capture de flux (caméra locale ou IP) est lue et traitée.
2. Un modèle YOLO produit une détection de drone avec un score de confiance.
3. Un événement horodaté est affiché dans le tableau de bord.
4. Les métriques du protocole [`protocole_test.md`](protocole_test.md) sont mesurables.

Les seuils d'acceptation (taux de faux positifs, latence, rappel minimal) sont à fixer explicitement avant toute démonstration : ils ne doivent pas être inventés après coup.

## Hors périmètre

Contre-mesures actives, interception, brouillage, leurrage, armement, suivi de personnes, collecte de données personnelles, décision automatique de riposte. Voir [`ethique.md`](ethique.md).
