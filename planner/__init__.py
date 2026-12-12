"""Local shared teaching board with persistent SQLite storage."""

import os
import sqlite3
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from . import db, service


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def create_app(config=None):
    app = Flask(__name__)
    configured_database = Path(
        os.environ.get("PLANNER_DATABASE", "instance/planner.sqlite3")
    ).expanduser()
    if not configured_database.is_absolute():
        configured_database = PROJECT_ROOT / configured_database
    app.config.from_mapping(
        DATABASE=str(configured_database),
        TEST_FAILPOINTS=os.environ.get("PLANNER_ALLOW_TEST_FAILURES") == "1",
        MAX_CONTENT_LENGTH=16 * 1024,
        TRUSTED_HOSTS=["127.0.0.1", "localhost"],
    )
    if config:
        app.config.update(config)

    @app.before_request
    def protect_writes():
        if request.method in {"POST", "PATCH", "PUT", "DELETE"}:
            origin = request.headers.get("Origin")
            if (origin is not None and origin != request.host_url.rstrip("/")) or request.headers.get("Sec-Fetch-Site") == "cross-site":
                raise service.DomainError("Запрос с постороннего сайта запрещён.", 403)
            if not request.is_json:
                raise service.DomainError("Передайте данные в формате JSON.", 415)

    def database_path():
        return app.config["DATABASE"]

    def payload():
        data = request.get_json()
        if not isinstance(data, dict):
            raise service.DomainError("Ожидается JSON-объект с полями формы.")
        return data

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/courses")
    def courses():
        return jsonify(courses=service.list_courses(database_path()))

    @app.get("/api/tasks")
    def tasks():
        course_id = request.args.get("course_id")
        if course_id is not None:
            if not course_id.isascii() or not course_id.isdecimal():
                raise service.DomainError("Выберите существующий курс.")
            course_id = int(course_id)
            if course_id < 1:
                raise service.DomainError("Выберите существующий курс.")
        archived = request.args.get("archived", "0")
        if archived not in ("0", "1"):
            raise service.DomainError("Фильтр архива должен быть 0 или 1.")
        return jsonify(tasks=service.list_tasks(
            database_path(), course_id=course_id, archived=archived == "1"
        ))

    @app.get("/api/tasks/<int:task_id>")
    def task(task_id):
        return jsonify(task=service.get_task(database_path(), task_id))

    @app.post("/api/tasks")
    def create_task():
        return jsonify(task=service.create_task(database_path(), payload())), 201

    @app.patch("/api/tasks/<int:task_id>")
    def update_task(task_id):
        return jsonify(task=service.update_task(database_path(), task_id, payload()))

    @app.post("/api/tasks/<int:task_id>/complete")
    def complete_task(task_id):
        data = payload()
        if set(data) - {"simulate_failure"}:
            raise service.DomainError("Неизвестные поля операции завершения.")
        fail = data.get("simulate_failure", False)
        if not isinstance(fail, bool):
            raise service.DomainError("simulate_failure принимает true или false.")
        if fail and not app.config["TEST_FAILPOINTS"]:
            raise service.DomainError("Учебный режим сбоя отключён.", status=403)
        return jsonify(task=service.complete_task(database_path(), task_id, fail=fail))

    @app.post("/api/tasks/<int:task_id>/archive")
    def archive_task(task_id):
        if payload():
            raise service.DomainError("Архивирование не принимает дополнительные поля.")
        return jsonify(task=service.archive_task(database_path(), task_id))

    @app.errorhandler(service.DomainError)
    def domain_error(error):
        return jsonify(error=error.message, fields=error.fields or {}), error.status

    @app.errorhandler(sqlite3.Error)
    def database_error(error):
        app.logger.exception("SQLite operation failed")
        return jsonify(error="База данных временно недоступна. Повторите действие."), 503

    @app.errorhandler(HTTPException)
    def http_error(error):
        messages = {
            400: "Проверьте формат запроса.",
            404: "Запись или страница не найдена.",
            405: "Это действие не поддерживается.",
            413: "Запрос слишком большой.",
            415: "Передайте данные в формате JSON.",
        }
        return jsonify(error=messages.get(error.code, "Не удалось выполнить запрос.")), error.code

    @app.after_request
    def response_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self'; script-src 'self'; "
            "img-src 'self' data:; connect-src 'self'; font-src 'self'; "
            "base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
        )
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    return app
