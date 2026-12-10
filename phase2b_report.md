# Rapport de validation — Vision Engine Phase 2B

Date : 10 décembre 2026  
Périmètre : intégration acquisition → détection → tracking → événements

## Résultat

La boucle d'orchestration est maintenant centralisée dans `doombreaker.vision.pipeline.VisionPipeline`. Le détecteur est construit avant le démarrage de la séquence et injecté dans la pipeline ; il n'est donc pas rechargé à chaque image.

Chaque image valide produit un résultat normalisé contenant la frame, l'index, la source, les détections suivies, l'événement structuré et la latence de traitement. Les événements peuvent être écrits dans le journal JSONL existant. Les erreurs du détecteur sont comptées et, par défaut, la séquence continue avec un événement vide. Un mode strict permet d'arrêter la pipeline sur la première erreur.

Le CLI expose désormais `--display`. Cette option dessine les bounding boxes, le score de confiance et l'identifiant de tracking avec OpenCV. La sortie finale rapporte le nombre d'images, le FPS mesuré et la latence moyenne.

## Tests exécutés

Commande :

```text
python3 -m pytest -q
```

Résultat : **34 tests passés**.

Les tests Phase 2B couvrent :

- intégration avec source et détecteur simulés ;
- images `None` et frames vides ;
- continuité après erreur du détecteur ;
- mode d'arrêt strict ;
- continuité des identifiants de tracking ;
- écriture et lecture des événements ;
- fermeture de la source après arrêt normal ou callback ;
- FPS, durée écoulée et latence moyenne mesurables.

Les tests ne nécessitent ni webcam, ni flux RTSP, ni poids YOLO, ni GPU, ni fenêtre graphique.

## Mesure synthétique

La séquence de test utilise des frames Python synthétiques et un détecteur simulé. Elle vérifie que `frames_processed`, `fps`, `elapsed_seconds` et `average_latency_ms` sont produits et cohérents. Cette mesure caractérise uniquement l'orchestration Python et le coût du détecteur simulé. Elle ne représente pas le débit d'un modèle YOLO réel.

## Limites connues

- Aucun poids YOLO réel n'est présent dans le dépôt audité ; l'inférence réelle n'a pas été mesurée dans cet environnement.
- Aucun flux caméra ou RTSP réel n'a été utilisé pendant la CI.
- La qualité de détection n'est pas évaluée par cette phase. Elle doit être mesurée séparément sur un jeu de test gelé et indépendant, avec rappel, précision, mAP, faux positifs par heure et conditions matérielles documentées.
- L'annotation dépend d'OpenCV et l'affichage dépend d'un environnement graphique. Le cœur de la pipeline reste testable sans ces composants.
- Les métriques CPU/RAM et la latence bout en bout avec affichage restent à mesurer sur une machine Windows de gamme modeste.
- La source ne fournit pas encore de statut persistant détaillé au Control Center ; cette intégration relève de la prochaine phase d'interface et de stockage.

## Conclusion de phase

L'intégration technique est validée sur sources et composants simulés. La pipeline ne doit pas encore être présentée comme une preuve de performance de reconnaissance ou de généralisation du modèle.
