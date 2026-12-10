# Correction du calcul FPS — Vision Engine

Date : 10 décembre 2026  
Branche : `feature/v2-vision-engine`

## Cause du résultat `stats.fps = 0.0`

`PipelineStats.elapsed_seconds` calculait la durée avec `datetime.now(timezone.utc)` au début et à la fin de `VisionPipeline.run()`.

Les deux images synthétiques étaient bien traitées. Leur traitement était cependant plus court que la résolution effective observée pour ces horodatages sous Windows 10. Les deux valeurs UTC pouvaient donc être identiques. La soustraction produisait `0.0` seconde, puis la propriété `fps` appliquait correctement sa garde `elapsed > 0`, ce qui donnait `0.0` FPS.

Le problème ne venait ni de `FakeSource`, ni de `SequenceDetector`, ni du nombre d'images traitées.

## Correction appliquée

Les mesures de durée utilisent maintenant `time.perf_counter()`, une horloge monotone adaptée aux intervalles courts et indépendante des changements de l'heure système.

Les dates UTC `started_at` et `finished_at` sont conservées pour les rapports et le diagnostic. Elles ne servent plus au calcul du FPS.

La latence de chaque image continue d'être mesurée avec `perf_counter()`. La durée négative éventuelle d'une horloge simulée est bornée à zéro, sans ajouter de temporisation artificielle.

Une constante `MIN_MEASURABLE_DURATION_SECONDS = 1e-9` définit le comportement des séquences trop courtes :

- durée strictement positive et mesurable : `FPS = frames_processed / elapsed_seconds` ;
- durée nulle ou sous le seuil : `FPS = 0.0` ;
- latence moyenne : moyenne des durées réelles mesurées par image.

Ce comportement indique qu'un débit fiable n'est pas calculable. Il ne fabrique pas une valeur positive pour faire passer un test.

## Tests ajoutés

Les tests de performance utilisent une horloge `perf_counter` contrôlée, sans `sleep` :

- durée normale : FPS et latence vérifiés numériquement ;
- durée très courte sous le seuil : FPS nul et latence nulle ;
- durée exactement nulle : FPS nul et latence nulle.

## Résultats

Suite ciblée :

```text
8 passed
```

Suite complète :

```text
36 passed in 0.06s
```

La correction a été vérifiée dans l'environnement d'exécution courant. Cet environnement n'est pas Windows ; l'exécution Windows 10 rapportée par l'utilisateur doit être relancée après récupération de la modification pour confirmer le résultat sur cette plateforme.

Aucune modification fonctionnelle sans rapport avec les métriques n'a été effectuée. Aucun changement n'a été publié sur `main`.
