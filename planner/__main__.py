"""Explicit database lifecycle and local launch commands."""

import argparse
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

from . import PROJECT_ROOT, create_app, db


def main():
    parser = argparse.ArgumentParser(description="Общая учебная доска")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init-db", help="Создать БД с последней схемой")
    commands.add_parser("seed", help="Добавить вымышленные учебные данные")
    migration = commands.add_parser("migrate", help="Применить миграции")
    migration.add_argument("--target", type=int, choices=range(1, db.LATEST_VERSION + 1))
    backup = commands.add_parser("backup", help="Создать проверенную резервную копию")
    backup.add_argument("destination", type=Path)
    restore = commands.add_parser("restore", help="Восстановить в отдельную новую БД")
    restore.add_argument("source", type=Path)
    restore.add_argument("destination", type=Path)
    run = commands.add_parser("run", help="Запустить локально")
    run.add_argument("--port", type=int, default=5050)
    verify = commands.add_parser("verify", help="Запустить проверки на временных БД")
    verify.add_argument("--output", type=Path, default=Path("evidence/verification.txt"))
    args = parser.parse_args()
    app = create_app()
    path = Path(app.config["DATABASE"])

    try:
        if args.command in ("init-db", "migrate"):
            path.parent.mkdir(parents=True, exist_ok=True)
            target = getattr(args, "target", None)
            version = db.migrate(path, target=target)
            print(f"БД: {path}\nВерсия схемы: {version}")
        elif args.command == "seed":
            if not path.is_file():
                raise ValueError("Сначала выполните init-db.")
            db.seed(path)
            print(f"Учебные данные готовы: {path}")
        elif args.command == "backup":
            args.destination.parent.mkdir(parents=True, exist_ok=True)
            db.backup(path, args.destination)
            print(f"Резервная копия проверена: {args.destination.resolve()}")
        elif args.command == "restore":
            args.destination.parent.mkdir(parents=True, exist_ok=True)
            db.backup(args.source, args.destination)
            print(f"Восстановлено в отдельную БД: {args.destination.resolve()}")
        elif args.command == "verify":
            args.output.parent.mkdir(parents=True, exist_ok=True)
            environment = dict(os.environ, PLANNER_TEST_EVIDENCE="1")
            result = subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                cwd=PROJECT_ROOT, env=environment, capture_output=True, text=True,
            )
            report = result.stdout + result.stderr
            args.output.write_text(report, encoding="utf-8")
            print(report, end="")
            print(f"Протокол: {args.output.resolve()}")
            return result.returncode
        elif args.command == "run":
            if not path.is_file():
                raise ValueError("Сначала выполните init-db и seed.")
            with closing(db.connect(path)) as connection:
                version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version != db.LATEST_VERSION:
                raise ValueError(f"Нужна версия схемы {db.LATEST_VERSION}. Выполните migrate.")
            app.run(host="127.0.0.1", port=args.port, debug=False, threaded=True)
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.exit(1, f"Ошибка: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
