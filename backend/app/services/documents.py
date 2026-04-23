from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models import Collection, Document, DocumentStatus, IngestionJob, IngestionJobStatus
from app.rag.chunking import chunk_sections
from app.rag.extractors import SUPPORTED_EXTENSIONS, extract_sections
from app.rag.ollama_client import OllamaService
from app.rag.qdrant_store import QdrantStore


logger = logging.getLogger("portmind.documents")


def list_documents(db: Session, collection_id: int | None) -> list[Document]:
    stmt = select(Document).order_by(Document.created_at.desc())
    if collection_id is not None:
        stmt = stmt.where(Document.collection_id == collection_id)
    return list(db.scalars(stmt).all())


def list_ingestion_jobs(db: Session, collection_id: int | None = None) -> list[IngestionJob]:
    stmt = select(IngestionJob).order_by(IngestionJob.created_at.desc())
    if collection_id is not None:
        stmt = stmt.where(IngestionJob.collection_id == collection_id)
    return list(db.scalars(stmt).all())


def upload_documents(db: Session, collection_id: int, files: list[UploadFile]) -> tuple[list[Document], list[IngestionJob]]:
    collection = db.get(Collection, collection_id)
    if not collection:
        raise HTTPException(status_code=404, detail="Collection not found")

    settings = get_settings()
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)

    stored_documents: list[Document] = []
    jobs: list[IngestionJob] = []
    for file in files:
        suffix = Path(file.filename or "").suffix.lower()
        if suffix not in SUPPORTED_EXTENSIONS:
            raise HTTPException(status_code=400, detail=f"Unsupported file type: {suffix or 'unknown'}")

        unique_name = f"{uuid4()}{suffix}"
        file_path = settings.uploads_dir / unique_name
        content = file.file.read()
        file_hash = hashlib.sha256(content).hexdigest()
        file_path.write_bytes(content)

        document = Document(
            collection_id=collection_id,
            filename=unique_name,
            original_name=file.filename or unique_name,
            mime_type=file.content_type or "application/octet-stream",
            file_path=str(file_path),
            status=DocumentStatus.uploaded,
            chunks_count=0,
            content_hash=file_hash,
            document_kind=_infer_document_kind(suffix, file.filename or ""),
            source_type="uploaded_file",
        )
        db.add(document)
        db.commit()
        db.refresh(document)

        job = IngestionJob(
            collection_id=collection_id,
            document_id=document.id,
            status=IngestionJobStatus.pending,
            stage="queued",
            progress=0.0,
            message="Файл сохранён и ожидает индексации",
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        stored_documents.append(document)
        jobs.append(job)

    return stored_documents, jobs


def process_ingestion_job(job_id: int) -> None:
    started = perf_counter()
    with SessionLocal() as db:
        job = db.get(IngestionJob, job_id)
        if not job:
            return
        document = db.get(Document, job.document_id)
        if not document:
            job.status = IngestionJobStatus.failed
            job.stage = "failed"
            job.progress = 1.0
            job.message = "Документ не найден"
            job.finished_at = datetime.now(timezone.utc)
            db.add(job)
            db.commit()
            return

        try:
            logger.info("ingestion.start job_id=%s document_id=%s filename=%s", job.id, document.id, document.original_name)
            _update_job(db, job, IngestionJobStatus.running, "extracting", 0.1, "Извлечение текста из документа")
            document.status = DocumentStatus.processing
            document.error_message = None
            db.add(document)
            db.commit()

            sections = extract_sections(Path(document.file_path))
            logger.info("ingestion.sections job_id=%s sections=%s", job.id, len(sections))
            if not sections:
                raise ValueError("В документе не найден пригодный для чтения текст")

            settings = get_settings()
            effective_chunk_size = getattr(settings, "chunk_target_tokens", None) or max(1, settings.chunk_size // 4)
            effective_overlap = getattr(settings, "chunk_overlap_tokens", None) or max(1, settings.chunk_overlap // 4)
            _update_job(db, job, IngestionJobStatus.running, "chunking", 0.35, "Формирование структурных чанков")
            raw_chunks = chunk_sections(sections, effective_chunk_size, effective_overlap)
            logger.info("ingestion.chunks job_id=%s chunks=%s", job.id, len(raw_chunks))
            if not raw_chunks:
                raise ValueError("Не удалось сформировать чанки документа")

            chunks = _enrich_chunks(document, raw_chunks)
            _update_job(db, job, IngestionJobStatus.running, "embedding", 0.62, "Построение эмбеддингов")
            llm = OllamaService()
            embeddings = llm.embed([chunk.text for chunk in chunks])
            logger.info("ingestion.embeddings job_id=%s vectors=%s", job.id, len(embeddings))

            qdrant = QdrantStore()
            if hasattr(qdrant, "delete_document_points"):
                qdrant.delete_document_points(document.id)

            _update_job(db, job, IngestionJobStatus.running, "upserting", 0.88, "Сохранение чанков в Qdrant")
            qdrant.upsert_chunks(
                embeddings,
                chunks,
                collection_id=document.collection_id,
                document_id=document.id,
                filename=document.original_name,
            )

            document.status = DocumentStatus.indexed
            document.chunks_count = len(chunks)
            document.error_message = None
            db.add(document)
            _update_job(db, job, IngestionJobStatus.completed, "completed", 1.0, "Индексация завершена")
            db.commit()
            logger.info("ingestion.done job_id=%s elapsed=%.2fs", job.id, perf_counter() - started)
        except Exception as exc:
            document.status = DocumentStatus.failed
            document.error_message = str(exc)
            job.status = IngestionJobStatus.failed
            job.stage = "failed"
            job.progress = 1.0
            job.message = str(exc)
            job.finished_at = datetime.now(timezone.utc)
            db.add(document)
            db.add(job)
            db.commit()
            logger.exception("ingestion.failed job_id=%s elapsed=%.2fs error=%s", job.id, perf_counter() - started, exc)


def _enrich_chunks(document: Document, chunks: list) -> list:
    enriched = []
    updated_at = document.updated_at or document.created_at or datetime.now(timezone.utc)
    content_hash = document.content_hash or ""
    for index, chunk in enumerate(chunks, start=1):
        chunk.chunk_id = hashlib.sha1(f"{document.id}:{content_hash}:{index}:{chunk.page}:{chunk.section}:{chunk.text}".encode("utf-8")).hexdigest()
        chunk.content_hash = content_hash
        chunk.document_kind = document.document_kind
        chunk.source_type = document.source_type
        chunk.updated_at = updated_at
        enriched.append(chunk)
    return enriched


def _update_job(
    db: Session,
    job: IngestionJob,
    status: IngestionJobStatus,
    stage: str,
    progress: float,
    message: str,
) -> None:
    now = datetime.now(timezone.utc)
    if status == IngestionJobStatus.running and job.started_at is None:
        job.started_at = now
    if status in {IngestionJobStatus.completed, IngestionJobStatus.failed}:
        job.finished_at = now
    job.status = status
    job.stage = stage
    job.progress = progress
    job.message = message
    db.add(job)
    db.commit()
    db.refresh(job)


def _infer_document_kind(suffix: str, filename: str) -> str:
    name = filename.lower()
    if "тариф" in name:
        return "tariff_document"
    if "регламент" in name or "правил" in name:
        return "regulation_document"
    if suffix == ".pdf":
        return "pdf_document"
    if suffix == ".docx":
        return "docx_document"
    return "text_document"
