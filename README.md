# Пять идей

Коллекция из пяти веб-приложений: общая витрина, независимые модули и Python API.
Реализованы все пять приложений: личный календарь, фабрика опросников, живой собеседник, переводчик животных и игра «От ларька до торговой сети». Ограничения каждого описаны в README модуля.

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
.venv/bin/python -m unittest discover -s apps -t . -p 'test_*.py' -v
```

Настройки: `HOST`, `PORT`, `DATA_DIR`; значения по умолчанию приведены в `config/environment.example`. Файл автоматически не загружается.
Календарь использует публичные RSS без ключей и сохраняет отдельные браузерные профили в SQLite.
Данные, адаптация и сброс описаны в [README календаря](apps/calendar/README.md) и [README фабрики опросников](apps/quizzes/README.md). Фабрика использует Wikimedia без ключей и имеет примеры с локальными изображениями для проверки без сети. [Живой собеседник](apps/companion/README.md) сохраняет переписку и память, работает в сценарном режиме без настройки и поддерживает Ollama для свободного диалога. [Переводчик животных](apps/animals/README.md) сопоставляет ручные наблюдения с проверяемыми правилами и сохраняет личную адаптацию; [торговая игра](apps/retail/README.md) сохраняет магазины, операции, автозаказы и спрос в отдельной SQLite-базе.
[Архитектура и работа в новых чатах](docs/architecture.md) · [Пять заданий](docs/applications.md) · [Проверка](docs/verification.md)
Публикация в интернете пока не выполнялась.
