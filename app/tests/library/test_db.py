from pathlib import Path

from sqlalchemy import Engine, inspect, text

from mediacenter.library.db import default_db_path


def test_default_db_path_follows_xdg_data_home(tmp_path: Path) -> None:
    path = default_db_path({"XDG_DATA_HOME": str(tmp_path)})
    assert path == tmp_path / "mediamix" / "library.db"


def test_default_db_path_falls_back_to_local_share() -> None:
    path = default_db_path({})
    assert path == Path.home() / ".local" / "share" / "mediamix" / "library.db"


def test_foreign_keys_are_enforced(engine: Engine) -> None:
    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_wal_journal_is_enabled(engine: Engine) -> None:
    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA journal_mode")).scalar() == "wal"


def test_no_column_stores_credentials(engine: Engine) -> None:
    inspector = inspect(engine)
    forbidden = ("password", "passwd", "secret", "token")
    for table in inspector.get_table_names():
        for column in inspector.get_columns(table):
            name = column["name"].lower()
            assert not any(word in name for word in forbidden), f"{table}.{name}"
