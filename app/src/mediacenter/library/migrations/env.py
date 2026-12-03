"""Environnement Alembic de la médiathèque.

Le moteur est fourni par ``mediacenter.library.db.migrate`` (démarrage de l'application,
tests). En ligne de commande (``uv run alembic ...`` depuis ``app/``), la base par défaut
de l'utilisateur est utilisée.
"""

from alembic import context
from sqlalchemy import Engine

from mediacenter.library.db import create_db_engine, default_db_path
from mediacenter.library.models import Base

config = context.config
engine = config.attributes.get("engine")
if not isinstance(engine, Engine):
    engine = create_db_engine(default_db_path())

with engine.begin() as connection:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        # SQLite ne gère pas la plupart des ALTER TABLE : Alembic recrée la table.
        render_as_batch=True,
    )
    context.run_migrations()
