from math import sqrt
import re

from app.config import get_settings
from app.schemas import RetrievalDebug, SourceItem


def cosine_similarity(vector_a: list[float], vector_b: list[float]) -> float:
    dot = sum(a * b for a, b in zip(vector_a, vector_b))
    norm_a = sqrt(sum(a * a for a in vector_a))
    norm_b = sqrt(sum(b * b for b in vector_b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def mmr_select(query_vector: list[float], points: list, top_k: int) -> list:
    settings = get_settings()
    lambda_value = getattr(settings, "mmr_lambda", 0.65)
    selected: list = []
    remaining = list(points)

    while remaining and len(selected) < top_k:
        best_point = None
        best_score = float("-inf")
        for point in remaining:
            relevance = cosine_similarity(query_vector, point.vector)
            diversity_penalty = 0.0
            if selected:
                diversity_penalty = max(cosine_similarity(point.vector, chosen.vector) for chosen in selected)
            score = lambda_value * relevance - (1 - lambda_value) * diversity_penalty
            if score > best_score:
                best_score = score
                best_point = point
        selected.append(best_point)
        remaining.remove(best_point)

    return selected


def deduplicate_points(points: list) -> list:
    seen = set()
    deduplicated = []
    for point in points:
        payload = point.payload or {}
        key = (
            payload.get("document_id"),
            payload.get("page"),
            payload.get("section"),
            (payload.get("text") or "")[:160],
        )
        if key in seen:
            continue
        seen.add(key)
        deduplicated.append(point)
    return deduplicated


def apply_hybrid_ranking(question: str, points: list) -> list:
    settings = get_settings()
    query_terms = _normalize_terms(question)
    rescored = []
    for point in points:
        payload = point.payload or {}
        text = " ".join(
            [
                str(payload.get("filename") or ""),
                str(payload.get("section") or ""),
                str(payload.get("text") or ""),
            ]
        )
        lexical_score = _lexical_overlap(query_terms, _normalize_terms(text))
        dense_score = float(point.score or 0.0)
        hybrid_alpha = getattr(settings, "hybrid_alpha", 0.75)
        lexical_weight = getattr(settings, "lexical_boost_weight", 0.25)
        point.score = round((dense_score * hybrid_alpha) + (lexical_score * lexical_weight), 6)
        rescored.append(point)
    rescored.sort(key=lambda item: float(item.score or 0.0), reverse=True)
    return rescored


def points_to_sources(points: list) -> list[SourceItem]:
    sources: list[SourceItem] = []
    for point in points:
        payload = point.payload or {}
        sources.append(
            SourceItem(
                document_id=payload.get("document_id"),
                filename=payload.get("filename", "unknown"),
                page=payload.get("page"),
                section=payload.get("section"),
                chunk_text=payload.get("text", ""),
                score=round(float(point.score or 0.0), 4),
            )
        )
    return sources


def build_context_blocks(points: list) -> list[str]:
    blocks: list[str] = []
    for index, point in enumerate(points, start=1):
        payload = point.payload or {}
        header = " | ".join(
            item
            for item in [
                f"Источник {index}",
                f"Документ: {payload.get('filename', 'unknown')}",
                f"Раздел: {payload.get('section')}" if payload.get("section") else None,
                f"Страница: {payload.get('page')}" if payload.get("page") else None,
                f"Тип: {payload.get('document_kind')}" if payload.get("document_kind") else None,
            ]
            if item
        )
        blocks.append(f"{header}\n{payload.get('text', '').strip()}")
    return blocks


def build_context_preview(points: list, max_chars: int = 700) -> list[str]:
    preview: list[str] = []
    for block in build_context_blocks(points):
        compact = re.sub(r"\s+", " ", block).strip()
        preview.append(compact[:max_chars] + ("..." if len(compact) > max_chars else ""))
    return preview


def assess_context_strength(points: list) -> tuple[bool, float]:
    settings = get_settings()
    if not points:
        return False, 0.0
    scores = [float(point.score or 0.0) for point in points]
    top_score = max(scores)
    average_score = sum(scores) / len(scores)
    minimum_context_score = getattr(settings, "minimum_context_score", 0.35)
    minimum_context_results = getattr(settings, "minimum_context_results", 2)
    enough_points = len([score for score in scores if score >= minimum_context_score]) >= min(
        minimum_context_results,
        len(scores),
    )
    coverage = round((top_score * 0.65) + (average_score * 0.35), 4)
    return (top_score >= minimum_context_score and enough_points), coverage


def build_retrieval_debug(
    points: list,
    fetch_k: int,
    rerank_mode: str,
    enough_context: bool,
    note: str | None,
    *,
    dense_candidates: int = 0,
    lexical_hits: int = 0,
    fusion_mode: str = "dense",
    coverage: float = 0.0,
    context_preview: list[str] | None = None,
) -> RetrievalDebug:
    return RetrievalDebug(
        fetch_k=fetch_k,
        returned_k=len(points),
        rerank_mode=rerank_mode,
        scores=[round(float(point.score or 0.0), 4) for point in points],
        enough_context=enough_context,
        dense_candidates=dense_candidates,
        lexical_hits=lexical_hits,
        fusion_mode=fusion_mode,
        coverage=coverage,
        context_preview=context_preview or build_context_preview(points),
        note=note,
    )


def _normalize_terms(text: str) -> set[str]:
    return {token for token in re.findall(r"[A-Za-zА-Яа-я0-9\-]{2,}", text.lower())}


def _lexical_overlap(query_terms: set[str], candidate_terms: set[str]) -> float:
    if not query_terms or not candidate_terms:
        return 0.0
    overlap = len(query_terms & candidate_terms)
    return overlap / max(1, len(query_terms))
