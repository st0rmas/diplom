from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfReader

from app.rag.types import ExtractedSection


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


def extract_sections(file_path: Path) -> list[ExtractedSection]:
    suffix = file_path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file extension: {suffix}")

    if suffix == ".pdf":
        return _extract_pdf(file_path)
    if suffix == ".docx":
        return _extract_docx(file_path)
    return _extract_txt(file_path)


def _normalize_text(text: str) -> str:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.strip() for line in normalized.split("\n")]
    cleaned_lines: list[str] = []
    previous_empty = False
    for line in lines:
        is_empty = not line
        if is_empty and previous_empty:
            continue
        cleaned_lines.append(line)
        previous_empty = is_empty
    return "\n".join(cleaned_lines).strip()


def _extract_pdf(file_path: Path) -> list[ExtractedSection]:
    reader = PdfReader(str(file_path))
    sections: list[ExtractedSection] = []
    for index, page in enumerate(reader.pages, start=1):
        text = _normalize_text(page.extract_text() or "")
        if text:
            sections.append(ExtractedSection(text=text, page=index, section=f"Page {index}"))
    return sections


def _extract_docx(file_path: Path) -> list[ExtractedSection]:
    doc = DocxDocument(str(file_path))
    sections: list[ExtractedSection] = []
    current_heading = "Document"
    current_lines: list[str] = []

    def flush_current():
        text = _normalize_text("\n".join(current_lines))
        if text:
            sections.append(ExtractedSection(text=text, page=None, section=current_heading))

    for paragraph in doc.paragraphs:
        text = paragraph.text.strip()
        if not text:
            current_lines.append("")
            continue
        style_name = paragraph.style.name.lower() if paragraph.style and paragraph.style.name else ""
        if style_name.startswith("heading"):
            if current_lines:
                flush_current()
                current_lines.clear()
            current_heading = text
            continue
        current_lines.append(text)

    if current_lines:
        flush_current()
    return sections


def _extract_txt(file_path: Path) -> list[ExtractedSection]:
    text = _normalize_text(file_path.read_text(encoding="utf-8"))
    if not text:
        return []
    return [ExtractedSection(text=text, page=None, section="Text file")]
