# Médiathèque de démonstration

`scripts/demo_library.py` télécharge une médiathèque libre de droits, toujours la même, pour la démo et les essais à la main. Elle compte 6 films, une série de 3 épisodes et 23 morceaux, environ 750 Mo en tout.

## Utilisation

Le plus simple, depuis la racine du dépôt :

```bash
make demo-download   # télécharge la médiathèque dans media/demo (une seule fois)
make demo            # lance MediaMix avec les dossiers de media/demo comme sources, et scanne
```

`make demo` revient à `cd app && uv run mediacenter --demo ../media/demo`. L'option `--demo DOSSIER` ajoute les sous-dossiers `Films` (films), `Series` (séries) et `Musique` (musique) qui existent, puis lance le scan.

Le script s'utilise aussi directement :

```bash
python3 scripts/demo_library.py --dry-run        # liste les médias et la taille, sans télécharger
python3 scripts/demo_library.py                  # tout télécharger dans media/demo
python3 scripts/demo_library.py --only series    # une seule catégorie : films, series, music
```

Le script n'utilise que la bibliothèque standard de Python. Un fichier déjà présent n'est pas téléchargé une deuxième fois. Un téléchargement interrompu (fichier `.part`) reprend de zéro au lancement suivant. Si des téléchargements échouent, le script continue, les liste à la fin et rend le code 1.

Sans `make`, on déclare les trois dossiers et on lance le scan avec `cd app && uv run mediacenter --demo ../media/demo`.

Les médias restent hors de Git : le dossier `media/` est ignoré par `.gitignore`.

## Contenu

| Catégorie | Œuvres | Source |
|---|---|---|
| Films | Big Buck Bunny, Sintel, Elephants Dream, Tears of Steel, Cosmos Laundromat, Spring (Blender Foundation) | Wikimedia Commons (version 480p), download.blender.org |
| Série | Caminandes, épisodes 1 à 3 (Blender Foundation) | Wikimedia Commons |
| Musique | Bandes originales d'Elephants Dream (Jan Morgenstern) et de Tears of Steel (Joram Letwory) ; Dvořák, Albinoni, Mendelssohn (enregistrements Musopen et European Archive) | download.blender.org, Wikimedia Commons |

Les noms de fichiers sont choisis exprès pour montrer la [reconnaissance des noms](mediatheque.md#reconnaissance-des-noms-de-fichiers) : points (`Big.Buck.Bunny.2008.480p.WEBRip.VP9.webm`), tirets bas (`Tears_of_Steel-2012-480p.webm`), parenthèses (`sintel (2010).webm`), groupe et année entre crochets (`[Blender] Cosmos Laundromat - First Cycle [2015] MULTI.webm`), majuscules (`SPRING.2019.480p.webm`), film sans année (`Elephants Dream.mov`), séries en `S01E01`, `1x02` et fichier numéroté dans `Season 1/`. Les tests de `app/tests/scripts/test_demo_library.py` vérifient que chaque nom est bien reconnu.

## Licences

Tous les médias sont sous licence Creative Commons (CC BY 2.5, CC BY 3.0, CC BY-SA 3.0, CC BY-ND 3.0, CC BY 4.0, CC0) ou dans le domaine public. Ils sont utilisés sans modification. Pour chaque fichier, le script écrit à côté un `<fichier>.license.txt` avec le titre, l'auteur, la licence, l'adresse source et la mention d'attribution. Il écrit aussi un récapitulatif `media/demo/ATTRIBUTIONS.md`.

La liste des médias est en tête du script (`FILMS`, `SERIES`, `MUSIC`) : pour ajouter un média, on ajoute une entrée `DemoMedia` avec sa licence vérifiée.
