# Учебный планировщик

Студенты ведут общую доску задач по курсам. Выберите курс, создайте задачу, откройте её и уточните название или приоритет. Когда работа готова, отметьте задачу выполненной. Уберите её в архив, чтобы освободить основной список. Карточка и история завершения останутся доступны.

Все посетители доски могут читать и менять общие задачи. Для занятий используйте вымышленные курсы и задания. Доска рассчитана на локальную работу: учётных записей, личных списков и закрытых групп в ней нет. Завершение задачи однократное.

## Получение рабочей версии из Git

Сдаваемая версия доступна в переносимом Git-пакете `planner.bundle`. Откройте каталог, в котором он лежит, и выполните:

```sh
git clone planner.bundle tetrad
cd tetrad
git log -1 --oneline
```

Команда `git log` покажет коммит полученной версии. Если вы открыли распакованный проект с README и каталогом `planner`, переходите сразу к запуску.

## Первый запуск

Нужны Python 3.9 или новее с модулем SQLite, `venv` и браузер. Команды для macOS и Linux выполняются из корня проекта. При первом запуске нужен доступ к источнику Python-пакетов.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m planner init-db
.venv/bin/python -m planner seed
.venv/bin/python -m planner run --port 5050
```

Откройте [локальную доску](http://127.0.0.1:5050). Команда `init-db` создаёт или обновляет схему, `seed` загружает учебные данные. Для остановки нажмите Ctrl+C. При следующем запуске достаточно повторить команду `run` из того же каталога. Данные хранятся в файле `instance/planner.sqlite3`.

## Настройки

Образец настроек — `.env.example`. Передавайте параметры через окружение оболочки: приложение само не загружает файл `.env`. Путь к БД задаёт `PLANNER_DATABASE`. Чтобы все команды текущего терминала работали с отдельной базой, перед ними выполните:

```sh
export PLANNER_DATABASE="$PWD/instance/practice.sqlite3"
```

Чтобы вернуться к стандартной базе, выполните `unset PLANNER_DATABASE`. Параметр `PLANNER_ALLOW_TEST_FAILURES=1` включает контролируемую ошибку завершения задачи для учебной демонстрации. Обычный запуск работает с выключенным режимом сбоев. Образец конфигурации не требует паролей или токенов.

## Обновление и резервная копия

Перед изменением схемы сделайте копию текущей БД. Выберите свободное имя для каждого снимка. Команды копирования и восстановления требуют нового файла назначения.

```sh
mkdir -p instance/backups
.venv/bin/python -m planner backup instance/backups/before-migration.sqlite3
.venv/bin/python -m planner migrate
```

Для проверки восстановите снимок в отдельный файл. Если снимок сделан на старой версии схемы, команда `migrate` после восстановления подготовит файл для текущей версии приложения.

```sh
.venv/bin/python -m planner restore instance/backups/before-migration.sqlite3 instance/recovered.sqlite3
PLANNER_DATABASE="$PWD/instance/recovered.sqlite3" .venv/bin/python -m planner migrate
PLANNER_DATABASE="$PWD/instance/recovered.sqlite3" .venv/bin/python -m planner run --port 5051
```

Откройте [восстановленную доску](http://127.0.0.1:5051). Сравните с состоянием на момент снимка: курс, название, приоритет и статус контрольной задачи. Если после снимка исходную задачу переименовали, на порте 5051 должно сохраниться прежнее название.

В комплект также входит готовый снимок [teaching.sqlite3](backups/teaching.sqlite3). Чтобы запустить его отдельно, из корня проекта выполните:

```sh
.venv/bin/python -m planner restore backups/teaching.sqlite3 instance/recovered-teaching.sqlite3
PLANNER_DATABASE="$PWD/instance/recovered-teaching.sqlite3" .venv/bin/python -m planner run --port 5051
```

## Проверка и защита

```sh
.venv/bin/python -m planner verify --output evidence/verification.txt
.venv/bin/python scripts/build_test_report.py
.venv/bin/python scripts/verify_query_plan.py > evidence/query-plan.json
.venv/bin/python scripts/check_process_restart.py > evidence/process-restart.json
```

Команда `verify` выполняет обязательные проверки на отдельных учебных БД. Следующая команда формирует [отчёт по восьми тест-кейсам](evidence/test-report.md) с исходным состоянием, шагами, ожидаемым результатом и фактическими записями. Два самостоятельных скрипта сохраняют [сравнение планов запроса](evidence/query-plan.json) и [подтверждение перезапуска процесса](evidence/process-restart.json) с разными PID и одной сохранённой карточкой.

Для показа интерфейса пройдите основной сценарий в браузере. Затем заполните форму, остановите сервер в терминале и отправьте форму. Проверьте сообщение об ошибке и сохранность введённого названия. Запустите сервер снова и повторите сохранение в той же вкладке.

Описание связей, проверка миграции со старыми записями и демонстрация отката приведены в [разборе данных и надёжности](docs/data-and-reliability.md).

В [материалах для защиты](docs/ai-and-demo.md) собраны промпты и сценарий выступления.
