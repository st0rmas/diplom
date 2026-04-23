from app.rag.chunking import chunk_sections
from app.rag.types import ExtractedSection


def test_chunk_sections_preserves_metadata():
    sections = [ExtractedSection(text="A short paragraph.\n\nAnother one.", page=2, section="Tariffs")]
    chunks = chunk_sections(sections, chunk_size=20, chunk_overlap=5)

    assert chunks
    assert all(chunk.page == 2 for chunk in chunks)
    assert all(chunk.section == "Tariffs" for chunk in chunks)


def test_chunk_sections_splits_large_content():
    text = "Sentence one. " * 80
    sections = [ExtractedSection(text=text, page=1, section="Rules")]

    chunks = chunk_sections(sections, chunk_size=200, chunk_overlap=25)

    assert len(chunks) > 1
    assert all(len(chunk.text) > 0 for chunk in chunks)
