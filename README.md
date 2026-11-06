## Stack technique

Le choix de la stack et sa justification sont détaillés dans l'[ADR 001](doc/adr/001-stack.md).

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
| Tests | pytest, pytest-qt, respx (mocks HTTP), Vitest pour la télécommande |
| Qualité | Ruff (lint + format), mypy, pre-commit ; ESLint + Prettier côté télécommande |
| Dépendances | uv (`uv.lock`) ; pnpm (`pnpm-lock.yaml`) pour la télécommande |
| Packaging | AppImage produite par GitHub Actions |
