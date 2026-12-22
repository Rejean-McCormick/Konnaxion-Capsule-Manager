# V6.11 — GO LIVE autonome et profil Développement

## Contrat de décision

Le GO LIVE natif reste le chemin propriétaire : Capsule Manager → Agent
(préparation, identité mesurée, Gate) → KonnaxionDiag (release-all signé) →
PEP de l'Agent → reprise du job Manager → identité exécutée et HTTPS.
Un verdict signé ne vaut pas mise en ligne. Ne pas écrire directement dans
les conteneurs/données applicatifs pour contourner ce chemin.

| Profil propriétaire | Contrats SEC obligatoires | Audits externes |
|---|---:|---|
| Développement V6.11 | 3 natifs : SEC-29, SEC-33, SEC-43 | 50 non obligatoires, explicitement non qualifiés en l'absence de preuves |
| Standard V6.9 | 17 (3 natifs + 14 externes critiques) | 36 non obligatoires |
| Renforcé V6.9 | 53 | aucun différé |

Développement n'est pas Standard, pas une certification ni une dispense de
sécurité publique. Il ne supprime pas les campagnes N/S, S09, S13, les
contrôles de signature Ed25519 des artefacts et verdicts, le pare-feu, les
secrets, les ports, la liaison à l'instance, les images offline immuables,
les sauvegardes, migrations, vérifications d'identité ou la fraîcheur ni
les autres blocages natifs. Une preuve externe présente mais invalide,
expirée ou négative reste bloquante. Les audits externes sans preuve
admissible restent non qualifiés : jamais APPROVED_PASS généré par l'IA.

Le profil appartient à l'Agent/administrateur, pas au payload HTTP, et la
sélection Développement n'est pas un défaut. V6.11 autorise la transition
explicite **V6.8 non renforcé / Standard → Développement** uniquement sur la candidate déjà
préparée, sans changer l'instance, la confiance, les images et le sujet.
Une politique renforcée ne peut pas être rétrogradée par ce mécanisme.
Le reçu root-owned indique l'approbation explicite, l'instance, la capsule,
le ReleaseSet mesuré, le digest de la preuve HTTP ciblée et les 50 contrats
d'audit non obligatoires. Le PEP vérifie un verdict signé de la version
exacte et le ledger issu du S14, et l'Agent vérifie le sujet mesuré contre
l'approbation. Un verdict Développement ne passe pas en Standard/Renforcé.
Le profil dans la config Diag ne peut pas être une liste SEC arbitraire.

## Reprise de la candidate actuelle

- Cible : konnaxion.com / konnaxion-prod / VPS netcup.
- Capsule : konnaxion-v14-release-2026.12.20-offline-1825166f.
- SHA256 archive : db0e9f6e8c9f3546ea2e5d44af16db8c54b88efb374ea2ce9e24ae006a9cca67.
- ReleaseSet : sha256:fe09556893fd1c23e5672fdbfb1a3957e6cd5d44140bceb066e9d060db2f381c.
- Préparation existante : 86033058-83be-4343-86b5-99feca8b39f8.
- État initial : préparée, non admise. Ne pas prétendre qu'elle est en ligne.
- Source app embarquée : 860e0d1e50d0b9d233177dfb8fbdbae5b69a6d58.
  HEAD courant de l'application n'est pas automatiquement celui de la capsule.
- S13 restauration réelle isolée, cible kxqual-b141b31be09e4508 :
  36 Worlds préservés, 105 à 110 migrations, santé, Django check et Gate PASS.
  L'attestation signée a été produite par V6.10.1. La copie chiffrée hors VPS
  est déjà vérifiée. Réutiliser uniquement à sujet, sauvegarde, signature,
  intégrité et fraîcheur identiques. Conserver l'ancien digest de politique
  de récupération (sha256:fabc354fb63f4ffde6fcdface541d449e9a917a4926b3136ffb66e5579a44444)
  comme exigence explicite de cette reprise : les contrôles S13 sont inchangés.
  Ne pas resigner, prolonger, recréer la sauvegarde ou redemander la phrase
  secrète. Le digest des attestations SEC de la nouvelle campagne est distinct.
- SEC-18 : quatre vrais tests HTTP via image candidate et DB isolée ont réussi.
  Reçu sec-18-http-lab-732e68b5a76d44e8.json : matière technique, non attestation.
  L'existence de cette preuve ciblée est obligatoire pour le pack de reprise
  V6.11; ne pas en conclure un PASS SEC-18 complet.
- SEC-26 : lacune de gouvernance connue (protection de main / contrôles
  obligatoires non établis). Autres revues externes encore partielles ou
  attendant revue du propriétaire. Développement accepte explicitement le
  risque résiduel au niveau du profil; ne marque aucun de ces audits PASS.

Épinglage des sources du pack : Manager e82e1b004e4ce7e6f05172a8311e18cc29d3af2a,
Diag 590e991cd791a57bd19be3036feebc17beedda70. Le pack installe code/tests/docs
sur main, commit local, lance les deux suites et publie uniquement si toutes
passent (zéro skip/error/failure); aucune branche secondaire, aucun force-push.
UPDATE AGENT natif seulement si l'empreinte des modules diffère. Ni rebuild,
ni registre externe, ni transfert de la capsule. Vérifier les reçus V6.10.1 et
les archiver, puis mesurer S09 frais et exécuter release-all pour le nouveau
profil. Ne pas réutiliser un verdict Standard comme verdict Développement.

## Exploitation et consignes pour l'IA

1. Lire AGENTS.md, docs/ai/INDEX.md puis ce guide. Relire les sources actives
   et les reçus réels avant de commander une opération.
2. Rester sur main, état propre, origine vérifiée. Identifier précisément les
   commits des outils vs les commits réellement embarqués. Ne pas écraser
   de changement ni de reçu.
3. Travailler avec l'état persistant
   Tandem_Local/capsule-offline-v6/v610-admission-live/<candidate>.
   V6.11 utilise integration-v611.json, state-v611.json, report-v611.json,
   development-acceptance-v611.json, development-evidence-v611.json,
   qualification-required-v611.json et le dossier qualification-<id>.
   Les anciens reçus V6.10/V6.10.1 sont historiques, pas des autorisations
   de rejouer des jobs. Les jobs Manager sont dans runtime/manager/operation-jobs.
4. Ne jamais reconstruire/retransférer/reimporter la même capsule si le
   Manager et l'Agent confirment sa préparation et son inventaire chargé.
   Ne pas modifier les images, le nom, la signature ou pull_policy: never.
5. Ne jamais répéter S13 après une preuve exacte valide juste pour
   changer le profil d'audit. Si la preuve expire ou le sujet change,
   demander une nouvelle vraie qualification isolée. Régler les paramètres
   de restauration uniquement dans la cible isolée : max_locks_per_transaction
   512 selon le diagnostic PG; FRONTEND_BASE_URL et NEXT_PUBLIC_BACKEND_BASE
   HTTPS loopback, pas de ports publiés, Sentry externe désactivé. Ces
   réglages ont été testés dans le lab S13; ce pack ne modifie pas la
   restauration générique, et ne doit jamais appliquer ces réglages au VPS live.
6. Ne jamais demander un secret dans le chat, imprimer une clé, la faire
   entrer dans Git ou régénérer une autorité pour résoudre une erreur.
   Lire les métadonnées, conserver les clés existantes et leurs ACL.
7. Un job actif, un POST incertain ou un lock nécessite réconciliation;
   ne pas redéclencher une opération mutante. L'autorisation de reprise
   s'applique au sujet explicitement approuvé, pas à une autre candidate.
8. Après le PASS de Diag, l'Agent revalide signature, ReleaseSet, portée,
   fraîcheur et mesures. Il n'active qu'à travers le job natif Manager.
   Vérifier succeeded + activated=true + SHA256 attendu + identité
   exécutée vérifiée + HTTPS. Ouvrir alors la page Insights. Ne pas appeler
   cette mise en ligne « Standard » et ne pas masquer les audits différés.
9. Pour les releases ultérieures, distinguer développement, standard et
   renforcé dans tout affichage; ne jamais sélectionner Développement
   automatiquement. Le pack V6.11 est épinglé à cette candidate, pas un
   lanceur universel. L'API native refuse une approbation d'un autre
   ReleaseSet. Retour au standard/renforcé : nouvelle qualification réelle
   et opération de politique propriétaire explicite, pas modification manuelle
   des fichiers ou utilisation du pack historique. Les revues externes
   restent à compléter avant de prétendre à cette qualification.
10. En cas d'échec, communiquer la phase native et le rapport exact,
    puis corriger seulement la cause confirmée. Pas de nouveaux packs
    qui refont 50 étapes ou dégradent les contrôles pour obtenir PASS.

## Portée et limites

Le pack ajoute le profil partagé dans le code actif d'Agent et Diag; il
n'ajoute pas de bouton UI permettant de changer la politique d'un VPS.
C'est intentionnel : le choix propriétaire est explicite et lié au sujet.
Le fichier de politique racine antérieur est sauvegardé sous
policy-before-v611.json. Cette mise à jour ne prétend pas compléter les
audits SEC-01…53. Les anciens guides restent historiques là où leurs
instructions de profil/reprise diffèrent. Le statut réel post-activation
se trouve dans les jobs et rapports natifs, jamais dans cette documentation.
