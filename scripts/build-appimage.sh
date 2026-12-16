#!/usr/bin/env bash
# Construit l'AppImage de MediaMix (x86_64).
#
# L'AppImage embarque un Python relocalisable (installé par uv), le paquet mediacenter et
# ses dépendances (dont PySide6), libmpv et les bibliothèques dont elle dépend, ainsi que
# les licences de tout ce qui est embarqué. Les bibliothèques de base du système (glibc,
# OpenGL, X11, Wayland, fontconfig…) ne sont pas embarquées : elles viennent de la machine
# qui lance l'AppImage.
#
# Prérequis : uv, libmpv (paquet libmpv2 sous Debian / Ubuntu), dpkg pour les licences.
# Usage : scripts/build-appimage.sh   →   build/appimage/MediaMix-<version>-x86_64.AppImage
#
# Variables facultatives :
#   APPIMAGETOOL  chemin d'un appimagetool déjà téléchargé
#   LIBMPV        chemin de libmpv.so.2 à embarquer (par défaut, celle du système)
#   PY_VERSION    version de Python à embarquer (par défaut 3.12)

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD="$ROOT/build/appimage"
APPDIR="$BUILD/AppDir"
PY_VERSION="${PY_VERSION:-3.12}"
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/mediamix"
APPIMAGETOOL_URL="https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage"

# Bibliothèques fournies par le système hôte, jamais embarquées (d'après l'excludelist
# d'AppImage) : les embarquer casse les pilotes graphiques ou la glibc de l'hôte.
EXCLUDED='^(ld-linux|libc|libm|libdl|libpthread|librt|libresolv|libutil|libgcc_s|libstdc\+\+|libGL|libGLX|libGLdispatch|libEGL|libGLESv2|libOpenGL|libgbm|libdrm|libX11|libX11-xcb|libxcb|libXau|libXdmcp|libxkbcommon|libwayland-[a-z]+|libasound|libfontconfig|libfreetype|libharfbuzz|libexpat|libz|libglib-2\.0|libgobject-2\.0|libgio-2\.0|libgmodule-2\.0|libdbus-1|libudev|libsystemd|libcom_err|libgpg-error)\.so'

log() { printf '\033[1m==> %s\033[0m\n' "$*"; }

version="$(sed -n 's/^version = "\(.*\)"$/\1/p;T;q' "$ROOT/app/pyproject.toml")"
output="$BUILD/MediaMix-$version-x86_64.AppImage"

rm -rf "$APPDIR" "$BUILD/dist"
mkdir -p "$APPDIR/usr/lib" "$APPDIR/usr/share/licenses" "$CACHE"

log "Python $PY_VERSION relocalisable"
uv python install "$PY_VERSION"
python_bin="$(uv python find --managed-python "$PY_VERSION")"
python_home="$(dirname "$(dirname "$(readlink -f "$python_bin")")")"
cp -a "$python_home" "$APPDIR/usr/python"
python="$APPDIR/usr/python/bin/python3"
rm -f "$APPDIR/usr/python/lib/python$PY_VERSION/EXTERNALLY-MANAGED"

log "Paquet mediacenter et dépendances"
(
  cd "$ROOT/app"
  uv build --wheel --out-dir "$BUILD/dist"
  uv export --frozen --no-dev --no-hashes --no-emit-project --output-file "$BUILD/dist/requirements.txt"
)
uv pip install --python "$python" --no-cache --compile-bytecode \
  -r "$BUILD/dist/requirements.txt" "$BUILD"/dist/mediacenter-*.whl

log "Allègement de PySide6 (modules inutilisés)"
site="$APPDIR/usr/python/lib/python$PY_VERSION/site-packages"
pyside="$site/PySide6"
rm -rf "$pyside"/Qt/lib/libQt6WebEngine* "$pyside"/Qt/resources/qtwebengine* \
  "$pyside"/Qt/translations/qtwebengine* "$pyside"/Qt/libexec/QtWebEngineProcess \
  "$pyside"/QtWebEngine*.so "$pyside"/QtWebEngine*.pyi \
  "$pyside"/{designer,assistant,linguist,lupdate,lrelease,qmlls,qmllint,qmlformat} \
  "$pyside"/Qt/libexec/{designer,assistant,linguist} \
  "$pyside"/{examples,glue,include,typesystems,doc} 2>/dev/null || true
rm -rf "$APPDIR"/usr/python/{include,share} "$APPDIR"/usr/python/lib/python"$PY_VERSION"/{test,idlelib,tkinter,turtledemo}

log "libmpv et ses bibliothèques"
libmpv="${LIBMPV:-$(ldconfig -p | awk '/libmpv\.so\.2 .*x86-64/ && !found { print $NF; found = 1 }')}"
if [[ -z "$libmpv" || ! -e "$libmpv" ]]; then
  echo "libmpv.so.2 introuvable : installez libmpv2 (ou définissez LIBMPV)." >&2
  exit 1
fi
bundled=("$libmpv")
while read -r lib; do
  name="$(basename "$lib")"
  if ! grep -Eq "$EXCLUDED" <<<"$name"; then
    bundled+=("$lib")
  fi
done < <(ldd "$libmpv" | awk '/=> \// { print $3 }')
for lib in "${bundled[@]}"; do
  cp -L "$lib" "$APPDIR/usr/lib/$(basename "$lib")"
done

log "Licences"
cp "$ROOT/LICENSE" "$APPDIR/usr/share/licenses/MediaMix-LICENSE"
cp "$APPDIR"/usr/python/lib/python"$PY_VERSION"/LICENSE.txt "$APPDIR/usr/share/licenses/Python-LICENSE.txt"
# Les paquets Python gardent leur licence dans leur dossier *.dist-info.
if command -v dpkg >/dev/null; then
  for lib in "${bundled[@]}"; do
    package="$(dpkg -S "$(readlink -f "$lib")" 2>/dev/null | sed -n '1s/:.*//p')" || true
    if [[ -n "$package" && -f "/usr/share/doc/$package/copyright" ]]; then
      mkdir -p "$APPDIR/usr/share/licenses/$package"
      cp "/usr/share/doc/$package/copyright" "$APPDIR/usr/share/licenses/$package/copyright"
    fi
  done
else
  echo "dpkg absent : licences des bibliothèques système non copiées." >&2
fi

log "Lanceur, entrée de bureau et icône"
cp "$ROOT/packaging/appimage/AppRun" "$APPDIR/AppRun"
chmod +x "$APPDIR/AppRun"
cp "$ROOT/packaging/appimage/mediamix.desktop" "$APPDIR/mediamix.desktop"
cp "$ROOT/packaging/appimage/mediamix.svg" "$APPDIR/mediamix.svg"
ln -sf mediamix.svg "$APPDIR/.DirIcon"

log "Vérification de l'AppDir"
LD_LIBRARY_PATH="$APPDIR/usr/lib" MEDIAMIX_LIBMPV="$APPDIR/usr/lib/libmpv.so.2" \
  "$python" -I -c "import mediacenter, PySide6, sqlalchemy, alembic; from mediacenter.player.mpv_player import import_mpv; import_mpv()"

log "Construction de l'AppImage"
appimagetool="${APPIMAGETOOL:-$CACHE/appimagetool-x86_64.AppImage}"
if [[ ! -x "$appimagetool" ]]; then
  curl -fsSL -o "$appimagetool" "$APPIMAGETOOL_URL"
  chmod +x "$appimagetool"
fi
# Sans FUSE (conteneurs, CI) : l'outil s'extrait et s'exécute directement.
APPIMAGE_EXTRACT_AND_RUN=1 ARCH=x86_64 "$appimagetool" --no-appstream "$APPDIR" "$output"

log "AppImage prête : $output ($(du -h "$output" | cut -f1))"
