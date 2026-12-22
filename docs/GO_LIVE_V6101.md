# V6.10.1 — reprise unique de GO LIVE

## État réel à reprendre (22 décembre 2026)

- Capsule originale autonome `konnaxion-v14-release-2026.12.20-offline-1825166f`, SHA256 `db0e9f6e8c9f3546ea2e5d44af16db8c54b88efb374ea2ce9e24ae006a9cca67`.
- Job préparé `86033058-83be-4343-86b5-99feca8b39f8`, ReleaseSet `sha256:fe09556893fd1c23e5672fdbfb1a3957e6cd5d44140bceb066e9d060db2f381c`. Préparé ≠ admis.
- Sauvegarde `konnaxion-prod_20261222_143938_pre_update`, manifeste `875d28c899384f13c1101f2458bd31817f226f52854f251fe732a62f4aecc8cf`. Copie Windows chiffrée déjà déchiffrée et vérifiée en V6.10. Vérifier de nouveau les octets chiffrés et l'inventaire exact, sans prétendre refaire le déchiffrement ni modifier son reçu.
- S13 précédent : PermissionError, puis diagnostic CWD `/home/kx-admin` non accessible au service; CWD réel `/opt/konnaxion/manager` valide. Le mode public impose l'admission à tout identifiant, y compris le laboratoire. Ce dernier ne doit pas recevoir une politique d'activation de production.

## Contrat de récupération isolée

Le propriétaire autorise l'exercice une fois dans le pack. Le helper privilégié crée sous `/run/konnaxion-recovery-v6101` un permis exact pour un identifiant neuf `kxqual-<16 hex>`, le backup, le manifeste, la capsule, le SHA256 et la finalité exclusive isolated-recovery-only. Dossier root:kx-agent 0750, fichier root:kx-agent 0640 non lié, durée maximale 3600 s, nonce unique. Le lock sérialise les exercices. Le permis est retiré au retour du helper; après interruption, réconcilier le reçu et les ressources restées présentes; le permis expire automatiquement. Aucun champ de requête HTTP, variable d'environnement de désactivation ou changement de politique ne peut accorder ce permis. Le service conserve ses groupes et son CWD mesurés. Le contrôle public de `backup.test_restore` reste inchangé.

Le module natif vérifie le permis au moment de l'autorisation et de chaque démarrage, l'absence de politique sur la cible, le manifeste et les identités de toutes les images chargées. La cible locale privée a les réseaux internes, aucun port publié, aucun montage partagé, aucune capacité ajoutée, aucune image à tirer. On contrôle la Compose résolue, les conteneurs réels, la restauration, les migrations, Django et les agrégats. Le contrôle de sécurité natif reste exigé. Les huit conteneurs de production doivent garder les mêmes IDs, images et dates de démarrage. Aucun changement des données de production. Un échec produit une phase, un type et une trace réduite de code, jamais des secrets ou sorties SQL. Ne pas auto-rejouer un exercice dont le nettoyage et l'invariance n'ont pas été confirmés.

## Utilisation

Fermer seulement les fenêtres CMD locales Agent/Manager avant la première intégration; Docker Desktop reste actif. Lancer le run.ps1 du pack avec -Base C:\mycode\Konnaxion, confirmer GO LIVE V6101. Le pack intègre les correctifs sur main, teste les deux dépôts puis publie, démarre le Manager local et exécute UPDATE AGENT si les modules mesurés diffèrent. Il reprend le job préparé, la capsule et les reçus existants; pas de rebuild, registre, transfert de capsule ni nouveau mot de passe. Les preuves sont liées au même ReleaseSet. L'ancien état V6.10 demeure historique, les fichiers versionnés V6.10.1 contiennent la reprise.

Le PEP de production reste strict. Le standard conserve 17 contrats requis et le renforcé 53. La revue SEC reste réelle; le dossier technique agrège les tests et mesures et n'est pas une attestation. Un état PREPARED_AWAITING_REAL_EVIDENCE n'est pas un succès d'activation. Si une preuve manque, compléter la revue réellement, puis relancer le même pack; ne pas réinstaller/retransférer la capsule. Une fois les preuves réelles valides, seule l'admission native et le start natif peuvent conclure GO_LIVE_SUCCEEDED.

Rapports : dans `Tandem_Local/capsule-offline-v6/v610-admission-live/<candidate>`, lire `integration-v6101.json`, `state-v6101.json`, `restore-drill-receipt-v6101.json`, `technical-audit-v6101.json`, `review-queue.json`, `qualification-required-v6101.json`, `report-v6101.json`. Ne pas effacer les reçus V6.10.
