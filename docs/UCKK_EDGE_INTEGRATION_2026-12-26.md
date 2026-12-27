# Intégration persistante UCKK — correctif Agent du 26 décembre 2026

**Statut : proposition locale à intégrer sur main, non installée sur le VPS.**
Ce document ne constitue ni un verdict PEP, ni une preuve S09, ni une
qualification de production.

## Incident et frontière de responsabilité

Le Publisher UCKK ajoute des routes au fichier généré
`/opt/konnaxion/instances/konnaxion-prod/state/traefik-dynamic.yml`.
Le générateur Konnaxion reconstruisait ce document à partir des seuls
hôtes natifs : après régénération, les entrées UCKK pouvaient disparaître.
Le corps HTTP public observé était `404 page not found`; l'état effectif
du VPS et les services UCKK restent à constater par l'opérateur.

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
  priorité 220, HTTP 302.
- `uckk-ucc-entry` : / sur `ucc.uckk.org` vers
  `https://uckk.org/local/uckk/index.php?theme=ucc`, priorité 230, HTTP 302.
- `uckk-math-entry` : / sur `math.uckk.org` vers
  `https://uckk.org/local/uckk/index.php?theme=ucmath`, priorité 230, HTTP 302.

Le middleware natif `secure-headers` et le resolver TLS effectivement
sélectionné sont réutilisés. Les façades sont des redirections de racine ;
les autres chemins de ces deux alias ne sont pas ouverts. Le snapshot
Publisher déclare `aliases: ""`, donc pas d'ajout inventé de www.uckk.org.
Une collision avec KX_HOST ou KX_HOST_ALIASES bloque le rendu, sans écrasement.
L'activation n'est jamais argumentable par un utilisateur API.

## Mise en production : procédure native seulement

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
La suite pytest du projet, Docker/Traefik réel, Windows et le VPS n'ont
pas été qualifiés dans l'environnement de création.
