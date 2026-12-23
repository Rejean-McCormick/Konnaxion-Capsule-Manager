> **V6.11.7 — reprise après échec Compose pendant le GO LIVE :** [correctif et procédure native](docs/GO_LIVE_V6117_COMPOSE_COMPAT.md). Ne pas réinitialiser PostgreSQL ni rejouer une activation incertaine. Réutiliser la préparation et les preuves valides, contrôler le PEP réel et vérifier HTTPS.

> **Référence active V6.11 — GO LIVE et profil Développement :** [guide opératoire et consignes IA](docs/GO_LIVE_V611_DEVELOPMENT.md). Lire en premier pour toute reprise de capsule autonome. Standard et Renforcé inchangés ; Développement explicitement non Standard, aucune preuve inventée.

> **V6.10.1 — référence opératoire actuelle :** [guide de reprise unique](docs/GO_LIVE_V6101.md). Corriger le contexte réel du service et n’autoriser que la restauration isolée par permis root exact, temporaire et non public. Ne jamais modifier le mode global ni le PEP. Réutiliser le reçu chiffré immuable, les autorités et le job préparé. Les collectes SEC ne sont pas des attestations; aucun faux PASS, aucune branche secondaire.

> **V6.10 — référence historique :** [reprise, récupération réelle et qualification](docs/GO_LIVE_V610.md). Réutiliser le job préparé, la capsule et ses reçus ; ne jamais reconstruire ou contourner le PEP pour obtenir un PASS. Sauvegarde chiffrée hors VPS et exercice isolé réels ; signatures SEC uniquement après revue propriétaire documentée. Pas de branche secondaire.

<!-- koa-multilingual-v6-20261129:begin -->
> **Référence de développement multilingue :** [Architecture multilingue du dépôt](docs/MULTILINGUE_ARCHITECTURE.md). Elle décrit le fonctionnement cible achevé et prévaut sur les anciennes orientations linguistiques. Les [adaptations et vérifications du code](docs/CODE_A_METTRE_A_JOUR_MULTILINGUE.md) sont suivies séparément. Les états de version, preuves historiques, verrous et contrats d’exécution propriétaires restent inchangés.
<!-- koa-multilingual-v6-20261129:end -->

> **V6.7 — référence historique :** [guide V6.7](docs/GO_LIVE_V67.md). Les jalons, rapports et procédures précédents restent historiques; ne pas les prendre pour une admission de production.

> **V6.8 — référence historique :** [guide V6.8](docs/GO_LIVE_V68.md). Le standard et le renforcé partagent le PEP strict. Pas de preuves synthétiques, ni de migration/restore de production non admis.

> **V6.8.1 — référence historique du pare-feu :** [pare-feu et reprise GO LIVE](docs/GO_LIVE_V681_HOST_FIREWALL.md). Employer le backend mesuré réel, ne jamais simuler une preuve. Maintenir les contrôles PEP et éviter les opérations manuelles redondantes.

> **V6.9 — référence historique du scope :** [GO LIVE autonome et qualification versionnée](docs/GO_LIVE_V69.md). Reprendre les jobs existants, standard Compose ou renforcé selon la politique propriétaire; audits différés explicitement non qualifiés. Aucune preuve inventée, aucun contournement du PEP, aucune branche secondaire.

# Consignes agents — Konnaxion_Capsule_Manager

<!-- kx-offline-v6:begin -->
## Chantier V6 — source et qualification réelles

Lire [le guide de reprise IA](docs/ai/RELEASE_AUTONOME_HANDOFF.md), [le contrat autonome](docs/RELEASE_AUTONOME_V6.md) et [le registre daté](docs/QUALIFICATION_OFFLINE_V6_2026-12-20.md) avant d'intervenir sur Docker, capsules, qualification ou déploiement. Vérifier le worktree réel ; ne pas confondre état GitHub, branche V6 et ancienne capture. Pas de promotion de preuve ni d'effet distant implicite.
<!-- kx-offline-v6:end -->


> Proposition rédigée à partir du SmartDump du 20 novembre 2026. Ce fichier ne remplace pas une décision, un contrat ni une politique du propriétaire. En cas de consigne plus récente, **la consigne propriétaire prévaut**.

- Commencer par [`docs/ai/INDEX.md`](docs/ai/INDEX.md), puis [`docs/ai/AI_CONTEXT.md`](docs/ai/AI_CONTEXT.md).
- Domaine : Constructeur et gestionnaire de capsules Konnaxion, préparation des installations et opérateur d’admission.
- Autorité : La construction de capsule, le diagnostic indépendant et le PEP restent séparés; le Manager ne contourne pas les règles de release.
- Précaution principale : Ne pas exécuter de commande de déploiement, de remplacement VPS ou de reprise de données sur la seule base d’un guide IA.
- Avant de modifier, relire les sources propriétaire listées dans l'index, les éventuels locks et les tests du dépôt actif.
- Ne lancer ni effet distant, ni déploiement, ni publication, ni migration, ni promotion de preuves sans approbation explicite.
- Les rapports RepoSurveyor sont des **profils d'ingénierie**, pas des certificats de maturité. Ne pas les inventer.
- Le Framework Kristal v11 reste facultatif et non bloquant, sauf contrat adopté explicitement par ce propriétaire.


**Politique Git du propriétaire :** travailler directement sur la branche principale main. Ne pas créer de branche secondaire d’initiative IA. Avant modification, vérifier main, son état propre, son origine et les commits attendus ; ne jamais utiliser de force-push, reset destructif ou réécriture de l’historique. Les commits V6 historiques sont intégrés par avance rapide et leurs worktrees ne sont retirés qu’après vérification.
