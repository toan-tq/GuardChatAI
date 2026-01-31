"""
GuardChat AI - Configuration
Safety compliance chatbot backend settings
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# ============================================================================
# PATH CONFIGURATION
# ============================================================================

# Base directory (GuardChat AI)
BASE_DIR = Path(__file__).parent.parent

# Document folders
DOCUMENTS_DIR = BASE_DIR / "documents"
PDF_FOLDER = DOCUMENTS_DIR / "pdfs"
TEXT_FOLDER = DOCUMENTS_DIR / "texts"
IMAGE_FOLDER = DOCUMENTS_DIR / "images"

# ChromaDB storage
CHROMA_DB_PATH = BASE_DIR / "chroma_db"
COLLECTION_NAME = "pdf_documents"

# ============================================================================
# CHUNKING CONFIGURATION
# ============================================================================

# CHUNK_SIZE - Kích thước chunk theo loại tài liệu:
# 300-400: PDF kỹ thuật, code, bảng biểu (độ chính xác cao)
# 500-600: Văn bản chung, báo cáo (cân bằng - DEFAULT)
# 800-1000: Sách, văn bản dài, câu chuyện (context rộng)
CHUNK_SIZE = 500
CHUNK_OVERLAP = 100
MIN_CHUNK_SIZE = 100
SPLIT_SENTENCES = True

# ============================================================================
# EMBEDDING CONFIGURATION
# ============================================================================

# Provider: "ollama" hoặc "sentence-transformers"
# - "ollama": Qwen3-Embedding qua Ollama (multilingual tốt, chậm hơn)
# - "sentence-transformers": E5-small (nhanh hơn)
#
# LƯU Ý: Khi đổi provider, PHẢI xóa chroma_db/ và re-index

EMBEDDING_PROVIDER = "sentence-transformers"  # hoặc "ollama"

# Ollama settings
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_EMBEDDING_MODEL = os.getenv("OLLAMA_EMBEDDING_MODEL", "qwen3-embedding:0.6b")

# Sentence-transformers settings
# Options: "intfloat/e5-small-v2", "intfloat/e5-base-v2",
#          "sentence-transformers/all-MiniLM-L6-v2", "BAAI/bge-small-en-v1.5"
ST_EMBEDDING_MODEL = "intfloat/e5-small-v2"

# ============================================================================
# LLM CONFIGURATION (Ollama)
# ============================================================================

LLM_MODEL = "qwen3:8b"
LLM_TEMPERATURE = 0.7
LLM_MAX_TOKENS = 8192  # Max tokens per response
LLM_CONTEXT_WINDOW = 131072  # 128k context
LLM_KEEP_ALIVE = "5m"  # Keep model in RAM for 5 minutes (for multi-turn chats)

# Vision Model (for image analysis)
VISION_MODEL = "qwen3-vl:8b"  # Qwen3-VL multimodal model
VISION_TEMPERATURE = 0.3  # Lower temp for more factual descriptions
VISION_KEEP_ALIVE = 0  # Unload immediately after analysis (saves RAM for text LLM)

# Default vision prompt (used when user doesn't provide custom prompt)
DEFAULT_VISION_PROMPT = "Describe this image in detail, focusing on safety equipment, work activities, hazards, and any visible text or warnings."

# PDF vision prompt (used for pages containing images)
PDF_VISION_PROMPT = """Extract ALL visible information from the images and figures on this page into searchable plain text. Follow these rules:
1. Formulas & equations: Write precisely using Unicode symbols (e.g., a² + b² = c², H₂O, E = mc², ΔG = ΔH - TΔS, F = ma)
2. Chemical structures/reactions: Write as standard notation (e.g., 2H₂ + O₂ → 2H₂O)
3. Diagrams & flowcharts: Describe all relationships, labels, and connections
4. Charts, graphs & tables: Extract all data points, axes labels, and values
5. Code snippets: Reproduce exactly as written
6. Any other text inside images: Reproduce exactly

Output ONLY the extracted content. Do not add commentary or explanations.

Already extracted text from this page (do NOT repeat):
{page_text}"""

# ============================================================================
# SEARCH & RAG CONFIGURATION
# ============================================================================

# Search parameters
SEARCH_TOP_K = 5
SIMILARITY_THRESHOLD = 0.5

# RAG parameters
RAG_TOP_K = 3  # Reduced to avoid context overflow
RAG_MIN_SIMILARITY = 0.5
INCLUDE_SOURCES = True

# ============================================================================
# API CONFIGURATION
# ============================================================================

API_HOST = "0.0.0.0"
API_PORT = 8000

# CORS - cho phép frontend từ các origins khác
CORS_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:5500",
    "http://127.0.0.1:5500",
    "null",  # cho phép mở file:// trực tiếp
]

# Request timeout (seconds)
LLM_TIMEOUT = 300  # 5 minutes - Qwen may need time to think
EMBEDDING_TIMEOUT = 30

# ============================================================================
# ADMIN PANEL CONFIGURATION
# ============================================================================

# Admin credentials (Basic Auth)
# Load from environment variables for security
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")

# Validate admin password is set
if not ADMIN_PASSWORD:
    import sys
    print("=" * 60)
    print("❌ ERROR: ADMIN_PASSWORD environment variable not set")
    print("=" * 60)
    print("Please set ADMIN_PASSWORD in your environment or .env file")
    print("Example: export ADMIN_PASSWORD='your_secure_password'")
    print("Or create .env file (see .env.example)")
    print("=" * 60)
    sys.exit(1)
