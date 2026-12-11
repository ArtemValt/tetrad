# Результаты проверки

Прогон 11.12.2026 16:06 МСК. Python unittest, Flask test client, отдельные временные SQLite.

Пройдено 11 из 11 проверок, включая восемь обязательных. Фактические ответы и строки БД приведены ниже. Проверка интерфейса описана отдельно в browser-checks.md.

## Тест 1. CRUD и архив

Исходное состояние — Тестовый курс, пустой список задач.

Шаги — Создать задачу через API, прочитать, изменить название и приоритет, архивировать и открыть архив.

Ожидаемый результат — После каждого шага состояние API совпадает с БД. Архивная запись сохранена и видна в архиве.

Фактический результат и подтверждение

```json
{
  "test": "test_01_create_read_update_archive",
  "created": {
    "id": 1,
    "course_id": 1,
    "title": "Проверочная задача",
    "status": "pending",
    "archived": 0,
    "created_at": "2026-12-11T13:06:26.990Z",
    "priority": "normal"
  },
  "opened": {
    "archived": false,
    "completed_at": null,
    "course_id": 1,
    "course_name": "Тестовый курс",
    "created_at": "2026-12-11T13:06:26.990Z",
    "id": 1,
    "priority": "normal",
    "status": "pending",
    "title": "Проверочная задача"
  },
  "edited": [
    {
      "title": "Новая тема",
      "priority": "high"
    }
  ],
  "archived": {
    "id": 1,
    "course_id": 1,
    "title": "Новая тема",
    "status": "pending",
    "archived": 1,
    "created_at": "2026-12-11T13:06:26.990Z",
    "priority": "high"
  },
  "active_ids": [],
  "archived_ids": [
    1
  ]
}
```

Статус — пройден. Исправление по результатам этого прогона не потребовалось. Контролируемый сбой и успешный повтор подтверждены тестом 4.

## Тест 2. Неверные и граничные данные

Исходное состояние — Длины 1, 120 и 121 символ. Пустое название, отсутствующий курс и неверные значения.

Шаги — Отправить данные через API и отдельно выполнить INSERT с нарушениями ограничений.

Ожидаемый результат — Корректные границы сохраняются. Ошибочные данные отклоняются API и ограничениями БД.

Фактический результат и подтверждение

```json
{
  "test": "test_02_validation_and_database_constraints",
  "valid_api_ids": [
    1,
    2
  ],
  "valid_db_lengths": [
    1,
    120
  ],
  "api_errors": {
    "empty": [
      400,
      {
        "error": "Введите название длиной от 1 до 120 символов.",
        "fields": {
          "title": "Введите название длиной от 1 до 120 символов."
        }
      }
    ],
    "spaces": [
      400,
      {
        "error": "Введите название длиной от 1 до 120 символов.",
        "fields": {
          "title": "Введите название длиной от 1 до 120 символов."
        }
      }
    ],
    "length121": [
      400,
      {
        "error": "Введите название длиной от 1 до 120 символов.",
        "fields": {
          "title": "Введите название длиной от 1 до 120 символов."
        }
      }
    ],
    "null_title": [
      400,
      {
        "error": "Введите название длиной от 1 до 120 символов.",
        "fields": {
          "title": "Введите название длиной от 1 до 120 символов."
        }
      }
    ],
    "missing_course": [
      400,
      {
        "error": "Курс не найден.",
        "fields": {
          "course_id": "Курс не найден."
        }
      }
    ],
    "null_course": [
      400,
      {
        "error": "Укажите положительный целочисленный идентификатор.",
        "fields": {
          "course_id": "Укажите положительный целочисленный идентификатор."
        }
      }
    ],
    "invalid_priority": [
      400,
      {
        "error": "Выберите обычный или высокий приоритет.",
        "fields": {
          "priority": "Выберите обычный или высокий приоритет."
        }
      }
    ]
  },
  "db_errors": {
    "empty": "CHECK constraint failed: typeof(title) = 'text' AND instr(title, char(0)) = 0\n        AND length(title) BETWEEN 1 AND 120\n        AND title = trim(title, char(\n            9,10,11,12,13,28,29,30,31,32,133,160,5760,8192,8193,8194,8195,\n            8196,8197,8198,8199,8200,8201,8202,8232,8233,8239,8287,12288\n        ))",
    "spaces": "CHECK constraint failed: typeof(title) = 'text' AND instr(title, char(0)) = 0\n        AND length(title) BETWEEN 1 AND 120\n        AND title = trim(title, char(\n            9,10,11,12,13,28,29,30,31,32,133,160,5760,8192,8193,8194,8195,\n            8196,8197,8198,8199,8200,8201,8202,8232,8233,8239,8287,12288\n        ))",
    "length121": "CHECK constraint failed: typeof(title) = 'text' AND instr(title, char(0)) = 0\n        AND length(title) BETWEEN 1 AND 120\n        AND title = trim(title, char(\n            9,10,11,12,13,28,29,30,31,32,133,160,5760,8192,8193,8194,8195,\n            8196,8197,8198,8199,8200,8201,8202,8232,8233,8239,8287,12288\n        ))",
    "null_title": "NOT NULL constraint failed: tasks.title",
    "missing_course": "FOREIGN KEY constraint failed",
    "null_course": "NOT NULL constraint failed: tasks.course_id",
    "invalid_priority": "CHECK constraint failed: priority IN ('normal', 'high')",
    "invalid_status": "CHECK constraint failed: status IN ('pending', 'completed')",
    "invalid_archive": "CHECK constraint failed: archived IN (0, 1)",
    "null_status": "NOT NULL constraint failed: tasks.status",
    "null_archive": "NOT NULL constraint failed: tasks.archived",
    "null_priority": "NOT NULL constraint failed: tasks.priority",
    "null_created": "NOT NULL constraint failed: tasks.created_at"
  },
  "row_counts": {
    "before_invalid": 2,
    "after_two_valid_sql": 4
  }
}
```

Статус — пройден. Исправление по результатам этого прогона не потребовалось. Контролируемый сбой и успешный повтор подтверждены тестом 4.

## Тест 3. Повторное открытие backend

Исходное состояние — Сохранённая задача и тот же файл SQLite.

Шаги — Создать новый экземпляр приложения и клиента с прежним путём к БД.

Ожидаемый результат — Вся карточка совпадает до и после повторного открытия. Фактический перезапуск процесса проверяется отдельно в process-restart.json.

Фактический результат и подтверждение

```json
{
  "test": "test_03_restart_with_same_database",
  "database": "board.sqlite3",
  "before": {
    "archived": false,
    "completed_at": null,
    "course_id": 1,
    "course_name": "Тестовый курс",
    "created_at": "2026-12-11T13:06:27.016Z",
    "id": 1,
    "priority": "normal",
    "status": "pending",
    "title": "Проверочная задача"
  },
  "after": {
    "archived": false,
    "completed_at": null,
    "course_id": 1,
    "course_name": "Тестовый курс",
    "created_at": "2026-12-11T13:06:27.016Z",
    "id": 1,
    "priority": "normal",
    "status": "pending",
    "title": "Проверочная задача"
  }
}
```

Статус — пройден. Исправление по результатам этого прогона не потребовалось. Контролируемый сбой и успешный повтор подтверждены тестом 4.

## Тест 4. Откат транзакции

Исходное состояние — Активная задача, событий нет. Учебный режим сбоя включён.

Шаги — Вызвать сбой между UPDATE и INSERT, прочитать БД через другое соединение, повторить без сбоя.

Ожидаемый результат — Ошибка 503 оставляет pending и ноль событий. После повтора completed и одно событие.

Фактический результат и подтверждение

```json
{
  "test": "test_04_failure_rolls_back_and_retry_succeeds",
  "task_id": 1,
  "before": {
    "status": "pending",
    "events": []
  },
  "failure": [
    503,
    {
      "error": "Учебный сбой. Завершение задачи отменено.",
      "fields": {}
    }
  ],
  "after_failure": {
    "status": "pending",
    "events": []
  },
  "retry": {
    "archived": false,
    "completed_at": "2026-12-11T13:06:27.027Z",
    "course_id": 1,
    "course_name": "Тестовый курс",
    "created_at": "2026-12-11T13:06:27.024Z",
    "id": 1,
    "priority": "normal",
    "status": "completed",
    "title": "Проверочная задача"
  },
  "after_retry": {
    "status": "completed",
    "events": [
      {
        "task_id": 1,
        "completed_at": "2026-12-11T13:06:27.027Z"
      }
    ]
  }
}
```

Статус — пройден. Исправление по результатам этого прогона не потребовалось. Контролируемый сбой и успешный повтор подтверждены тестом 4.

## Тест 5. Повтор и два параллельных запроса

Исходное состояние — Две свежие активные задачи.

Шаги — Одну завершить дважды последовательно. Другую завершить из двух независимых клиентов одновременно.

Ожидаемый результат — Завершённая задача имеет одно событие, время первого завершения сохраняется. Оба параллельных запроса успешны.

Фактический результат и подтверждение

```json
{
  "test": "test_05_repeated_and_concurrent_completion",
  "sequential_responses": [
    {
      "archived": false,
      "completed_at": "2026-12-11T13:06:27.035Z",
      "course_id": 1,
      "course_name": "Тестовый курс",
      "created_at": "2026-12-11T13:06:27.034Z",
      "id": 1,
      "priority": "normal",
      "status": "completed",
      "title": "Последовательный повтор"
    },
    {
      "archived": false,
      "completed_at": "2026-12-11T13:06:27.035Z",
      "course_id": 1,
      "course_name": "Тестовый курс",
      "created_at": "2026-12-11T13:06:27.034Z",
      "id": 1,
      "priority": "normal",
      "status": "completed",
      "title": "Последовательный повтор"
    }
  ],
  "after_first": {
    "status": "completed",
    "events": [
      {
        "task_id": 1,
        "completed_at": "2026-12-11T13:06:27.035Z"
      }
    ]
  },
  "after_repeat": {
    "status": "completed",
    "events": [
      {
        "task_id": 1,
        "completed_at": "2026-12-11T13:06:27.035Z"
      }
    ]
  },
  "concurrent_responses": [
    [
      200,
      {
        "task": {
          "archived": false,
          "completed_at": "2026-12-11T13:06:27.039Z",
          "course_id": 1,
          "course_name": "Тестовый курс",
          "created_at": "2026-12-11T13:06:27.038Z",
          "id": 2,
          "priority": "normal",
          "status": "completed",
          "title": "Два сеанса"
        }
      }
    ],
    [
      200,
      {
        "task": {
          "archived": false,
          "completed_at": "2026-12-11T13:06:27.039Z",
          "course_id": 1,
          "course_name": "Тестовый курс",
          "created_at": "2026-12-11T13:06:27.038Z",
          "id": 2,
          "priority": "normal",
          "status": "completed",
          "title": "Два сеанса"
        }
      }
    ]
  ],
  "after_race": {
    "status": "completed",
    "events": [
      {
        "task_id": 2,
        "completed_at": "2026-12-11T13:06:27.039Z"
      }
    ]
  }
}
```

Статус — пройден. Исправление по результатам этого прогона не потребовалось. Контролируемый сбой и успешный повтор подтверждены тестом 4.

## Тест 6. Границы общей доски

Исходное состояние — Два независимых посетителя без входа, вымышленные задачи.

Шаги — Каждый создаёт задачу. Другой читает и меняет её, первый читает новое значение.

Ожидаемый результат — Общие права совпадают с описанием. Изменения видны обоим посетителям.

Фактический результат и подтверждение

```json
{
  "test": "test_06_two_visitors_share_the_board",
  "two_visitors": [
    {
      "id": 1,
      "before": "Задача посетителя А",
      "after": "Исправлено другим посетителем"
    },
    {
      "id": 2,
      "before": "Задача посетителя Б",
      "after": "Исправлено другим посетителем"
    }
  ]
}
```

Статус — пройден. Исправление по результатам этого прогона не потребовалось. Контролируемый сбой и успешный повтор подтверждены тестом 4.

## Тест 7. Миграция со старыми данными

Исходное состояние — Версия 1, курс ID=10, задачи ID=101 и 105, событие завершения.

Шаги — Сохранить старые строки, применить миграцию 2, сравнить таблицы и открыть карточки.

Ожидаемый результат — Старые поля, ID и связи совпадают. У всех старых задач priority=normal, приложение открывает их.

Фактический результат и подтверждение

```json
{
  "test": "test_07_migrate_populated_version_one",
  "before": {
    "courses": [
      {
        "id": 10,
        "name": "Старый курс"
      }
    ],
    "tasks": [
      {
        "id": 101,
        "course_id": 10,
        "title": "Старая открытая задача",
        "status": "pending",
        "archived": 0,
        "created_at": "2025-10-10 10:00:00"
      },
      {
        "id": 105,
        "course_id": 10,
        "title": "Старая запись",
        "status": "completed",
        "archived": 1,
        "created_at": "2025-10-10 10:00:00"
      }
    ],
    "events": [
      {
        "task_id": 105,
        "completed_at": "2025-10-11 13:15:00"
      }
    ]
  },
  "after": {
    "courses": [
      {
        "id": 10,
        "name": "Старый курс"
      }
    ],
    "tasks": [
      {
        "id": 101,
        "course_id": 10,
        "title": "Старая открытая задача",
        "status": "pending",
        "archived": 0,
        "created_at": "2025-10-10 10:00:00",
        "priority": "normal"
      },
      {
        "id": 105,
        "course_id": 10,
        "title": "Старая запись",
        "status": "completed",
        "archived": 1,
        "created_at": "2025-10-10 10:00:00",
        "priority": "normal"
      }
    ],
    "events": [
      {
        "task_id": 105,
        "completed_at": "2025-10-11 13:15:00"
      }
    ]
  },
  "cards": [
    {
      "archived": false,
      "completed_at": null,
      "course_id": 10,
      "course_name": "Старый курс",
      "created_at": "2025-10-10 10:00:00",
      "id": 101,
      "priority": "normal",
      "status": "pending",
      "title": "Старая открытая задача"
    },
    {
      "archived": true,
      "completed_at": "2025-10-11 13:15:00",
      "course_id": 10,
      "course_name": "Старый курс",
      "created_at": "2025-10-10 10:00:00",
      "id": 105,
      "priority": "normal",
      "status": "completed",
      "title": "Старая запись"
    }
  ]
}
```

Статус — пройден. Исправление по результатам этого прогона не потребовалось. Контролируемый сбой и успешный повтор подтверждены тестом 4.

## Тест 8. Восстановление копии

Исходное состояние — Завершённая задача с высоким приоритетом, копия до переименования.

Шаги — Создать снимок, переименовать исходную задачу, восстановить в отдельную БД и открыть второе приложение.

Ожидаемый результат — Все таблицы восстановленной БД совпадают со снимком. Первое приложение видит новое название, второе — прежнее.

Фактический результат и подтверждение

```json
{
  "test": "test_08_restore_snapshot_in_separate_application",
  "database_names": [
    "board.sqlite3",
    "snapshot.sqlite3",
    "restored.sqlite3"
  ],
  "at_backup": {
    "courses": [
      {
        "id": 1,
        "name": "Тестовый курс"
      }
    ],
    "tasks": [
      {
        "id": 1,
        "course_id": 1,
        "title": "На момент резервирования",
        "status": "completed",
        "archived": 0,
        "created_at": "2026-12-11T13:06:27.069Z",
        "priority": "high"
      }
    ],
    "events": [
      {
        "task_id": 1,
        "completed_at": "2026-12-11T13:06:27.070Z"
      }
    ]
  },
  "original_card": {
    "archived": false,
    "completed_at": "2026-12-11T13:06:27.070Z",
    "course_id": 1,
    "course_name": "Тестовый курс",
    "created_at": "2026-12-11T13:06:27.069Z",
    "id": 1,
    "priority": "high",
    "status": "completed",
    "title": "После резервирования"
  },
  "restored": {
    "courses": [
      {
        "id": 1,
        "name": "Тестовый курс"
      }
    ],
    "tasks": [
      {
        "id": 1,
        "course_id": 1,
        "title": "На момент резервирования",
        "status": "completed",
        "archived": 0,
        "created_at": "2026-12-11T13:06:27.069Z",
        "priority": "high"
      }
    ],
    "events": [
      {
        "task_id": 1,
        "completed_at": "2026-12-11T13:06:27.070Z"
      }
    ]
  },
  "restored_card": {
    "archived": false,
    "completed_at": "2026-12-11T13:06:27.070Z",
    "course_id": 1,
    "course_name": "Тестовый курс",
    "created_at": "2026-12-11T13:06:27.069Z",
    "id": 1,
    "priority": "high",
    "status": "completed",
    "title": "На момент резервирования"
  }
}
```

Статус — пройден. Исправление по результатам этого прогона не потребовалось. Контролируемый сбой и успешный повтор подтверждены тестом 4.

## Повторный запуск

Из корня проекта

```sh
.venv/bin/python -m planner verify
.venv/bin/python scripts/build_test_report.py
```

Дополнительные проверки подтвердили выключенный по умолчанию тестовый сбой, безопасное сохранение SQL-подобного текста и отказ на повреждённый JSON.
