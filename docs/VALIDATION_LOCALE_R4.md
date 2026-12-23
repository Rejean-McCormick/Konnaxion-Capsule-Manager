# Validation locale R4

## Protection du poste

Le registre des tests et les fichiers de rendu Compose utilisent un sous-dossier neuf du dossier temporaire pytest. Les fonctions de validation des chemins conservent leur résolution native. Le test ne balaie plus de registre ou de capsules sous la racine du poste. Les données d’admission utilisées par les tests de rendu restent dans cette arborescence éphémère.

Laisser le garde-fou du lanceur actif. Le passage de la suite complète suppose la présence des modules propriétaires de sauvegarde et de gestion des secrets. Ne jamais remplacer ces modules par des simulacres pour donner un résultat de qualification.

## Contrats vérifiés

- Le formulaire conserve le domaine public dans `host` et `public_host`. Les champs `droplet_host` et `target_host` identifient la machine de transport. Le service accepte les paramètres nommés ou regroupés sous `extra`. Deux valeurs contradictoires pour un même paramètre interrompent la construction.
- Conformément à DOC-18, une adresse directe de l’Agent doit viser la machine sélectionnée. Une ancienne adresse de boucle locale du formulaire revient au transport privé par défaut. Une adresse directe explicite de boucle locale transmise au service est refusée. Les chemins de capsules doivent rester sous la racine absolue et les ports sont compris entre 1 et 65 535.
- Pour le rendu public, le domaine est obligatoire. Le contrat actif de DOC-19 et le validateur de l’Agent imposent `NEXT_PUBLIC_API_BASE=/api` sur la même origine. La base du serveur conserve le domaine HTTPS. L’exemple historique d’URL d’API absolue de DOC-06 ne décrit plus ce rendu.
- Le contrôle de routage relit le fichier dynamique Traefik rendu. Le contrôle de démarrage Next vérifie aussi la section d’exécution de l’image lorsque Compose hérite de sa commande. Les sondes internes peuvent utiliser la boucle locale.
- Les obligations du profil `public_vps` précisent la génération des fichiers, la conservation des valeurs existantes et les vérifications d’admission exigées. Une lecture YAML n’atteste ni l’exécution effective du contrôle d’admission, ni un déploiement.

## Reprise ciblée

Dans la copie jetable préparée par le lanceur, conserver les résultats par fichier pour `test_artifact_registry.py`, `test_compose_generation.py`, `test_manager_ui_target_modes.py`, `test_ui_form_targets.py` et `test_network_profiles.py`. Vérifier notamment les refus d’un montage hors de la racine, d’un domaine local et d’une adresse de transport contradictoire.

Les contrôles d’interface graphique, le cycle de livraison et la qualification en conditions réelles restent indépendants. Aucun état d’admission, reçu historique ou profil actif d’une installation ne doit être modifié par ces tests.
