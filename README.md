# Laboratoire de supervision Wazuh

Ce projet Docker Compose lance sept services permanents : le Manager, l’Indexer et le Dashboard Wazuh, un serveur web, une base de données, Mailpit et un moniteur de disponibilité. Le conteneur web regroupe Nginx, l’application Flask et l’agent Wazuh. Le conteneur de base de données regroupe MariaDB et son agent. Des conteneurs d’initialisation ponctuels préparent les certificats TLS et les journaux de scénarios.

## Démarrage

Depuis le dossier `wazuh-monitoring` :

Prérequis : Docker Desktop (ou Docker Engine) et Docker Compose v2.23.1 ou ultérieur.

### TL;DR pour l’enseignant (Linux)

Ces trois commandes préparent des secrets aléatoires locaux, démarrent le laboratoire et lancent une démonstration synthétique complète :

```sh
sudo sysctl -w vm.max_map_count=262144 && bash ./setup-secrets.sh
docker compose up --build -d
docker compose --profile scenario run --rm --build --no-deps attacker demo
```

Ouvrez ensuite le site sur <http://localhost:8081/>, le Dashboard Wazuh sur <https://localhost:5601/> et Mailpit sur <http://localhost:8025/>. Pour le Dashboard, connectez-vous comme `admin`; le mot de passe généré se trouve dans `INDEXER_ADMIN_PASSWORD` du fichier local `.env`. La commande de démonstration produit les événements de test sans vraie tentative SSH, charge CPU/RAM, ni arrêt de service. Les niveaux d’alerte peuvent prendre quelques instants à apparaître.

`setup-secrets.sh` crée `.env` avec des valeurs uniques et des hachages bcrypt correspondants; il refuse d’écraser un `.env` déjà présent. Sur Linux, exécutez-le avec Bash, OpenSSL et Docker disponibles. Sur Docker Desktop, allouez au moins 4 Go de mémoire à WSL2; la commande `sysctl` s’applique à un hôte Linux, pas à Windows.

### Installation manuelle (Windows)

Copiez le modèle puis remplacez toutes ses valeurs vides par des secrets uniques :

```powershell
Copy-Item .env.example .env
notepad .env
```

Générez un hash bcrypt pour chacun des deux mots de passe Indexer. Avec PowerShell :

```powershell
.\generate-indexer-password-hash.ps1
```

Exécutez le script deux fois; copiez chaque résultat dans `INDEXER_ADMIN_PASSWORD_HASH` puis `INDEXER_DASHBOARD_PASSWORD_HASH` dans `.env`. Chaque hachage doit correspondre respectivement à `INDEXER_ADMIN_PASSWORD` et `INDEXER_DASHBOARD_PASSWORD`. Le script demande le mot de passe sans l’afficher. Sur Linux, utilisez plutôt `bash ./generate-indexer-password-hash.sh`.

Démarrez ensuite les services :

```powershell
docker compose up --build -d
```

Au premier démarrage, prévoyez plusieurs minutes pour télécharger les images, générer les certificats TLS, initialiser MariaDB, démarrer Wazuh et enrôler les deux agents.

- Site web : <http://localhost:8081/>
- Gestion des comptes (administrateur) : <http://localhost:8081/dashboard>
- Dashboard Wazuh : <https://localhost:5601/>
- Connexion au Dashboard Wazuh : `admin` / la valeur locale de `INDEXER_ADMIN_PASSWORD`
- Boîte de réception Mailpit : <http://localhost:8025/>
- SSH du serveur web : `ssh -p 2222 sshadmin@localhost` / la valeur locale de `SSH_ADMIN_PASSWORD`
- SSH opérateur du serveur web : `ssh -p 2222 sshoperator@localhost` / la valeur locale de `SSH_OPERATOR_PASSWORD`

Les deux interfaces sont accessibles à la racine sur des ports différents. Le certificat du Dashboard est signé pour le nom interne `wazuh.dashboard`; un navigateur peut donc avertir d’un nom d’hôte différent sur `localhost`. Les certificats TLS générés restent locaux dans un volume Docker.

Les secrets ne sont pas fictifs : le fichier `.env` contient les vrais identifiants utilisés par cette installation locale et est ignoré par Git. Ne le partagez pas. `.env.example` ne contient aucun mot de passe; chacun doit créer ou générer ses propres valeurs. Les hachages de l’administrateur et du compte technique de l’Indexer doivent correspondre à leurs mots de passe du fichier `.env`.

Le Dashboard Wazuh affiche deux agents : **webserver** et **database**.

## Supervision et alertes

- **Serveur web :** les journaux d’accès et d’erreur Nginx ainsi que les journaux d’authentification et de gestion des comptes Flask sont collectés. Des règles locales couvrent les connexions réussies et échouées, les erreurs applicatives et les erreurs Nginx.
- **Base de données :** les journaux d’audit MariaDB, d’erreur, de requêtes lentes et de métriques sont collectés. Toutes les règles d’alerte personnalisées de la base de données sont désactivées : les opérations courantes, les échecs d’authentification, les seuils de ressources et les changements de disponibilité ne génèrent pas d’alertes Wazuh personnalisées.
- **Ressources des conteneurs :** le serveur web et la base de données sont limités à 1 cœur CPU et 1 000 Mio de RAM chacun. L’utilisation CPU/RAM est échantillonnée toutes les 5 secondes. Les alertes de seuil sont activées uniquement pour le serveur web : avertissement CPU à 80 %, critique à 90 %; avertissement RAM à 75 %, critique à 90 %. Chaque règle limite les répétitions à une alerte par tranche de 5 minutes. Les métriques de la base de données sont collectées sans alertes personnalisées.
- **Courriels :** Wazuh envoie à Mailpit les alertes de niveau 7 ou supérieur. Mailpit est une boîte locale de capture et n’envoie pas de courriels à l’extérieur.
- **Disponibilité :** un moniteur vérifie le point de santé du serveur web et le port TCP de la base de données toutes les 10 secondes. Après une première réponse réussie, trois échecs consécutifs déclenchent une alerte personnalisée pour le serveur web seulement. La durée d’indisponibilité à la reprise est estimée à partir des vérifications espacées de 10 secondes. Les événements et l’état du moniteur persistent dans des volumes Docker.
- **Règles en français :** les descriptions des règles personnalisées de `wazuh/manager/local_rules.xml` sont en français. Certaines descriptions des règles Wazuh intégrées ou fournies par des tiers restent en anglais.
- **Intégrité des fichiers (FIM) :** les deux agents surveillent `/etc/passwd`, `/etc/shadow` et `/var/www`, au démarrage, lors des analyses planifiées et en temps réel lorsque cette méthode est prise en charge.

## Tester les alertes

Exécutez ces commandes depuis le dossier `wazuh-monitoring`, dans un deuxième terminal lorsque la pile est démarrée. Le profil `scenario` utilise le simulateur du conteneur `attacker`.

Construisez son image une fois :

```sh
docker compose --profile scenario build attacker
```

Pour lancer en une fois tous les scénarios synthétiques décrits ci-dessous :

```sh
docker compose --profile scenario run --rm --no-deps attacker demo
```

### Échecs de connexion SSH

```sh
docker compose --profile scenario run --rm attacker ssh-failures
```

Le simulateur ajoute cinq échecs SSH synthétiques, puis l’événement corrélé pour cinq échecs consécutifs. Il ne tente aucune connexion SSH. Les événements individuels sont de niveau 5; l’événement corrélé est de niveau 12 et peut donc être envoyé à Mailpit.

### Seuils CPU/RAM du serveur web

```sh
docker compose --profile scenario run --rm attacker resource webserver cpu warning
docker compose --profile scenario run --rm attacker resource webserver cpu critical
docker compose --profile scenario run --rm attacker resource webserver ram warning
docker compose --profile scenario run --rm attacker resource webserver ram critical
```

Chaque commande écrit un événement synthétique correspondant au seuil demandé. Aucune charge CPU ou mémoire réelle n’est générée sur le serveur. Les commandes de ressources ne prennent en charge que `webserver`; les alertes personnalisées de la base de données restent désactivées. Les règles limitent les répétitions : si vous relancez un test dans les cinq minutes, une nouvelle alerte identique peut être supprimée.

### Indisponibilité et reprise simulées

```sh
docker compose --profile scenario run --rm attacker availability webserver 10
```

Cette commande écrit un événement « indisponible », attend 10 secondes, puis écrit un événement de reprise avec la durée simulée. Elle ne stoppe ni ne redémarre le conteneur. La durée peut être comprise entre 1 et 300 secondes.

### Vérifier les résultats

- Consultez les alertes dans le Dashboard Wazuh : <https://localhost:5601/>
- Consultez les courriels capturés dans Mailpit : <http://localhost:8025/>
- Suivez les journaux du Manager :

```sh
docker compose logs -f wazuh.manager
```

Les visualisations personnalisées se trouvent dans `wazuh/dashboard/dashboards-fr.ndjson`. Après le démarrage, importez ce fichier depuis **Stack Management → Saved Objects → Import**. Le tableau `[DIR] Synthèse métier` utilise par défaut les 7 derniers jours; `[TECH] Exploitation USE/RED` utilise les 4 dernières heures. Pour le tableau technique, sélectionnez manuellement l’actualisation à 30 secondes. Ses contrôles filtrent par agent, niveau de règle, groupe et IP source.

Les deux tableaux excluent les anciennes alertes des règles de base de données 100510 à 100519; les documents historiques restent dans l’Indexer.

## Limites des mesures

Le laboratoire contient deux agents (`webserver` et `database`), et non trois. Le KPI des agents actifs compte les agents distincts observés dans une fenêtre de fraîcheur de 20 minutes. L’historique vérifié est insuffisant pour calculer le SLO ou le budget d’erreur sur 30 jours, ou comparer 14 jours pour la tendance hebdomadaire.

L’index des alertes ne contient pas tous les échantillons bruts CPU/RAM, le nombre total de requêtes HTTP ni leur latence. Les graphiques affichent donc des alertes de seuil et des erreurs HTTP observées, et non l’utilisation historique, le débit de requêtes, le pourcentage d’erreurs ou les latences p95/p99. Le laboratoire ne dispose pas non plus d’une source pour compter les incidents ouverts. Ces limites sont indiquées plutôt que remplacées par des valeurs estimées. Dans cette version de Wazuh, les nombres des cartes métriques restent monochromes même lorsque des seuils de couleur sont configurés; le graphique de risque et celui des actifs exposés utilisent la palette vert/orange/rouge.

## Inventaire, conformité et vulnérabilités

Les agents conservent les fonctions d’inventaire, de détection de rootkits et de FIM de Wazuh, en plus de la collecte propre au laboratoire. Le serveur Debian 12 utilise `wazuh/cis_debian12.yml`; la base Ubuntu 24.04 utilise `wazuh/cis_ubuntu24-04.yml`. Les vérifications SCA portent sur le système de fichiers du conteneur, pas sur l’hôte Docker; certaines vérifications de niveau hôte ne s’appliquent donc pas.

Le Manager compare l’inventaire des systèmes et des paquets des deux agents au flux de vulnérabilités Wazuh et stocke l’état dans l’Indexer. Les résultats concernent les conteneurs; zéro vulnérabilité signifie qu’aucune CVE correspondante n’a été signalée pour l’inventaire actuel.

## Comptes de démonstration du site

- Administrateur : `admin` / la valeur locale de `DEMO_ADMIN_PASSWORD`
- Comptes de démonstration (`alice`, `marcus`, `sophia`, `jordan`) : la valeur locale de `DEMO_USER_PASSWORD`

L’application crée le schéma et ces comptes lorsque la base de données est vide. Les mots de passe sont hachés.

## Persistance et réinitialisation

La configuration et les scripts d’initialisation sont dans le dossier du projet; les données Wazuh et MariaDB en cours d’utilisation sont stockées dans des volumes Docker nommés, séparés de ce dossier. Une nouvelle installation crée de nouveaux volumes et ne récupère pas l’historique d’une autre machine. Sur la même machine, les données persistent après `docker compose down` puis `docker compose up`.

> **Attention :** la commande suivante supprime les volumes et toutes les données persistantes du projet.

```powershell
docker compose down --volumes
```

## Dépannage

```powershell
docker compose ps
docker compose logs -f webserver database wazuh.manager wazuh.indexer wazuh.dashboard
```

Les images officielles du Manager, de l’Indexer et du Dashboard Wazuh sont fixées à la version `4.14.0`. Les images personnalisées des deux points de terminaison utilisent les binaires de l’agent officiel `wazuh/wazuh-agent:4.14.0`.
