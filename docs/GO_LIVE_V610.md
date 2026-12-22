# Konnaxion V6.10 — finalisation de la release déjà préparée

## Point de départ

- Manager main : b94d8b5df6a3ea11a220ad8cbe88925d127b8f33
- Diag main : 4230fbfd2bfe2e12eb4f31de7a6ae5051b979afd
- Capsule : konnaxion-v14-release-2026.12.20-offline-1825166f
- Job conservé : 86033058-83be-4343-86b5-99feca8b39f8
- ReleaseSet : sha256:fe09556893fd1c23e5672fdbfb1a3957e6cd5d44140bceb066e9d060db2f381c
- Sauvegarde vérifiée : konnaxion-prod_20261222_143938_pre_update

Ce pack vise cette candidate. Ne pas l'utiliser pour un autre VPS ou une autre préparation. Standard V6.9 (17 contrats), renforcé facultatif (53). Aucun contrôle PEP obligatoire désactivé.

## Exécution

Fermer uniquement les fenêtres CMD locales Agent et Manager avant la première intégration. Docker Desktop reste ouvert. Puis lancer le run.ps1 du pack avec -Base C:\mycode\Konnaxion. Une confirmation : GO LIVE V610. Les deux dépôts sont testés sur main propre avant push normal. Si la publication est déjà attestée, les tests ne sont pas répétés. UPDATE AGENT est automatique uniquement si les modules mesurés diffèrent. Le job, la capsule et les images chargées sont réutilisés : aucun rebuild, transfert de capsule ou registre.

## Sauvegarde hors VPS et restauration S13

La sauvegarde native déjà vérifiée est exportée par SSH authentifié (environ 16 MB), en mémoire, avec vérification de chaque membre et SHA256. La copie Windows AES-256-GCM est authentifiée, clé dérivée par scrypt, sel et nonce aléatoires. La phrase secrète (au moins 16 octets, idéalement plusieurs mots aléatoires) est demandée sans écho ; elle n'est ni enregistrée ni transmise. La conserver hors du PC : si elle est perdue, la copie n'est pas récupérable. Ne jamais la communiquer à une IA. Copie et inventaire associé sont dans %LOCALAPPDATA%\Konnaxion\qualification-v610\backups (ACL privée). Conserver les deux fichiers ensemble, idéalement aussi sur un support séparé. Le pack relit, déchiffre et vérifie chaque membre de la copie sans écriture en clair. verify_offsite.py permet la vérification hors VPS. Son option --recover-to recovery-<nom> est une opération séparée : elle demande CONFIRMATION RECOVER et écrit les cinq fichiers en clair dans un nouveau dossier à côté de la copie chiffrée. Vérifier les ACL et ne jamais la lancer pendant GO LIVE.

L'exercice utilise le chemin natif test_restore_backup, avec une cible kxqual- unique, images exactes chargées, réseaux bridge internes, zéro port publié, aucun pull, aucun env de production restauré. Il restaure PostgreSQL et médias, vérifie les compteurs avant/après migration, les services, Django et Security Gate. Compose résolu et conteneurs réels sont contrôlés. Les huit conteneurs live doivent rester inchangés. Si ressources insuffisantes (2 GiB RAM disponible, 5 GiB disque), arrêt. Nettoyage seulement de la cible neuve ; en cas d'incertitude, conserver le journal sans suppression ni replay. Le PEP de production et le refus public de backup.test_restore pour une cible protégée restent inchangés. Si une politique exige l'admission de toutes les cibles, le laboratoire ne s'exécute pas sans procédure approuvée.

## Autorités et preuves SEC

Les autorités internes Ed25519 distinctes (groupes du registre et recovery) sont conservées sous %LOCALAPPDATA%\Konnaxion\qualification-v610\authorities, ACL privée, jamais envoyées au VPS ni dans Git. Ne pas régénérer les clés ni remplacer une autorité existante. Elles sont distinctes des clés capsule, Diag release et Gate. Ce sont des autorités internes, pas des certifications indépendantes. Le verdict Diag reste signé et vérifié par le PEP. Une clé ne prouve pas à elle seule un contrôle.

Standard : 14 contrats externes exigent une revue authentique, plus trois natifs. Le pack collecte les références disponibles et crée des revues PENDING ; il n'atteste aucune revue absente. Les 36 audits différables restent non qualifiés. Consulter audit-source-index.json pour trouver docs/tests pertinents. Fournir dans review-evidence des rapports d'audit réels, expurgés de secrets et liés à la candidate. Pour chaque revue dans reviews/SEC-xx.json, renseigner reviewer, reviewed_at (ISO UTC), finding (conclusion motivée), artifacts (tableau de file/sha256), puis decision=APPROVED_PASS seulement si le contrôle concerné a été constaté. Ne pas joindre de données privées, clés, tokens, ni demande de preuve. Le pack valide le sujet exact, la politique, la décision, les hashes et la fraîcheur de 24 h avant signature. Le reviewer reste responsable de la pertinence réelle du contenu ; aucune signature ne remplace la revue. S13 produit sa preuve signée automatiquement uniquement après réussite réelle.

## Reprise

Répertoire persistant : Tandem_Local/capsule-offline-v6/v610-admission-live/konnaxion-v14-release-2026.12.20-offline-1825166f/

- integration.json : tests, commits, hashes et publication.
- state.json : jobs, opérations interrompues ; ne pas modifier.
- offsite-receipt.json et restore-drill-receipt.json : actions réelles.
- s13-evidence.json : détails expurgés validés.
- reviews, review-evidence, review-queue.json : revues à compléter.
- qualification-required.json et report.json : blocages ou succès.

Relancer le même pack après revue ; ne pas répéter la préparation. Réutiliser S13 et la copie chiffrée validées. Preuves périmées ou partielles bloquées pour réconciliation ; jamais prolonger par modification de date. Une sauvegarde trop ancienne peut être refusée par Diag. S09 remesuré avant campagne native. Diag release-all doit réussir, le PEP doit admettre le même ReleaseSet, puis le Manager reprend le job natif et confirme images réellement actives et HTTPS. GO_LIVE_SUCCEEDED seulement après ces vérifications. Aucun replay automatique de POST ou restauration incertaine.

Les tests unitaires du pack et des modules ne sont pas une qualification VPS. Les suites Git sont exécutées sur le PC avant publication ; S13 et la qualification finale sont réels au moment de l'exécution.
