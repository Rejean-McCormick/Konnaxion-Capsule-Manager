> **V6.7 — référence opératoire actuelle :** [guide V6.7](GO_LIVE_V67.md). Les jalons, rapports et procédures précédents restent historiques; ne pas les prendre pour une admission de production.


# Capsule autonome V6 — contrat et parcours de release

**Statut au 21 décembre 2026 :** V6 intégrée dans main (publication V6.5.1 rapportée et contrôlée sur GitHub). Qualification Docker 26 V6.5.5 laboratoire réussie, production non admise. Reprendre selon [V6.6A](NATIVE_GO_LIVE_V66A.md). Les mentions historiques de worktrees et étapes sont conservées pour provenance.

## Décision et portée

Le choix A conserve les capsules `.kxcap` autonomes : les huit archives Docker sont embarquées, leur identité et leur intégrité sont vérifiées et aucun registre externe n'est nécessaire pour charger et activer la release. Un build local peut utiliser les caches, des images de base et les dépôts de dépendances. Le mode historique de références digest-pinned de registre reste distinct. La décision ne dispense d'aucune barrière de sécurité.

## Autorités et documents

| Propriétaire | Responsabilité |
|---|---|
| Konnaxion | Produit, code intégré et données applicatives |
| Konnaxion_Worlds | Moteur Universe/World et ses migrations |
| Capsule Builder | Construction, archives, manifeste, checksums, signature |
| Capsule Manager | Orchestration, transfert, import, préparation et suivi |
| KonnaxionDiag | Qualification indépendante, ReleaseSet et verdict signé |
| Capsule Agent | Politique locale, mesures indépendantes, admission, exécution |
| Opérateur habilité | Approbations explicites des effets de production |

Lire [DOC-03](DOC-03_Konnaxion_Capsule_Format.md), [DOC-08](DOC-08_Konnaxion_Runtime_Docker_Compose.md), [admission Branch 08](BRANCH08_RELEASE_ADMISSION.md), [cycle de mise à jour](SAFE_INSTANCE_UPDATE_LIFECYCLE.md) et [DOC-14](DOC-14_Konnaxion_Operator_Guide.md). Les exigences de protection des données, de confiance et de reprise restent applicables.

## Contrat technique local V6

Dans les commits V6 localement qualifiés (à intégrer par avance rapide à main), le Builder exporte explicitement `linux/amd64` (Docker local 29.7.2). Confirmer l'architecture et le comportement du Docker cible avant de qualifier un VPS. Ne pas généraliser cette preuve à toutes les architectures.

Les huit services sont frontend-next, django-api, traefik, postgres, redis, celeryworker, celerybeat et media-nginx. Les trois services Django/Celery réutilisent une même image ; six images distinctes sont donc à qualifier, mais huit entrées d'archive sont requises.

L'inventaire signé `images.yaml` porte les champs `service`, `image` (tag informatif), `archive_path`, `sha256`, `size_bytes`, `image_id`, `image_config_digest`. Ne pas confondre le digest des octets de l'archive, du manifeste OCI et de la configuration. Le mode Agent `image_reference_mode = capsule-image-id-v1` sélectionne explicitement `image_identity_kind = docker-id` ou `config-digest` selon un test réel du Docker cible.

Le Compose effectif doit utiliser des références immuables qualifiées, `pull_policy: never`, sans `build`. `docker load` précède la mesure des identités effectives. Un manifeste importé sous un tag temporaire n'est pas une preuve de chargement sur le VPS. Le code du Manager ne décide pas de la politique de confiance.

## Exécution contrôlée de la release

1. Conserver la capsule candidate exacte et ses SHA-256, sa vérification stricte et son inventaire. Ne pas reconstruire pour une reprise documentaire. Toute nouvelle capsule est une nouvelle candidate.
2. Produire le SBOM réel des images embarquées (scanner local, sans pull du runtime), lier les huit archives, établir la provenance des commits et du Builder ayant effectivement construit l'artefact.
3. Observer le VPS en lecture seule, sélectionner la représentation d'image supportée, décrire l'infrastructure et le Compose effectif attendu. Ne pas prendre la configuration courante comme preuve de la candidate.
4. Constituer le ReleaseSet à partir de ses huit composants : source, capsule, images, runtime_pack, policy_bundle, infra_manifest, sbom, provenance. Configurer les vrais fichiers relatifs et maintenir un arbre Git propre. Les chemins et octets sélectionnés doivent correspondre côté Agent.
5. Intégrer les producteurs de preuves, notamment le Security Gate signé et S09. Exécuter les campagnes indépendantes requises, les contrôles SEC et S14 ; obtenir un vrai verdict PASS signé, exact, frais et approuvé. Le simple inventaire, la signature de capsule ou un ReleaseSet complet ne suffit pas.
6. Préparer l'Agent Linux et son Python avec KonnaxionDiag 4.2.5 ; qualifier son code, sa compatibilité et les clés publiques de confiance. La politique Agent, sous `/etc/konnaxion/release-admission/<instance-id>.json`, est protégée et sélectionne les fichiers exacts, le mode offline, le ReleaseSet, le verdict et ses clés de confiance.
7. Vérifier l'identité du serveur, les sauvegardes et la restauration isolée, ainsi que le plan de reprise. Importer la capsule exacte, préparer les contrôles sans activation et effectuer les mesures indépendantes requises. Si la préparation modifie des contrôles, utiliser exclusivement le workflow supporté et préserver l'état antérieur.
8. Après approbation explicite, une seule opération de mise à jour active la release via l'Agent : Security Gate, import/chargement, admission avant arrêt/migration/redémarrage, santé des huit services, SQL authentifié, migrations, TLS et tests produit.
9. Conserver les reçus de déploiement et de reprise ; vérifier la version réellement servie, pas seulement le statut UI ou les métadonnées Compose.

Les états restent séparés : construit, signé, importé, candidat qualifié, admis, activé, sain et vérifié en production. Une porte manquante bloque ; ne pas falsifier d'attestation ou recopier le digest signé comme mesure.

## Protection des données et secrets

Conserver les volumes et les secrets de l'instance, le domaine, les alias, le profil réseau, les sauvegardes. Ne pas réinitialiser un VPS fonctionnel pour une mise à jour. Ne pas contourner le PEP, désactiver les contrôles, écraser la capsule ou relancer aveuglément après une interruption inconnue. Une migration potentiellement commise exige une évaluation de compatibilité avant rollback ; ne pas restaurer automatiquement.

Les clés privées de signature de capsule et d'autorisation de release sont à gérer séparément par les autorités approuvées ; ne pas les committer, les publier ou les transférer au VPS.

## Reprise actuelle

Voir [registre de qualification](QUALIFICATION_OFFLINE_V6_2026-12-20.md) et [guide IA](ai/RELEASE_AUTONOME_HANDOFF.md). Ce parcours V6.4–V6.7 est un découpage opératoire, pas un numéro de version déjà publié.

## Reprise V6.5.1

Le staging V6.4C du 20 décembre 2026 est observé et conserve la candidate originale. Lire [le contrat de préactivation V6.5.1](PREACTIVATION_OFFLINE_V65.md). L'intégration du producteur et du vérificateur n'est ni une preuve S09 réelle ni une admission ; poursuivre sur main exclusivement après tests, et ne pas modifier le VPS pendant ce jalon.

## Reprise actuelle (21 décembre 2026)

Le jalon V6.5.5 a vérifié les huit archives sur Docker 26.1.5/overlay2, sans démarrage ni production. Les commits main V6.5.1 étaient publiés et les 105 tests rapportés réussis. Reprendre via [V6.6A, chaîne native](NATIVE_GO_LIVE_V66A.md), qui prévaut sur l ancien ordre de préparation/admission de ce document. Pas de pipeline parallèle ni nouvelle capsule obligatoire.
