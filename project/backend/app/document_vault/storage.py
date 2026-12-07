"""Private, immutable storage for uploaded document originals."""

import hashlib
import os
import re
import stat
import uuid
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from typing import BinaryIO

from app.document_extraction.formats import ExtractionError, detect_format

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
_KEY_PATTERN = re.compile(r"^[0-9a-f]{32}$")
_FORMAT_EXTENSIONS = {
    "pdf": {"pdf"},
    "docx": {"docx"},
    "txt": {"txt"},
    "md": {"md", "markdown"},
    "csv": {"csv"},
    "html": {"html", "htm"},
    "rtf": {"rtf"},
    "xlsx": {"xlsx"},
    "pptx": {"pptx"},
    "png": {"png"},
    "jpeg": {"jpg", "jpeg"},
    "tiff": {"tif", "tiff"},
    "bmp": {"bmp"},
    "webp": {"webp"},
}
_MEDIA_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "txt": "text/plain",
    "md": "text/markdown",
    "csv": "text/csv",
    "html": "text/html",
    "rtf": "application/rtf",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "png": "image/png",
    "jpeg": "image/jpeg",
    "tiff": "image/tiff",
    "bmp": "image/bmp",
    "webp": "image/webp",
}


class UploadTooLarge(Exception):
    pass


class EmptyUpload(Exception):
    pass


class UnsupportedUpload(Exception):
    pass


class UnsafeStorage(Exception):
    pass


@dataclass(frozen=True)
class StagedUpload:
    staging_key: str
    size_bytes: int
    source_sha256: str
    detected_format: str
    media_type: str


def display_filename(filename: str | None) -> str:
    """Keep only a bounded display basename; never use it to resolve storage."""
    candidate = (filename or "").replace("\\", "/").split("/")[-1]
    candidate = "".join(char for char in candidate if char >= " " and char != "\x7f").strip()
    return candidate[:255] or "document"


class DocumentStorage:
    def __init__(self, root: Path | str | None = None):
        configured = root or os.getenv("AEGIS_DOCUMENT_STORAGE_DIR")
        if configured:
            path = Path(configured)
            if not path.is_absolute():
                path = Path(__file__).resolve().parents[2] / path
        else:
            path = Path(__file__).resolve().parents[2] / "data" / "private_documents"
        self.configured_root = path.absolute()
        self.root = path.resolve()
        self.staging_dir = self.root / ".staging"
        self.objects_dir = self.root / "objects"

    def ensure_root(self) -> None:
        if self.configured_root.is_symlink():
            raise UnsafeStorage("document_storage_root_is_symlink")
        backend_dir = Path(__file__).resolve().parents[2]
        frontend_public = backend_dir.parent.parent / "frontend" / "public"
        for public_root in (backend_dir / "app", frontend_public):
            resolved_public = public_root.resolve()
            if self.root == resolved_public or resolved_public in self.root.parents:
                raise UnsafeStorage("document_storage_must_be_private")

        self.root.mkdir(parents=True, exist_ok=True)
        if self.root.is_symlink() or not self.root.is_dir():
            raise UnsafeStorage("invalid_document_storage_root")
        self.staging_dir.mkdir(mode=0o700, exist_ok=True)
        self.objects_dir.mkdir(mode=0o700, exist_ok=True)
        for directory in (self.root, self.staging_dir, self.objects_dir):
            if directory.is_symlink() or not directory.is_dir():
                raise UnsafeStorage("invalid_document_storage_directory")
            if os.name != "nt":
                directory.chmod(0o700)

    @staticmethod
    def _open_exclusive(path: Path) -> int:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        return os.open(path, flags, 0o600)

    def stage(
        self,
        source: BinaryIO,
        filename: str | None,
        mime_type: str | None,
    ) -> tuple[StagedUpload, str]:
        self.ensure_root()
        staging_key = uuid.uuid4().hex
        path = self.staging_dir / staging_key
        fd = self._open_exclusive(path)
        digest = hashlib.sha256()
        size = 0
        try:
            with os.fdopen(fd, "wb") as target:
                while True:
                    chunk = source.read(64 * 1024)
                    if not chunk:
                        break
                    if not isinstance(chunk, bytes):
                        raise UnsupportedUpload("invalid_upload_stream")
                    size += len(chunk)
                    if size > MAX_UPLOAD_BYTES:
                        raise UploadTooLarge
                    digest.update(chunk)
                    target.write(chunk)
                target.flush()
                os.fsync(target.fileno())

            if size == 0:
                raise EmptyUpload
            safe_name = display_filename(filename)
            extension = PureWindowsPath(safe_name).suffix.lower().lstrip(".")
            allowed_extensions = {
                extension for values in _FORMAT_EXTENSIONS.values() for extension in values
            }
            if extension not in allowed_extensions:
                raise UnsupportedUpload("unsupported_file_extension")
            try:
                detected = detect_format(path, safe_name, mime_type)
            except ExtractionError as exc:
                raise UnsupportedUpload(str(exc)) from None
            if detected not in _FORMAT_EXTENSIONS:
                raise UnsupportedUpload("unsupported_file_format")
            if extension not in _FORMAT_EXTENSIONS[detected]:
                raise UnsupportedUpload("file_extension_does_not_match_content")
            return (
                StagedUpload(
                    staging_key=staging_key,
                    size_bytes=size,
                    source_sha256=digest.hexdigest(),
                    detected_format=detected,
                    media_type=_MEDIA_TYPES[detected],
                ),
                safe_name,
            )
        except BaseException:
            self.remove_staged(staging_key)
            raise

    def staged_path(self, staging_key: str) -> Path:
        if not _KEY_PATTERN.fullmatch(staging_key):
            raise UnsafeStorage("invalid_staging_key")
        path = self.staging_dir / staging_key
        self._validate_file_path(path, self.staging_dir)
        return path

    def publish(self, staging_key: str, storage_key: str) -> Path:
        source = self.staged_path(staging_key)
        destination = self.object_path(storage_key, must_exist=False)
        try:
            os.link(source, destination, follow_symlinks=False)
        except FileExistsError:
            raise UnsafeStorage("immutable_document_already_exists") from None
        if os.name != "nt":
            try:
                destination.chmod(0o400)
            except OSError:
                destination.unlink(missing_ok=True)
                raise
        return destination

    def remove_staged(self, staging_key: str) -> None:
        if not _KEY_PATTERN.fullmatch(staging_key):
            raise UnsafeStorage("invalid_staging_key")
        path = self.staging_dir / staging_key
        if path.is_symlink():
            raise UnsafeStorage("staging_file_is_symlink")
        path.unlink(missing_ok=True)

    def object_path(self, storage_key: str, *, must_exist: bool = True) -> Path:
        if not _KEY_PATTERN.fullmatch(storage_key):
            raise UnsafeStorage("invalid_storage_key")
        path = self.objects_dir / storage_key
        if must_exist:
            self._validate_file_path(path, self.objects_dir)
        else:
            if self.objects_dir.is_symlink():
                raise UnsafeStorage("invalid_document_storage_directory")
        return path

    @staticmethod
    def _validate_file_path(path: Path, parent: Path) -> None:
        if parent.is_symlink() or path.is_symlink() or not path.is_file():
            raise UnsafeStorage("document_original_unavailable")
        resolved_parent = parent.resolve(strict=True)
        resolved_path = path.resolve(strict=True)
        if resolved_path.parent != resolved_parent:
            raise UnsafeStorage("document_storage_path_escape")

    @staticmethod
    def _open_readonly(path: Path):
        flags = os.O_RDONLY
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(path, flags)
        file_stat = os.fstat(fd)
        if not stat.S_ISREG(file_stat.st_mode) or file_stat.st_size > MAX_UPLOAD_BYTES:
            os.close(fd)
            raise UnsafeStorage("document_original_unavailable")
        return os.fdopen(fd, "rb")

    def verify(self, storage_key: str, expected_sha256: str) -> Path:
        path = self.object_path(storage_key)
        digest = hashlib.sha256()
        size = 0
        with self._open_readonly(path) as source:
            for chunk in iter(lambda: source.read(64 * 1024), b""):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise UnsafeStorage("document_original_unavailable")
                digest.update(chunk)
        if digest.hexdigest() != expected_sha256:
            raise UnsafeStorage("document_source_fingerprint_mismatch")
        return path

    def read_verified(self, storage_key: str, expected_sha256: str) -> bytes:
        path = self.object_path(storage_key)
        digest = hashlib.sha256()
        content = bytearray()
        with self._open_readonly(path) as source:
            while True:
                chunk = source.read(64 * 1024)
                if not chunk:
                    break
                content.extend(chunk)
                if len(content) > MAX_UPLOAD_BYTES:
                    raise UnsafeStorage("document_original_unavailable")
                digest.update(chunk)
        if not content:
            raise UnsafeStorage("document_original_unavailable")
        if digest.hexdigest() != expected_sha256:
            raise UnsafeStorage("document_source_fingerprint_mismatch")
        return bytes(content)

    def recover_staged(self, staging_key: str, storage_key: str, expected_sha256: str) -> bool:
        destination = self.object_path(storage_key, must_exist=False)
        if destination.exists():
            try:
                self.verify(storage_key, expected_sha256)
                return True
            except (OSError, UnsafeStorage):
                return False
        try:
            self.verify_staged(staging_key, expected_sha256)
            self.publish(staging_key, storage_key)
            self.verify(storage_key, expected_sha256)
            return True
        except (OSError, UnsafeStorage):
            return False

    def verify_staged(self, staging_key: str, expected_sha256: str) -> Path:
        path = self.staged_path(staging_key)
        digest = hashlib.sha256()
        size = 0
        with self._open_readonly(path) as source:
            for chunk in iter(lambda: source.read(64 * 1024), b""):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise UnsafeStorage("staged_upload_exceeds_limit")
                digest.update(chunk)
        if digest.hexdigest() != expected_sha256:
            raise UnsafeStorage("staged_source_fingerprint_mismatch")
        return path

    def remove_unreferenced_staging(self, referenced_keys: set[str], older_than: float) -> None:
        if not self.staging_dir.exists():
            return
        for path in self.staging_dir.iterdir():
            if path.name in referenced_keys or path.is_symlink():
                continue
            if path.stat().st_mtime < older_than and stat.S_ISREG(path.stat().st_mode):
                path.unlink()
