from math import ceil
import re

from app.rag.types import ChunkRecord, ExtractedSection


def chunk_sections(sections: list[ExtractedSection], chunk_size: int, chunk_overlap: int) -> list[ChunkRecord]:
    chunks: list[ChunkRecord] = []
    for section in sections:
        chunks.extend(_chunk_text(section.text, section.page, section.section, chunk_size, chunk_overlap))
    return chunks


def _chunk_text(
    text: str,
    page: int | None,
    section: str | None,
    chunk_size: int,
    chunk_overlap: int,
) -> list[ChunkRecord]:
    paragraphs = _split_structural_blocks(text)
    if not paragraphs:
        paragraphs = [text.strip()]

    chunks: list[str] = []
    current = ""

    for paragraph in paragraphs:
        candidate = f"{current}\n\n{paragraph}".strip() if current else paragraph
        if _estimate_tokens(candidate) <= chunk_size:
            current = candidate
            continue
        if current:
            chunks.append(current)
        if _estimate_tokens(paragraph) <= chunk_size:
            current = paragraph
            continue
        chunks.extend(_split_large_paragraph(paragraph, chunk_size, chunk_overlap))
        current = ""

    if current:
        chunks.append(current)

    return [ChunkRecord(text=item, page=page, section=section) for item in _apply_overlap(chunks, chunk_overlap)]


def _split_large_paragraph(paragraph: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    sentences = _split_sentences(paragraph)
    if not sentences:
        sentences = [paragraph]

    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        candidate = f"{current} {sentence}".strip() if current else sentence
        if _estimate_tokens(candidate) <= chunk_size:
            current = candidate
            continue
        if current:
            chunks.append(current)
        if _estimate_tokens(sentence) <= chunk_size:
            current = sentence
            continue
        char_window = max(200, chunk_size * 4)
        char_step = max(60, (chunk_size - chunk_overlap) * 4)
        for index in range(0, len(sentence), max(1, char_step)):
            chunks.append(sentence[index : index + char_window])
        current = ""

    if current:
        chunks.append(current)
    return chunks


def _apply_overlap(chunks: list[str], chunk_overlap: int) -> list[str]:
    if chunk_overlap <= 0 or len(chunks) < 2:
        return chunks

    overlapped = [chunks[0]]
    for previous, current in zip(chunks, chunks[1:]):
        tail_chars = max(40, chunk_overlap * 4)
        tail = previous[-tail_chars:]
        merged = f"{tail}\n{current}".strip()
        overlapped.append(merged)
    return overlapped


def _estimate_tokens(text: str) -> int:
    text = text.strip()
    if not text:
        return 0
    return max(1, ceil(len(text) / 4))


def _split_structural_blocks(text: str) -> list[str]:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    parts = [part.strip() for part in normalized.split("\n\n") if part.strip()]
    blocks: list[str] = []
    current_list: list[str] = []
    for part in parts:
        if re.match(r"^(\d+[\.\)]|[-*•])\s+", part):
            current_list.append(part)
            continue
        if current_list:
            blocks.append("\n".join(current_list))
            current_list.clear()
        blocks.append(part)
    if current_list:
        blocks.append("\n".join(current_list))
    return blocks


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[\.\!\?;:])\s+", text.strip())
    return [part.strip() for part in parts if part.strip()]
