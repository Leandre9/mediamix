# ADR 005 — Accès aux données de la médiathèque

- **Statut :** Proposé
- **Date :** 2026-12-03
- **Décideurs :** Léandre Rocher, Noah Heurteaut
- **Issue liée :** #32

> Le numéro 004 est réservé à l'ADR sur le format des extensions annoncé dans l'[ADR 003](003-architecture.md).

## Contexte

L'[ADR 001](001-stack.md) retient SQLite avec des migrations Alembic, mais laisse ouvert le choix entre le module standard `sqlite3` et SQLAlchemy. La médiathèque doit maintenant stocker les entités demandées par le cahier des charges (source, média, film, série, saison, épisode, artiste, album, morceau, extension) ainsi que les positions de reprise de lecture.

Contraintes :

- le schéma va évoluer à chaque jalon (enrichissement, extensions, profils éventuels) : les migrations doivent être fiables et appliquées automatiquement au démarrage ;
- le code est vérifié par mypy en mode strict ;
- le scan tourne hors du thread principal pendant que l'interface et l'API lisent la base ;
- les tests doivent tourner hors ligne, sur une base jetable.

## Options envisagées

### Option A — `sqlite3` et SQL écrit à la main

Requêtes SQL dans des fonctions Python, migrations Alembic écrites à la main (Alembic dépend de toute façon de SQLAlchemy).

### Option B — SQLAlchemy 2 (ORM typé) et Alembic

Modèles déclarés avec `Mapped[...]`, sessions ORM, migrations générées par `alembic revision --autogenerate` puis relues.

### Option C — SQLAlchemy 2 en mode asynchrone (`aiosqlite`)

Même modèle que B, mais les requêtes sont des coroutines exécutées dans la boucle asyncio.

## Comparaison

| Critère | A. `sqlite3` | B. SQLAlchemy ORM | C. SQLAlchemy async |
|---|---|---|---|
| Typage (mypy strict) | Faible : lignes non typées | **Bon** : `Mapped[...]` natif | Bon |
| Migrations | Écrites à la main, risque d'oubli | **Générées puis relues**, test de cohérence possible | Générées |
| Dépendances | Aucune | SQLAlchemy (déjà requis par Alembic) | SQLAlchemy + `aiosqlite` |
| Accès concurrent (scan + interface) | Connexions à gérer soi-même | Un moteur, sessions par tâche | Idem, plus la gestion des sessions async |
| Complexité | Faible au début, croissante avec le schéma | Modérée | Plus élevée (chargements paresseux interdits, pièges async) |

## Décision

Nous retenons l'**option B : SQLAlchemy 2 en ORM typé, avec Alembic**.

- Alembic impose déjà SQLAlchemy : autant profiter des modèles typés et de la génération des migrations.
- Un test vérifie que les migrations correspondent exactement aux modèles, ce qui évite les oublis.
- L'accès synchrone suffit : les requêtes lourdes (scan) tournent dans un thread de travail, et les services appellent la base via `asyncio.to_thread` quand ils sont sur le thread principal. On évite ainsi la complexité de l'option C.

Mise en œuvre :

- code dans `app/src/mediacenter/library/` : `models.py` (tables), `db.py` (emplacement, connexion, migrations) ;
- migrations dans `library/migrations/`, embarquées dans le paquet pour fonctionner depuis l'AppImage ;
- base dans `$XDG_DATA_HOME/mediamix/library.db` (par défaut `~/.local/share/mediamix/library.db`) ;
- à chaque connexion : clés étrangères actives, journal WAL (lectures pendant un scan), attente de 5 s sur verrou ;
- migrations appliquées au démarrage, avant l'ouverture de la fenêtre ;
- les identifiants SMB ne sont jamais en base : une source ne garde qu'une référence vers le trousseau système.

Le schéma et le dictionnaire des champs sont décrits dans [docs/technique/modele-donnees.md](../technique/modele-donnees.md).

## Conséquences

### Positives
- Modèles typés et vérifiés par mypy, migrations générées et testées.
- Base unique partagée par l'interface, l'API et le scan, sans accès direct depuis l'interface (règle de l'ADR 003).

### Négatives
- Deux dépendances de plus (SQLAlchemy, Alembic) dans le paquet.
- L'ORM masque les requêtes : il faut surveiller les requêtes en cascade (N+1) dans les listes de la médiathèque.

### Risques et mesures
| Risque | Mesure |
|---|---|
| Une requête faite par erreur sur le thread principal fige l'interface | Les services passent par `asyncio.to_thread` ; point vérifié en relecture de code. |
| Deux migrations créées en parallèle sur deux branches (deux « têtes » Alembic) | Une seule personne écrit les migrations à la fois ; le test de cohérence échoue sinon. |
| SQLite ne gère pas la plupart des `ALTER TABLE` | Migrations en mode batch (`render_as_batch`) et noms de contraintes fixés par convention. |
| Mesure de performance du scan sur 1 000 fichiers insuffisante | Index sur les colonnes filtrées ; insertion par lots dans le scan (issue #48). |
