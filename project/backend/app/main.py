import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import db
from app.api.routes.audit import router as audit_router
from app.api.routes.auth import router as auth_router
from app.api.routes.chat import router as chat_router
from app.api.routes.verify import router as verify_router
from app.api.routes.reviews import router as reviews_router
from app.api.routes.document_extractions import router as document_extractions_router
from app.api.routes.documents import router as documents_router
from app.api.routes.admin import router as admin_router
from app.document_vault.adapters import DocumentExtractionVaultAdapter, ManagedEvidenceProvider
from app.document_vault.repository import init_document_vault_db
from app.document_vault.service import DocumentVaultService
from app.document_vault.storage import DocumentStorage
from app.document_vault.middleware import DocumentUploadLimitMiddleware
from app.document_extraction.service import init_extraction_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    storage = DocumentStorage()
    storage.ensure_root()
    conn = db.connect()
    try:
        db.init_db(conn)
        init_extraction_db(conn)
        init_document_vault_db(conn)
        DocumentVaultService(conn, storage).recover_pending_storage()
    finally:
        conn.close()
    app.state.document_storage = storage
    app.state.document_extraction_vault = DocumentExtractionVaultAdapter(db.connect, storage)
    app.state.managed_document_evidence_provider = ManagedEvidenceProvider(db.connect, storage)
    yield


app = FastAPI(
    title="AEGIS AI API",
    description="Multi-Agent AI Verification and Security Framework",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(DocumentUploadLimitMiddleware)

# Frontend origins allowed to call this API
allowed_origins = [
    "http://localhost:3000",
    "https://lknex-sliit.vercel.app",
    "https://lknex-sliit-g00myfqzy-saduminas-projects.vercel.app",
]

# Optional extra origins via env var (comma-separated, no trailing slash)
extra = os.getenv("CORS_ORIGINS", "")
allowed_origins += [o.strip().rstrip("/") for o in extra.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    # Matches lknex-sliit.vercel.app and all preview URLs like
    # lknex-sliit-g00myfqzy-saduminas-projects.vercel.app
    allow_origin_regex=r"https://lknex-sliit.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


@app.get("/")
def root():
    return {"message": "Welcome to AEGIS AI API", "status": "running"}


@app.get("/api/health")
def health_check():
    return {"status": "healthy", "project": "AEGIS AI"}


app.include_router(verify_router)
app.include_router(audit_router)
app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(reviews_router)
app.include_router(document_extractions_router)
app.include_router(documents_router)
app.include_router(admin_router)
