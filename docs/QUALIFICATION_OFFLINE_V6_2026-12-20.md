
# Registre de qualification offline V6 — 20 décembre 2026

## Périmètre et provenance

Ce registre rapporte les journaux PowerShell transmis par l'opérateur (V6.3.1, V6.3.2 et V6.3.3). Il ne certifie pas un VPS. Les deux snapshots remis à 19 h 59 proviennent de checkouts qui ne contiennent pas les correctifs V6 ni ce registre avant l'overlay. Les fichiers Python de ces snapshots ne doivent pas écraser la branche locale qualifiée.

| Repère | Observation |
|---|---|
| Branche de développement | feat/capsule-offline-v6 |
| Commit V6.2 | 9931b41 (journal opérateur) |
| Commit de Builder qualifié et utilisé | ead9c6ae429e5acb487319b885ad9351ec0578b1 |
| Docker local | 29.7.2, linux/amd64 |
| Capsule candidate | konnaxion-v14-release-2026.12.20-offline-1825166f.kxcap |
| Version | 2026.12.20-release.193304 |
| Taille rapportée | 1,33 Gio (arrondi PowerShell) |

Les SHA-256 complets de la capsule et de son manifeste, ainsi que les commits produit/Worlds/Diag exacts, ne figurent pas dans les journaux fournis. Les lire dans le `release-candidate.json` local vérifié et dans `verification.json`. Ne jamais les déduire d'un nom ou écrire de valeurs fictives.

## Observations

| Contrôle | Résultat |
|---|---|
| V6.2 | 36 tests réussis (local) |
| V6.3.2 | Import isolé, identité et création stoppée : six images distinctes vérifiées |
| V6.3.2 | 36 tests réussis (régression locale, suites recouvrantes) |
| V6.3.3 | Capsule construite, signature stricte vérifiée |
| V6.3.3 | Huit archives, inventaires runtime et politiques vérifiés |
| SBOM | Syft absent ; SBOM non produit |
| ReleaseSet qualifié / verdict production | Non obtenus |
| Agent modifié sur VPS / activation | Non observés |

### Identités OCI reportées

| Service | Identité du manifeste |
|---|---|
| frontend-next | sha256:acf8039d0d96da032be5c355fa8addbb350b7b1503e28bb3812633bb7f3800a2 |
| django-api | sha256:1be8548f8ee164eef157c127717f8c360e8ea299f2b77988e879b25c2fd90ac3 |
| traefik | sha256:8516638b18e67e999d293e4ff0e5baf7807674cd4bdd3d36d448497bcbf0a174 |
| postgres | sha256:cedbd4a3809524b5d1c29fb855a695d9c688f1916ee29c07620ef35efe1d9732 |
| redis | sha256:c7c06738161aac0b7b5ed889ae9a780d6b7a02a9539da30450d2be128e296730 |
| celeryworker | sha256:1be8548f8ee164eef157c127717f8c360e8ea299f2b77988e879b25c2fd90ac3 |
| celerybeat | sha256:1be8548f8ee164eef157c127717f8c360e8ea299f2b77988e879b25c2fd90ac3 |
| media-nginx | sha256:4f15ae9562a7d03826a0c06d51cf5f628b52944ef5f5d90ab01723f843f4d8fa |

Ne pas substituer ces identités à une mesure côté Agent. Le mode de représentation image du Docker VPS reste à qualifier.

## Portes ouvertes

Reprendre à V6.4 : SBOM, infrastructure, provenance, contrat de staging, vrais producteurs S09 et ReleaseSet. Puis campagnes et décision signée, Agent et confiance publique, sauvegardes et test de reprise, GO LIVE contrôlé. Le site de production n'a pas été mis à jour par les qualifications locales.

## Alignement Git demandé ensuite

Le propriétaire a demandé de poursuivre directement sur main, sans branches secondaires. Les identifiants de commits et le nom de branche ci-dessus restent des faits historiques de construction. L’intégration sur main ne change ni les octets de la capsule ni son commit Builder d’origine ; consigner la réussite et le HEAD de publication après exécution réelle du pack.

## Addendum daté du 21 décembre 2026

V6.5.5 : Docker 26.1.5+dfsg1, Compose 2.26.1-4, overlay2, huit archives chargées et huit conteneurs créés sans start (six images distinctes), nettoyage confirmé. `production_qualification=false`. Candidate SHA-256 `db0e9f6e8c9f3546ea2e5d44af16db8c54b88efb374ea2ce9e24ae006a9cca67`; index SBOM SHA-256 `658b0fe5e3457d8d45851308af011777b5cb7d29f28f4a8d1a7077683614faa2`. Rapport opérateur local `v655-20261221-080109132/docker26-probe.json`. Ne pas promouvoir cette mesure comme S09 ou verdict PEP. Voir [V6.6A](NATIVE_GO_LIVE_V66A.md).
