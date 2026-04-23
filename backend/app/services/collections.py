from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Collection, Document
from app.rag.qdrant_store import QdrantStore
from app.schemas import CollectionCreate, CollectionRead


def create_collection(db: Session, payload: CollectionCreate) -> CollectionRead:
    collection = Collection(name=payload.name, description=payload.description)
    db.add(collection)
    db.commit()
    db.refresh(collection)
    return CollectionRead(
        id=collection.id,
        name=collection.name,
        description=collection.description,
        created_at=collection.created_at,
        document_count=0,
    )


def list_collections(db: Session) -> list[CollectionRead]:
    stmt = (
        select(
            Collection,
            func.count(Document.id).label("document_count"),
        )
        .outerjoin(Document, Document.collection_id == Collection.id)
        .group_by(Collection.id)
        .order_by(Collection.created_at.desc())
    )

    results: list[CollectionRead] = []
    for collection, document_count in db.execute(stmt).all():
        results.append(
            CollectionRead(
                id=collection.id,
                name=collection.name,
                description=collection.description,
                created_at=collection.created_at,
                document_count=document_count,
            )
        )
    return results


def delete_collection(db: Session, collection_id: int) -> None:
    collection = db.get(Collection, collection_id)
    if not collection:
        raise HTTPException(status_code=404, detail="Коллекция не найдена")

    file_paths = [document.file_path for document in collection.documents]

    try:
        qdrant = QdrantStore()
        qdrant.delete_collection_points(collection_id)
    except Exception:
        # Если коллекция в Qdrant ещё не создавалась или сервис недоступен,
        # не блокируем удаление метаданных.
        pass

    db.delete(collection)
    db.commit()

    for file_path in file_paths:
        path = Path(file_path)
        if path.exists():
            try:
                path.unlink()
            except OSError:
                pass
