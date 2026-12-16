# MediaMix

![CI](https://github.com/EpitechPGE3-2026/G-PRO-500-PAR-5-1-professionalwork-25/actions/workflows/ci.yml/badge.svg)

MediaMix est un media center de salon pour Linux. Il rassemble vos films, séries et musiques, qu'ils soient sur la machine ou sur un partage réseau, dans une interface pensée pour la télévision. On le pilote depuis le navigateur de son smartphone, sans application à installer.

## Fonctionnalités

- Médiathèque : films, séries, musique, avec scan automatique et reconnaissance des noms de fichiers
- Lecture vidéo et audio (MP4, MKV, WebM), choix des pistes audio et des sous-titres, reprise de lecture
- Interface lisible à 3 mètres, navigable entièrement au clavier, compatible avec le lecteur d'écran Orca
- Télécommande web sur smartphone, appairée par code
- Extensions isolées, avec des permissions déclarées

> Certaines fonctionnalités sont en cours de développement.

## Prérequis

- Linux (X11 ou Wayland)
- [uv](https://docs.astral.sh/uv/) (installe Python 3.12 automatiquement)
- libmpv (Fedora : `sudo dnf install mpv-libs`, Debian/Ubuntu : `sudo apt install libmpv2`)
- Node.js 22 et pnpm, pour la télécommande

## Installation

```bash
git clone https://github.com/EpitechPGE3-2026/G-PRO-500-PAR-5-1-professionalwork-25.git
cd G-PRO-500-PAR-5-1-professionalwork-25
cd app && uv sync && cd ..
cd remote && pnpm install --frozen-lockfile && cd ..
```

## Lancement

```bash
cd app && uv run mediacenter
```

Démonstration en deux commandes, depuis la racine du dépôt :

```bash
make demo-download   # une seule fois : médiathèque libre de droits (environ 750 Mo) dans media/demo
make demo            # lance MediaMix sur cette médiathèque, scan compris
```

`make appimage` construit le paquet Linux (`build/appimage/`). Pour ses propres dossiers : `uv run mediacenter --add-movies DOSSIER --add-shows DOSSIER --add-music DOSSIER --scan` (voir [Médiathèque](docs/technique/mediatheque.md#lancer-un-scan)).

_À compléter : ouverture de la télécommande et appairage._

## Tests

Depuis la racine du dépôt :

```bash
make test
```

Cette commande lance les tests de `app/` (pytest), `remote/` (vitest) et `extensions/`.
Les appels aux API externes sont simulés (aioresponses), donc aucune connexion internet n'est nécessaire.
On peut aussi lancer une seule partie : `make test-app`, `make test-remote`, `make test-extensions`.

## Structure du dépôt

| Dossier | Contenu |
|---|---|
| `app/` | le media center (Python, Qt / QML) et ses tests (`app/tests/`) |
| `remote/` | la télécommande (TypeScript) |
| `extensions/` | SDK et extensions d'exemple |
| `docs/` | documentation technique et ADR |
| `scripts/` | scripts de build et de démo |

## Documentation

- [Décisions d'architecture (ADR)](docs/adr/)
  - [ADR 001 — Stack technique](docs/adr/001-stack.md)
  - [ADR 002 — Moteur de lecture](docs/adr/002-moteur-lecture.md)
  - [ADR 003 — Architecture générale](docs/adr/003-architecture.md)
  - [ADR 005 — Accès aux données de la médiathèque](docs/adr/005-acces-donnees.md)
- [Modèle de données](docs/technique/modele-donnees.md)
- [Paquet Linux (AppImage)](docs/technique/packaging.md)
- [Médiathèque : scan des sources](docs/technique/mediatheque.md)
- [Médiathèque de démonstration](docs/technique/demo.md)
- Guide de développement d'extensions : _à venir_

## Usage de l'IA

| Outil | Utilisé pour | Exemples |
|---|---|---|
| Claude Code (Anthropic) | docs | relecture et rédaction des ADR, descriptions de PR, README ; rédaction de la documentation technique de la médiathèque (`docs/technique/mediatheque.md`) |
| Claude Code (Anthropic) | code | scan des sources (`library/scanner.py`), bus d'événements (`events.py`), méthodes de scan du `LibraryService` (#34) |
| Claude Code (Anthropic) | tests | tests du scan et du bus d'événements (`tests/library/test_scanner.py`, `tests/test_events.py`, tests de scan dans `tests/library/test_library_service.py`) |
| _à compléter_ | visuels | logo, icônes, maquettes : _à compléter_ |

### Règles suivies

- **Relecture :** chaque contenu produit avec l'aide d'une IA est relu et validé par un membre de l'équipe dans une pull request avant le merge, comme le reste du code.
- **Mêmes exigences :** le code généré passe les mêmes vérifications (lint, formatage, mypy strict, tests, CI).
- **Responsabilité :** l'équipe reste responsable de tout ce qu'elle livre, et chaque membre doit pouvoir expliquer n'importe quelle partie du code.
- **Traçabilité :** les commits réalisés avec un assistant portent la mention `Co-Authored-By` de l'outil, visible dans l'historique Git.
- **Licences :** aucun contenu généré n'imite une marque existante, et les images ou textes repris respectent leur licence.

## Équipe

- Léandre Rocher — leandre.rocher@epitech.eu
- Noah Heurteaut — noah.heurteaut@epitech.eu
