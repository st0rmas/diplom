import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

from app.api.routes import router
from app.config import get_settings
from app.db import Base, engine


settings = get_settings()
settings.uploads_dir.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=settings.log_level_value,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)


def _run_lightweight_migrations() -> None:
    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if "documents" in tables:
        columns = {column["name"] for column in inspector.get_columns("documents")}
        alterations = []
        if "content_hash" not in columns:
            alterations.append("ALTER TABLE documents ADD COLUMN content_hash VARCHAR(128)")
        if "document_kind" not in columns:
            alterations.append("ALTER TABLE documents ADD COLUMN document_kind VARCHAR(80) DEFAULT 'general_document'")
        if "source_type" not in columns:
            alterations.append("ALTER TABLE documents ADD COLUMN source_type VARCHAR(80) DEFAULT 'uploaded_file'")
        if "updated_at" not in columns:
            alterations.append("ALTER TABLE documents ADD COLUMN updated_at TIMESTAMP")

        with engine.begin() as connection:
            for statement in alterations:
                connection.execute(text(statement))


_run_lightweight_migrations()

app = FastAPI(title=settings.app_name)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router, prefix=settings.api_prefix)


@app.get("/")
def root():
    return {"name": settings.app_name, "api_prefix": settings.api_prefix}
