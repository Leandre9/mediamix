from pathlib import Path

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, inspect

from mediacenter.library.db import alembic_config, create_db_engine, migrate, open_database
from mediacenter.library.models import Base

EXPECTED_TABLES = {
    "source",
    "media",
    "movie",
    "series",
    "season",
    "episode",
    "artist",
    "album",
    "track",
    "extension",
    "playback_position",
}


def test_upgrade_creates_all_tables(engine: Engine) -> None:
    tables = set(inspect(engine).get_table_names())
    assert EXPECTED_TABLES <= tables


def test_migrations_match_models(engine: Engine) -> None:
    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"render_as_batch": True})
        assert compare_metadata(context, Base.metadata) == []


def test_migrate_twice_is_a_no_op(engine: Engine) -> None:
    migrate(engine)
    assert EXPECTED_TABLES <= set(inspect(engine).get_table_names())


def test_downgrade_then_upgrade(engine: Engine) -> None:
    config = alembic_config(engine)
    command.downgrade(config, "base")
    assert EXPECTED_TABLES.isdisjoint(inspect(engine).get_table_names())

    command.upgrade(config, "head")
    assert EXPECTED_TABLES <= set(inspect(engine).get_table_names())


def test_existing_sources_become_movies_after_0002(tmp_path: Path) -> None:
    engine = create_db_engine(tmp_path / "library.db")
    try:
        config = alembic_config(engine)
        command.upgrade(config, "0001")
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO source (name, kind, uri, enabled, created_at) "
                "VALUES ('Films', 'local', '/srv/media', 1, '2026-01-01 00:00:00')"
            )

        command.upgrade(config, "head")

        with engine.connect() as connection:
            content_type = connection.exec_driver_sql("SELECT content_type FROM source").scalar()
        assert content_type == "movies"
    finally:
        engine.dispose()


def test_open_database_creates_missing_parent_folders(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "dir" / "library.db"
    engine = open_database(path)
    try:
        assert path.exists()
    finally:
        engine.dispose()


def test_engine_without_migrations_has_no_tables(tmp_path: Path) -> None:
    engine = create_db_engine(tmp_path / "library.db")
    try:
        assert inspect(engine).get_table_names() == []
    finally:
        engine.dispose()
