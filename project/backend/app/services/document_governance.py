"""File extraction, comparison, and Chroma indexing for governed documents."""

import base64
import binascii
import hashlib
import mimetypes
import re
import zipfile
from difflib import SequenceMatcher
from pathlib import Path
from xml.etree import ElementTree

from app.knowledge_base.embeddings import get_embedder
from app.knowledge_base.preprocessing import Chunk, clean_text
from app.knowledge_base.vector_store import VectorStore

BACKEND_DIR = Path(__file__).resolve().parents[2]
DOCUMENT_ROOT = BACKEND_DIR / "data" / "governed_documents"
GOVERNED_CHROMA_PATH = BACKEND_DIR / "data" / "processed" / "chroma"
GOVERNED_COLLECTION = "aegis_governed_chunks"
MAX_UPLOAD_BYTES = 15 * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".png", ".jpg", ".jpeg"}


def decode_upload(content_base64: str) -> bytes:
    try:
        content = base64.b64decode(content_base64, validate=True)
    except (binascii.Error, ValueError) as error:
        raise ValueError("Uploaded content is not valid base64") from error
    if not content:
        raise ValueError("Uploaded file is empty")
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError("Uploaded file exceeds the 15 MB limit")
    return content


def validate_extension(filename: str) -> str:
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Only PDF, DOCX, TXT, PNG, and JPG files are supported")
    return extension


def persist_upload(document_id: str, version_id: str, filename: str, content: bytes) -> Path:
    safe_name = Path(filename).name
    folder = DOCUMENT_ROOT / document_id / version_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / safe_name
    path.write_bytes(content)
    return path


def extract_text(content: bytes, extension: str) -> tuple[str, int, str]:
    if extension == ".txt":
        text = content.decode("utf-8", errors="replace")
    elif extension == ".pdf":
        text = _extract_pdf(content)
    elif extension == ".docx":
        text = _extract_docx(content)
    else:
        return "", 0, "quality_warning"
    cleaned = clean_text(text)
    quality = min(100, 50 + min(50, len(cleaned.split()) // 4)) if cleaned else 0
    return cleaned, quality, "ready_for_review" if cleaned else "quality_warning"


def _extract_pdf(content: bytes) -> str:
    try:
        import pymupdf

        document = pymupdf.open(stream=content, filetype="pdf")
        try:
            return "\n\n".join(page.get_text("text", sort=True) for page in document)
        finally:
            document.close()
    except (ImportError, OSError):
        from io import BytesIO
        from pypdf import PdfReader

        return "\n\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(content)).pages)


def _extract_docx(content: bytes) -> str:
    from io import BytesIO

    try:
        with zipfile.ZipFile(BytesIO(content)) as archive:
            xml = archive.read("word/document.xml")
    except (KeyError, zipfile.BadZipFile) as error:
        raise ValueError("The DOCX file is invalid or corrupted") from error
    root = ElementTree.fromstring(xml)
    paragraphs = []
    for paragraph in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
        text = "".join(node.text or "" for node in paragraph.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"))
        if text.strip():
            paragraphs.append(text.strip())
    return "\n\n".join(paragraphs)


def content_type(filename: str) -> str:
    return mimetypes.guess_type(filename)[0] or "application/octet-stream"


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def detect_changes(old_text: str, proposed_text: str, *, partial_amendment: bool) -> list[dict]:
    proposed = _paragraphs(proposed_text)
    current = _paragraphs(old_text)
    if not proposed:
        return [{"section": "Extraction warning", "type": "added", "old_content": None, "proposed_content": "No machine-readable text was extracted. Review the original file manually.", "summary": "Manual quality review is required.", "required": True}]
    if not current:
        return [{"section": f"Section {index + 1}", "type": "added", "old_content": None, "proposed_content": paragraph, "summary": "New content introduced in the original document.", "required": True} for index, paragraph in enumerate(proposed)]

    changes = []
    matched: set[int] = set()
    for index, paragraph in enumerate(proposed):
        scores = [(SequenceMatcher(None, old.lower(), paragraph.lower()).ratio(), old_index, old) for old_index, old in enumerate(current) if old_index not in matched]
        score, old_index, old = max(scores, default=(0.0, -1, ""))
        if score >= 0.92:
            matched.add(old_index)
            changes.append({"section": _section_name(paragraph, index), "type": "unchanged", "old_content": old, "proposed_content": paragraph, "summary": "No semantic change detected.", "required": False})
        elif score >= 0.28:
            matched.add(old_index)
            changes.append({"section": _section_name(paragraph, index), "type": "modified", "old_content": old, "proposed_content": paragraph, "summary": "Existing content was modified and requires reviewer confirmation.", "required": True})
        else:
            changes.append({"section": _section_name(paragraph, index), "type": "added", "old_content": None, "proposed_content": paragraph, "summary": "New content was added.", "required": True})
    if not partial_amendment:
        for old_index, old in enumerate(current):
            if old_index not in matched:
                changes.append({"section": _section_name(old, old_index), "type": "removed", "old_content": old, "proposed_content": None, "summary": "Existing content is absent from the proposed full version.", "required": True})
    return changes


def _paragraphs(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"\n\s*\n|(?<=\.)\s+(?=\d+(?:\.\d+)*\s)", text) if len(part.split()) >= 3]


def _section_name(paragraph: str, index: int) -> str:
    match = re.match(r"(\d+(?:\.\d+)*)\s+([^.!?]{1,60})", paragraph)
    return f"{match.group(1)} {match.group(2).strip()}" if match else f"Section {index + 1}"


def index_approved_version(version: dict, title: str) -> int:
    text = version["extracted_text"].strip()
    if not text:
        raise ValueError("A version without extracted text cannot be indexed")
    paragraphs = _paragraphs(text) or [text]
    chunks = [
        Chunk(
            chunk_id=f"{version['document_id']}:{version['version_id']}:{index}",
            doc_id=version["document_id"],
            doc_title=title,
            version=version["version_number"].lstrip("v"),
            effective_date=version["effective_date"],
            status="current",
            page=1,
            section=f"section-{index}",
            text=paragraph,
        )
        for index, paragraph in enumerate(paragraphs, start=1)
    ]
    store = VectorStore(GOVERNED_CHROMA_PATH, collection_name=GOVERNED_COLLECTION)
    store.delete_document(version["document_id"])
    store.add_chunks(chunks, get_embedder().embed_passages([chunk.index_text for chunk in chunks]))
    return len(chunks)
