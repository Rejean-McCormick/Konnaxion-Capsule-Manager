# V6.11.7 — correctif de compatibilité Compose et reprise après échec

## Cause établie sur le VPS

Docker Compose 2.26.1-4 a renvoyé `unknown flag: --pull`, code 16,
pour `docker compose run --pull never`. Le précontrôle Django avait
masqué cette erreur CLI sous un message d'authentification PostgreSQL.
Le même conteneur éphémère, sans ce flag et avec `pull_policy: never`
et son image ID locale vérifiés, a effectivement réussi Django setup,
SELECT en lecture seule et le calcul du plan de cinq migrations.
Aucune migration appliquée par ce diagnostic. PostgreSQL était seul
en service pour le projet Konnaxion après l'échec.

## Contrat permanent

- `up --pull never` inchangé. Sur Compose qui supporte `run --pull never`,
  le comportement historique reste inchangé.
- Repli uniquement sur le message exact de rejet du flag par le client.
  Pas de retry sur erreur d'authentification, timeout ou erreur ambiguë.
- Lire Compose résolu, vérifier `pull_policy: never`, absence de build,
  image ID de configuration immuable et correspondance de l'ID local.
  Aucun pull, aucun tag mutable accepté dans ce repli.
- Ne pas afficher l'environnement Compose ou les erreurs contenant des
  secrets. Ne pas réinitialiser le rôle PostgreSQL. Repli testé en unité.

## Reprise native de cette candidate (Développement uniquement)

Préparation 86033058-83be-4343-86b5-99feca8b39f8 ; ancien job échoué
be69dbbc-c99d-40e9-9a20-14eedcdae8c8 ; capsule
konnaxion-v14-release-2026.12.20-offline-1825166f.
Ne pas supprimer ni modifier ces jobs ou state-v611.json. Le pack crée
integration-v6117.json et recovery-v6117.json. Il intègre le correctif
sur main, teste, publie, puis UPDATE AGENT natif uniquement si nécessaire.
L'empreinte du module réellement installé et chargé doit correspondre.

Avant de présenter une nouvelle activation, vérifier l'ancienne opération
échouée, le sujet, la préparation, l'identité et l'état partiel réel.
Vérifier à nouveau le PEP natif, notamment l'autorisation signée fraîche.
Si elle a expiré, conserver tous les acquis et arrêter sans activation ;
renouvellement via une vraie qualification indépendante tenant compte
de l'état partiel (ne pas prolonger/resigner artificiellement l'ancien
verdict ni traiter l'absence de services comme PASS). Si le PEP confirme,
soumettre une seule nouvelle opération native de reprise de la préparation
originale ; jamais de démarrage Compose manuel ou d'appel migrate direct.
Intentions POST persistées avant envoi, pas de replay incertain.
Vérifier le job réussi, activated=true, SHA, identité et HTTPS.

Conserver S13 et la preuve HTTP existants tant qu'applicables. Aucun
rebuild, registre, transfert capsule, nouveau backup ou exercice S13
demandé par ce correctif ; les exigences natives ne sont pas contournées.
Les 50 audits externes restent non qualifiés sauf preuves réelles.
Ne pas confondre l'installation du correctif avec le GO LIVE réussi.

## Consignes IA

Identifier et corriger la première vraie erreur de commande avant de
diagnostiquer secrets, schéma ou permissions. Tester contre le code actuel
et la version réelle de Compose ; conserver les rapports et l'historique.
Après échec de cutover, vérifier l'état réel des services et de la base
avant toute reprise. Respecter les politiques et l'admission signée :
un PEP expiré n'est pas une autorisation de démarrer. En cas de blocage
d'admission, expliquer le reliquat exact au propriétaire, sans repartir
de la construction de la capsule. Aucun force-push ni branche secondaire.
