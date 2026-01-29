"""
Embedding Service - Singleton pattern để load model 1 lần
Hỗ trợ cả Ollama (Qwen3) và sentence-transformers (E5-small)
Uses HTTP connection pooling for better performance
"""

from typing import List
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from backend.config import (
    EMBEDDING_PROVIDER,
    OLLAMA_BASE_URL,
    OLLAMA_EMBEDDING_MODEL,
    ST_EMBEDDING_MODEL,
    EMBEDDING_TIMEOUT,
)


class EmbeddingService:
    """
    Singleton service để quản lý embedding model.
    Model được load 1 lần duy nhất khi khởi tạo.
    """

    _instance = None
    _model = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self.provider = EMBEDDING_PROVIDER

        # Setup HTTP connection pooling for Ollama requests
        self._session = requests.Session()
        adapter = HTTPAdapter(
            pool_connections=5,
            pool_maxsize=10,
            max_retries=Retry(total=2, backoff_factor=0.5, status_forcelist=[502, 503, 504])
        )
        self._session.mount('http://', adapter)
        self._session.mount('https://', adapter)

        if self.provider == "sentence-transformers":
            self._load_sentence_transformers()
        elif self.provider == "ollama":
            self._verify_ollama()
        else:
            raise ValueError(f"Unknown embedding provider: {self.provider}")

        self._initialized = True

    def _load_sentence_transformers(self):
        """Load sentence-transformers model (E5-small, etc.)"""
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError:
            raise ImportError(
                "sentence-transformers chưa được cài đặt.\n"
                "Chạy: pip install sentence-transformers"
            )

        print(f"📦 Loading embedding model: {ST_EMBEDDING_MODEL}...")
        self._model = SentenceTransformer(ST_EMBEDDING_MODEL)
        print(f"✅ Embedding model loaded: {ST_EMBEDDING_MODEL}")

    def _verify_ollama(self):
        """Verify Ollama is running and model is available"""
        try:
            response = self._session.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
            response.raise_for_status()
            print(f"✅ Ollama connected: {OLLAMA_EMBEDDING_MODEL}")
        except Exception as e:
            print(f"⚠️ Warning: Cannot connect to Ollama: {e}")

    def get_embedding(self, text: str) -> List[float]:
        """
        Get embedding cho document (indexing).
        E5 models dùng prefix "passage: " cho documents.
        """
        if self.provider == "sentence-transformers":
            return self._embed_sentence_transformers(text, is_query=False)
        else:
            return self._embed_ollama(text)

    def get_query_embedding(self, text: str) -> List[float]:
        """
        Get embedding cho search query.
        E5 models dùng prefix "query: " cho queries.
        """
        if self.provider == "sentence-transformers":
            return self._embed_sentence_transformers(text, is_query=True)
        else:
            return self._embed_ollama(text)

    def get_embeddings_batch(self, texts: List[str], is_query: bool = False) -> List[List[float]]:
        """
        Get embeddings for multiple texts in batch (much faster).

        Args:
            texts: List of text strings to embed
            is_query: True for queries, False for documents

        Returns:
            List of embeddings (each embedding is a list of floats)

        Performance: 10-50x faster than calling get_embedding() in a loop
        """
        if not texts:
            return []

        if self.provider == "sentence-transformers":
            return self._embed_sentence_transformers_batch(texts, is_query=is_query)
        else:
            # Ollama doesn't have batch API, fall back to sequential
            return [self._embed_ollama(text) for text in texts]

    def _embed_sentence_transformers(self, text: str, is_query: bool = False) -> List[float]:
        """Generate embedding using sentence-transformers"""
        # E5 models cần prefix
        if "e5" in ST_EMBEDDING_MODEL.lower():
            prefix = "query: " if is_query else "passage: "
            text = prefix + text

        embedding = self._model.encode(text, convert_to_numpy=True)
        return embedding.tolist()

    def _embed_sentence_transformers_batch(self, texts: List[str], is_query: bool = False) -> List[List[float]]:
        """Generate embeddings for batch of texts using sentence-transformers"""
        # E5 models cần prefix
        if "e5" in ST_EMBEDDING_MODEL.lower():
            prefix = "query: " if is_query else "passage: "
            texts = [prefix + text for text in texts]

        # Batch encoding is MUCH faster than sequential
        embeddings = self._model.encode(texts, convert_to_numpy=True, show_progress_bar=False)
        return embeddings.tolist()

    def _embed_ollama(self, text: str) -> List[float]:
        """Generate embedding using Ollama API"""
        url = f"{OLLAMA_BASE_URL}/api/embeddings"
        payload = {
            "model": OLLAMA_EMBEDDING_MODEL,
            "prompt": text
        }

        try:
            response = self._session.post(url, json=payload, timeout=EMBEDDING_TIMEOUT)
            response.raise_for_status()
            result = response.json()
            return result["embedding"]
        except requests.exceptions.Timeout:
            raise RuntimeError(
                f"Ollama embedding timed out after {EMBEDDING_TIMEOUT}s. "
                "Try reducing text length or increasing EMBEDDING_TIMEOUT."
            )
        except requests.exceptions.ConnectionError:
            raise RuntimeError(
                "Cannot connect to Ollama. Make sure Ollama is running: ollama serve"
            )
        except Exception as e:
            raise RuntimeError(f"Ollama embedding error: {e}")

    @property
    def model_name(self) -> str:
        """Return current model name"""
        if self.provider == "sentence-transformers":
            return ST_EMBEDDING_MODEL
        return OLLAMA_EMBEDDING_MODEL


# Global instance - sẽ được khởi tạo khi import
embedding_service = None


def get_embedding_service() -> EmbeddingService:
    """Get or create singleton embedding service"""
    global embedding_service
    if embedding_service is None:
        embedding_service = EmbeddingService()
    return embedding_service
