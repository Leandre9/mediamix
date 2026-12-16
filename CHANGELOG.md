# Changelog

Toutes les modifications notables de ce projet sont documentées dans ce fichier.

Le format suit [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/), et le projet suit le [versionnage sémantique](https://semver.org/lang/fr/).

## [Unreleased]

### Changed
- CI runs on GitHub-hosted runners (ubuntu-latest).

## [0.2.0] - 2026-12-16

### Added
- Base SQLite de la médiathèque (SQLAlchemy, migrations Alembic appliquées au démarrage) et documentation du modèle de données
- ADR 005 (accès aux données de la médiathèque)
- Interface de lecture `Player`, implémentation libmpv (`MpvPlayer`) et affichage de la vidéo dans la scène QML (`MpvVideoItem`)
- Écran de lecture vidéo plein écran, avec bandeau de contrôle pilotable au clavier (`--play FICHIER` pour l'ouvrir directement)
- Écran « Films » : grille des films de la médiathèque, pilotable au clavier, qui lance la lecture
- AppImage x86_64 construite par la CI à chaque merge sur `main` (Python, PySide6 et libmpv embarqués, avec leurs licences) et script `scripts/build-appimage.sh`
- Scan des sources locales : les fichiers vidéo et audio sont parcourus récursivement et enregistrés avec leur chemin, leur taille et leur date de modification ; une source inaccessible garde ses médias
- Bus d'événements, avec la progression du scan (`ScanStarted`, `ScanProgress`, `ScanFinished`, `ScanFailed`)
- Documentation technique de la médiathèque (scan des sources)
- Reprise de lecture : la position est sauvegardée toutes les 10 s, à l'arrêt et en fin de média ; un film entamé affiche « Reprendre à … » et repart à cette position ; un média lu au-delà de 90 % est marqué « vu »
- Reconnaissance des noms de fichiers vidéo (titre, année, saison, épisode, tags de release retirés) : le scan crée les films et les épisodes ; options `--add-movies`, `--add-shows`, `--add-music` et `--scan` au démarrage
- Médiathèque de démonstration libre de droits (`scripts/demo_library.py`) : 6 films, une série de 3 épisodes et 23 morceaux, avec la licence de chaque média
- Commandes `make demo-download`, `make demo` et `make appimage`, et option `--demo DOSSIER` de `mediacenter`
- Choix de la piste audio et des sous-titres pendant la lecture (menu au clavier), sous-titres intégrés aux MKV et fichiers `.srt` voisins de la vidéo chargés automatiquement

### Removed
- Fichiers du modèle Vite dans `remote/` et dossiers vides `tests/` et `docs/.gitkeep` à la racine

## [0.1.0] - 2026-11-27

### Added
- Structure du dépôt et gestionnaires de dépendances (uv, pnpm)
- README, guide de contribution
- ADR 001 (stack technique), ADR 002 (moteur de lecture), ADR 003 (architecture)
- LICENSE, CHANGELOG, CODE_OF_CONDUCT, `.env.example`
- Lint et formatage (Ruff, mypy strict, ESLint, Prettier), hooks pre-commit et CI GitHub Actions pour `app/` et `remote/`

[Unreleased]: https://github.com/EpitechPGE3-2026/G-PRO-500-PAR-5-1-professionalwork-25/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/EpitechPGE3-2026/G-PRO-500-PAR-5-1-professionalwork-25/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/EpitechPGE3-2026/G-PRO-500-PAR-5-1-professionalwork-25/releases/tag/v0.1.0
