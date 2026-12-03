"""Accès à la base SQLite de la médiathèque : emplacement, connexion, migrations."""

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

APP_DIR_NAME = "mediamix"
DB_FILENAME = "library.db"
MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def default_db_path(env: Mapping[str, str] | None = None) -> Path:
    """Chemin de la base selon la spécification XDG (``$XDG_DATA_HOME/mediamix/library.db``)."""
    env = os.environ if env is None else env
    data_home = env.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(data_home) / APP_DIR_NAME / DB_FILENAME


def _set_sqlite_pragmas(dbapi_connection: Any, _record: Any) -> None:
    """Active les clés étrangères, le journal WAL et l'attente sur verrou à chaque connexion."""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=5000")
    finally:
        cursor.close()


def create_db_engine(path: Path) -> Engine:
    """Crée le moteur SQLAlchemy pour la base ``path`` (le dossier parent est créé si besoin)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{path}")
    event.listen(engine, "connect", _set_sqlite_pragmas)
    return engine


def alembic_config(engine: Engine | None = None) -> Config:
    """Configuration Alembic qui pointe vers les migrations embarquées dans le paquet."""
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    if engine is not None:
        config.attributes["engine"] = engine
    return config


def migrate(engine: Engine) -> None:
    """Applique toutes les migrations en attente (sans effet si la base est à jour)."""
    command.upgrade(alembic_config(engine), "head")


def open_database(path: Path | None = None) -> Engine:
    """Ouvre la base (chemin XDG par défaut) et la met à jour. Appelé au démarrage."""
    engine = create_db_engine(path or default_db_path())
    migrate(engine)
    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Fabrique de sessions ORM liée au moteur."""
    return sessionmaker(engine, expire_on_commit=False)
