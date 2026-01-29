"""
Vector Database Service - ChromaDB operations
"""

from typing import List, Dict, Optional, Any
import chromadb

from backend.config import CHROMA_DB_PATH, COLLECTION_NAME


class VectorDBService:
    """
    Service để quản lý ChromaDB operations.
    Singleton pattern để reuse connection.
    """

    _instance = None
    _client = None
    _collection = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self._connect()
        self._initialized = True

    def _connect(self):
        """Initialize ChromaDB connection"""
        print(f"📦 Connecting to ChromaDB: {CHROMA_DB_PATH}")
        self._client = chromadb.PersistentClient(path=str(CHROMA_DB_PATH))
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"}
        )
        print(f"✅ ChromaDB connected: {self._collection.count()} documents")

    @property
    def collection(self) -> chromadb.Collection:
        """Get ChromaDB collection"""
        return self._collection

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        min_similarity: float = 0.5
    ) -> List[Dict[str, Any]]:
        """
        Search for similar documents.

        Args:
            query_embedding: Query vector
            top_k: Number of results
            min_similarity: Minimum similarity threshold (0-1)

        Returns:
            List of results with document, metadata, and similarity
        """
        results = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k
        )

        formatted_results = []

        if results['ids'][0]:
            for i in range(len(results['ids'][0])):
                # ChromaDB returns distance, convert to similarity
                distance = results['distances'][0][i]
                similarity = 1 - distance

                # Filter by threshold
                if similarity >= min_similarity:
                    metadata = results['metadatas'][0][i]
                    is_text_file = metadata.get('file_type') == 'text'

                    formatted_results.append({
                        "rank": len(formatted_results) + 1,
                        "content": results['documents'][0][i],
                        "similarity": round(similarity, 4),
                        "file_name": metadata['file_name'],
                        "page_or_line": metadata['page_number'],
                        "total_pages_or_lines": metadata['total_pages'],
                        "chunk_index": metadata['chunk_index'],
                        "chunk_total": metadata['chunk_total'],
                        "date": metadata.get('creation_date'),
                        "is_text_file": is_text_file,
                    })

        return formatted_results

    def add_documents(
        self,
        ids: List[str],
        embeddings: List[List[float]],
        documents: List[str],
        metadatas: List[Dict]
    ):
        """
        Add documents to the collection.

        Args:
            ids: Unique IDs for each document
            embeddings: Embedding vectors
            documents: Document texts
            metadatas: Metadata for each document
        """
        # Filter out None values from metadata (ChromaDB doesn't accept None)
        cleaned_metadatas = [
            {k: v for k, v in meta.items() if v is not None}
            for meta in metadatas
        ]
        self._collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=cleaned_metadatas
        )

    def document_exists(self, file_hash: str) -> bool:
        """Check if a document with given hash already exists"""
        try:
            results = self._collection.get(where={"file_hash": file_hash})
            return len(results['ids']) > 0
        except Exception:
            return False

    def get_documents_info(self) -> Dict[str, Any]:
        """Get information about all indexed documents"""
        try:
            all_docs = self._collection.get()

            # Group by file_name
            files_info = {}
            for i, doc_id in enumerate(all_docs['ids']):
                metadata = all_docs['metadatas'][i]
                file_name = metadata['file_name']

                if file_name not in files_info:
                    file_type = metadata.get('file_type', 'pdf')
                    files_info[file_name] = {
                        "file_name": file_name,
                        "file_type": file_type,
                        "chunks_count": 0,
                        "date": metadata.get('creation_date'),
                    }
                files_info[file_name]["chunks_count"] += 1

            return {
                "total_documents": len(files_info),
                "total_chunks": len(all_docs['ids']),
                "documents": list(files_info.values())
            }
        except Exception as e:
            return {
                "total_documents": 0,
                "total_chunks": 0,
                "documents": [],
                "error": str(e)
            }

    def count(self) -> int:
        """Get total number of chunks in collection"""
        return self._collection.count()


# Global instance
vectordb_service = None


def get_vectordb_service() -> VectorDBService:
    """Get or create singleton VectorDB service"""
    global vectordb_service
    if vectordb_service is None:
        vectordb_service = VectorDBService()
    return vectordb_service
