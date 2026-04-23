from uuid import UUID, uuid5, NAMESPACE_URL

from qdrant_client import QdrantClient
from qdrant_client.http import models

from app.config import get_settings
from app.rag.types import ChunkRecord


class QdrantStore:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.client = QdrantClient(url=self.settings.qdrant_url)

    def collection_exists(self) -> bool:
        collections = self.client.get_collections().collections
        existing = {collection.name for collection in collections}
        return self.settings.qdrant_collection_name in existing

    def ensure_collection(self, vector_size: int) -> None:
        if self.collection_exists():
            return
        self.client.create_collection(
            collection_name=self.settings.qdrant_collection_name,
            vectors_config=models.VectorParams(size=vector_size, distance=models.Distance.COSINE),
        )

    def upsert_chunks(
        self,
        embeddings: list[list[float]],
        chunks: list[ChunkRecord],
        *,
        collection_id: int,
        document_id: int,
        filename: str,
    ) -> None:
        self.ensure_collection(vector_size=len(embeddings[0]))
        points = []
        for embedding, chunk in zip(embeddings, chunks):
            payload = {
                "collection_id": collection_id,
                "document_id": document_id,
                "filename": filename,
                "page": chunk.page,
                "section": chunk.section,
                "text": chunk.text,
                "chunk_id": chunk.chunk_id,
                "content_hash": chunk.content_hash,
                "document_kind": chunk.document_kind,
                "source_type": chunk.source_type,
                "updated_at": chunk.updated_at.isoformat() if chunk.updated_at else None,
            }
            points.append(models.PointStruct(id=self._point_id(chunk.chunk_id), vector=embedding, payload=payload))

        self.client.upsert(collection_name=self.settings.qdrant_collection_name, points=points)

    def search(self, query_vector: list[float], collection_id: int, limit: int):
        if not self.collection_exists():
            return []
        return self.client.query_points(
            collection_name=self.settings.qdrant_collection_name,
            query=query_vector,
            limit=limit,
            with_payload=True,
            with_vectors=True,
            query_filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="collection_id",
                        match=models.MatchValue(value=collection_id),
                    )
                ]
            ),
        ).points

    def delete_collection_points(self, collection_id: int) -> None:
        if not self.collection_exists():
            return
        self.client.delete(
            collection_name=self.settings.qdrant_collection_name,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="collection_id",
                            match=models.MatchValue(value=collection_id),
                        )
                    ]
                )
            ),
        )

    @staticmethod
    def _point_id(chunk_id: str):
        try:
            return str(UUID(chunk_id))
        except ValueError:
            return str(uuid5(NAMESPACE_URL, chunk_id))

    def delete_document_points(self, document_id: int) -> None:
        if not self.collection_exists():
            return
        self.client.delete(
            collection_name=self.settings.qdrant_collection_name,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="document_id",
                            match=models.MatchValue(value=document_id),
                        )
                    ]
                )
            ),
        )
