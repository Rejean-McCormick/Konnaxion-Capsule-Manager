# GO LIVE V6.8.1 — pare-feu hôte réel

## Décision et portée

Le diagnostic du VPS du 22 décembre 2026 confirme iptables-nft, INPUT ACCEPT
en IPv4 et IPv6, et des chaînes Docker de transit/NAT. Aucun UFW actif ou
installé. FORWARD DROP ne démontre pas la protection de l'hôte. Le propriétaire
a autorisé la correction ciblée, sans ajouter UFW ni modifier Docker.

Le backend choisi est `kx-iptables-nft-v681`. La chaîne dédiée
`KX-HOST-V681` est liée en première et unique règle de INPUT pour chaque famille.
Elle autorise loopback, connexions établies/associées, ICMP/ICMPv6, TCP
22/80/443, UDP 443 (HTTP/3) et les ports clients DHCP 68/546 depuis les
ports serveurs 67/547 respectivement. Elle termine par DROP. La politique
INPUT reste ACCEPT pour permettre un retrait ciblé du saut lors du rollback.
Ne pas assimiler cette protection à une garantie des ports Docker DNAT qui
peuvent emprunter FORWARD. Le contrôle des publications et S12 restent requis.

## Workflow de reprise

1. Intégrer les deux dépôts sur main; tester avant leur push normal.
2. Utiliser UPDATE AGENT natif uniquement si les empreintes des modules diffèrent.
3. Inventorier les sockets et les publications de tous les conteneurs actifs.
   Si un port public non prévu ou une autre politique INPUT est présent, arrêter
   avant l'application; ne pas écraser les règles ni ouvrir un port inconnu.
4. Installer le service et le chemin de lecture sudo limité aux deux commandes
   exactes `iptables -w 5 -t filter -S` et `ip6tables -w 5 -t filter -S`.
   Armer le rollback systemd à 180 secondes avant le changement des règles.
   Construire les chaînes entièrement avant de les relier. Tester les deux
   familles avec le vrai utilisateur de service. Reconnecter SSH depuis Windows
   et vérifier HTTPS avec validation du certificat (et HTTP si joignable avant).
   Engager la transaction seulement après ces vérifications, vérification des
   IDs/images/dates de démarrage des conteneurs et enablement systemd.
5. Reprendre la candidate signée existante. Reprendre les autorités distinctes,
   la préparation native et la qualification indépendante, sans registre ni
   reconstruction. En absence d'une preuve S13/SEC exigée, arrêt sans activation.
   Le standard et le renforcé conservent le PEP strict.

Une transaction incertaine doit être réconciliée; ne pas rejouer un POST
d'activation. Les échecs de pare-feu ne déclenchent pas de retry automatique.
Le service système ne modifie pas Docker, FORWARD, NAT, UFW ni le pare-feu
du fournisseur. Pas de flush global. L'outil root est
`tools/kx_host_guard_v681.py`, les mêmes règles sont mesurées dans l'Agent
et dans Diag. Après redémarrage, mesurer à nouveau et vérifier la persistance,
ne pas déduire PASS d'un fichier ou d'une unité présents.

Les rapports de tests ou de laboratoire ne sont pas des preuves d'activation.
Le rapport de qualification V6.8 est historique; le rapport V6.8.1 doit
contenir les mesures de ce cycle, et non des preuves réinventées.
