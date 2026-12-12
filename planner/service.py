"""Operations available to everyone on the shared study board."""

import json
from uuid import UUID
from contextlib import closing, contextmanager

from .db import connect


class DomainError(Exception):
    def __init__(self, message, status=400, fields=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.fields = {} if fields is None else fields


_TASK_SELECT = """
    SELECT t.*, c.name AS course_name, e.completed_at
    FROM tasks AS t
    JOIN courses AS c ON c.id = t.course_id
    LEFT JOIN completion_events AS e ON e.task_id = t.id
"""


@contextmanager
def _write(path):
    with closing(connect(path)) as db:
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield db


def _validate_id(value, field):
    if type(value) is not int or not 1 <= value <= 2**63 - 1:
        message = "Укажите положительный целочисленный идентификатор."
        raise DomainError(message, fields={field: message})


def _validate_fields(payload, *, creating):
    if not isinstance(payload, dict) or not payload:
        raise DomainError("Передайте поля задачи в виде непустого JSON-объекта.")
    allowed = {"title", "course_id", "priority", "request_id" if creating else "version"}
    if set(payload) - allowed:
        raise DomainError("Переданы неизвестные поля задачи.")

    values = dict(payload)
    if creating:
        request_id = values.get("request_id")
        try:
            if not isinstance(request_id, str) or str(UUID(request_id)) != request_id:
                raise ValueError
        except ValueError:
            raise DomainError("Передайте request_id в формате UUID.")
    else:
        _validate_id(values.get("version"), "version")
        if not (set(values) - {"version"}):
            raise DomainError("Передайте изменённые поля задачи.")
    if creating or "title" in values:
        title = values.get("title")
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 120:
            message = "Введите название длиной от 1 до 120 символов."
            raise DomainError(message, fields={"title": message})
        if "\x00" in title or any(0xD800 <= ord(char) <= 0xDFFF for char in title):
            message = "Название содержит недопустимые символы."
            raise DomainError(message, fields={"title": message})
        values["title"] = title.strip()
    if creating or "course_id" in values:
        _validate_id(values.get("course_id"), "course_id")
    if creating:
        values.setdefault("priority", "normal")
    if "priority" in values and values["priority"] not in ("normal", "high"):
        message = "Выберите обычный или высокий приоритет."
        raise DomainError(message, fields={"priority": message})
    return values


def _require_course(db, course_id):
    if db.execute("SELECT id FROM courses WHERE id = ?", (course_id,)).fetchone() is None:
        message = "Курс не найден."
        raise DomainError(message, fields={"course_id": message})


def _task_dict(row):
    task = dict(row)
    task["archived"] = bool(task["archived"])
    return task


def _get_task(db, task_id):
    _validate_id(task_id, "task_id")
    row = db.execute(_TASK_SELECT + " WHERE t.id = ?", (task_id,)).fetchone()
    if row is None:
        raise DomainError("Задача не найдена.", 404)
    return _task_dict(row)


def list_courses(path):
    with closing(connect(path)) as db:
        return [dict(row) for row in db.execute("SELECT id, name FROM courses ORDER BY name, id")]


def list_tasks(path, course_id=None, archived=False):
    query = _TASK_SELECT + " WHERE t.archived = ?"
    params = [int(archived)]
    if course_id is not None:
        _validate_id(course_id, "course_id")
        query += " AND t.course_id = ?"
        params.append(course_id)
    with closing(connect(path)) as db:
        return [_task_dict(row) for row in db.execute(query + " ORDER BY t.created_at DESC, t.id DESC", params)]


def get_task(path, task_id):
    with closing(connect(path)) as db:
        return _get_task(db, task_id)


def create_task(path, payload):
    values = _validate_fields(payload, creating=True)
    request_id = values.pop("request_id")
    encoded = json.dumps(values, sort_keys=True, ensure_ascii=True)
    with _write(path) as db:
        previous = db.execute("SELECT payload, task_id FROM task_creation_requests WHERE request_id = ?", (request_id,)).fetchone()
        if previous is not None:
            if previous["payload"] != encoded:
                raise DomainError("Этот request_id уже использован для другой задачи.", 409)
            return _get_task(db, previous["task_id"])
        _require_course(db, values["course_id"])
        result = db.execute(
            "INSERT INTO tasks(title, course_id, priority) VALUES (:title, :course_id, :priority)",
            values,
        )
        db.execute("INSERT INTO task_creation_requests(request_id, payload, task_id) VALUES (?, ?, ?)",
                   (request_id, encoded, result.lastrowid))
        return _get_task(db, result.lastrowid)


def update_task(path, task_id, payload):
    changes = _validate_fields(payload, creating=False)
    with _write(path) as db:
        task = _get_task(db, task_id)
        if task["archived"]:
            raise DomainError("Архивную задачу нельзя редактировать.", 409)
        if changes["version"] != task["version"]:
            raise DomainError("Задача изменена в другой вкладке. Ваш текст сохранён в форме; откройте карточку заново и сравните изменения.", 409)
        if "course_id" in changes:
            _require_course(db, changes["course_id"])
        task.update(changes)
        db.execute(
            "UPDATE tasks SET title = :title, course_id = :course_id, priority = :priority, version = version + 1 WHERE id = :id AND version = :version",
            task,
        )
        return _get_task(db, task_id)


def complete_task(path, task_id, fail=False):
    with _write(path) as db:
        task = _get_task(db, task_id)
        if task["status"] == "completed":
            return task
        if task["archived"]:
            raise DomainError("Архивную задачу нельзя завершить.", 409)
        db.execute(
            "UPDATE tasks SET status = 'completed', version = version + 1 WHERE id = ? AND status = 'pending' AND archived = 0",
            (task_id,),
        )
        if fail:
            raise DomainError("Учебный сбой. Завершение задачи отменено.", 503)
        db.execute("INSERT INTO completion_events(task_id) VALUES (?)", (task_id,))
        return _get_task(db, task_id)


def archive_task(path, task_id):
    with _write(path) as db:
        _get_task(db, task_id)
        db.execute("UPDATE tasks SET archived = 1, version = version + 1 WHERE id = ? AND archived = 0", (task_id,))
        return _get_task(db, task_id)
