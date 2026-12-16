# Médiathèque

Cette page décrit comment le media center construit et tient à jour la médiathèque : scan des sources, reconnaissance des fichiers, enrichissement et cache. Les tables utilisées sont décrites dans le [modèle de données](modele-donnees.md).

| Étape | État | Code |
|---|---|---|
| [Scan des sources](#scan-des-sources) | Scan initial disponible (sources locales) ; scan incrémental à venir (#35) | `app/src/mediacenter/library/scanner.py` |
| [Reconnaissance des noms de fichiers](#reconnaissance-des-noms-de-fichiers) | Films et séries, à chaque scan | `app/src/mediacenter/library/recognition.py`, `identify.py` |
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
| `identified` | médias ajoutés dont le film ou l'épisode a été reconnu |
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

## Reconnaissance des noms de fichiers

À la fin de chaque scan, dans la même transaction, chaque média vidéo ajouté est reconnu d'après son **chemin relatif** : la reconnaissance ne lit ni le fichier ni le réseau. Le type de contenu de la source décide de ce qui est créé :

| Source | Résultat |
|---|---|
| Films | une ligne `movie` (titre, année si trouvée) |
| Séries | une ligne `episode`, rattachée à sa `season` et à sa `series` (créées au besoin, titre de série comparé sans tenir compte de la casse) |
| Musique | rien : les tags audio seront lus par #38 |

Un média déjà reconnu n'est jamais retraité. Le résultat est une estimation, que l'enrichissement (TMDB, #39) confirmera.

### Règles

1. **Épisode marqué.** `S01E02`, `s01e02`, `S1 E3` ou `1x02` dans le nom. Pour `S01E01E02` ou `S01E01-E02`, seul le premier épisode est gardé. La série est le texte avant le marqueur ; s'il est vide, c'est le dossier parent le plus proche qui n'est pas un dossier de saison. Le texte après le marqueur devient le titre de l'épisode.
2. **Dossier de saison.** Un fichier dont le nom commence par un numéro (`03.mkv`, `E03`, `Episode 3`, `03 - Titre`) dans un dossier `Saison 1`, `Season 01`, `S01` est l'épisode 3 de cette saison.
3. **Film.** L'année est la dernière année plausible (1900 à 2099), nue, entre parenthèses ou entre crochets, placée avant les tags de release et pas en tête du nom. Le titre est le texte qui la précède.
4. **Nettoyage.** Les séparateurs `.` et `_` deviennent des espaces (et `-` quand le nom n'a pas d'autre séparateur). Tout ce qui suit le premier tag de release est retiré : résolution (`1080p`, `4K`, `HDR`), codec (`x264`, `HEVC`), source (`BluRay`, `WEB-DL`, `WEBRip`, `DVDRip`), audio (`AAC`, `DTS`, `5.1`), langue (`MULTI`, `VOSTFR`, `FRENCH`), édition (`EXTENDED`, `REMASTERED`). Les groupes entre crochets ou accolades (`[YTS]`) sont retirés.
5. **Casse.** Un titre tout en minuscules ou tout en majuscules est mis en casse de titre (petits mots en minuscules, élision française : « d'Amélie ») ; une casse mixte (`iCarly`) est gardée.

| Nom de fichier | Résultat |
|---|---|
| `Big.Buck.Bunny.2008.1080p.mkv` | film « Big Buck Bunny », 2008 |
| `sintel (2010).mp4` | film « Sintel », 2010 |
| `2001.A.Space.Odyssey.1968.mkv` | film « 2001 A Space Odyssey », 1968 |
| `Elephants Dream.mkv` | film « Elephants Dream », sans année |
| `show name 1x02.mp4` | « Show Name », saison 1, épisode 2 |
| `Show Name/Season 1/03 - Le Titre.mkv` | « Show Name », saison 1, épisode 3, « Le Titre » |

Les cas sont testés dans `app/tests/library/test_recognition.py` ; l'enregistrement en base dans `test_identify.py`.

### Lancer un scan

En attendant l'écran de gestion des sources, on prépare la médiathèque au démarrage :

```bash
uv run mediacenter --add-movies ~/Vidéos/Films --add-shows ~/Vidéos/Séries --scan
```

Les options `--add-movies`, `--add-shows` et `--add-music` sont répétables ; une source déjà connue est ignorée. `--scan` seul rescanne toutes les sources actives. Le scan tourne en arrière-plan, et l'écran « Films » se recharge à la fin.
