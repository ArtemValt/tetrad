"""SQLite connections, ordered schema migrations, demo data and verified backups."""

import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path


MIGRATIONS = ("001_initial.sql", "002_priority.sql", "003_safe_writes.sql")
LATEST_VERSION = len(MIGRATIONS)
MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"


def connect(path, *, uri=False):
    """Open one connection. Callers own the connection and its transactions."""
    db = sqlite3.connect(path, timeout=10, isolation_level=None, uri=uri)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA busy_timeout = 10000")
    except Exception:
        db.close()
        raise
    return db


def _apply_migration(db, filename):
    # executescript() implicitly commits a pending transaction. Execute each
    # complete statement on the transaction already held by migrate() instead.
    pending = ""
    for line in (MIGRATIONS_DIR / filename).read_text(encoding="utf-8").splitlines(True):
        pending += line
        if sqlite3.complete_statement(pending):
            db.execute(pending)
            pending = ""
    if pending.strip():
        raise ValueError(f"Incomplete SQL statement in {filename}")


def migrate(path, target=None):
    """Apply all missing versions in one transaction and return the new version."""
    if target is None:
        target = LATEST_VERSION
    if type(target) is not int or not 0 <= target <= LATEST_VERSION:
        raise ValueError(f"Unknown schema version: {target}")
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        current = db.execute("PRAGMA user_version").fetchone()[0]
        if current > LATEST_VERSION:
            raise ValueError(f"Database schema {current} is newer than {LATEST_VERSION}")
        if current < 0 or current > target:
            raise ValueError(f"Cannot migrate schema {current} to {target}")
        for version in range(current + 1, target + 1):
            _apply_migration(db, MIGRATIONS[version - 1])
            db.execute(f"PRAGMA user_version = {version}")
    return target


def seed(path):
    """Add the demo tasks once, when their respective course is first created."""
    courses = {
        "Python": ("Написать тест для функции", "Разобрать пример со списками"),
        "Базы данных": ("Нарисовать схему двух таблиц", "Составить запрос с JOIN"),
        "Веб-разработка": ("Сверстать форму обратной связи",),
    }
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        for name, titles in courses.items():
            course = db.execute(
                "INSERT INTO courses(name) VALUES (?) ON CONFLICT(name) DO NOTHING",
                (name,),
            )
            if course.rowcount:
                db.executemany(
                    "INSERT INTO tasks(course_id, title) VALUES (?, ?)",
                    ((course.lastrowid, title) for title in titles),
                )


def backup(source, destination):
    """Publish a verified, consistent SQLite snapshot at a new destination."""
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    source_uri = Path(source).resolve().as_uri() + "?mode=ro"
    with closing(connect(source_uri, uri=True)) as original:
        # A sibling temporary file and an exclusive hard link keep failed or
        # partial copies out of the destination and preserve concurrent backups.
        with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as temp:
            temp_path = Path(temp.name)
        try:
            with closing(connect(temp_path)) as snapshot:
                original.backup(snapshot)
                integrity = [row[0] for row in snapshot.execute("PRAGMA integrity_check")]
                if integrity != ["ok"]:
                    raise sqlite3.DatabaseError("; ".join(integrity))
                if snapshot.execute("PRAGMA foreign_key_check").fetchone() is not None:
                    raise sqlite3.IntegrityError("Backup contains invalid foreign keys")
            os.link(temp_path, destination)
        finally:
            temp_path.unlink()
