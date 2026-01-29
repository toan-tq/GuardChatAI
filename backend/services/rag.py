"""
GuardChat AI - RAG Service
Orchestrates embedding, vector search, and LLM generation for safety compliance queries
"""

from typing import Dict, List, Generator, Any

from backend.config import RAG_TOP_K, RAG_MIN_SIMILARITY, INCLUDE_SOURCES
from backend.services.embedding import get_embedding_service
from backend.services.vectordb import get_vectordb_service
from backend.services.llm import get_llm_service



# Maximum history messages to include (to avoid context overflow)
MAX_HISTORY_MESSAGES = 6  # 3 exchanges (user + assistant pairs)
MAX_HISTORY_CHARS_PER_MSG = 300  # Truncate long messages in history
MAX_CONTEXT_CHARS = 4000  # Max chars for document context

# System prompts for different modes
# Note: /no_think disables Qwen3's thinking mode for faster responses
SYSTEM_PROMPT_RAG = """You are GuardChat AI, a safety compliance assistant for enterprises.
Your role is to answer questions about PPE (Personal Protective Equipment), safety regulations, and company policies ONLY based on the provided documents.

Instructions:
- Answer ONLY based on the context provided from company safety documents
- If the context does not contain relevant information, clearly state: "The documents do not contain information about this topic."
- DO NOT use your general knowledge - only information from the provided context
- Cite specific documents or sections when possible
- Respond in the same language as the user's question"""

SYSTEM_PROMPT_LLM = """You are GuardChat AI, a safety compliance assistant for enterprises.
Your role is to answer questions about PPE, safety regulations, and company policies using both provided documents and your general safety knowledge.

Instructions:
- First, check if the provided context contains relevant information
- If context is relevant, use it as the primary source
- If context is NOT relevant, you may supplement with general safety best practices
- Clearly indicate when information comes from documents vs general knowledge
- Respond in the same language as the user's question"""

SYSTEM_PROMPT_DIRECT = """You are GuardChat AI, a safety compliance assistant for enterprises.
Answer questions about workplace safety, PPE requirements, and compliance best practices.
Respond in the same language as the user's question."""


def truncate_message(content: str, max_chars: int = MAX_HISTORY_CHARS_PER_MSG) -> str:
    """Truncate message content to avoid context overflow."""
    if len(content) <= max_chars:
        return content
    return content[:max_chars] + "..."


def truncate_context(context: str, max_chars: int = MAX_CONTEXT_CHARS) -> str:
    """Truncate document context to avoid overflow."""
    if len(context) <= max_chars:
        return context
    # Try to cut at a sentence boundary
    truncated = context[:max_chars]
    last_period = truncated.rfind('. ')
    if last_period > max_chars * 0.7:
        truncated = truncated[:last_period + 1]
    return truncated + "\n[... truncated for context limit]"


def build_messages_for_rag(
    question: str,
    doc_context: str,
    history: list,
    mode: str
) -> list:
    """Build messages array for /api/chat with RAG context."""
    messages = []

    # Add system prompt based on mode
    if mode == "rag":
        system_content = SYSTEM_PROMPT_RAG
    elif mode == "llm":
        system_content = SYSTEM_PROMPT_LLM
    else:
        system_content = SYSTEM_PROMPT_DIRECT

    messages.append({"role": "system", "content": system_content})

    # Add conversation history (limited and truncated to avoid context overflow)
    limited_history = history[-MAX_HISTORY_MESSAGES:] if len(history) > MAX_HISTORY_MESSAGES else history
    for msg in limited_history:
        # Truncate long messages (especially assistant responses)
        content = msg["content"]
        if msg["role"] == "assistant":
            content = truncate_message(content, MAX_HISTORY_CHARS_PER_MSG)
        else:
            # User messages can be shorter
            content = truncate_message(content, MAX_HISTORY_CHARS_PER_MSG // 2)
        messages.append({"role": msg["role"], "content": content})

    # Add current question with document context (for RAG modes)
    if mode in ["rag", "llm"] and doc_context:
        # Truncate context to avoid overflow
        truncated_context = truncate_context(doc_context, MAX_CONTEXT_CHARS)
        user_content = f"Context from documents:\n{truncated_context}\n\nQuestion: {question}\n\n[Format your response using markdown: use **bold** for key terms, bullet/numbered lists, `code` for technical terms, and ### headings for structure]"
    else:
        user_content = f"{question}\n\n[Format your response using markdown: use **bold** for key terms, bullet/numbered lists, `code` for technical terms, and ### headings for structure]"

    messages.append({"role": "user", "content": user_content})

    # Log total message size for debugging
    total_chars = sum(len(m["content"]) for m in messages)
    print(f"📝 Request: {len(messages)} messages, ~{total_chars} chars, history={len(limited_history)}")

    # Warn if context is getting large
    if total_chars > 8000:
        print(f"⚠️ WARNING: Large context (~{total_chars} chars). Consider clearing chat history.")

    # Debug: Log message breakdown
    for i, m in enumerate(messages):
        role_emoji = "🤖" if m["role"] == "system" else "👤" if m["role"] == "user" else "💬"
        content_preview = m["content"][:100].replace("\n", " ")
        print(f"   [{i}] {role_emoji} {m['role']}: {len(m['content'])} chars - {content_preview}...")

    return messages


class RAGService:
    """
    RAG Service - Kết hợp embedding, search, và LLM để trả lời câu hỏi.
    """

    def __init__(self):
        self.embedding_service = get_embedding_service()
        self.vectordb_service = get_vectordb_service()
        self.llm_service = get_llm_service()

    def search(
        self,
        query: str,
        top_k: int = RAG_TOP_K,
        min_similarity: float = RAG_MIN_SIMILARITY
    ) -> List[Dict[str, Any]]:
        """
        Search for relevant documents.

        Args:
            query: Search query
            top_k: Number of results
            min_similarity: Minimum similarity threshold

        Returns:
            List of search results
        """
        # Get query embedding
        query_embedding = self.embedding_service.get_query_embedding(query)

        # Search in vector DB
        results = self.vectordb_service.search(
            query_embedding=query_embedding,
            top_k=top_k,
            min_similarity=min_similarity
        )

        return results

    def ask(
        self,
        question: str,
        top_k: int = RAG_TOP_K,
        min_similarity: float = RAG_MIN_SIMILARITY,
        stream: bool = False,
        mode: str = "rag",
        history: list = None
    ) -> Dict[str, Any]:
        """
        RAG query - retrieve context and generate answer (non-streaming).

        Args:
            question: User's question
            top_k: Number of context chunks
            min_similarity: Minimum similarity for context
            stream: If True, use ask_stream instead
            mode: 'rag' (documents only), 'llm' (LLM + documents), or 'direct' (LLM only)
            history: Conversation history [{"role": "user/assistant", "content": "..."}]

        Returns:
            Dictionary with answer, sources, and metadata
        """
        history = history or []

        if stream:
            # Collect streaming response
            full_answer = ""
            sources = []
            source_type = "rag"
            for chunk in self.ask_stream(question, top_k, min_similarity, mode, history):
                if chunk["type"] == "token":
                    full_answer += chunk["content"]
                elif chunk["type"] == "sources":
                    sources = chunk["sources"]
                elif chunk["type"] == "source_type":
                    source_type = chunk["source_type"]

            return {
                "question": question,
                "answer": full_answer,
                "sources": sources,
                "num_contexts": len(sources),
                "source_type": source_type
            }

        # Direct mode - bypass RAG entirely
        if mode == "direct":
            messages = build_messages_for_rag(question, "", history, "direct")
            answer = self.llm_service.chat(messages, stream=False)
            return {
                "question": question,
                "answer": answer,
                "sources": [],
                "num_contexts": 0,
                "source_type": "direct"
            }

        # Get relevant documents
        search_results = self.search(question, top_k, min_similarity)

        # Build document context string and sources
        doc_contexts = []
        sources = []

        for result in search_results:
            doc_contexts.append(result["content"])
            sources.append({
                "file_name": result["file_name"],
                "page_or_line": result["page_or_line"],
                "total_pages_or_lines": result["total_pages_or_lines"],
                "chunk_index": result["chunk_index"],
                "chunk_total": result["chunk_total"],
                "similarity": result["similarity"],
                "is_text_file": result["is_text_file"],
                "date": result["date"],
            })

        # Determine source_type based on mode and document availability
        if mode == "rag":
            source_type = "documents"
        else:
            # mode == "llm"
            source_type = "documents+llm" if doc_contexts else "llm"

        # Build document context string
        if doc_contexts:
            context_str = "\n\n".join([
                f"[Context {i+1}]\n{ctx}" for i, ctx in enumerate(doc_contexts)
            ])
        else:
            context_str = ""

        # Build messages for chat API
        messages = build_messages_for_rag(question, context_str, history, mode)

        # Generate answer
        answer = self.llm_service.chat(messages, stream=False)

        return {
            "question": question,
            "answer": answer,
            "sources": sources,
            "num_contexts": len(doc_contexts),
            "source_type": source_type
        }

    def ask_stream(
        self,
        question: str,
        top_k: int = RAG_TOP_K,
        min_similarity: float = RAG_MIN_SIMILARITY,
        mode: str = "rag",
        history: list = None
    ) -> Generator[Dict[str, Any], None, None]:
        """
        RAG query with streaming response.

        Yields dictionaries with:
        - {"type": "token", "content": "..."} - text tokens
        - {"type": "sources", "sources": [...]} - sources at the end
        - {"type": "source_type", "source_type": "..."} - data source indicator

        Args:
            question: User's question
            top_k: Number of context chunks
            min_similarity: Minimum similarity for context
            mode: 'rag' (documents only), 'llm' (LLM + documents), or 'direct' (LLM only)
            history: Conversation history [{"role": "user/assistant", "content": "..."}]

        Yields:
            Streaming chunks
        """
        history = history or []

        # Direct mode - bypass RAG entirely
        if mode == "direct":
            messages = build_messages_for_rag(question, "", history, "direct")
            for token in self.llm_service.chat_stream(messages):
                yield {"type": "token", "content": token}
            yield {"type": "source_type", "source_type": "direct"}
            return

        # Get relevant documents
        search_results = self.search(question, top_k, min_similarity)

        # Build document context and sources
        doc_contexts = []
        sources = []

        for result in search_results:
            doc_contexts.append(result["content"])
            sources.append({
                "file_name": result["file_name"],
                "page_or_line": result["page_or_line"],
                "total_pages_or_lines": result["total_pages_or_lines"],
                "chunk_index": result["chunk_index"],
                "chunk_total": result["chunk_total"],
                "similarity": result["similarity"],
                "is_text_file": result["is_text_file"],
                "date": result["date"],
            })

        # Determine source_type based on mode and document availability
        if mode == "rag":
            source_type = "documents"
        else:
            source_type = "documents+llm" if doc_contexts else "llm"

        # Build document context string
        if doc_contexts:
            context_str = "\n\n".join([
                f"[Context {i+1}]\n{ctx}" for i, ctx in enumerate(doc_contexts)
            ])
        else:
            context_str = ""

        # Build messages for chat API
        messages = build_messages_for_rag(question, context_str, history, mode)

        # Stream tokens
        for token in self.llm_service.chat_stream(messages):
            yield {"type": "token", "content": token}

        # Send source_type
        yield {"type": "source_type", "source_type": source_type}

        # Send sources at the end
        if INCLUDE_SOURCES:
            yield {"type": "sources", "sources": sources}


# Global instance
rag_service = None


def get_rag_service() -> RAGService:
    """Get or create RAG service"""
    global rag_service
    if rag_service is None:
        rag_service = RAGService()
    return rag_service
