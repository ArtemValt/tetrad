"""Compare a frequent query on the same populated database before/after V2."""

import json
import sys
import tempfile
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from planner.db import connect, migrate


QUERY = """
    SELECT t.*, c.name AS course_name, e.completed_at
    FROM tasks AS t
    JOIN courses AS c ON c.id = t.course_id
    LEFT JOIN completion_events AS e ON e.task_id = t.id
    WHERE t.archived = ? AND t.course_id = ?
    ORDER BY t.created_at DESC, t.id DESC
"""


def main():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "query.sqlite3"
        migrate(path, target=1)
        with closing(connect(path)) as connection, connection:
            connection.execute("BEGIN")
            connection.executemany(
                "INSERT INTO courses(id, name) VALUES (?, ?)",
                [(i, f"Учебный курс {i}") for i in range(1, 25)],
            )
            connection.executemany(
                "INSERT INTO tasks(course_id, title, archived) VALUES (?, ?, ?)",
                [(i % 24 + 1, f"Задача {i}", int((i // 24) % 7 == 0))
                 for i in range(12000)],
            )
        with closing(connect(path)) as connection:
            connection.execute("ANALYZE")
            before_plan = [dict(row) for row in connection.execute("EXPLAIN QUERY PLAN " + QUERY, (0, 11))]
            before_rows = [dict(row) for row in connection.execute(QUERY, (0, 11))]
        migrate(path)
        with closing(connect(path)) as connection:
            connection.execute("ANALYZE")
            after_plan = [dict(row) for row in connection.execute("EXPLAIN QUERY PLAN " + QUERY, (0, 11))]
            after_rows = [dict(row) for row in connection.execute(QUERY, (0, 11))]
        old_fields = [{key: value for key, value in row.items() if key not in {"priority", "version"}} for row in after_rows]
        assert old_fields == before_rows, "The migration changed old values or query order"
        assert len(after_rows) == 428
        assert any("idx_tasks_course_archive_created" in row["detail"] for row in after_plan)
        print(json.dumps({
            "query": QUERY.strip(), "parameters": [0, 11], "courses": 24,
            "tasks": 12000, "returned": len(after_rows),
            "before_plan": before_plan, "after_plan": after_plan,
            "old_values_and_order_preserved": True,
            "decision": "Сохранить индекс: отбор по курсу и архиву, порядок выдачи из индекса.",
        }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
