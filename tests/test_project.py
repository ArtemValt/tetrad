"""Acceptance checks for the shared course board. Set PLANNER_TEST_EVIDENCE=1 for JSONL evidence."""

import json
import os
import sqlite3
import tempfile
import unittest
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from planner import create_app
from planner.db import backup, connect, migrate


def rows(path, sql, parameters=()):
    with closing(connect(path)) as connection:
        connection.row_factory = sqlite3.Row
        return [dict(row) for row in connection.execute(sql, parameters)]


def snapshot(path):
    return {
        "courses": rows(path, "SELECT * FROM courses ORDER BY id"),
        "tasks": rows(path, "SELECT * FROM tasks ORDER BY id"),
        "events": rows(path, "SELECT * FROM completion_events ORDER BY task_id"),
    }


def completion_state(path, task_id):
    return {
        "status": rows(path, "SELECT status FROM tasks WHERE id = ?", (task_id,))[0]["status"],
        "events": rows(path, "SELECT * FROM completion_events WHERE task_id = ?", (task_id,)),
    }


class ProjectAcceptance(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.database = self.directory / "board.sqlite3"
        migrate(self.database)
        with closing(connect(self.database)) as connection, connection:
            self.course_id = connection.execute(
                "INSERT INTO courses(name) VALUES (?)", ("Тестовый курс",)
            ).lastrowid
        self.config = {"TESTING": True, "DATABASE": str(self.database), "TEST_FAILPOINTS": True}
        self.app = create_app(self.config)
        self.client = self.app.test_client()

    def create_task(self, title="Проверочная задача", client=None, **extra):
        payload = {"request_id": str(uuid4()), "title": title, "course_id": self.course_id, **extra}
        response = (client or self.client).post("/api/tasks", json=payload)
        self.assertEqual(response.status_code, 201, response.get_data(as_text=True))
        return response.get_json()["task"]

    def task_from(self, response):
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        return response.get_json()["task"]

    def list_ids(self, archived):
        response = self.client.get(
            "/api/tasks", query_string={"course_id": self.course_id, "archived": archived}
        )
        self.assertEqual(response.status_code, 200)
        return [task["id"] for task in response.get_json()["tasks"]]

    def evidence(self, **facts):
        if os.environ.get("PLANNER_TEST_EVIDENCE") == "1":
            print(json.dumps({"test": self._testMethodName, **facts}, ensure_ascii=False))

    def test_01_create_read_update_archive(self):
        courses = self.client.get("/api/courses")
        self.assertEqual(courses.status_code, 200)
        self.assertIn(self.course_id, [course["id"] for course in courses.get_json()["courses"]])
        created = self.create_task()
        task_id = created["id"]
        url = f"/api/tasks/{task_id}"
        opened = self.task_from(self.client.get(url))
        self.assertEqual((opened["id"], opened["title"]), (task_id, created["title"]))
        initial = rows(self.database, "SELECT * FROM tasks WHERE id = ?", (task_id,))[0]
        self.assertEqual((initial["title"], initial["course_id"]), (opened["title"], self.course_id))
        self.assertIn(task_id, self.list_ids(0))

        changes = {"title": "Новая тема", "priority": "high"}
        edited = self.task_from(self.client.patch(url, json={**changes, "version": opened["version"]}))
        edited_db = rows(self.database, "SELECT title, priority FROM tasks WHERE id = ?", (task_id,))
        self.assertEqual(edited_db, [changes])
        self.assertEqual((edited["title"], edited["priority"]), (changes["title"], "high"))

        archived = self.task_from(self.client.post(url + "/archive", json={}))
        active_ids, archived_ids = self.list_ids(0), self.list_ids(1)
        self.assertNotIn(task_id, active_ids)
        self.assertIn(task_id, archived_ids)
        archived_db = rows(self.database, "SELECT * FROM tasks WHERE id = ?", (task_id,))[0]
        self.assertEqual(archived_db["archived"], 1)
        self.assertTrue(archived["archived"])
        self.assertTrue(self.task_from(self.client.get(url))["archived"])
        self.evidence(created=initial, opened=opened, edited=edited_db, archived=archived_db,
                      active_ids=active_ids, archived_ids=archived_ids)

    def test_02_validation_and_database_constraints(self):
        good = []
        for size in (1, 120):
            task = self.create_task("а" * size)
            good.append(task["id"])
            self.assertEqual(rows(self.database, "SELECT length(title) AS n FROM tasks WHERE id = ?",
                                  (task["id"],)), [{"n": size}])
        missing = max(row["id"] for row in rows(self.database, "SELECT id FROM courses")) + 1
        before = snapshot(self.database)
        api_errors = {}
        api_cases = {
            "empty": {"title": ""}, "spaces": {"title": "   "}, "length121": {"title": "а" * 121},
            "null_title": {"title": None}, "missing_course": {"course_id": missing},
            "null_course": {"course_id": None}, "invalid_priority": {"priority": "urgent"},
        }
        for case, overrides in api_cases.items():
            with self.subTest(api=case):
                payload = {"request_id": str(uuid4()), "title": "Название", "course_id": self.course_id, **overrides}
                response = self.client.post("/api/tasks", json=payload)
                self.assertGreaterEqual(response.status_code, 400)
                self.assertLess(response.status_code, 500)
                self.assertTrue(response.get_json()["error"])
                api_errors[case] = [response.status_code, response.get_json()]
        self.assertEqual(snapshot(self.database), before)

        db_errors = {}
        db_cases = {**api_cases, "invalid_status": {"status": "in_progress"},
                    "invalid_archive": {"archived": 2}, "null_status": {"status": None},
                    "null_archive": {"archived": None}, "null_priority": {"priority": None},
                    "null_created": {"created_at": None}}
        base = dict(course_id=self.course_id, title="Пример", status="pending", archived=0,
                    created_at="2025-01-01 09:00:00", priority="normal")
        with closing(connect(self.database)) as connection:
            self.assertEqual(connection.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            sql = """INSERT INTO tasks(course_id, title, status, archived, created_at, priority)
                     VALUES (:course_id, :title, :status, :archived, :created_at, :priority)"""
            for case, overrides in db_cases.items():
                with self.subTest(sql=case):
                    with self.assertRaises(sqlite3.IntegrityError) as error, connection:
                        connection.execute(sql, {**base, **overrides})
                    db_errors[case] = str(error.exception)
            for size in (1, 120):
                with connection:
                    cursor = connection.execute(sql, {**base, "title": "я" * size})
                    saved = connection.execute("SELECT title FROM tasks WHERE id = ?",
                                               (cursor.lastrowid,)).fetchone()[0]
                    self.assertEqual(saved, "я" * size)
        after = snapshot(self.database)
        self.assertEqual(after["courses"], before["courses"])
        self.assertEqual(after["tasks"][:-2], before["tasks"])
        self.assertEqual(after["events"], before["events"])
        self.evidence(valid_api_ids=good, valid_db_lengths=[len(t["title"]) for t in after["tasks"][-2:]],
                      api_errors=api_errors, db_errors=db_errors,
                      row_counts={"before_invalid": len(before["tasks"]), "after_two_valid_sql": len(after["tasks"])})

    def test_03_restart_with_same_database(self):
        task_id = self.create_task()["id"]
        url = f"/api/tasks/{task_id}"
        before = self.task_from(self.client.get(url))
        reopened = create_app(self.config).test_client()
        after = self.task_from(reopened.get(url))
        self.assertEqual(after, before)
        self.evidence(database=self.database.name, before=before, after=after)

    def test_04_failure_rolls_back_and_retry_succeeds(self):
        task_id = self.create_task()["id"]
        url = f"/api/tasks/{task_id}/complete"
        before = completion_state(self.database, task_id)
        self.assertEqual(before, {"status": "pending", "events": []})
        failed = self.client.post(url, json={"simulate_failure": True})
        self.assertEqual(failed.status_code, 503)
        self.assertTrue(failed.get_json()["error"])
        after_failure = completion_state(self.database, task_id)
        self.assertEqual(after_failure, before)
        retried = self.task_from(self.client.post(url, json={}))
        after_retry = completion_state(self.database, task_id)
        self.assertEqual(retried["status"], "completed")
        self.assertEqual(after_retry["status"], "completed")
        self.assertEqual(len(after_retry["events"]), 1)
        self.evidence(task_id=task_id, before=before, failure=[failed.status_code, failed.get_json()],
                      after_failure=after_failure, retry=retried, after_retry=after_retry)

    def test_05_repeated_and_concurrent_completion(self):
        task_id = self.create_task("Последовательный повтор")["id"]
        url = f"/api/tasks/{task_id}/complete"
        first = self.task_from(self.client.post(url, json={}))
        initial = completion_state(self.database, task_id)
        second = self.task_from(self.client.post(url, json={}))
        repeated = completion_state(self.database, task_id)
        self.assertEqual([first["status"], second["status"]], ["completed"] * 2)
        self.assertEqual(initial, repeated)
        self.assertEqual(repeated["status"], "completed")
        self.assertEqual(len(repeated["events"]), 1)

        other_id = self.create_task("Два сеанса")["id"]
        gate = Barrier(2, timeout=10)

        def finish():
            with self.app.test_client() as visitor:
                gate.wait()
                response = visitor.post(f"/api/tasks/{other_id}/complete", json={})
                return response.status_code, response.get_json()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(finish) for _ in range(2)]
            parallel = [future.result(timeout=20) for future in futures]
        for status, body in parallel:
            self.assertEqual(status, 200, body)
            self.assertEqual(body["task"]["status"], "completed")
        after_race = completion_state(self.database, other_id)
        self.assertEqual(after_race["status"], "completed")
        self.assertEqual(len(after_race["events"]), 1)
        self.evidence(sequential_responses=[first, second], after_first=initial, after_repeat=repeated,
                      concurrent_responses=parallel, after_race=after_race)

    def test_06_two_visitors_share_the_board(self):
        visitor_b = self.app.test_client()
        task_a = self.create_task("Задача посетителя А")
        task_b = self.create_task("Задача посетителя Б", client=visitor_b)
        observations = []
        for task, reader, writer in ((task_a, visitor_b, self.client), (task_b, self.client, visitor_b)):
            url = f"/api/tasks/{task['id']}"
            seen = self.task_from(reader.get(url))
            self.assertEqual(seen["title"], task["title"])
            edited = self.task_from(reader.patch(url, json={"title": "Исправлено другим посетителем", "version": seen["version"]}))
            self.assertEqual(edited["title"], "Исправлено другим посетителем")
            observed = self.task_from(writer.get(url))
            self.assertEqual(observed, edited)
            observations.append({"id": task["id"], "before": seen["title"], "after": observed["title"]})
        self.evidence(two_visitors=observations)

    def test_07_migrate_populated_version_one(self):
        old_path = self.directory / "old.sqlite3"
        migrate(old_path, target=1)
        with closing(connect(old_path)) as connection, connection:
            columns = [row[1] for row in connection.execute("PRAGMA table_info(tasks)")]
            self.assertNotIn("priority", columns)
            connection.execute("INSERT INTO courses(id, name) VALUES (10, 'Старый курс')")
            connection.executemany(
                """INSERT INTO tasks(id, course_id, title, status, archived, created_at)
                   VALUES (?, 10, ?, ?, ?, '2025-10-10 10:00:00')""",
                [(101, "Старая открытая задача", "pending", 0), (105, "Старая запись", "completed", 1)],
            )
            connection.execute("""INSERT INTO completion_events(task_id, completed_at)
                                   VALUES (105, '2025-10-11 13:15:00')""")
        before = snapshot(old_path)
        migrate(old_path)
        after = snapshot(old_path)
        self.assertEqual(after["courses"], before["courses"])
        self.assertEqual(after["events"], before["events"])
        self.assertEqual([task["priority"] for task in after["tasks"]], ["normal", "normal"])
        self.assertEqual([{k: v for k, v in task.items() if k not in {"priority", "version"}} for task in after["tasks"]],
                         before["tasks"])
        self.assertEqual(rows(old_path, "PRAGMA foreign_key_check"), [])
        app = create_app({**self.config, "DATABASE": str(old_path)})
        client = app.test_client()
        cards = [self.task_from(client.get(f"/api/tasks/{task['id']}")) for task in before["tasks"]]
        for card, saved in zip(cards, after["tasks"]):
            for key in ("id", "course_id", "title", "status", "archived", "priority"):
                self.assertEqual(card[key], saved[key])
        self.evidence(before=before, after=after, cards=cards)

    def test_08_restore_snapshot_in_separate_application(self):
        task = self.create_task("На момент резервирования", priority="high")
        url = f"/api/tasks/{task['id']}"
        self.task_from(self.client.post(url + "/complete", json={}))
        before = snapshot(self.database)
        copy_path = self.directory / "snapshot.sqlite3"
        restore_path = self.directory / "restored.sqlite3"
        backup(self.database, copy_path)
        self.task_from(self.client.patch(url, json={"title": "После резервирования", "version": self.client.get(url).json["task"]["version"]}))
        changed = snapshot(self.database)
        self.assertNotEqual(changed, before)
        backup(copy_path, restore_path)
        restored_app = create_app({**self.config, "DATABASE": str(restore_path)})
        restored_card = self.task_from(restored_app.test_client().get(url))
        self.assertEqual(snapshot(restore_path), before)
        self.assertEqual(rows(restore_path, "PRAGMA foreign_key_check"), [])
        self.assertEqual(restored_card["title"], "На момент резервирования")
        original_card = self.task_from(self.client.get(url))
        self.assertEqual(original_card["title"], "После резервирования")
        self.evidence(database_names=[p.name for p in (self.database, copy_path, restore_path)],
                      at_backup=before, original_card=original_card,
                      restored=snapshot(restore_path), restored_card=restored_card)

    def test_failpoint_disabled_by_default(self):
        with patch.dict(os.environ):
            os.environ.pop("PLANNER_ALLOW_TEST_FAILURES", None)
            app = create_app({"DATABASE": str(self.database), "TESTING": True})
        client = app.test_client()
        task_id = self.create_task()["id"]
        response = client.post(f"/api/tasks/{task_id}/complete", json={"simulate_failure": True})
        self.assertEqual(response.status_code, 403)
        self.assertTrue(response.get_json()["error"])
        self.assertEqual(completion_state(self.database, task_id), {"status": "pending", "events": []})

    def test_quoted_sql_terms_are_stored_as_title(self):
        title = "O'Reilly: конспект «SELECT title FROM tasks», параметры ? и ;"
        task = self.create_task(title)
        self.assertEqual(self.task_from(self.client.get(f"/api/tasks/{task['id']}"))["title"], title)
        self.assertEqual(rows(self.database, "SELECT title FROM tasks WHERE id = ?", (task["id"],)),
                         [{"title": title}])

    def test_invalid_json_does_not_change_data(self):
        before = snapshot(self.database)
        response = self.client.post("/api/tasks", data='{"title":', content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertTrue(response.get_json()["error"])
        self.assertEqual(snapshot(self.database), before)


if __name__ == "__main__":
    unittest.main()
