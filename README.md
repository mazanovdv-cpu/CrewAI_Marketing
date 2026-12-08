# Marketing Crew

Упрощённая система контент-плана: пользователь пишет задачу в чат, команда из четырёх агентов CrewAI по очереди собирает план и тексты, а интерфейс показывает ход работы и готовый результат.

## Стек

- Python 3.12, FastAPI, CrewAI 1.15.40
- Модель через ProxyAPI: клиент `langchain_openai.ChatOpenAI` задаёт ключ, `base_url` и имя модели. Агенты CrewAI 1.15 вызывают тот же endpoint через `crewai.LLM` (`custom_openai=True`), потому что `Agent.llm` принимает только свой класс LLM
- Фронтенд: HTML, CSS, JavaScript без фреймворков. Ответ `POST /api/chat` — поток SSE
- Запуск: Docker Compose (`compose.yaml`), сервисы `backend` и `frontend`

## Установка и запуск

Нужны Docker и Docker Compose v2. Из корня проекта:

```bash
cp .env.example .env
```

В `.env` заполнить ключ и при необходимости адрес и модель. Затем:

```bash
docker compose up --build
```

Интерфейс: [http://127.0.0.1:8080](http://127.0.0.1:8080). Порт опубликован только на localhost.

Остановка без удаления данных (отдельных томов у проекта нет, история чата всё равно только в памяти процесса):

```bash
docker compose down
```

Локально без Docker, в уже созданном `.venv`:

```bash
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --app-dir backend --reload --port 8000
```

Фронтенд тогда нужно открывать отдельно, а запросы слать на `http://127.0.0.1:8000`. В Compose их проксирует nginx.

## Как устроен запрос

Один запрос пользователя запускает один последовательный Crew (`Process.sequential`):

1. Креативщик собирает план (дата, время, тема, формат).
2. Копирайтер пишет тексты по этому плану.
3. Редактор вычитывает и собирает единый Markdown.
4. Маркетолог пишет короткий ответ в чат.

В CrewAI у одной Task один агент, поэтому цепочка — это четыре Task в одном Crew. История диалога и прошлый результат передаются в каждую задачу. Документ редактора попадает на панель «Результат», ответ маркетолога — в чат.

Шаги агентов идут на фронтенд событиями SSE. Промежуточные шаги перехватывает `step_callback`, старт и завершение роли — обработчики шины событий CrewAI. Буфер — `asyncio.Queue`: коллбэки из рабочего потока кладут в неё события через `call_soon_threadsafe`, а async-генератор FastAPI отдаёт их клиенту.

## Структура

```
.
├── compose.yaml
├── .env.example
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py        # POST /api/chat, GET /api/state, POST /api/reset
│       ├── crew.py        # агенты и последовательные задачи
│       ├── llm.py         # ProxyAPI
│       ├── progress.py    # step_callback и очередь логов
│       └── store.py       # история чата в памяти
└── frontend/
    ├── Dockerfile
    ├── nginx.conf
    ├── index.html
    ├── styles.css
    └── app.js
```

## Конфигурация

Файл `.env` в корне (в git не коммитить):

- `PROXYAPI_KEY` — ключ ProxyAPI. Для локальной Ollama можно не задавать.
- `PROXYAPI_BASE_URL` — для ProxyAPI это `https://api.proxyapi.ru/v1`. Для Ollama на этой машине: `http://host.docker.internal:11434/v1`.
- `MODEL_NAME` — идентификатор модели. У ProxyAPI он с вендором, например `deepseek/deepseek-v4-flash`. У Ollama это имя из `ollama list`, например `hf.co/DICPlay/RusMind-Sokol-4.7:Q4_K_M`.

## Внешние сервисы

Запросы модели идут на `PROXYAPI_BASE_URL`. Это либо ProxyAPI, либо Ollama на компьютере. Ollama должна быть запущена и слушать порт 11434. История чата хранится в памяти backend и пропадает после перезапуска контейнера.
