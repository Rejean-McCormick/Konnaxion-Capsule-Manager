# V6.9 — GO LIVE autonome, reprise et qualification proportionnée

Statut : contrat et procédure V6.9; ne constitue pas une preuve de production
ni une admission. Les reçus V6.8.1 restent historiques et intacts.

## Séquence unique pour la candidate préparée

1. Conserver main propre dans Manager et KonnaxionDiag. Intégrer les commits
   V6.9, qualifier les deux dépôts avant push normal. Aucun force-push, aucune
   branche secondaire. Relancer le Manager local une seule fois après intégration.
2. Reprendre le job natif V6.8.1
   `86033058-83be-4343-86b5-99feca8b39f8` **prepared-not-admitted**.
   Contrôler l'identité du fichier original, la sauvegarde du reçu, le Compose
   préparé et les images locales déjà chargées. Ne pas reconstruire, renommer,
   resigner, retransférer, sauvegarder à nouveau ou recharger les images par défaut.
3. UPDATE AGENT uniquement si les modules installés diffèrent des commits
   qualifiés. Les mesures hors service reproduisent exactement les identités
   vérifiées du service kx-agent (groupe primaire kx-agent, supplémentaire
   docker). Ne pas modifier le compte, les groupes, le socket ni systemd
   pour faire réussir un test. Le pare-feu V6.8.1 est relu, pas réinstallé.
4. Mesurer le Gate natif et vérifier le sujet exact de la candidate; une
   mesure Gate PASS n'est pas une autorisation d'activation.
5. KonnaxionDiag applique sa politique versionnée, cf.
   `KonnaxionDiag/docs/GO_LIVE_V69_ASSURANCE.md`. Standard Compose : 17
   contrats exigés, 36 audits éventuellement différés. Renforcé : 53.
   Les règles natives, la récupération réelle S13, l'intégrité, la signature,
   la validité temporelle et le PEP restent obligatoires.
6. En l'absence de preuves authentiques requises, écrire
   `qualification-required.json`, retourner PREPARED_AWAITING_REAL_EVIDENCE
   et conserver les huit conteneurs. Aucun nouveau provisionnement d'autorité.
7. Après campagne release-all PASS et vérification cryptographique indépendante
   du verdict sur le sujet mesuré, migrer la politique protégée du VPS de V6.8
   vers le profil V6.9 exact (seuls version, profil et indicateur renforcé
   changent; conserver l'ancienne politique). Interdit si une autorisation
   existe déjà ou si l'identité / les clés / les chemins diffèrent. Refaire
   le PEP sur les fichiers installés. Aucun changement de politique avant
   cette phase. Un état interrompu est à réconcilier, jamais à jouer à l'aveugle.
8. Appeler l'action GO LIVE native avec release_resume_job_id, puis constater
   le résultat, les images réellement lancées et HTTPS. Pas de start direct,
   de désactivation du Gate, ni de registre externe.

## Mode renforcé

Le pack PS7 accepte `-Reinforced` avant la transition de politique. Si la
préparation ou la politique exige déjà ce mode, il n'est pas rétrogradable.
Le toggle natif du Manager ne doit jamais servir à changer la politique
host-owned; en renforcé le PEP impose la qualification de tous les contrats et
la fraîcheur de 15 minutes. Après transition, un changement de profil exige une
nouvelle décision propriétaire de politique, pas la modification d'un payload
HTTP. Les workflows historiques non V6.9 demeurent compatibles.

## Consignes à l'IA et limites

Le pack est ciblé sur cette candidate et ces commits, pas un outil de
modification arbitraire de tout VPS. Garder les preuves de laboratoire distinctes
des preuves réelles. Lire le rapport et reprendre uniquement la phase absente,
ne jamais lancer un second job lors d'un POST incertain. Ne pas imposer un nouveau
provisionnement pour une preuve manquante. Si S13 manque, rechercher les reçus de
sauvegarde et l'environnement de restauration; ne copier aucune donnée hors VPS
sans destination autorisée, et ne pas déclarer qu'une sauvegarde vérifiée est
une restauration réussie. La documentation et les tests ne constituent pas
des attestations de production.
