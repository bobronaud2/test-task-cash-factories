# Пять идей

Коллекция из пяти веб-приложений: общая витрина, независимые модули и Python API.
Сейчас готовы каркас и навигация; предметные сценарии ещё не реализованы.

## Запуск

Нужны Python 3.12+ и Node.js 22.12+.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements-dev.lock
npm ci --ignore-scripts
.venv/bin/python -m backend
```

В другом терминале: `npm run dev`. Открыть http://localhost:5173.
Docker: `docker compose up --build`, затем http://localhost:8080.

## Проверка

```sh
npm run check
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/python -m unittest discover -s tests -v
```

Настройки: `HOST`, `PORT`, `DATA_DIR`; значения по умолчанию приведены в `config/environment.example`. Файл автоматически не загружается.
В каркасе нет внешних сервисов, ключей и пользовательских данных. Сброс не требуется.
Будущие данные — отдельная SQLite-база для каждого приложения; адаптация, источники и сброс описаны в локальных требованиях.
[Архитектура и работа в новых чатах](docs/architecture.md) · [Пять заданий](docs/applications.md) · [Проверка](docs/verification.md)
Публикация в интернете и предметная реализация не входят в текущую итерацию.
