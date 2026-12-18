# Capsule Manager — DOC-09, complément de clôture locale Kristal

Date de preuve : **17 décembre 2026**. Cette note additive constitue un complément d'état daté, non une modification de contrat, ni une autorisation de production. Les documents de référence historiques, verrouillés par les pilotes, restent inchangés. Le ZIP de preuve est conservé sous `C:\mycode\kOA_Digital_Ecosystem\Kristal_Konnaxion-Orgo_Operations\Kristal_Operations_Lot14_Result_c52049251d29.zip` (SHA-256 `1a854a6e67320cb5417cc2234ac6a97c6693555ed2f884b3e893eb55e9b7a018`).

Cette note complète [DOC-09](DOC-09_Konnaxion_Backup_Restore_Rollback.md), notamment les sections 39–40. Le contrat candidat `konnaxion.recovery-point/0.1-draft` demeure candidat; le moteur propriétaire Backup Set / Restore Plan n'est ni remplacé ni étendu à un autre fournisseur. La conservation et la reconstruction d'un Backup Set synthétique sont maintenant démontrées, pas un déploiement ni un changement du contrat.

- Pilote R2 installé : `tools/kristal-operations`. Les 415 empreintes de ce pack ont été vérifiées avant délégation Koali. Les 13 références critiques du code Capsule Manager sont conformes avant/après.
- Reçu du lot 14 R3 : `KONNAXION_LOCAL_PILOT_PASS_PRODUCTION_BLOCKED` (13/13 PASS, 136,397 s). L'adoption initiale du lot 13 R2 est attestée par le journal opérateur; le ZIP de résultat initial n'a pas été inspecté. Le nouveau reçu natif est inclus dans la preuve finale.
- Véritable Backup Set propriétaire, cinq membres identifiés exactement (manifeste, dump PostgreSQL, médias, env expurgé et logs synthétiques), source inchangée. Kristal v9 (88 009 octets), 15/15 Diag, reconstruction authentifiée et relecture fraîche; vrai vérificateur et préflight du Restore Plan, pg_restore isolé avec égalité logique de deux tables de fixture, contraintes et séquence, deux fichiers média égalés. Aucun env/secret/ACL appliqué, aucune activation, aucun effet externe ciblé.
- Capsule Manager et Agent restent maîtres du Backup Set canonique, de la vérification et de l'autorisation du Restore Plan. Koali ne remplace pas leur Security Gate.
- Une capsule complète Django/Redis, Worlds, les bases et secrets réels, une garde indépendante des clés, un rollback de host complet, la réactivation et le DR production restent non qualifiés. Les projets/volumes expérimentaux sont nommés et nettoyés par les routines du pilote; pas de nettoyage Docker global.

## Exécution locale de démonstration

Onglet Kristal Recovery de Koali, ou guide `tools/kristal-operations/README.md`. Avec Docker local Linux et dépendances existantes, exécuter uniquement sur les fixtures du pilote (pas de réadoption) :

```powershell
$owner = "C:\mycode\Konnaxion\Konnaxion_Capsule_Manager"
$data = Join-Path $env:LOCALAPPDATA "KonnaxionKristalPilot13"
$python = "$owner\.venv\Scripts\python.exe"
$entry = "$owner\tools\kristal-operations\integrate.py"
if (Test-Path -LiteralPath $python) {
    & $python -B $entry --owner-root $owner --data-root $data --no-adopt
} else {
    py -3 -B $entry --owner-root $owner --data-root $data --no-adopt
}
```

R2 sélectionne un interpréteur Diag distinct si nécessaire. Ne transmettre que les rapports structurés, jamais le dossier privé des captures. Résumé transversal : `C:\mycode\kOA_Digital_Ecosystem\Kristal_Konnaxion-Orgo_Operations\CLOTURE_LOCALE_20261217.md`.
