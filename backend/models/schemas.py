"""
Pydantic models for API request/response schemas
"""

from typing import List, Optional
from pydantic import BaseModel, Field


# ============================================================================
# REQUEST MODELS
# ============================================================================

class ChatMessage(BaseModel):
    """A single chat message"""
    role: str = Field(..., description="Role: 'user' or 'assistant'")
    content: str = Field(..., description="Message content")


class AskRequest(BaseModel):
    """Request model for /api/ask endpoint"""
    question: str = Field(..., min_length=1, description="Question to ask")
    top_k: Optional[int] = Field(default=5, ge=1, le=20, description="Number of context chunks")
    min_similarity: Optional[float] = Field(default=0.5, ge=0.0, le=1.0, description="Minimum similarity threshold")
    stream: Optional[bool] = Field(default=True, description="Stream response")
    mode: Optional[str] = Field(default="rag", description="Mode: 'rag' (documents only), 'llm' (LLM + documents), or 'direct' (LLM only, no RAG)")
    history: Optional[List[ChatMessage]] = Field(default=[], description="Conversation history for multi-turn chat")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "question": "What PPE is required on construction sites?",
                    "top_k": 5,
                    "min_similarity": 0.5,
                    "stream": True,
                    "mode": "rag"
                }
            ]
        }
    }


class SearchRequest(BaseModel):
    """Request model for /api/search endpoint"""
    query: str = Field(..., min_length=1, description="Search query")
    top_k: Optional[int] = Field(default=5, ge=1, le=20, description="Number of results")
    min_similarity: Optional[float] = Field(default=0.5, ge=0.0, le=1.0, description="Minimum similarity threshold")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "query": "fall protection requirements",
                    "top_k": 5,
                    "min_similarity": 0.5
                }
            ]
        }
    }


# ============================================================================
# RESPONSE MODELS
# ============================================================================

class Source(BaseModel):
    """Source information for a search result"""
    file_name: str
    page_or_line: int = Field(description="Page number (PDF) or line number (text)")
    total_pages_or_lines: int
    chunk_index: int
    chunk_total: int
    similarity: float
    is_text_file: bool = False
    date: Optional[str] = None


class SearchResult(BaseModel):
    """Single search result"""
    rank: int
    content: str
    source: Source
    similarity: float


class SearchResponse(BaseModel):
    """Response model for /api/search endpoint"""
    query: str
    results: List[SearchResult]
    total_results: int


class AskResponse(BaseModel):
    """Response model for /api/ask endpoint (non-streaming)"""
    question: str
    answer: str
    sources: List[Source]
    num_contexts: int
    source_type: str = Field(
        default="documents",
        description="Data source: 'documents' (RAG only), 'llm' (LLM only), 'documents+llm' (combined), 'direct' (direct LLM)"
    )


class HealthResponse(BaseModel):
    """Response model for /api/health endpoint"""
    status: str
    embedding_provider: str
    embedding_model: str
    llm_model: str
    chroma_db_path: str
    documents_count: int


class DocumentInfo(BaseModel):
    """Information about an indexed document"""
    file_name: str
    file_type: str
    chunks_count: int
    date: Optional[str] = None


class DocumentsResponse(BaseModel):
    """Response model for /api/documents endpoint"""
    total_documents: int
    total_chunks: int
    documents: List[DocumentInfo]
