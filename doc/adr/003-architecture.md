# ADR 003 — Architecture générale

- **Statut :** Proposé (passe à « Accepté » au merge de la PR)
- **Date :** 2026-11-06
- **Décideurs :** Léandre Rocher, Guigonon Jean Marc Kottin, Noah Heurteaut
- **Issue liée :** #3

## Contexte

L'[ADR 001](001-stack.md) fixe la stack (Python + Qt 6 / QML, SQLite, aiohttp, télécommande en TypeScript) et l'[ADR 002](002-moteur-lecture.md) le moteur de lecture (libmpv). Il reste à définir les grands composants du media center, leurs responsabilités et la façon dont ils communiquent.

Le sujet impose :

- des **extensions** qui tournent chacune dans un **processus séparé**, avec des **permissions déclarées** ;
- une **API de contrôle** HTTP / WebSocket sur le réseau local, qui sert aussi la page de la **télécommande** ;
- une interface de salon qui reste fluide pendant un scan de la médiathèque ou une lecture.

## Options envisagées

### Option A — Un processus principal modulaire

L'interface de salon, la médiathèque, la lecture et l'API de contrôle vivent dans le même processus Python, séparées en modules avec des interfaces claires. Seules les extensions tournent dans des processus à part. Les tâches lourdes (scan, sondage des fichiers) partent dans des threads ou des processus de travail.

### Option B — Un démon cœur et une interface cliente

Un démon headless contient la médiathèque, la lecture et l'API. L'interface de salon est un processus séparé, client de l'API au même titre que la télécommande.

| Critère | A. Processus principal | B. Démon + interface cliente |
|---|---|---|
| Simplicité | Appels directs entre modules, signaux Qt | Tout passe par l'API, y compris pour l'interface |
| Intégration de la vidéo | libmpv rend directement dans la scène QML | La vidéo doit être rendue dans le processus de l'interface, donc le lecteur ne peut pas vraiment être dans le démon |
| Robustesse | Un crash du cœur ferme l'interface | Un crash de l'interface n'arrête pas le démon |
| Coût pour le calendrier | Faible | Élevé : deux processus, deux cycles de vie, packaging plus complexe |

## Décision

Nous retenons l'**option A : un processus principal modulaire**, avec des extensions isolées dans des processus séparés.

L'argument décisif est la vidéo : libmpv doit rendre dans la scène QML, donc le lecteur et l'interface sont de toute façon dans le même processus. L'option B ajouterait une couche d'IPC sans apporter de vrai découplage. Pour garder la porte ouverte, l'interface de salon passe par les mêmes services que l'API de contrôle, et non par des accès directs à la base.

## Schéma des composants

```mermaid
flowchart LR
    subgraph TV["Machine de salon"]
        subgraph Main["Processus principal (Python)"]
            UI["Interface de salon<br/>Qt Quick / QML"]
            Services["Services applicatifs<br/>(façade commune UI / API)"]
            Library["Médiathèque<br/>scan, reconnaissance, cache"]
            Player["Lecture<br/>interface Player → libmpv"]
            API["API de contrôle<br/>aiohttp HTTP + WebSocket"]
            ExtHost["Hôte des extensions<br/>permissions, cycle de vie"]
            Bus(("Bus d'événements"))
            DB[("SQLite")]
            Keyring[["Trousseau système<br/>identifiants SMB"]]
        end
        Ext1["Extension A<br/>processus séparé"]
        Ext2["Extension B<br/>processus séparé"]
    end

    Phone["Télécommande<br/>navigateur du smartphone<br/>page TypeScript"]
    SMB[("Partages SMB")]
    Web["API externes<br/>(métadonnées)"]

    UI --> Services
    API --> Services
    Services --> Library
    Services --> Player
    Services --> ExtHost
    Library --> DB
    Library --> Keyring
    Library --> SMB
    Player --> SMB
    Library -. événements .-> Bus
    Player -. événements .-> Bus
    Bus -. événements .-> UI
    Bus -. événements .-> API
    ExtHost <-- "JSON-RPC sur stdio" --> Ext1
    ExtHost <-- "JSON-RPC sur stdio" --> Ext2
    Ext1 --> Web
    Phone <-- "HTTP + WebSocket<br/>réseau local" --> API
```

## Responsabilités des composants

| Composant | Rôle | Ne fait pas |
|---|---|---|
| **Interface de salon** | Affichage 10 pieds, navigation clavier, focus, accessibilité (AT-SPI) | N'accède jamais directement à la base ni à libmpv |
| **Services applicatifs** | Façade unique utilisée par l'interface et par l'API : « lire tel média », « lister les films », « reprendre »… | Pas de logique d'affichage ni de protocole réseau |
| **Médiathèque** | Sources, scan incrémental, reconnaissance des noms, enrichissement, cache hors ligne, base SQLite | Ne lit pas les médias |
| **Lecture** | Pilotage de libmpv derrière une interface `Player` (lecture, pause, seek, pistes, sous-titres), position de reprise | Ne connaît pas la base : il reçoit un média à lire |
| **API de contrôle** | Serveur HTTP / WebSocket, appairage, service de la page de la télécommande | Pas de logique métier : délègue aux services |
| **Hôte des extensions** | Lancement, permissions, routage des appels, surveillance des processus d'extension | N'exécute jamais le code d'une extension dans le processus principal |
| **Bus d'événements** | Diffusion des changements d'état (lecture, médiathèque, extensions) vers l'interface et l'API | Pas de commandes, seulement des notifications |

### Modèle d'exécution

- **Thread principal :** la boucle Qt, à laquelle la boucle asyncio est rattachée via `qasync`. L'interface, l'API et les services y tournent.
- **Travaux lourds :** le scan, le sondage des fichiers et les hash partent dans un pool de threads ou de processus, et remontent leurs résultats par le bus.
- **libmpv :** ses événements arrivent sur ses propres threads et sont renvoyés vers le thread principal par des signaux Qt.
- **Règle :** aucune opération bloquante (disque, réseau, base) sur le thread principal.

## Isolation des extensions

Ce paragraphe fixe le principe. Le format détaillé (manifeste, liste des permissions, cycle de vie) fera l'objet de l'ADR 004.

1. **Un processus par extension.** L'hôte lance chaque extension comme un processus Python séparé, avec un environnement minimal et un répertoire de données qui lui est propre. Un crash ou une boucle infinie dans une extension ne bloque pas le media center.
2. **Communication par JSON-RPC 2.0 sur stdio.** L'extension n'a aucun accès direct à la base, à libmpv ni à l'interface : tout passe par des appels à l'hôte. Les journaux passent par stderr.
3. **Permissions déclarées.** Chaque extension déclare ses permissions dans un manifeste (par exemple : lecture de la médiathèque, contrôle de la lecture, accès réseau à des domaines précis). L'utilisateur les accepte à l'installation, et l'hôte vérifie chaque appel. Un appel non autorisé est refusé avec une erreur.
4. **Limites du modèle.** Un processus Python peut toujours accéder au disque et au réseau par ses propres moyens. Pour que les permissions réseau et fichiers soient réellement appliquées, l'hôte lance les extensions dans un bac à sable de l'OS (bubblewrap, Landlock) quand il est disponible. Le niveau de garantie retenu sera précisé dans l'ADR 004.
5. **Surveillance.** Délai maximal de réponse, redémarrage automatique avec délai croissant après un crash, désactivation après plusieurs échecs consécutifs, signalée dans l'interface.

## API de contrôle

### Protocole

- **Écoute :** uniquement sur les interfaces du réseau local, sur un port configurable.
- **HTTP (REST, JSON), préfixe `/api/v1` :** requêtes ponctuelles.
  - `GET /api/v1/library/...` : parcourir la médiathèque ;
  - `POST /api/v1/playback/play`, `/pause`, `/seek`… : commandes de lecture ;
  - `GET /api/v1/status` : état courant du media center.
- **WebSocket, `/api/v1/ws` :** canal temps réel.
  - du serveur vers la télécommande : événements du bus (état de la lecture, position limitée à environ 1 par seconde, changements de la médiathèque) ;
  - de la télécommande vers le serveur : commandes de navigation (`up`, `down`, `left`, `right`, `ok`, `back`) et commandes de lecture.
  - format des messages : `{"type": "...", "id": "...", "payload": {...}}`, avec `id` pour relier une réponse à sa commande.
- **Page de la télécommande :** fichiers statiques servis à la racine `/` par le même serveur.
- **Versionnement :** le préfixe `/v1` permet de faire évoluer l'API sans casser les télécommandes déjà ouvertes.

### Appairage

Toute la télécommande, sauf la page d'appairage, exige un jeton. Le principe :

```mermaid
sequenceDiagram
    actor U as Utilisateur
    participant TV as Interface de salon
    participant API as API de contrôle
    participant P as Télécommande (smartphone)

    U->>TV: Ouvre « Appairer une télécommande »
    TV->>API: Demande un code d'appairage
    API-->>TV: Code à 6 chiffres, valable 2 minutes
    TV-->>U: Affiche le code et un QR code (URL + code)
    U->>P: Scanne le QR code ou saisit le code
    P->>API: POST /api/v1/pair {code, nom de l'appareil}
    API-->>P: Jeton d'accès aléatoire
    P->>P: Stocke le jeton (localStorage)
    P->>API: Requêtes HTTP avec l'en-tête Authorization (Bearer + jeton)
    P->>API: WebSocket, premier message {type: "auth", jeton}
```

- Le code est à usage unique, expire au bout de 2 minutes, et le nombre d'essais est limité pour empêcher le forçage.
- Le jeton est long et aléatoire. La base n'en garde qu'une empreinte (hash), avec le nom de l'appareil et la date de dernière utilisation.
- Les appareils appairés sont listés dans l'interface de salon et peuvent être révoqués à tout moment.
- Le navigateur ne permet pas d'ajouter un en-tête à l'ouverture d'un WebSocket : l'authentification se fait donc par le premier message, et la connexion est fermée si ce message est absent ou invalide.

## Conséquences

### Positives
- Architecture simple à développer à trois : un seul processus principal, des modules aux frontières claires, et les services comme point d'entrée unique.
- L'interface et la télécommande utilisent les mêmes services : une fonction disponible dans l'une est facile à exposer dans l'autre.
- Une extension défaillante ne peut ni bloquer ni faire planter le media center.

### Négatives
- Un crash du cœur (par exemple dans libmpv) ferme aussi l'interface. On s'appuie sur le paquet et sur l'environnement de session pour relancer l'application.
- La boucle Qt et la boucle asyncio partagent le même thread : un code bloquant dans un service fige à la fois l'interface et l'API. La règle « rien de bloquant sur le thread principal » doit être vérifiée en relecture de code.

### Risques et mesures
| Risque | Mesure |
|---|---|
| L'API est servie en HTTP sans chiffrement : un jeton peut être intercepté sur le réseau local | Risque accepté pour un usage domestique et documenté. HTTPS avec certificat auto-signé à étudier plus tard, si le temps le permet. |
| Les permissions des extensions sont contournables sans bac à sable | Bac à sable de l'OS quand il est disponible ; niveau de garantie fixé dans l'ADR 004. |
| Trop d'événements de position sur le WebSocket | Limitation à environ 1 message par seconde pour la position, et envoi immédiat des changements d'état (pause, fin…). |

🤖 Generated with [Claude Code](https://claude.com/claude-code)