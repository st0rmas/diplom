from __future__ import annotations

import logging
from time import perf_counter
import requests
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.llm import LLMService
from app.models import Collection
from app.rag.ollama_client import OllamaService
from app.rag.qdrant_store import QdrantStore
from app.rag.retrieval import (
    apply_hybrid_ranking,
    assess_context_strength,
    build_context_blocks,
    build_context_preview,
    build_retrieval_debug,
    deduplicate_points,
    mmr_select,
    points_to_sources,
)
from app.schemas import (
    ChatQueryRequest,
    ChatQueryResponse,
    PlannerOutput,
    RetrievalDebug,
    RouteDebug,
    SearchQueryRequest,
    SearchQueryResponse,
    ToolDebug,
)
from app.services.port_ops_client import PortOpsClientError
from app.services.tool_router import build_clarification_options, build_tool_summary, execute_tool_chain, plan_route
from app.services.port_ops_client import PortOpsClientError


logger = logging.getLogger("portmind.chat")


def semantic_search(db: Session, payload: SearchQueryRequest) -> SearchQueryResponse:
    started = perf_counter()
    logger.info("semantic_search.start collection_id=%s query=%r", payload.collection_id, payload.query[:200])
    _ensure_collection_exists(db, payload.collection_id)
    settings = get_settings()
    llm = OllamaService()
    qdrant = QdrantStore()

    top_k = payload.top_k or settings.retrieval_top_k
    fetch_k = max(top_k, settings.retrieval_fetch_k)
    query_vector = llm.embed([payload.query])[0]
    dense_points = qdrant.search(query_vector, payload.collection_id, fetch_k)
    fused = apply_hybrid_ranking(payload.query, deduplicate_points(dense_points))
    selected = fused[:top_k]
    enough_context, coverage = assess_context_strength(selected)

    response = SearchQueryResponse(
        query=payload.query,
        results=points_to_sources(selected),
        retrieval_debug=build_retrieval_debug(
            selected,
            fetch_k=fetch_k,
            rerank_mode="hybrid-search",
            enough_context=enough_context,
            note=None if enough_context else "Релевантность найденных фрагментов пока невысокая.",
            dense_candidates=len(dense_points),
            lexical_hits=len(selected),
            fusion_mode="dense+lexical",
            coverage=coverage,
        ),
    )
    logger.info(
        "semantic_search.done collection_id=%s results=%s elapsed=%.2fs",
        payload.collection_id,
        len(response.results),
        perf_counter() - started,
    )
    return response


def chat_query(db: Session, payload: ChatQueryRequest) -> ChatQueryResponse:
    started = perf_counter()
    logger.info(
        "chat_query.start collection_id=%s allow_tools=%s allow_rag=%s question=%r",
        payload.collection_id,
        payload.allow_tools,
        payload.allow_rag,
        payload.question[:200],
    )
    collection_available = payload.collection_id is not None
    planner_started = perf_counter()
    planner_output, planner_source = plan_route(
        payload.question,
        collection_available=collection_available,
        allow_tools=payload.allow_tools,
        allow_rag=payload.allow_rag,
    )
    if not isinstance(planner_output, PlannerOutput):
        planner_output = PlannerOutput.model_validate(planner_output.__dict__ if hasattr(planner_output, "__dict__") else planner_output)
    route_debug = RouteDebug(
        route=planner_output.route,
        reason=planner_output.reason,
        confidence=planner_output.confidence,
        planner_output=planner_output,
        pre_router=planner_source,
    )
    logger.info(
        "chat_query.route route=%s intent=%s source=%s confidence=%.2f planner_elapsed=%.2fs",
        planner_output.route,
        planner_output.intent,
        planner_source,
        planner_output.confidence,
        perf_counter() - planner_started,
    )

    if planner_output.route == "reject_out_of_domain":
        return ChatQueryResponse(
            answer=(
                "Я PortMind и работаю только с вопросами по портовым услугам, документам базы знаний "
                "и данным портального сервиса. Задайте, пожалуйста, вопрос в этой предметной области."
            ),
            sources=[],
            retrieval_debug=_empty_retrieval_debug("Запрос отклонён как вне домена."),
            tool_debug=ToolDebug(used=False, note="Вне домена", llm_used=False),
            route_debug=route_debug,
            clarification_needed=False,
            clarification_options=[],
        )

    if planner_output.route == "clarify":
        return ChatQueryResponse(
            answer="Сейчас я не могу уверенно определить, как правильно обработать этот запрос. Попробуйте переформулировать его точнее.",
            sources=[],
            retrieval_debug=_empty_retrieval_debug("Маршрут запроса определён неуверенно."),
            tool_debug=ToolDebug(used=False, note="Не удалось уверенно определить маршрут", llm_used=False),
            route_debug=route_debug,
            clarification_needed=False,
            clarification_options=[],
        )

    tool_answer: str | None = None
    tool_debug = ToolDebug(used=False)
    tool_failed = False

    if planner_output.route in {"tool_only", "tool_plus_rag"} and payload.allow_tools:
        try:
            tool_started = perf_counter()
            tool_execution = execute_tool_chain(planner_output)
            tool_summary = build_tool_summary(payload.question, tool_execution)
            tool_answer = tool_summary.answer
            tool_debug = ToolDebug(
                used=True,
                tool_name=tool_execution.tool_name,
                operation=tool_execution.operation,
                note="Ответ сформирован на основе доменного инструмента",
                llm_used=tool_summary.llm_used,
                llm_input_preview=tool_summary.llm_input_preview,
                resolver_candidates=tool_execution.resolver_candidates,
                tool_trace=tool_execution.trace,
                fallback_used=False,
            )
            if planner_output.route == "tool_only":
                logger.info(
                    "chat_query.tool_only.done tool=%s operation=%s elapsed=%.2fs total=%.2fs",
                    tool_execution.tool_name,
                    tool_execution.operation,
                    perf_counter() - tool_started,
                    perf_counter() - started,
                )
                return ChatQueryResponse(
                    answer=tool_answer,
                    sources=[],
                    retrieval_debug=_empty_retrieval_debug("Ответ получен через tool calling."),
                    tool_debug=tool_debug,
                    route_debug=route_debug,
                    clarification_needed=False,
                    clarification_options=[],
                )
        except PortOpsClientError as exc:
            if planner_output.route == "tool_only":
                raise HTTPException(status_code=exc.status_code or 400, detail=exc.detail)
            tool_failed = True
            tool_debug = ToolDebug(
                used=False,
                note=exc.detail,
                llm_used=False,
                fallback_used=True,
            )
        except requests.RequestException as exc:
            tool_failed = True
            tool_debug = ToolDebug(
                used=False,
                note=f"Ошибка доменного инструмента: {exc}",
                llm_used=False,
                fallback_used=planner_output.route == "tool_plus_rag",
            )
            if planner_output.route == "tool_only":
                raise HTTPException(status_code=502, detail=f"Ошибка при обращении к доменному сервису: {exc}")
        except PortOpsClientError as exc:
            tool_failed = True
            tool_debug = ToolDebug(
                used=False,
                note=exc.detail,
                llm_used=False,
                fallback_used=planner_output.route == "tool_plus_rag",
            )
            if planner_output.route == "tool_only":
                raise HTTPException(status_code=exc.status_code or 400, detail=exc.detail)
        except Exception as exc:
            tool_failed = True
            tool_debug = ToolDebug(
                used=False,
                note=f"Не удалось выполнить инструмент: {exc}",
                llm_used=False,
                fallback_used=planner_output.route == "tool_plus_rag",
            )
            if planner_output.route == "tool_only":
                raise HTTPException(status_code=400, detail=f"Не удалось выполнить инструмент: {exc}")

    if not payload.allow_rag or payload.collection_id is None:
        if tool_answer:
            return ChatQueryResponse(
                answer=tool_answer,
                sources=[],
                retrieval_debug=_empty_retrieval_debug("RAG не использовался."),
                tool_debug=tool_debug,
                route_debug=route_debug,
                clarification_needed=False,
                clarification_options=[],
            )
        return ChatQueryResponse(
            answer=(
                "Для ответа по документам не выбрана коллекция или RAG отключён. "
                "Выберите коллекцию, если нужен ответ по базе знаний."
            ),
            sources=[],
            retrieval_debug=_empty_retrieval_debug("Нет доступного RAG-контекста."),
            tool_debug=tool_debug,
            route_debug=route_debug,
            clarification_needed=True,
            clarification_options=["Выберите коллекцию документов для ответа по базе знаний."],
        )

    _ensure_collection_exists(db, payload.collection_id)
    settings = get_settings()
    llm = OllamaService()
    qdrant = QdrantStore()

    top_k = payload.top_k or settings.retrieval_top_k
    fetch_k = max(top_k, settings.retrieval_fetch_k)
    retrieval_started = perf_counter()
    query_vector = llm.embed([payload.question])[0]
    dense_points = qdrant.search(query_vector, payload.collection_id, fetch_k)
    fused_points = apply_hybrid_ranking(payload.question, deduplicate_points(dense_points))

    rerank_mode = "hybrid"
    if payload.use_rerank and settings.rerank_mode == "mmr":
        selected_points = mmr_select(query_vector, fused_points, top_k)
        rerank_mode = "hybrid+mmr"
    else:
        selected_points = fused_points[:top_k]

    enough_context, coverage = assess_context_strength(selected_points)
    logger.info(
        "chat_query.retrieval done dense_points=%s selected_points=%s enough_context=%s coverage=%.2f elapsed=%.2fs",
        len(dense_points),
        len(selected_points),
        enough_context,
        coverage,
        perf_counter() - retrieval_started,
    )
    note = None if enough_context else "Контекста недостаточно для уверенного grounded-ответа."
    context_blocks = build_context_blocks(selected_points)
    answer_started = perf_counter()
    rag_answer = (
        llm.answer_question(payload.question, context_blocks)
        if enough_context
        else "В текущей базе знаний недостаточно данных, чтобы я мог уверенно ответить на этот вопрос."
    )
    logger.info(
        "chat_query.answer done used_llm=%s context_blocks=%s elapsed=%.2fs",
        enough_context,
        len(context_blocks),
        perf_counter() - answer_started,
    )

    final_answer = rag_answer
    if tool_answer and planner_output.route == "tool_plus_rag":
        if enough_context:
            final_answer = f"{tool_answer}\n\nДополнительно по документам:\n{rag_answer}"
        else:
            final_answer = f"{tool_answer}\n\nПо документам подтверждающего контекста пока недостаточно."
        tool_debug.fallback_used = tool_failed

    response = ChatQueryResponse(
        answer=final_answer,
        sources=points_to_sources(selected_points),
        retrieval_debug=build_retrieval_debug(
            selected_points,
            fetch_k=fetch_k,
            rerank_mode=rerank_mode,
            enough_context=enough_context,
            note=note,
            dense_candidates=len(dense_points),
            lexical_hits=len(selected_points),
            fusion_mode="dense+lexical",
            coverage=coverage,
            context_preview=build_context_preview(selected_points),
        ),
        tool_debug=tool_debug,
        route_debug=route_debug,
        clarification_needed=False,
        clarification_options=[],
    )
    logger.info(
        "chat_query.done route=%s sources=%s total_elapsed=%.2fs",
        planner_output.route,
        len(response.sources),
        perf_counter() - started,
    )
    return response


def _empty_retrieval_debug(note: str) -> RetrievalDebug:
    return RetrievalDebug(
        fetch_k=0,
        returned_k=0,
        rerank_mode="none",
        scores=[],
        enough_context=False,
        dense_candidates=0,
        lexical_hits=0,
        fusion_mode="none",
        coverage=0.0,
        context_preview=[],
        note=note,
    )


def _ensure_collection_exists(db: Session, collection_id: int | None) -> None:
    if collection_id is None:
        raise HTTPException(status_code=400, detail="Collection not specified")
    collection = db.get(Collection, collection_id)
    if not collection:
        raise HTTPException(status_code=404, detail="Collection not found")
