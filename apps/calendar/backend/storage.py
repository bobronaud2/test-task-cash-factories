import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from backend.config import Settings


@contextmanager
def database() -> Iterator[sqlite3.Connection]:
    directory = Settings.from_environment().data_dir
    directory.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(directory / "calendar.sqlite3", timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            migration = Path(__file__).parent / "migrations" / "001_initial.sql"
            connection.executescript(migration.read_text())
        elif version != 1:
            raise RuntimeError("Неподдерживаемая версия базы календаря")
        with connection:
            yield connection
    finally:
        connection.close()
