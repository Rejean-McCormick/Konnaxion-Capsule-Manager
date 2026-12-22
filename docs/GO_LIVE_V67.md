# GO LIVE V6.7 — une voie native, deux niveaux de contrôle

> Historique V6.7. Voir [le guide V6.8](./GO_LIVE_V68.md) pour la reprise et le contrat actif.

21 décembre 2026. Base auditée : Manager `74d73c16b109272dc03c98fd1076e0d8aae5abcf`, Diag `a90b3c185f3e1ec746a46df4f890313f7a1dbfc4`. Livraison de code et tests sur main, pas un certificat de production. Ce document prévaut pour l'orchestration V6.7 sur les procédures ponctuelles V6.6 et les packs de reprise.

## Expérience opérateur

- **UPDATE AGENT** (page Deploy) : maintenance distincte, seulement lorsqu'une version de l'Agent doit changer. Une opération native en arrière-plan, archives de main propre, nouveau venv uv relocatable et verrouillé, Diag inclus, essai de déplacement avant arrêt. L'unité systemd, le token et la clé publique restent en place; le code précédent est conservé. En échec de cutover, tentative de restauration de l'ancien répertoire et service. Pas de manipulation des volumes, des conteneurs applicatifs ou des politiques. Contrôler le rapport de retour si la restauration échoue. Ce chemin suppose l'Agent Linux existant, sain, les outils et l'unité déjà provisionnés. Il ne constitue pas un audit système complet.
- **GO LIVE** (Dashboard) : vérifie l'Agent privé compatible, la politique offline et la clé persistante avant de construire. Aucune mise à niveau systématique de l'Agent, aucun bootstrap, aucune rotation de clés. Build signé unique par release (suffixe offline hex), sans écraser l'artefact du même jour. Conserve SHA256. Comme la politique V6 est liée à une candidate, le résultat d'un nouveau build est `awaiting-policy`, **pas une mise en ligne**.
- Après provisionnement indépendant de la politique et du draft ReleaseSet associés à cette candidate, utiliser le bouton de continuation **PREPARE CANDIDATE** du job, ou **PREPARE EXISTING SIGNED RELEASE** sur Deploy en indiquant le fichier local original et son SHA256 connu. Reprise V6.6 des candidats déjà importés possible via la préparation native sans transfert. Les fichiers canoniques de même SHA sont réutilisés. Un conflit d'identifiant/digest bloque; pas d'écrasement, pas de rebuild, pas de retransfert d'un fichier canonique exact.
- La préparation vérifie/import le fichier signé dans l'Agent, exécute la mise à jour native en mode préparation (une sauvegarde vérifiée réalisée par l'Agent, rendu des contrôles, Security Gate, chargement et mesure des images), sans down, migration, up ni publication Universe. Ce n'est pas une qualification. La préparation change les fichiers de contrôle; les anciens conteneurs peuvent continuer à tourner. Conserver le reçu `prepared-not-admitted`.
- **Autorité indépendante** : sur la véritable préparation exécuter le producteur `kx_agent.security.preactivation` selon [V6.5.1](PREACTIVATION_OFFLINE_V65.md), puis Diag sur les mêmes octets, avec ses vraies preuves, sa clé d'autorité et le verdict signé. Installer les documents dans les chemins protégés sélectionnés par la politique. Ni Manager ni pack ne s'autorisent eux-mêmes.
- Sur le job de préparation, **GO LIVE — RESUME ADMITTED CANDIDATE** : vérification préalable de l'admission réelle (lecture seule). Si manque une preuve ou si elle est expirée, aucun essai d'activation n'est consommé. Sinon, un claim persistant empêche de rejouer automatiquement ce start, y compris en cas de réponse perdue. Agent contrôle encore le fichier, les images immuables déjà chargées et le PEP avant arrêt/migration/up. Plus de deuxième backup ni docker load systématique sur cette reprise. Publication Universe, santé native et HTTPS suivent; vérifier les identités des conteneurs réels.

Si un job échoue après la mise en route ou si la connexion est perdue, examiner l'état réel et les logs avant toute nouvelle opération. Le claim Manager n'est pas une transaction distribuée; aucun rollback automatique des données/migrations. Une préparation ne protège pas d'un autre opérateur concurrent : n'exécuter qu'une opération mutante sur l'instance à la fois. Une instance neuve relève du provisioning séparé, pas de cette voie de reprise.

## Mode standard et renforcé

| Reste obligatoire (standard) | Ajout renforcé |
| --- | --- |
| Agent privé, politique Agent-owned offline, signature capsule et digests, backup vérifié, Security Gate PASS/WARN selon contrat historique, mesures effectives, ReleaseSet complet, preuves S09/SEC/S13/S14 conformément à la politique, PEP indépendant PASS signé et non expiré, santé finale | Security Gate sans WARN et verdict indépendant PASS de campagne `release-all` émis au plus 15 min auparavant |
| Aucun pull/build applicatif au runtime, références immuables et `pull_policy: never` | Aucun droit de contourner le standard |

La case **Reinforced checks** est facultative pour l'opérateur. Une politique Agent avec `require_reinforced_checks: true` l'impose, même si la case n'est pas cochée. Une préparation enregistrée comme renforcée conserve ce choix en reprise. Pas de changement des exigences existantes du moteur Diag; pas de mode « ignore », de preuve de laboratoire promue ni d'allègement automatique des tests par diff. La durée de 15 min ne prolonge jamais les expirations déjà applicables.

## État du VPS connu par les journaux opérateur

Capsule originale `konnaxion-v14-release-2026.12.20-offline-1825166f.kxcap`, SHA256 `db0e9f6e8c9f3546ea2e5d44af16db8c54b88efb374ea2ce9e24ae006a9cca67`, transférée mais vérification native refusée par l'ancien validateur. Le correctif ID est sur main; le dernier refresh a échoué lors de l'essai de relocation, sans cutover. Huit conteneurs applicatifs étaient inchangés. La candidate est conservée sous le staging protégé antérieur, pas nécessairement au chemin canonique des capsules. **Ne pas l'effacer ni la renommer.** Faire vérifier et placer ses octets exacts au chemin canonique par l'opérateur habilité avant de demander une réutilisation; V6.7 ne recherche pas les capsules dans les dossiers arbitraires du serveur. Le code ne répare pas implicitement une politique d'admission absente.

Le provisionnement protégé de la politique, le ReleaseSet complet, les preuves réelles et le verdict indépendant demeurent des jalons opérationnels à terminer. Voir [BRANCH08](BRANCH08_RELEASE_ADMISSION.md), [autonomie V6](RELEASE_AUTONOME_V6.md) et [préactivation](PREACTIVATION_OFFLINE_V65.md). Ne pas construire un faux ReleaseSet à partir de l'ancien snapshot de production. Les preuves labo Docker 26 sont des éléments de compatibilité, pas des preuves de sécurité VPS. L'intégration V6.7 ne lance ni refresh ni déploiement de production.

## Guide IA / maintenance

1. Lire ce document, AGENTS.md et les contrats liés avant de modifier le flux.
2. Garder le Builder/Manager/Agent/Diag comme autorités distinctes et les chemins natifs; ne pas coder un nouveau déployeur ou suite de scripts par opération.
3. Une vérification doit avoir un effet de sécurité ou de correction concret. Réutiliser les artefacts mesurés et les preuves encore valables; ne pas remplacer une mesure par une déclaration.
4. Main uniquement, modifications ciblées et tests bilatéraux avec `KONNAXIONDIAG_SOURCE` réel; ne pas publier une qualification partielle. Autorisation propriétaire avant effets de production.
5. Pas de purge d'images, d'écrasement des capsules, de génération de verdicts ou de clés de confiance, d'initialisation de données sur instance existante, de force-push, ni de retry aveugle d'un appel mutateur.
6. Le pack vérifie code et tests; le prochain vrai test doit parcourir l'interface et qualifier le chemin sur un VPS représentatif avant toute déclaration de succès de production.
