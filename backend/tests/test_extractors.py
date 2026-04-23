from pathlib import Path

from app.rag.extractors import extract_sections


def test_extract_txt_sections(tmp_path: Path):
    sample = tmp_path / "sample.txt"
    sample.write_text("Line one.\n\nLine two.", encoding="utf-8")

    sections = extract_sections(sample)

    assert len(sections) == 1
    assert "Line one." in sections[0].text
    assert sections[0].section == "Text file"
