"""File validation and bounded, isolated parser invocation."""

import hashlib
import os
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from .formats import ExtractionError
from .models import ExtractionResult

MAX_FILE_BYTES = 25 * 1024 * 1024
WORKER_TIMEOUT = 50
PREVIEW_TIMEOUT = 10
BACKEND = Path(__file__).resolve().parents[2]
_WORKER_SLOTS = threading.BoundedSemaphore(2)


def read_original(path: Path | str) -> bytes:
    path = Path(path)
    if os.name == "posix":
        descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        file = os.fdopen(descriptor, "rb")
    else:
        if not path.is_file() or path.is_symlink():
            raise ExtractionError("source_file_unavailable")
        file = path.open("rb")
    with file:
        info = os.fstat(file.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ExtractionError("source_file_unavailable")
        if info.st_size > MAX_FILE_BYTES:
            raise ExtractionError("source_file_size_limit")
        data = file.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise ExtractionError("source_file_size_limit")
    if not data:
        raise ExtractionError("source_file_empty")
    return data


def _run_worker(data: bytes, command: str, timeout: int, *args: str) -> bytes:
    if not _WORKER_SLOTS.acquire(blocking=False):
        raise ExtractionError("worker_capacity_exceeded")
    try:
        with tempfile.TemporaryDirectory(prefix="aegis-extraction-") as temp_dir:
            path = Path(temp_dir) / "original"
            result = Path(temp_dir) / "result"
            path.write_bytes(data)
            env = {
                key: value for key, value in os.environ.items()
                if key in {"PATH", "LANG", "LC_ALL", "SYSTEMROOT", "TESSDATA_PREFIX", "AEGIS_OCR_LANGUAGES"}
            }
            env.update({"OMP_THREAD_LIMIT": "1", "PYTHONUTF8": "1"})
            with subprocess.Popen(
                [sys.executable, "-m", "app.document_extraction.worker", command,
                 str(path), str(result), *args],
                cwd=BACKEND, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, start_new_session=os.name == "posix",
            ) as process:
                try:
                    process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    if os.name == "posix":
                        try:
                            os.killpg(process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                    else:
                        process.kill()
                    process.wait()
                    raise ExtractionError("worker_timeout") from None
                if process.returncode or not result.is_file():
                    raise ExtractionError("worker_failed")
            with result.open("rb") as file:
                payload = file.read(16 * 1024 * 1024 + 1)
            if len(payload) > 16 * 1024 * 1024:
                raise ExtractionError("worker_output_limit")
            return payload
    finally:
        _WORKER_SLOTS.release()


def extract_document(file_path: Path | str, document_id: str, version_id: str, *,
                     mime_type: str | None = None, filename: str | None = None) -> ExtractionResult:
    """Extract an immutable vault source without publishing any trusted evidence."""
    start = time.monotonic()
    digest = None
    try:
        data = read_original(file_path)
        digest = hashlib.sha256(data).hexdigest()
        payload = _run_worker(data, "extract", WORKER_TIMEOUT, (filename or Path(file_path).name)[:255],
                              (mime_type or "")[:255], document_id, version_id)
        result = ExtractionResult.model_validate_json(payload)
        if result.source_sha256 != digest:
            raise ExtractionError("source_fingerprint_mismatch")
    except (ExtractionError, OSError, ValueError) as exc:
        code = str(exc) if isinstance(exc, ExtractionError) else "source_or_worker_unavailable"
        result = ExtractionResult(
            document_id=document_id, version_id=version_id, status="EXTRACTION_FAILED",
            quality="FAILED", warnings=[code], coverage_warnings=[code], source_sha256=digest,
        )
    result.elapsed_ms = round((time.monotonic() - start) * 1000)
    return result


def preview_page(data: bytes, doc_format: str, page: int) -> bytes:
    return _run_worker(data, "preview", PREVIEW_TIMEOUT, doc_format, str(page))
