"""
Module 1: Document Ingestion & Topic Hierarchy Parser (ingest.py)

Extracts clean text from Markdown, plain text, or PDF files and breaks
study material into a structured Topic -> Subtopic hierarchy for retrieval
and quiz generation.
"""

from dataclasses import dataclass
from pathlib import Path
import re


@dataclass
class StudyChunk:
    topic: str
    subtopic: str
    content: str
    source_file: str


def extract_text(file_path: Path) -> str:
    """Read text from .md/.txt directly, or from .pdf if pypdf is installed."""
    suffix = file_path.suffix.lower()
    if suffix in (".md", ".txt"):
        return file_path.read_text(encoding="utf-8")

    if suffix == ".pdf":
        try:
            from pypdf import PdfReader  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "PDF support requires 'pypdf'. Install with: pip install pypdf"
            ) from exc
        reader = PdfReader(str(file_path))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(pages)

    raise ValueError(f"Unsupported file type: '{suffix}' (use .md, .txt, or .pdf)")


def parse_topic_hierarchy(raw_text: str, source_file: str) -> list[StudyChunk]:
    """Split text into Topic (#) and Subtopic (##) study chunks."""
    chunks: list[StudyChunk] = []
    current_topic = Path(source_file).stem.replace("_", " ").title()
    current_subtopic = "Overview"
    buffer: list[str] = []

    def flush() -> None:
        body = "\n".join(buffer).strip()
        if body:
            chunks.append(
                StudyChunk(
                    topic=current_topic,
                    subtopic=current_subtopic,
                    content=body,
                    source_file=source_file,
                )
            )
        buffer.clear()

    for line in raw_text.splitlines():
        h1 = re.match(r"^#\s+(.+)$", line.strip())
        h2 = re.match(r"^##\s+(.+)$", line.strip())
        if h1:
            flush()
            current_topic = h1.group(1).strip()
            current_subtopic = "Overview"
        elif h2:
            flush()
            current_subtopic = h2.group(1).strip()
        else:
            buffer.append(line)

    flush()
    return chunks


def ingest_file(file_path: Path) -> list[StudyChunk]:
    """End-to-end helper: extract text from file and parse into chunks."""
    text = extract_text(file_path)
    return parse_topic_hierarchy(text, source_file=file_path.name)
