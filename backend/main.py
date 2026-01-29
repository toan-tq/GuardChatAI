"""
GuardChat AI - FastAPI Backend
Safety compliance chatbot for PPE, safety regulations, and company policies
"""

from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from backend.config import API_HOST, API_PORT, CORS_ORIGINS, DOCUMENTS_DIR

# Frontend path
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
from backend.api.routes import router
from backend.api.admin import router as admin_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Startup and shutdown events.
    Load models on startup to avoid cold start latency.
    """
    import sys
    import requests

    # Startup: Load all services
    print("=" * 60)
    print("🛡️  Starting GuardChat AI Backend...")
    print("=" * 60)

    try:
        # Import services to trigger initialization
        from backend.services.embedding import get_embedding_service
        from backend.services.vectordb import get_vectordb_service
        from backend.services.llm import get_llm_service
        from backend.services.indexing import get_indexing_service
        from backend.config import OLLAMA_BASE_URL, LLM_MODEL

        # Initialize services (singleton pattern - will be reused)
        print("\n📦 Initializing services...")
        get_embedding_service()
        get_vectordb_service()
        get_llm_service()

        # Check and index new documents
        print("\n📄 Checking for documents to index...")
        indexing_service = get_indexing_service()
        await indexing_service.check_and_index()

        # CRITICAL: Preload qwen3:8b model before accepting requests
        print("\n🚀 Preloading LLM model...")
        print(f"   Loading {LLM_MODEL} into Ollama...")

        try:
            # Send a dummy request to load the model into RAM
            response = requests.post(
                f"{OLLAMA_BASE_URL}/api/generate",
                json={
                    "model": LLM_MODEL,
                    "prompt": "Hello",
                    "stream": False,
                    "options": {"num_predict": 1}  # Generate only 1 token
                },
                timeout=60  # Wait up to 60s for model loading
            )

            if response.status_code == 200:
                print(f"   ✅ {LLM_MODEL} loaded and ready")
            else:
                raise RuntimeError(f"Failed to load model: HTTP {response.status_code}")

        except requests.exceptions.ConnectionError:
            print("\n" + "="*60)
            print("❌ ERROR: Cannot connect to Ollama")
            print("="*60)
            print(f"Ollama URL: {OLLAMA_BASE_URL}")
            print("\nPlease ensure Ollama is running:")
            print("  • Run: ollama serve")
            print("  • Or start Ollama desktop app")
            print(f"  • Check if {OLLAMA_BASE_URL} is accessible")
            print("="*60)
            sys.exit(1)

        except requests.exceptions.Timeout:
            print("\n" + "="*60)
            print(f"❌ ERROR: Timeout loading {LLM_MODEL}")
            print("="*60)
            print("Model loading took too long (>60s)")
            print("\nPossible solutions:")
            print(f"  • Run: ollama pull {LLM_MODEL}")
            print("  • Check if Ollama has enough RAM")
            print("  • Try a smaller model")
            print("="*60)
            sys.exit(1)

        except Exception as e:
            print("\n" + "="*60)
            print(f"❌ ERROR: Failed to preload {LLM_MODEL}")
            print("="*60)
            print(f"Error: {str(e)}")
            print(f"\nRun: ollama pull {LLM_MODEL}")
            print("="*60)
            sys.exit(1)

        print("\n" + "=" * 60)
        print(f"✅ Backend ready at http://{API_HOST}:{API_PORT}")
        print(f"📖 API docs at http://localhost:{API_PORT}/docs")
        print(f"🤖 LLM: {LLM_MODEL} (loaded)")
        print("=" * 60)

    except Exception as e:
        print("\n" + "="*60)
        print("❌ FATAL ERROR: Backend startup failed")
        print("="*60)
        print(str(e))
        print("="*60)
        sys.exit(1)

    yield  # App is running

    # Shutdown
    print("👋 Shutting down...")


# Create FastAPI app
app = FastAPI(
    title="GuardChat AI API",
    description="Safety compliance chatbot API - Part of VisionGuard AI ecosystem. Query PPE policies, safety regulations, and company compliance documents.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware - cho phép frontend từ origins khác
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Middleware to prevent caching of static files (JS, CSS, HTML)
@app.middleware("http")
async def no_cache_static_files(request: Request, call_next):
    """Prevent browser caching of static files during development"""
    response = await call_next(request)

    # Apply no-cache headers to static files
    if request.url.path.startswith("/static/") or request.url.path == "/":
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"

    return response


# Include API routes
app.include_router(router, prefix="/api", tags=["RAG"])
app.include_router(admin_router, prefix="/api/admin", tags=["Admin"])

# Serve static files (CSS, JS)
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

# Serve documents (images, PDFs, texts) - for displaying in search results
app.mount("/documents", StaticFiles(directory=DOCUMENTS_DIR), name="documents")


# Root endpoint - serve chat UI
@app.get("/")
async def root():
    """Serve the chat interface"""
    return FileResponse(FRONTEND_DIR / "chat.html")


@app.get("/admin")
async def admin():
    """Serve the admin panel"""
    return FileResponse(FRONTEND_DIR / "admin.html")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.main:app",
        host=API_HOST,
        port=API_PORT,
        reload=True  # Auto-reload on code changes (dev mode)
    )
