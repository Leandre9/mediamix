# Modèle de données

La médiathèque est stockée dans une base SQLite, décrite par les modèles SQLAlchemy de `app/src/mediacenter/library/models.py`. Les choix d'accès aux données sont expliqués dans l'[ADR 005](../adr/005-acces-donnees.md).

- **Emplacement :** `$XDG_DATA_HOME/mediamix/library.db` (par défaut `~/.local/share/mediamix/library.db`).
- **Migrations :** Alembic, dans `app/src/mediacenter/library/migrations/`, appliquées automatiquement au démarrage.
- **Dates :** stockées en UTC, sans fuseau.
- **Images :** les chemins (affiches, fonds, pochettes) pointent vers le cache local, pour que la médiathèque reste consultable hors connexion.

## Schéma

```mermaid
erDiagram
    SOURCE ||--o{ MEDIA : contient
    MEDIA ||--o| MOVIE : "est un"
    MEDIA ||--o| EPISODE : "est un"
    MEDIA ||--o| TRACK : "est un"
    MEDIA ||--o| PLAYBACK_POSITION : "reprise"
    SERIES ||--o{ SEASON : contient
    SEASON ||--o{ EPISODE : contient
    ARTIST ||--o{ ALBUM : publie
    ALBUM ||--o{ TRACK : contient
    ARTIST ||--o{ TRACK : interprète
    EXTENSION
```

Un **média** est un fichier trouvé par le scan. Une fois reconnu, il est rattaché à un film, à un épisode ou à un morceau. Un média non reconnu reste visible et peut être corrigé à la main.

## Règles de suppression

| Quand on supprime… | Effet |
|---|---|
| une source | ses médias sont supprimés, ainsi que les films, épisodes, morceaux et positions de reprise liés |
| un média | le film, l'épisode ou le morceau lié et sa position de reprise sont supprimés |
| une série | ses saisons et ses épisodes sont supprimés (les fichiers restent dans `media`) |
| un album ou un artiste | les morceaux sont conservés, sans album ni artiste |

Ces règles sont appliquées par SQLite (`ON DELETE CASCADE` / `SET NULL`), avec les clés étrangères activées à chaque connexion.

## Dictionnaire des champs

### `source` — dossier local ou partage SMB

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| `id` | entier | oui | Identifiant |
| `name` | texte (255) | oui | Nom affiché |
| `kind` | `local` \| `smb` | oui | Type de source |
| `uri` | texte (1024), unique | oui | Chemin local ou adresse `smb://hôte/partage/dossier` |
| `credential_ref` | texte (255) | non | Clé de l'identifiant dans le trousseau système. **Aucun mot de passe en base.** |
| `enabled` | booléen | oui | Source prise en compte par le scan |
| `last_scan_at` | date | non | Fin du dernier scan réussi |
| `created_at` | date | oui | Date d'ajout |

### `media` — fichier vidéo ou audio

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| `id` | entier | oui | Identifiant |
| `source_id` | → `source.id` | oui | Source d'origine |
| `path` | texte (4096) | oui | Chemin relatif à la racine de la source, séparateur `/`. Unique par source. |
| `kind` | `video` \| `audio` | oui | Nature du fichier |
| `size` | entier | oui | Taille en octets |
| `mtime_ns` | entier | oui | Date de modification du fichier (ns). Avec `size`, détecte les fichiers modifiés lors du scan incrémental. |
| `status` | `present` \| `missing` | oui | `missing` si le fichier n'a pas été trouvé au dernier scan (partage absent, fichier supprimé) |
| `favorite` | booléen | oui | Favori |
| `watched` | booléen | oui | Vu / non vu |
| `added_at` | date | oui | Ajout à la médiathèque (« derniers ajouts ») |
| `updated_at` | date | oui | Dernière mise à jour de la ligne |

### `movie` — film

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| `id` | entier | oui | Identifiant |
| `media_id` | → `media.id`, unique | oui | Fichier du film |
| `title` | texte (512) | oui | Titre (reconnu, puis enrichi) |
| `original_title` | texte (512) | non | Titre original |
| `year` | entier | non | Année de sortie |
| `overview` | texte | non | Résumé |
| `runtime_min` | entier | non | Durée en minutes |
| `genres` | liste JSON | oui | Genres (liste vide par défaut) |
| `cast` | liste JSON | oui | Principaux acteurs |
| `poster_path` | texte (1024) | non | Affiche dans le cache local |
| `backdrop_path` | texte (1024) | non | Image de fond dans le cache local |
| `tmdb_id` | entier | non | Identifiant TheMovieDB |
| `manually_matched` | booléen | oui | Reconnaissance corrigée par l'utilisateur : un nouveau scan ne l'écrase pas |

### `series` — série

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| `id` | entier | oui | Identifiant |
| `title` | texte (512) | oui | Titre |
| `year` | entier | non | Année de première diffusion |
| `overview` | texte | non | Résumé |
| `genres`, `cast` | listes JSON | oui | Genres, acteurs |
| `poster_path`, `backdrop_path` | texte (1024) | non | Images dans le cache local |
| `tmdb_id` | entier | non | Identifiant TheMovieDB |
| `favorite` | booléen | oui | Favori |
| `manually_matched` | booléen | oui | Reconnaissance corrigée par l'utilisateur |

### `season` — saison

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| `id` | entier | oui | Identifiant |
| `series_id` | → `series.id` | oui | Série |
| `number` | entier | oui | Numéro (0 pour les épisodes spéciaux). Unique par série. |
| `poster_path` | texte (1024) | non | Affiche de la saison |

### `episode` — épisode

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| `id` | entier | oui | Identifiant |
| `season_id` | → `season.id` | oui | Saison |
| `media_id` | → `media.id`, unique | oui | Fichier de l'épisode |
| `number` | entier | oui | Numéro dans la saison |
| `title` | texte (512) | non | Titre |
| `overview` | texte | non | Résumé |
| `still_path` | texte (1024) | non | Vignette dans le cache local |
| `tmdb_id` | entier | non | Identifiant TheMovieDB |

L'épisode suivant (enchaînement automatique) se déduit de la saison et du numéro.

### `artist` — artiste

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| `id` | entier | oui | Identifiant |
| `name` | texte (512) | oui | Nom |
| `musicbrainz_id` | texte (36), unique | non | Identifiant MusicBrainz (MBID) |

### `album` — album

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| `id` | entier | oui | Identifiant |
| `artist_id` | → `artist.id` | non | Artiste principal (vide pour une compilation) |
| `title` | texte (512) | oui | Titre |
| `year` | entier | non | Année |
| `genres` | liste JSON | oui | Genres |
| `cover_path` | texte (1024) | non | Pochette dans le cache local |
| `musicbrainz_id` | texte (36), unique | non | Identifiant MusicBrainz de la sortie |
| `favorite` | booléen | oui | Favori |

### `track` — morceau

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| `id` | entier | oui | Identifiant |
| `media_id` | → `media.id`, unique | oui | Fichier audio |
| `album_id` | → `album.id` | non | Album |
| `artist_id` | → `artist.id` | non | Artiste du morceau (peut différer de celui de l'album) |
| `title` | texte (512) | oui | Titre |
| `disc_number` | entier | non | Numéro de disque |
| `track_number` | entier | non | Numéro de piste (ordre de lecture de l'album) |
| `duration_s` | réel | non | Durée en secondes |

### `playback_position` — position de reprise

Une ligne par média entamé. Les règles de reprise (seuils, fin de lecture) sont définies avec l'issue #44.

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| `media_id` | → `media.id`, clé primaire | oui | Média |
| `position_s` | réel | oui | Position de reprise en secondes |
| `duration_s` | réel | non | Durée totale connue (pour afficher la progression) |
| `updated_at` | date | oui | Dernière lecture (« reprendre la lecture » sur l'écran d'accueil) |

### `extension` — extension installée

Le format du manifeste et la liste des permissions seront fixés par l'ADR dédié aux extensions.

| Champ | Type | Obligatoire | Description |
|---|---|---|---|
| `id` | entier | oui | Identifiant interne |
| `extension_id` | texte (255), unique | oui | Identifiant déclaré dans le manifeste |
| `name` | texte (255) | oui | Nom |
| `version` | texte (64) | oui | Version (semver) |
| `author` | texte (255) | non | Auteur |
| `description` | texte | non | Description |
| `kind` | texte (64) | oui | Type d'extension (source de médias, widget…) |
| `granted_permissions` | liste JSON | oui | Permissions acceptées par l'utilisateur à l'installation |
| `install_path` | texte (4096) | oui | Dossier d'installation |
| `enabled` | booléen | oui | Extension active |
| `installed_at` | date | oui | Date d'installation |

## Faire évoluer le schéma

Depuis `app/` :

```bash
# 1. Modifier les modèles dans src/mediacenter/library/models.py
# 2. Générer la migration, puis la relire et l'ajuster
uv run alembic revision --autogenerate -m "describe the change"
# 3. Vérifier : le test test_migrations_match_models échoue si modèles et migrations divergent
uv run pytest tests/library
```

La commande utilise la base par défaut de l'utilisateur. Pour ne pas la toucher, préfixer avec `XDG_DATA_HOME=/tmp/mediamix-dev`. Une seule personne écrit des migrations à la fois, pour éviter deux « têtes » Alembic.
