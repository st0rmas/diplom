# Подключение Yandex Cloud AI Studio к PortMind

Этот проект уже умеет разделять роли моделей:

- `planner_model` выбирает маршрут запроса: инструменты, RAG, смешанный режим, уточнение или отказ вне домена.
- `answer_model` формирует финальный ответ пользователю.
- `embedding_model` считает эмбеддинги для документов и запросов.

По умолчанию все работает локально через Ollama. Для экспериментов можно переключить только planner, только answer или обе роли на Yandex Cloud.

## Модель gpt-oss-120b

Для модели уровня `gpt-oss-120b` используется OpenAI-compatible endpoint Yandex Cloud AI Studio:

```text
https://llm.api.cloud.yandex.net/v1/chat/completions
```

URI модели:

```text
gpt://<folder_id>/gpt-oss-120b/latest
```

Если указать в `.env` короткое имя `gpt-oss-120b/latest`, backend сам соберет URI через `YANDEX_CLOUD_FOLDER_ID`.

## Настройка `.env`

Минимальный вариант, когда и planner, и answer работают через Yandex Cloud:

```dotenv
PLANNER_PROVIDER=yandex_cloud
PLANNER_MODEL=gpt-oss-120b/latest
ANSWER_PROVIDER=yandex_cloud
ANSWER_MODEL=gpt-oss-120b/latest

YANDEX_CLOUD_API_URL=https://llm.api.cloud.yandex.net/v1/chat/completions
YANDEX_CLOUD_API_KEY=<ваш_API_ключ>
YANDEX_CLOUD_FOLDER_ID=<идентификатор_каталога>
YANDEX_CLOUD_PROJECT_ID=<идентификатор_каталога>
YANDEX_CLOUD_MAX_TOKENS=2000
```

Более экономный вариант: оставить planner локальным, а финальные ответы отправлять в облако:

```dotenv
PLANNER_PROVIDER=ollama
PLANNER_MODEL=qwen3:8b
ANSWER_PROVIDER=yandex_cloud
ANSWER_MODEL=gpt-oss-120b/latest
```

Для RAG эмбеддинги лучше пока оставить локальными:

```dotenv
EMBEDDING_PROVIDER=ollama
EMBEDDING_MODEL=nomic-embed-text
```

## Перезапуск

После изменения `.env` перезапусти backend:

```bash
docker compose up --build backend
```

Или полностью:

```bash
docker compose up --build
```

## Как проверить

1. Открой Swagger FastAPI: `http://localhost:8000/docs`.
2. Выполни `GET /api/health`.
3. Задай инструментальный вопрос: `Какие типы услуг есть на портале?`
4. Задай RAG-вопрос по загруженной коллекции документов.
5. В ответе проверь `route_debug`, `tool_debug`, `retrieval_debug` и `context_preview`.

## Как не перегрузить контекст

Большая модель не означает, что нужно отправлять ей все подряд. В PortMind используется intent routing:

- запросы про сущности портального сервиса идут в tools без RAG-контекста;
- вопросы по документам идут в RAG без каталога всех инструментов;
- смешанный режим используется только когда реально нужны оба источника;
- вне домена запрос отклоняется до вызова дорогой модели.

Это снижает путаницу модели, ускоряет ответы и уменьшает стоимость облачного inference.
