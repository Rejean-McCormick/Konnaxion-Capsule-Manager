# KU6-A — Contrat de présentation privée des connaissances

## Frontière et responsabilité

Cette extension de consommation de Kristal Integration Pack n'est ni un nouvel archétype structurel, ni un contrat Framework, ni un modèle sémantique. Arketype reste sous la responsabilité C3 selon le plan global V3 (04-12-2026); C1 conserve la responsabilité des lecteurs et des contrats de consommation. Sources de référence : Arketype `docs/01_CONCEPTS.md`, `docs/12_USAGE_PROFILES_AND_SCOPES.md`, `docs/18_LATTIK_NAVIGATION.md`, `docs/MULTILINGUE_ARCHITECTURE.md`, `contracts/structural-profiles.json` (19 profils indicatifs), `AGENTS.md`; KU5-E/F contrats privés qualifiés. Aucun ARK/PRF ajouté, aucun template, catalogue, modèle, code ou donnée d'Arketype modifié. Aucun changement de Framework ni de moteur de navigation historique. Le propriétaire peut transmettre ce contrat à C3 pour revue; ce n'est pas une admission C3.

## Module de consultation

`tools/knowledge_presentation.mjs` est un module JS pur, sans I/O, DOM, réseau, cache ou stockage. `consultationPlan({capability,context,uiLocale,knowledgeLocale,structuralContract,declaredArchetype})` retourne 3 onglets et 13 slots stables, dérivés des opérations KU5-E/F, sans fabriquer de contenu. `capability` vient de la session privée courante; `context` reprend l'identité exacte retournée par la recherche ou le résolveur. `structuralContract` est fourni par un adaptateur local de confiance à partir du fichier Arketype épinglé; `declaredArchetype` est optionnel, une indication déclarée et non une classification automatique. Le module n'ouvre aucun chemin d'accès et ne remplace pas l'autorisation du serveur. La qualification utilise le contrat physique local, sans l'embarquer dans un site public. Aucun profil n'est déduit d'un libellé ni de la présence d'un slot.

| Onglet | Slot | Source |
|---|---|---|
| Comprendre | native_definitions | knowledge.native |
| Comprendre | external_descriptions | knowledge.external.description |
| Comprendre | external_aliases | knowledge.external.aliases |
| Comprendre | lexical_observations | lexical.lexical |
| Explorer | graph_navigation | lecteur / profiler / planner existant |
| Explorer | shared_references | bridges.links |
| Explorer | related_search | search.hits |
| Explorer | document_search | documents.hits |
| Sources | local_identity | resolve.identity |
| Sources | mapping_evidence | resolve.mapping |
| Sources | encyclopedic_references | knowledge.encyclopedic |
| Sources | lexical_evidence | lexical.lexical |
| Sources | generation_provenance | health |

Le statut de chaque slot signifie disponibilité d'une opération, pas présence ou validité de son contenu. `ON_DEMAND_NOT_LOADED` n'est pas une lacune; `CORPUS_NOT_AVAILABLE` indique qu'aucun corpus documentaire n'est autorisé pour la session. `DELEGATED_TO_EXISTING_READER` maintient la navigation native. Un résultat `null` (par exemple sans Q) ne devient pas une définition manquante fabriquée. Les valeurs et statuts des réponses restent intacts. Le futur modèle KU6-B distinguera explicitement contenu vide, non observé, source déclarée, observation, candidat, ambiguïté, repli, indisponibilité et accès refusé. KU6-C traitera le rendu lexical détaillé, dont la langue effective non vérifiée des gloses Kaikki. Les extraits FTS ne sont pas des définitions; une référence encyclopédique n'est pas un article; un lien partagé n'est pas une équivalence. Aucune attribution de relation native par proximité de termes.

`requestFor({capability,context,uiLocale,knowledgeLocale}, operation, options)` produit seulement le chemin fixe, méthode POST, en-têtes KU5-F, credentials same-origin et paramètres; `body` est un objet à sérialiser avec JSON.stringify. Pas de `fetch`, de requête Q seule, d'override ACL, de modification des paramètres de session. La responsabilité du serveur reste intacte. Recharger capacités et plan après tout changement d'identité, de droits ou de génération; ne pas conserver des données d'une autre session. La limite et l'offset suivent les bornes KU5-E. Pas de filtre lexical review dans ce premier contrat (KU6-C). L'adaptateur UI doit dédupliquer les requêtes d'un même onglet, paginer, gérer erreurs et requêtes obsolètes; il ne sera réalisé qu'aux phases suivantes.

## Multilingue

Identités et IDs de slots invariants. UI Light 6 langues, Konstellation 14 langues; connaissances KU5 6 langues (fr en es it fi de). Pour les huit autres locales UI, l'utilisateur doit choisir une langue de connaissances (pas de requête hors contrat et pas de repli silencieux). Une locale UI commune aux six langues peut initialiser la sélection; une sélection explicite différente est conservée par l'appelant. Ce choix est une politique de présentation, non une traduction. Les traductions UI appartiennent aux ressources i18n des lecteurs; elles seront harmonisées en KU6-D. Langue du texte source et langue de réalisation restent indépendantes. Pas d'identification ni de regroupement par chaîne traduite.

## Qualification et suites

L'installation vérifie les empreintes exactes du contrat Arketype observé, du registre KU5-F, de la génération KU5-E et de ses modules, des fichiers serveur modifiés KU5-F, puis ajoute uniquement les trois fichiers de consommation (module, tests, documentation). Tests du pack puis du module installé; démarrage temporaire des passerelles Python exactes pour obtenir capacités et échantillons de fiches réelles, avec/sans mapping lorsque présents. Le test JS reçoit les réponses par pipe, sans les écrire sur disque ni en extraire de textes dans le rapport. Aucune nouvelle API HTTP, aucun port et aucune activation permanente. Les tests ne certifient pas le rendu navigateur, la qualité linguistique, la résistance à un acteur local malveillant ni les droits de redistribution. Les modifications locales divergentes sont refusées; les fichiers ajoutés par cette exécution sont retirés en cas d'échec s'ils sont inchangés. Toute dérive de contrat épinglé nécessite une revue ciblée, pas un contournement.

Suite : KU6-B modèles de présentation des notions, KU6-C rendu des sens et sources, KU6-D i18n, KU6-E adaptateurs lecteurs, KU6-F qualification fonctionnelle. KU7 : interfaces visuelles et navigation. Aucun changement canonique, push, publication, acquisition ou admission. Ariane reste indépendante.

## Organisation-operations — future consumption boundary (2026-12-11)

Arketype's candidate PRF-25 is a usage profile over existing ARK-15 (`composition-hybride`) and supporting shapes. KU6-A continues to consume `arketype.structural-profiles/0.1` with exactly nineteen ARK entries; PRF identifiers are not structural identifiers. Do not change `structuralReference` or any trusted pin for this usage admission. A caller may declare the existing ARK only under existing scope/authorization; this neither qualifies the usage nor establishes recovery. No raw recovery payload, private archive, secret, or EkoH personal data enters a reader projection. Future profile-specific views require separate owner review and compatible adopted contracts. No Da’at dependency, new API, code, activation or publication is introduced by this note.
