# ADR 001 — Choix de la stack technique

- **Statut :** Accepté
- **Date :** 2026-11-06
- **Décideurs :** Léandre Rocher, Noah Heurteaut
- **Issue liée :** #1

## Contexte

Le projet consiste à développer un media center de salon sous Linux, piloté depuis le navigateur d'un smartphone. La stack est libre mais doit être justifiée. Plusieurs exigences du cahier des charges contraignent directement ce choix :

1. **Moteur de lecture.** La lecture passe obligatoirement par une vraie bibliothèque (libmpv, VLC, GStreamer…), jamais par le lecteur intégré d'un navigateur, y compris dans une application Electron ou Tauri.
2. **Interface « 10 pieds ».** Elle doit être lisible à 3 m, navigable uniquement avec les flèches, Entrée et Retour, et garder un focus très visible.
3. **Accessibilité (WCAG 2.2 AA).** L'interface de salon doit fonctionner avec Orca (via AT-SPI) ou intégrer une synthèse vocale, et être inspectable avec Accerciser.
4. **Extensions.** Elles tournent chacune dans un processus séparé, avec des permissions déclarées. Le système est conçu par nous : on ne réutilise pas le mécanisme d'un framework.
5. **API de contrôle.** Un serveur HTTP/WebSocket embarqué sur le réseau local sert aussi la page de la télécommande.
6. **Médiathèque.** Elle s'appuie sur une base locale (entités source, média, film, série, saison, épisode, artiste, album, morceau, extension), un scan incrémental, un cache hors ligne et un stockage sécurisé des identifiants SMB.
7. **Qualité.** Les tests doivent pouvoir mocker les API externes et se lancer en une commande. Un paquet Linux (AppImage, Flatpak ou .deb) est produit automatiquement par la CI.
8. **Calendrier.** Le projet se fait en équipe de deux, sur deux jours par semaine, d'octobre à février. La médiathèque et la lecture doivent être démontrables au Suivi 2, début décembre.

Les compétences de l'équipe sont **Python**, **TypeScript / JavaScript** et **C++**.

## Options envisagées

### Option A — Python + Qt 6 (PySide6 / QML) + libmpv

- **Interface :** Qt Quick (QML), piloté par du Python via PySide6.
- **Lecture :** libmpv via `python-mpv`. Le rendu se fait dans la scène QML avec l'API de rendu OpenGL de mpv, ou par embarquement de fenêtre en solution de repli.
- **Base de données :** SQLite (module standard `sqlite3` ou SQLAlchemy, migrations avec Alembic).
- **API de contrôle :** serveur asynchrone (aiohttp ou FastAPI/uvicorn) intégré à la boucle Qt via `qasync`.

### Option B — C++ + Qt 6 (QML) + libmpv

- **Interface :** Qt Quick (QML) avec un cœur en C++.
- **Lecture :** libmpv avec son API de rendu, intégrée dans un `QQuickFramebufferObject`. Ce schéma est bien documenté par les exemples officiels de mpv.
- **Base de données :** SQLite via Qt SQL.
- **API de contrôle :** Qt HttpServer et Qt WebSockets.

### Option C — Rust + Tauri + libmpv

- **Interface :** HTML/TS dans la webview système (WebKitGTK sous Linux), avec un cœur en Rust.
- **Lecture :** libmpv via des bindings Rust. La vidéo doit être rendue dans une fenêtre native superposée ou embarquée, car la balise `<video>` est interdite.
- **Base de données :** SQLite (`rusqlite` ou `sqlx`).
- **API de contrôle :** axum ou actix-web.

> Electron a été écarté d'emblée. Il pose le même problème d'intégration vidéo que Tauri, avec une empreinte mémoire plus lourde, ce qui pèse pour une machine de salon.

## Comparaison

Notation de 1 (défavorable) à 5 (favorable).

| Critère | A. Python + Qt | B. C++ + Qt | C. Rust + Tauri |
|---|:-:|:-:|:-:|
| Maîtrise de l'équipe | **5** — langage le mieux maîtrisé | 3 — maîtrisé, mais plus lent à écrire et à déboguer | 1 — langage inconnu de l'équipe |
| Intégration du moteur de lecture | 3 — `python-mpv` est mature, mais l'intégration QML demande un prototype | **5** — schéma officiel mpv + QML | 2 — superposer de la vidéo native à une webview est fragile |
| Accessibilité (Orca / AT-SPI) | **4** — pont AT-SPI natif de Qt, propriétés `Accessible` en QML | **4** — identique | **4** — WebKitGTK expose bien le HTML sémantique à Orca |
| Interface 10 pieds / navigation clavier | **5** — gestion du focus fine en QML (`KeyNavigation`, `FocusScope`) | **5** — identique | 4 — faisable en HTML, à coder à la main |
| Packaging Linux | 3 — AppImage via PyInstaller ou Flatpak : faisable, mais paquet volumineux | **4** — linuxdeploy + plugin Qt pour l'AppImage | **4** — le bundler Tauri produit .deb et AppImage |
| Tests et mocks | **5** — pytest, pytest-qt, aioresponses / unittest.mock | 3 — Qt Test / GoogleTest, mocks plus verbeux | 4 — `cargo test`, bons outils |
| Extensions en processus séparé | **5** — `subprocess` + JSON-RPC sur stdio, extensions en Python faciles à écrire pour un tiers | 3 — faisable, mais le guide développeur imposerait du C++ ou un second langage | 3 — faisable, extensions dans un autre langage |
| Serveur HTTP/WebSocket | **5** — aiohttp / FastAPI, très simple | 3 — Qt HttpServer, plus bas niveau | 4 — axum, solide |
| Vitesse de développement (calendrier serré) | **5** | 2 | 1 |
| **Total** | **40** | **32** | **27** |

> Le total n'est pas pondéré et reste indicatif. Deux critères sont corrélés (« Maîtrise de l'équipe » et « Vitesse de développement »), ce qui accentue l'écart en faveur de A. À l'inverse, l'intégration du moteur de lecture est la contrainte la plus dure du cahier des charges, et c'est le point faible de l'option A : la décision est donc conditionnée au prototype décrit dans « Risques et mesures ».

## Décision

Nous retenons l'**option A : Python + Qt 6 (PySide6 / QML) + libmpv**.

| Brique | Choix |
|---|---|
| Langage du media center | Python 3.12+ |
| Interface de salon | Qt 6 Quick (QML) via PySide6 |
| Moteur de lecture | libmpv via `python-mpv` |
| Base de données | SQLite (migrations Alembic) |
| API de contrôle | aiohttp (HTTP + WebSocket) intégré à la boucle Qt via `qasync` |
| Télécommande | Page web en TypeScript, buildée avec Vite et servie par le media center |
| Extensions | Processus séparés, protocole JSON-RPC sur stdio, SDK Python |
| Identifiants SMB | Trousseau système (Secret Service / libsecret) via `keyring` |
| Accès SMB | `smbprotocol` / `smbclient` (Python), serveur Samba sous Docker pour la démo |
| Tests | pytest, pytest-qt, aioresponses (mocks HTTP du client aiohttp), Vitest pour la télécommande |
| Qualité | Ruff (lint + format), mypy, pre-commit ; ESLint + Prettier côté télécommande |
| Dépendances | uv (`uv.lock`) ; pnpm (`pnpm-lock.yaml`) pour la télécommande |
| Packaging | AppImage produite par GitHub Actions |

**Justification.** Python est le langage que l'équipe maîtrise le mieux, ce qui est décisif avec deux jours par semaine et une médiathèque à démontrer dès décembre. Avec Qt/QML, on obtient une vraie interface native, adaptée à la navigation clavier et exposée à Orca par AT-SPI, sans passer par une webview. On écarte aussi le risque principal de Tauri : intégrer de la vidéo native à une page web. Enfin, les extensions écrites en Python abaissent la barrière pour un développeur tiers, ce que le guide d'extensions doit faciliter.

L'option B offre la meilleure intégration de libmpv, mais elle coûte trop cher en temps de développement pour notre calendrier. Elle reste notre solution de repli si l'option A bloque sur la lecture (voir Risques).

## Conséquences

### Positives
- Développement rapide de la médiathèque (scan, reconnaissance des noms par expressions régulières, enrichissement), qui est le cœur du cahier des charges.
- Un seul langage pour le cœur, les extensions et la majorité des tests.
- Accessibilité native : rôles et libellés via `Accessible.role` / `Accessible.name` en QML, vérifiables avec Accerciser.
- La télécommande en TypeScript utilise les compétences web de l'équipe et reste un projet séparé, testé indépendamment.

### Négatives
- **Paquet plus volumineux**, puisque l'AppImage embarque un interpréteur Python, Qt, ainsi que `libmpv` et ses dépendances (ffmpeg…), dont les licences LGPL/GPL doivent être respectées. C'est acceptable pour un media center. Un Flatpak basé sur `io.qt.PySide.BaseApp` reste une alternative si l'AppImage pose problème.
- **Permissions des extensions non garanties par le langage.** Un processus Python peut accéder librement au disque et au réseau : les permissions déclarées ne s'appliquent qu'aux appels passant par notre API, sauf à ajouter un sandboxing au niveau de l'OS (bubblewrap, Landlock, seccomp). Le principe est posé dans l'ADR 003, le niveau de garantie sera fixé dans l'ADR 004.
- **Performances du scan** inférieures au C++. Elles restent largement suffisantes pour 1 000 fichiers et seront mesurées comme l'exige le cahier des charges. Les opérations lourdes (sondage des fichiers, hash) sont confiées à des threads ou des processus.
- Deux écosystèmes à outiller en CI (Python et Node).

### Risques et mesures
| Risque | Mesure |
|---|---|
| Intégration du rendu libmpv dans QML depuis Python | Prototype (spike) pendant la première semaine. Sous Qt 6, `QQuickFramebufferObject` exige le backend OpenGL : le forcer avec `QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.OpenGL)` dès le prototype. Repli 1 : embarquer la fenêtre mpv (`wid`) dans un `QWindow` (X11 / XWayland uniquement, ne fonctionne pas en Wayland natif). Repli 2 : passer le composant lecteur en C++ (plugin QML), le reste restant en Python. Ce repli a un coût : le plugin doit être compilé contre la même version de Qt que les wheels PySide6, ce qui complique le build et l'AppImage. |
| Lecture par mpv des fichiers situés sur un partage SMB | Les versions récentes de mpv ne lisent plus `smb://` en natif (à vérifier sur la version retenue). Valider pendant le prototype l'une des solutions : protocole de flux Python enregistré dans `python-mpv` (lecture via `smbprotocol`), relais HTTP local, ou montage du partage (gvfs / cifs). |
| Rendu vidéo sous Wayland | Tester sous Wayland et X11. Forcer XWayland dans l'AppImage si nécessaire. |
| Support d'Orca sur des composants QML personnalisés | Vérifier tôt avec Orca et Accerciser un écran type (liste, focus, lecteur). Repli : synthèse vocale intégrée. |
| Cohabitation entre la boucle asyncio et la boucle Qt | Utiliser `qasync`, couvert par des tests de l'API de contrôle. Alternative : faire tourner aiohttp dans un thread dédié avec sa propre boucle, pour qu'un blocage du serveur ne fige pas l'interface. |
| Taille et compatibilité de l'AppImage | Build sur une image de base ancienne en CI, puis test de lancement sur une distribution propre. |

### Suivi
- ADR 002 : choix du moteur de lecture (comparaison détaillée libmpv / libVLC / GStreamer, licences).
- ADR 003 : architecture générale (composants, API de contrôle, principe d'isolation des extensions).
- ADR 004 : protocole et format des extensions (manifeste, permissions, cycle de vie).
- ADR 005 : format du thème.
- Le README renvoie vers les ADR dans sa section « Documentation ».
