> **V6.7 — référence opératoire actuelle :** [guide V6.7](GO_LIVE_V67.md). Les jalons, rapports et procédures précédents restent historiques; ne pas les prendre pour une admission de production.

# V6.5.1 — Evidence de preactivation autonome (contrat)

Statut au 21 decembre 2026 : V6.5.1 integree dans main et V6.5.5 qualifiee en laboratoire. Aucune autorisation de production ; voir V6.6A pour la reprise native. Le texte initial ci-dessous reste historique.

Le jalon V6.4C du 20 decembre a mesure six composants du ReleaseSet sans preuve S09. Docker VPS 26.1.5, Compose 2.26.1, overlay2 classique : le mode propose config-digest doit encore etre teste sur moteur representatif. Deux fichiers Agent en 0666 et politique d'admission absente : verifier l'integrite de l'installation COMPLETE (sources, dependances, unit systemd, parents, identites de confiance) et corriger le provisionnement avant d'executer tout producteur. Les 7 manifestes de backup ne prouvent pas une restauration.

## Producteur

`python -m kx_agent.security.preactivation konnaxion-prod` est un outil operateur local Linux (pas un endpoint). Il refuse une politique absente ou autre mode. Il ne prepare ni n'importe la candidate, ne lance aucun conteneur et ne prononce aucune admission. Il exige une candidate deja importee, preparee, chargee par un workflow distinct controle; les 8 images et identites du Compose effectif doivent etre mesurees, ainsi que le Git et les composants. Le Gate evalue les checks reels avec politique stricte; tout statut autre que PASS bloque la publication. Il signe un nouveau document contenant l'identite COMPLETE mesuree, avec une cle distincte du signataire capsule et des autorites de release. Cle et fichiers de politique proteges, parents non modifiables par des tiers. Pas de secret ou Compose resolu dans le document signe.

Le fichier Agent-owned `/etc/konnaxion/release-admission/<instance>.json` doit, outre les champs historiques, fixer `capsule_public_key_file` (meme cle que le verificateur Agent), `preactivation_signing_key_file` (Ed25519 privee, 0600 ou 0400), `trusted_public_keys` (autorites de release separees). Le ReleaseSet draft selectionne les composants, sans donner de droit d'activation. L'operateur provisionne a l'avance le repertoire protége `/opt/konnaxion/agent/preactivation/<instance>/<capsule>/` accessible en ecriture uniquement a l'autorite Gate. Le producteur y enregistre security-gate.json et security-gate.sig; aucun ecrasement du Gate canonique de production. L'attestation est fraiche 15 minutes. Ne jamais exporter la cle privee.

## Restant

1. Qualifier le code, puis le chargement et la creation sans start sur moteur Docker 26/overlay2 representatif; aucun pull au runtime.
2. Corriger de facon durable le bootstrap Agent et auditer le VPS; provisionner les cles et la politique controlee, pas de chmod aveugle.
3. Mettre en place un workflow de preparation sur environnement isole puis sous approbation sur VPS (backup verifie et restauration testee); le producteur n'effectue pas ces actions. Le Gate initial peut signaler des prerequis manquants; ne pas l'assouplir.
4. KonnaxionDiag doit activer preactivation_required, cibler les preuves signees distinctes, mesurer les composants definitifs et executer les campagnes. Evidence S09 n'est pas un verdict final; le PEP existant reste obligatoire et inchange.
5. Toute modification du pack infra/provenance ou des octets apres mesure invalide l'identite. Verifier les regles du Compose effectif et le plan de reprise avant le GO LIVE. Maintenir sur main, sans branche secondaire.

## État du 21 décembre 2026

V6.5.5 : Docker 26/overlay2 et huit services qualifiés en laboratoire, pas en production. [V6.6A](NATIVE_GO_LIVE_V66A.md) complète le chemin de préparation natif existant; l installation sur le VPS, la restauration et le provisionnement de confiance restent bloquants.
