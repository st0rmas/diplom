from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

from fastapi import UploadFile

from app.models import Collection, Document, DocumentStatus, IngestionJob
from app.rag.types import ChunkRecord, ExtractedSection
from app.schemas import ChatQueryRequest, SearchQueryRequest
from app.services import chat as chat_service
from app.services import documents as documents_service
from app.services.port_ops_client import PortOpsClientError
from app.services.tool_router import ToolExecution, plan_route, summarize_tool_result


class FakeDb:
    def __init__(self, collection: Collection | None):
        self.collection = collection
        self.documents: list[Document] = []
        self._next_id = 1

    def get(self, model, object_id):
        if model is Collection and self.collection and self.collection.id == object_id:
            return self.collection
        return None

    def add(self, obj):
        if isinstance(obj, (Document, IngestionJob)) and getattr(obj, "id", None) is None:
            obj.id = self._next_id
            self._next_id += 1
        if isinstance(obj, Document) and obj not in self.documents:
            self.documents.append(obj)

    def commit(self):
        return None

    def refresh(self, obj):
        return None


def make_point(score: float, text: str, vector: list[float], *, filename: str = "doc.txt"):
    return SimpleNamespace(
        score=score,
        vector=vector,
        payload={
            "document_id": 1,
            "filename": filename,
            "page": 1,
            "section": "Section",
            "text": text,
        },
    )


def test_semantic_search_returns_low_confidence_note(monkeypatch):
    settings = SimpleNamespace(retrieval_top_k=3, retrieval_fetch_k=5, minimum_context_score=0.5)

    class FakeOllama:
        def embed(self, texts):
            assert texts == ["какие документы нужны"]
            return [[0.1, 0.2, 0.3]]

    class FakeQdrant:
        def search(self, query_vector, collection_id, limit):
            assert query_vector == [0.1, 0.2, 0.3]
            assert collection_id == 7
            assert limit == 5
            return [make_point(0.31, "Найденный фрагмент", [0.2, 0.1, 0.0])]

    monkeypatch.setattr(chat_service, "get_settings", lambda: settings)
    monkeypatch.setattr(chat_service, "OllamaService", FakeOllama)
    monkeypatch.setattr(chat_service, "QdrantStore", FakeQdrant)
    monkeypatch.setattr(chat_service, "_ensure_collection_exists", lambda db, collection_id: None)

    payload = SearchQueryRequest(query="какие документы нужны", collection_id=7, top_k=None)
    result = chat_service.semantic_search(db=object(), payload=payload)

    assert result.query == payload.query
    assert len(result.results) == 1
    assert result.retrieval_debug.enough_context is False
    assert result.retrieval_debug.note == "Релевантность найденных фрагментов пока невысокая."


def test_chat_query_uses_grounded_answer_when_context_is_enough(monkeypatch):
    settings = SimpleNamespace(
        retrieval_top_k=2,
        retrieval_fetch_k=4,
        minimum_context_score=0.35,
        rerank_mode="mmr",
    )
    answer_calls = []

    class FakeOllama:
        def embed(self, texts):
            assert texts == ["Что нужно для оформления услуги?"]
            return [[1.0, 0.0]]

        def answer_question(self, question, context_blocks):
            answer_calls.append((question, context_blocks))
            return "Для оформления услуги требуется комплект документов из базы знаний."

    class FakeQdrant:
        def search(self, query_vector, collection_id, limit):
            assert query_vector == [1.0, 0.0]
            assert collection_id == 2
            assert limit == 4
            return [
                make_point(0.93, "Первый релевантный фрагмент", [1.0, 0.0]),
                make_point(0.71, "Второй релевантный фрагмент", [0.8, 0.2], filename="rules.docx"),
            ]

    monkeypatch.setattr(chat_service, "get_settings", lambda: settings)
    monkeypatch.setattr(chat_service, "OllamaService", FakeOllama)
    monkeypatch.setattr(chat_service, "QdrantStore", FakeQdrant)
    monkeypatch.setattr(chat_service, "_ensure_collection_exists", lambda db, collection_id: None)

    payload = ChatQueryRequest(question="Что нужно для оформления услуги?", collection_id=2, top_k=1, use_rerank=False)
    result = chat_service.chat_query(db=object(), payload=payload)

    assert result.answer.startswith("Для оформления услуги")
    assert result.retrieval_debug.enough_context is True
    assert result.retrieval_debug.rerank_mode in {"hybrid", "hybrid+mmr"}
    assert len(result.sources) == 1
    assert answer_calls == [("Что нужно для оформления услуги?", ["Источник 1 | Документ: doc.txt | Раздел: Section | Страница: 1\nПервый релевантный фрагмент"])]


def test_chat_query_returns_fallback_when_context_is_weak(monkeypatch):
    settings = SimpleNamespace(
        retrieval_top_k=2,
        retrieval_fetch_k=4,
        minimum_context_score=0.8,
        rerank_mode="mmr",
    )

    class FakeOllama:
        def embed(self, texts):
            return [[0.4, 0.6]]

        def answer_question(self, question, context_blocks):
            raise AssertionError("answer_question should not be called for weak context")

    class FakeQdrant:
        def search(self, query_vector, collection_id, limit):
            return [make_point(0.42, "Слабый фрагмент", [0.4, 0.5])]

    monkeypatch.setattr(chat_service, "get_settings", lambda: settings)
    monkeypatch.setattr(chat_service, "OllamaService", FakeOllama)
    monkeypatch.setattr(chat_service, "QdrantStore", FakeQdrant)
    monkeypatch.setattr(chat_service, "_ensure_collection_exists", lambda db, collection_id: None)

    payload = ChatQueryRequest(question="Есть ли сроки обработки?", collection_id=5, top_k=1, use_rerank=True)
    result = chat_service.chat_query(db=object(), payload=payload)

    assert "недостаточно данных" in result.answer
    assert result.retrieval_debug.enough_context is False
    assert result.retrieval_debug.note == "Контекста недостаточно для уверенного grounded-ответа."


def test_upload_documents_indexes_file_with_mocked_dependencies(monkeypatch, tmp_path: Path):
    settings = SimpleNamespace(
        uploads_dir=tmp_path / "uploads",
        chunk_size=120,
        chunk_overlap=20,
    )
    collection = Collection(id=3, name="Port rules", description="demo")
    db = FakeDb(collection)
    upsert_calls = []

    class FakeOllama:
        def embed(self, texts):
            assert texts == ["Фрагмент 1", "Фрагмент 2"]
            return [[0.1, 0.2], [0.3, 0.4]]

    class FakeQdrant:
        def upsert_chunks(self, embeddings, chunks, **kwargs):
            upsert_calls.append((embeddings, chunks, kwargs))

    monkeypatch.setattr(documents_service, "get_settings", lambda: settings)
    monkeypatch.setattr(documents_service, "OllamaService", FakeOllama)
    monkeypatch.setattr(documents_service, "QdrantStore", FakeQdrant)
    monkeypatch.setattr(
        documents_service,
        "extract_sections",
        lambda file_path: [ExtractedSection(text="Полный текст документа", page=None, section="Document")],
    )
    monkeypatch.setattr(
        documents_service,
        "chunk_sections",
        lambda sections, chunk_size, chunk_overlap: [
            ChunkRecord(text="Фрагмент 1", page=None, section="Document"),
            ChunkRecord(text="Фрагмент 2", page=None, section="Document"),
        ],
    )

    upload = UploadFile(filename="demo.txt", file=BytesIO(b"demo content"))
    documents, jobs = documents_service.upload_documents(db=db, collection_id=3, files=[upload])

    assert len(documents) == 1
    assert len(jobs) == 1
    assert documents[0].status == DocumentStatus.uploaded
    assert documents[0].chunks_count == 0
    assert documents[0].content_hash is not None


def test_tool_formatter_returns_vessel_flag_without_llm():
    execution = ToolExecution(
        tool_name="vessels",
        operation="get",
        arguments={"name": "Судно123"},
        data={"id": 1, "name": "Судно123", "imo": "IMO1234567", "flag": "Россия"},
        trace=[],
        resolver_candidates=[],
    )

    answer = summarize_tool_result("Какой флаг у судна Судно123?", execution)

    assert answer == "Флаг судна Судно123: Россия."


def test_tool_formatter_returns_employee_count_by_branch_without_llm():
    execution = ToolExecution(
        tool_name="employees",
        operation="count_by_branch",
        arguments={"branch_name": "СЗФ"},
        data={"branchShortName": "СЗФ", "branchFullName": "Северо-Западный филиал", "employeeCount": 5},
        trace=[],
        resolver_candidates=[],
    )

    answer = summarize_tool_result("Сколько сотрудников в филиале СЗФ?", execution)

    assert answer == "В филиале СЗФ (Северо-Западный филиал) работает 5 сотрудник(ов)."


def test_tool_formatter_explains_missing_vessel_weight_field():
    execution = ToolExecution(
        tool_name="vessels",
        operation="get",
        arguments={"name": "Судно123"},
        data={"id": 1, "name": "Судно123", "imo": "IMO1234567", "flag": "Россия"},
        trace=[],
        resolver_candidates=[],
    )

    answer = summarize_tool_result("Сколько весит судно Судно123?", execution)

    assert "вес не хранится" in answer


def test_tool_formatter_returns_service_workflow():
    execution = ToolExecution(
        tool_name="services",
        operation="workflow",
        arguments={},
        data={
            "statuses": ["Черновик", "Подготовка", "ОтправленаНаПодписание", "Подписана", "ВРаботе", "Завершена", "Отменена"],
            "transitions": [
                {"from": "Черновик", "to": ["Подготовка", "Отменена"]},
                {"from": "Подготовка", "to": ["ОтправленаНаПодписание", "Отменена"]},
            ],
        },
        trace=[],
        resolver_candidates=[],
    )

    answer = summarize_tool_result("Какой список переходов по услугам?", execution)

    assert "Основной флоу переходов по услугам" in answer
    assert "Черновик -> Подготовка, Отменена" in answer


def test_planner_routes_vessel_question_to_vessel_lookup():
    planner_output, planner_source = plan_route(
        "Какой imo у судна Судно123?",
        collection_available=False,
        allow_tools=True,
        allow_rag=True,
    )

    assert planner_source == "heuristic"
    assert planner_output.intent == "get_vessel"
    assert planner_output.arguments["name"] == "Судно123"


def test_planner_routes_service_flow_question_to_workflow():
    planner_output, planner_source = plan_route(
        "Какой список переходов по услугам, какой у них флоу и состояния?",
        collection_available=False,
        allow_tools=True,
        allow_rag=True,
    )

    assert planner_source == "heuristic"
    assert planner_output.intent == "list_service_workflow"
    assert planner_output.route == "tool_only"


def test_tool_formatter_returns_service_workflow():
    execution = ToolExecution(
        tool_name="services",
        operation="workflow",
        arguments={},
        data={
            "statuses": ["Черновик", "Подготовка", "Подписана"],
            "transitions": [
                {"from": "Черновик", "to": ["Подготовка", "Отменена"]},
                {"from": "Подготовка", "to": ["Подписана"]},
                {"from": "Подписана", "to": []},
            ],
        },
        trace=[],
        resolver_candidates=[],
    )

    answer = summarize_tool_result("Покажи флоу услуг", execution)

    assert "Статусы услуг" in answer
    assert "Основной флоу переходов по услугам" in answer
    assert "- Черновик -> Подготовка, Отменена" in answer


def test_chat_query_returns_backend_error_for_forbidden_transition(monkeypatch):
    class FakeExecution:
        pass

    monkeypatch.setattr(
        chat_service,
        "plan_route",
        lambda question, collection_available, allow_tools, allow_rag: (
            SimpleNamespace(
                route="tool_only",
                intent="transition_service",
                reason="test",
                confidence=1.0,
                arguments={"name": "Услуга1", "target_status": "Завершена"},
            ),
            "heuristic",
        ),
    )
    monkeypatch.setattr(
        chat_service,
        "execute_tool_chain",
        lambda plan: (_ for _ in ()).throw(
            PortOpsClientError(
                "Переход из состояния 'Черновик' в 'Завершена' запрещён. Допустимые статусы: Подготовка, Отменена",
                status_code=400,
                payload={"allowedStatuses": ["Подготовка", "Отменена"]},
            )
        ),
    )

    payload = ChatQueryRequest(question="Переведи услугу Услуга1 в статус Завершена", collection_id=None)

    try:
        chat_service.chat_query(db=object(), payload=payload)
    except Exception as exc:
        assert "Допустимые статусы" in str(exc.detail)
    else:
        raise AssertionError("Expected HTTPException for forbidden transition")
