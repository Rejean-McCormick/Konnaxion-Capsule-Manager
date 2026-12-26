# Consolidation Universe public, sauvegarde et résultat incertain

**État : correctif local proposé, non déployé sur le VPS.** Le profil Développement demeure distinct de Standard/Renforcé, avec PEP natif, identité mesurée, signature et expiration inchangés.

## Trois preuves indépendantes

* Le catalogue anonyme du domaine canonique prouve que des entrées existent, pas que les sous-domaines sont configurés.
* Le Manager exige un reçu de sauvegarde natif vérifié et lié à l'instance, à la classe et à l'identifiant de sauvegarde. Un `ok=true` seul ne suffit pas.
* Sur konnaxion.com, après publication, les sondes HTTPS anonymes vérifient le catalogue des Universes et Worlds actifs publics, l'identité et release courante de chaque runtime, et les deux URL Ethikos signalées si elles figurent dans le catalogue public. Aucun cookie, aucun contournement TLS, aucun suivi inter-origines. Un HTML 200 est une preuve HTTP, pas une validation du JavaScript. Une erreur après publication ne prouve pas que les manifests n'ont pas été appliqués.

Le contrôle runtime reconnaît aussi un mauvais service explicite : les marqueurs Next.js servis sur /admin/ (Django attendu) ne doivent plus être classés PASS sous prétexte d'un HTTP 404. Un 403/404 légitime reste possible.

## Incident du 23–24 décembre

DNS Fakeplant et Konvergence-Koali corrigé par l'opérateur. Les labels Traefik précédemment observés ne comprenaient pas ces alias. Les tentatives R3.2/R3.3 ont démontré un vrai S14 PASS, puis des échecs distincts d'archivage ou de confirmation de sauvegarde. R3.3 a atteint admission_installed puis routing_intent; l'issue backup est incertaine. Ne pas effacer les marqueurs ACTIVE, ne pas redéployer ni relancer la publication. Une perte de réponse SSH ne justifie pas une deuxième mutation. Les POST non explicitement de lecture ne sont plus rejoués automatiquement sur échec transport.

Ordre : lire les rapports locaux et les sauvegardes Agent natives, vérifier l'espace disponible et le journal à la date de l'échec, comparer la liste d'alias réellement configurée au catalogue anonyme (plans seulement). Corriger la cause prouvée de l'échec de sauvegarde, puis préparer la récupération via le chemin natif et une autorisation encore valide; ne jamais prolonger/éditer un ancien verdict. Prévoir sauvegarde vérifiée et interruption possible avant tout changement approuvé. Refaire les sondes publiques et navigateur après le changement. Le correctif pour les routes de santé Agent ne devient actif sur VPS que lors d'une future mise à jour native autorisée.

## Tests

`python -B -m unittest discover -s tests -p test_public_inventory_consolidation.py -v` et `test_universe_public_routes_hotfix.py` dans le venv Manager. Exécuter également la suite native du dépôt avant intégration/release. Les tests simulés ne remplacent pas une qualification GO LIVE.
