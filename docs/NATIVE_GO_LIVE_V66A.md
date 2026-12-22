> **V6.7 — référence opératoire actuelle :** [guide V6.7](GO_LIVE_V67.md). Les jalons, rapports et procédures précédents restent historiques; ne pas les prendre pour une admission de production.

# GO LIVE autonome V6.6A — continuité du workflow propriétaire

Date : 21 décembre 2026. Base Manager : `cd52ca80180afc7006be4a39dc5d75c72919d4e0`. Base Diag observée : `b28391c76be433bef0f40c0a52b5bacc894c7d39`. Branche unique : main. Cette livraison est une intégration **locale à tester**, pas une intervention sur le VPS ni une autorisation de release.

## Observation réelle V6.5.5

Le journal opérateur montre Docker 26.1.5+dfsg1, Compose 2.26.1-4, overlay2 classique, Linux AMD64. La candidate `konnaxion-v14-release-2026.12.20-offline-1825166f.kxcap` (SHA-256 `db0e9f6e8c9f3546ea2e5d44af16db8c54b88efb374ea2ce9e24ae006a9cca67`) et l'index SBOM (`658b0fe5e3457d8d45851308af011777b5cb7d29f28f4a8d1a7077683614faa2`) ont été vérifiés. Rapport `qualification/<candidate>/v655-20261221-080109132/docker26-probe.json` : 8 archives chargées, 8 conteneurs créés sans start, 6 images distinctes, références config-digest, pull_policy never, aucun build/pull applicatif, réseau none, cleanup_verified true et production_qualification false. La preuve reste locale et ne constitue pas un verdict S09 ou PEP.

## Réutiliser la chaîne native

- `operation_jobs._run_one_click_release` reste propriétaire de l'orchestration, `deploy.deploy_droplet` du déploiement, l'Agent de l'admission.
- `_make_manager_bootstrap_archive` utilise maintenant Git archive HEAD, depuis main propre, sans répertoire local récursif ni modes Windows. Les membres non réguliers et les clés privées potentielles sont rejetés. Extraction native normalisée; contrôle root/non-écriture groupe/autres sur les répertoires de code. **Ce n'est pas un audit intégral** de l'installation antérieure, des parents, du venv, des ACL ou de systemd. Le refresh historique remplace le code en place et redémarre l'Agent : l'opérateur doit qualifier la cible et le plan de reprise avant de le lancer.
- Le build normal ne doit plus écraser une release quotidienne. Une candidate spécifique n'est sélectionnée que par `capsule_file`, `release_candidate_sha256` (64 hex) et `release_prepare_only=true` avec `one_click_release=true`, `background_job=true`, `confirmed=true`. Vérification stricte avec la clé publique release persistante, sans génération de clés ni rebuild. Une sélection UI ordinaire ne devient jamais implicitement cette candidate.
- Le mode préparation est un jalon du même job natif. Prérequis : Agent déjà mis à jour/provisionné, candidate **déjà transférée et importée**, politique Agent-owned offline et composants ReleaseSet réels disponibles, sauvegarde/restauration contrôlées, opération unique. Aucun fallback bootstrap ni rotation de confiance pendant ce jalon. Il ne recopie ni n'écrase la capsule; il ne réimporte pas un identifiant existant. Il exige l'instance existante, conserve la configuration réseau, puis appelle `instance.update(prepare_only=true, prepare_release_images=true, release_candidate_sha256=...)`.
- L'Agent vérifie le fichier canonique et la signature, le binding de la politique et l'inventaire importé. Il réutilise sa propre sauvegarde vérifiée et son snapshot de fichiers de contrôle. Après Security Gate (allowlist offline issue de la politique/inventaire, pas du caller), il charge les archives, mesure les IDs et le Compose effectif, vérifie l'absence de dérive. Aucun down, migration, up, publication Universe ou qualification HTTPS dans ce mode. En échec, le rollback des fichiers de contrôle natif reste en place, les images chargées peuvent rester dans Docker : ne pas prune ni rejouer une opération inconnue.
- Le retour `prepared-not-admitted`, `activated:false`, `production_qualification:false` est distinct d'une admission. Le Manager exige le reçu mesuré et une sauvegarde vérifiée. La mesure locale des images seule ne suffit pas.

## Prochaines portes — ne pas les contourner

1. Vérifier les tests du pack sur les vrais dépôts main synchronisés, puis publier main. Aucun effet distant par l'installation.
2. Comparer le dernier job natif échoué et l'état réel des conteneurs et des fichiers de contrôle : il est possible qu'une préparation précédente ait modifié le Compose sans activer les conteneurs. Ne pas supposer la concordance. Auditer toute l'installation Agent, ses parents, venv, ACL, service, confiance et dépendances Diag avant refresh; préparer un plan de retour contrôlé, et examiner les sauvegardes/restaurations. Utiliser le refresh natif, pas une réinstallation de l'OS ou une remise à zéro des données.
3. Planifier le transfert et import préalables via les actions natives, avec validation de la destination et de l'identité et sans écrasement. Préparer la politique Agent-owned et les composants ReleaseSet, les clés publiques/privée Gate distinctes, les permissions exactes. L'exécution de ce provisionnement et l'appel de préparation sont des **jalons distincts encore non réalisés**; ne pas appeler la préparation tant qu'ils manquent. Le modèle de politique n'est pas une autorisation.
4. Utiliser le producteur V6.5.1 (`kx_agent.security.preactivation`) sur la préparation réellement mesurée. KonnaxionDiag doit obtenir ses preuves et son vrai verdict signé, indépendant, frais; PEP strict non modifié. `instance.start` est déjà natif. L'enchaînement final reprise/admission → activation → publication Universe et santé finale reste à intégrer/tester pour la candidate préparée; ne pas cliquer sur l'ancien bouton GO LIVE build-and-deploy pour reprendre cette candidate.
5. Une seule activation sous approbation explicite après toutes les portes. Ne pas confondre résultat d'installation, preuve laboratoire, préparation VPS et mise en production.


## Reprise V6.6A.1 — 21 décembre 2026

Premier passage Windows : 119 tests réussis, 6 échecs, aucun push. Le commit
local `48327f37fbae9e88ebf66692943ac47629f7a073` est conservé. Trois tests
simulés héritaient des variables Droplet/Netcup de l'opérateur; corriger les
fixtures, sans modifier les priorités de configuration ni le preflight Netcup.
Trois régressions étaient déjà présentes dans le bootstrap historique des
données initiales : lecture exacte de l'URI transférée, échappement du contrôle
backslash et compatibilité du paramètre transaction_timeout de PG17 avec PG16.
Le pack rétablit ces protections, identifie la version cible et prépare le SQL
compatible avant l'arrêt des services. Pour cette voie PG16, nettoyage et
restauration utilisent une transaction commune. Ce correctif ciblé ne garantit
pas la portabilité de tous les schémas de PG17 vers PG16. Une restauration réelle
sur base jetable reste à qualifier séparément. **Ne jamais appeler le bootstrap
des données initiales pour la mise à jour du VPS existant.** La voie autonome
native, l'admission Agent-owned et les étapes restantes ci-dessus sont inchangées.
Relancer exactement les 13 fichiers de tests avec Diag réel, sans échecs ni skip,
puis publier les deux commits locaux sur main uniquement.

## V6.6C.1 - Identifiants de capsules autonomes

Accepter le format historique ainsi que
konnaxion-v14-release-YYYY.MM.DD-offline-<8 hex minuscules>.

Conserver la capsule originale signee, son SHA256 et
les portes cryptographiques et PEP.

Apres actualisation de l Agent, reprendre la verification
native de la capsule deja transferee. Aucun rebuild,
retransfert, import premature ou GO LIVE.
