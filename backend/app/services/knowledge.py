"""Knowledge base document ingestion and grounded questions."""

from __future__ import annotations

import re
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.throttle import Throttle
from app.db.models import KnowledgeDocument, User
from app.providers.registry import registry
from app.schemas.knowledge import (
    Citation,
    DocumentPublic,
    KnowledgeAskRequest,
    KnowledgeAskResponse,
)
from app.services.modules import build_system_prompt
from app.services.orchestration import execute_provider
from app.services.usage import (
    ensure_quota,
    release_spend,
    reserve_spend,
    settle_spend,
)


MAX_DOCUMENT_BYTES = 1_000_000
ALLOWED_CONTENT_TYPES = {
    "text/plain",
    "text/markdown",
    "text/x-markdown",
    "application/json",
}
ALLOWED_SUFFIXES = {".txt", ".md", ".markdown", ".json"}
MAX_CONTEXT_DOCUMENTS = 20
MAX_CHUNKS = 4
MAX_CHUNK_CHARS = 900


def _sanitize_filename(filename: str) -> str:
    name = Path(filename or "document.txt").name
    cleaned = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()

    if not cleaned:
        cleaned = "document.txt"

    return cleaned[:255]


async def create_document(
    db: AsyncSession,
    user: User,
    upload: UploadFile,
    title: str | None,
) -> DocumentPublic:
    filename = _sanitize_filename(upload.filename or "document.txt")
    suffix = Path(filename).suffix.lower()
    content_type = (upload.content_type or "").lower().split(";")[0].strip()

    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only .txt, .md, .markdown, and .json files are supported.",
        )

    if content_type and content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported document content type.",
        )

    raw = await upload.read(MAX_DOCUMENT_BYTES + 1)

    if len(raw) > MAX_DOCUMENT_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Document exceeds the 1 MB limit.",
        )

    if b"\x00" in raw:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Binary documents are not supported.",
        )

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document must be valid UTF-8 text.",
        ) from None

    if not text.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Document is empty.",
        )

    resolved_title = (title or Path(filename).stem).strip()[:200]

    if not resolved_title:
        resolved_title = "Untitled document"

    document = KnowledgeDocument(
        user_id=user.id,
        title=resolved_title,
        filename=filename,
        mime_type=content_type or "text/plain",
        size_bytes=len(raw),
        content=text,
    )

    db.add(document)
    await db.commit()
    await db.refresh(document)

    return to_document_public(document)


def to_document_public(document: KnowledgeDocument) -> DocumentPublic:
    preview = " ".join(document.content.split())[:280]

    return DocumentPublic(
        id=document.id,
        title=document.title,
        filename=document.filename,
        mime_type=document.mime_type,
        size_bytes=document.size_bytes,
        created_at=document.created_at,
        content_preview=preview,
    )


async def list_documents(
    db: AsyncSession,
    user: User,
    *,
    search: str | None,
) -> tuple[list[DocumentPublic], int]:
    conditions = [KnowledgeDocument.user_id == user.id]

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        conditions.append(
            or_(
                KnowledgeDocument.title.ilike(pattern),
                KnowledgeDocument.filename.ilike(pattern),
                KnowledgeDocument.content.ilike(pattern),
            )
        )

    total = await db.scalar(
        select(func.count())
        .select_from(KnowledgeDocument)
        .where(*conditions)
    ) or 0

    result = await db.execute(
        select(KnowledgeDocument)
        .where(*conditions)
        .order_by(KnowledgeDocument.created_at.desc())
    )

    return [
        to_document_public(document)
        for document in result.scalars().all()
    ], int(total)


async def get_document(
    db: AsyncSession,
    user: User,
    document_id: str,
) -> KnowledgeDocument:
    result = await db.execute(
        select(KnowledgeDocument).where(
            KnowledgeDocument.id == document_id,
            KnowledgeDocument.user_id == user.id,
        )
    )
    document = result.scalar_one_or_none()

    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    return document


async def delete_document(
    db: AsyncSession,
    user: User,
    document_id: str,
) -> None:
    document = await get_document(db, user, document_id)

    await db.delete(document)
    await db.commit()


def _chunks(content: str) -> list[str]:
    paragraphs = [
        paragraph.strip()
        for paragraph in re.split(r"\n\s*\n", content)
        if paragraph.strip()
    ]
    chunks: list[str] = []
    buffer = ""

    for paragraph in paragraphs:
        candidate = (
            f"{buffer}\n\n{paragraph}" if buffer else paragraph
        )

        if len(candidate) <= MAX_CHUNK_CHARS:
            buffer = candidate
        else:
            if buffer:
                chunks.append(buffer)

            buffer = paragraph[:MAX_CHUNK_CHARS]

    if buffer:
        chunks.append(buffer)

    return chunks


def _keywords(value: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]+", value.lower())
        if len(token) >= 3
    }


def _select_chunks(
    documents: list[KnowledgeDocument],
    question: str,
) -> list[tuple[KnowledgeDocument, str, int]]:
    question_terms = _keywords(question)
    scored: list[tuple[KnowledgeDocument, str, int]] = []

    for document in documents:
        for chunk in _chunks(document.content):
            terms = _keywords(chunk)
            score = len(question_terms & terms)

            if document.title.lower() in question.lower():
                score += 2

            scored.append((document, chunk, score))

    scored.sort(key=lambda item: item[2], reverse=True)

    return scored[:MAX_CHUNKS]


async def ask_documents(
    db: AsyncSession,
    user: User,
    payload: KnowledgeAskRequest,
    *,
    throttle: Throttle | None = None,
) -> KnowledgeAskResponse:
    if not registry.has_provider(payload.provider_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Provider '{payload.provider_id}' is not registered and "
                "cannot answer knowledge questions."
            ),
        )

    if payload.document_ids:
        result = await db.execute(
            select(KnowledgeDocument).where(
                KnowledgeDocument.user_id == user.id,
                KnowledgeDocument.id.in_(payload.document_ids),
            )
        )
        documents = list(result.scalars().all())
    else:
        result = await db.execute(
            select(KnowledgeDocument)
            .where(KnowledgeDocument.user_id == user.id)
            .order_by(KnowledgeDocument.created_at.desc())
            .limit(MAX_CONTEXT_DOCUMENTS)
        )
        documents = list(result.scalars().all())

    if not documents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Upload or select at least one document first.",
        )

    selected = _select_chunks(documents, payload.question)

    if not selected:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No document content was available for grounding.",
        )

    context_parts = [
        f"[Document: {document.title}]\n{chunk}"
        for document, chunk, _ in selected
    ]

    system = build_system_prompt(
        "knowledge",
        context="\n\n".join(context_parts),
    )

    await ensure_quota(
        db,
        user,
        requested=1,
        throttle=throttle,
    )
    reservation = await reserve_spend(
        db,
        user,
        [payload.provider_id],
    )

    try:
        result = await execute_provider(
            payload.provider_id,
            payload.question,
            system=system,
        )
    except Exception:
        await release_spend(db, user, reservation)
        raise

    await settle_spend(db, user, reservation, [result])
    await db.commit()

    if result.status != "success" or not result.reply:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                result.error.message
                if result.error
                else "Provider request failed."
            ),
        )

    citations: list[Citation] = []
    seen: set[str] = set()

    for document, chunk, _ in selected:
        if document.id in seen:
            continue

        seen.add(document.id)
        citations.append(
            Citation(
                document_id=document.id,
                title=document.title,
                snippet=" ".join(chunk.split())[:240],
            )
        )

    return KnowledgeAskResponse(
        answer=result.reply,
        provider=result.provider,
        model=result.model or "unknown",
        citations=citations,
    )
