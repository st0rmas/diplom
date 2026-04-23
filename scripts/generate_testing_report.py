from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
REPORTS_DIR = ROOT / "reports"
DOCX_PATH = REPORTS_DIR / "Сенин_АР_ИУК4_82Б_2026_Тестирование_и_отладка_программного_обеспечения.docx"
MD_PATH = REPORTS_DIR / "Сенин_АР_ИУК4_82Б_2026_Тестирование_и_отладка_программного_обеспечения.md"


TEST_RESULTS = [
    ("TC-01", "chunk_sections сохраняет метаданные page/section", "Изолированный модульный тест", "Пройден"),
    ("TC-02", "chunk_sections разбивает большой текст на несколько чанков", "Изолированный модульный тест", "Пройден"),
    ("TC-03", "extract_sections корректно извлекает текст из TXT", "Изолированный модульный тест", "Пройден"),
    ("TC-04", "semantic_search возвращает note при низкой релевантности", "Mock Ollama + Mock Qdrant", "Пройден"),
    ("TC-05", "chat_query вызывает grounded-answer при достаточном контексте", "Mock Ollama + Mock Qdrant", "Пройден"),
    ("TC-06", "chat_query выдает безопасный fallback при слабом контексте", "Mock Ollama + Mock Qdrant", "Пройден"),
    ("TC-07", "upload_documents индексирует файл и обновляет статус документа", "Mock DB + Mock Ollama + Mock Qdrant", "Пройден"),
]


COMPLEXITY_ROWS = [
    ("chunk_sections", "Цикл по секциям", "2"),
    ("_chunk_text", "Проверка пустого ввода, цикл по абзацам, ветвления по размеру чанка", "7"),
    ("_split_large_paragraph", "Разбор предложений, ветвления по размеру, цикл по длинным строкам", "8"),
    ("_apply_overlap", "Проверка overlap и цикл по соседним чанкам", "3"),
    ("semantic_search", "Линейный сценарий без ветвлений", "1"),
    ("chat_query", "Выбор режима rerank и выбор ветви ответа", "3"),
    ("upload_documents", "Проверка коллекции, цикл по файлам, валидация, проверка sections/chunks", "5"),
]


GRAPH_BLOCKS = [
    (
        "Функция chunk_sections",
        """1. Начало
2. Получение очередной секции
3. Вызов _chunk_text(...)
4. Добавление чанков в результирующий список
5. Есть еще секции? да -> 2, нет -> 6
6. Возврат результата
Цикломатическая сложность V(G) = 2""",
    ),
    (
        "Функция chat_query",
        """1. Начало
2. Проверка существования коллекции
3. Построение query embedding
4. Поиск в Qdrant
5. use_rerank и режим mmr? да -> 6, нет -> 7
6. Применение MMR
7. Обрезка результатов top_k
8. Контекста достаточно? да -> 9, нет -> 10
9. Генерация grounded-answer через Ollama
10. Возврат fallback-сообщения
11. Формирование ответа API
Цикломатическая сложность V(G) = 3""",
    ),
    (
        "Функция upload_documents",
        """1. Начало
2. Коллекция существует? нет -> ошибка 404, да -> 3
3. Инициализация настроек и внешних сервисов
4. Цикл по загруженным файлам
5. Расширение поддерживается? нет -> ошибка 400, да -> 6
6. Сохранение файла и создание записи Document
7. Извлечение секций
8. Секции получены? нет -> failed, да -> 9
9. Построение чанков
10. Чанки построены? нет -> failed, да -> 11
11. Генерация embedding и upsert в Qdrant
12. Обновление статуса indexed
13. Есть еще файлы? да -> 4, нет -> 14
14. Возврат результата
Цикломатическая сложность V(G) = 5""",
    ),
]


TEST_CASES = [
    (
        "TC-04",
        "Проверка слабой релевантности semantic_search",
        "query='какие документы нужны', collection_id=7; mocked score=0.31",
        "В ответе retrieval_debug.enough_context=False и note='Semantic search confidence is low.'",
    ),
    (
        "TC-05",
        "Проверка grounded-answer в chat_query",
        "question='Что нужно для оформления услуги?', collection_id=2; mocked score=0.93",
        "Вызывается answer_question(...), возвращается осмысленный ответ и источник",
    ),
    (
        "TC-06",
        "Проверка fallback-ответа в chat_query",
        "question='Есть ли сроки обработки?', collection_id=5; mocked score=0.42 при пороге 0.8",
        "Система не вызывает генерацию ответа и возвращает сообщение о недостатке релевантных данных",
    ),
    (
        "TC-07",
        "Проверка upload_documents",
        "collection_id=3, файл demo.txt, extract_sections/chunk_sections/embed/upsert замоканы",
        "Документ получает статус indexed, chunks_count=2, error_message=None",
    ),
]


PYTEST_OUTPUT = """============================== 7 passed in 0.85s =============================="""


def set_default_style(document: Document) -> None:
    style = document.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(12)


def add_title_page(document: Document) -> None:
    lines = [
        "Министерство науки и высшего образования Российской Федерации",
        "Калужский филиал федерального государственного автономного образовательного учреждения высшего образования",
        "«Московский государственный технический университет имени Н.Э. Баумана",
        "(национальный исследовательский университет)»",
        "(КФ МГТУ им. Н.Э. Баумана)",
        "",
        "ФАКУЛЬТЕТ ИУК Информатика и управление",
        "КАФЕДРА ИУК4 Программное обеспечение ЭВМ, информационные технологии",
        "",
        "ЛАБОРАТОРНАЯ РАБОТА",
        "«МОДУЛЬНОЕ ТЕСТИРОВАНИЕ»",
        "по дисциплине: «Тестирование и отладка программного обеспечения»",
        "",
        "Выполнил: студент группы ИУК4-82Б",
        "Сенин А.Р.",
        "",
        "Проверил: ____________________",
        "",
        "Калуга, 2026",
    ]

    for line in lines:
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(line)
        run.font.name = "Times New Roman"
        run.font.size = Pt(12)
        if line in {"ЛАБОРАТОРНАЯ РАБОТА", "«МОДУЛЬНОЕ ТЕСТИРОВАНИЕ»"}:
            run.bold = True

    document.add_page_break()


def add_heading(document: Document, text: str, level: int = 1) -> None:
    paragraph = document.add_paragraph()
    run = paragraph.add_run(text)
    run.bold = True
    run.font.name = "Times New Roman"
    run.font.size = Pt(14 if level == 1 else 12)


def add_paragraph(document: Document, text: str) -> None:
    paragraph = document.add_paragraph(text)
    paragraph.paragraph_format.first_line_indent = Inches(0.3)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY


def add_code_block(document: Document, text: str) -> None:
    for line in text.splitlines():
        paragraph = document.add_paragraph()
        run = paragraph.add_run(line)
        run.font.name = "Courier New"
        run.font.size = Pt(10)


def add_table(document: Document, headers: list[str], rows: list[tuple[str, ...]]) -> None:
    table = document.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    for index, header in enumerate(headers):
        table.rows[0].cells[index].text = header
    for row in rows:
        cells = table.add_row().cells
        for index, value in enumerate(row):
            cells[index].text = value


def build_docx() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    document = Document()
    set_default_style(document)
    add_title_page(document)

    add_heading(document, "1. Цель и задачи работы")
    add_paragraph(
        document,
        "Цель работы состоит в формировании практических навыков модульного тестирования программного обеспечения "
        "на примере разработанной курсовой системы Port Services RAG Assistant.",
    )
    add_paragraph(
        document,
        "В рамках работы были проанализированы ключевые модули серверной части системы, выделены функции с ветвящейся "
        "логикой, рассчитаны их цикломатические сложности, подготовлены тестовые случаи и выполнено модульное тестирование.",
    )

    add_heading(document, "2. Краткая характеристика тестируемой системы")
    add_paragraph(
        document,
        "Тестируемая система представляет собой прототип виртуального ассистента для области портовых услуг на основе "
        "RAG-подхода. Архитектура решения включает FastAPI-бэкенд, React-фронтенд, векторный поиск в Qdrant и локальные "
        "LLM/embedding-модели через Ollama.",
    )
    add_paragraph(
        document,
        "Для целей модульного тестирования были выбраны функции обработки документов, разбиения текста на чанки, "
        "поиска релевантных фрагментов и формирования ответа пользователю.",
    )

    add_heading(document, "3. Обзор модулей")
    add_table(
        document,
        ["Модуль", "Назначение"],
        [
            ("backend/app/rag/chunking.py", "Разбиение извлеченного текста на чанки с overlap и сохранением метаданных."),
            ("backend/app/rag/extractors.py", "Извлечение текста из PDF, DOCX и TXT."),
            ("backend/app/services/chat.py", "Семантический поиск и генерация ответа по найденному контексту."),
            ("backend/app/services/documents.py", "Загрузка, обработка и индексация документов."),
        ],
    )

    add_heading(document, "4. Графы управления и цикломатическая сложность")
    add_paragraph(
        document,
        "Оценка цикломатической сложности была выполнена вручную по числу предикатных узлов. Для отчета выбраны "
        "функции, содержащие основную прикладную логику и ветвления.",
    )
    add_table(document, ["Функция", "Основные ветвления", "V(G)"], COMPLEXITY_ROWS)
    for title, graph in GRAPH_BLOCKS:
        add_paragraph(document, title)
        add_code_block(document, graph)

    add_heading(document, "5. Тестовые случаи")
    add_table(document, ["ID", "Проверяемый сценарий", "Входные данные", "Ожидаемый результат"], TEST_CASES)

    add_heading(document, "6. Реализация тестов")
    add_paragraph(
        document,
        "В проекте уже присутствовали базовые тесты `test_chunking.py` и `test_extractors.py`. Для расширения покрытия "
        "был добавлен файл `backend/tests/test_services.py`, в котором проверяются сценарии с изоляцией внешних "
        "зависимостей через mock-объекты.",
    )
    add_paragraph(
        document,
        "В тестах были замоканы следующие компоненты: OllamaService, QdrantStore, взаимодействие с БД и загрузка файла. "
        "Такой подход позволяет проверить внутреннюю логику модулей без необходимости поднимать внешнюю инфраструктуру.",
    )
    add_code_block(
        document,
        "Основные добавленные тесты:\n"
        "- test_semantic_search_returns_low_confidence_note\n"
        "- test_chat_query_uses_grounded_answer_when_context_is_enough\n"
        "- test_chat_query_returns_fallback_when_context_is_weak\n"
        "- test_upload_documents_indexes_file_with_mocked_dependencies",
    )

    add_heading(document, "7. Результаты выполнения тестов")
    add_table(document, ["ID", "Сценарий", "Способ проверки", "Статус"], TEST_RESULTS)
    add_code_block(document, f"Pytest output:\n{PYTEST_OUTPUT}")

    add_heading(document, "8. Вывод")
    add_paragraph(
        document,
        "В ходе лабораторной работы было выполнено модульное тестирование ключевых функций серверной части курсовой "
        "системы. Для наиболее важных модулей были построены текстовые графы управления, рассчитаны цикломатические "
        "сложности и подготовлены тестовые случаи.",
    )
    add_paragraph(
        document,
        "По итогам выполнения тестов получен результат 7/7 успешных проверок. Использование mock-объектов позволило "
        "изолировать внешние зависимости и продемонстрировать корректность логики модулей поиска, ответа и индексации "
        "документов даже без запуска полной инфраструктуры.",
    )

    document.save(DOCX_PATH)


def build_markdown() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Лабораторная работа «Модульное тестирование»",
        "",
        "Студент: Сенин А.Р.",
        "Группа: ИУК4-82Б",
        "",
        "## Цель работы",
        "",
        "Провести модульное тестирование ключевых модулей курсовой системы Port Services RAG Assistant.",
        "",
        "## Выбранные модули",
        "",
        "- `backend/app/rag/chunking.py`",
        "- `backend/app/rag/extractors.py`",
        "- `backend/app/services/chat.py`",
        "- `backend/app/services/documents.py`",
        "",
        "## Цикломатическая сложность",
        "",
        "| Функция | V(G) |",
        "|---|---:|",
    ]
    lines.extend([f"| `{name}` | {value} |" for name, _, value in COMPLEXITY_ROWS])
    lines.extend(
        [
            "",
            "## Результаты тестирования",
            "",
            "| ID | Сценарий | Статус |",
            "|---|---|---|",
        ]
    )
    lines.extend([f"| {test_id} | {scenario} | {status} |" for test_id, scenario, _, status in TEST_RESULTS])
    lines.extend(
        [
            "",
            "## Итог",
            "",
            "Все 7 тестов были успешно выполнены. Для внешних зависимостей использовались mock-объекты.",
            "",
            "```text",
            PYTEST_OUTPUT,
            "```",
            "",
        ]
    )
    MD_PATH.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    build_docx()
    build_markdown()
    print(DOCX_PATH)
    print(MD_PATH)
