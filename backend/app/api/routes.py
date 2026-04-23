import requests
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.config import get_settings
from app.db import SessionLocal, get_db
from app.llm import LLMService
from app.models import Document
from app.schemas import (
    ChatQueryRequest,
    ChatQueryResponse,
    CollectionCreate,
    CollectionRead,
    DocumentRead,
    HealthResponse,
    IngestionJobRead,
    SearchQueryRequest,
    SearchQueryResponse,
    UploadResponse,
)
from app.services.chat import chat_query, semantic_search
from app.services.collections import create_collection, delete_collection, list_collections
from app.services.documents import list_documents, list_ingestion_jobs, process_ingestion_job, upload_documents


router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health_check():
    settings = get_settings()
    services = {
        "api": {"ok": True},
        "database": {"ok": False},
        "qdrant": {"ok": False},
        "ollama": {"ok": False},
        "port_ops": {"ok": False},
    }

    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        services["database"] = {"ok": True}
    except Exception as exc:
        services["database"] = {"ok": False, "error": str(exc)}

    try:
        qdrant_response = requests.get(f"{settings.qdrant_url}/collections", timeout=3)
        services["qdrant"] = {"ok": qdrant_response.ok, "status_code": qdrant_response.status_code}
    except requests.RequestException as exc:
        services["qdrant"] = {"ok": False, "error": str(exc)}

    try:
        services["ollama"] = LLMService().ping()
    except Exception as exc:
        services["ollama"] = {"ok": False, "error": str(exc)}

    try:
        port_ops_response = requests.get(f"{settings.port_ops_service_url}/health", timeout=3)
        services["port_ops"] = {"ok": port_ops_response.ok, "status_code": port_ops_response.status_code}
    except requests.RequestException as exc:
        services["port_ops"] = {"ok": False, "error": str(exc)}

    overall_ok = all(service.get("ok") for service in services.values())
    return HealthResponse(status="ok" if overall_ok else "degraded", services=services)


@router.post("/collections", response_model=CollectionRead)
def create_collection_endpoint(payload: CollectionCreate, db: Session = Depends(get_db)):
    try:
        return create_collection(db, payload)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Collection with this name already exists")


@router.get("/collections", response_model=list[CollectionRead])
def list_collections_endpoint(db: Session = Depends(get_db)):
    return list_collections(db)


@router.delete("/collections/{collection_id}", status_code=204)
def delete_collection_endpoint(collection_id: int, db: Session = Depends(get_db)):
    delete_collection(db, collection_id)


@router.post("/documents/upload", response_model=UploadResponse)
def upload_documents_endpoint(
    background_tasks: BackgroundTasks,
    collection_id: int = Form(...),
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    documents, jobs = upload_documents(db, collection_id, files)
    for job in jobs:
        background_tasks.add_task(process_ingestion_job, job.id)
    return UploadResponse(
        documents=[DocumentRead.model_validate(document) for document in documents],
        jobs=[IngestionJobRead.model_validate(job) for job in jobs],
    )


@router.get("/documents", response_model=list[DocumentRead])
def list_documents_endpoint(collection_id: int | None = None, db: Session = Depends(get_db)):
    documents: list[Document] = list_documents(db, collection_id)
    return [DocumentRead.model_validate(document) for document in documents]


@router.get("/ingestion-jobs", response_model=list[IngestionJobRead])
def list_ingestion_jobs_endpoint(collection_id: int | None = None, db: Session = Depends(get_db)):
    jobs = list_ingestion_jobs(db, collection_id)
    return [IngestionJobRead.model_validate(job) for job in jobs]


@router.post("/chat/query", response_model=ChatQueryResponse)
def chat_query_endpoint(payload: ChatQueryRequest, db: Session = Depends(get_db)):
    return chat_query(db, payload)


@router.post("/search/query", response_model=SearchQueryResponse)
def search_query_endpoint(payload: SearchQueryRequest, db: Session = Depends(get_db)):
    return semantic_search(db, payload)


@router.get("/port-ops/services")
def port_ops_services_proxy():
    settings = get_settings()
    try:
        response = requests.get(f"{settings.port_ops_service_url}/api/services", timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"Не удалось получить услуги из доменного сервиса: {exc}")


@router.get("/port-ops/service-workflow")
def port_ops_service_workflow_proxy():
    settings = get_settings()
    try:
        response = requests.get(f"{settings.port_ops_service_url}/api/service-workflow", timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"Не удалось получить workflow услуг: {exc}")
