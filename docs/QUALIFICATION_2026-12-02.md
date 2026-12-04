# Local managed-runtime qualification — 2026-12-02

Scope: operator-transmitted PowerShell outputs and recovery diagnostic from 1–2 December 2026, not a new independent qualification campaign or release admission. Source baseline: `znapshot_Konnaxion_Capsule_Manager_12011344.zip` plus RootCause, UpdateLifecycle, BuilderSignature, NativePath and AgentConfig overlays. Preserve prior historical reports; suites overlap and are not additive.

| Evidence | Observed result |
|---|---|
| UpdateLifecycle Windows | 107 passed, 13.88s |
| BuilderSignature Windows | 175 passed, 25.93s, one TAR extraction deprecation warning |
| NativePath Windows | First 139 passed / 9 failed due to inherited root; after isolation 148 passed, 14.31s |
| AgentConfig Windows | 160 passed, 23.29s; all five overlays installed |
| Real Builder | v14, capsule version `2026.12.01-demo.2`, param `kx-param-2026.04.30`, 1,406,640,183 bytes |
| Strict verify/import | PASS; imported, verified, extracted true; SHA-256 `9119CFB88F0779633A15EA72A067318538E8D935F27FE53DF0E2275B100EF2B6` |
| Direct update | FAIL `recovery_required`; previous `konnaxion-v14-local-2026.09.08`, prepared `konnaxion-v14-demo-2026.12.01` |
| Backup | `demo-001_20261202_165824_pre_update`, artifact verification PASS; custom dump 878 bytes; `pg_restore --list` exits 0; 0 table definitions / 0 table-data entries |
| Runtime inspection | `KX-Recovery-Diagnostic-20261202-123813.txt`: all 8 old container IDs remained; beat restarting 1,474 times; old Django image `123836e4e9c2` vs new tagged image `9abf6e6d5695`; old frontend `5cb22b240b28` vs new `c04fbb0ecb83` |
| Prepared controls | Compose references new capsule, local_only/private, config --quiet exit 0; Gate WARN `firewall_enabled`, no blocking failures |
| PostgreSQL | Existing bind mount retained; `konnaxion` 7,699,479 bytes, 0 application tables, no public django_migrations; only non-template DBs `konnaxion` and `postgres`; no proof of historical data absence |
| Confirmed blocker | Windows AgentConfig/release admission both fail four Pydantic `path_type` fields; Docker availability passes. Corrective suite subsequently PASS, actual activation not rerun |

## Open gates

Recovery preflight, restart corrected Agent, explicitly authorized guarded activation, image identity, migration/schema coherence, authenticated SQL for API/worker/beat, stable beat, persistence after targeted restart, isolated backup restore rehearsal, broader KonnaxionDiag/SecurityDiag and release admission. No public deployment or production qualification claimed. Do not rerun update while Compose already names target. Preserve backup and data; no hand edits to runtime secrets. TAR extraction warning, durable interrupted-update orchestration, and application-level backup semantics remain open. See DOC-08, DOC-09, DOC-14 and AGENT_NATIVE_CONFIG_AND_RECOVERY.

## Addendum — 2 December, recovery preflight v2

Operator log: `qualification-Activate-20261202-173411-47332bfa.jsonl` (console excerpt). 41 installed source/document hashes matched; official Agent/Manager processes were freshly launched. Recovery preflight blocked with `gaierror`, before sending activation; eight original containers remained. Operator follow-up: `KX_HOST=konnaxion.local`, alias `www.konnaxion.local`, local_only/private; DNS error 11001, rendered and live Traefik binding 127.0.0.1:443 only, Agent config passes, public admission not required, activation marker absent. New local HTTPS readiness overlay addresses the confirmed protocol mismatch and removes the internal probe dependency on local DNS, retaining loopback-only transport and Host/SNI. Local certificate policy unchanged. Browser DNS is still unqualified.

Orgo test API and worker running; API healthy; 132 historical restarts each; test DB 79 tables and TCP/credential concordance, but no business-function qualification. MediKristal five versions remain stopped after common exit 255; past migrations succeeded and inspected env credentials concordant. Neither was recovered by the pack. No full backup restoration, actual Konnaxion activation or persistence evidence yet. Do not treat these observations as overall qualification.

## Addendum — clôture opérationnelle locale, 3 décembre 2026

Cette section actualise les « Open gates » et les constats historiques ci-dessus pour la campagne locale `demo-001` uniquement. Les observations antérieures ne sont pas effacées.

| Preuve opérateur | Résultat |
|---|---|
| Installation overlay Local HTTPS v3 | 7 fichiers vérifiés; 184 tests Windows réussis en 13,34 s; 44 empreintes vérifiées |
| `qualification-Activate-20261202-210420-e792ae31.jsonl` | END OK, 8 archives chargées, 8 conteneurs recréés et stables 75 s; SQL API/worker/beat 3/3; HTTPS loopback Host/SNI PASS; 135 tables, 105 migrations enregistrées |
| `qualification-Persist-20261202-212836-c728503f.jsonl` | END OK; quatre conteneurs applicatifs redémarrés; 8 services stables 75 s; schéma 135/105 conservé; PostgreSQL non redémarré |
| `qualification-Closure-20261202-214731-2d84e6a4.jsonl` (sortie console fournie) | Nouvelle sauvegarde `demo-001_20261203_024911_manual`, dump 504804 octets, SHA-256 `1595aa1802e17061452ba64f93588a2e8dc5ad3e49889edcec38c419c8c0ae04`; restauration PostgreSQL isolée sans réseau ni montages de production réussie, 135 tables/105 migrations; redémarrage PostgreSQL réussi, 7 autres services inchangés, SQL 3/3, disponibilité PASS, stabilité 75 s |
| `kOA-Docker-FinalDiag-20261203-104414.txt` et contrôle PS7 suivant | 8 services actifs, 13–14 h d'activité, aucune boucle de redémarrage ni conteneur actif unhealthy |

Capsule activée : `konnaxion-v14-demo-2026.12.01`, version `2026.12.01-demo.2`. Empreinte de l'archive dans le tableau historique ci-dessus. Les trois services Django exécutent l'image `9abf6e6d5695…`, le frontend `c04fbb0ecb83…`. La base avant activation n'avait pas de tables applicatives : il s'agit d'une initialisation réussie du schéma, pas d'une récupération démontrée de données métier historiques.

La campagne Closure a terminé END BLOCKED pour deux sondes : DNS/confiance TLS navigateur et sonde Orgo. Le contrôle ultérieur Orgo avec l'enveloppe `{ok,data,error}` a réussi, ainsi que SQL et heartbeat; ce n'était pas une nouvelle panne Orgo. Le runtime Konnaxion et la restauration logique PostgreSQL sont qualifiés dans ce périmètre. Ne pas rejouer l'activation ni les redémarrages pour cette clôture. Conserver les deux sauvegardes, rapports et marqueurs d'intervention. Le DNS navigateur reste non qualifié; la restauration intégrale (média, configuration, application), les tests métier et l'admission publique/production ne sont pas démontrés. L'origine profonde de l'incident Docker Desktop n'est pas établie. Aucun nouveau correctif fonctionnel n'est requis par ces preuves.
