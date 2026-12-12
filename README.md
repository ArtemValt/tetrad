# Тетрадь

Локальная общая доска учебных задач по курсам. Подходит для учебной демонстрации и совместной работы за одним компьютером.

## Возможности

- Просмотр задач по курсу, статусу и архиву.
- Создание и редактирование названия, курса через API и приоритета задачи.
- Однократное завершение с сохранением даты и истории.
- Архивирование без удаления карточки.
- Сохранение данных в SQLite, резервные копии и миграции.

Все посетители имеют одинаковые права. Учётных записей, личных задач и закрытых групп нет. Используйте вымышленные учебные данные. Сервер запускается на `127.0.0.1`; продукт не предназначен для публикации в интернете.

## Запуск

Нужны Python 3.9+ с SQLite и браузер. Из корня проекта:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m planner init-db
.venv/bin/python -m planner seed
.venv/bin/python -m planner run --port 5050
```

Откройте [доску](http://127.0.0.1:5050). Остановка — Ctrl+C. При следующем запуске достаточно команды `run`. База по умолчанию — `instance/planner.sqlite3`.

Путь можно изменить через переменную окружения `PLANNER_DATABASE`. Файл `.env` автоматически не загружается; образец параметров — [.env.example](.env.example).

## Обновление и копии

Перед обновлением схемы остановите сервер и создайте копию в новый файл:

```sh
.venv/bin/python -m planner backup instance/before-update.sqlite3
.venv/bin/python -m planner migrate
.venv/bin/python -m planner run --port 5050
```

Текущая версия схемы — 3. Старые задачи сохраняются. После обновления перезагрузите открытые вкладки.

Восстановление создаёт отдельную БД и не перезаписывает существующий файл:

```sh
.venv/bin/python -m planner restore instance/before-update.sqlite3 instance/recovered.sqlite3
PLANNER_DATABASE=instance/recovered.sqlite3 .venv/bin/python -m planner migrate
PLANNER_DATABASE=instance/recovered.sqlite3 .venv/bin/python -m planner run --port 5051
```

## Проверка

```sh
.venv/bin/python -m unittest discover -s tests -v
node tests/check_write_ui.cjs
```

Python проверяет API, данные, миграции, откат, конкурентные запросы и защиту записей. Node.js нужен только для проверки обработчика формы.

[Сценарии и ограничения продукта](docs/product.md) · [Данные и надёжность](docs/data-and-reliability.md)
