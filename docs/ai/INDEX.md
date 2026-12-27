> **Consolidation du 24 décembre 2026 (correctifs locaux proposés) :** [contrat et limites](../CONSOLIDATION_UNIVERSES_2026-12-24.md). Les procédures et preuves natives précédentes demeurent applicables.

> **V6.11.7 — reprise après échec Compose pendant le GO LIVE :** [correctif et procédure native](../GO_LIVE_V6117_COMPOSE_COMPAT.md). Ne pas réinitialiser PostgreSQL ni rejouer une activation incertaine. Réutiliser la préparation et les preuves valides, contrôler le PEP réel et vérifier HTTPS.

> **Référence active V6.11 — GO LIVE et profil Développement :** [guide opératoire et consignes IA](../GO_LIVE_V611_DEVELOPMENT.md). Lire en premier pour toute reprise de capsule autonome. Standard et Renforcé inchangés ; Développement explicitement non Standard, aucune preuve inventée.

<!-- koa-multilingual-v6-20261129:begin -->
> **Référence de développement multilingue :** [Architecture multilingue du dépôt](../MULTILINGUE_ARCHITECTURE.md). Elle décrit le fonctionnement cible achevé et prévaut sur les anciennes orientations linguistiques. Les [adaptations et vérifications du code](../CODE_A_METTRE_A_JOUR_MULTILINGUE.md) sont suivies séparément. Les états de version, preuves historiques, verrous et contrats d’exécution propriétaires restent inchangés.
<!-- koa-multilingual-v6-20261129:end -->

> **V6.7 — référence opératoire actuelle :** [guide V6.7](../GO_LIVE_V67.md). Les jalons, rapports et procédures précédents restent historiques; ne pas les prendre pour une admission de production.

<!-- kOA Doc Server · Docs IA · lot 03 · projet : Konnaxion_Capsule_Manager · proposition dérivée à valider -->
# Navigation IA — Konnaxion_Capsule_Manager

<!-- kx-offline-v6:begin -->
## Reprise du chantier GO LIVE offline V6

Commencer par [le guide IA](RELEASE_AUTONOME_HANDOFF.md), [le contrat](../RELEASE_AUTONOME_V6.md) et [les observations datées](../QUALIFICATION_OFFLINE_V6_2026-12-20.md). Les empreintes de SmartDump restent historiques : vérifier les sources du checkout réel.
<!-- kx-offline-v6:end -->


**Objet constaté :** Constructeur et gestionnaire de capsules Konnaxion, préparation des installations et opérateur d’admission.

**Frontière de responsabilité :** La construction de capsule, le diagnostic indépendant et le PEP restent séparés; le Manager ne contourne pas les règles de release.

**Source :** `SmartDump_20261120_221507.zip` → `Konnaxion_Capsule_Manager_Code_snapshot.zip` (20 novembre 2026). Le chemin Windows est une déclaration de snapshot, pas une vérification de l'état actuel.

**Statut :** Documentation de navigation dérivée de sources propriétaires, à revoir. Ce document ne vaut ni profil d'ingénierie mesuré, ni certification, ni permission d'exécution.

## Ordre de lecture — fichiers réellement présents dans la capture

1. [`README.md`](../../README.md) — SHA-256 `407275eba6d78827…` dans la capture.
2. [`docs/DOC-02_Konnaxion_Capsule_Architecture.md`](../../docs/DOC-02_Konnaxion_Capsule_Architecture.md) — SHA-256 `ec7f2f524c76cb47…` dans la capture.
3. [`docs/DOC-07_Konnaxion_Security_Gate.md`](../../docs/DOC-07_Konnaxion_Security_Gate.md) — SHA-256 `d751f2c2947a8af1…` dans la capture.
4. [`docs/BRANCH08_RELEASE_ADMISSION.md`](../../docs/BRANCH08_RELEASE_ADMISSION.md) — SHA-256 `70c63095be6a229b…` dans la capture.
5. [`pyproject.toml`](../../pyproject.toml) — SHA-256 `6fafe2365286cd36…` dans la capture.

## Contrats actualisés — 2 décembre 2026

Pour le déploiement géré, lire [DOC-00](../DOC-00_Konnaxion_Canonical_Variables.md), [DOC-08](../DOC-08_Konnaxion_Runtime_Docker_Compose.md), [DOC-09](../DOC-09_Konnaxion_Backup_Restore_Rollback.md), [DOC-10](../DOC-10_Konnaxion_Builder_CLI.md), [DOC-14](../DOC-14_Konnaxion_Operator_Guide.md) et [DOC-17A](../DOC-17A_Konnaxion_GUI_Action_Payload_Contract.md). Consulter les notes [secrets](../POSTGRES_CREDENTIAL_SOURCE_OF_TRUTH.md), [update](../SAFE_INSTANCE_UPDATE_LIFECYCLE.md), [signature](../BUILDER_SIGNATURE_VERIFICATION.md), [récupération](../AGENT_NATIVE_CONFIG_AND_RECOVERY.md) et le [registre daté](../QUALIFICATION_2026-12-02.md). Les empreintes historiques ci-dessus ne sont pas des empreintes du checkout corrigé. Une préparation ou une sauvegarde vérifiée ne constitue pas une activation ou un test de restauration.

## Parcours recommandé pour une intervention assistée par IA

1. Identifier la question, le sous-système concerné et les responsabilités du propriétaire.
2. Lire les documents ci-dessus **dans cet ordre**; consulter les contrats et consignes propriétaires plus récents si le checkout a évolué.
3. Lire les contrats de build et d’action UI, vérifier les artefacts et signatures, utiliser les prévols sur la cible sans GO LIVE implicite.
4. Établir les vérifications effectivement disponibles dans la révision locale, consigner les résultats et ne conclure qu'à l'intérieur du périmètre couvert.
5. Proposer les changements; demander une décision explicite avant toute écriture à effet, déploiement, publication ou promotion de preuves.

## Risque propre à ce dépôt

Ne pas exécuter de commande de déploiement, de remplacement VPS ou de reprise de données sur la seule base d’un guide IA.

## Compléments

- [`AI_CONTEXT.md`](AI_CONTEXT.md) : règles de travail et frontières de confiance.
- `AGENTS.md` : s'il existe déjà chez le propriétaire, ses consignes priment sur ces propositions; sinon l'overlay peut en ajouter un sans remplacement.
- `PROFIL_INGENIERIE.md` : optionnel, uniquement après exécution réelle de RepoSurveyor sur un dépôt local et accord explicite pour sa copie.
- Le Framework Kristal v11 est un standard documentaire **facultatif** : lire le profil réellement verrouillé, sans imposer de migration.

<!-- operations-documentary-03-20261211:begin -->
## Organisation-operations — candidate review route (2026-12-11)

Read [DOC-09_Konnaxion_Backup_Restore_Rollback.md](../DOC-09_Konnaxion_Backup_Restore_Rollback.md). The Backup Set and Restore Plan remain authoritative; do not equate a Kristal reference with a verified restore or expand Agent privileges. This is a documentary design, not an adopted contract or new qualified capability.
<!-- operations-documentary-03-20261211:end -->

## Jalon actuel 21 décembre 2026

[GO LIVE natif V6.6A](../NATIVE_GO_LIVE_V66A.md) : priorité pour reprendre les capsules autonomes. Qualification Docker 26 locale réussie; aucune admission production.

## Routage UCKK — incident résolu le 27 décembre 2026

Lire [le contrat UCKK et le relevé de résolution](../UCKK_EDGE_INTEGRATION_2026-12-26.md)
avant de modifier le générateur Traefik, le profil réseau ou le routage
du VPS `konnaxion-prod`. Le correctif `d184fd7` et l'UPDATE AGENT ont
été intégrés; l'opt-in root-owned est actif et les trois redirections UCKK
ont été vérifiées en HTTPS (HTTP 307), sans GO LIVE ni republication Moodle.
Préserver l'autorité du générateur et ne jamais effacer ou réimporter
aveuglément des routes externes. La prochaine régénération réelle doit
être vérifiée lors d'une opération native autorisée; EKOLE est un sujet
distinct non qualifié. Aucune modification du PEP ni preuve d'admission
de release ne résulte de cette reprise de routage.
