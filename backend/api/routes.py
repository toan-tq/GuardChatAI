"""
API Routes - FastAPI endpoints
"""

import json
import traceback
from typing import AsyncGenerator
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from backend.config import EMBEDDING_PROVIDER, CHROMA_DB_PATH
from backend.models.schemas import (
    AskRequest,
    AskResponse,
    SearchRequest,
    SearchResponse,
    SearchResult,
    Source,
    HealthResponse,
    DocumentsResponse,
    DocumentInfo,
)
from backend.services.rag import get_rag_service
from backend.services.embedding import get_embedding_service
from backend.services.vectordb import get_vectordb_service
from backend.services.llm import get_llm_service
from backend.services.indexing import get_indexing_service
from backend.services.state import get_state_manager


router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint.
    Returns status of all services.
    """
    try:
        embedding_service = get_embedding_service()
        vectordb_service = get_vectordb_service()
        llm_service = get_llm_service()

        return HealthResponse(
            status="healthy",
            embedding_provider=EMBEDDING_PROVIDER,
            embedding_model=embedding_service.model_name,
            llm_model=llm_service.model_name,
            chroma_db_path=str(CHROMA_DB_PATH),
            documents_count=vectordb_service.count()
        )
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Service unhealthy: {e}")


@router.get("/documents", response_model=DocumentsResponse)
async def list_documents():
    """
    List all indexed documents.
    """
    try:
        vectordb_service = get_vectordb_service()
        info = vectordb_service.get_documents_info()

        return DocumentsResponse(
            total_documents=info["total_documents"],
            total_chunks=info["total_chunks"],
            documents=[
                DocumentInfo(
                    file_name=doc["file_name"],
                    file_type=doc["file_type"],
                    chunks_count=doc["chunks_count"],
                    date=doc.get("date")
                )
                for doc in info["documents"]
            ]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/search", response_model=SearchResponse)
async def search(request: SearchRequest):
    """
    Vector search endpoint.
    Returns relevant document chunks without LLM generation.
    """
    try:
        rag_service = get_rag_service()

        results = rag_service.search(
            query=request.query,
            top_k=request.top_k,
            min_similarity=request.min_similarity
        )

        return SearchResponse(
            query=request.query,
            results=[
                SearchResult(
                    rank=r["rank"],
                    content=r["content"],
                    similarity=r["similarity"],
                    source=Source(
                        file_name=r["file_name"],
                        page_or_line=r["page_or_line"],
                        total_pages_or_lines=r["total_pages_or_lines"],
                        chunk_index=r["chunk_index"],
                        chunk_total=r["chunk_total"],
                        similarity=r["similarity"],
                        is_text_file=r["is_text_file"],
                        date=r["date"]
                    )
                )
                for r in results
            ],
            total_results=len(results)
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/ask")
async def ask(request: AskRequest):
    """
    Query endpoint - routes to direct LLM or RAG based on mode.
    """
    # 🔒 Check if system is blocked (analyzing image)
    state_manager = get_state_manager()
    if state_manager.is_blocked():
        block_reason = state_manager.get_block_reason()
        print(f"\n⚠️  Chat blocked: {block_reason}")
        raise HTTPException(
            status_code=503,
            detail=block_reason
        )

    print(f"\n{'#'*60}")
    print(f"# API /ask called")
    print(f"# Question: {request.question[:50]}...")
    print(f"# Mode: {request.mode}")
    print(f"# History: {len(request.history or [])} messages")
    print(f"{'#'*60}")

    try:
        history = [{"role": m.role, "content": m.content} for m in (request.history or [])]

        # DIRECT MODE: bypass RAG, call LLM directly
        if request.mode == "direct":
            if request.stream:
                return StreamingResponse(
                    stream_direct_chat(request.question, history),
                    media_type="text/event-stream",
                    headers={
                        "Cache-Control": "no-cache",
                        "Connection": "keep-alive",
                        "X-Accel-Buffering": "no",
                    }
                )
            else:
                llm = get_llm_service()
                messages = build_direct_messages(request.question, history)
                answer = llm.chat(messages)
                return {"question": request.question, "answer": answer, "sources": [], "source_type": "direct"}

        # RAG/LLM MODE: use RAG service
        rag_service = get_rag_service()

        if request.stream:
            return StreamingResponse(
                stream_response(rag_service, request.question, request.top_k, request.min_similarity, request.mode, history),
                media_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "Connection": "keep-alive",
                    "X-Accel-Buffering": "no",
                }
            )
        else:
            result = rag_service.ask(
                question=request.question,
                top_k=request.top_k,
                min_similarity=request.min_similarity,
                stream=False,
                mode=request.mode,
                history=history
            )
            return AskResponse(
                question=result["question"],
                answer=result["answer"],
                sources=[
                    Source(
                        file_name=s["file_name"],
                        page_or_line=s["page_or_line"],
                        total_pages_or_lines=s["total_pages_or_lines"],
                        chunk_index=s["chunk_index"],
                        chunk_total=s["chunk_total"],
                        similarity=s["similarity"],
                        is_text_file=s["is_text_file"],
                        date=s["date"]
                    )
                    for s in result["sources"]
                ],
                num_contexts=result["num_contexts"],
                source_type=result["source_type"]
            )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def build_direct_messages(question: str, history: list) -> list:
    """Build messages for direct LLM chat (no RAG)."""
    messages = [{"role": "system", "content": "You are a helpful assistant. Answer concisely."}]
    # Add last 6 history messages
    for msg in history[-6:]:
        messages.append({"role": msg["role"], "content": msg["content"][:300]})
    # Append markdown formatting hint silently (user doesn't see this)
    question_with_hint = f"{question}\n\n[Format your response using markdown: use **bold** for key terms, bullet/numbered lists, `code` for technical terms, and ### headings for structure]"
    messages.append({"role": "user", "content": question_with_hint})
    return messages


async def stream_direct_chat(question: str, history: list) -> AsyncGenerator[str, None]:
    """Stream direct LLM chat - NO RAG, NO ChromaDB."""
    print(f"\n{'='*50}")
    print(f"📥 DIRECT CHAT: {question[:50]}...")
    print(f"📜 History: {len(history)} messages")

    try:
        llm = get_llm_service()
        messages = build_direct_messages(question, history)

        total_chars = sum(len(m['content']) for m in messages)
        print(f"🚀 Messages to send: {len(messages)}, total chars: {total_chars}")
        for i, m in enumerate(messages):
            print(f"   [{i}] {m['role']}: ({len(m['content'])} chars) {m['content'][:80]}...")

        token_count = 0
        print(f"⏳ Starting LLM stream...")

        for token in llm.chat_stream(messages):
            token_count += 1
            if token_count <= 3:
                print(f"   Token {token_count}: '{token[:20]}...'")
            data = json.dumps({"type": "token", "content": token})
            yield f"data: {data}\n\n"

        print(f"✅ Stream complete: {token_count} tokens")

        if token_count == 0:
            print(f"⚠️ WARNING: No tokens received from LLM!")
            yield f"data: {json.dumps({'type': 'error', 'message': 'LLM returned empty response. Try again.'})}\n\n"

        yield f"data: {json.dumps({'type': 'source_type', 'source_type': 'direct'})}\n\n"
        yield f"data: {json.dumps({'type': 'done'})}\n\n"
        print(f"{'='*50}\n")

    except Exception as e:
        print(f"❌ Direct chat error: {e}")
        traceback.print_exc()
        yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"


async def stream_response(
    rag_service,
    question: str,
    top_k: int,
    min_similarity: float,
    mode: str = "rag",
    history: list = None
) -> AsyncGenerator[str, None]:
    """
    Generate Server-Sent Events for streaming response.

    SSE Format:
    - data: {"type": "token", "content": "..."}
    - data: {"type": "sources", "sources": [...]}
    - data: {"type": "source_type", "source_type": "..."}
    - data: {"type": "done"}
    - data: {"type": "error", "message": "..."}
    """
    try:
        for chunk in rag_service.ask_stream(question, top_k, min_similarity, mode, history or []):
            if chunk["type"] == "token":
                data = json.dumps({"type": "token", "content": chunk["content"]})
                yield f"data: {data}\n\n"
            elif chunk["type"] == "source_type":
                data = json.dumps({"type": "source_type", "source_type": chunk["source_type"]})
                yield f"data: {data}\n\n"
            elif chunk["type"] == "sources":
                data = json.dumps({"type": "sources", "sources": chunk["sources"]})
                yield f"data: {data}\n\n"

        # Send done signal
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    except RuntimeError as e:
        # Known errors (Ollama connection, timeout, etc.)
        error_data = json.dumps({"type": "error", "message": str(e)})
        yield f"data: {error_data}\n\n"
    except Exception as e:
        # Unexpected errors - log full traceback
        print(f"Stream error: {traceback.format_exc()}")
        error_data = json.dumps({
            "type": "error",
            "message": f"Unexpected error: {str(e)}"
        })
        yield f"data: {error_data}\n\n"


@router.post("/reindex")
async def reindex_documents():
    """
    Re-index all documents in pdfs/ and texts/ folders.
    Skips already indexed documents (based on file hash).
    """
    try:
        indexing_service = get_indexing_service()
        stats = await indexing_service.index_all_documents()

        return {
            "status": "ok",
            "message": "Indexing complete",
            "vision_texts_generated": stats.get("vision_texts_generated", 0),
            "pdf_files": stats["pdf_files"],
            "pdf_chunks": stats["pdf_chunks"],
            "text_files": stats["text_files"],
            "text_chunks": stats["text_chunks"],
            "skipped": stats["skipped"],
            "total_chunks": get_vectordb_service().count()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
