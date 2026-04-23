from dataclasses import dataclass
from datetime import datetime


@dataclass
class ExtractedSection:
    text: str
    page: int | None = None
    section: str | None = None


@dataclass
class ChunkRecord:
    text: str
    page: int | None
    section: str | None
    chunk_id: str | None = None
    content_hash: str | None = None
    document_kind: str = "general_document"
    source_type: str = "uploaded_file"
    updated_at: datetime | None = None
