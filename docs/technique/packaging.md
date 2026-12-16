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

### Machine cible

L'AppImage a besoin des bibliothèques de base d'un bureau Linux, présentes sur toute installation graphique : OpenGL / EGL et GBM (`libgl1`, `libegl1`, `libgbm1`), X11 et Wayland, xkbcommon, fontconfig, freetype, harfbuzz, D-Bus, GLib, ALSA (`libasound2`) et udev. Une image de conteneur minimale ne les a pas : il faut alors les installer avant, comme dans le test ci-dessous.

Test sur une distribution propre (conteneur `ubuntu:24.04` neuf, avec seulement ces bibliothèques de base) : aucune bibliothèque manquante pour libmpv, lecture d'une vidéo par la libmpv embarquée, et l'application démarre avec `--play` (rendu hors écran).

```bash
docker run --rm -v "$PWD/build/appimage/MediaMix-0.1.0-x86_64.AppImage:/MediaMix.AppImage:ro" \
    -e QT_QPA_PLATFORM=offscreen -e APPIMAGE_EXTRACT_AND_RUN=1 ubuntu:24.04 bash -c '
  apt-get update && apt-get install -y libgl1 libegl1 libgbm1 libdrm2 libxkbcommon0 libfontconfig1 \
    libfreetype6 libharfbuzz0b libdbus-1-3 libglib2.0-0t64 libasound2t64 libwayland-client0 \
    libwayland-cursor0 libwayland-egl1 libx11-6 libx11-xcb1 libxcb1 libudev1
  cp /MediaMix.AppImage /tmp && timeout 10 /tmp/MediaMix.AppImage'
```

## Intégration continue

Le workflow `.github/workflows/appimage.yml` construit l'AppImage à chaque push sur `main`, donc à chaque merge de PR, et la publie comme artefact du run (`MediaMix-AppImage`, gardé 30 jours). On la télécharge depuis l'onglet **Actions** du dépôt, sur le run concerné.

## Limites connues

- x86_64 seulement.
- La machine qui lance l'AppImage doit avoir une glibc au moins aussi récente que celle de la machine de build (Ubuntu 24.04 : glibc 2.39).
- Le décodage matériel dépend des pilotes VA-API / VDPAU de la machine.
