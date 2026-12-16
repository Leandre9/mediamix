# Paquet Linux (AppImage)

MediaMix est distribué sous forme d'**AppImage** x86_64 : un seul fichier exécutable, qui se lance sans installation ni droits administrateur.

## Contenu

| Élément | Origine |
|---|---|
| Python 3.12 | interpréteur relocalisable installé par uv (python-build-standalone) |
| `mediacenter` et ses dépendances (PySide6, SQLAlchemy, Alembic, python-mpv…) | versions figées par `app/uv.lock` |
| libmpv et les bibliothèques dont elle dépend (FFmpeg, libass…) | paquets de la machine de build (`libmpv2`) |
| Licences | `usr/share/licenses/` dans l'AppImage, et dossiers `*.dist-info` des paquets Python |

Les bibliothèques de base du système ne sont **pas** embarquées : glibc, OpenGL / EGL, X11, Wayland, xkbcommon, fontconfig, freetype, D-Bus, GLib, ALSA. Elles sont présentes sur toute distribution de bureau, et les embarquer casserait les pilotes graphiques de la machine. La liste exacte est dans `scripts/build-appimage.sh` (variable `EXCLUDED`).

PySide6 est allégé des modules que MediaMix n'utilise pas (Qt WebEngine, Designer, exemples).

## Construire l'AppImage

Prérequis : uv, `libmpv2` (Debian / Ubuntu), `curl`.

```bash
scripts/build-appimage.sh
```

Le fichier produit est `build/appimage/MediaMix-<version>-x86_64.AppImage`. Au premier lancement, le script télécharge `appimagetool` (releases officielles d'AppImage) dans `~/.cache/mediamix/`. On peut aussi lui donner un outil déjà présent avec `APPIMAGETOOL=/chemin/appimagetool`.

## Lancer l'AppImage

```bash
chmod +x MediaMix-*-x86_64.AppImage
./MediaMix-*-x86_64.AppImage
./MediaMix-*-x86_64.AppImage --play film.mkv
```

Sans FUSE (certains conteneurs), ajouter `--appimage-extract-and-run`.

Le lanceur (`packaging/appimage/AppRun`) ajoute `usr/lib` au chemin des bibliothèques et indique à l'application où trouver la libmpv embarquée (`MEDIAMIX_LIBMPV`) : `python-mpv` ne cherche sinon que dans les bibliothèques du système.

## Intégration continue

Le workflow `.github/workflows/appimage.yml` construit l'AppImage à chaque push sur `main`, donc à chaque merge de PR, et la publie comme artefact du run (`MediaMix-AppImage`, gardé 30 jours). On la télécharge depuis l'onglet **Actions** du dépôt, sur le run concerné.

## Limites connues

- x86_64 seulement.
- La machine qui lance l'AppImage doit avoir une glibc au moins aussi récente que celle de la machine de build (Ubuntu 24.04 : glibc 2.39).
- Le décodage matériel dépend des pilotes VA-API / VDPAU de la machine.
