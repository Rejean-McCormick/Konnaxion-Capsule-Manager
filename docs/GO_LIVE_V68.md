# GO LIVE V6.8 — chemin natif et qualification sans répétitions

## État et décisions

Le 22 décembre 2026, le journal opérateur confirme UPDATE AGENT V6.7 réussi.
Le pack V6.7 GO LIVE a ensuite arrêté **avant toute écriture VPS** : clés Diag
et Gate non configurées, mesure firewall non accessible sous kx-agent, absence
de preuve S13 et de preuves SEC. Ce n'est pas un problème de transfert Git/Docker.
La capsule originale autonome de décembre demeure le sujet de reprise; ne pas
la renommer, la reconstruire, la resigner ni télécharger ses images d'un registre.

Le 22 décembre, le propriétaire autorise la création unique de deux clés
Ed25519 dédiées (Diag, Gate). La clé capsule reste inchangée. Pas de nouvelle
autorité de restauration ou SEC implicitement approuvée.

## Séquence unique

1. Installer les changements sur main, qualifier les deux dépôts réels, puis
   publier par push normal. Aucun effet serveur si un test échoue.
2. Démarrer le Manager local. Vérifier les octets des modules installés sur le
   VPS; si différents, utiliser le formulaire natif UPDATE AGENT avec job
   persistant. Ne plus redémarrer l'Agent à chaque release.
3. Détecter les clés configurées, ou provisionner une seule paire Diag locale
   protégée et une paire Gate privée sur le VPS. Conserver les empreintes et
   réutiliser. La clé privée Diag reste dans runtime/signing/diag-v68 (ACL
   Windows dédiée); la clé Gate reste sous agent/keys, mode 0600.
4. Si le firewall natif ne peut pas mesurer UFW sous kx-agent, vérifier que
   UFW est effectivement actif sous root. Installer uniquement une règle
   sudoers validée par visudo, pour `/usr/sbin/ufw status` sans autre argument.
   Le producteur natif mesure sous kx-agent, sans privilège général. Inactif,
   backend inconnu ou absence de preuve restent bloquants. Aucun changement
   des règles de filtrage, des ports ou des interfaces.
5. Placer les octets exacts de la candidate au chemin canonique si nécessaire,
   provisionner une politique protégée pour ce sujet, puis PREPARE EXISTING
   SIGNED RELEASE. Le Manager réutilise l'archive exacte, fait le backup
   vérifié et prépare les images immuables. Aucun start applicatif.
6. Collecter la preuve Gate native et le ReleaseSet mesuré. Inventorier
   les sauvegardes existantes (métadonnées seulement), les emplacements
   de preuves et les autorités configurées. Une sauvegarde vérifiée n'est
   ni un restore testé ni une copie hors serveur attestée.
7. S'il manque des preuves, conserver le job, le reçu de backup et la demande
   de qualification avec le digest exact. État PREPARED_AWAITING_REAL_EVIDENCE;
   aucune activation. Une nouvelle exécution reprend le même job et refait
   la mesure Gate fraîche. Une réponse POST incertaine ne doit jamais être
   rejouée à l'aveugle.
8. Quand les preuves réelles sont présentes, campagne indépendante release-all,
   PEP strict, reprise native du job, identité effective, santé et HTTPS.
   Succès annoncé seulement si chacun de ces résultats est confirmé.

Le code natif production reste l'autorité. Le pack est un orchestrateur de
reprise de cette candidate, pas un second moteur de déploiement ni une
implémentation générique pour toutes les futures capsules. Une autre candidate
aura son propre sujet et sa propre politique; ne pas écraser la politique
existante par un fichier arbitraire.

## Deux profils

Standard : les preuves valides exactes sont réutilisées; l'autorité peut
approuver une portée d'équivalence déterministe et signée (voir Diag V6.8).
L'équivalence automatique ne couvre que les commits Git différents avec
**arbre, capsule, images, runtime, policy, infra, SBOM et provenance identiques**.
Pas de réutilisation implicite entre deux versions applicatives différentes.
Une preuve de delta réelle, revue et signée pour le nouveau sujet est une
voie de qualification ciblée utilisant le contrat exact déjà existant.

Renforcé : aucun recours à cette équivalence; preuves exactes et règle
supplémentaire V6.7 (campagne release-all PASS de moins de 15 min et Gate
strict). Les expirations et le PEP ne sont jamais contournés.

## S13 / SEC et guide IA

Le code natif refuse le test de restauration production sans cible admise.
Ne pas contourner cette restriction par un appel interne à restore.py.
Identifier une vraie destination indépendante hors VPS et un environnement de
test isolé, puis appliquer le contrat S13; ne pas copier de données privées vers
une nouvelle destination sans autorisation. Si rien n'est configuré, la demande
de qualification le dit. Ne générer aucun JSON PASS à partir de l'inventaire,
et ne pas approuver des clés trouvées par nom.

Lire AGENTS.md, ce document et le contrat Diag V6.8. Main seulement, conserver
les tests bilatéraux, les révisions et reçus. Aucun registre Docker externe,
purge de volumes/images, force-push ou rotation de clés au cours de GO LIVE.
Ne pas présenter les tests locaux du pack comme un déploiement réalisé.
