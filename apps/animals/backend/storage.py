import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from backend.config import Settings


@contextmanager
def database() -> Iterator[sqlite3.Connection]:
    directory = Settings.from_environment().data_dir
    directory.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(directory / "animals.sqlite3", timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            # The first workspace requests may arrive concurrently.
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                migration = Path(__file__).parent / "migrations/001_initial.sql"
                for statement in migration.read_text().split(";"):
                    if statement.strip():
                        db.execute(statement)
            elif version != 1:
                raise RuntimeError("Неподдерживаемая версия базы наблюдений животных")
            db.commit()
        elif version != 1:
            raise RuntimeError("Неподдерживаемая версия базы наблюдений животных")
        with db:
            yield db
    finally:
        db.close()
