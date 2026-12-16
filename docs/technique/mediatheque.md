# Médiathèque

Cette page décrit comment le media center construit et tient à jour la médiathèque : scan des sources, reconnaissance des fichiers, enrichissement et cache. Les tables utilisées sont décrites dans le [modèle de données](modele-donnees.md).

| Étape | État | Code |
|---|---|---|
| [Scan des sources](#scan-des-sources) | Scan initial disponible (sources locales) ; scan incrémental à venir (#35) | `app/src/mediacenter/library/scanner.py` |
| Reconnaissance des noms de fichiers | À venir (#36) | — |
| Enrichissement et cache | À venir (#39, #41) | — |

## Scan des sources

Le scan parcourt le dossier d'une source et enregistre en base chaque fichier de média qu'il trouve. Un fichier déjà connu n'est pas modifié. La détection des fichiers modifiés, renommés ou supprimés fait l'objet du scan incrémental (#35).

### Fichiers pris en compte

Le type de contenu de la source détermine les fichiers retenus. La casse de l'extension est ignorée (`Film.MKV` est retenu).

| Type de source | Type de média | Extensions |
|---|---|---|
| Films, séries | vidéo | `.mkv` `.mp4` `.m4v` `.webm` `.avi` `.mov` `.ts` |
| Musique | audio | `.mp3` `.flac` `.ogg` `.oga` `.opus` `.m4a` `.wav` |

Sont ignorés :

- les fichiers et dossiers cachés (nom commençant par `.`), par exemple `.Trash-1000/` ;
- les liens symboliques vers des dossiers, qui pourraient faire boucler le parcours ;
- les fichiers illisibles ou supprimés pendant le scan (un avertissement est journalisé).

Pour chaque fichier, la base enregistre son chemin **relatif à la racine de la source** (séparateur `/`), sa taille et sa date de modification en nanosecondes (`mtime_ns`). La taille et la date serviront au scan incrémental pour repérer les fichiers modifiés.

### Algorithme

```mermaid
flowchart TD
    Start([Scan d'une source]) --> Reach{Dossier de la source<br/>accessible ?}
    Reach -- non --> Fail[SourceUnavailableError<br/>la base n'est pas modifiée]
    Reach -- oui --> Walk[Parcours récursif du dossier<br/>chemin, taille, mtime_ns]
    Walk --> Known{Chemin déjà<br/>connu en base ?}
    Known -- non --> Added[Nouveau média : added]
    Known -- oui --> Unchanged[Laissé tel quel : unchanged]
    Added --> Save[Mise à jour de last_scan_at,<br/>validation de la transaction]
    Unchanged --> Save
```

1. **Accessibilité.** Si le dossier de la source n'existe plus ou ne peut pas être lu (disque débranché, partage absent), le scan s'arrête avec une `SourceUnavailableError` au message lisible, **sans rien modifier** : la médiathèque reste consultable.
2. **Parcours.** Le dossier est parcouru récursivement avec `os.scandir`. Un sous-dossier illisible est noté dans le rapport, et le parcours continue.
3. **Enregistrement.** Chaque fichier dont le chemin n'est pas encore connu pour cette source devient un média (`status = present`).
4. **Fin.** `source.last_scan_at` est mis à jour et la transaction est validée en une fois : un scan interrompu par une erreur ne laisse pas la base à moitié à jour.

### Rapport de scan

`scan_source` renvoie un `ScanReport` :

| Champ | Contenu |
|---|---|
| `added` | identifiants des médias ajoutés |
| `unchanged` | nombre de fichiers déjà connus |
| `unreadable_dirs` | sous-dossiers illisibles |
| `duration_s` | durée du scan en secondes |
| `to_process` | médias à envoyer à la reconnaissance et à l'enrichissement (ici, `added`) |

### Exécution et progression

Le scan touche le disque et la base : il ne tourne jamais sur le thread principal (règle de l'[ADR 003](../adr/003-architecture.md)). On le lance par le service :

```python
library = LibraryService(session_factory, bus)

report = await library.scan_source(source_id)  # une source
summary = await library.scan_all()             # toutes les sources actives
```

- Le scan s'exécute dans un thread de travail (`asyncio.to_thread`), avec sa propre session et sa propre transaction.
- Les scans passent l'un après l'autre : deux scans ne modifient jamais la même source en même temps.
- `scan_all` scanne chaque source dans une transaction séparée. Une source inaccessible est ajoutée à `summary.errors`, et les autres sont scannées normalement.

Le service publie l'avancement sur le **bus d'événements** (`mediacenter/events.py`). L'interface et l'API de contrôle s'y abonnent pour afficher la progression :

| Événement | Quand | Contenu |
|---|---|---|
| `ScanStarted` | début du scan d'une source | `source_id` |
| `ScanProgress` | tous les 50 fichiers trouvés, puis à la fin du parcours | `source_id`, `files_found` |
| `ScanFinished` | scan réussi | `report` (`ScanReport`) |
| `ScanFailed` | source introuvable ou inaccessible | `source_id`, `message` lisible par l'utilisateur |

```python
bus.subscribe(ScanProgress, lambda e: print(f"{e.files_found} fichiers trouvés"))
```

La progression est émise depuis le thread du scan, puis renvoyée sur la boucle principale (`loop.call_soon_threadsafe`) : les abonnés sont toujours appelés sur le thread principal et peuvent toucher à l'interface. Un abonné qui lève une exception est journalisé sans empêcher les autres de recevoir l'événement.

### Erreurs

| Erreur | Cause | Effet sur la base |
|---|---|---|
| `SourceNotFoundError` | aucune source avec cet identifiant | aucun |
| `SourceUnavailableError` | dossier de la source absent ou illisible | aucun : les médias connus restent consultables |
| `UnsupportedSourceKindError` | source SMB (scan prévu avec la prise en charge des partages) | aucun |

Toutes héritent de `LibraryError` : l'interface et l'API peuvent les attraper ensemble et afficher le message tel quel.

### Limites connues

- Les fichiers modifiés, renommés ou supprimés ne sont pas encore détectés : ce sera le rôle du scan incrémental (#35).
- Seules les sources locales sont scannées. Les partages SMB seront pris en charge par une issue dédiée.
- Le scan est lancé à la demande, il n'y a pas encore de surveillance automatique des dossiers.

### Performances

Mesure sur un disque SSD local, 1 000 fichiers vidéo répartis dans 20 dossiers, base SQLite neuve : le scan initial (1 000 ajouts) prend environ 80 ms. La mesure sera automatisée par l'issue #48.

### Tests

Les tests sont dans `app/tests/library/test_scanner.py` et `app/tests/library/test_library_service.py`. Ils couvrent le parcours (récursivité, extensions, fichiers cachés, liens symboliques, sous-dossier illisible, progression), le scan initial des sources de films et de musique, la source inaccessible et la publication des événements. Ils tournent sur des dossiers temporaires, sans réseau :

```bash
make test-app
```
