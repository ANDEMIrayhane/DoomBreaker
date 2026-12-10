# Cadre éthique — DoomBreaker v2

## Principe directeur

DoomBreaker est un outil de détection défensive à usage civil et humanitaire. Il fournit une information locale à un opérateur humain. Il n'exerce aucune contrainte sur un aéronef, un objet ou une personne.

## Engagements

1. **Défensif et non létal.** Aucune contre-mesure active n'est intégrée : pas de brouillage radio ou GNSS, de leurrage, d'interception, de neutralisation, de prise de contrôle ou de riposte autonome.
2. **Anonymisation par défaut.** Les visages détectés dans une image sont floutés ou anonymisés par défaut. Le traitement facial est indépendant de la détection de drones et peut être désactivé.
3. **Pas d'identification généralisée.** DoomBreaker ne recherche pas l'identité de passants, n'interroge pas de bases externes et ne réalise pas de reconnaissance faciale généralisée.
4. **Biométrie contrôlée uniquement.** Une comparaison biométrique éventuelle est indépendante, désactivée par défaut et limitée à des personnes volontairement inscrites dans un environnement de test contrôlé. Elle exige un consentement explicite, une autorisation documentée, une finalité précise et une durée de conservation définie.
5. **Protection des gabarits.** Les gabarits autorisés sont séparés des images sources, chiffrés au repos, journalisés lors des opérations sensibles et supprimables de manière effective. Aucune image source n'est nécessaire pour effectuer une comparaison contrôlée.
6. **Proportionnalité et légalité.** Le déploiement doit répondre à un besoin de sécurité civile ou humanitaire documenté et respecter le droit applicable, notamment en matière d'aviation et de protection des données.
7. **Transparence.** Une détection ou une alerte reste une estimation. Les scores, les conditions dégradées, les faux positifs et les faux négatifs sont présentés comme des limites du modèle, jamais comme une identification certaine.
8. **Réversibilité.** Aucune action automatique irréversible n'est déclenchée. L'opérateur humain reste seul décisionnaire de toute suite donnée à une alerte.

## Données et conservation

Les traitements restent locaux par défaut. L'enregistrement vidéo continu est désactivé par défaut. Les captures et événements sont conservés uniquement pour une finalité documentée, avec une durée de rétention configurable et une procédure de suppression vérifiable.

Les démonstrations utilisent des données fictives ou explicitement autorisées. Les visages et plaques présents dans des données de test doivent être anonymisés avant leur conservation ou leur partage.

## Usages interdits

- usage militaire ou offensif ;
- armement ou intégration à un système létal ;
- brouillage, leurrage, interception, prise de contrôle ou neutralisation d'un drone ;
- surveillance de population, profilage ou identification biométrique généralisée ;
- collecte biométrique sans consentement explicite ;
- recherche d'identité dans des bases externes ;
- toute action visant à faire atterrir, dévier ou détruire un drone.

Toute demande allant dans le sens de ces usages est hors périmètre du projet et ne doit pas être implémentée.
