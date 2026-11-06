# ADR 002 — Choix du moteur de lecture

- **Statut :** Proposé (passe à « Accepté » au merge de la PR, sous réserve du POC de lecture)
- **Date :** 2026-11-06
- **Décideurs :** Léandre Rocher, Guigonon Jean Marc Kottin, Noah Heurteaut
- **Issue liée :** #2
- **POC lié :** #12

## Contexte

Le sujet impose que la lecture passe par une vraie bibliothèque multimédia (libmpv, VLC, GStreamer…). Le lecteur intégré d'un navigateur est interdit, y compris dans une application Electron ou Tauri.

L'[ADR 001](001-stack.md) a retenu Python + Qt 6 (PySide6 / QML). Le moteur doit donc :

1. lire les conteneurs **MP4, MKV et WebM** avec les codecs courants (H.264, H.265, VP9, AV1, AAC, Opus…) ;
2. permettre de **changer de piste audio** en cours de lecture ;
3. afficher des **sous-titres SRT** externes, et si possible les sous-titres intégrés aux MKV ;
4. permettre la **reprise de lecture** : lire la position courante et démarrer à une position donnée ;
5. disposer de **bindings Python** maintenus ;
6. s'**intégrer dans une scène QML**, pour que l'interface 10 pieds (barre de lecture, menus) s'affiche au-dessus de la vidéo ;
7. avoir une **licence** compatible avec la distribution d'une AppImage.

## Options envisagées

### Option A — libmpv

- **Bindings :** `python-mpv` (ctypes, un seul module, maintenu activement).
- **Formats :** s'appuie sur FFmpeg : MP4, MKV et WebM sont lus sans configuration.
- **Pistes audio :** propriété `aid` et liste `track-list`, modifiables à chaud.
- **Sous-titres :** commande `sub-add` pour les SRT externes, rendu par libass ; pistes intégrées via `sid`.
- **Reprise :** lecture de `time-pos`, démarrage avec l'option `start`.
- **Intégration QML :** API de rendu OpenGL (`MpvRenderContext`) dans un `QQuickFramebufferObject` ; repli par embarquement de fenêtre (`wid`).

### Option B — libVLC

- **Bindings :** `python-vlc` (ctypes, maintenu par VideoLAN).
- **Formats :** démultiplexeurs et décodeurs intégrés, plus FFmpeg : MP4, MKV et WebM sont lus sans configuration.
- **Pistes audio :** `audio_get_track_description()` / `audio_set_track()`.
- **Sous-titres :** `add_slave()` pour les SRT externes ; pistes intégrées via `video_set_spu()`.
- **Reprise :** `get_time()` / `set_time()`, ou option `:start-time`.
- **Intégration QML :** en libVLC 3, il n'y a que l'embarquement de fenêtre X11 (`set_xwindow`) ou des callbacks de rendu logiciel (copie de chaque image, coûteuse). Le rendu OpenGL dans une scène arrive avec libVLC 4, dont la disponibilité stable dans les distributions est à vérifier.

### Option C — GStreamer

- **Bindings :** PyGObject (`gi.repository.Gst`), officiel et maintenu.
- **Formats :** dépend des plugins installés. MKV et WebM (VP9) sont dans `gst-plugins-good` ; le H.264 et le H.265 demandent `gst-libav` ou des décodeurs matériels. Il faut embarquer et tester le bon ensemble de plugins dans le paquet.
- **Pistes audio :** propriétés `n-audio` / `current-audio` de `playbin`.
- **Sous-titres :** propriété `suburi` de `playbin` (plugin `subparse`). Le rendu par défaut (`textoverlay`) est plus limité que libass.
- **Reprise :** `query_position()` et `seek_simple()`, à appeler une fois le pipeline préparé (état `PAUSED`), ce qui demande de gérer les messages du bus.
- **Intégration QML :** élément `qml6glsink`. Il doit être compilé contre la même version de Qt que les wheels PySide6, ce qui pose le même problème de packaging que le repli C++ de l'ADR 001.

## Comparaison

Notation de 1 (défavorable) à 5 (favorable). Comme pour l'ADR 001, le total est indicatif : l'intégration QML et les formats sont des critères bloquants, vérifiés par le POC.

| Critère | A. libmpv | B. libVLC | C. GStreamer |
|---|:-:|:-:|:-:|
| Formats MP4 / MKV / WebM | **5** — FFmpeg, rien à configurer | **5** — identique | 3 — dépend des plugins embarqués |
| Pistes audio | **5** — propriété unique, à chaud | **5** — API dédiée | 4 — faisable via `playbin` |
| Sous-titres SRT | **5** — libass, rendu de qualité | **5** — rendu natif complet | 3 — rendu basique par défaut |
| Reprise de lecture | **5** — `time-pos` + `start` | **5** — `get_time` / `set_time` | 3 — seek à synchroniser avec l'état du pipeline |
| Bindings Python | **4** — mature, maintenu par un seul auteur | **4** — officiel, API générée peu pythonique | **4** — officiel, mais API verbeuse |
| Intégration QML | **4** — API de rendu OpenGL documentée, à prototyper depuis Python | 2 — embarquement de fenêtre ou rendu logiciel en libVLC 3 | 3 — `qml6glsink`, mais dépendance à la version de Qt |
| Licence | 3 — GPL par défaut, LGPL si compilé sans les parties GPL | **4** — LGPL pour le cœur | **4** — LGPL |
| Packaging (AppImage) | **4** — une bibliothèque + FFmpeg | 3 — nombreux modules à embarquer | 2 — ensemble de plugins à sélectionner et tester |
| **Total** | **35** | **33** | **26** |

## Licences

| Composant | Licence |
|---|---|
| libmpv | GPLv2+ par défaut ; LGPLv2.1+ si compilé avec `-Dgpl=false` |
| `python-mpv` | GPLv2+ ou LGPLv2.1+, au choix |
| FFmpeg | LGPLv2.1+ ; GPL si compilé avec des composants GPL (x264…) |
| libVLC / `python-vlc` | LGPLv2.1+ (certains modules de VLC sont en GPL) |
| GStreamer / PyGObject | LGPLv2.1+ (les plugins « ugly » peuvent poser des problèmes de brevets) |

Les licences sont à revérifier sur les versions exactes embarquées dans le paquet.

**Conséquence pour le projet.** Avec la libmpv des distributions (compilée en GPL), l'AppImage distribuée doit être sous une licence compatible GPL. Deux possibilités :

- publier le media center sous **GPLv3** (ou GPLv2+), ce qui est la solution la plus simple ;
- compiler libmpv en LGPL dans la CI, si l'équipe veut une licence plus permissive.

La licence du projet doit être choisie avant la première release.

## Décision

Nous retenons l'**option A : libmpv via `python-mpv`**, sous réserve de la validation par le POC de lecture.

**Justification.** libmpv couvre tous les besoins fonctionnels (formats, pistes audio, sous-titres SRT, reprise) avec une API simple basée sur des propriétés, ce qui convient bien à Python. C'est surtout la seule option qui offre une API de rendu OpenGL documentée et stable pour afficher la vidéo dans une scène QML, sous l'interface 10 pieds.

libVLC est équivalent sur les fonctionnalités et sa licence est plus souple, mais en version 3 l'intégration dans QML passe par un embarquement de fenêtre ou un rendu logiciel. Il reste notre repli si l'API de rendu de mpv bloque depuis PySide6. GStreamer demande trop de travail de packaging et de synchronisation pour notre calendrier.

## Validation par le POC

Le choix devient définitif quand le POC (#12) démontre, sous Wayland et X11 :

- [ ] la lecture d'un fichier MP4, d'un MKV et d'un WebM dans une scène QML, avec un élément QML affiché au-dessus de la vidéo ;
- [ ] le changement de piste audio sur un MKV multi-pistes ;
- [ ] l'affichage d'un sous-titre SRT externe ;
- [ ] la reprise à une position enregistrée ;
- [ ] la lecture d'un fichier situé sur un partage SMB (voir les risques de l'ADR 001).

Si l'API de rendu échoue, le POC teste l'embarquement de fenêtre mpv (`wid`), puis libVLC.

## Conséquences

### Positives
- Un seul moteur couvre tous les formats demandés, sans gestion de plugins.
- Rendu des sous-titres de qualité grâce à libass.
- Position de lecture facile à suivre pour la reprise et pour l'API de contrôle (observation de `time-pos`).

### Négatives
- Contrainte de licence GPL, sauf à compiler libmpv nous-mêmes.
- `python-mpv` est maintenu par une seule personne : on isole son usage derrière une interface `Player` pour pouvoir changer de binding ou de moteur.
- La reprise de lecture est gérée par notre base de données, pas par la fonction `watch-later` de mpv, pour rester synchronisée avec la médiathèque.
