from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models import DocumentStatus, IngestionJobStatus


class CollectionCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)


class CollectionRead(BaseModel):
    id: int
    name: str
    description: str | None
    created_at: datetime
    document_count: int

    model_config = {"from_attributes": True}


class DocumentRead(BaseModel):
    id: int
    collection_id: int
    filename: str
    original_name: str
    mime_type: str
    status: DocumentStatus
    chunks_count: int
    error_message: str | None
    content_hash: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class IngestionJobRead(BaseModel):
    id: int
    collection_id: int
    document_id: int
    status: IngestionJobStatus
    stage: str
    progress: float
    message: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None

    model_config = {"from_attributes": True}


class UploadResponse(BaseModel):
    documents: list[DocumentRead]
    jobs: list[IngestionJobRead]


class SourceItem(BaseModel):
    document_id: int
    filename: str
    page: int | None = None
    section: str | None = None
    chunk_text: str
    score: float


class RetrievalDebug(BaseModel):
    fetch_k: int
    returned_k: int
    rerank_mode: str
    scores: list[float]
    enough_context: bool
    dense_candidates: int = 0
    lexical_hits: int = 0
    fusion_mode: str = "dense"
    coverage: float = 0.0
    context_preview: list[str] = Field(default_factory=list)
    note: str | None = None


class ChatQueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=4000)
    collection_id: int | None = None
    assistant_mode: str = Field(default="auto", max_length=40)
    allow_tools: bool = True
    allow_rag: bool = True
    top_k: int | None = Field(default=None, ge=1, le=20)
    use_rerank: bool = True


class PlannerEntity(BaseModel):
    type: str
    value: str


class PlannerOutput(BaseModel):
    route: str = "clarify"
    intent: str = "unknown"
    entities: list[PlannerEntity] = Field(default_factory=list)
    arguments: dict[str, Any] = Field(default_factory=dict)
    confidence: float = 0.0
    fallback_policy: str = "none"
    reason: str | None = None


class ToolDebug(BaseModel):
    used: bool
    tool_name: str | None = None
    operation: str | None = None
    note: str | None = None
    llm_used: bool = False
    llm_input_preview: list[str] = Field(default_factory=list)
    resolver_candidates: list[str] = Field(default_factory=list)
    tool_trace: list[str] = Field(default_factory=list)
    fallback_used: bool = False


class RouteDebug(BaseModel):
    route: str
    reason: str | None = None
    confidence: float = 0.0
    planner_output: PlannerOutput | None = None
    pre_router: str | None = None


class ChatQueryResponse(BaseModel):
    answer: str
    sources: list[SourceItem]
    retrieval_debug: RetrievalDebug
    tool_debug: ToolDebug | None = None
    route_debug: RouteDebug
    clarification_needed: bool = False
    clarification_options: list[str] = Field(default_factory=list)


class SearchQueryRequest(BaseModel):
    query: str = Field(min_length=2, max_length=4000)
    collection_id: int
    top_k: int | None = Field(default=None, ge=1, le=20)


class SearchQueryResponse(BaseModel):
    query: str
    results: list[SourceItem]
    retrieval_debug: RetrievalDebug


class HealthResponse(BaseModel):
    status: str
    services: dict[str, Any]
