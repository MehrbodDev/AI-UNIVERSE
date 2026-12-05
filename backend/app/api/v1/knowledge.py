"""Knowledge base API routes."""

from __future__ import annotations

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Query,
    UploadFile,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import (
    AuthContext,
    get_current_auth,
    require_csrf,
)
from app.core.throttle import Throttle, get_throttle
from app.db.session import get_db
from app.schemas.knowledge import (
    DocumentListResponse,
    DocumentPublic,
    KnowledgeAskRequest,
    KnowledgeAskResponse,
)
from app.services import knowledge


router = APIRouter(prefix="/knowledge", tags=["Knowledge Base"])


@router.get("/documents", response_model=DocumentListResponse)
async def list_documents(
    search: str | None = Query(default=None, max_length=200),
    auth: AuthContext = Depends(get_current_auth),
    db: AsyncSession = Depends(get_db),
):
    documents, total = await knowledge.list_documents(
        db,
        auth.user,
        search=search,
    )

    return DocumentListResponse(
        documents=documents,
        total=total,
    )


@router.post("/documents", response_model=DocumentPublic)
async def upload_document(
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
):
    return await knowledge.create_document(
        db,
        auth.user,
        file,
        title,
    )


@router.delete("/documents/{document_id}")
async def delete_document(
    document_id: str,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db),
):
    await knowledge.delete_document(db, auth.user, document_id)

    return {"status": "deleted"}


@router.post("/ask", response_model=KnowledgeAskResponse)
async def ask_documents(
    payload: KnowledgeAskRequest,
    auth: AuthContext = Depends(require_csrf),
    throttle: Throttle = Depends(get_throttle),
    db: AsyncSession = Depends(get_db),
):
    return await knowledge.ask_documents(
        db,
        auth.user,
        payload,
        throttle=throttle,
    )
