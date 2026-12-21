
# Reprise IA — capsules autonomes et GO LIVE

## Avant de coder

Lire [AGENTS.md](../../AGENTS.md), [INDEX.md](INDEX.md), [contrat V6](../RELEASE_AUTONOME_V6.md), [registre daté](../QUALIFICATION_OFFLINE_V6_2026-12-20.md) et [cycle de mise à jour](../SAFE_INSTANCE_UPDATE_LIFECYCLE.md). Vérifier branche, HEAD, arbres Git propres et propriétaire. Un snapshot, une doc, un journal et une certification sont quatre choses distinctes.

## Où travailler

Le snapshot Manager remis le 20 décembre à 19 h 59 contient les correctifs Facet et signature, mais **pas** `kx_shared/offline_images.py`, `tests/test_offline_renderer_v62.py` ni l'export monoplateforme. Le code V6 a été qualifié initialement dans Tandem_Local/capsule-offline-v6/manager sur feat/capsule-offline-v6. Le propriétaire travaille désormais directement sur **main** des dépôts principaux, sans branches secondaires. Le pack MAIN doit intégrer exactement ces commits dans main par avance rapide. Vérifier que main contient le commit Builder ead9c6ae429e5acb487319b885ad9351ec0578b1 et les fichiers V6 avant de reprendre. Si ce commit est absent, retrouver le worktree historique ou un snapshot/ref réel ; ne pas réimplémenter V6 depuis l’ancien checkout.

Sources à lire dans le checkout main réel : `kx_builder/package.py`, `kx_builder/verify.py`, `kx_shared/offline_images.py`, `kx_agent/runtime/compose.py`, `kx_agent/security/release_admission.py`, `kx_agent/actions.py`, `kx_manager/services/deploy.py`. Tests : `tests/test_offline_renderer_v62.py`, `tests/test_agent_release_admission_lot1c.py`, `tests/test_branch08_bilateral_admission.py`.

## Étape en cours

V6.3.3 terminé localement pour la candidate du registre ; reprendre V6.4. Conserver sa signature et les sources épinglées. La documentation peut avancer séparément mais ne change pas la provenance du Builder de la capsule. Ne pas modifier le produit ou les Worlds épinglés pour une mise à jour documentaire. KonnaxionDiag est documenté directement sur main ; conserver son commit historique enregistré dans le reçu candidat, distinct du commit documentaire. Les patches futurs sont traités directement sur main avec des commits vérifiés.

- V6.4 : vérifier le reçu et la capsule, obtenir des SBOM réels à partir des archives, observer le VPS en lecture seule, établir la représentation image, l'infrastructure et la provenance, connecter les composants du ReleaseSet.
- V6.5 : qualification indépendante complète, preuves S09/SEC, S14 et décision signée réelle.
- V6.6 : Agent cible, confiance, préparation protégée, sauvegarde, mesure et reprise.
- V6.7 : approbation explicite, une activation via le workflow officiel, contrôle produit et reçus.

## Ce que l'IA ne doit jamais faire

Ne pas prétendre que les versions dans un snapshot sont celles de la branche active. Ne pas forger de PASS, SBOM, attestation, provenance, mesure, statut de déploiement ou qualification manquante. Ne pas désactiver le PEP ni le contrôle cryptographique, convertir des tags mutables en preuve, introduire une dépendance registre au runtime, exposer clés privées ou secrets, écraser la capsule ou ses backups, réinstaller le VPS ou rejouer une opération inconnue.

## Forme des interventions

Fournir des blocs PS7 adaptés aux chemins réels. Prévisualiser et vérifier les prérequis ; utiliser les commandes propriétaires, les fonctions/CLI vérifiées et les tests pertinents. Séparer lecture seule, écriture locale, commit, push et effet distant. Pas de push, migration ou GO LIVE sans autorisation explicite. Ne pas afficher les secrets. Consigner le commit, les fichiers changés et les résultats exacts, et mettre à jour le registre daté sans réécrire les preuves historiques.

## Reprise V6.5.1

Le staging V6.4C du 20 décembre 2026 est observé et conserve la candidate originale. Lire [le contrat de préactivation V6.5.1](../PREACTIVATION_OFFLINE_V65.md). L'intégration du producteur et du vérificateur n'est ni une preuve S09 réelle ni une admission ; poursuivre sur main exclusivement après tests, et ne pas modifier le VPS pendant ce jalon.
