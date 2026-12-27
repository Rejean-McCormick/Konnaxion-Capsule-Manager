# Intégration persistante UCKK — correctif Agent du 26 décembre 2026

**Statut au 27 décembre 2026 : correctif intégré sur main (d184fd7), Agent
mis à jour, routes restaurées et fonctionnement UCKK confirmé par l'opérateur.**
Ce document ne constitue ni un verdict PEP, ni une preuve S09, ni une
qualification de production.

## Incident et frontière de responsabilité

Le Publisher UCKK ajoute des routes au fichier généré
`/opt/konnaxion/instances/konnaxion-prod/state/traefik-dynamic.yml`.
Le générateur Konnaxion reconstruisait ce document à partir des seuls
hôtes natifs : après régénération, les entrées UCKK pouvaient disparaître.
Le corps HTTP public observé était `404 page not found`. Le diagnostic
effectif du VPS a ensuite confirmé l'absence des routes UCKK malgré les
conteneurs Moodle actifs et MariaDB saine (voir le relevé du 27/12).

Le correctif rend les routes connues UCKK déterministes dans
`render_runtime_files()`, après les routes Konnaxion. Aucun ancien YAML
n'est accepté comme source d'autorité. Aucun backend configurable depuis
l'API, aucun service Compose ajouté, aucun port, aucune règle de pare-feu
ni politique d'admission modifiés.

## Activation locale protégée et strictement limitée

Un administrateur du VPS doit explicitement approuver cette intégration
historique et créer **hors dépôt** :
`/etc/konnaxion/edge-integrations/konnaxion-prod.json`, avec :

```json
{"schema":"kx.edge-integrations.v1","instance_id":"konnaxion-prod","uckk":true}
```

Le fichier et tous ses répertoires parents doivent être root-owned et non
inscriptibles par groupe/autres. Pas de liens symboliques, fichier régulier
à un seul lien, contenu JSON limité et exact. Le fichier ne contient aucun
secret ; mode 0644 (répertoire 0755) pour être lisible par l'Agent non-root.
Absent ou `false` = désactivé. Un fichier présent invalide bloque le rendu.
Ce choix d'opérateur doit être reprovisionné sur un autre hôte après
restauration ; ne pas le copier automatiquement dans une capsule.

Sur Linux, seulement avec l'instance exacte `konnaxion-prod`, profil
`public_vps`, exposition `public`, HTTPS actif, la configuration ajoute :

- `uckk-site` : Host(`uckk.org`) + PathPrefix(`/`), backend
  `http://uckk-web:8080`, priorité 50.
- `uckk-root-entry` : / vers `https://uckk.org/login/index.php?theme=uckk`,
  priorité 220, redirection temporaire (`permanent=false`).
- `uckk-ucc-entry` : / sur `ucc.uckk.org` vers
  `https://uckk.org/local/uckk/index.php?theme=ucc`, priorité 230, redirection temporaire (`permanent=false`).
- `uckk-math-entry` : / sur `math.uckk.org` vers
  `https://uckk.org/local/uckk/index.php?theme=ucmath`, priorité 230, redirection temporaire (`permanent=false`).

Les statuts exacts observés sont consignés dans le relevé du 27/12 :
HTTP 307 dans l'environnement actif. Le contrat est la destination HTTPS
et la redirection non permanente, pas une promesse rigide de HTTP 302.

Le middleware natif `secure-headers` et le resolver TLS effectivement
sélectionné sont réutilisés. Les façades sont des redirections de racine ;
les autres chemins de ces deux alias ne sont pas ouverts. Le snapshot
Publisher déclare `aliases: ""`, donc pas d'ajout inventé de www.uckk.org.
Une collision avec KX_HOST ou KX_HOST_ALIASES bloque le rendu, sans écrasement.
L'activation n'est jamais argumentable par un utilisateur API.

## Cycle normal : mise en production via la procédure native

1. Examiner le VPS en lecture seule : présence des routes, projet UCKK,
   conteneurs et réseau `kx-konnaxion-prod-public`, domaine/profil/alias
   Konnaxion et capsule exacte. Ne pas repartir d'une ancienne capture.
2. Intégrer le correctif sur **main** propre, après prévisualisation et tests.
   Publier uniquement après décision de l'opérateur ; UPDATE AGENT natif
   avec vérification du module réellement chargé. Aucun rebuild de
   capsule UCKK ou migration Moodle n'est demandé.
3. Après autorisation distincte, provisionner le fichier d'activation
   protégé sur le VPS confirmé, sans modifier les politiques PEP.
4. Utiliser une prochaine régénération **native et autorisée** du runtime
   (par exemple l'action network/set-profile avec les paramètres exacts
   existants, capsule, host, alias, profil, exposition et
   `overwrite_env_files=false`). Revoir le prévol et les contrôles avant
   l'effet ; ne pas rejouer un job GO LIVE incertain. Vérifier le YAML
   généré et le YAML véritablement monté à l'intérieur de Traefik.
5. Le runtime actuel bind-mount un **fichier** et le générateur le
   remplace atomiquement : si les octets montés divergent, une activation/
   recréation native autorisée peut être nécessaire. Ce correctif ne
   transforme pas ce bind mount, ne force aucun redémarrage et ne
   contourne pas le Security Gate ou le PEP. Ne pas lancer
   `docker compose down/up` manuellement en guise de reprise.
6. Vérifier HTTPS sur les trois racines, la redirection et les pages
   canoniques, puis les routes Konnaxion existantes. Si l'Agent ne dispose
   pas d'une admission valide pour l'opération nécessaire, arrêter et
   traiter le reliquat avec l'autorité de qualification.

Ne pas relancer Publisher pour rien : sa publication complète peut
synchroniser une nouvelle release, importer le corpus et déclencher des CLI
Moodle. Le Publisher actuel continue de générer les mêmes quatre routes,
sans intégrer lui-même ce fichier d'autorité. Une convergence ultérieure
pour supprimer la double écriture relève d'un autre correctif.

## Relevé de résolution — 27 décembre 2026

### Observations et résultats

Les éléments ci-dessous proviennent des sorties opérateur de PowerShell,
du job Manager UPDATE AGENT et du diagnostic/restauration SSH. Ils
documentent l'incident sans constituer une qualification indépendante.

| Étape | Résultat constaté |
|---|---|
| Intégration Git | Commit correctif `d184fd7` sur `main`, push réussi |
| Tests ciblés | 16/16 sous Linux dans l'environnement d'auteur ; 13 réussis et 3 ignorés (spécifiques Linux) sous Windows |
| Tests existants | 133 réussis sous Windows : génération Compose, profils réseau, cycle de mise à jour |
| UPDATE AGENT | Job natif réussi à 100 %, `2026-12-27T02:22:56Z`, phase complete |
| Agent réel | Service actif ; SHA-256 des deux modules corrigés conformes |
| UCKK avant reprise | Quatre conteneurs actifs depuis deux mois ; MariaDB healthy ; web et Traefik sur le réseau public partagé |
| Origine du 404 | Routes UCKK absentes du YAML dynamique ; opt-in persistant absent |
| Restauration | Sauvegarde privée vérifiée ; opt-in protégé créé ; routes ajoutées ; fichier monté vérifié |
| HTTP après reprise | Les trois racines répondent en HTTPS avec redirection 307 vers les destinations attendues |
| Vérification utilisateur | L'opérateur confirme que UCKK fonctionne |

| Entrée HTTPS | Réponse observée | Destination |
|---|---|---|
| `https://uckk.org/` | 307 | `https://uckk.org/login/index.php?theme=uckk` |
| `https://ucc.uckk.org/` | 307 | `https://uckk.org/local/uckk/index.php?theme=ucc` |
| `https://math.uckk.org/` | 307 | `https://uckk.org/local/uckk/index.php?theme=ucmath` |

Les sondes n'ignoraient pas TLS. Une redirection correcte, suivie de la
confirmation utilisateur, n'est pas un test exhaustif de toutes les pages,
des données ou des contrôles applicatifs.

### Restauration administrative ciblée réellement exécutée

Le propriétaire a explicitement autorisé une **réparation limitée du
routage de l'instance déjà en service**, distincte d'une activation ou
d'une nouvelle release. Le script opérateur `Restaurer-Routes-UCKK.ps1`
a réutilisé le contrat `edge_integrations.py` de l'Agent installé.

Il a vérifié le service Agent, les empreintes des deux modules, le profil
public de l'instance exacte, le réseau/alias du backend UCKK, les
conflits de domaines et l'égalité des octets et de l'inode du fichier
hôte et du fichier monté dans Traefik. Avant l'écriture, il a créé une
sauvegarde privée du YAML, et installé l'opt-in root-owned lisible par
l'Agent non-root. Il a conservé les routes et services non UCKK du
document existant et l'inode du fichier bind-mounté, puis revérifié
les octets montés après l'écriture. Aucun YAML antérieur complet n'a
été restauré. La source d'autorité pour les routes UCKK reste le
contrat fixe du générateur et son opt-in protégé.

Résultat : aucune recréation de conteneur, aucun GO LIVE, aucune
republication de capsule ou Moodle, aucune migration, aucun changement
de politique PEP, aucun nouveau port. Les routes natives déjà présentes
ont été conservées. Cette procédure exceptionnelle, approuvée pour
l'instance existante et le service déjà public, ne constitue pas une
permission générale de modifier le runtime; ne pas la réutiliser pour
contourner les contrôles d'admission ou exposer un service non autorisé.
En cas d'inode différent, de collision, de divergence des empreintes
ou d'opération concurrente, arrêter sans écriture sur le YAML et
reprendre par le chemin natif autorisé. Ne pas rejouer une écriture
d'issue incertaine; constater l'état et la sauvegarde.

### Limites et suivi

- L'opt-in persistant est installé ; la persistance a été testée par
  régénérations locales, mais une nouvelle régénération **réelle sur
  le VPS après restauration** n'a pas encore été observée. Ne pas la
  provoquer uniquement pour obtenir une preuve : vérifier les routes
  UCKK à la prochaine opération native autorisée.
- Deux conteneurs EKOLE étaient présents sur le réseau public ; aucune
  route EKOLE ne figurait dans le YAML examiné avant la restauration.
  L'état de leurs sites n'est pas établi. Ne pas les déclarer rétablis
  ni intégrer leurs routes sans un contrat et une autorisation distincts.
- Le Publisher historique peut toujours réécrire le même YAML ; son
  alignement futur sur l'autorité persistante de Konnaxion reste un
  chantier séparé. Une republication complète n'est pas une réparation
  de routage de premier recours.
- Les rapports et la sauvegarde d'incident restent privés. Ne pas
  committer de fichier dynamique réel, jeton, clé, environnement,
  données d'apprenants ou sauvegarde du VPS.

## Retour arrière

Désactiver le choix d'opérateur (fichier `uckk: false`) et utiliser le même
chemin natif de régénération après approbation, si cette désactivation est
souhaitée. Elle retire les routes UCKK ; elle ne résout donc pas le 404.
Ne pas restaurer aveuglément un ancien YAML complet (risque de perdre de
nouvelles routes Konnaxion). Le code source peut être retiré par un revert
normal du commit dédié, sans reset destructif ou réécriture de l'historique.

## Tests

```powershell
python -B -m unittest discover -s tests -p test_uckk_edge_integration.py -v
python -m pytest -q tests/test_compose_generation.py tests/test_network_profiles.py tests/test_update_lifecycle_source_of_truth.py
```

Les 16 nouveaux tests unittest ont réussi sur le snapshot du 26/12,
avec Python 3.12.16 et PyYAML 6.0.3. Le chargement du fichier protégé
est testé en isolant les métadonnées root dans un répertoire temporaire,
et la validation propriétaire/permissions/liens est testée séparément.
Deux écritures réelles dans un runtime temporaire ont été réalisées.
La suite pytest complète, Docker/Traefik réel et le VPS n'ont pas été
qualifiés dans l'environnement de création. Les résultats Windows et
les observations VPS ultérieurs sont distingués dans le relevé du 27/12.
