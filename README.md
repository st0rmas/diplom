# Port Services RAG Assistant

Прототип виртуального ассистента для области портовых услуг на основе `RAG` с локальными моделями через `Ollama`, векторным поиском в `Qdrant`, служебной БД `PostgreSQL`, бэкендом на `FastAPI`, доменным `.NET`-сервисом портальных сущностей и фронтендом на `React`.

## Что умеет v1
- создавать отдельные коллекции знаний;
- загружать `PDF`, `DOCX`, `TXT` документы;
- извлекать текст, разбивать его на чанки и индексировать в `Qdrant`;
- задавать вопросы по выбранной коллекции;
- показывать источники, score и retrieval debug;
- выполнять semantic search без генерации;
- запускаться через `Docker Compose`.

## Архитектура
- `frontend/` - React + Vite интерфейс рабочего места.
- `backend/` - FastAPI API, PostgreSQL метаданные, RAG pipeline.
- `port-ops-service/` - `.NET` сервис портового домена с сущностями услуг, тарифов, сотрудников и судов.
- `postgres` - служебная база данных для коллекций, документов и статусов.
- `qdrant` - векторное хранилище для чанков документов.
- `ollama` - локальные модели для эмбеддингов и генерации.

RAG pipeline:
1. Пользователь создает коллекцию знаний.
2. Загружает документы в формате `PDF`, `DOCX`, `TXT`.
3. Бэкенд извлекает и очищает текст.
4. Текст разбивается на чанки с overlap и метаданными.
5. Эмбеддинги сохраняются в `Qdrant`.
6. При вопросе выполняется retrieval по выбранной коллекции.
7. MMR уменьшает дублирование контекста.
8. Локальная модель генерирует ответ только по найденным фрагментам.

По умолчанию для генерации и планирования используется `qwen3:8b`, для эмбеддингов - `nomic-embed-text`.
Инструкция по подключению Yandex Cloud AI Studio и модели `gpt-oss-120b` лежит в [docs/YANDEX_CLOUD_MODELS.md](docs/YANDEX_CLOUD_MODELS.md).

## Быстрый запуск
1. Создай `.env` из шаблона:

```bash
cp .env.example .env
```

2. Подними все сервисы:

```bash
docker compose up --build
```

При первом запуске `ollama-init` скачает локальные модели. Это может занять заметное время.

3. Открой:
- фронтенд: [http://localhost:4173](http://localhost:4173)
- API docs: [http://localhost:8000/docs](http://localhost:8000/docs)
- health: [http://localhost:8000/api/health](http://localhost:8000/api/health)
- доменный .NET сервис: [http://localhost:8080/health](http://localhost:8080/health)

## Как проверить руками
1. Открой `Knowledge Base`.
2. Создай коллекцию, например `Портовые регламенты`.
3. Загрузи несколько `PDF`, `DOCX` или `TXT` документов.
4. Дождись статуса `indexed`.
5. Перейди в `Workspace`.
6. Выбери коллекцию в боковой панели.
7. Задай вопрос по содержимому документов.
8. Проверь, что справа и ниже отображаются источники, score и retrieval debug.
9. В блоке `Что ушло в контекст модели` можно раскрыть реальные фрагменты, которые были отправлены в LLM после retrieval/rerank.
10. Запусти `semantic search` и убедись, что система умеет показывать найденные фрагменты даже без генерации ответа.
11. Задай вопрос, ответа на который нет в базе, и проверь, что система честно сообщает о нехватке данных.
12. На вкладке вопросов к ассистенту задай инструментальный запрос, например `Какие типы услуг есть на портале?` или `Дай мне судно Судно123`, и проверь, что ответ вернулся без RAG, через доменный сервис.

## API
Основные эндпоинты:
- `GET /api/health`
- `POST /api/collections`
- `GET /api/collections`
- `POST /api/documents/upload`
- `GET /api/documents`
- `POST /api/chat/query`
- `POST /api/search/query`

Пример создания коллекции:

```bash
curl -X POST http://localhost:8000/api/collections \
  -H "Content-Type: application/json" \
  -d '{"name":"Портовые тарифы","description":"Регламенты, тарифные правила и служебные инструкции"}'
```

Пример вопроса:

```bash
curl -X POST http://localhost:8000/api/chat/query \
  -H "Content-Type: application/json" \
  -d '{"question":"Какие документы нужны для оформления услуги?","collection_id":1,"use_rerank":true}'
```

## Локальная разработка без Docker

### Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

Для локального запуска также должны быть доступны `PostgreSQL`, `Qdrant` и `Ollama`.

## Ограничения v1
- нет авторизации и ролей;
- нет OCR для сканированных PDF;
- ориентировано на `CPU-first` сценарий;
- локальная модель `qwen3:8b` может отвечать медленно на CPU, особенно на Mac с 16 ГБ памяти;
- tool calling реализован как backend-оркестрация с intent routing, а не как нативный function calling модели.

## Идеи для следующей версии
- админка управления документами и коллекциями;
- voice input/output;
- OCR и обработка сканов;
- hybrid search и reranker на отдельной локальной модели;
- переход к agentic workflow поверх текущего RAG-ядра.
