# GuardChat AI 🛡️

Enterprise safety compliance chatbot using RAG (Retrieval-Augmented Generation) with Ollama LLMs.

Process safety documents (PDFs, Text files, Images), store embeddings in ChromaDB, and answer questions about PPE policies, safety compliance, and company regulations.

---

## Demo

### Chat Interface
![Chat Demo](docs/images/chat-demo.gif)

*Automated demo showing PPE safety questions and answers*

---

## Features

- **3 Chat Modes:**
  - 📚 **Documents** - Answer only from company documents (RAG)
  - 🔀 **Hybrid** - Documents + AI general knowledge
  - 💬 **AI Chat** - Direct conversation with LLM

- **Multi-format Support:**
  - 📄 PDF documents
  - 📝 Text files (.txt)
  - 🖼️ Images (auto-converted to text via Vision model)

- **Admin Panel:**
  - Upload & index documents
  - File management
  - System statistics
  - Re-index database

---

## Requirements

- **Python 3.10+**
- **Ollama** running at `http://localhost:11434`
- **Ollama models:**
  ```bash
  ollama pull qwen3:8b           # Text generation (required)
  ollama pull qwen3-vl:8b        # Vision model (required)
  ollama pull qwen3-embedding:0.6b  # Embeddings (optional)
  ```

---

## Installation

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Setup environment variables

**IMPORTANT:** Create `.env` file in the project root:

```bash
# Copy from template
cp .env.example .env
```

Edit `.env` file:

```bash
# Admin Panel Credentials
ADMIN_USERNAME=admin
ADMIN_PASSWORD=123          # Change this for production!

# Ollama Configuration
OLLAMA_BASE_URL=http://localhost:11434
```

**Note:** Backend will **not start** without `ADMIN_PASSWORD` set.

### 3. Start Ollama

```bash
# Install Ollama first (if not installed)
# https://ollama.ai

# Run Ollama server
ollama serve
```

### 4. Run backend

```bash
python3 -m backend.main
```

The backend will automatically:
- Load embedding model
- Index new documents from `documents/pdfs/`, `documents/texts/`, `documents/images/`
- Preload LLM into RAM
- Start server at `http://localhost:8000`

### 5. Access the application

- **Chat UI:** http://localhost:8000
- **Admin Panel:** http://localhost:8000/admin
  - Username: `admin`
  - Password: `123` (or your custom password from `.env`)

---

## Usage

### Upload Documents

**Option 1: Copy files directly**

```bash
# Copy PDFs
cp your-safety-manual.pdf documents/pdfs/

# Copy text files
cp safety-policy.txt documents/texts/

# Copy images
cp ppe-diagram.jpg documents/images/

# Restart backend to auto-index
python3 -m backend.main
```

**Option 2: Upload via Admin Panel**

1. Go to http://localhost:8000/admin
2. Login (admin/123)
3. Click "Upload & Index"
4. Select and upload file

### Chat with Documents

1. Open http://localhost:8000
2. Select chat mode:
   - **Documents** - Answer from documents only
   - **Hybrid** - Documents + AI knowledge
   - **AI Chat** - Free conversation
3. Ask questions (supports Vietnamese & English)

### Image Analysis

Upload images via Admin Panel with optional custom prompts:
- Example: "Describe safety equipment in detail"
- Vision model analyzes and generates text description
- Description is automatically indexed into database

---

## Configuration

Key settings in `backend/config.py`:

### Embedding Provider

```python
# Choose: "sentence-transformers" or "ollama"
EMBEDDING_PROVIDER = "sentence-transformers"

# Sentence-transformers (recommended - faster)
ST_EMBEDDING_MODEL = "intfloat/e5-small-v2"

# Ollama (better multilingual, slower)
OLLAMA_EMBEDDING_MODEL = "qwen3-embedding:0.6b"
```

**⚠️ When changing provider:** Delete `chroma_db/` and re-index.

### LLM Settings

```python
LLM_MODEL = "qwen3:8b"
LLM_TEMPERATURE = 0.7
LLM_CONTEXT_WINDOW = 131072    # 128k context
```

### Vision Model

```python
VISION_MODEL = "qwen3-vl:8b"
VISION_TEMPERATURE = 0.3       # Lower for accuracy
```

---

## API Endpoints

### Public

- `GET /` - Chat UI
- `POST /api/ask` - Ask question (streaming)
- `POST /api/search` - Search documents
- `GET /api/health` - Health check

### Admin (requires Basic Auth)

- `GET /admin` - Admin panel
- `POST /api/admin/upload` - Upload file
- `GET /api/admin/files` - List files
- `DELETE /api/admin/files/{type}/{filename}` - Delete file
- `POST /api/admin/reindex` - Re-index all documents

---

## Troubleshooting

### Backend won't start

```bash
❌ ERROR: ADMIN_PASSWORD environment variable not set
```
**Solution:** Create `.env` file with `ADMIN_PASSWORD`

```bash
cp .env.example .env
nano .env  # Set ADMIN_PASSWORD=123
```

### Ollama connection error

```bash
❌ Cannot connect to Ollama
```
**Solution:** Start Ollama in another terminal:
```bash
ollama serve
```

### Model not found

```bash
⚠️ Model 'qwen3:8b' not found
```
**Solution:** Pull the model:
```bash
ollama pull qwen3:8b
```

### Dimension mismatch (after changing embedding provider)

```bash
❌ Dimension mismatch error
```
**Solution:** Delete database and re-index:
```bash
rm -rf chroma_db/
python3 -m backend.main
```

---

## Project Structure

```
GuardChatAI/
├── backend/
│   ├── main.py              # FastAPI entry point
│   ├── config.py            # Configuration
│   ├── api/
│   │   ├── routes.py        # API endpoints
│   │   └── admin.py         # Admin endpoints
│   └── services/
│       ├── embedding.py     # Embedding service
│       ├── vectordb.py      # ChromaDB storage
│       ├── llm.py           # LLM service
│       ├── vision.py        # Vision model
│       ├── rag.py           # RAG orchestration
│       └── indexing.py      # Document indexing
├── frontend/
│   ├── chat.html            # Chat interface
│   ├── admin.html           # Admin panel
│   └── app.js               # Frontend logic
├── documents/
│   ├── pdfs/                # PDF files
│   ├── texts/               # Text files
│   └── images/              # Image files
├── chroma_db/               # Vector database (auto-created)
├── .env                     # Environment variables (gitignored)
└── requirements.txt         # Python dependencies
```

---

## Development Notes

### Re-index All Documents

```bash
# Via Admin Panel: Click "Re-index All"

# Or via API
curl -X POST http://localhost:8000/api/admin/reindex -u admin:123
```

### Switch Embedding Provider

```python
# 1. Edit backend/config.py
EMBEDDING_PROVIDER = "ollama"  # or "sentence-transformers"

# 2. Delete database
rm -rf chroma_db/

# 3. Restart (auto re-index)
python3 -m backend.main
```

---

## Security Notes

**Development:**
- Simple password in `.env` is OK (e.g., `123`)
- `.env` file is gitignored

**Production:**
- Use strong `ADMIN_PASSWORD`
- Enable HTTPS/TLS
- Use secrets management (AWS Secrets Manager, Docker Secrets, etc.)
- Restrict `CORS_ORIGINS` in config.py

---

## Tech Stack

- **Backend:** FastAPI (Python 3.10+)
- **Vector DB:** ChromaDB
- **Embeddings:** sentence-transformers or Ollama
- **LLM:** Ollama (Qwen3-8B, Qwen3-VL-8B)
- **Frontend:** Vanilla JS + HTML + CSS

---

## License

Internal use only - VisionGuard AI ecosystem
